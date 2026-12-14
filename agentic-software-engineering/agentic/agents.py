from pathlib import Path
import re
import shutil
import textwrap
from .utils import write_text, read_text

URL_SHORTENER_MARKERS = ("url shortener", "url-shortener", "short url", "shorten url")

def is_url_shortener(requirement):
    value = requirement.lower()
    return any(marker in value for marker in URL_SHORTENER_MARKERS)

class RequirementAgent:
    name = "requirement_analysis"
    def run(self, ctx):
        req = ctx["requirement"].strip()
        ambiguous = any(x in req.lower() for x in ["make it faster", "improve performance", "make it better", "scalable"])
        questions = []
        assumptions = []
        if ambiguous:
            questions += [
                "What are the target throughput, latency SLO, and peak concurrency?",
                "Which deployment environment and availability target are required?",
                "For brownfield work, which repository, service, and compatibility constraints apply?"
            ]
            assumptions += [
                "A provisional design is produced using conservative, clearly labelled assumptions.",
                "No existing repository has been supplied; brownfield impact analysis is therefore provisional."
            ]
        if is_url_shortener(req):
            assumptions += [
                "SQLite is used for a local runnable demonstration; production persistence should be PostgreSQL.",
                "Analytics records redirect events; no personal user identity is collected.",
                "Short codes are deterministic for the prototype and require collision/abuse hardening before production."
            ]
            acceptance = [
                "Create a short code for a valid HTTP/HTTPS URL.",
                "Redirect a short-code request to the original URL.",
                "Persist short links and redirect events.",
                "Expose per-code click analytics.",
                "Publish an OpenAPI contract and automated tests."
            ]
        else:
            acceptance = [
                "Produce a normalized problem statement and explicit assumptions.",
                "Produce a dependency-aware implementation plan and architecture proposal.",
                "Identify missing repository/context inputs and validation gaps."
            ]
        content = f"""# Requirement analysis

## Original requirement
{req}

## Normalized engineering problem
Deliver a reviewable engineering change that satisfies the stated intent, with explicit interfaces, implementation tasks, tests, operational considerations, and a human approval checkpoint.

## Requirement classification
- Greenfield URL-shortener template: **{is_url_shortener(req)}**
- Ambiguity signals detected: **{ambiguous}**
- Repository context supplied: **{bool(ctx.get('repository_path'))}**

## Acceptance criteria
""" + "\n".join(f"- {x}" for x in acceptance) + "\n\n## Assumptions\n" + "\n".join(f"- {x}" for x in assumptions or ["No additional assumptions inferred."])
        content += "\n\n## Clarification questions\n" + ("\n".join(f"- {x}" for x in questions) if questions else "- No blocking clarification question detected for this prototype.")
        write_text(ctx["run_dir"] / "requirement_analysis.md", content)
        ctx["analysis"] = {"ambiguous": ambiguous, "is_url_shortener": is_url_shortener(req), "questions": questions, "assumptions": assumptions, "acceptance": acceptance}
        return {"classification": "greenfield" if is_url_shortener(req) else "general", "clarification_count": len(questions)}

class PlanningAgent:
    name = "planning"
    def run(self, ctx):
        tasks = [
            ("T1", "Normalize requirement and record assumptions", "requirement_analysis", "P0"),
            ("T2", "Define architecture and component boundaries", "architecture", "P0"),
            ("T3", "Define API contract and persistence model", "api_contract", "P0"),
            ("T4", "Implement service and persistence", "implementation", "P0"),
            ("T5", "Create unit and integration tests", "tests", "P1"),
            ("T6", "Validate outputs and summarize risks", "validation", "P1"),
            ("T7", "Human review and approval", "human_gate", "P1"),
        ]
        lines = ["# Implementation plan", "", "| ID | Task | Owner | Priority |", "|---|---|---|---|"]
        lines += [f"| {a} | {b} | {c} | {d} |" for a,b,c,d in tasks]
        lines += ["", "## Execution sequence", "", "Requirement analysis precedes all work. Architecture and planning are independent after analysis. API and implementation can proceed in parallel after architecture. Tests depend on implementation. Validation depends on implementation, API contract, and tests. Human approval is deliberately outside automated execution."]
        lines += ["", "## Dependency model", "", "```text", "requirement_analysis", "  ├── planning", "  └── architecture", "        ├── api_contract", "        └── implementation", "              └── tests", "                    └── validation", "```"]
        write_text(ctx["run_dir"] / "implementation_plan.md", "\n".join(lines))
        return {"planned_tasks": len(tasks)}

class ArchitectureAgent:
    name = "architecture"
    def run(self, ctx):
        if ctx["analysis"]["is_url_shortener"]:
            body = """# Architecture

## Logical components
- **HTTP API (FastAPI):** create short links, redirect, and query analytics.
- **Application logic:** validates URL input, creates short codes, and records redirects.
- **Persistence adapter (SQLite reference):** stores short links and click events.
- **Analytics query:** aggregates redirect events by short code.

## Data flow
1. Client submits a URL to `POST /shorten`.
2. API validates scheme and host, derives a code, and persists the mapping.
3. Client requests `GET /{code}`.
4. Service records a click event and returns an HTTP 307 redirect.
5. Client queries `GET /analytics/{code}` for aggregate click count and timestamps.

## Scalability path
For production, replace SQLite with PostgreSQL, add Redis caching for hot mappings, partition/expire analytics events, and deploy stateless API replicas behind a load balancer. Use a queue for high-volume analytics if synchronous event writes become a latency bottleneck.

## Key trade-offs
- SQLite keeps the demo self-contained but is not the production database choice for concurrent multi-replica workloads.
- Synchronous analytics writes are simple and consistent for the demo but add redirect-path latency.
- Deterministic short codes simplify repeatability; production needs collision-safe generation and abuse controls.
"""
        else:
            body = """# Architecture (provisional)

## Proposed boundaries
- API/presentation layer for request validation and response contracts.
- Domain/application layer for business rules.
- Persistence adapter behind an interface.
- Observability layer for logs, metrics, and tracing.

## Brownfield limitation
No repository, deployment topology, API catalog, or data-flow documentation was supplied. Therefore this is a target-state proposal, not a verified impact map. Before implementation, inspect repository modules, callers, schemas, migrations, and deployment manifests.

## Required discovery
- Identify service ownership and runtime boundaries.
- Trace inbound/outbound APIs and data stores.
- Establish compatibility, SLO, and rollout constraints.
"""
        write_text(ctx["run_dir"] / "architecture.md", body)
        return {"architecture_type": "reference" if ctx["analysis"]["is_url_shortener"] else "provisional"}

class ApiAgent:
    name = "api_contract"
    def run(self, ctx):
        if ctx["analysis"]["is_url_shortener"]:
            contract = """openapi: 3.0.3
info:
  title: URL Shortener API
  version: 1.0.0
paths:
  /shorten:
    post:
      summary: Create or retrieve a short URL
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [url]
              properties:
                url: {type: string, format: uri}
                custom_alias: {type: string, minLength: 3, maxLength: 32}
      responses:
        '201': {description: Short link created}
        '400': {description: Invalid URL or alias}
  /{code}:
    get:
      summary: Redirect to original URL and record analytics event
      parameters:
        - in: path
          name: code
          required: true
          schema: {type: string}
      responses:
        '307': {description: Temporary redirect}
        '404': {description: Unknown short code}
  /analytics/{code}:
    get:
      summary: Get click analytics for a short code
      parameters:
        - in: path
          name: code
          required: true
          schema: {type: string}
      responses:
        '200': {description: Analytics summary}
        '404': {description: Unknown short code}
"""
        else:
            contract = """openapi: 3.0.3
info:
  title: Provisional Engineering API
  version: 0.1.0
paths: {}
# No API surface was specified. Confirm resource names, operations,
# authentication, error model, and compatibility before implementation.
"""
        write_text(ctx["run_dir"] / "openapi.yaml", contract)
        return {"contract_generated": True}

class CodeAgent:
    name = "implementation"
    def run(self, ctx):
        out = ctx["run_dir"] / "src"
        out.mkdir(parents=True, exist_ok=True)
        if not ctx["analysis"]["is_url_shortener"]:
            write_text(out / "README.md", "# Implementation scaffold\n\nNo domain-specific production code was generated because the requirement does not identify entities, interfaces, or business rules. Supply repository context and clarify acceptance criteria before implementation.")
            return {"mode": "scaffold", "files": 1}
        template = Path(ctx["project_root"]) / "templates" / "url_shortener"
        for source in template.rglob("*"):
            if source.is_file():
                target = out / source.relative_to(template)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
        return {"mode": "runnable_url_shortener", "files": sum(1 for p in out.rglob("*") if p.is_file())}

class TestAgent:
    name = "tests"
    def run(self, ctx):
        test_out = ctx["run_dir"] / "tests"
        test_out.mkdir(parents=True, exist_ok=True)
        if ctx["analysis"]["is_url_shortener"]:
            template = Path(ctx["project_root"]) / "templates" / "url_shortener" / "test_app.py"
            shutil.copy2(template, test_out / "test_url_shortener.py")
            write_text(test_out / "README.md", "# Test strategy\n\nUnit/API integration tests cover URL validation, link creation, redirect behavior, unknown codes, and analytics persistence. Run with `pytest -q tests` from this run directory after installing the generated service requirements.")
            return {"test_files": 2, "coverage_scope": "API and persistence integration"}
        write_text(test_out / "README.md", "# Test strategy\n\nTests are not generated without domain rules and an API contract. First define positive, negative, boundary, authorization, and failure-path cases; then add unit, contract, integration, and load tests.")
        return {"test_files": 1, "coverage_scope": "test plan only"}

class ValidationAgent:
    name = "validation"
    def run(self, ctx):
        checks = []
        for filename in ["requirement_analysis.md", "implementation_plan.md", "architecture.md", "openapi.yaml"]:
            checks.append({"check": f"artifact_exists:{filename}", "passed": (ctx["run_dir"] / filename).exists()})
        if ctx["analysis"]["is_url_shortener"]:
            checks.append({"check": "service_app_exists", "passed": (ctx["run_dir"] / "src/app.py").exists()})
            checks.append({"check": "service_tests_exist", "passed": (ctx["run_dir"] / "tests/test_url_shortener.py").exists()})
            if ctx.get("run_validation"):
                import subprocess, sys
                proc = subprocess.run(
                    [sys.executable, "-m", "pytest", "-c", "/dev/null", "-q", str(ctx["run_dir"] / "tests")],
                    cwd=str(ctx["run_dir"] / "src"),
                    capture_output=True, text=True, timeout=90
                )
                checks.append({"check": "pytest_execution", "passed": proc.returncode == 0, "details": (proc.stdout + "\n" + proc.stderr)[-5000:]})
        passed = all(x["passed"] for x in checks)
        ctx["validation"] = {"passed": passed, "checks": checks}
        return {"passed": passed, "checks": len(checks)}

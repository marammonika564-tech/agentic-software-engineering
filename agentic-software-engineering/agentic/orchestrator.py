from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
import json
import uuid
from .agents import RequirementAgent, PlanningAgent, ArchitectureAgent, ApiAgent, CodeAgent, TestAgent, ValidationAgent
from .utils import dump_json, write_text

class WorkflowOrchestrator:
    """Small dependency-aware DAG scheduler with bounded retries and failure blocking."""
    def __init__(self, tasks, max_workers=4, max_retries=1):
        self.tasks = tasks
        self.max_workers = max_workers
        self.max_retries = max_retries

    def run(self, requirement, context):
        states = {name: {"status": "pending", "dependencies": deps, "attempts": 0, "result": None, "error": None}
                  for name, (deps, _) in self.tasks.items()}
        pending = set(self.tasks)
        running = {}
        with ThreadPoolExecutor(max_workers=self.max_workers) as pool:
            while pending or running:
                # Mark tasks blocked when any dependency has terminal failure/block.
                for name in list(pending):
                    deps = self.tasks[name][0]
                    if any(states[d]["status"] in ("failed", "blocked") for d in deps):
                        states[name]["status"] = "blocked"
                        states[name]["error"] = "A dependency did not complete successfully."
                        pending.remove(name)
                ready = [n for n in pending if all(states[d]["status"] == "completed" for d in self.tasks[n][0])]
                for name in ready:
                    pending.remove(name)
                    states[name]["status"] = "running"
                    states[name]["attempts"] += 1
                    future = pool.submit(self.tasks[name][1].run, context)
                    running[future] = name
                if not running:
                    if pending:
                        # Unresolvable dependency graph or cycle.
                        for name in list(pending):
                            states[name]["status"] = "blocked"
                            states[name]["error"] = "Unresolvable dependencies or cycle detected."
                            pending.remove(name)
                    break
                for future in as_completed(list(running)):
                    name = running.pop(future)
                    try:
                        states[name]["result"] = future.result()
                        states[name]["status"] = "completed"
                    except Exception as exc:
                        if states[name]["attempts"] <= self.max_retries:
                            states[name]["status"] = "pending"
                            pending.add(name)
                            states[name]["error"] = str(exc)
                        else:
                            states[name]["status"] = "failed"
                            states[name]["error"] = f"{type(exc).__name__}: {exc}"
                    break
        return states

def build_default_workflow(project_root, runs_root, run_validation=True):
    project_root = Path(project_root)
    runs_root = Path(runs_root)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:6]
    run_dir = runs_root / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    agents = {
        "requirement_analysis": RequirementAgent(),
        "planning": PlanningAgent(),
        "architecture": ArchitectureAgent(),
        "api_contract": ApiAgent(),
        "implementation": CodeAgent(),
        "tests": TestAgent(),
        "validation": ValidationAgent(),
    }
    tasks = {
        "requirement_analysis": ([], agents["requirement_analysis"]),
        "planning": (["requirement_analysis"], agents["planning"]),
        "architecture": (["requirement_analysis"], agents["architecture"]),
        "api_contract": (["architecture"], agents["api_contract"]),
        "implementation": (["architecture"], agents["implementation"]),
        "tests": (["implementation"], agents["tests"]),
        "validation": (["api_contract", "implementation", "tests"], agents["validation"]),
    }
    context = {
        "requirement": "",
        "run_dir": run_dir,
        "project_root": project_root,
        "run_validation": run_validation,
    }
    def execute(requirement):
        context["requirement"] = requirement
        states = WorkflowOrchestrator(tasks).run(requirement, context)
        status = "completed" if all(s["status"] == "completed" for s in states.values()) else "failed"
        summary = build_summary(requirement, context, states, status)
        write_text(run_dir / "engineering_summary.md", summary)
        dump_json(run_dir / "run_report.json", {"run_id": run_id, "status": status, "tasks": states, "validation": context.get("validation", {})})
        return {"run_id": run_id, "run_dir": str(run_dir), "status": status, "tasks": states}
    # Return a small facade so Streamlit can supply the requirement.
    class Runner:
        def run(self, requirement):
            return execute(requirement)
    return Runner()

def build_summary(requirement, ctx, states, status):
    validation = ctx.get("validation", {})
    lines = [
        "# Engineering summary", "",
        f"**Workflow status:** {status}", "",
        "## Requirement", requirement, "",
        "## Implementation plan and rationale",
        "A dependency-aware workflow separated requirement analysis, planning, architecture, API design, implementation, tests, and validation. Independent planning/architecture and API/implementation tasks can execute concurrently.", "",
        "## Generated artifacts",
    ]
    for f in ["requirement_analysis.md", "implementation_plan.md", "architecture.md", "openapi.yaml", "src", "tests"]:
        lines.append(f"- `{f}`")
    lines += ["", "## Validation", f"- Overall validation passed: **{validation.get('passed', False)}**"]
    for check in validation.get("checks", []):
        lines.append(f"- {'PASS' if check['passed'] else 'FAIL'}: {check['check']}")
    lines += ["", "## Risks and trade-offs",
        "- SQLite is suitable for a local prototype, not a high-write multi-replica production deployment.",
        "- Redirect analytics are synchronous in the reference implementation and may increase redirect latency.",
        "- URL shorteners are abuse targets; production requires rate limits, abuse reporting, domain controls, and monitoring.",
        "- Deterministic code generation is reproducible but less adaptive than an LLM-driven implementation.", "",
        "## Assumptions and limitations",
        "- No real repository is inspected unless a repository adapter is explicitly added.",
        "- Generated output is not deployed and must be reviewed by an engineer.",
        "- Human approval is recorded separately in `HUMAN_APPROVAL.txt`.",
    ]
    return "\n".join(lines)

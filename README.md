# Agentic Software Engineering System

A runnable, custom-Python multi-agent prototype that turns a natural-language engineering requirement into a reviewable engineering package.

## What it demonstrates

- Requirement normalization, ambiguity detection, assumptions, and acceptance criteria.
- Dependency-aware task decomposition.
- A custom DAG orchestrator (no LangGraph, AutoGen, or orchestration framework).
- Parallel execution of independent agents, task status tracking, retries, and failure recovery.
- Architecture, OpenAPI contract, implementation, tests, documentation, and risk artifacts.
- Human approval gate before a run is marked approved.
- A runnable URL shortener service with persistence and click analytics.

> Scope honesty: the prototype uses deterministic Python agents and templates so it runs without a paid LLM/API key. It demonstrates real orchestration and produces real runnable code for the mandatory URL-shortener use case. For arbitrary requirements, code generation is deliberately labelled as a starter scaffold rather than pretending to produce production-ready implementation.

## Architecture

```text
Requirement
    |
    v
Requirement Agent
    |
    +---------------------+
    |                     |
    v                     v
Planning Agent       Architecture Agent
    |                     |
    +----------+----------+
               |
        +------+------+
        |             |
        v             v
   API Agent      Code Agent
        |             |
        +------+------+
               |
               v
          Test Agent
               |
               v
        Validation Agent
               |
               v
       Human Approval Gate
               |
               v
      Engineering Summary
```

The orchestrator executes ready tasks concurrently when their dependencies are satisfied. Failed tasks are retried up to the configured limit. Downstream tasks are blocked if a dependency ultimately fails.

## Quick start

Requirements: Python 3.10+

```bash
python -m venv .venv
# macOS/Linux
source .venv/bin/activate
# Windows PowerShell
# .venv\Scripts\Activate.ps1

pip install -r requirements.txt
streamlit run app.py
```

Open the local Streamlit URL. Select **Mandatory URL shortener demo** or enter your own requirement. Run the workflow, inspect the artifacts, then explicitly approve the output.

## Run the URL shortener API independently

```bash
cd generated/url_shortener
pip install -r requirements.txt
uvicorn app:app --reload
```

API docs: http://127.0.0.1:8000/docs

Example:

```bash
curl -X POST http://127.0.0.1:8000/shorten \
  -H "Content-Type: application/json" \
  -d '{"url":"https://example.com/article","custom_alias":"article"}'

curl -i http://127.0.0.1:8000/article
curl http://127.0.0.1:8000/analytics/article
```

The service uses SQLite by default and stores links plus click events. Set `DATABASE_PATH` to change the database file.

## Run tests

From the project root:

```bash
pytest -q
```

The URL shortener tests use FastAPI's TestClient and a temporary SQLite database. The orchestration tests verify dependency ordering and failure blocking.

## Example scenarios

Three sample requirements are included in `scenarios/`:
- `greenfield.txt` — URL shortener.
- `brownfield.txt` — add idempotency and structured logging to an existing service.
- `ambiguous.txt` — "make the API faster".

The UI has a selector for these scenarios. Brownfield and ambiguous scenarios demonstrate repository-context limitations and clarification/assumption handling; they do not claim to inspect a repository that has not been supplied.

## Generated artifacts

Each run writes to `runs/<run_id>/`:
- `requirement_analysis.md`
- `implementation_plan.md`
- `architecture.md`
- `openapi.yaml`
- `src/` implementation (URL shortener use case)
- `tests/`
- `engineering_summary.md`
- `run_report.json`

## Safety and autonomy controls

- No arbitrary shell commands are generated or executed from user requirements.
- Generated artifacts are written under the selected run directory.
- The validator only runs the known project test suite when explicitly enabled from the UI/CLI.
- The system never deploys or modifies external infrastructure.
- Human approval is explicit and separate from generation.
- A human should review code, security, capacity assumptions, and operational requirements before production use.

## Design decisions and trade-offs

| Decision | Rationale | Trade-off |
|---|---|---|
| Custom DAG orchestrator | Makes dependencies, concurrency, retries, and status visible | Less feature-rich than a mature workflow framework |
| Deterministic agents | Reproducible, no API key required | Less flexible semantic reasoning than an LLM |
| SQLite reference implementation | Zero-infrastructure demo and persistent storage | Production deployment should use managed PostgreSQL |
| Hash-based short codes | Simple deterministic prototype | Collision handling and abuse controls need production hardening |
| Human approval gate | Prevents unreviewed output being treated as accepted | Adds a deliberate review step |

## Production hardening backlog

1. Replace SQLite with PostgreSQL and add migrations.
2. Use cryptographically random codes or collision-checked ID encoding.
3. Add authentication, authorization, rate limits, abuse detection, and domain allow/deny controls.
4. Add retention policies and privacy controls for analytics.
5. Add distributed tracing, metrics, alerting, and structured audit logs.
6. Add CI pipeline, dependency scanning, SAST, DAST, and load testing.
7. Add a repository adapter for safe brownfield indexing and patch generation.
8. Add an optional LLM provider behind a strict schema and tool-permission boundary.

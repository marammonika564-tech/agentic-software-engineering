# Architecture and control flow

## Components
- Streamlit UI: requirement input, scenario selection, run controls, artifact review, approval.
- WorkflowOrchestrator: DAG scheduler, dependency readiness, thread-pool concurrency, bounded retries, failure blocking.
- Agents: requirement, planning, architecture, API contract, implementation, tests, validation.
- Artifact store: filesystem directory per run.
- URL shortener reference service: FastAPI + SQLite.

## Agent contract
Each agent implements `run(context) -> dict`. Shared context contains the normalized requirement, run directory, project root, and artifacts produced by upstream dependencies. Agents write their artifacts to the run directory and return structured metadata.

## Execution semantics
A node is runnable only after every dependency is `completed`. Ready nodes are submitted to a bounded thread pool. Exceptions cause retry while attempts remain; after retry exhaustion the node becomes `failed`. Any node depending on a failed/blocked node becomes `blocked`. A cycle or unresolved dependency graph is marked blocked rather than hanging.

## Human control
The workflow creates artifacts but does not deploy. The UI records explicit APPROVED or REJECTED state in a separate file. Approval is not inferred from successful tests.

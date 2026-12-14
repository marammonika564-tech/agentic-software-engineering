# 5-minute demo script

1. Start the UI: `streamlit run app.py`.
2. Select **Mandatory URL shortener (greenfield)** and run the workflow.
3. Explain the DAG: planning and architecture are independent; API and implementation are independent after architecture; tests depend on implementation; validation waits for all deliverables.
4. Open the generated requirement analysis and call out assumptions and acceptance criteria.
5. Open the architecture and OpenAPI contract.
6. Inspect generated source and tests. Explain that the service is runnable and uses SQLite for a zero-infrastructure demo.
7. Show validation results. If a task fails, its dependents are blocked; retry count is visible in the report.
8. Demonstrate the API independently using the README commands.
9. Finish at the human approval gate. Emphasize that generated output is not accepted or deployed until a human reviews it.

## Suggested explanation to evaluators

"This is a custom Python DAG orchestrator, not a chatbot wrapper. Agents are small independent components with explicit inputs and outputs. The scheduler executes ready nodes concurrently, tracks state, retries bounded failures, and blocks downstream work when dependencies fail. Artifacts are persisted per run. The human approval gate separates autonomous generation from acceptance. The mandatory URL-shortener path produces an actual FastAPI service, OpenAPI contract, and integration tests."

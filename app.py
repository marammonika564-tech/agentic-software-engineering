from pathlib import Path
import json
import streamlit as st

from agentic.orchestrator import build_default_workflow, WorkflowOrchestrator
from agentic.utils import read_text

ROOT = Path(__file__).parent
RUNS = ROOT / "runs"
SCENARIOS = {
    "Mandatory URL shortener (greenfield)": ROOT / "scenarios/greenfield.txt",
    "Brownfield improvement": ROOT / "scenarios/brownfield.txt",
    "Ambiguous requirement": ROOT / "scenarios/ambiguous.txt",
}

st.set_page_config(page_title="Agentic Software Engineering", page_icon="🛠️", layout="wide")
st.title("🛠️ Agentic Software Engineering System")
st.caption("Custom Python multi-agent orchestration · DAG execution · reviewable engineering artifacts")

with st.sidebar:
    st.header("Workflow controls")
    selected = st.selectbox("Example scenario", list(SCENARIOS))
    default_req = read_text(SCENARIOS[selected])
    requirement = st.text_area("Engineering requirement", value=default_req, height=170)
    run_validation = st.checkbox("Run generated URL-shortener tests during validation", value=True)
    run_btn = st.button("▶ Run agent workflow", type="primary", use_container_width=True)

if run_btn:
    if not requirement.strip():
        st.error("Enter a requirement before starting.")
    else:
        with st.spinner("Agents are working through the dependency graph..."):
            orchestrator = build_default_workflow(ROOT, RUNS, run_validation=run_validation)
            result = orchestrator.run(requirement)
        st.session_state["latest_run"] = result["run_dir"]
        st.session_state["latest_result"] = result
        st.success(f"Workflow finished: {result['status']}")

run_dir = st.session_state.get("latest_run")
result = st.session_state.get("latest_result")

if run_dir and Path(run_dir).exists():
    run_path = Path(run_dir)
    report_path = run_path / "run_report.json"
    report = json.loads(report_path.read_text()) if report_path.exists() else {}
    st.subheader("Execution overview")
    c1, c2, c3 = st.columns(3)
    c1.metric("Run status", report.get("status", "unknown"))
    c2.metric("Completed tasks", sum(1 for x in report.get("tasks", {}).values() if x.get("status") == "completed"))
    c3.metric("Failed tasks", sum(1 for x in report.get("tasks", {}).values() if x.get("status") == "failed"))
    st.write("**Agent execution graph**")
    for name, task in report.get("tasks", {}).items():
        status = task.get("status", "pending")
        icon = "✅" if status == "completed" else "❌" if status == "failed" else "⏭️" if status == "blocked" else "⏳"
        st.write(f"{icon} **{name}** — {status} · dependencies: {', '.join(task.get('dependencies', [])) or 'none'}")
        if task.get("error"):
            st.error(task["error"])

    artifacts = [
        ("Requirement analysis", "requirement_analysis.md"),
        ("Implementation plan", "implementation_plan.md"),
        ("Architecture", "architecture.md"),
        ("OpenAPI contract", "openapi.yaml"),
        ("Engineering summary", "engineering_summary.md"),
        ("Run report", "run_report.json"),
    ]
    st.subheader("Reviewable artifacts")
    for label, filename in artifacts:
        path = run_path / filename
        if path.exists():
            with st.expander(label):
                content = path.read_text()
                st.code(content, language="yaml" if filename.endswith(".yaml") else "json" if filename.endswith(".json") else "markdown")
                st.download_button(f"Download {filename}", content, file_name=filename, key=f"dl-{filename}")

    approval_path = run_path / "HUMAN_APPROVAL.txt"
    st.subheader("Human approval")
    st.warning("Generation is not approval. Review the code, assumptions, tests, and risks before approving.")
    if approval_path.exists() and approval_path.read_text().startswith("APPROVED"):
        st.success(approval_path.read_text())
    else:
        if st.button("Approve this engineering output", type="primary"):
            approval_path.write_text("APPROVED\nReviewed by: human operator\n")
            st.success("Approval recorded locally.")
        if st.button("Reject this engineering output"):
            approval_path.write_text("REJECTED\nRejected by: human operator\n")
            st.info("Rejection recorded locally.")

    src = run_path / "src"
    if src.exists():
        st.subheader("Generated source files")
        for path in sorted(src.rglob("*")):
            if path.is_file():
                with st.expander(str(path.relative_to(run_path))):
                    st.code(path.read_text(), language="python")

else:
    st.info("Choose a scenario and run the workflow. The mandatory URL-shortener scenario generates a runnable FastAPI service.")

from pathlib import Path
from agentic.orchestrator import build_default_workflow

ROOT = Path(__file__).parent
requirement = "Build a scalable URL shortener service with APIs, persistence, and analytics."
runner = build_default_workflow(ROOT, ROOT / "runs", run_validation=True)
result = runner.run(requirement)
print(f"Run status: {result['status']}")
print(f"Artifacts: {result['run_dir']}")
for name, task in result["tasks"].items():
    print(f"{name}: {task['status']} (attempts={task['attempts']})")

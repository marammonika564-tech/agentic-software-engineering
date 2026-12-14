from agentic.orchestrator import WorkflowOrchestrator

class Good:
    def __init__(self, value): self.value = value
    def run(self, ctx): ctx.setdefault("order", []).append(self.value); return self.value

class Bad:
    def run(self, ctx): raise RuntimeError("intentional test failure")

def test_dependency_graph_completes():
    tasks = {
        "a": ([], Good("a")),
        "b": (["a"], Good("b")),
        "c": (["a"], Good("c")),
        "d": (["b", "c"], Good("d")),
    }
    result = WorkflowOrchestrator(tasks, max_workers=3).run("x", {})
    assert all(x["status"] == "completed" for x in result.values())

def test_failure_blocks_downstream():
    tasks = {
        "a": ([], Bad()),
        "b": (["a"], Good("b")),
    }
    result = WorkflowOrchestrator(tasks, max_workers=2, max_retries=0).run("x", {})
    assert result["a"]["status"] == "failed"
    assert result["b"]["status"] == "blocked"

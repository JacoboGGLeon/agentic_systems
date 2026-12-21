"""Teaching must expose the construction a developer is meant to learn."""
import ast
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE_VIEWERS = {ROOT / "examples/time_series_discovery_219/Recorded_Outputs.ipynb"}
NOTEBOOKS = sorted((ROOT / "tutorials").rglob("*.ipynb")) + sorted(
    p for p in (ROOT / "examples").rglob("*.ipynb") if "history" not in p.parts and p not in EVIDENCE_VIEWERS
)


def hidden_builders(tree):
    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom):
            continue
        module = node.module or ""
        if not (module.startswith("examples.") or module.startswith("agentic_systems_studio.")):
            continue
        for name in node.names:
            if name.name in {"run", "build", "demonstrate", "verify", "build_system", "build_conversational_system", "handoffs"}:
                yield module + "." + name.name


@pytest.mark.parametrize("path", NOTEBOOKS, ids=lambda p: p.relative_to(ROOT).as_posix())
def test_notebook_declares_its_toolkit_units(path):
    notebook = json.loads(path.read_text(encoding="utf-8"))
    code = "\n".join("".join(c["source"]) for c in notebook["cells"] if c["cell_type"] == "code")
    tree = ast.parse(code)
    assert not list(hidden_builders(tree))
    declarations = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)
                    and isinstance(n.value, ast.Name) and n.value.id == "toolkit"}
    assert declarations & {"tool", "Agent", "System", "Environment", "Eval", "model_artifact"}, path
    assert not any(isinstance(n, ast.FunctionDef) and n.name == "show" for n in ast.walk(tree))
    assert "2.1.4.dev4" not in code


def test_vllm_lesson_requests_the_tool_required_by_its_contract():
    notebook = json.loads((ROOT / "tutorials/providers/04_vllm_serving.ipynb").read_bytes())
    source, = ("".join(c["source"]) for c in notebook["cells"] if "live" in c["metadata"].get("tags", []))
    actor, = (call for call in ast.walk(ast.parse(source)) if isinstance(call, ast.Call)
              and isinstance(call.func, ast.Attribute) and call.func.attr == "Agent")
    options = {kw.arg: ast.literal_eval(kw.value) for kw in actor.keywords if kw.arg in {"contract", "policy"}}
    assert options["contract"]["tool_expectation"]["all_of"] == ["certify"]
    assert options["policy"]["tool_choice"] == "required"


def test_example_entrypoints_do_not_delegate_their_demonstration():
    for path in (ROOT / "examples").rglob("example.py"):
        if "history" in path.parts:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        assert not list(hidden_builders(tree)), path


def test_documented_execution_controls_are_executable():
    from examples.execution_controls.example import run
    report = run()
    assert report["output"]["ok"] and not report["negative"]["ok"]
    assert report["runtime"]["max_retries"] == 0
    assert report["runtime"]["timeout_s"] < report["timeout_s"]
    assert report["inference_requests"] == 0


def test_recorded_output_viewer_preserves_historical_identity():
    for path in EVIDENCE_VIEWERS:
        notebook = json.loads(path.read_text(encoding="utf-8"))
        meta = notebook["metadata"]["agentic_systems"]
        assert meta["recorded_sdk_version"] == "2.1.8"
        code = "\n".join("".join(c["source"]) for c in notebook["cells"] if c["cell_type"] == "code")
        tree = ast.parse(code)
        assert not list(hidden_builders(tree))
        assert not any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                       and n.func.attr in {"run", "arun"} for n in ast.walk(tree))
        for name in ("native.json", "openai_agents.json"):
            assert name in code
            record = json.loads((path.parent / "outputs" / name).read_text())
            assert record["summary"]["sdk_version"] == "2.1.8"
            assert record["manifest"]["sdk_target"] == "2.1.8"
        assert any(c.get("outputs") for c in notebook["cells"] if c["cell_type"] == "code")

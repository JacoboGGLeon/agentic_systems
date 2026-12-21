"""Check Ollama configuration in the provider and financial lessons without inference."""
import ast
import json
from pathlib import Path

import pytest

import agentic_systems as toolkit

ROOT = Path(__file__).resolve().parents[2]
PROVIDERS = ROOT / "tutorials/providers"


def run_deadlines(source):
    return [
        ast.literal_eval(kw.value) for call in ast.walk(ast.parse(source))
        if isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
        and call.func.attr == "run" for kw in call.keywords if kw.arg == "timeout_s"
    ]


def live_cells(name):
    notebook = json.loads((PROVIDERS / name).read_bytes())
    return [
        "".join(cell["source"]) for cell in notebook["cells"]
        if cell["cell_type"] == "code" and "live" in cell["metadata"].get("tags", ())
    ]


@pytest.mark.parametrize("model", ["gemma4:31b", "gemma4:31b-cloud", "unapproved"])
def test_cloud_model_is_explicit(monkeypatch, model):
    monkeypatch.setenv("OLLAMA_MODEL", model)
    monkeypatch.setenv("OLLAMA_API_KEY", "offline-example")
    monkeypatch.setenv("OLLAMA_BASE_URL", "https://ollama.com/v1")
    setup, _ = live_cells("02_ollama.ipynb")
    namespace = {"toolkit": toolkit}
    if model == "unapproved":
        with pytest.raises(ValueError, match="OLLAMA_MODEL"):
            exec(setup, namespace)
        return
    exec(setup, namespace)
    assert namespace["runtime"].model == model
    assert namespace["runtime"].max_retries == 0


def test_local_root_deadline_allows_for_slow_inference(monkeypatch):
    monkeypatch.delenv("OLLAMA_GPU_MODEL", raising=False)
    monkeypatch.delenv("OLLAMA_GPU_BASE_URL", raising=False)
    setup, invocation = live_cells("05_ollama_gpu.ipynb")
    namespace = {"toolkit": toolkit}
    exec(setup, namespace)
    runtime = namespace["runtime"]
    assert runtime.max_retries == 0
    deadlines = run_deadlines(invocation)
    assert len(deadlines) == 1
    assert 240 <= runtime.timeout_s < deadlines[0] <= 270


@pytest.mark.parametrize(("name", "framework"), [
    ("01_financial_system.ipynb", "strands"),
    ("02_financial_system_mixed.executed.ipynb", "strands"),
    ("03_financial_system_native_local.executed.ipynb", "native"),
])
def test_mixed_payment_routes_and_deadlines(monkeypatch, name, framework):
    notebook = json.loads((ROOT / "examples/financial_mixed" / name).read_bytes())
    code = ["".join(c["source"]) for c in notebook["cells"] if c["cell_type"] == "code"]
    setup, = (cell for cell in code if "cloud_runtime =" in cell)
    assert not run_deadlines(setup)
    monkeypatch.delenv("AGENTIC_BUDGET_FILE", raising=False)
    ns = {"toolkit": toolkit, "profile": "mixed"}
    with pytest.raises(RuntimeError, match="contador"):
        exec(setup, ns)
    # Only construct the runtimes. The runner owns transport protection during live runs.
    monkeypatch.setenv("AGENTIC_BUDGET_FILE", "offline-configuration-only")
    exec(setup, ns)
    assert ns["local_framework"] == framework
    assert ns["local_runtime"].endpoint == "http://127.0.0.1:11434/v1"
    assert ns["cloud_runtime"].endpoint == "https://ollama.com/v1"
    assert ns["cloud_runtime"].model == "gemma4:31b-cloud"
    assert ns["local_runtime"].timeout_s == 240
    runtimes = [ns[f"{stage}_runtime"] for stage in ("fee", "audit", "local", "cloud")]
    single, episodes, evaluation = [value for cell in code for value in run_deadlines(cell)]
    assert sum(runtime.timeout_s for runtime in runtimes) < single == 600
    assert episodes == evaluation == 2 * single

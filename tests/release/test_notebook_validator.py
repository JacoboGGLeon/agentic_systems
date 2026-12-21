"""Run separately from the in-process offline suite. Requires the notebook extra."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import nbformat
import pytest

import agentic_systems as sdk


@pytest.mark.parametrize("fault", [None, "cell", "shutdown"])
def test_validator_exit_status_and_isolation(tmp_path, fault):
    repo = Path(__file__).resolve().parents[2]
    project = tmp_path / "fixture"
    for name in ("pyproject.toml", "tutorials/_offline.py", "scripts/grammar_coverage_214.py",
                 "scripts/validate_learning_notebooks_214.py"):
        (project / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(repo / name, project / name)
    notebook = project / "tutorials/control.ipynb"
    cell = "from pathlib import Path\nPath('artifact.txt').write_text('control')"
    if fault == "cell":
        cell += "\nraise ValueError('cell failure')"
    nbformat.write(nbformat.v4.new_notebook(cells=[nbformat.v4.new_code_cell(cell)]), notebook)
    original = notebook.read_bytes()
    evidence = tmp_path / "evidence"
    env = dict(os.environ, AGENTIC_VALIDATION_SITE=str(Path(sdk.__file__).resolve().parents[1]),
               AGENTIC_VALIDATION_EVIDENCE=str(evidence), AGENTIC_TEST_VERSION=sdk.__version__,
               JUPYTER_RUNTIME_DIR=str(tmp_path / "runtime"), PYTHONUTF8="1")
    script = project / "scripts/validate_learning_notebooks_214.py"
    command = [sys.executable, str(script)]
    if fault == "shutdown":
        # Fail after real shutdown so the probe itself cannot orphan a kernel.
        command = [sys.executable, "-c", """
from jupyter_client import AsyncKernelManager
import runpy, sys
original = AsyncKernelManager.shutdown_kernel
async def fail_after_shutdown(self, *args, **kwargs):
    await original(self, *args, **kwargs)
    raise RuntimeError('shutdown failure')
AsyncKernelManager.shutdown_kernel = fail_after_shutdown
sys.argv.pop(0)
runpy.run_path(sys.argv[0], run_name="__main__")
""", str(script)]
    result = subprocess.run([*command, "--profile", "offline", "--no-write-source"],
                            env=env, cwd=project, capture_output=True, text=True,
                            encoding="utf-8", timeout=150)
    assert result.returncode == (1 if fault else 0), (result.stdout, result.stderr)
    report, = evidence.glob("notebook-runs/*/results.json")
    row, = json.loads(report.read_text(encoding="utf-8"))
    assert row["passed"] == (fault is None)
    assert (evidence / row["snapshot"]).exists()
    assert row["capture_schema"] == "recursive-results-memory.v2"
    if fault:
        assert f"{fault} failure" in row["error"]["message"]
    else:
        assert (evidence / row["capture"]).is_file()
    assert notebook.read_bytes() == original
    assert not (project / "artifact.txt").exists()
    assert (report.parent / "workspace/artifact.txt").read_text() == "control"

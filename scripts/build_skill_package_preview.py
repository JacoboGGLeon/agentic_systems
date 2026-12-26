"""Historical dev0 builder for the original 2.2 source snapshot only.

For consolidated RC source use scripts/build_candidate.py NEW_DIRECTORY.
Existing dev0 artifacts and their source snapshots must remain immutable.
"""
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
if 'version = "2.2.0"' not in (ROOT / "pyproject.toml").read_text(encoding="utf-8"):
    raise RuntimeError("Historical dev0 builder requires the original 2.2 source; use scripts/build_candidate.py NEW_DIRECTORY")
OUTPUT = ROOT / "evidence/skills-230/versioned-dist-reviewed"
STAGE = ROOT / "evidence/skills-230/versioned-source-reviewed"
STAGE.mkdir()  # Explicitly refuse replacing previous provenance.
for name in ("pyproject.toml", "setup.py", "MANIFEST.in", "LICENSE", "README.pypi.txt"):
    shutil.copy2(ROOT / name, STAGE / name)
for name in ("src/agentic_systems", "skills"):
    shutil.copytree(ROOT / name, STAGE / name,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"))
project = STAGE / "pyproject.toml"
project.write_text(project.read_text(encoding="utf-8").replace(
    'version = "2.2.0"', 'version = "2.3.0.dev0"', 1), encoding="utf-8")
init = STAGE / "src/agentic_systems/__init__.py"
init.write_text(init.read_text(encoding="utf-8").replace(
    '__version__ = "2.2.0"', '__version__ = "2.3.0.dev0"', 1), encoding="utf-8")
subprocess.run([sys.executable, "-m", "build", "--wheel", "--no-isolation", "--outdir", str(OUTPUT)],
               cwd=STAGE, check=True)

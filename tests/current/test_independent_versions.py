"""SDK upgrades must preserve reviewed teaching materials and resolve dependencies."""
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
import zipfile

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"


def test_learning_profile_rejects_changed_or_missing_files(tmp_path):
    profile = runpy.run_path(str(SCRIPTS / "check_learning_docs.py"))["learning_profile"]
    target, files = profile(ROOT)
    assert target == "2.2.0"
    assert ROOT / "README.md" in files
    assert ROOT / "docs/ONBOARDING_FIRST_RUN.md" not in files
    (tmp_path / "quality").mkdir()
    path = tmp_path / "quality/learning-220.json"
    path.write_bytes((ROOT / "quality/learning-220.json").read_bytes())
    with pytest.raises(ValueError, match="Missing or unsafe"):
        profile(tmp_path)
    first = next(iter(json.loads(path.read_text(encoding="utf-8"))["files"]))
    (tmp_path / first).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / first).write_bytes(b"altered")
    with pytest.raises(ValueError, match="baseline changed"):
        profile(tmp_path)
    path.write_bytes(b"{}")
    with pytest.raises(ValueError, match="manifest changed"):
        profile(tmp_path)


@pytest.mark.parametrize("sdk_only", [True, False])
def test_pip_resolves_every_requested_wheel_together(monkeypatch, tmp_path, sdk_only):
    sdk = tmp_path / "agentic_systems-2.2.1-py3-none-any.whl"
    studio = tmp_path / "agentic_systems_studio-2.2.0-py3-none-any.whl"
    sdk.touch()
    studio.touch()
    commands = []

    def record(command, *, check):
        assert check is True
        commands.append(command)

    monkeypatch.setattr(sys, "argv", ["install_candidate", str(tmp_path), "--extras", ""]
                        + (["--sdk-only"] if sdk_only else []))
    monkeypatch.setattr(subprocess, "run", record)
    runpy.run_path(str(SCRIPTS / "install_candidate.py"))["main"]()
    install, check = commands
    assert "--no-deps" not in install and str(sdk.resolve()) in install
    assert (str(studio.resolve()) in install) is not sdk_only
    assert check == [sys.executable, "-m", "pip", "check"]


@pytest.mark.parametrize("change", ["content", "missing", "extra", "scope"])
def test_resource_integrity_fails_closed(tmp_path, monkeypatch, change):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    verify = runpy.run_path(str(SCRIPTS / "seal_release_214.py"))["verify_logic"]
    wheel = tmp_path / "fixture.whl"
    name = "agentic_systems/guide.md"
    with zipfile.ZipFile(wheel, "w") as archive:
        if change != "missing":
            archive.writestr(name, b"altered" if change == "content" else b"original")
        if change == "extra":
            archive.writestr("agentic_systems/extra", b"unexpected")
    policy = {"release": "2.2.1", "reference_python_sha256": {},
              "reference_resource_sha256": {name: hashlib.sha256(b"original").hexdigest()}}
    if change != "scope":
        policy["artifact_scope"] = "sdk-only"
    with pytest.raises(ValueError, match="resource payload|independent SDK"):
        verify(wheel, policy)

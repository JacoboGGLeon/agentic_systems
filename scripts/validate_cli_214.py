"""Exercise both installed CLI entry points from outside the checkout."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile


def wheel_hashes(wheel):
    prefix = "agentic_systems/_bundled_skills/agentic-systems/"
    with ZipFile(wheel) as archive:
        return {
            name.removeprefix(prefix): hashlib.sha256(archive.read(name)).hexdigest()
            for name in archive.namelist() if name.startswith(prefix) and not name.endswith("/")
        }


def validate(wheel, cwd):
    binary = Path(sys.executable).with_name("agentic-systems.exe" if os.name == "nt" else "agentic-systems")
    env = {k: v for k, v in os.environ.items() if k not in {"PYTHONPATH", "PYTHONHOME"}}
    env.update(PYTHONUTF8="1", PYTHONNOUSERSITE="1")
    records = []

    def run(argv, expected=0):
        proc = subprocess.run(argv, cwd=cwd, env=env, capture_output=True,
                              text=True, encoding="utf-8", timeout=90)
        assert proc.returncode == expected, (argv, proc.returncode, proc.stderr)
        if expected:
            assert not proc.stdout and "agentic-systems" in proc.stderr, (argv, proc.stderr)
            assert "Traceback" not in proc.stderr
            if argv[-1] == "bad.txt":
                assert "must end in .zip" in proc.stderr
        else:
            assert proc.stdout and not proc.stderr, (argv, proc.stderr)
        records.append({"command": list(map(str, argv)), "exit": proc.returncode,
                        "stdout": proc.stdout, "stderr": proc.stderr})
        return proc.stdout.strip()

    # Resolve every attribute to catch a broken lazy export or alias.
    surface = json.loads(run([sys.executable, "-c", """
import agentic_systems as sdk, json
for name in sdk.__all__:
    getattr(sdk, name)
print(json.dumps(dict(version=sdk.__version__, public_api=sdk.__all__, path=sdk.__file__)))
"""]))
    package = Path(surface.pop("path"))
    assert package.is_relative_to(Path(sys.prefix)), package
    with ZipFile(wheel) as archive:
        for name in ("__init__.py", "cli.py", "_skill_distribution.py", "_doctor.py"):
            assert (package.parent / name).read_bytes() == archive.read(f"agentic_systems/{name}")
    hashes = wheel_hashes(wheel)
    assert "SKILL.md" in hashes

    for prefix in ([binary], [sys.executable, "-m", "agentic_systems.cli"]):
        assert run([*prefix, "version"]) == surface["version"]
        assert json.loads(run([*prefix, "api"])) == surface
        assert "doctor" in run([*prefix, "--help"])
        assert "install_argv" in run([*prefix, "doctor", "--help"])
        info = json.loads(run([*prefix, "skill", "info"]))
        assert info["source"] == "bundled" and info["sdk_version"] == surface["version"]
        assert info["files"] == hashes
        for args in ([], ["new"], ["unknown"], ["doctor", "--invalid"], ["api", "--invalid"],
                     ["skill"], ["skill", "export"], ["skill", "export", "bad.txt"]):
            run([*prefix, *args], expected=2)

    folder, target = cwd / "project with spaces", cwd / "skill with spaces.zip"
    for operation, destination in (("install", folder), ("export", target)):
        argv = [binary, "skill", operation, destination]
        assert Path(run(argv)) == destination
        run(argv, expected=2)
    installed = {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in folder.rglob("*") if p.is_file()}
    assert installed == hashes
    with ZipFile(target) as archive:
        assert archive.testzip() is None
        assert sorted(archive.namelist()) == sorted("agentic-systems/" + key for key in hashes)
        for name in archive.namelist():
            assert hashlib.sha256(archive.read(name)).hexdigest() == hashes[name.split("/", 1)[1]]
    return {"wheel": str(wheel), "cwd": str(cwd), "files": len(hashes), "runs": records}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path, help="Wheel installed in the active virtual environment")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="agentic-cli-") as tmp:
        directory = Path(tmp).resolve()
        assert not directory.is_relative_to(Path(__file__).resolve().parents[1])
        print(json.dumps(validate(args.wheel, directory), indent=2))

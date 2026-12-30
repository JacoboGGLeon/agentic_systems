"""Future isolated entry only. Never import/run this as a local experiment."""

from difflib import unified_diff
import base64
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import sys

POLICY = Path("/opt")
PROJECT = Path("/opt/project")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def tool_identity():
    import importlib.util

    if version("mutmut") != "3.10.0":
        raise RuntimeError("tool version drift")
    spec = importlib.util.find_spec("mutmut")
    root = Path(spec.origin).parent
    expected = json.loads((POLICY / "native221-mutmut.json").read_text())[
        "python_files"
    ]
    actual = {
        p.relative_to(root).as_posix(): digest(p.read_bytes())
        for p in root.rglob("*.py")
    }
    if actual != expected:
        raise RuntimeError("tool source drift")


def catalogue():
    """Only compare syntax in memory. Never write or import generated Python."""
    import libcst as cst
    from mutmut.mutation.file_mutation import mutate_file_contents
    from mutmut.mutation.diff_apply import (
        get_diff_for_mutant,
        read_original_function,
        read_mutant_function,
    )

    rows = []
    modules = {}
    for stem in ("_context", "_tools", "_doctor"):
        path = f"src/agentic_systems/{stem}.py"
        generated = mutate_file_contents(
            path,
            (PROJECT / path).read_text(),
            covered_lines=None,
            coverage_excluded_lines=None,
        )
        module = cst.parse_module(generated.code)
        if not generated.mutant_names:
            raise RuntimeError("missing module catalogue")
        modules[stem] = digest(generated.code.encode())
        for index, name in enumerate(generated.mutant_names):
            before, after = (
                cst.Module([read(module, name)]).code.strip()
                for read in (read_original_function, read_mutant_function)
            )
            diff = "\n".join(
                unified_diff(
                    before.split("\n"),
                    after.split("\n"),
                    fromfile=path,
                    tofile=path,
                    lineterm="",
                )
            )
            if index == 0 and diff != get_diff_for_mutant(
                name, source=generated.code, path=path
            ):
                raise RuntimeError("official diff drift")
            prefix = f"agentic_systems.{stem}."
            identity = name if name.startswith(prefix) else prefix + name
            rows.append({"id": identity, "diff": diff})
    return {"rows": rows, "generated_hashes": modules}


def baseline():
    import pytest

    xml = Path("/tmp/baseline.xml")
    os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    code = pytest.main(
        [
            "-q",
            "--strict-markers",
            "-p",
            "no:cacheprovider",
            "--junitxml=" + str(xml),
            "tests/current/native221",
        ]
    )
    if code != 0 or xml.stat().st_size > 1048576:
        raise RuntimeError("native baseline failed")
    return {"xml": base64.b64encode(xml.read_bytes()).decode()}


def main(reply):
    request = json.loads(sys.stdin.buffer.read(1025))
    phase = request["phase"]
    if phase not in ("baseline", "catalogue") or set(request) != {"phase", "nonce"}:
        raise RuntimeError("unexpected phase")
    sys.path.insert(0, str(POLICY))
    from native221_os import verify_os
    from native221_guard import install

    verify_os()
    tool_identity()
    os.chdir(PROJECT)
    guard = install(POLICY / (phase + ".json"))
    if guard.generation != (phase == "catalogue"):
        raise RuntimeError("incorrect guard mode")
    result = catalogue() if guard.generation else baseline()
    sdk = [
        key
        for key in sys.modules
        if key == "agentic_systems" or key.startswith("agentic_systems.")
    ]
    if guard.violations or guard.import_attempts or guard.generation == bool(sdk):
        raise RuntimeError("guard or SDK origin mismatch")
    if not guard.generation and sys.modules["agentic_systems"].__version__ != "2.2.1":
        raise RuntimeError("wrong candidate")
    encoded = json.dumps(
        dict(result, **request, guard_events=0, sdk_modules=len(sdk))
    ).encode()
    if len(encoded) > 8 * 1048576:
        raise RuntimeError("output cap")
    reply.write(encoded)


if __name__ == "__main__":
    try:
        with os.fdopen(os.dup(1), "wb") as reply:
            os.dup2(2, 1)
            main(reply)
    except BaseException:
        raise SystemExit(86) from None

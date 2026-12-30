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


def tool_identity(expected_version="3.10.0"):
    import importlib.util

    if version("mutmut") != expected_version:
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


def catalogue(coverage=None, *, review_ids=()):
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
    payload = {}
    stems = (
        ("_context", "_tools", "_doctor")
        if coverage is None
        else tuple(Path(path).stem for path in coverage)
    )
    for stem in stems:
        path = f"src/agentic_systems/{stem}.py"
        generated = mutate_file_contents(
            path,
            (PROJECT / path).read_text(),
            covered_lines=None if coverage is None else set(coverage[path]["covered"]),
            coverage_excluded_lines=None
            if coverage is None
            else set(coverage[path]["excluded"]),
        )
        module = cst.parse_module(generated.code)
        if not generated.mutant_names:
            raise RuntimeError("missing module catalogue")
        modules[stem] = digest(generated.code.encode())
        payload[stem] = base64.b64encode(generated.code.encode()).decode()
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
            if coverage is None:
                rows.append({"id": identity, "diff": diff})
            else:
                row = {"id": identity, "diff_sha256": digest(diff.encode())}
                if identity in review_ids:
                    row["review_diff"] = diff
                rows.append(row)
    return {"payload": payload, "rows": rows, "generated_hashes": modules}


def baseline(diag, tests=("tests/current/native221",)):
    from native221_offline import prepare_baseline

    diag.stage = "offline_import"
    profile = prepare_baseline(diag.guard)
    diag.stage = "pytest_import"
    import pytest

    xml = Path("/tmp/baseline.xml")
    os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    diag.stage = "pytest"
    code = pytest.main(
        [
            "-q",
            "--strict-markers",
            "-p",
            "no:cacheprovider",
            "--junitxml=" + str(xml),
            *tests,
        ],
        plugins=[diag],
    )
    diag.code = int(code)
    diag.stage = "xml" if code == 0 else "pytest"
    if code != 0 or xml.stat().st_size > 1048576:
        raise RuntimeError("native baseline failed")
    return {
        "offline_profile": profile,
        "xml": base64.b64encode(xml.read_bytes()).decode(),
    }


def run(request, diag):
    phase = request["phase"]
    campaign = phase in ("clean", "forced", "mutant")
    if phase not in ("baseline", "catalogue", "clean", "forced", "mutant") or set(
        request
    ) != ({"phase", "nonce", "identity"} if campaign else {"phase", "nonce"}):
        raise RuntimeError("unexpected phase")
    from native221_diagnostics import denial_stack
    from native221_os import verify_os
    from native221_guard import install

    diag.stage = "os"
    verify_os()
    diag.stage = "tools"
    tool_identity()
    os.chdir(PROJECT)
    diag.stage = "guard"
    guard = install(
        POLICY / ("execution.json" if campaign else phase + ".json"),
        capture_denial=denial_stack,
    )
    diag.guard = guard
    if guard.generation != (phase == "catalogue"):
        raise RuntimeError("incorrect guard mode")
    diag.stage = phase if guard.generation else "pytest_import"
    if campaign:
        from native221_probe import exercise

        result = exercise(request, diag)
    else:
        result = catalogue() if guard.generation else baseline(diag)
    diag.stage = "postcheck"
    sdk = [
        key
        for key in sys.modules
        if key == "agentic_systems" or key.startswith("agentic_systems.")
    ]
    if guard.violations or guard.import_attempts or guard.generation == bool(sdk):
        raise RuntimeError("guard or SDK origin mismatch")
    if (
        campaign
        and result["pytest_exit"] in (2, 3, 4, 5, 6)
        and "agentic_systems" not in sys.modules
    ):
        result["partial_import"] = True
    elif not guard.generation and sys.modules["agentic_systems"].__version__ != "2.2.1":
        raise RuntimeError("wrong candidate")
    diag.stage = "reply"
    encoded = json.dumps(
        dict(result, **request, guard_events=0, sdk_modules=len(sdk))
    ).encode()
    if len(encoded) > 8 * 1048576:
        raise RuntimeError("output cap")
    return encoded


def main(reply, handler=run):
    sys.path.insert(0, str(POLICY))
    from native221_diagnostics import Diagnosis, validated

    request = json.loads(sys.stdin.buffer.read(1025))
    diag = Diagnosis()
    try:
        encoded = handler(request, diag)
    except BaseException as exc:
        failure = {
            "phase": request["phase"],
            "nonce": request["nonce"],
            "failure": validated(diag.failure(exc)),
        }
        reply.write(json.dumps(failure).encode())
        raise
    reply.write(encoded)


if __name__ == "__main__":
    try:
        with os.fdopen(os.dup(1), "wb") as reply:
            os.dup2(2, 1)
            main(reply)
    except BaseException:
        raise SystemExit(86) from None

"""General campaign entry point for the isolated CPython 3.14.8 worker."""

import json
import os
from pathlib import Path
import sys

POLICY = Path("/opt")
PROJECT = POLICY / "project"
CONTROL = "test_policy_keeps_explicit_defaults_and_rejects_coercion"
TESTS = (
    "tests/current/test_configuration_contracts.py",
    "tests/current/test_contract_boundaries.py",
    "tests/current/test_results_audit.py",
    "tests/current/test_results_closeout.py",
    "tests/current/test_composite_evidence.py",
    "tests/current/test_output_validation_evidence.py",
    "tests/current/test_connection_propagation.py::test_actor_session_uses_inherited_remaining_deadline",
    "tests/current/test_configuration_remaining.py::test_artifact_preserves_all_optional_fields",
    "tests/v214_graph/test_resources.py::test_model_server_start_health_stop_with_simulated_process_only",
)
STEMS = ("_configuration", "_contracts", "_results")


def validate_request(request):
    phase = request.get("phase")
    if phase == "catalogue" and set(request) == {"phase", "nonce", "module"}:
        if request["module"] in STEMS:
            return phase
    if phase == "baseline":
        if set(request) == {"phase", "nonce"}:
            return phase
    if phase in ("clean", "forced") and set(request) == {"phase", "nonce", "identity"}:
        if request["identity"] == ("" if phase == "clean" else "fail"):
            return phase
    if (
        phase == "mutant"
        and set(request) == {"phase", "nonce", "identity"}
        and request["identity"]
    ):
        selected = json.loads((POLICY / "general221-selection.json").read_bytes())
        if isinstance(request["identity"], str) and request["identity"] in selected:
            return phase
    raise ValueError("Unexpected phase or variant outside partition")


def focal_tests():
    return json.loads((POLICY / "focal.json").read_bytes())["targets"]


def controls(request, diag):
    from native221_probe import Dispatch, ROOT, measure

    class Probe(Dispatch):
        control = CONTROL
        source = "_contracts.py"

        def __init__(self):
            super().__init__(request["identity"])
            self.current = None
            self.calls = {}
            self.mismatch = False
            self.dispatched = set()

        def pytest_runtest_setup(self, item):
            self.current = Path(item.path).stem + "::" + item.name
            super().pytest_runtest_setup(item)

        def pytest_runtest_teardown(self, item):
            self.current = None

        def started(self, code, offset):
            if not code.co_name.endswith("__mutmut_orig"):
                try:
                    before = self.hits
                    value = super().started(code, offset)
                    if self.hits > before and self.current:
                        self.dispatched.add(self.current)
                    return value
                except RuntimeError:
                    self.mismatch = True  # Fail even if a test catches the error.
                    raise
            src = Path(code.co_filename)
            if src.parent == ROOT and src.stem in STEMS and self.current:
                key = f"agentic_systems.{src.stem}." + code.co_name.removesuffix(
                    "__mutmut_orig"
                )
                self.calls.setdefault(key, set()).add(self.current)

    probe = Probe()
    phase = request["phase"]
    targets = [TESTS[0] + "::" + CONTROL]
    if phase != "forced":
        targets = focal_tests()
        if phase == "clean":
            targets = [*TESTS, *targets]
    result = measure(phase, probe, targets, diag)
    if phase == "mutant":
        result["dispatched"] = sorted(probe.dispatched)
    if probe.mismatch:
        raise RuntimeError("unexpected dispatch")
    if phase == "clean":
        result["associations"] = {k: sorted(v) for k, v in probe.calls.items()}
    return result


def run(request, diag):
    phase = validate_request(request)
    from native221_diagnostics import denial_stack
    from native221_os import verify_os
    from native221_guard import install
    from native221_worker import baseline, catalogue, tool_identity

    diag.stage = "os"
    verify_os(mutmut_version="3.8.1")
    if "MUTANT_UNDER_TEST" in os.environ:
        raise RuntimeError("Unexpected selector")
    diag.stage = "tools"
    tool_identity("3.8.1")
    os.chdir(PROJECT)
    diag.stage = "guard"
    mode = "execution" if phase in ("clean", "forced", "mutant") else phase
    guard = install(POLICY / (mode + ".json"), capture_denial=denial_stack)
    diag.guard = guard
    if guard.generation != (phase == "catalogue"):
        raise RuntimeError("Guard mode drift")
    if phase == "catalogue":
        diag.stage = "catalogue"
        path = f"src/agentic_systems/{request['module']}.py"
        coverage = json.loads((POLICY / "coverage.json").read_bytes())
        review_ids = json.loads((POLICY / "focal.json").read_bytes())["review_ids"]
        result = catalogue({path: coverage[path]}, review_ids=set(review_ids))
        result["module"] = request["module"]
    elif phase == "baseline":
        result = baseline(diag, (*TESTS, *focal_tests()))
    else:
        result = controls(request, diag)
    diag.stage = "postcheck"
    sdk = [
        n
        for n in sys.modules
        if n == "agentic_systems" or n.startswith("agentic_systems.")
    ]
    if guard.violations or guard.import_attempts or bool(sdk) == guard.generation:
        raise RuntimeError("Guard or SDK origin mismatch")
    if (
        phase == "mutant"
        and result["pytest_exit"] in (2, 3, 4, 5, 6)
        and "agentic_systems" not in sys.modules
    ):
        result["partial_import"] = True
    elif sdk and sys.modules["agentic_systems"].__version__ != "2.2.1":
        raise RuntimeError("Incorrect SDK")
    diag.stage = "reply"
    data = json.dumps(
        dict(result, **request, guard_events=0, sdk_modules=len(sdk))
    ).encode()
    if len(data) > 8 * 1048576:
        raise RuntimeError("Oversize result")
    return data


if __name__ == "__main__":
    sys.path.insert(0, str(POLICY))
    from native221_worker import main

    try:
        with os.fdopen(os.dup(1), "wb") as reply:
            os.dup2(2, 1)
            main(reply, handler=run)
    except BaseException:
        raise SystemExit(86) from None

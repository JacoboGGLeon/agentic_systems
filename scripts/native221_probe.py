"""Only inside the OS-verified container, with the SDK guard already installed."""

import base64
import json
from pathlib import Path
import os
import sys

ROOT = Path("/opt/project/src/agentic_systems")
TESTS = "tests/current/native221"
CONTROL = "test_public_fingerprint_is_canonical_compact_ordered_unicode_json"


class Dispatch:
    control = CONTROL
    source = "_context.py"

    def __init__(self, identity):
        self.identity = identity
        self.hits = 0
        self.forced = False

    def started(self, code, offset):
        if "__mutmut_" not in code.co_name or code.co_name.endswith("__mutmut_orig"):
            return sys.monitoring.DISABLE
        src = Path(code.co_filename)
        if src.parent == ROOT:
            if f"agentic_systems.{src.stem}.{code.co_name}" != self.identity:
                raise RuntimeError("unexpected mutant body")
            self.hits += 1

    def pytest_runtest_setup(self, item):
        if self.identity == "fail" and item.name == self.control:
            from mutmut.mutation.trampoline import set_mutant_under_test

            set_mutant_under_test("fail")

    def pytest_exception_interact(self, node, call, report):
        if self.identity != "fail" or call.when != "call" or node.name != self.control:
            return
        from mutmut.core import MutmutProgrammaticFailException
        from mutmut.mutation import trampoline

        exc = call.excinfo.value
        if type(exc) is not MutmutProgrammaticFailException:
            return
        tb = exc.__traceback__
        while tb.tb_next:
            tb = tb.tb_next
        frame = tb.tb_frame
        original = frame.f_locals.get("orig_func")
        self.forced = bool(
            frame.f_globals is vars(trampoline)
            and frame.f_code.co_name == "trampoline"
            and frame.f_locals.get("mutant_under_test") == "fail"
            and original
            and original.__code__.co_filename == str(ROOT / self.source)
            and original.__name__.endswith("__mutmut_orig")
        )


def exercise(request, diag):
    phase = request["phase"]
    identity = request["identity"]
    policy = json.loads(Path("/opt/native221-context.json").read_bytes())
    if not (
        (phase == "clean" and identity == "")
        or (phase == "forced" and identity == "fail")
        or (phase == "mutant" and identity in policy["selected"])
    ):
        raise ValueError("not an authorized case")
    target = TESTS
    if phase == "forced":
        target += "/test_context_memory_semantic_contracts.py::" + CONTROL
    return measure(phase, Dispatch(identity), [target], diag)


def measure(phase, probe, targets, diag):
    from native221_offline import prepare_baseline

    identity = probe.identity
    diag.stage = "offline_import"
    profile = prepare_baseline(diag.guard)
    os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    diag.stage = "pytest_import"
    import pytest
    from mutmut.mutation.trampoline import set_mutant_under_test, get_mutant_under_test

    if get_mutant_under_test() or any(
        k == "agentic_systems" or k.startswith("agentic_systems.") for k in sys.modules
    ):
        raise RuntimeError("dirty dispatch")
    monitor = sys.monitoring
    slot = monitor.COVERAGE_ID
    monitor.use_tool_id(slot, "native221")
    monitor.register_callback(slot, monitor.events.PY_START, probe.started)
    monitor.set_events(slot, monitor.events.PY_START)
    set_mutant_under_test("" if phase == "forced" else identity)
    diag.stage = "pytest"
    xml = Path("/tmp/tests.xml")
    try:
        diag.code = int(
            pytest.main(
                [
                    "-qq",
                    "--tb=no",
                    "--no-summary",
                    "--strict-markers",
                    "-p",
                    "no:cacheprovider",
                    "--junitxml=" + str(xml),
                    *targets,
                ],
                plugins=[probe, diag],
            )
        )
        if (
            get_mutant_under_test() != identity
            or monitor.get_events(slot) != monitor.events.PY_START
        ):
            raise RuntimeError("lost observation")
    finally:
        monitor.set_events(slot, 0)
        monitor.free_tool_id(slot)
    diag.stage = "xml"
    if xml.stat().st_size > 1048576:
        raise RuntimeError("oversized junit")
    return dict(
        offline_profile=profile,
        xml=base64.b64encode(xml.read_bytes()).decode(),
        hits=probe.hits,
        forced=probe.forced,
        pytest_exit=diag.code,
        failed=diag.failed,
        passed=diag.passed,
    )

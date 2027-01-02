"""Future isolated entry only. Never import/run this as a local experiment."""

import ast
import base64
import contextlib
import hashlib
from importlib.metadata import version
import io
import json
import os
from pathlib import Path
import sys

POLICY = Path("/opt/policy")
PROJECT = Path("/opt/project")
TESTS = PROJECT / "mutants/tests/mcp240"
ASYNC = False
GENERATED = 'e9a08a4178079abcf285055b7a9e8f17ed9ef5ba4b6a5c2ae96387067f133f7e'
OFFSET = 16
NODES = ('tests/mcp240/test_json_pure_contracts.py::test_canonical_bytes_sort_keys_without_ascii_escape_or_unicode_normalization',)
FORCED = 'x__json_bytes__mutmut'
PROFILE_KEY = "_mcp"
MODULE = "agentic_systems._mcp"
SOURCE = 'src/agentic_systems/_mcp.py'
ORIGIN = PROJECT / "mutants" / SOURCE
METHODS = {FORCED: ("_Client" if ASYNC else "", '_json_bytes')}


def configure():
    from mcp_focal_catalogue import NODE_BY_ID, ids_for
    global CONFIG, PILOT_IDS
    CONFIG = json.loads((POLICY / "selected4.json").read_text())
    PILOT_IDS = ids_for(PROFILE_KEY)
    if (CONFIG["module"] != PROFILE_KEY or CONFIG["tests"] != list(NODES)
            or PILOT_IDS != ('agentic_systems._mcp.x__json_bytes__mutmut_50', 'agentic_systems._mcp.x__json_bytes__mutmut_55', 'agentic_systems._mcp.x__json_bytes__mutmut_57', 'agentic_systems._mcp.x__json_bytes__mutmut_59') or NODE_BY_ID != {'agentic_systems._mcp.x__json_bytes__mutmut_50': 'tests/mcp240/test_json_pure_contracts.py::test_canonical_bytes_sort_keys_without_ascii_escape_or_unicode_normalization', 'agentic_systems._mcp.x__json_bytes__mutmut_55': 'tests/mcp240/test_json_pure_contracts.py::test_canonical_bytes_sort_keys_without_ascii_escape_or_unicode_normalization', 'agentic_systems._mcp.x__json_bytes__mutmut_57': 'tests/mcp240/test_json_pure_contracts.py::test_canonical_bytes_sort_keys_without_ascii_escape_or_unicode_normalization', 'agentic_systems._mcp.x__json_bytes__mutmut_59': 'tests/mcp240/test_json_pure_contracts.py::test_canonical_bytes_sort_keys_without_ascii_escape_or_unicode_normalization'}):
        raise RuntimeError("M21 binding mismatch")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def tool_identity():
    import importlib.util

    if version("mutmut") != "3.10.0":
        raise RuntimeError("tool version drift")
    spec = importlib.util.find_spec("mutmut")
    root = Path(spec.origin).parent
    expected = json.loads((POLICY / "tool-hashes.json").read_text())["python_files"]
    actual = {
        p.relative_to(root).as_posix(): digest(p.read_bytes())
        for p in root.rglob("*.py")
    }
    if actual != expected:
        raise RuntimeError("tool source drift")


def generate():
    # Pure official CST generation, no Pool/CLI or SDK execution.
    from mutmut.mutation.file_mutation import mutate_file_contents
    from mutmut.mutation.diff_apply import (
        get_diff_for_mutant,
        read_original_function,
        read_mutant_function,
    )
    import libcst as cst

    source = ORIGIN
    # Match the exact source bytes and generation used in the static catalogue.
    original = source.read_bytes().decode('utf8')
    generated = mutate_file_contents(
        SOURCE,
        original,
        covered_lines=None,
        coverage_excluded_lines=None,
    )
    module = cst.parse_module(generated.code)
    rows, compared = [], set()
    from mcp_focal_catalogue import digest as ast_digest, match_four, json_rows

    for name in generated.mutant_names:
        identity = name if name.startswith("agentic_systems.") else MODULE + "." + name
        if identity not in PILOT_IDS:
            continue
        before = read_original_function(module, name)
        after = read_mutant_function(module, name)
        a, b = cst.Module([before]).code.strip(), cst.Module([after]).code.strip()
        from difflib import unified_diff

        diff = "\n".join(
            unified_diff(
                a.split("\n"),
                b.split("\n"),
                fromfile=SOURCE,
                tofile=SOURCE,
                lineterm="",
            )
        )
        family = identity.rpartition(".")[2].rpartition("_")[0]
        original_ast = ast.parse(a).body[0]
        if not isinstance(original_ast, ast.FunctionDef) or not isinstance(
            ast.parse(b).body[0], ast.FunctionDef
        ):
            raise RuntimeError("expected sync JSON helper")
        original_ast.name = (
            METHODS[family][1]  # ONLY normalize pinned tool mangling, no body/signature edits.
        )
        if family not in compared:
            if (
                get_diff_for_mutant(
                    name, source=generated.code, path=SOURCE
                )
                != diff
            ):
                raise RuntimeError("official diff mismatch")
            compared.add(family)
        rows.append(
            {
                "id": identity,
                "diff": diff,
                "original_function_AST_sha256": ast_digest(original_ast),
            }
        )
    if len(rows) != len(PILOT_IDS) or {row["id"] for row in rows} != set(PILOT_IDS):
        raise RuntimeError("native candidates drift")
    selected = match_four(
        rows,
        json.loads((POLICY / "reference4.json").read_text()),
        digest(source.read_bytes()),
        PROFILE_KEY,
    )
    if compared != set(METHODS) or json_rows(selected, PROFILE_KEY) != selected:
        raise RuntimeError("official family proof incomplete")
    return {
        "status": "GENERATION_ONLY",
        "source_sha256": digest(source.read_bytes()),
        "generated_sha256": digest(generated.code.encode()),
        "generated_base64": base64.b64encode(generated.code.encode()).decode(),
        "all_current_names": list(generated.mutant_names),
        "candidate_rows": rows,
        "selected4": selected,
        "SDK_imports": 0,
    }


class BoundedText(io.StringIO):
    def write(self, value):
        if self.tell() + len(value) > 1048576:
            raise RuntimeError("test output cap")
        return super().write(value)


def owner_method(sdk, stem):
    if stem != FORCED:
        raise RuntimeError("incorrect family")
    return (sdk._Client, "_owner") if ASYNC else (sdk, "_json_bytes")


def confirm_dispatch(frame, item, identity):
    from mcp_focal_posix_guard import VerifiedSourceLoader
    from concurrent.futures import Future
    sdk = sys.modules[MODULE]
    trampoline = sys.modules["mutmut.mutation.trampoline"]
    holder, method = owner_method(sdk, FORCED)
    wrapper = frame.f_back
    caller = wrapper.f_back
    state = frame.f_locals
    original = getattr(holder, FORCED + "_orig")
    loader = sdk.__spec__.loader
    args = state["call_args"]
    if not (
        item.nodeid == NODES[0]
        and wrapper.f_code is getattr(holder, method).__code__
        and wrapper.f_locals["trampoline"].__code__ is frame.f_code
        and wrapper.f_globals is frame.f_globals is vars(trampoline)
        and frame.f_code.co_name == "trampoline"
        and state["mutant_under_test"] == trampoline.get_mutant_under_test() == identity
        and state["mutants_dict"] is getattr(sdk, "mutants_" + FORCED)
        and state["orig_func"] is state["mutants_dict"]["_mutmut_orig"] is original
        and original.__name__ == FORCED + "_orig"
        and original.__globals__ is vars(sdk)
        and original.__code__.co_filename == sdk.__file__ == str(ORIGIN)
        and type(loader) is VerifiedSourceLoader
        and loader.digest == digest(ORIGIN.read_bytes()) == GENERATED
        and caller.f_globals is item.obj.__globals__ and not state["kwargs"]
    ):
        raise RuntimeError("unverified trampoline")
    if identity != "fail":
        name = identity.rpartition(".")[2]
        target = getattr(holder, name)
        if not (state["module"] == sdk.__name__ == MODULE and state["mutant_name"] == name
                and state["mutated_func"] is state["mutants_dict"][name] is target and target is not original):
            raise RuntimeError("unverified target")
    if ASYNC and identity != "fail":
        if not (caller.f_code.co_name == "observed_owner" and caller.f_code in item.obj.__code__.co_consts
                and len(args) == 2 and args[0] is caller.f_locals["owner"].__self__
                and type(args[0]) is sdk._Client and args[1] is caller.f_locals["ready"]
                and type(args[1]) is Future):
            raise RuntimeError("unverified owner caller")
    elif caller.f_code is not item.obj.__code__:
        raise RuntimeError("unverified direct caller")
    elif ASYNC:
        if len(args) != 2 or args[0] is not caller.f_locals["probe"] or args[1] is not caller.f_locals["ready"]:
            raise RuntimeError("unverified forced owner")
    elif len(args) != 1 or type(args[0]) is not dict or set(args[0]) != {"a", "z"}:
        raise RuntimeError("unverified JSON argument")
    return dict(node=item.nodeid, original=original.__name__, source=str(ORIGIN),
                sha256=loader.digest, trampoline_sha256=digest(Path(trampoline.__file__).read_bytes()))


class ForcedOrigin:
    def __init__(self, node):
        self.records = []

    def pytest_runtest_makereport(self, item, call):
        if call.when != "call" or call.excinfo is None:
            return
        from mutmut.core import MutmutProgrammaticFailException
        if type(call.excinfo.value) is not MutmutProgrammaticFailException or self.records:
            raise RuntimeError("unexpected control")
        tb = call.excinfo.value.__traceback__
        while tb.tb_next:
            tb = tb.tb_next
        self.records.append(confirm_dispatch(tb.tb_frame, item, "fail"))


class DispatchOrigin:
    def __init__(self, identity, node):
        self.identity = identity
        self.name = identity.rpartition(".")[2]
        self.node = node
        self.records = []
        self.hits = 0
        self.invalid = False

    @contextlib.contextmanager
    def observe(self, item):
        from types import CoroutineType
        sdk = sys.modules[MODULE]
        holder, method = owner_method(sdk, FORCED)
        target = getattr(holder, self.name)
        trampoline = sys.modules["mutmut.mutation.trampoline"]
        if item.nodeid != self.node or sys.gettrace() or sys.getprofile() or threading.gettrace() or threading.getprofile():
            raise RuntimeError("observer conflict")
        frames = {}
        reached = set()
        protected = False

        def protect(event, args):
            if protected and event in ("sys.settrace", "sys.setprofile") and threading.current_thread() is threading.main_thread():
                self.invalid = True
                raise RuntimeError("observer replaced")

        def trace(frame, event, value):
            if self.invalid:
                return None
            try:
                if (ASYNC and event == "return" and frame.f_code.co_name == "trampoline"
                        and frame.f_globals is vars(trampoline) and frame.f_locals.get("mutant_name") == self.name
                        and frame.f_locals.get("mutants_dict") is getattr(sdk, "mutants_" + FORCED)):
                    proof = confirm_dispatch(frame, item, self.identity)
                    if not (type(value) is CoroutineType and not value.cr_running and value.cr_frame is not None
                            and value.cr_code is target.__code__ and not frames):
                        raise RuntimeError("wrong coroutine")
                    frames[value.cr_frame] = (proof, frame.f_back, threading.get_ident())
                if frame.f_code is not target.__code__:
                    return trace if ASYNC and frame.f_code.co_name == "trampoline" else None
                if event == "call":
                    if not ASYNC:
                        frames[frame] = (confirm_dispatch(frame.f_back, item, self.identity), frame.f_back, threading.get_ident())
                    proof, caller, tid = frames[frame]
                    if not (frame.f_back is caller and tid == threading.get_ident()
                            and frame.f_globals is target.__globals__ is vars(sdk)
                            and frame.f_code.co_filename == str(ORIGIN)
                            and frame.f_code.co_name == self.name and getattr(sdk, "mutants_" + FORCED)[self.name] is target
                            and trampoline.get_mutant_under_test() == self.identity):
                        raise RuntimeError("target mismatch")
                elif event == "line" and frame in frames and frame.f_lineno - frame.f_code.co_firstlineno == OFFSET:
                    reached.add(frame)
            except Exception:
                self.invalid = True
            return trace

        sys.addaudithook(protect)
        threading.settrace(trace)
        sys.settrace(trace)
        protected = True
        try:
            yield
        finally:
            protected = False
            if sys.gettrace() is not trace or threading.gettrace() is not trace:
                self.invalid = True
            sys.settrace(None)
            threading.settrace(None)
            self.hits = len(frames)
            if not reached or self.hits not in ((1,) if ASYNC else (1, 2)) or not reached <= frames.keys():
                self.invalid = True
            if not self.invalid:
                self.records.append(dict(next(iter(frames.values()))[0], marker=self.identity,
                                         target=self.name, reached=True, scenario=method, operation=method))
            frames.clear()
            reached.clear()


def tests(request):
    from mcp_focal_catalogue import NODE_BY_ID, json_rows
    from mutmut.mutation.trampoline import get_mutant_under_test, set_mutant_under_test
    from mutmut.runners.harness import PytestRunner

    policy = CONFIG
    action = request["action"]
    allowed = json_rows(policy["selected4"], PROFILE_KEY)
    if [row["current_id"] for row in allowed] != list(PILOT_IDS):
        raise RuntimeError("native selection drift")
    if action == "mutant":
        identity = request["current_id"]
        if identity not in {r["current_id"] for r in allowed}:
            raise RuntimeError("unselected native identity")
        nodes = [NODE_BY_ID[identity]]
    else:
        identity = "" if action == "clean" else "fail"
        nodes = policy["tests"] if action == "clean" else policy["tests"][:1]
    set_mutant_under_test(identity)
    if get_mutant_under_test() != identity:
        raise RuntimeError("initial active marker mismatch")
    os.chdir(PROJECT)
    observer = ForcedOrigin(policy["tests"][0])
    active = None

    if action == "mutant":
        import pytest

        active = DispatchOrigin(identity, nodes[0])

        class ActivePlugin:
            @pytest.hookimpl(wrapper=True)
            def pytest_runtest_call(self, item):
                with active.observe(item):
                    return (yield)

        observer = ActivePlugin()

    class ObservedRunner(PytestRunner):
        def execute_pytest(self, params, **kwargs):
            return super().execute_pytest(params, plugins=[observer], **kwargs)

    runner = PytestRunner() if action == "clean" else ObservedRunner()
    output = BoundedText()
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
        raw = (
            runner.run_clean_tests(tests=nodes)
            if action == "clean"
            else runner.run_tests(mutant_name=identity, tests=nodes)
        )
    marker = get_mutant_under_test()
    if marker != identity:
        raise RuntimeError("final active marker mismatch")
    xml = Path("/tmp/result.xml").read_bytes()
    if len(xml) > 4 * 1048576:
        raise RuntimeError("JUnit cap")
    return {
        "status": "PYTEST_RAW",
        "raw_exit": int(raw),
        "marker": marker,
        "forced_origin": observer.records if action == "forced" else [],
        "dispatch_origin": (
            [dict(active.records[0], hits=active.hits)]
            if active and active.records and not active.invalid else []
        ),
        "observer_invalid": bool(active and active.invalid),
        "xml_base64": base64.b64encode(xml).decode(),
        "captured_output_sha256": digest(output.getvalue().encode()),
    }


"""Baseline only. The guarded, offline process cannot bind IPv6 loopback."""

import importlib
import socket
import sys
import threading
from importlib.metadata import distribution
from pathlib import Path

PROFILE = "urllib3-2.8.1-offline-no-ipv6-probe"


def prepare_baseline(guard):
    if (
        guard.generation
        or guard.violations
        or threading.active_count() != 1
        or any(k == "urllib3" or k.startswith("urllib3.") for k in sys.modules)
    ):
        raise RuntimeError("unclean offline import")
    dist = distribution("urllib3")
    if dist.version != "2.8.1":
        raise RuntimeError("unexpected urllib3 version")
    # Only the capability reported during this import changes. No socket
    # operation or audit event is intercepted, suppressed or retried.
    original = socket.has_ipv6
    try:
        socket.has_ipv6 = False
        connection = importlib.import_module("urllib3.util.connection")
    finally:
        socket.has_ipv6 = original
    for name, relative in (
        ("urllib3", "urllib3/__init__.py"),
        ("urllib3.util.connection", "urllib3/util/connection.py"),
    ):
        if Path(sys.modules[name].__file__).resolve(strict=True) != Path(
            dist.locate_file(relative)
        ).resolve(strict=True):
            raise RuntimeError("urllib3 origin mismatch")
    if (
        socket.has_ipv6 is not original
        or connection.HAS_IPV6 is not False
        or guard.violations
    ):
        raise RuntimeError("unexpected offline profile")
    return PROFILE


STAGE = 81
GUARD = None

def main(reply):
    global STAGE, GUARD
    request = json.loads(sys.stdin.buffer.read(8193))
    if request["action"] not in {"generate", "clean", "forced", "mutant"}:
        raise RuntimeError("unknown action")
    tool_identity()
    os.chdir(PROJECT)
    sys.path.insert(0, str(POLICY))
    configure()
    sys.path.insert(0, str(TESTS))
    import mcp_focal_posix_guard

    STAGE = 82
    guard = mcp_focal_posix_guard.bootstrap(POLICY / "source-binding.json")
    os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    GUARD = guard
    if request["action"] == "generate":
        STAGE = 83
        result = generate()
    else:
        STAGE = 84
        profile = prepare_baseline(guard)
        STAGE = 85
        result = tests(request)
        result["offline_profile"] = profile
    STAGE = 87
    if guard.import_attempts:
        raise RuntimeError("generation SDK import attempted")
    if guard.violations:
        raise RuntimeError("guard denial is infrastructure, not a kill")
    if request["action"] == "generate" and any(
        k == "agentic_systems" or k.startswith("agentic_systems.") for k in sys.modules
    ):
        raise RuntimeError("SDK loaded during generation")
    result["nonce"] = request["nonce"]
    encoded = json.dumps(result).encode()
    if len(encoded) > 32 * 1048576:
        raise RuntimeError("envelope cap")
    reply.write(encoded)
    return result.get("raw_exit", 0)


if __name__ == "__main__":
    try:
        # Reserve the original pipe exclusively for the response. Route Python
        # and native-library stdout (including late flushes) to bounded stderr.
        with os.fdopen(os.dup(1), "wb") as reply:
            os.dup2(2, 1)
            code = main(reply)
    except BaseException:
        code = STAGE
        if GUARD is not None and GUARD.violations:
            code = {"network socket denied":91, "network/DNS denied":92,
                    "process or native-loader denied":93,"private configuration denied":94}.get(GUARD.violations[0],95)
    raise SystemExit(code)

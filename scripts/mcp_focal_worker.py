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
TESTS = PROJECT / "mutants/tests/current/native221"
# The stage09 offline profile insertion renames PROFILE to MODULE_PROFILES.
MODULE_PROFILES = {
    "_context": (
        21, 6, "xǁMemoryǁ__init____mutmut",
        "test_context_memory_contracts.py::"
        "test_remember_detaches_context_evidence_from_later_public_result_metadata_edits",
    ),
}
PREFIX = "tests/current/native221/"
CONTRACTS = PREFIX + "test_context_memory_contracts.py::"
SEMANTIC = PREFIX + "test_context_memory_semantic_contracts.py::"
DETACH = CONTRACTS + "test_remember_detaches_context_evidence_from_later_public_result_metadata_edits"
FIRST_WRITE = PREFIX + "test_memory_scope_first.py::test_first_write_in_scope_leaves_root_empty"
SNAPSHOT = SEMANTIC + "test_scoped_snapshot_revision_and_entries_refer_to_same_isolated_memory"
DEDUP = CONTRACTS + "test_dedup_is_preserved_before_revalidation_and_capacity_is_not_changed"
SCHEMA = SEMANTIC + "test_memory_record_schema_revision_context_defaults_and_failure_evidence"
CAPACITY = SEMANTIC + "test_minimal_capacity_one_accepts_one_entry_and_evicts_only_oldest"
NODE_ORDINALS = {
    DETACH: (1, 5, 16, 25, 26, 29, 35, 36, 37, 38),
    FIRST_WRITE: (2, 3),
    SNAPSHOT: (4,),
    DEDUP: (10, 11, 12),
    SCHEMA: (17, 18, 21, 22),
    CAPACITY: (39,),
}
HIT_LIMITS = {DETACH: 1, FIRST_WRITE: 1, SNAPSHOT: 3, DEDUP: 3, SCHEMA: 3, CAPACITY: 2}


def stem_for(owner, name):
    return ("xǁ" + owner + "ǁ" if owner else "x_") + name + "__mutmut"


def configure():
    from mcp_focal_catalogue import NODE_BY_ID, ids_for

    global PROFILE_KEY, MODULE, SOURCE, ORIGIN, PILOT_IDS, METHODS, FORCED, CONFIG
    CONFIG = json.loads((POLICY / "selected4.json").read_text())
    PROFILE_KEY = CONFIG["module"]
    count, total_nodes, FORCED, first = MODULE_PROFILES[PROFILE_KEY]
    MODULE = "agentic_systems." + PROFILE_KEY
    SOURCE = "src/agentic_systems/" + PROFILE_KEY + ".py"
    ORIGIN = PROJECT / "mutants" / SOURCE
    PILOT_IDS = ids_for(PROFILE_KEY)
    stem = stem_for("Memory", "remember")
    METHODS = {stem: ("Memory", "remember")}
    exact = {
        MODULE + "." + stem + "_" + str(n): node
        for node, numbers in NODE_ORDINALS.items() for n in numbers
    }
    nodes = CONFIG["tests"]
    if (
        PROFILE_KEY != "_context"
        or len(PILOT_IDS) != count
        or set(PILOT_IDS) != set(exact)
        or NODE_BY_ID != exact
        or len(nodes) != total_nodes
        or set(nodes) != set(NODE_ORDINALS)
        or nodes[0] != PREFIX + first
        or nodes[0] != DETACH
        or FORCED != stem_for("Memory", "__init__")
    ):
        raise RuntimeError("memory module or node policy mismatch")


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
    original = source.read_text()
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


def public_caller(test, item, sdk):
    """Bind the collected function, path and Memory class, including local imports."""
    package = sys.modules["agentic_systems"]
    filename = TESTS / item.nodeid.split("::", 1)[0].rpartition("/")[2]
    if not (
        item.nodeid in NODE_ORDINALS
        and test.f_code is item.obj.__code__
        and test.f_globals is item.obj.__globals__
        and Path(test.f_code.co_filename) == Path(item.path) == filename
        and package._context is sdk
        and package.Memory is sdk.Memory
    ):
        return False
    if item.nodeid == FIRST_WRITE:
        return (
            test.f_locals["Memory"] is sdk.Memory
            and test.f_locals["RunResult"] is sdk.RunResult is package.RunResult
            and test.f_locals["_context"] is sdk
            and test.f_globals.get("toolkit", package) is package
            and test.f_globals.get("semantic", sdk) is sdk
        )
    return test.f_globals["toolkit"] is package and test.f_globals["semantic"] is sdk


def owner_method(sdk, stem):
    if stem == FORCED:
        return sdk.Memory, "__init__"
    cls, method = METHODS[stem]
    return getattr(sdk, cls), method


def verify_route(frame, caller, item, sdk, trampoline, identity, index):
    """Check every call against its actual root, argument and scope in this node."""
    node = item.nodeid
    receiver = frame.f_locals["self"]
    result = frame.f_locals["result"]
    scope = sdk._memory_scope.get()
    if type(receiver) is not sdk.Memory or not 0 <= index < HIT_LIMITS[node]:
        raise RuntimeError("unexpected memory receiver or call count")
    if caller.f_code is not item.obj.__code__:
        # Only ordinal 4 delegates. Its third call is on the owned view, with
        # the changed argument None. Prove the outer active branch independently.
        if not (
            node == SNAPSHOT and index == 2
            and identity == MODULE + ".xǁMemoryǁremember__mutmut_4"
            and scope is not None and result is None
            and caller.f_code is frame.f_code
            and caller.f_globals is frame.f_globals is vars(sdk)
            and caller.f_locals["view"] is receiver
            and receiver._is_view is True
        ):
            raise RuntimeError("unexpected nested memory call")
        parent = caller.f_locals["self"]
        submitted = caller.f_locals["result"]
        dispatch = caller.f_back
        wrapper = dispatch.f_back
        test = wrapper.f_back
        state = dispatch.f_locals
        name = identity.rpartition(".")[2]
        table = sdk.mutants_xǁMemoryǁremember__mutmut
        if not (
            public_caller(test, item, sdk)
            and parent is test.f_locals["memory"] and parent is not receiver
            and type(parent) is sdk.Memory and parent._is_view is False
            and scope["views"][id(parent)] is receiver
            and type(submitted) is sdk.RunResult and submitted.execution_id == "synthetic-scoped"
            and wrapper.f_code is sdk.Memory.remember.__code__
            and wrapper.f_locals["trampoline"].__code__ is dispatch.f_code
            and wrapper.f_globals is dispatch.f_globals is vars(trampoline)
            and dispatch.f_code.co_name == "trampoline"
            and state["mutant_under_test"] == trampoline.get_mutant_under_test() == identity
            and state["module"] == MODULE and state["mutant_name"] == name
            and state["mutants_dict"] is table
            and state["orig_func"] is table["_mutmut_orig"] is sdk.Memory.xǁMemoryǁremember__mutmut_orig
            and state["mutated_func"] is table[name] is getattr(sdk.Memory, name)
            and table[name].__code__ is caller.f_code
            and len(state["call_args"]) == 2 and not state["kwargs"]
            and state["call_args"][0] is parent and state["call_args"][1] is submitted
        ):
            raise RuntimeError("unverified view delegation")
        return
    local = caller.f_locals
    if not (
        public_caller(caller, item, sdk)
        and local["memory"] is receiver and receiver._is_view is False
        and type(result) is sdk.RunResult
    ):
        raise RuntimeError("wrong memory fixture")
    if node == FIRST_WRITE:
        # _snapshot has already created the view. Neither changed branch for
        # ordinal 2 or 3 delegates to it on this first scoped write.
        view = scope["views"][id(receiver)]
        valid = (
            index == 0 and result.execution_id == "first"
            and type(view) is sdk.Memory and view is not receiver and view._is_view is True
        )
    elif node == SNAPSHOT:
        valid = (
            (index == 0 and scope is None and result.execution_id == "synthetic-root")
            or (index == 1 and scope is not None and result.execution_id == "synthetic-scoped")
        )
    else:
        names = {
            DETACH: ("result",),
            DEDUP: ("first", "first", "second"),
            SCHEMA: ("first", "first", "second"),
            CAPACITY: ("first", "second"),
        }
        valid = scope is None and result is local[names[node][index]]
    if not valid:
        raise RuntimeError("unverified memory argument or scope")


class DispatchOrigin:
    """Observe the selected Python function entering from the pinned trampoline."""

    def __init__(self, identity, node):
        self.identity, self.node = identity, node
        self.name = identity.rpartition(".")[2]
        self.records = []
        self.invalid = False
        self.hits = 0

    def capture(self, frame, item):
        from mcp_focal_posix_guard import VerifiedSourceLoader

        sdk = sys.modules[MODULE]
        trampoline = sys.modules["mutmut.mutation.trampoline"]
        origin = ORIGIN
        stem = self.name.rpartition("_")[0]
        table = getattr(sdk, "mutants_" + stem)
        owner, method = owner_method(sdk, stem)
        target = getattr(owner, self.name)
        original = getattr(owner, stem + "_orig")
        dispatch = frame.f_back
        wrapper = dispatch.f_back
        test = wrapper.f_back
        state = dispatch.f_locals
        loader = sdk.__spec__.loader
        verify_route(frame, test, item, sdk, trampoline, self.identity, self.hits)
        if not (
            item.nodeid == self.node
            and original.__name__ == stem + "_orig"
            and original.__globals__ is vars(sdk)
            and original.__code__.co_filename == str(origin)
            and wrapper.f_code is getattr(owner, method).__code__
            and wrapper.f_locals["trampoline"].__code__ is dispatch.f_code
            and wrapper.f_globals is dispatch.f_globals is vars(trampoline)
            and dispatch.f_code.co_name == "trampoline"
            and state["mutant_under_test"]
            == trampoline.get_mutant_under_test()
            == self.identity
            and state["module"] == sdk.__name__ == MODULE
            and len(state["call_args"]) == 2 and not state["kwargs"]
            and state["call_args"][0] is frame.f_locals["self"]
            and state["call_args"][1] is frame.f_locals["result"]
            and state["mutant_name"] == self.name
            and state["mutants_dict"] is table
            and state["orig_func"] is table["_mutmut_orig"] is original
            and state["mutated_func"] is table[self.name] is target
            and target is not original
            and frame.f_code is target.__code__
            and frame.f_code.co_name == target.__name__ == self.name
            and frame.f_globals is target.__globals__ is vars(sdk)
            and frame.f_code.co_filename == sdk.__file__ == str(origin)
            and type(loader) is VerifiedSourceLoader
            and loader.digest == digest(origin.read_bytes())
        ):
            raise RuntimeError("unverified active dispatch")
        return {
            "node": item.nodeid,
            "marker": self.identity,
            "target": target.__name__,
            "original": original.__name__,
            "source": str(origin),
            "sha256": loader.digest,
            "trampoline_sha256": digest(Path(trampoline.__file__).read_bytes()),
        }

    @contextlib.contextmanager
    def observe(self, item):
        if (
            sys.getprofile() is not None
            or sys.gettrace() is not None
            or item.nodeid != self.node
        ):
            raise RuntimeError("unexpected profiler or node")

        protected = False

        def protect(event, args):
            if protected and event in {"sys.setprofile", "sys.settrace"}:
                self.invalid = True
                raise PermissionError("active observer replacement denied")

        def on_call(frame, event, arg):
            if event == "call" and frame.f_code.co_name == self.name:
                try:
                    if self.invalid:
                        return
                    record = self.capture(frame, item)
                    if self.records:
                        if self.records[0] != record or self.hits >= HIT_LIMITS[self.node]:
                            raise RuntimeError("inconsistent or excessive active dispatch")
                    else:
                        self.records.append(record)
                    self.hits += 1
                except Exception:
                    # Never turn an observer exception into a test failure.
                    self.invalid = True

        sys.addaudithook(protect)
        sys.setprofile(on_call)
        protected = True
        try:
            yield
        finally:
            protected = False
            installed = sys.getprofile() is on_call
            sys.setprofile(None)
            if not installed or (self.node == SNAPSHOT and self.hits not in (0, 3)):
                self.invalid = True


def forced_arguments(item, state, sdk):
    args, kwargs = state["call_args"], state["kwargs"]
    return (
        item.nodeid == DETACH and len(args) == 1
        and type(args[0]) is sdk.Memory
        and kwargs == {"capacity": 2} and type(kwargs["capacity"]) is int
    )


class ForcedOrigin:
    """Observe the actual call exception before pytest formats or clears its frames."""

    def __init__(self, node):
        self.node = node
        self.records = []

    def pytest_runtest_makereport(self, item, call):
        if call.when != "call" or call.excinfo is None:
            return
        from mutmut.core import MutmutProgrammaticFailException
        from mcp_focal_posix_guard import VerifiedSourceLoader

        exc = call.excinfo.value
        if type(exc) is not MutmutProgrammaticFailException:
            return
        frames = []
        tb = exc.__traceback__
        while tb is not None:
            frames.append(tb.tb_frame)
            tb = tb.tb_next
        test, wrapper, dispatch = frames[-3:]
        sdk = sys.modules[MODULE]
        trampoline = sys.modules["mutmut.mutation.trampoline"]
        origin = ORIGIN
        owner, method = owner_method(sdk, FORCED)
        original = dispatch.f_locals["orig_func"]
        loader = sdk.__spec__.loader
        if not (
            not self.records
            and item.nodeid == self.node
            and public_caller(test, item, sdk)
            and forced_arguments(item, dispatch.f_locals, sdk)
            and wrapper.f_code is getattr(owner, method).__code__
            and wrapper.f_locals["trampoline"].__code__ is dispatch.f_code
            and wrapper.f_globals is dispatch.f_globals is vars(trampoline)
            and dispatch.f_code.co_name == "trampoline"
            and dispatch.f_locals["mutant_under_test"] == trampoline.get_mutant_under_test() == "fail"
            and dispatch.f_locals["mutants_dict"]["_mutmut_orig"] is original
            and dispatch.f_locals["mutants_dict"] is getattr(sdk, "mutants_" + FORCED)
            and original is getattr(owner, FORCED + "_orig")
            and original.__name__ == FORCED + "_orig"
            and original.__globals__ is vars(sdk)
            and original.__code__.co_filename == sdk.__file__ == str(origin)
            and type(loader) is VerifiedSourceLoader
            and loader.digest == digest(origin.read_bytes())
        ):
            raise RuntimeError("unverified forced dispatch")
        self.records.append(
            {
                "node": item.nodeid,
                "original": original.__name__,
                "source": str(origin),
                "sha256": loader.digest,
                "trampoline_sha256": digest(Path(trampoline.__file__).read_bytes()),
            }
        )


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

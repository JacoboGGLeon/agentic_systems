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
MODULE_PROFILES = {
    "_mcp": (
        29, 3, "x__profile_session__mutmut",
        "test_session_async.py::"
        "test_unlisted_refresh_is_single_and_warning_matches_sdk",
    ),
}
PREFIX = "tests/current/native221/"
UNLISTED = PREFIX + MODULE_PROFILES["_mcp"][3]
MISSING = PREFIX + "test_session_async.py::test_declared_missing_requires_exact_sdk_failure"
VALID = PREFIX + "test_session_async.py::test_https_tuple_keeps_schema_and_result"
NODES = (UNLISTED, MISSING, VALID)
ORDINALS = tuple(range(2, 31))
VALIDATOR = "_validate_tool_result"


def expected_node(n):
    if 2 <= n <= 13:
        return UNLISTED
    if n in (15, 18, 19, 20, 21):
        return MISSING
    if n in (14, 16, 17) or 22 <= n <= 30:
        return VALID
    raise RuntimeError("unknown nested validation ordinal")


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
    METHODS = {FORCED: (None, "_profile_session")}
    exact = {MODULE + "." + FORCED + "_" + str(n): expected_node(n) for n in ORDINALS}
    nodes = CONFIG["tests"]
    if (
        PROFILE_KEY != "_mcp"
        or len(PILOT_IDS) != count
        or tuple(PILOT_IDS) != tuple(exact)
        or NODE_BY_ID != exact
        or len(nodes) != total_nodes
        or nodes != list(NODES)
        or nodes[0] != PREFIX + first
        or FORCED != "x__profile_session__mutmut"
    ):
        raise RuntimeError("session factory module or node policy mismatch")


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
    """The direct caller is the one coroutine defined by the collected test."""
    from types import CodeType

    outer = item.obj.__code__
    checks = [
        code for code in outer.co_consts
        if isinstance(code, CodeType) and code.co_name == "check"
    ]
    return (
        item.nodeid in NODES
        and len(checks) == 1 and test.f_code is checks[0]
        and test.f_code.co_qualname == outer.co_qualname + ".<locals>.check"
        and test.f_globals is item.obj.__globals__
        and Path(test.f_code.co_filename) == Path(outer.co_filename)
        == Path(item.path) == TESTS / "test_session_async.py"
        and test.f_globals["bridge"] is sdk
        and sys.modules["agentic_systems"]._mcp is sdk
        and sdk.__name__ == MODULE
    )


def owner_method(sdk, stem):
    if stem != FORCED:
        raise RuntimeError("unexpected factory stem")
    return sdk, METHODS[stem][1]


def factory_arguments(test, state, node):
    """The unlisted case omits all options. The others opt into Draft 7."""

    args, kwargs = state["call_args"], state["kwargs"]
    local = test.f_locals
    return (
        len(args) == 2
        and args[0] is local["read"] and args[1] is local["write"]
        and args[0] is not args[1] and args[0] is not None and args[1] is not None
        and (
            kwargs == {} if node == UNLISTED else
            set(kwargs) == {"allow_draft7"} and kwargs["allow_draft7"] is True
        )
    )


def verify_route(frame, test, item, sdk, identity, index):
    """Require the running pytest function, its nested check and actual binding."""
    outer = test.f_back
    while outer is not None and outer.f_code is not item.obj.__code__:
        outer = outer.f_back
    if not (
        index == 0
        and identity in PILOT_IDS
        and public_caller(test, item, sdk)
        and outer is not None
        and outer.f_globals is item.obj.__globals__
        and outer.f_locals["check"].__code__ is test.f_code
        and factory_arguments(test, frame.f_back.f_locals, item.nodeid)
        and frame.f_locals["read"] is test.f_locals["read"]
        and frame.f_locals["write"] is test.f_locals["write"]
        and frame.f_locals["read_timeout_seconds"] is None
        and frame.f_locals["allow_draft7"] is (item.nodeid != UNLISTED)
    ):
        raise RuntimeError("unverified factory arguments or caller")


class DispatchOrigin:
    """Observe the selected Python function entering from the pinned trampoline."""

    def __init__(self, identity, node):
        self.identity, self.node = identity, node
        self.name = identity.rpartition(".")[2]
        self.records = []
        self.invalid = False
        self.hits = 0
        self.factory = self.caller = self.session = self.method_code = self.coroutine = None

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
        verify_route(frame, test, item, sdk, self.identity, self.hits)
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
            and original.__kwdefaults__["allow_draft7"] is False
            and target.__kwdefaults__["allow_draft7"] is False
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

    def bind_session(self, frame, value):
        """The returned class and coroutine must belong to this exact factory."""
        from inspect import CO_COROUTINE
        from types import CodeType, FunctionType

        sdk = sys.modules[MODULE]
        cls = type(value)
        method = vars(cls)[VALIDATOR]
        class_code, = (
            co for co in frame.f_code.co_consts
            if isinstance(co, CodeType) and co.co_name == "ProfileSession"
        )
        code, = (
            co for co in class_code.co_consts
            if isinstance(co, CodeType) and co.co_name == VALIDATOR
        )
        if not (
            frame is self.factory and self.session is None
            and cls is frame.f_locals["ProfileSession"]
            and cls.__module__ == MODULE
            and cls.__qualname__ == self.name + ".<locals>.ProfileSession"
            and type(method) is FunctionType
            and method.__globals__ is vars(sdk)
            and method.__code__ is code and code.co_flags & CO_COROUTINE
            and code.co_filename == str(ORIGIN)
            and code.co_qualname == cls.__qualname__ + "." + VALIDATOR
            and value._read_stream is self.caller.f_locals["read"]
            and value._write_stream is self.caller.f_locals["write"]
            and value._session_read_timeout_seconds is None
        ):
            raise RuntimeError("unverified returned session or validation code")
        self.session, self.method_code = value, code

    def observe_method(self, frame, item):
        """A resume of the same coroutine frame is not another invocation."""
        if self.coroutine is not None:
            if frame is not self.coroutine:
                raise RuntimeError("duplicate nested validation")
            return
        sdk = sys.modules[MODULE]
        trampoline = sys.modules["mutmut.mutation.trampoline"]
        caller = frame.f_back
        local = frame.f_locals
        result = local["result"]
        if not (
            self.session is not None and self.hits == 0
            and frame.f_code is self.method_code and frame.f_globals is vars(sdk)
            and trampoline.get_mutant_under_test() == self.identity
            and caller is self.caller and public_caller(caller, item, sdk)
            and item.nodeid == self.node
            and local["self"] is self.session is caller.f_locals["session"]
            and type(local["name"]) is str and local["name"] == "quote"
            and type(result) is caller.f_globals["types"].CallToolResult
            and result.content == [] and result.isError is False
            and self.session.list_tools is caller.f_locals["refresh"]
        ):
            raise RuntimeError("unverified nested validation")
        cache = self.session._tool_output_schemas
        if self.node == UNLISTED:
            valid = "quote" not in cache and result.structuredContent is None
        elif self.node == MISSING:
            valid = (
                cache["quote"] == {"type": "object"}
                and result is caller.f_locals["result"] and result.structuredContent is None
            )
        else:
            valid = (
                self.node == VALID and cache["quote"] is caller.f_locals["schema"]
                and cache["quote"] == caller.f_locals["before"]
                and cache["quote"]["$schema"] == "https://json-schema.org/draft-07/schema#"
                and result is caller.f_locals["result"]
                and result.structuredContent == {"line": [6, "pieza"]}
            )
        if not valid:
            raise RuntimeError("unexpected nested validation inputs")
        self.coroutine = frame
        self.hits = 1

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
            if self.invalid or event not in ("call", "return"):
                return
            try:
                if event == "return":
                    if frame is self.factory:
                        self.bind_session(frame, arg)
                elif frame.f_code.co_name == self.name:
                    if self.records or self.factory is not None:
                        raise RuntimeError("duplicate factory dispatch")
                    self.records.append(self.capture(frame, item))
                    self.factory = frame
                    self.caller = frame.f_back.f_back.f_back
                elif (
                    frame.f_code.co_name == VALIDATOR
                    and frame.f_code.co_filename == str(ORIGIN)
                ):
                    # The original MCP ClientSession super-method shares this
                    # name, but has its own code and belongs to another file.
                    self.observe_method(frame, item)
            except Exception:
                # Observer errors invalidate evidence and never fail a test.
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
            if (
                not installed or self.hits != 1 or len(self.records) != 1
                or self.factory is None or self.caller is None or self.session is None
                or self.method_code is None or self.coroutine is None
            ):
                self.invalid = True
            if self.invalid:
                self.hits = 0
            # Release strong references once all events have been observed.
            self.factory = self.caller = self.session = self.method_code = self.coroutine = None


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
            and item.nodeid == self.node == UNLISTED
            and public_caller(test, item, sdk)
            and any(
                f.f_code is item.obj.__code__
                and f.f_globals is item.obj.__globals__
                and f.f_locals["check"].__code__ is test.f_code
                for f in frames[:-3]
            )
            and factory_arguments(test, dispatch.f_locals, item.nodeid)
            and original.__kwdefaults__["allow_draft7"] is False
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

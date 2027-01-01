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
# The module, generation universe and forced control must agree independently.
MODULE_PROFILES = {
    "_context": (
        51, 14, "xǁMemoryǁ__init____mutmut",
        "test_context_memory_semantic_contracts.py::"
        "test_memory_capacity_rejects_non_positive_or_non_integer_declarations[-1]",
    ),
    "_doctor": (
        23, 8, "x__probe__mutmut",
        "test_doctor_dependency_contracts.py::"
        "test_probe_distinguishes_distribution_import_and_version_and_gives_safe_repair"
        "[None-False-None-missing-False]",
    ),
    "_tools": (
        92, 24, "x_load_skill__mutmut",
        "test_native_adaptation_contracts.py::test_reject_non_path_before_module_registration",
    ),
}
FAMILIES = {
    "_context": {
        "": ("_encode", "_scope_context"),
        "Context": ("__init__",),
        "Memory": ("__init__", "remember", "_snapshot", "_view_in"),
    },
    "_doctor": {"": ("_probe", "_requirements")},
    "_tools": {
        "": ("load_skill", "skill", "tool"),
        "_Skill": ("inspect", "_to_engine"),
        "_Tool": ("__call__", "_to_engine", "inspect", "run"),
    },
}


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
    METHODS = {
        stem_for(owner, method): (owner, method)
        for owner, methods in FAMILIES[PROFILE_KEY].items()
        for method in methods
    }
    nodes = CONFIG["tests"]
    if (
        len(PILOT_IDS) != len(set(PILOT_IDS))
        or len(PILOT_IDS) != count
        or any(i.rpartition(".")[0] != MODULE for i in PILOT_IDS)
        or {i.rpartition(".")[2].rpartition("_")[0] for i in PILOT_IDS} != set(METHODS)
        or len(nodes) != total_nodes
        or set(nodes) != {NODE_BY_ID[key] for key in PILOT_IDS}
        or nodes[0] != "tests/current/native221/" + first
    ):
        raise RuntimeError("module or node policy mismatch")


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
    """Exact collected function and file, plus its actual bound module."""
    filename = TESTS / item.nodeid.split("::", 1)[0].rpartition("/")[2]
    if not (
        test.f_code is item.obj.__code__
        and test.f_globals is item.obj.__globals__
        and Path(test.f_code.co_filename) == Path(item.path) == filename
        and getattr(sys.modules["agentic_systems"], PROFILE_KEY) is sdk
    ):
        return False
    if PROFILE_KEY == "_doctor":
        return test.f_globals["doctor"] is sdk
    if test.f_globals["toolkit"] is not sys.modules["agentic_systems"]:
        return False
    return PROFILE_KEY != "_context" or test.f_globals["semantic"] is sdk


def owner_method(sdk, stem):
    cls, method = METHODS[stem]
    return (getattr(sdk, cls) if cls else sdk), method


def outer_call(body, sdk, trampoline, identity, cls, method):
    """Peel one specific enclosing SDK call, including its trampoline if generated."""
    owner = getattr(sdk, cls) if cls else sdk
    func = getattr(owner, method)
    if isinstance(func, property):
        func = func.fget
    if body.f_globals is not vars(sdk) or body.f_code.co_filename != str(ORIGIN):
        raise RuntimeError("unverified enclosing source")
    stem = stem_for(cls, method)
    if not hasattr(sdk, "mutants_" + stem):
        if body.f_code is not func.__code__:
            raise RuntimeError("unverified enclosing function")
        return body.f_back
    dispatch = body.f_back
    wrapper = dispatch.f_back
    state = dispatch.f_locals
    table = getattr(sdk, "mutants_" + stem)
    original = getattr(owner, stem + "_orig")
    name = identity.rpartition(".")[2]
    active = table.get(name)
    target = original if active is None else active
    if not (
        wrapper.f_code is func.__code__
        and wrapper.f_locals["trampoline"].__code__ is dispatch.f_code
        and wrapper.f_globals is dispatch.f_globals is vars(trampoline)
        and dispatch.f_code.co_name == "trampoline"
        and state["mutant_under_test"] == identity
        and state["module"] == MODULE
        and state["mutant_name"] == name
        and state["mutants_dict"] is table
        and state["orig_func"] is table["_mutmut_orig"] is original
        and state["mutated_func"] is active
        and body.f_code is target.__code__
        and target.__globals__ is vars(sdk)
    ):
        raise RuntimeError("unverified enclosing dispatch")
    return wrapper.f_back


def declaration_caller(decorate, frame, item, sdk, trampoline, identity):
    """Require the same object and function through direct and decorator forms."""
    original = sdk.x_tool__mutmut_orig
    instance = frame.f_locals["self"]
    fn = decorate.f_locals["fn"]
    if not (
        decorate.f_code.co_name == "decorate"
        and any(c is decorate.f_code for c in original.__code__.co_consts)
        and decorate.f_globals is vars(sdk)
        and decorate.f_locals["result"] is instance
        and type(instance) is sdk._Tool
        and instance._function is fn
        and any(c is fn.__code__ for c in item.obj.__code__.co_consts)
    ):
        raise RuntimeError("unverified native declaration")
    body = decorate.f_back
    if body.f_code is item.obj.__code__:
        # @toolkit.tool(...) returns decorate before the function is declared.
        if fn.__name__ != "quote" or frame.f_locals["context"] is not None:
            raise RuntimeError("wrong decorator instance")
        return body
    if body.f_locals["function"] is not fn:
        raise RuntimeError("wrong native declaration function")
    test = outer_call(body, sdk, trampoline, identity, "", "tool")
    if fn.__name__ not in {"incompatible", "positional", "untyped"} or test.f_locals[fn.__name__] is not fn:
        raise RuntimeError("wrong test binding")
    return test


def graph_caller(caller, item):
    """Never infer a caller from the marker or from another thread."""
    from mcp_focal_posix_guard import VerifiedSourceLoader

    for _ in range(128):
        if caller.f_code is item.obj.__code__:
            return caller
        if (
            caller.f_globals is item.obj.__globals__
            and caller.f_code.co_name == "price"
            and any(c is caller.f_code for c in item.obj.__code__.co_consts)
        ):
            caller = caller.f_back
            continue
        name = caller.f_globals["__name__"]
        module = sys.modules[name]
        if not (
            vars(module) is caller.f_globals
            and module.__file__ == caller.f_code.co_filename
            and (
                (name.startswith("agentic_systems.") and type(module.__spec__.loader) is VerifiedSourceLoader)
                or name.startswith(("langgraph.", "langchain_core."))
            )
        ):
            raise RuntimeError("unverified graph frame")
        caller = caller.f_back
    raise RuntimeError("graph frame limit")


def verify_route(frame, caller, item, sdk, trampoline, identity, cls, method):
    """Admit only the reviewed paths from the observed branch back to this node."""
    receiver = frame.f_locals.get("self")
    if cls and not isinstance(receiver, getattr(sdk, cls)):
        raise RuntimeError("wrong native method receiver")
    direct = caller.f_code is item.obj.__code__
    route = (cls, method)
    if route == ("_Tool", "__call__") and not direct:
        caller = graph_caller(caller, item)
    elif route == ("_Tool", "_to_engine") and not direct and caller.f_code.co_name == "decorate":
        caller = declaration_caller(caller, frame, item, sdk, trampoline, identity)
    elif not direct:
        paths = {
            ("", "_encode"): (("Context", "__init__"), ("Context", "fingerprint")),
            ("Context", "__init__"): (("", "_scope_context"),),
            ("Memory", "_view_in"): (("Memory", "_view_in"), ("Memory", "read"), ("Memory", "remember")),
            ("Memory", "_snapshot"): (("Memory", "_snapshot"),),
            ("", "_requirements"): (("", "report"),),
            ("_Tool", "_to_engine"): (("_Tool", "run"),),
            ("_Tool", "inspect"): (("_Skill", "inspect"),),
        }
        for _ in range(12):
            if caller.f_code is item.obj.__code__:
                break
            candidates = [
                (owner, func) for owner, func in paths[route]
                if caller.f_code.co_name in {
                    func, stem_for(owner, func) + "_orig", identity.rpartition(".")[2]
                } and (
                    caller.f_code.co_name != identity.rpartition(".")[2] or (owner, func) == route
                )
            ]
            (owner, func), = candidates
            if owner == "_Tool" and caller.f_locals["self"] is not receiver:
                raise RuntimeError("wrong enclosing Tool")
            if owner == "_Skill" and not any(t is receiver for t in caller.f_locals["self"].tools):
                raise RuntimeError("wrong nested Tool")
            caller = outer_call(caller, sdk, trampoline, identity, owner, func)
    if not public_caller(caller, item, sdk):
        raise RuntimeError("unverified native caller")
    local = caller.f_locals
    if PROFILE_KEY == "_tools":
        toolkit = caller.f_globals["toolkit"]
        if not cls and getattr(toolkit, method) is not getattr(sdk, method):
            raise RuntimeError("public API drift")
        if method == "load_skill":
            arg = frame.f_locals["path"]
            if "tmp_path" in item.funcargs:
                valid = arg is item.funcargs["tmp_path"]
            elif "root" in local:
                valid = arg is local["root"]
            else:
                valid = type(arg) is object
            if not valid:
                raise RuntimeError("wrong skill fixture")
        if method == "tool":
            fn = frame.f_locals["function"]
            if not any(local.get(k) is fn for k in ("callable_", "identity", "quote", "documented", "bare")):
                raise RuntimeError("wrong tool fixture")
            if "callable_" in local and frame.f_locals["name"] not in (None, "named-quote"):
                raise RuntimeError("wrong anonymous declaration")
        if cls == "_Skill" and receiver is not local["declared"]:
            raise RuntimeError("wrong Skill instance")
        if cls == "_Tool" and method != "_to_engine" and not any(
            local.get(k) is receiver for k in ("quote", "operation")
        ):
            raise RuntimeError("wrong Tool instance")
        if cls == "_Tool" and method == "_to_engine" and "quote" in local and receiver is not local["quote"]:
            raise RuntimeError("wrong decorated Tool")
    if PROFILE_KEY == "_context":
        toolkit = caller.f_globals["toolkit"]
        if cls and getattr(toolkit, cls) is not getattr(sdk, cls):
            raise RuntimeError("wrong public context class")
        if cls == "Memory" and method in {"remember", "_snapshot"} and direct:
            if local["memory"] is not receiver:
                raise RuntimeError("wrong Memory instance")
        if cls == "Context" and type(receiver) is not sdk.Context and type(receiver) is not local["PriorDefaults"]:
            raise RuntimeError("wrong Context type")


def dispatch_limit(identity):
    """Static upper bounds on repeated calls in the selected node, not expected hits."""
    stem, _, ordinal = identity.rpartition(".")[2].rpartition("_")
    method = METHODS[stem]
    number = int(ordinal)
    if method == ("", "_encode"):
        return 6
    if method == ("Context", "__init__") and number in (42, 43, 51, 52):
        return 3
    if method == ("Memory", "_view_in"):
        return 64
    if method == ("Memory", "_snapshot"):
        return 2
    if method == ("Memory", "remember"):
        return 2 if number in (6, 7, 8, 9) else 3
    if method == ("", "skill") and number in (15, 16, 17, 18, 21):
        return 2
    if method == ("", "tool") and number in (25, 26, 27, 28, 30, 37, 38, 39, 40):
        return 2
    if method == ("_Tool", "_to_engine") and number in (58, 59, 67, 70, 73, 76):
        return 3
    if method == ("_Tool", "inspect") and number in (5, 6, 7):
        return 5
    return 1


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
        verify_route(frame, test, item, sdk, trampoline, self.identity, *METHODS[stem])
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
                        if self.records[0] != record or self.hits >= dispatch_limit(self.identity):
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
            if not installed:
                self.invalid = True


def forced_arguments(item, state, sdk):
    args, kwargs = state["call_args"], state["kwargs"]
    if len(args) != 1:
        return False
    if PROFILE_KEY == "_context":
        return (
            type(args[0]) is sdk.Memory and item.funcargs["capacity"] == -1
            and kwargs == {"capacity": -1}
        )
    if PROFILE_KEY == "_doctor":
        return (
            item.funcargs["installed"] is None and item.funcargs["present"] is False
            and item.funcargs["error"] is None and item.funcargs["status"] == "missing"
            and item.funcargs["version_ok"] is False
            and args[0].name == "fixture-demo" and not kwargs
        )
    return type(args[0]) is object and not kwargs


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

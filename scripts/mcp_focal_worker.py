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
MODULE = "agentic_systems._tools"
SOURCE = "src/agentic_systems/_tools.py"
ORIGIN = PROJECT / "mutants" / SOURCE
TESTS = PROJECT / "mutants/tests/current/native221"
FAMILIES = {
    "x_load_skill__mutmut": "load_skill",
    "x_tool__mutmut": "tool",
    "xǁ_Toolǁ_to_engine__mutmut": "_to_engine",
}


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
    from mcp_focal_catalogue import PILOT_IDS, digest as ast_digest, match_four, json_rows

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
        family = FAMILIES[identity.rpartition(".")[2].rpartition("_")[0]]
        original_ast = ast.parse(a).body[0]
        original_ast.name = (
            family  # ONLY normalize pinned tool mangling, no body/signature edits.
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
    if len(rows) != 6 or {row["id"] for row in rows} != set(PILOT_IDS):
        raise RuntimeError("six native candidates required")
    selected = match_four(
        rows,
        json.loads((POLICY / "reference4.json").read_text()),
        digest(source.read_bytes()),
    )
    if len(compared) != 3 or json_rows(selected) != selected:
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


def public_caller(test, item, sdk, method):
    """Require the exact test function, file and public binding for this call."""
    toolkit = test.f_globals["toolkit"]
    filename = TESTS / item.nodeid.split("::", 1)[0].rpartition("/")[2]
    return (
        test.f_code is item.obj.__code__
        and test.f_globals is item.obj.__globals__
        and Path(test.f_code.co_filename) == Path(item.path) == filename
        and toolkit is sys.modules["agentic_systems"]
        and toolkit._tools is sdk
        and getattr(toolkit, method) is getattr(sdk, method)
    )


def declaration_caller(decorate, frame, sdk, trampoline, identity):
    """Trace _Tool._to_engine through the unmutated public tool decorator."""
    original = sdk.x_tool__mutmut_orig
    body = decorate.f_back
    dispatch = body.f_back
    wrapper = dispatch.f_back
    state = dispatch.f_locals
    instance = frame.f_locals["self"]
    if not (
        decorate.f_code.co_name == "decorate"
        and decorate.f_code in original.__code__.co_consts
        and decorate.f_globals is body.f_globals is vars(sdk)
        and decorate.f_locals["result"] is instance
        and type(instance) is sdk._Tool
        and instance._function is decorate.f_locals["fn"] is body.f_locals["function"]
        and body.f_code is original.__code__
        and wrapper.f_code is sdk.tool.__code__
        and wrapper.f_locals["trampoline"].__code__ is dispatch.f_code
        and wrapper.f_globals is dispatch.f_globals is vars(trampoline)
        and dispatch.f_code.co_name == "trampoline"
        and state["mutant_under_test"] == identity
        and state["module"] == MODULE
        and state["mutant_name"] == identity.rpartition(".")[2]
        and state["mutants_dict"] is sdk.mutants_x_tool__mutmut
        and state["orig_func"] is state["mutants_dict"]["_mutmut_orig"] is original
        and state["mutated_func"] is None
        and state["mutant_name"] not in state["mutants_dict"]
    ):
        raise RuntimeError("unverified native declaration")
    test = wrapper.f_back
    if instance._function is not test.f_locals["incompatible"]:
        raise RuntimeError("wrong native declaration function")
    return test


class DispatchOrigin:
    """Observe the selected Python function entering from the pinned trampoline."""

    def __init__(self, identity, node):
        self.identity, self.node = identity, node
        self.name = identity.rpartition(".")[2]
        self.records = []
        self.invalid = False

    def capture(self, frame, item):
        from mcp_focal_posix_guard import VerifiedSourceLoader

        sdk = sys.modules[MODULE]
        trampoline = sys.modules["mutmut.mutation.trampoline"]
        origin = ORIGIN
        stem = self.name.rpartition("_")[0]
        table = getattr(sdk, "mutants_" + stem)
        method = FAMILIES[stem]
        owner = sdk._Tool if method == "_to_engine" else sdk
        target = getattr(owner, self.name)
        original = getattr(owner, stem + "_orig")
        dispatch = frame.f_back
        wrapper = dispatch.f_back
        test = wrapper.f_back
        state = dispatch.f_locals
        loader = sdk.__spec__.loader
        if method == "_to_engine":
            test = declaration_caller(test, frame, sdk, trampoline, self.identity)
        elif method == "load_skill":
            if frame.f_locals["path"] is not item.funcargs["tmp_path"]:
                raise RuntimeError("wrong skill fixture")
        elif (
            frame.f_locals["function"] is not test.f_locals["callable_"]
            or frame.f_locals["name"] is not None
        ):
            raise RuntimeError("wrong anonymous tool declaration")
        if not (
            item.nodeid == self.node
            and public_caller(test, item, sdk, "tool" if owner is not sdk else method)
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
                    if self.records:
                        raise RuntimeError("duplicate active dispatch")
                    self.records.append(self.capture(frame, item))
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
        original = dispatch.f_locals["orig_func"]
        loader = sdk.__spec__.loader
        if not (
            not self.records
            and item.nodeid == self.node
            and item.funcargs["with_init"] is False
            and public_caller(test, item, sdk, "load_skill")
            and wrapper.f_code is sdk.load_skill.__code__
            and wrapper.f_locals["trampoline"].__code__ is dispatch.f_code
            and wrapper.f_globals is dispatch.f_globals is vars(trampoline)
            and dispatch.f_code.co_name == "trampoline"
            and dispatch.f_locals["mutant_under_test"] == trampoline.get_mutant_under_test() == "fail"
            and dispatch.f_locals["call_args"][0] is item.funcargs["tmp_path"]
            and dispatch.f_locals["mutants_dict"]["_mutmut_orig"] is original
            and dispatch.f_locals["mutants_dict"] is sdk.mutants_x_load_skill__mutmut
            and original is sdk.x_load_skill__mutmut_orig
            and original.__name__ == "x_load_skill__mutmut_orig"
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
    from mcp_focal_catalogue import PILOT_IDS, NODE_BY_ID, json_rows
    from mutmut.mutation.trampoline import get_mutant_under_test, set_mutant_under_test
    from mutmut.runners.harness import PytestRunner

    policy = json.loads((POLICY / "selected4.json").read_text())
    action = request["action"]
    allowed = json_rows(policy["selected4"])
    expected = list(dict.fromkeys(NODE_BY_ID[key] for key in PILOT_IDS))
    if (
        len(allowed) != 6
        or [row["current_id"] for row in allowed] != list(PILOT_IDS)
        or set(NODE_BY_ID) != set(PILOT_IDS)
        or len(expected) != 4
        or expected != policy["tests"]
        or PILOT_IDS[0] != MODULE + ".x_load_skill__mutmut_58"
        or expected[0] != (
            "tests/current/native221/test_native_adaptation_contracts.py::"
            "test_loaded_module_is_registered_for_self_import_and_owned_relative_imports[False]"
        )
    ):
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
    observer = ForcedOrigin(expected[0])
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
        "dispatch_origin": active.records if active and not active.invalid else [],
        "xml_base64": base64.b64encode(xml).decode(),
        "captured_output_sha256": digest(output.getvalue().encode()),
    }


def main(reply):
    request = json.loads(sys.stdin.buffer.read(8193))
    if request["action"] not in {"generate", "clean", "forced", "mutant"}:
        raise RuntimeError("unknown action")
    tool_identity()
    os.chdir(PROJECT)
    sys.path.insert(0, str(POLICY))
    sys.path.insert(0, str(TESTS))
    import mcp_focal_posix_guard

    guard = mcp_focal_posix_guard.bootstrap(POLICY / "source-binding.json")
    os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    result = generate() if request["action"] == "generate" else tests(request)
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
        code = 86
    raise SystemExit(code)

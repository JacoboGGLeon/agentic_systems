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

    source = PROJECT / "mutants/src/agentic_systems/_mcp.py"
    original = source.read_text()
    generated = mutate_file_contents(
        "src/agentic_systems/_mcp.py",
        original,
        covered_lines=None,
        coverage_excluded_lines=None,
    )
    module = cst.parse_module(generated.code)
    rows, compared = [], set()
    from mcp_focal_catalogue import digest as ast_digest, match_four

    for name in generated.mutant_names:
        if not ("x__validate__mutmut_" in name or "xǁ_Clientǁtool__mutmut_" in name):
            continue
        before = read_original_function(module, name)
        after = read_mutant_function(module, name)
        a, b = cst.Module([before]).code.strip(), cst.Module([after]).code.strip()
        from difflib import unified_diff

        diff = "\n".join(
            unified_diff(
                a.split("\n"),
                b.split("\n"),
                fromfile="src/agentic_systems/_mcp.py",
                tofile="src/agentic_systems/_mcp.py",
                lineterm="",
            )
        )
        family = "_validate" if "x__validate__mutmut_" in name else "tool"
        original_ast = ast.parse(a).body[0]
        original_ast.name = (
            family  # ONLY normalize pinned tool mangling, no body/signature edits.
        )
        if family not in compared:
            if (
                get_diff_for_mutant(
                    name, source=generated.code, path="src/agentic_systems/_mcp.py"
                )
                != diff
            ):
                raise RuntimeError("official diff mismatch")
            compared.add(family)
        rows.append(
            {
                "id": "agentic_systems._mcp." + name
                if not name.startswith("agentic_systems.")
                else name,
                "diff": diff,
                "original_function_AST_sha256": ast_digest(original_ast),
            }
        )
    selected = match_four(
        rows,
        json.loads((POLICY / "reference4.json").read_text()),
        digest(source.read_bytes()),
    )
    if len(compared) != 2:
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


class DispatchOrigin:
    """Observe the selected Python function entering from the pinned trampoline."""

    def __init__(self, identity, node):
        self.identity, self.node = identity, node
        self.name = identity.rpartition(".")[2]
        self.records = []
        self.invalid = False

    def capture(self, frame, item):
        from mcp_focal_posix_guard import VerifiedSourceLoader

        sdk = sys.modules["agentic_systems._mcp"]
        trampoline = sys.modules["mutmut.mutation.trampoline"]
        origin = PROJECT / "mutants/src/agentic_systems/_mcp.py"
        stem = self.name.rpartition("_")[0]
        table = getattr(sdk, "mutants_" + stem)
        owner, method = (
            (sdk, "_validate")
            if stem == "x__validate__mutmut"
            else (sdk._Client, "tool")
        )
        target = getattr(owner, self.name)
        original = getattr(owner, stem + "_orig")
        dispatch = frame.f_back
        wrapper = dispatch.f_back
        test = wrapper.f_back
        state = dispatch.f_locals
        loader = sdk.__spec__.loader
        if not (
            item.nodeid == self.node
            and test.f_code is item.obj.__code__
            and test.f_globals["bridge"] is sdk
            and wrapper.f_code is getattr(owner, method).__code__
            and wrapper.f_locals["trampoline"].__code__ is dispatch.f_code
            and wrapper.f_globals is dispatch.f_globals is vars(trampoline)
            and dispatch.f_code.co_name == "trampoline"
            and state["mutant_under_test"]
            == trampoline.get_mutant_under_test()
            == self.identity
            and state["module"] == sdk.__name__ == "agentic_systems._mcp"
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

    def __init__(self):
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
        sdk = sys.modules["agentic_systems._mcp"]
        trampoline = sys.modules["mutmut.mutation.trampoline"]
        origin = PROJECT / "mutants/src/agentic_systems/_mcp.py"
        original = dispatch.f_locals["orig_func"]
        loader = sdk.__spec__.loader
        if not (
            test.f_code is item.obj.__code__
            and test.f_globals["bridge"] is sdk
            and wrapper.f_code is sdk._validate.__code__
            and wrapper.f_locals["trampoline"].__code__ is dispatch.f_code
            and wrapper.f_globals is dispatch.f_globals is vars(trampoline)
            and dispatch.f_code.co_name == "trampoline"
            and dispatch.f_locals["mutant_under_test"] == "fail"
            and dispatch.f_locals["mutants_dict"]["_mutmut_orig"] is original
            and dispatch.f_locals["mutants_dict"] is sdk.mutants_x__validate__mutmut
            and original is sdk.x__validate__mutmut_orig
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
    from mutmut.mutation.trampoline import get_mutant_under_test, set_mutant_under_test
    from mutmut.runners.harness import PytestRunner

    policy = json.loads((POLICY / "selected4.json").read_text())
    action = request["action"]
    if action == "mutant":
        identity = request["current_id"]
        if identity not in {r["current_id"] for r in policy["selected4"]}:
            raise RuntimeError("unselected current ID")
        selected = next(r for r in policy["selected4"] if r["current_id"] == identity)
        nodes = [
            policy["tests"][
                0 if "x__validate" in selected["historical_reference_only"] else 1
            ]
        ]
    else:
        identity = "" if action == "clean" else "fail"
        nodes = policy["tests"] if action == "clean" else policy["tests"][:1]
    set_mutant_under_test(identity)
    if get_mutant_under_test() != identity:
        raise RuntimeError("initial active marker mismatch")
    os.chdir(PROJECT)
    observer = ForcedOrigin()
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
    sys.path.insert(0, str(PROJECT / "mutants/tests/mcp240"))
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

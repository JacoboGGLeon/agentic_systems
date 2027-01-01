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
PREFIX = "tests/current/native221/test_owner_async.py::test_owner"
# Exact ordinal order, scenario and original _mcp.py line from owner_selection.json.
# SHA-256 989562273d757fde85f00385cadda6f1309bcc39832d31ec09201e6a2ec90a41
SELECTION = {
    1: ("transport", 663),
    2: ("transport", 664),
    3: ("transport", 665),
    4: ("transport", 668),
    5: ("transport", 669),
    6: ("transport", 669),
    7: ("transport", 669),
    8: ("transport", 670),
    9: ("transport", 670),
    10: ("transport", 670),
    11: ("transport", 670),
    12: ("transport", 670),
    13: ("transport", 670),
    14: ("transport", 670),
    15: ("transport", 671),
    16: ("transport", 672),
    17: ("transport", 672),
    18: ("transport", 672),
    19: ("transport", 672),
    20: ("transport", 672),
    21: ("transport", 673),
    22: ("transport", 674),
    23: ("transport", 674),
    24: ("transport", 674),
    25: ("transport", 675),
    26: ("transport", 675),
    27: ("transport", 674),
    28: ("transport", 674),
    29: ("transport", 674),
    30: ("transport", 675),
    31: ("transport", 675),
    32: ("transport", 674),
    33: ("transport", 674),
    34: ("transport", 674),
    35: ("transport", 674),
    36: ("transport", 674),
    37: ("transport", 674),
    38: ("transport", 674),
    39: ("transport", 674),
    40: ("transport", 675),
    41: ("transport", 675),
    42: ("transport", 675),
    43: ("transport", 675),
    44: ("transport", 675),
    45: ("transport", 675),
    46: ("transport", 676),
    47: ("transport", 676),
    48: ("transport", 676),
    49: ("transport", 676),
    50: ("transport", 677),
    51: ("transport", 677),
    52: ("transport", 677),
    53: ("transport", 678),
    54: ("transport", 677),
    55: ("transport", 677),
    56: ("transport", 677),
    57: ("transport", 678),
    58: ("transport", 677),
    59: ("transport", 678),
    60: ("transport", 678),
    61: ("transport", 678),
    62: ("call", 679),
    63: ("bad_protocol", 680),
    64: ("call", 680),
    65: ("call", 680),
    66: ("bad_protocol", 681),
    67: ("bad_protocol", 681),
    68: ("bad_protocol", 681),
    69: ("bad_protocol", 681),
    70: ("call", 682),
    71: ("call", 682),
    72: ("call", 683),
    73: ("call", 685),
    74: ("second_poll", 689),
    75: ("wake", 692),
    76: ("call", 693),
    77: ("call", 694),
    78: ("call", 695),
    79: ("cancelled", 697),
    80: ("call", 698),
    81: ("call", 698),
    82: ("call", 698),
    83: ("closing", 699),
    84: ("closing", 700),
    85: ("closing", 700),
    86: ("closing", 700),
    87: ("closing", 700),
    88: ("closing", 700),
    89: ("closing", 701),
    90: ("call", 702),
    91: ("call", 704),
    92: ("call", 704),
    93: ("expired", 705),
    94: ("call", 705),
    95: ("call", 707),
    96: ("resources", 708),
    97: ("resources", 708),
    98: ("resources", 708),
    99: ("resources", 709),
    100: ("resources", 709),
    101: ("resources", 710),
    102: ("resources", 711),
    103: ("resources", 712),
    104: ("resources", 713),
    105: ("resources_ninth", 713),
    106: ("resources", 714),
    107: ("resources", 715),
    108: ("resources", 715),
    109: ("resources", 717),
    110: ("resources", 717),
    111: ("resources", 717),
    112: ("resources_duplicate", 718),
    113: ("resources_mime", 718),
    114: ("resources", 718),
    115: ("resources", 718),
    116: ("resources", 718),
    117: ("resources", 718),
    118: ("resources_limit", 718),
    119: ("resources_limit", 718),
    124: ("resources", 720),
    125: ("resources", 720),
    126: ("resources", 720),
    127: ("resources", 720),
    128: ("resources", 720),
    129: ("resources", 720),
    130: ("resources", 720),
    131: ("resources", 720),
    132: ("resources", 721),
    133: ("resources", 722),
    134: ("resources", 723),
    135: ("resources", 724),
    140: ("resources_cycle", 726),
    145: ("resources", 729),
    146: ("read", 730),
    147: ("read", 730),
    148: ("read", 730),
    149: ("read", 731),
    150: ("read", 733),
    151: ("read", 733),
    152: ("read", 733),
    153: ("read", 734),
    154: ("read", 734),
    159: ("read", 736),
    160: ("read", 736),
    161: ("read_uri", 738),
    162: ("read_uri", 737),
    163: ("read", 737),
    164: ("read", 738),
    165: ("read", 738),
    166: ("read", 739),
    167: ("read", 739),
    168: ("read", 739),
    169: ("read_mime", 740),
    173: ("read", 741),
    174: ("read", 741),
    175: ("read", 741),
    176: ("read", 741),
    177: ("read", 741),
    179: ("tools", 742),
    180: ("tools", 742),
    181: ("tools", 742),
    182: ("tools", 743),
    183: ("tools", 743),
    184: ("tools", 744),
    185: ("tools", 745),
    186: ("tools", 746),
    187: ("tools", 747),
    188: ("tools_ninth", 747),
    189: ("tools", 748),
    190: ("tools", 748),
    191: ("tools", 748),
    192: ("tools", 750),
    193: ("tools", 750),
    194: ("tools_duplicate", 751),
    195: ("tools", 751),
    196: ("tools_limit", 751),
    197: ("tools_limit", 751),
    202: ("tools", 753),
    203: ("tools", 753),
    204: ("tools", 753),
    205: ("tools", 753),
    206: ("tools", 753),
    207: ("tools", 753),
    208: ("tools", 753),
    209: ("tools", 753),
    210: ("tools", 754),
    211: ("tools", 754),
    212: ("tools", 754),
    213: ("tools", 754),
    214: ("tools", 755),
    215: ("tools", 755),
    216: ("tools", 755),
    217: ("tools", 755),
    218: ("tools", 755),
    219: ("tools", 755),
    220: ("tools", 755),
    221: ("tools_bad_output", 756),
    222: ("tools_bad_output", 756),
    223: ("tools_bad_output", 756),
    224: ("tools_bad_output", 756),
    225: ("tools_bad_output", 756),
    226: ("tools_no_output", 756),
    227: ("tools", 757),
    228: ("tools", 757),
    229: ("tools", 757),
    230: ("tools", 757),
    231: ("tools", 757),
    232: ("tools", 757),
    233: ("tools", 757),
    234: ("tools", 757),
    235: ("tools", 758),
    236: ("tools", 759),
    237: ("tools", 760),
    238: ("tools", 761),
    239: ("tools", 762),
    244: ("tools_cycle", 764),
    249: ("tools", 767),
    250: ("call", 769),
    251: ("call", 769),
    252: ("call", 769),
    253: ("call", 769),
    254: ("call", 769),
    255: ("call", 769),
    256: ("call", 770),
    257: ("call", 770),
    258: ("call", 770),
    259: ("call", 771),
    260: ("call", 770),
    261: ("call", 770),
    262: ("call", 771),
    263: ("call", 770),
    264: ("call", 770),
    265: ("call", 771),
    270: ("call", 774),
    271: ("call", 774),
    272: ("call", 775),
    273: ("call", 776),
    274: ("call", 776),
    275: ("call", 776),
    276: ("call", 776),
    277: ("call", 776),
    278: ("call", 777),
    279: ("call", 777),
    280: ("call", 777),
    281: ("tools", 777),
    282: ("call", 777),
    283: ("call", 777),
    284: ("call", 777),
    285: ("call", 777),
    286: ("call", 777),
    287: ("call", 777),
    288: ("read", 777),
    289: ("read", 777),
    290: ("call", 778),
    291: ("call", 779),
    292: ("call_error", 781),
    293: ("call_error", 781),
    294: ("call_error", 781),
    295: ("invalid_input", 781),
    296: ("call_error", 781),
    297: ("call_error", 781),
    298: ("call_error", 781),
    299: ("call_error", 781),
    300: ("call_error", 781),
    301: ("call_error", 781),
    302: ("read_error", 781),
    303: ("read_error", 781),
    304: ("completed_error", 782),
    305: ("call_error", 782),
    306: ("call_error", 782),
    307: ("completed_error", 782),
    308: ("call_error", 782),
    309: ("completed_error", 782),
    310: ("call_error", 782),
    311: ("completed_error", 782),
    312: ("completed_error", 782),
    313: ("absent_flag", 782),
    314: ("call_error", 783),
    315: ("call_error", 783),
    316: ("call_error", 783),
    317: ("call_error", 783),
    318: ("call_error", 783),
    319: ("call_error", 783),
    320: ("call_error", 784),
    321: ("call_error", 785),
    322: ("call_error", 785),
    323: ("call_error", 785),
    324: ("call_error", 785),
    325: ("call_error", 785),
    326: ("tools", 787),
    327: ("tools", 787),
    328: ("resources", 788),
    329: ("resources", 788),
    330: ("read", 789),
}
ORDINALS = tuple(SELECTION)
NODES = tuple(dict.fromkeys(PREFIX + "[" + s + "]" for s, _ in SELECTION.values()))
MODULE_PROFILES = {
    "_mcp": (294, 29, "xǁ_Clientǁ_owner__mutmut", "test_owner_async.py::test_owner[transport]"),
}
OWNER_START = 661
# A line event anywhere in a multiline statement establishes only statement
# reachability. Only include lines still present when a mutation collapses it.
SPANS = ((674, 675), (677, 678), (714, 715), (737, 739), (770, 771))


def expected_node(n):
    return PREFIX + "[" + SELECTION[n][0] + "]"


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
    METHODS = {FORCED: ("_Client", "_owner")}
    exact = {MODULE + "." + FORCED + "_" + str(n): expected_node(n) for n in ORDINALS}
    nodes = CONFIG["tests"]
    if (
        PROFILE_KEY != "_mcp"
        or len(PILOT_IDS) != count
        or tuple(PILOT_IDS) != tuple(exact)
        or NODE_BY_ID != exact
        or len(nodes) != total_nodes
        or nodes != list(NODES)
        or nodes[0] != "tests/current/native221/" + first
        or FORCED != "xǁ_Clientǁ_owner__mutmut"
    ):
        raise RuntimeError("owner module or node policy mismatch")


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
        if not isinstance(original_ast, ast.AsyncFunctionDef) or not isinstance(
            ast.parse(b).body[0], ast.AsyncFunctionDef
        ):
            raise RuntimeError("owner must be an asynchronous method")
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
    from types import CodeType

    outer = item.obj.__code__
    checks = [
        code for code in outer.co_consts
        if isinstance(code, CodeType) and code.co_name == "check"
    ]
    scenario = item.callspec.params["scenario"]
    return (
        item.nodeid in NODES and item.nodeid == PREFIX + "[" + scenario + "]"
        and type(scenario) is str and test.f_locals["scenario"] == scenario
        and len(checks) == 1 and test.f_code is checks[0]
        and test.f_code.co_qualname == outer.co_qualname + ".<locals>.check"
        and test.f_globals is item.obj.__globals__
        and Path(test.f_code.co_filename) == Path(outer.co_filename)
        == Path(item.path) == TESTS / "test_owner_async.py"
        and test.f_globals["bridge"] is sdk
        and sys.modules["agentic_systems"]._mcp is sdk
        and sdk.__name__ == MODULE
    )


def owner_method(sdk, stem):
    if stem != FORCED:
        raise RuntimeError("unexpected owner stem")
    return sdk._Client, "_owner"


def owner_arguments(test, state, sdk):
    from concurrent.futures import Future

    args = state["call_args"]
    return (
        len(args) == 2 and not state["kwargs"]
        and type(args[0]) is sdk._Client and args[0] is test.f_locals["client"]
        and args[1] is test.f_locals["ready"] and type(args[1]) is Future
    )


class DispatchOrigin:
    """Join the trampoline return to the actual first await of its coroutine."""

    def __init__(self, identity, node):
        self.identity, self.node = identity, node
        self.name = identity.rpartition(".")[2]
        self.ordinal = int(self.name.rpartition("_")[2])
        self.scenario, line = SELECTION[self.ordinal]
        start, end = next(((a, b) for a, b in SPANS if a <= line <= b), (line, line))
        # These exact catalogue deltas join two source lines into one.
        if self.ordinal in (29, 56, 106, 161, 162, 256, 261):
            end -= 1
        self.offsets = range(start - OWNER_START, end - OWNER_START + 1)
        self.records = []
        self.invalid = False
        self.hits = 0
        self.owner_frame = self.wrapper = self.caller = self.task = None
        self.thread = None
        self.operation = ""
        self.reached = False

    def capture(self, dispatch, result, item):
        from asyncio import current_task
        from threading import get_ident
        from types import CoroutineType
        from mcp_focal_posix_guard import VerifiedSourceLoader

        sdk = sys.modules[MODULE]
        trampoline = sys.modules["mutmut.mutation.trampoline"]
        stem = self.name.rpartition("_")[0]
        table = getattr(sdk, "mutants_" + stem)
        owner, method = owner_method(sdk, stem)
        target = getattr(owner, self.name)
        original = getattr(owner, stem + "_orig")
        wrapper = dispatch.f_back
        test = wrapper.f_back
        state = dispatch.f_locals
        loader = sdk.__spec__.loader
        outer = test.f_back
        while outer is not None and outer.f_code is not item.obj.__code__:
            outer = outer.f_back
        if not (
            not self.records and self.owner_frame is None
            and item.nodeid == self.node == expected_node(self.ordinal)
            and self.identity in PILOT_IDS
            and public_caller(test, item, sdk)
            and outer is not None and outer.f_globals is item.obj.__globals__
            and outer.f_locals["check"].__code__ is test.f_code
            and owner_arguments(test, state, sdk)
            and original.__name__ == stem + "_orig"
            and original.__globals__ is vars(sdk)
            and original.__code__.co_filename == str(ORIGIN)
            and wrapper.f_code is getattr(owner, method).__code__
            and wrapper.f_locals["trampoline"].__code__ is dispatch.f_code
            and wrapper.f_globals is dispatch.f_globals is vars(trampoline)
            and dispatch.f_code.co_name == "trampoline"
            and state["mutant_under_test"] == trampoline.get_mutant_under_test() == self.identity
            and state["module"] == sdk.__name__ == MODULE
            and state["mutant_name"] == self.name
            and state["mutants_dict"] is table
            and state["orig_func"] is table["_mutmut_orig"] is original
            and state["mutated_func"] is table[self.name] is target
            and target is not original
            and type(result) is CoroutineType and not result.cr_running
            and result.cr_frame is not None
            and result.cr_frame.f_code is result.cr_code is target.__code__
            and result.cr_code.co_name == target.__name__ == self.name
            and result.cr_frame.f_globals is target.__globals__ is vars(sdk)
            and result.cr_code.co_filename == sdk.__file__ == str(ORIGIN)
            and type(loader) is VerifiedSourceLoader
            and loader.digest == digest(ORIGIN.read_bytes())
        ):
            raise RuntimeError("unverified asynchronous dispatch")
        self.task, self.thread = current_task(), get_ident()
        if self.task is None:
            raise RuntimeError("unbound owner task")
        self.owner_frame = result.cr_frame
        self.wrapper, self.caller = wrapper, test
        self.records.append({
            "node": item.nodeid,
            "marker": self.identity,
            "target": target.__name__,
            "original": original.__name__,
            "source": str(ORIGIN),
            "sha256": loader.digest,
            "trampoline_sha256": digest(Path(trampoline.__file__).read_bytes()),
            "scenario": self.scenario,
        })

    def enter(self, frame, item):
        from asyncio import current_task
        from threading import get_ident

        sdk = sys.modules[MODULE]
        trampoline = sys.modules["mutmut.mutation.trampoline"]
        if not (
            frame is self.owner_frame and len(self.records) == 1
            and frame.f_back is self.wrapper and self.wrapper.f_back is self.caller
            and frame.f_code is getattr(sdk._Client, self.name).__code__
            and frame.f_globals is vars(sdk)
            and frame.f_locals["self"] is self.caller.f_locals["client"]
            and frame.f_locals["ready"] is self.caller.f_locals["ready"]
            and public_caller(self.caller, item, sdk)
            and self.task is current_task() and self.thread == get_ident()
            and trampoline.get_mutant_under_test() == self.identity
        ):
            raise RuntimeError("unexpected owner entry or resume")
        # The exact same frame can resume after any await.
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
                if event == "return" and frame.f_code.co_name == "trampoline":
                    if getattr(frame.f_locals.get("orig_func"), "__name__", "") == FORCED + "_orig":
                        self.capture(frame, arg, item)
                elif event == "call" and frame.f_code.co_name == self.name:
                    self.enter(frame, item)
            except Exception:
                # Observer failures are never used as test failures.
                self.invalid = True

        def on_line(frame, event, arg):
            if self.invalid or frame is not self.owner_frame:
                return None
            try:
                if (
                    event == "line" and not self.reached
                    and frame.f_lineno - frame.f_code.co_firstlineno in self.offsets
                ):
                    self.reached = True
                    operation = frame.f_locals.get("operation")
                    self.operation = operation if type(operation) is str else ""
            except Exception:
                self.invalid = True
            return on_line

        sys.addaudithook(protect)
        sys.setprofile(on_call)
        try:
            sys.settrace(on_line)
            protected = True
            yield
        finally:
            protected = False
            installed = sys.getprofile() is on_call and sys.gettrace() is on_line
            sys.settrace(None)
            sys.setprofile(None)
            if not installed or self.hits != 1 or len(self.records) != 1:
                self.invalid = True
            if self.invalid:
                self.hits = 0
            else:
                self.records[0].update(operation=self.operation, reached=self.reached)
            self.owner_frame = self.wrapper = self.caller = self.task = None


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
            and item.nodeid == self.node == NODES[0]
            and public_caller(test, item, sdk)
            and any(
                f.f_code is item.obj.__code__
                and f.f_globals is item.obj.__globals__
                and f.f_locals["check"].__code__ is test.f_code
                for f in frames[:-3]
            )
            and owner_arguments(test, dispatch.f_locals, sdk)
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

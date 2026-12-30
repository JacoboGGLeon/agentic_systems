"""Diagnostics with a closed vocabulary, no exception messages, paths or locals."""

STAGES = "bootstrap os tools guard offline_import pytest_import pytest xml catalogue postcheck reply".split()
ERRORS = "Other SystemExit PermissionError RuntimeError TypeError ValueError OSError FileNotFoundError ImportError ModuleNotFoundError AssertionError KeyError AttributeError SyntaxError MemoryError TimeoutError Failed IndexError LookupError UnicodeDecodeError StopIteration RecursionError ExceptionGroup".split()
DENIALS = (
    "none",
    "other",
    "SDK exec denied during generation",
    "SDK exec fallback denied",
    "SDK exec alias denied",
    "SDK mutation denied",
    "process or native-loader denied",
    "network/DNS denied",
    "network socket denied",
    "private configuration denied",
    "SDK write denied",
)
CHECKS = "none runtime nonroot capabilities network_namespace environment host_mounts sdk_fallback dependency_versions readonly_root external_connect DNS pids_limit memory_limit cpu_limit".split()
FILES = "other native221_guard native221_offline native221_worker native221_os _context _tools _doctor _results _grammar _langgraph test_native_adaptation_contracts test_native_skill_metadata_contracts test_context_memory_contracts test_context_memory_semantic_contracts test_doctor_dependency_contracts conftest connection socket subprocess platform tempfile pathlib ctypes requests urllib3 langsmith numpy pandas pytest _pytest packaging jsonschema pydantic langgraph importlib mutmut libcst agentic_systems httpx httpcore asyncio logging importlib_metadata ssl uuid shutil concurrent anyio warnings inspect linecache ast typing os multiprocessing sysconfig zipfile".split()
EVENTS = "none other exec os.remove os.rename os.rmdir os.mkdir os.symlink os.link subprocess.Popen os.system os.fork os.posix_spawn os.exec ctypes.dlopen socket.connect socket.connect_ex socket.getaddrinfo socket.gethostbyname socket.gethostbyaddr socket.sendto socket.bind socket.__new__ open".split()
KINDS = "none collect setup call teardown internal other".split()


def location(frame, lineno):
    stem = frame.f_code.co_filename.rsplit("/", 1)[-1].removesuffix(".py")
    root = frame.f_globals.get("__name__", "").split(".")[0]
    label = stem if stem in FILES else root if root in FILES else "other"
    return [label, lineno if type(lineno) is int and 0 <= lineno <= 100000 else 0]


def error_code(exc):
    name = type(exc).__name__
    return name if name in ERRORS else "Other"


def trace(exc):
    tb = exc.__traceback__
    frames = []
    while tb is not None:
        frames.append(location(tb.tb_frame, tb.tb_lineno))
        tb = tb.tb_next
    return frames[-8:]


def denial_stack(frame):
    frames = []
    while frame is not None and len(frames) < 8:
        frames.append(location(frame, frame.f_lineno))
        frame = frame.f_back
    return frames


class Diagnosis:
    def __init__(self):
        self.stage = "bootstrap"
        self.guard = None
        self.code = -1
        self.passed = self.failed = 0
        self.kind = "none"
        self.error = "Other"
        self.frames = []

    def pytest_runtest_logreport(self, report):
        if report.when == "call" and report.passed:
            self.passed += 1
        if report.failed:
            self.failed += 1

    def pytest_exception_interact(self, node, call, report):
        if self.kind == "none" and call.excinfo is not None:
            self.kind = call.when if call.when in KINDS else "other"
            self.error = error_code(call.excinfo.value)
            self.frames = trace(call.excinfo.value)

    def failure(self, exc):
        denied = getattr(self.guard, "violations", [])
        reason = denied[0] if denied else "none"
        check = "none"
        if self.stage == "os" and isinstance(exc, SystemExit):
            for key in CHECKS:
                if exc.code == "PREFLIGHT_FAIL:" + key:
                    check = key
        event = getattr(self.guard, "denial_event", "none")
        return dict(
            event=event if event in EVENTS else "other",
            stage=self.stage,
            exception=error_code(exc),
            frames=trace(exc),
            os_check=check,
            denials=len(denied),
            denial=reason if reason in DENIALS else "other",
            denial_frames=getattr(self.guard, "denial_frames", []),
            import_attempts=getattr(self.guard, "import_attempts", 0),
            pytest_exit=self.code,
            passed=self.passed,
            failed=self.failed,
            pytest_phase=self.kind,
            pytest_exception=self.error,
            pytest_frames=self.frames,
        )


def validated(data):
    """Parent accepts only this closed vocabulary and bounded counters."""
    choices = dict(
        event=EVENTS,
        stage=STAGES,
        exception=ERRORS,
        os_check=CHECKS,
        denial=DENIALS,
        pytest_phase=KINDS,
        pytest_exception=ERRORS,
    )
    counts = ("passed", "failed", "denials", "import_attempts", "pytest_exit")
    stacks = ("frames", "pytest_frames", "denial_frames")
    if type(data) is not dict or set(data) != {*choices, *counts, *stacks}:
        raise ValueError("unexpected diagnostic fields")
    for key, allowed in choices.items():
        if data[key] not in allowed:
            raise ValueError("invalid diagnostic code")
    for key in counts:
        n = data[key]
        if type(n) is not int or not (
            (-1 <= n <= 6) if key == "pytest_exit" else (0 <= n <= 1000)
        ):
            raise ValueError("invalid diagnostic count")
    for key in stacks:
        frames = data[key]
        if type(frames) is not list or len(frames) > 8:
            raise ValueError("invalid diagnostic stack")
        for f in frames:
            if (
                type(f) is not list
                or len(f) != 2
                or f[0] not in FILES
                or type(f[1]) is not int
                or not 0 <= f[1] <= 100000
            ):
                raise ValueError("invalid diagnostic location")
    return data

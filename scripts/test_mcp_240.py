"""Run synthetic MCP tests with only loopback networking and owned CLI subprocesses."""
import os
from pathlib import Path
import platform
import socket
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
source = "--source" in sys.argv
if source:
    sys.argv.remove("--source")
    sys.path.insert(0, str(ROOT / "src"))
    os.environ["PYTHONPATH"] = str(ROOT / "src")
else:
    os.environ.pop("PYTHONPATH", None)
os.environ["AGENTIC_TEST_REQUIRE_INSTALLED"] = "0" if source else "1"
sys.path.insert(0, str(ROOT))
# Finish stdlib OS metadata probing before enforcing the test process policy.
platform.platform()
violations = []
example = str(ROOT / "examples/mcp_tokyo/example.py")


def audit(event, args):
    if event in {"socket.connect", "socket.bind"}:
        channel, address = args[:2]
        if channel.family in (socket.AF_INET, socket.AF_INET6):
            if not isinstance(address, tuple) or address[0] not in {"127.0.0.1", "::1"}:
                violations.append("non-loopback socket")
                raise PermissionError("Protocol tests permit loopback only")
    elif event == "socket.getaddrinfo":
        if args[0] not in {"127.0.0.1", "::1"}:
            violations.append("non-loopback resolution")
            raise PermissionError("Protocol tests forbid external resolution")
    elif event == "subprocess.Popen":
        command = args[1]
        allowed = False
        for mode in ("server", "client"):
            prefix = [sys.executable, "-B", example, mode, "--port"]
            if isinstance(command, (tuple, list)):
                allowed = list(command[:5]) == prefix and len(command) == 6 and str(command[5]).isdigit()
            elif isinstance(command, str):
                before, separator, port = command.rpartition(" ")
                allowed = bool(separator) and port.isdigit() and before == subprocess.list2cmdline(prefix)
            if allowed:
                break
        if not allowed:
            violations.append("unapproved process")
            raise PermissionError("Protocol tests permit only their owned synthetic CLI")


sys.addaudithook(audit)
os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
for key in ("LANGCHAIN_TRACING_V2", "LANGSMITH_TRACING"):
    os.environ[key] = "false"
os.environ["OTEL_SDK_DISABLED"] = "true"
os.environ["AWS_EC2_METADATA_DISABLED"] = "true"
from scripts.thread_trace import coverage_guard  # noqa: E402
import pytest  # noqa: E402
from importlib.metadata import distribution  # noqa: E402
from agentic_systems import _mcp  # noqa: E402

expected = ROOT / "src" if source else Path(distribution("agentic-systems").locate_file(""))
if not source and "site-packages" not in expected.parts:
    raise RuntimeError("The MCP installed profile requires a non-editable wheel")
if Path(_mcp.__file__).resolve() != (expected / "agentic_systems/_mcp.py").resolve():
    raise RuntimeError("Unexpected MCP module origin")

os.chdir(ROOT)
coverage_class = getattr(sys.modules.get("coverage"), "Coverage", None)
coverage_active = coverage_class is not None and coverage_class.current() is not None
with coverage_guard(enabled=coverage_active or any(arg.startswith("--cov=") for arg in sys.argv[1:])):
    status = pytest.main(["-c", str(ROOT / "pyproject.toml"), "-q", "-o", "pythonpath=",
                         "-o", "junit_family=legacy",
                         "tests/mcp240", "tests/current/test_skill_tools_names.py",
                         "semantic_challenges/mcp_native/test_reference.py", *sys.argv[1:]])
assert not violations, "Protocol tests attempted unapproved network/process access"
print("Protocol test guard: external attempts=0; owned loopback/CLI only; no model inference")
raise SystemExit(status)

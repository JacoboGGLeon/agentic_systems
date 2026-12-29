"""OS-only controls inside approved disposable container; never run on a host."""

import importlib.util
from importlib.metadata import version
import json
import os
from pathlib import Path
import socket
import sys


def require(condition, reason):
    if not condition:
        raise SystemExit("PREFLIGHT_FAIL:" + reason)


def main():
    require(sys.platform == "linux" and sys.version_info[:3] == (3, 14, 8), "runtime")
    require(os.getuid() == 65532, "nonroot")
    status = dict(
        line.split(":", 1)
        for line in Path("/proc/self/status").read_text().splitlines()
        if ":" in line
    )
    require(
        int(status["CapEff"].strip(), 16) == 0 and status["NoNewPrivs"].strip() == "1",
        "capabilities",
    )
    require(set(os.listdir("/sys/class/net")) == {"lo"}, "network_namespace")
    require(
        not any(
            k.startswith(("GITHUB_", "ACTIONS_", "AWS_", "OPENAI_", "AZURE_"))
            for k in os.environ
        ),
        "environment",
    )
    require(
        all(
            not Path(p).exists()
            for p in ["/var/run/docker.sock", "/github", "/workspace", "/run/secrets"]
        ),
        "host_mounts",
    )
    require(importlib.util.find_spec("agentic_systems") is None, "sdk_fallback")
    require(
        all(
            version(name) == pin
            for name, pin in {
                "mcp": "1.30.0",
                "mutmut": "3.10.0",
                "jsonschema": "4.26.0",
            }.items()
        ),
        "dependency_versions",
    )
    try:
        Path("/forbidden-preflight-write").write_text("x")
    except OSError:
        pass
    else:
        raise SystemExit("PREFLIGHT_FAIL:readonly_root")
    with socket.socket() as probe:
        probe.settimeout(0.2)
        require(probe.connect_ex(("192.0.2.1", 9)) != 0, "external_connect")
    try:
        socket.getaddrinfo("preflight.invalid", 9)
    except socket.gaierror:
        pass
    else:
        raise SystemExit("PREFLIGHT_FAIL:DNS")
    require(Path("/sys/fs/cgroup/pids.max").read_text().strip() == "32", "pids_limit")
    require(
        int(Path("/sys/fs/cgroup/memory.max").read_text()) <= 805306368, "memory_limit"
    )
    require(
        Path("/sys/fs/cgroup/cpu.max").read_text().split() == ["100000", "100000"],
        "cpu_limit",
    )
    print(
        json.dumps(
            {
                "status": "OS_PREFLIGHT_ONLY",
                "pilot": "DISABLED",
                "SDK": "NOT_IMPORTED",
                "network": "NONE",
                "models": 0,
                "limits": "VERIFIED",
                "cleanup": "HOST_MUST_VERIFY_AFTER_EXIT",
            }
        )
    )


if __name__ == "__main__":
    main()

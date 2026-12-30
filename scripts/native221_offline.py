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

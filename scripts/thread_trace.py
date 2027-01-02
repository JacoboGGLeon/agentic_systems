"""Protect coverage trace installation in the CPython 3.10 and 3.11 test processes."""
from contextlib import contextmanager
import os
import sys
import threading
from unittest.mock import patch


@contextmanager
def coverage_guard(*, enabled):
    if not enabled or sys.implementation.name != "cpython" or sys.version_info[:2] not in ((3, 10), (3, 11)):
        yield
        return

    # _PyEval_SetTrace has a process-wide reentrancy flag in 3.10/3.11. An
    # audit callback can yield the GIL while another worker installs its
    # tracer. PyTracer uses sys.settrace even for the second installation,
    # so both calls pass through the same lock. Worker code runs unlocked.
    install = sys.settrace
    lock = threading.RLock()

    def serialized(trace):
        with lock:
            return install(trace)

    with patch.dict(os.environ, COVERAGE_CORE="pytrace"), patch.object(sys, "settrace", serialized):
        yield

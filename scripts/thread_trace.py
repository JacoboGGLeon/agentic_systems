"""Protect coverage trace installation in the CPython 3.10 and 3.11 test processes."""
from contextlib import contextmanager
import sys
import threading
from unittest.mock import patch


@contextmanager
def coverage_guard(*, enabled):
    if not enabled or sys.implementation.name != "cpython" or sys.version_info[:2] not in ((3, 10), (3, 11)):
        yield
        return

    # CPython 3.10/3.11 share a trace installation flag between threads.
    # Coverage starts before pytest. Its worker hook installs a second
    # tracer in native code, bypassing the Python sys.settrace wrapper.
    install = sys.settrace
    hook = threading.gettrace()
    lock = threading.RLock()

    def serialized(trace):
        with lock:
            return install(trace)

    def install_worker(frame, event, arg):
        with lock:
            return hook(frame, event, arg)

    with patch.object(sys, "settrace", serialized):
        if hook is None:
            yield
            return
        threading.settrace(install_worker)
        try:
            yield
        finally:
            threading.settrace(hook)

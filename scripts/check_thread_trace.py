"""Exercise the 3.10/3.11 audit window in an isolated process, then measure workers."""
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from coverage import Coverage

from thread_trace import coverage_guard


def worker():
    return sys.gettrace() is not None


def check():
    entered = threading.Event()
    overlap = threading.Event()
    original = sys.settrace

    def audit(event, args):
        if event == "sys.settrace" and not entered.is_set():
            entered.set()
            assert overlap.wait(5)

    def install(second):
        if second:
            assert entered.wait(5)
            overlap.set()
        sys.settrace(None)

    with coverage_guard(enabled=True):
        sys.addaudithook(audit)
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(install, (False, True)))
        assert entered.is_set()

    # Match coverage run, where the collector already owns the worker hook.
    cov = Coverage(config_file=False, data_file=None)
    with cov.collect():
        hook = threading.gettrace()
        assert hook is not None
        with coverage_guard(enabled=True):
            assert threading.gettrace() is not hook
            with ThreadPoolExecutor(4) as pool:
                assert all(pool.map(lambda _: worker(), range(32)))
        assert threading.gettrace() is hook
    assert worker.__code__.co_firstlineno + 1 in cov.get_data().lines(str(Path(__file__).resolve()))
    assert sys.settrace is original


if __name__ == "__main__":
    check()

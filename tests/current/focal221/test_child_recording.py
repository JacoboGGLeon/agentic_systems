"""Child recording across nested execution scopes and native Tool calls."""

from contextlib import contextmanager
from types import SimpleNamespace

import pytest

import agentic_systems as toolkit
from agentic_systems._context import _active_execution
from agentic_systems._results import _record_child


@contextmanager
def recording(scope):
    token = _active_execution.set(scope)
    try:
        yield
    finally:
        _active_execution.reset(token)


@pytest.mark.parametrize("storage", ["missing", "disabled"])
def test_optional_history_is_not_created_implicitly(storage):
    scope = SimpleNamespace(last_result=None)
    if storage == "disabled":
        scope.child_results = None
    failure = toolkit.RunResult(
        ok=False, execution_id="declined", errors=({"code": "limit"},)
    )
    with recording(scope):
        assert _record_child(failure) is failure
    assert scope.last_result is failure
    if storage == "missing":
        assert not hasattr(scope, "child_results")
    else:
        assert scope.child_results is None


def test_duplicate_at_end_updates_latest_without_replacing_original_evidence():
    first = toolkit.RunResult(execution_id="first", data={"quantity": 6})
    second = toolkit.RunResult(execution_id="second", data={"quantity": 6})
    replay = toolkit.RunResult(
        execution_id="second", ok=False, errors=({"code": "late"},)
    )
    history = [first]
    scope = SimpleNamespace(last_result=first, child_results=history)
    with recording(scope):
        assert _record_child(second) is second
        assert _record_child(replay) is replay
        assert scope.last_result is replay
        assert _record_child(replay) is replay
    assert scope.child_results is history
    assert len(history) == 2 and history[0] is first and history[1] is second


def test_nested_scopes_and_detached_calls_do_not_share_history():
    outer = SimpleNamespace(child_results=[])
    inner = SimpleNamespace(child_results=[])
    first = toolkit.RunResult(execution_id="same")
    failed = toolkit.RunResult(execution_id="same", ok=False)
    detached = toolkit.RunResult(execution_id="outside")
    last = toolkit.RunResult(execution_id="last")
    with recording(outer):
        _record_child(first)
        with recording(inner):
            _record_child(failed)
        with recording(None):
            assert _record_child(detached) is detached
        assert outer.last_result is first
        _record_child(last)
    assert outer.child_results == [first, last] and outer.last_result is last
    assert inner.child_results == [failed] and inner.last_result is failed


def test_native_tool_records_independent_calls_and_keeps_failed_evidence():
    @toolkit.tool
    def quote(quantity: int) -> dict:
        if quantity <= 0:
            raise ValueError("positive quantity required")
        return {"total_cents": quantity * 4410}

    scope = SimpleNamespace(child_results=[], last_result=None)
    with recording(scope):
        first = quote.run({"quantity": 6})
        second = quote.run({"quantity": 6})
        failed = quote.run({"quantity": 0})
    assert (
        first.ok and second.ok and first.data == second.data == {"total_cents": 26460}
    )
    assert first.execution_id != second.execution_id
    assert not failed.ok and failed.errors
    assert scope.last_result is failed
    assert all(
        actual is expected
        for actual, expected in zip(
            scope.child_results, (first, second, failed), strict=True
        )
    )

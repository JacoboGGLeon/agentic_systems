"""Focused contracts collected independently of MCP fixtures and example decorators."""
from contextlib import contextmanager
import queue
import sys
from types import SimpleNamespace

import pytest


def test_tool_decorates_inside_the_test():
    from agentic_systems import tool

    def increment(value: int) -> dict:
        return {"total": value + 1}

    operation = tool(increment)
    assert operation.name == "increment"
    assert operation.inspect()["name"] == "increment"
    result = operation.run({"value": 8})
    assert result.ok and result.data == {"total": 9}


def test_memory_root_read_does_not_delegate_to_itself():
    from agentic_systems import Memory, RunResult

    class Root(Memory):
        reading = False

        def read(self):
            assert not self.reading, "Memory.read delegated to the same instance"
            self.reading = True
            try:
                return super().read()
            finally:
                self.reading = False

    root = Root()
    root.remember(RunResult(execution_id="original"))
    snapshot = root.read()
    assert [(row["execution_id"], row["revision"]) for row in snapshot] == [("original", 1)]
    snapshot[0]["revision"] = 9
    assert root.read()[0]["revision"] == 1


@contextmanager
def _observe_progress(operation, progressed):
    """Limit work before the first observable action, independently of the clock."""
    monitor = sys.monitoring
    tool_id = next((slot for slot in (3, 4) if monitor.get_tool(slot) is None), None)
    if tool_id is None:
        pytest.skip("No free local monitoring slot")
    code = operation.__code__
    count = 0
    line_event = monitor.events.LINE

    def check(current, _line):
        nonlocal count
        if current is code and not progressed():
            count += 1
            if count > 4096:
                raise AssertionError("No progress toward the first queue read")

    monitor.use_tool_id(tool_id, "client-close-progress")
    try:
        monitor.register_callback(tool_id, line_event, check)
        monitor.set_local_events(tool_id, code, line_event)
        yield
    finally:
        monitor.set_local_events(tool_id, code, 0)
        monitor.register_callback(tool_id, line_event, None)
        monitor.free_tool_id(tool_id)
    assert count > 0, "Local monitor did not observe the close operation"


@pytest.mark.skipif(not hasattr(sys, "monitoring"), reason="Local line monitoring requires Python 3.12+")
def test_client_empty_queue_drains_before_shutdown():
    from agentic_systems import mcp_client

    client = mcp_client(url="http://127.0.0.1:8765/mcp", timeout_s=2)
    events = []

    class EmptyInbox:
        def get_nowait(self):
            assert not events
            events.append(("read", client._state))
            raise queue.Empty

        def put(self, value, timeout):
            events.append(("put", value, timeout))

    client._state = "OPEN"
    client._queue = EmptyInbox()
    client._wake = SimpleNamespace(set=lambda: events.append(("wake",)))
    client._loop = SimpleNamespace(call_soon_threadsafe=lambda callback: callback())
    client._thread = SimpleNamespace(
        join=lambda timeout: events.append(("join", timeout)), is_alive=lambda: False
    )
    existing = sys.gettrace()
    with _observe_progress(client.__exit__, lambda: bool(events)):
        client.__exit__(None, None, None)
    assert sys.gettrace() is existing
    assert events == [("read", "CLOSING"), ("put", None, 2), ("wake",), ("join", 4)]
    assert client._state == "CLOSED"

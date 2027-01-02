"""Bounded, offline client contracts. No physical transport or live worker threads."""
import asyncio
from concurrent.futures import Future
from contextlib import asynccontextmanager
import queue
from types import SimpleNamespace as NS

import anyio
import httpx
from mcp import types
from mcp.client import streamable_http
import pytest

from test_client import QuoteInput, QuoteOutput
from test_guard_semantic_boundaries import URL, bridge as m


@pytest.fixture(autouse=True)
def reject_http(monkeypatch):
    # The isolated runner also denies sockets. Keep the asyncio self-pipe intact.
    async def deny(*args, **kwargs):
        pytest.fail("physical HTTP request")

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", deny)


def test_cancel_deadline_and_payload(monkeypatch):
    calls = []
    original = anyio.fail_after

    def bounded(seconds):
        calls.append(seconds)
        return original(seconds)

    async def send(notice):
        calls.append(notice)
        raise RuntimeError("closed session")

    monkeypatch.setattr(anyio, "fail_after", bounded)
    asyncio.run(m._cancel_abandoned(NS(send_notification=send), "synthetic-7"))
    assert len(calls) == 2 and calls[0] == 0.2
    assert isinstance(calls[1], types.ClientNotification)
    assert calls[1].model_dump(mode="json", by_alias=True, exclude_none=True) == {
        "method": "notifications/cancelled",
        "params": {"requestId": "synthetic-7", "reason": "Local call abandoned"},
    }


def test_client_configuration():
    default = m.mcp_client(url=URL)
    direct = m._Client(URL, 5)
    extended = m.mcp_client(url=URL, transport="streamable-http", timeout_s=0.125)
    for client, transport, seconds in (
        (default, "json", 5), (direct, "json", 5), (extended, "streamable-http", 0.125)
    ):
        assert (client.transport, client.timeout_s, client._state) == (transport, seconds, "NEW")
        assert client._session_transport is None
        assert client._bound == set() and client._queue.empty()
    for timeout in (0, float("nan")):
        with pytest.raises(ValueError, match="^MCP timeout_s must be positive and finite$"):
            m.mcp_client(url=URL, timeout_s=timeout)


def test_enter_handoff_and_budget(monkeypatch):
    events = []
    client = m.mcp_client(url=URL, timeout_s=4)

    class Ready(Future):
        def result(self, timeout=None):
            events.append(("wait", timeout))
            assert self.done()
            return super().result(timeout=0)

    def thread(*, target, args=(), daemon=False):
        assert target == client._thread_main and daemon is True
        assert isinstance(args, tuple) and len(args) == 1 and isinstance(args[0], Ready)

        def start():
            events.append(("start", client._state))
            args[0].set_result(True)

        return NS(start=start)

    monkeypatch.setattr(m, "Future", Ready)
    monkeypatch.setattr(m, "threading", NS(Thread=thread))
    assert client.__enter__() is client
    assert events == [("start", "OPENING"), ("wait", 6)]
    assert client._state == "OPEN"
    with pytest.raises(RuntimeError) as error:
        client.__enter__()
    assert error.value.args == ("MCP client cannot be reopened",)


def test_failed_start_is_redacted(monkeypatch):
    client = m.mcp_client(url=URL)

    def thread(*, args, **kwargs):
        return NS(start=lambda: args[0].set_exception(ValueError("synthetic private cause")))

    monkeypatch.setattr(m, "threading", NS(Thread=thread))
    with pytest.raises(m._ProtocolError) as error:
        client.__enter__()
    assert error.value.args == ("MCP initialization failed",)
    assert error.value.__suppress_context__ and client._state == "CLOSED"


def test_thread_failure_resolves_ready_once():
    entered = []

    async def fail(ready):
        entered.append(ready)
        raise RuntimeError("synthetic private cause")

    client = m.mcp_client(url=URL)
    client._owner = fail
    client._state = "OPENING"
    ready = Future()
    client._thread_main(ready)
    assert entered == [ready]
    assert client._state == "CLOSED" and ready.done()
    assert type(ready.exception(timeout=0)) is m._ProtocolError
    assert ready.exception(timeout=0).args == ("MCP initialization failed",)
    assert client._queue.get_nowait() is None and client._queue.empty()


def test_close_drains_before_bounded_join():
    client = m.mcp_client(url=URL, timeout_s=4)
    events = []
    pending = Future()

    class Inbox:
        reads = 0

        def get_nowait(self):
            self.reads += 1
            assert self.reads <= 2
            events.append(("read", client._state))
            if self.reads == 1:
                return ("discover", None, pending, 0)
            raise queue.Empty

        def put(self, value, timeout=None):
            events.append(("put", value, timeout, pending.cancelled()))

    client._queue = Inbox()
    client._wake = NS(set=lambda: events.append(("wake", client._state)))
    client._loop = NS(call_soon_threadsafe=lambda callback: callback())
    client._thread = NS(join=lambda timeout=None: events.append(("join", timeout)),
                        is_alive=lambda: False)
    client._state = "OPEN"
    client.__exit__(None, None, None)
    assert client._state == "CLOSED"
    client.__exit__(None, None, None)
    assert events == [
        ("read", "CLOSING"), ("read", "CLOSING"), ("put", None, 4, True),
        ("wake", "CLOSING"), ("join", 6),
    ]


def test_submit_uses_remaining_budget(monkeypatch):
    client = m.mcp_client(url=URL, timeout_s=5)
    waits = []

    class Completed(Future):
        def result(self, timeout=None):
            waits.append(timeout)
            assert self.done()
            return super().result(timeout=0)

    def consume():
        op, data, future, deadline = client._queue.get_nowait()
        assert (op, data, deadline) == ("discover", None, 10.25)
        assert isinstance(future, Completed)
        future.set_result(({"quote": {}}, None))

    client._state = "OPEN"
    client._loop = NS(call_soon_threadsafe=lambda callback: callback())
    client._wake = NS(set=consume)
    monkeypatch.setattr(m, "Future", Completed)
    monkeypatch.setattr(m, "time", NS(perf_counter=lambda: 10))
    monkeypatch.setattr(m, "remaining_execution_seconds", lambda: 0.25)
    assert client._submit("discover", None) == {"quote": {}}
    assert waits == [0.75] and client._queue.empty()


def test_submit_rejections(monkeypatch):
    client = m.mcp_client(url=URL)
    with pytest.raises(m._ProtocolError) as error:
        client._submit("discover", None)
    assert error.value.args == ("MCP client is not open",)
    client._state = "OPEN"
    monkeypatch.setattr(m, "remaining_execution_seconds", lambda: 0)
    with pytest.raises(m._ProtocolError) as error:
        client._submit("discover", None)
    assert error.value.args == ("MCP shared deadline exceeded",)
    assert client._queue.empty()


def test_failed_discovery_clears_authorizations():
    client = m.mcp_client(url=URL)
    client._guard = NS(authorized={"quote", "budget"})
    client._state = "CLOSED"
    with pytest.raises(m._ProtocolError, match="^MCP client is not open$"):
        client.discover()
    assert client._guard.authorized == set()


def test_binding_requires_both_models_and_preserves_identity():
    client = m.mcp_client(url=URL)
    client._guard = NS(authorized=set())
    client._state = "OPEN"
    client._inventory["quote"] = {
        "inputSchema": QuoteInput.model_json_schema(),
        "outputSchema": QuoteOutput.model_json_schema(),
    }
    with pytest.raises(TypeError) as error:
        client.tool("quote", input_schema=int, output_schema=QuoteOutput)
    assert error.value.args == ("MCP binding requires explicit Pydantic schemas",)
    with pytest.raises(ValueError, match="^MCP schema mismatch$"):
        client.tool("quote", input_schema=QuoteInput, output_schema=QuoteInput)
    assert client._bound == client._guard.authorized == set()
    tool = client.tool("quote", input_schema=QuoteInput, output_schema=QuoteOutput)
    assert tool.inspect()["name"] == "quote"
    assert client._bound == client._guard.authorized == {"quote"}


def test_owner_serializes_catalogue_and_limits_results(monkeypatch):
    client = m.mcp_client(url=URL)
    client._state = "OPEN"
    dumps = []
    schema = {"type": "object"}
    descriptor = {"name": "quote", "inputSchema": schema, "outputSchema": schema}

    def dump(**options):
        dumps.append(options)
        return descriptor.copy()

    class Session:
        async def initialize(self):
            return NS(protocolVersion="2025-11-25", capabilities=NS(tools={}))

        async def list_tools(self, **kwargs):
            return NS(tools=[NS(name="quote", model_dump=dump)], nextCursor=None)

        async def call_tool(self, *args, **kwargs):
            return NS(isError=False, structuredContent={"answer": "x" * (1024 * 1024)})

    @asynccontextmanager
    async def stream(*args, **kwargs):
        yield None, None, None

    @asynccontextmanager
    async def session(*args, **kwargs):
        yield Session()

    monkeypatch.setattr(m, "_physical_transport", lambda: httpx.MockTransport(
        lambda request: pytest.fail("unexpected transport request")))
    monkeypatch.setattr(streamable_http, "streamable_http_client", stream)
    monkeypatch.setattr(m, "_profile_session", session)
    ready, inventory, call = Future(), Future(), Future()
    deadline = m.time.perf_counter() + 10
    client._queue.put_nowait(("discover", None, inventory, deadline))
    client._queue.put_nowait(("call", ("quote", {}, schema, schema), call, deadline))
    client._queue.put_nowait(None)
    asyncio.run(client._owner(ready))
    assert ready.result(timeout=0) is True
    assert inventory.result(timeout=0) == ({"quote": descriptor}, None)
    assert dumps == [{"mode": "json", "exclude_none": True}]
    error, receipt = call.result(timeout=0)
    assert type(error) is m._ProtocolError and receipt is None
    assert error.args == ("MCP call failed or deadline exceeded",)

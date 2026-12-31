"""C3a: owned lifecycle/queue cleanup with real SDK and inert HTTPX only."""
import asyncio
from concurrent.futures import Future
import hashlib
import json
from pathlib import Path
import threading

import httpx
import pytest

import agentic_systems as toolkit
from test_client import endpoint as endpoint
from test_guard_semantic_boundaries import URL, bridge, deny_physical  # noqa: F401
from test_session_handle_contracts import initial, request


SOURCE_SHA = '4c9a2beb645be996c4463a5923d7b804c6f3adca232357959ebc67a4856f769a'
SID = 'SYNTHETIC-OWNED-SESSION'


@pytest.fixture(autouse=True)
def current_source_only():
    assert hashlib.sha256(Path(bridge.__file__).read_bytes()).hexdigest() == SOURCE_SHA


def test_public_entry_state_daemon_and_idempotent_closed_client(endpoint):
    client = toolkit.mcp_client(url=URL)
    endpoint.clients.append(client)
    original = endpoint.handle
    states = []

    async def handle(request):
        if json.loads(request.content)['method'] == 'initialize':
            states.append(client.inspect()['state'])
        return await original(request)

    endpoint.handle = handle
    with client as entered:
        assert entered is client and states == ['OPENING']
        assert client.inspect()['state'] == 'OPEN'
        assert client._thread.daemon is True and client._thread.is_alive()
        client.discover()
        count = len(endpoint.calls)
        with pytest.raises(RuntimeError):
            client.__enter__()
        assert len(endpoint.calls) == count
    assert client.inspect()['state'] == 'CLOSED' and not client._thread.is_alive()
    assert all(transport.closed for transport in endpoint.transports)
    count = len(endpoint.calls)
    client.__exit__(None, None, None)
    with pytest.raises(RuntimeError):
        client.__enter__()
    with pytest.raises(bridge._ProtocolError):
        client.discover()
    assert len(endpoint.calls) == count


@pytest.mark.parametrize('mode', ['bad-initialize', 'wrong-profile'])
def test_public_failed_initialization_closes_and_never_grants_or_reopens(endpoint, mode):
    endpoint.mode = mode
    if mode == 'wrong-profile':
        endpoint.protocol = '2024-11-05'
    client = toolkit.mcp_client(url=URL, timeout_s=0.5)
    endpoint.clients.append(client)
    with pytest.raises(bridge._ProtocolError):
        client.__enter__()
    client._thread.join(timeout=2)
    assert not client._thread.is_alive() and client.inspect()['state'] == 'CLOSED'
    assert all(transport.closed for transport in endpoint.transports)
    assert endpoint.business() == []
    count = len(endpoint.calls)
    with pytest.raises(RuntimeError):
        client.__enter__()
    assert len(endpoint.calls) == count


def test_exact_zero_shared_budget_does_not_enqueue_wake_or_dispatch(endpoint, monkeypatch):
    with endpoint.client() as client:
        count = len(endpoint.calls)
        queued = client._queue.qsize()
        monkeypatch.setattr(bridge, 'remaining_execution_seconds', lambda: 0.0)
        with pytest.raises(bridge._ProtocolError):
            client.discover()
        assert client._queue.qsize() == queued and len(endpoint.calls) == count


def test_close_cancels_queued_futures_then_completes_only_inflight_owned_call(endpoint):
    started = threading.Event()
    drained = threading.Event()
    gate = []
    original = endpoint.handle

    async def handle(request):
        if json.loads(request.content)['method'] == 'tools/call':
            release = asyncio.Event()
            gate.append(release)
            started.set()
            await release.wait()
        return await original(request)

    endpoint.handle = handle

    class ObservedFuture(Future):
        def cancel(self):
            result = super().cancel()
            drained.set()
            return result

    with endpoint.client() as client:
        operation = endpoint.bind(client)
        results, errors = [], []

        def call():
            results.append(operation.run({'quantity': 6}))

        def close():
            try:
                client.__exit__(None, None, None)
            except BaseException as error:
                errors.append(error)

        worker = threading.Thread(target=call, daemon=True)
        closer = threading.Thread(target=close, daemon=True)
        first, second = Future(), ObservedFuture()
        worker.start()
        try:
            assert started.wait(2)
            client._queue.put_nowait(('discover', None, first, float('inf')))
            client._queue.put_nowait(None)  # Existing sentinel must not be indexed as a request.
            client._queue.put_nowait(('discover', None, second, float('inf')))
            closer.start()
            assert drained.wait(2)
            assert first.cancelled() and second.cancelled()
            assert client.inspect()['state'] == 'CLOSING'
        finally:
            if gate:
                client._loop.call_soon_threadsafe(gate[0].set)
            worker.join(timeout=2)
            if closer.ident is not None:
                closer.join(timeout=2)
        assert not errors and not worker.is_alive() and not closer.is_alive()
        assert not client._thread.is_alive() and client.inspect()['state'] == 'CLOSED'
        assert len(results) == 1 and results[0].ok
        assert results[0].data == {'total_cents': 26460} and len(endpoint.business()) == 1
        assert len([x for x in endpoint.calls if x['method'] == 'tools/list']) == 1


class OwnedWire(httpx.MockTransport):
    def __init__(self, status=204, mode='ok'):
        super().__init__(self.handle)
        self.status = status
        self.mode = mode
        self.requests = []
        self.responses = []
        self.closes = 0

    async def handle(self, request):
        self.requests.append(request)
        if request.method == 'DELETE':
            if self.mode == 'error':
                raise RuntimeError('SYNTHETIC-NOT-FOR-CONTROLS')
            if self.mode == 'timeout':
                await asyncio.Event().wait()
            response = httpx.Response(self.status)
        else:
            response = httpx.Response(200, json=initial(), headers={'mcp-session-id': SID})
        self.responses.append(response)
        return response

    async def aclose(self):
        self.closes += 1
        await super().aclose()


@pytest.mark.parametrize('status,completed', [
    (200, True), (202, True), (204, True), (404, True),
    (203, False), (205, False), (500, False),
])
def test_owned_session_delete_identity_status_and_idempotent_cleanup(status, completed):
    wire = OwnedWire(status)
    session = bridge._SessionTransport(URL, wire, 0.1)

    async def run():
        response = await session.handle_async_request(request())
        await response.aclose()
        assert session._initialized and session._sid == SID
        await session.aclose()
        await session.aclose()
        with pytest.raises(bridge._ProtocolError):
            await session.handle_async_request(request())

    asyncio.run(run())
    assert [x.method for x in wire.requests] == ['POST', 'DELETE']
    delete = wire.requests[1]
    assert str(delete.url) == URL and delete.headers['mcp-session-id'] == SID
    assert delete.headers['mcp-protocol-version'] == '2025-11-25' and delete.content == b''
    assert session.controls == [{'method': 'session/close', 'status': status, 'completed': completed}]
    assert SID not in json.dumps(session.controls)
    assert wire.closes == 1 and all(response.is_closed for response in wire.responses)


@pytest.mark.parametrize('mode', ['error', 'timeout'])
def test_owned_delete_failure_is_one_attempt_redacted_and_inner_still_closed(mode):
    wire = OwnedWire(mode=mode)
    session = bridge._SessionTransport(URL, wire, 0.02)

    async def run():
        response = await session.handle_async_request(request())
        await response.aclose()
        await session.aclose()
        await session.aclose()

    asyncio.run(run())
    assert [x.method for x in wire.requests] == ['POST', 'DELETE'] and wire.closes == 1
    assert session.controls == [{'method': 'session/close', 'status': 'FAILED', 'completed': False}]
    assert SID not in json.dumps(session.controls) and 'SYNTHETIC-NOT-FOR-CONTROLS' not in json.dumps(session.controls)
    assert session._sid is None


def test_session_without_owned_identifier_closes_inner_without_delete():
    wire = OwnedWire()
    session = bridge._SessionTransport(URL, wire, 0.1)
    asyncio.run(session.aclose())
    asyncio.run(session.aclose())
    assert wire.requests == [] and wire.closes == 1 and session.controls == []


def test_public_streamable_context_closes_only_owned_session_once(endpoint):
    original = endpoint.handle
    deletes = []

    async def handle(request):
        if request.method == 'DELETE':
            deletes.append((str(request.url), request.headers['mcp-session-id'],
                            request.headers['mcp-protocol-version']))
            return httpx.Response(204)
        response = await original(request)
        if json.loads(request.content)['method'] == 'initialize':
            response.headers['mcp-session-id'] = SID
        return response

    endpoint.handle = handle
    client = toolkit.mcp_client(url=URL, transport='streamable-http')
    endpoint.clients.append(client)
    with client:
        assert client.discover()[0]['name'] == 'quote'
        assert deletes == [] and endpoint.business() == []
    client.__exit__(None, None, None)
    assert deletes == [(URL, SID, '2025-11-25')]
    assert not client._thread.is_alive() and all(x.closed for x in endpoint.transports)
    assert client._session_transport.controls == [
        {'method': 'session/close', 'status': 204, 'completed': True}]

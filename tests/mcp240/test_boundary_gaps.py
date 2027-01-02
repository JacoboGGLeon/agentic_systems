"""Fail-closed boundaries using real SDK parsing and owned in-memory transports."""
import asyncio
import builtins
from concurrent.futures import ThreadPoolExecutor, wait
import importlib.metadata
import json
import queue
import socket
import threading
import time

import pytest

pytest.importorskip('mcp')
import httpx  # noqa: E402
import agentic_systems as toolkit  # noqa: E402
from agentic_systems import _mcp as bridge  # noqa: E402
from test_client import QuoteInput, QuoteOutput, URL, endpoint as endpoint  # noqa: E402
from test_loopback import tokyo  # noqa: E402


@pytest.mark.parametrize('missing', [False, True])
def test_optional_dependency_exact_version_or_missing_is_actionable(monkeypatch, missing):
    if missing:
        original = builtins.__import__

        def require(name, *args, **kwargs):
            if name == 'mcp':
                raise ImportError('synthetic absent optional dependency')
            return original(name, *args, **kwargs)

        monkeypatch.setattr(builtins, '__import__', require)
    else:
        original_version = importlib.metadata.version
        monkeypatch.setattr(importlib.metadata, 'version',
                            lambda name: '2.0.0' if name == 'mcp' else original_version(name))
    with pytest.raises(ImportError, match=r'\[mcp\].*1.30.0'):
        bridge._dependencies()


@pytest.mark.parametrize('value', [{1: 'invalid-key'}, {'value': object()}, {'value': b'bytes'},
                                  {'value': 'x' * bridge._LIMIT}, {'value': float('nan')}])
def test_json_rejects_nonportable_or_unbounded_values(value):
    with pytest.raises(bridge._ProtocolError):
        bridge._json_bytes(value)


def test_json_depth_and_duplicate_fields_rejected():
    value = None
    for _ in range(34):
        value = [value]
    with pytest.raises(bridge._ProtocolError, match='depth'):
        bridge._json_bytes(value)
    with pytest.raises(bridge._ProtocolError, match='duplicate'):
        bridge._decode(b'{"name":"a","name":"b"}')


@pytest.mark.parametrize('schema', [
    {'type': 'array'}, {'type': 'object', '$schema': 'https://json-schema.org/draft-07/schema'},
    {'type': 'object', '$id': 'https://invalid.test/schema'},
    {'type': 'object', '$dynamicRef': '#/properties'},
    {'type': 'object', '$ref': 'https://invalid.test/schema'},
    {'type': 'object', '$ref': 1},
])
def test_schema_features_never_trigger_remote_resolution(schema):
    with pytest.raises(ValueError):
        bridge._schema(schema)


def test_schema_validates_finite_data_without_including_private_payload():
    schema = bridge._schema({'type': 'object', 'properties': {'x': {'type': 'integer'}}, 'required': ['x']})
    with pytest.raises(bridge._ProtocolError, match='schema validation') as failure:
        bridge._validate(schema, {'x': 'SYNTHETIC_PRIVATE'})
    assert 'SYNTHETIC_PRIVATE' not in str(failure.value)
    assert bridge._resource_data({'groups': [{'public': True}, {'values': [1, 2]}]})['groups'][0]['public']
    with pytest.raises(bridge._ProtocolError, match='credential'):
        bridge._resource_data({'groups': [{'password': 'SYNTHETIC'}]})
    with pytest.raises(TypeError):
        toolkit.mcp_client(url=1)


@pytest.mark.parametrize('message,headers,response_headers,response_status,response_body', [
    ({'jsonrpc': '2.0', 'id': 1, 'method': 'ping'}, {}, {}, 200, b'{}'),
    ({'jsonrpc': '2.0', 'method': 'initialize'}, {}, {}, 200, b'{}'),
    ({'jsonrpc': '2.0', 'id': 1, 'method': 'resources/list'}, {}, {}, 200, b'{}'),
    ({'jsonrpc': '2.0', 'id': 1, 'method': 'resources/read', 'params': {'uri': 'mcp://tokyo/menu'}}, {}, {}, 200, b'{}'),
    ({'jsonrpc': '2.0', 'method': 'notifications/initialized'}, {}, {}, 200, b''),
    ({'jsonrpc': '2.0', 'method': 'notifications/initialized'}, {}, {}, 202, b'nonempty'),
    ({'jsonrpc': '2.0', 'method': 'notifications/initialized'}, {}, {'mcp-session-id': 'private'}, 202, b''),
    ({'jsonrpc': '2.0', 'method': 'notifications/initialized'}, {}, {'content-encoding': 'br'}, 202, b''),
])
def test_physical_boundary_denies_unsupported_operations_and_response_state(
        message, headers, response_headers, response_status, response_body):
    async def run():
        sends = []

        def receive(request):
            sends.append(request)
            return httpx.Response(response_status, headers=response_headers, content=response_body)

        guard = bridge._GuardTransport(URL, httpx.MockTransport(receive))
        with pytest.raises(bridge._ProtocolError):
            await guard.handle_async_request(httpx.Request('POST', URL, headers=headers, json=message))
        assert len(sends) <= 1
    asyncio.run(run())


def test_request_ledger_has_hard_cap_without_extra_wire_send():
    async def run():
        sends = []
        guard = bridge._GuardTransport(URL, httpx.MockTransport(
            lambda request: (sends.append(1), httpx.Response(202))[1]))
        for _ in range(4096):
            await guard.handle_async_request(httpx.Request('POST', URL, json={
                'jsonrpc': '2.0', 'method': 'notifications/initialized'}))
        with pytest.raises(bridge._ProtocolError, match='ledger limit'):
            await guard.handle_async_request(httpx.Request('POST', URL, json={
                'jsonrpc': '2.0', 'method': 'notifications/initialized'}))
        assert len(guard.records) == len(sends) == 4096
        await guard.aclose()
    asyncio.run(run())


def test_client_closed_reopen_and_binding_contracts(endpoint):
    client = toolkit.mcp_client(url=URL)
    assert 'NEW' in repr(client)
    with pytest.raises(bridge._ProtocolError, match='not open'):
        client.tool('quote', input_schema=QuoteInput, output_schema=QuoteOutput)
    with endpoint.client() as client:
        with pytest.raises(RuntimeError, match='reopened'):
            client.__enter__()
        client.discover()
        for invalid in ('bad tool', ''):
            with pytest.raises(ValueError):
                client.tool(invalid, input_schema=QuoteInput, output_schema=QuoteOutput)
        with pytest.raises(TypeError, match='Pydantic'):
            client.tool('quote', input_schema=dict, output_schema=QuoteOutput)
        with pytest.raises(ValueError, match='schema mismatch'):
            client.tool('quote', input_schema=QuoteOutput, output_schema=QuoteOutput)
        client.tool('quote', input_schema=QuoteInput, output_schema=QuoteOutput)
        with pytest.raises(ValueError, match='duplicate'):
            client.tool('quote', input_schema=QuoteInput, output_schema=QuoteOutput)
    client.__exit__(None, None, None)
    assert not client._thread.is_alive()


class Pages:
    def __init__(self, mode):
        self.mode = mode
        self.calls = []

    async def handle(self, request):
        body = json.loads(request.content)
        self.calls.append(body)
        method = body['method']
        if method.startswith('notifications/'):
            return httpx.Response(202)
        if method == 'initialize':
            result = {'protocolVersion': '2025-11-25', 'capabilities': {'tools': {}, 'resources': {}},
                      'serverInfo': {'name': 'pages', 'version': '1'}}
        elif method == 'tools/list':
            result = {'tools': [], 'nextCursor': str(len(self.calls))}
            if self.mode == 'tool-cycle':
                result['nextCursor'] = 'same'
        elif method == 'resources/list':
            resources = [{'uri': 'mcp://tokyo/menu', 'name': 'menu', 'mimeType': 'application/json'}]
            result = {'resources': resources}
            if self.mode == 'resource-cycle':
                result = {'resources': [], 'nextCursor': 'same'}
            elif self.mode == 'resource-pages':
                result = {'resources': [], 'nextCursor': str(len(self.calls))}
            elif self.mode == 'duplicate':
                result['resources'] *= 2
            elif self.mode == 'mime':
                resources[0]['mimeType'] = 'text/plain'
            elif self.mode == 'large':
                result['resources'] = [{'uri': f'mcp://tokyo/item{i}', 'name': f'item{i}',
                                        'mimeType': 'application/json'} for i in range(65)]
        elif method == 'resources/read':
            result = {'contents': []}
        else:
            pytest.fail('Unexpected fixture method')
        return httpx.Response(200, json={'jsonrpc': '2.0', 'id': body['id'], 'result': result})


@pytest.mark.parametrize('mode', ['resource-cycle', 'resource-pages', 'duplicate', 'mime', 'large',
                                  'tool-cycle', 'tool-pages', 'empty-read'])
def test_resource_and_tool_pagination_bounds_are_real_sdk_checked(monkeypatch, mode):
    pages = Pages(mode)
    monkeypatch.setattr(bridge, '_physical_transport', lambda: httpx.MockTransport(pages.handle))
    with toolkit.mcp_client(url=URL) as client:
        with pytest.raises(bridge._ProtocolError):
            if mode.startswith('tool-'):
                client.discover()
            elif mode == 'empty-read':
                client.discover_resources()
                client.read_resource('mcp://tokyo/menu')
            else:
                client.discover_resources()
        assert client.inspect()['authorized_tools'] == []
        assert len([c for c in pages.calls if c['method'] in ('tools/list', 'resources/list')]) <= 8


@pytest.mark.parametrize('options,error', [
    ({'name': ''}, ValueError), ({'tools': ()}, ValueError),
    ({'tools': (tokyo.quote,) * 65}, ValueError), ({'resources': []}, TypeError),
    ({'resources': {f'mcp://tokyo/item{i}': {} for i in range(65)}}, ValueError),
])
def test_server_declaration_safe_limits(options, error):
    kwargs = {'name': 'boundary', 'tools': (tokyo.quote,)}
    kwargs.update(options)
    with pytest.raises(error):
        toolkit.mcp_server(**kwargs)


def test_server_requires_explicit_schemas_and_valid_run_destination():
    @toolkit.tool
    def manual(x: int) -> dict:
        return {'x': x}

    with pytest.raises(ValueError, match='explicit input and output'):
        toolkit.mcp_server(name='no-schema', tools=(manual,))
    declaration = toolkit.mcp_server(name='safe', tools=(tokyo.quote,))
    for kwargs in ({'host': '0.0.0.0'}, {'port': True}, {'port': 0}, {'port': 65536}):
        with pytest.raises(ValueError, match='loopback'):
            declaration.run(**kwargs)


def test_server_rejects_65_distinct_tools_before_startup():
    def quote(payload):
        return {'total_cents': payload.quantity * 4410}

    tools = tuple(toolkit.tool(name=f'quote{i}', input_schema=tokyo.QuoteInput,
                               output_schema=tokyo.QuoteOutput)(quote) for i in range(65))
    with pytest.raises(ValueError, match='1-64'):
        toolkit.mcp_server(name='too-many', tools=tools)


def test_server_handlers_enforce_allowlist_input_and_business_failure(local_server):
    with httpx.Client(trust_env=False) as http:
        for number, (name, arguments) in enumerate((('not-selected', {}), ('quote', {'quantity': '6'}),
                                                     ('quote', {'quantity': 0})), 1):
            response = http.post(local_server, headers={'Accept': 'application/json, text/event-stream',
                                 'MCP-Protocol-Version': '2025-11-25'}, json={
                'jsonrpc': '2.0', 'id': number, 'method': 'tools/call',
                'params': {'name': name, 'arguments': arguments}})
            assert response.status_code == 200
            assert response.json()['result']['isError'] is True
        response = http.post(local_server, headers={'Accept': 'application/json, text/event-stream',
                             'MCP-Protocol-Version': '2025-11-25'}, json={
            'jsonrpc': '2.0', 'id': 4, 'method': 'resources/read',
            'params': {'uri': 'mcp://tokyo/not-selected'}})
        assert response.status_code == 200 and 'error' in response.json()


def test_close_cancels_queued_calls_without_dispatching_them(endpoint):
    with endpoint.client(timeout_s=0.3) as client:
        operation = endpoint.bind(client)
        endpoint.mode = 'wait'
        with ThreadPoolExecutor(max_workers=16) as workers:
            futures = [workers.submit(operation.run, {'quantity': 1}) for _ in range(16)]
            assert endpoint.started.wait(1)
            deadline = time.monotonic() + 2
            while client._queue.qsize() < 12 and time.monotonic() < deadline:
                time.sleep(0.005)
            assert client._queue.qsize() >= 12
            client.__exit__(None, None, None)
            assert all(not future.result(timeout=2).ok for future in futures)
        assert len(endpoint.business()) == 1
        assert not client._thread.is_alive()


def test_overloaded_client_queue_is_bounded_and_abandoned_calls_are_skipped(endpoint):
    with endpoint.client(timeout_s=0.15) as client:
        operation = endpoint.bind(client)
        endpoint.mode = 'wait'
        with ThreadPoolExecutor(max_workers=72) as workers:
            futures = [workers.submit(operation.run, {'quantity': 1}) for _ in range(72)]
            assert endpoint.started.wait(1)
            results = [future.result(timeout=3) for future in futures]
        assert all(not result.ok for result in results)
        deadline = time.monotonic() + 1
        while client._queue.qsize() and time.monotonic() < deadline:
            time.sleep(0.005)
        assert client._queue.qsize() == 0
        assert len(endpoint.business()) < 72


def test_shorter_queued_deadline_expires_before_its_dispatch(endpoint):
    with endpoint.client(timeout_s=0.3) as client:
        operation = endpoint.bind(client)
        endpoint.mode = 'wait'
        actor = toolkit.Agent('deadline', runtime=toolkit.runtime(provider='python-runtime'),
                              skills=(toolkit.skill(name='remote', tools=(operation,)),))
        with ThreadPoolExecutor(max_workers=2) as workers:
            first = workers.submit(operation.run, {'quantity': 1})
            assert endpoint.started.wait(1)
            second = workers.submit(actor.run, {'quantity': 2}, timeout_s=0.03)
            assert not first.result(timeout=2).ok
            assert not second.result(timeout=2).ok
        assert len(endpoint.business()) == 1


def test_elapsed_native_deadline_rejects_before_remote_dispatch(endpoint):
    with endpoint.client(timeout_s=1) as client:
        endpoint.bind(client)

        rejected = []
        finished = threading.Event()
        observed = []

        @toolkit.tool
        def delayed(quantity: int) -> dict:
            try:
                if quantity == 2:
                    # Wait out the actual inherited budget after Tool entry.
                    remaining = bridge.remaining_execution_seconds()
                    observed.append(remaining)
                    if remaining is not None:
                        time.sleep(max(0, remaining) + 0.02)
                client.discover()
            except bridge._ProtocolError as error:
                rejected.append(str(error))
            finally:
                finished.set()
            return {'quantity': quantity}

        actor = toolkit.Agent('expired', runtime=toolkit.runtime(provider='python-runtime'),
                              skills=(toolkit.skill(name='delayed', tools=(delayed,)),)).compile()
        assert actor.run({'quantity': 1}).ok
        finished.clear()
        before = len(endpoint.calls)
        actor.run({'quantity': 2}, timeout_s=1)
        assert finished.wait(5)
        assert len(observed) == 1 and 0 < observed[0] <= 1
        assert len(endpoint.calls) == before
        assert not endpoint.business()
        assert rejected == ['MCP shared deadline exceeded']


def test_slow_owned_transport_cleanup_reports_deadline_and_eventually_stops(monkeypatch):
    from test_client import MockEndpoint
    endpoint = MockEndpoint()
    started = threading.Event()
    finished = threading.Event()

    class SlowClose(httpx.MockTransport):
        async def aclose(self):
            started.set()
            await asyncio.sleep(2.3)
            await super().aclose()
            finished.set()

    monkeypatch.setattr(bridge, '_physical_transport', lambda: SlowClose(endpoint.handle))
    client = toolkit.mcp_client(url=URL, timeout_s=0.05)
    client.__enter__()
    try:
        with pytest.raises(bridge._ProtocolError, match='cleanup deadline'):
            client.__exit__(None, None, None)
        assert started.is_set()
    finally:
        client._thread.join(timeout=3)
        assert finished.is_set() and not client._thread.is_alive()


def test_server_run_forwards_explicit_loopback_configuration(monkeypatch):
    import uvicorn
    observed = []
    monkeypatch.setattr(uvicorn, 'run', lambda app, **kwargs: observed.append((app, kwargs)))
    toolkit.mcp_server(name='entrypoint', tools=(tokyo.quote,)).run(port=8765)
    assert len(observed) == 1
    assert observed[0][1] == {'host': '127.0.0.1', 'port': 8765,
                               'access_log': False, 'log_level': 'warning'}


def test_close_race_after_owner_dequeues_resolves_waiter_without_wire_dispatch(endpoint):
    dequeued = threading.Event()
    resume = threading.Event()
    client = toolkit.mcp_client(url=URL)

    class ScheduledQueue(queue.Queue):
        """Fix the interleaving at the queue boundary, never replace SDK operations."""
        def get_nowait(self):
            entry = super().get_nowait()
            if entry is not None and threading.current_thread() is client._thread:
                dequeued.set()
                assert resume.wait(2)
            return entry

    client._queue = ScheduledQueue(maxsize=64)
    endpoint.clients.append(client)
    client.__enter__()
    try:
        with ThreadPoolExecutor(max_workers=2) as workers:
            discover = workers.submit(client.discover)
            assert dequeued.wait(1)
            closing = workers.submit(client.__exit__, None, None, None)
            deadline = time.monotonic() + 1
            while client.inspect()['state'] != 'CLOSING' and time.monotonic() < deadline:
                time.sleep(0.001)
            assert client.inspect()['state'] == 'CLOSING'
            resume.set()
            with pytest.raises(bridge._ProtocolError, match='closing'):
                discover.result(timeout=2)
            closing.result(timeout=2)
        assert not [call for call in endpoint.calls if call['method'] == 'tools/list']
    finally:
        resume.set()
        client.__exit__(None, None, None)


def test_server_reports_failed_native_tool_without_remote_exception_text():
    import uvicorn

    @toolkit.tool(name='failure', input_schema=tokyo.QuoteInput, output_schema=tokyo.QuoteOutput)
    def failure(payload):
        raise ValueError('SYNTHETIC_PRIVATE_FAILURE')

    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]
    declaration = toolkit.mcp_server(name='failure-fixture', tools=(failure,))
    server = uvicorn.Server(uvicorn.Config(declaration._app(port), host='127.0.0.1', port=port,
                                          access_log=False, log_level='critical'))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 5
        while not server.started and thread.is_alive() and time.monotonic() < deadline:
            time.sleep(0.01)
        assert server.started
        with httpx.Client(trust_env=False) as http:
            response = http.post(f'http://127.0.0.1:{port}/mcp', headers={
                'Accept': 'application/json, text/event-stream', 'MCP-Protocol-Version': '2025-11-25'},
                json={'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
                      'params': {'name': 'failure', 'arguments': {'quantity': 6}}})
        assert response.status_code == 200 and response.json()['result']['isError'] is True
        assert response.json()['result']['content'][0]['text'] == 'Tool failed'
        assert 'SYNTHETIC_PRIVATE_FAILURE' not in response.text
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        assert not thread.is_alive()


def test_abandoned_waiter_is_skipped_after_owner_dequeue(endpoint):
    dequeued = threading.Event()
    resume = threading.Event()
    client = toolkit.mcp_client(url=URL, timeout_s=2.0)

    class ScheduledQueue(queue.Queue):
        def get_nowait(self):
            entry = super().get_nowait()
            if entry is not None and threading.current_thread() is client._thread:
                dequeued.set()
                assert resume.wait(2)
            return entry

    client._queue = ScheduledQueue(maxsize=64)
    endpoint.clients.append(client)
    client.__enter__()
    try:
        # Limit the queued operation independently of session setup and shutdown.
        from unittest.mock import patch
        with patch.object(client, "timeout_s", 0.05), ThreadPoolExecutor(max_workers=1) as worker:
            waiting = worker.submit(client.discover)
            assert dequeued.wait(1)
            with pytest.raises(bridge._ProtocolError, match='queue or deadline'):
                waiting.result(timeout=2)
            resume.set()
        client.__exit__(None, None, None)
        assert not [call for call in endpoint.calls if call['method'] == 'tools/list']
    finally:
        resume.set()
        client.__exit__(None, None, None)


def test_fatal_owned_transport_with_full_queue_leaves_no_thread_or_waiter(endpoint, monkeypatch):
    started = threading.Event()
    release = threading.Event()
    ready = threading.Barrier(65, timeout=10)
    fatal = threading.Event()

    class PhysicalFatal(BaseException):
        pass

    async def receive(request):
        message = json.loads(request.content)
        if message['method'] == 'tools/call':
            endpoint.calls.append(message)
            started.set()
            while not release.is_set():
                await asyncio.sleep(0.001)
            fatal.set()
            raise PhysicalFatal('synthetic owned physical transport failure')
        return await endpoint.handle(request)

    monkeypatch.setattr(bridge, '_physical_transport', lambda: httpx.MockTransport(receive))
    # Start all callers before the first request. Keep its budget longer
    # than queue setup, so a timeout cannot stand in for the fatal event.
    with endpoint.client(timeout_s=2) as client:
        operation = endpoint.bind(client)

        def invoke():
            if ready.wait() != 0:
                assert started.wait(3)
            return operation.run({'quantity': 1})

        with ThreadPoolExecutor(max_workers=65) as workers:
            futures = [workers.submit(invoke) for _ in range(65)]
            try:
                assert started.wait(10)
                deadline = time.monotonic() + 1.5
                while client._queue.qsize() < 64 and time.monotonic() < deadline:
                    time.sleep(0.001)
                assert client._queue.qsize() == 64
                assert not any(future.done() for future in futures)
            finally:
                release.set()
            assert not wait(futures, timeout=3).not_done
            assert fatal.is_set()
            assert all(not future.result().ok for future in futures)
        client._thread.join(timeout=2)
        assert not client._thread.is_alive()
        assert client.inspect()['state'] == 'CLOSED'
        assert len(endpoint.business()) == 1


@pytest.mark.parametrize('mode', ['open', 'closed', 'blocked'])
def test_best_effort_cancel_uses_real_session_channels_and_does_not_replay(mode):
    import anyio
    from mcp import ClientSession

    async def run():
        read_sender, read_receiver = anyio.create_memory_object_stream(0)
        write_sender, write_receiver = anyio.create_memory_object_stream(0)
        session = ClientSession(read_receiver, write_sender)
        observed = []
        try:
            if mode == 'closed':
                await write_sender.aclose()
            started = time.monotonic()
            if mode == 'open':
                async def receive():
                    observed.append(await write_receiver.receive())

                async with anyio.create_task_group() as tasks:
                    tasks.start_soon(receive)
                    await bridge._cancel_abandoned(session, 'owned-call-7')
                assert len(observed) == 1
                notification = observed[0].message.root
                assert notification.method == 'notifications/cancelled'
                assert notification.params['requestId'] == 'owned-call-7'
                assert notification.params['reason'] == 'Local call abandoned'
            else:
                # The SDK itself raises ClosedResourceError or blocks at its
                # actual zero-buffer write channel; no SDK method is patched.
                await bridge._cancel_abandoned(session, 7)
                assert observed == []
            assert time.monotonic() - started < 1
        finally:
            for stream in (read_sender, read_receiver, write_sender, write_receiver):
                await stream.aclose()

    asyncio.run(run())

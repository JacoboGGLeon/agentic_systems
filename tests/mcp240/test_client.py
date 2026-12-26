"""Public client contracts against real MCP SDK and owned in-memory HTTP."""
import asyncio
from contextlib import contextmanager
import json
import queue
import threading
import time

import pytest
from pydantic import BaseModel, ConfigDict, Field

pytest.importorskip('mcp')
httpx = pytest.importorskip('httpx')

import agentic_systems as toolkit  # noqa: E402
from agentic_systems import _mcp as bridge  # noqa: E402


URL = 'http://127.0.0.1:8765/mcp'
PROFILE = '2025-11-25'
PRIVATE = 'SYNTHETIC_PRIVATE_DO_NOT_LOG'


class QuoteInput(BaseModel):
    model_config = ConfigDict(strict=True, extra='forbid')
    quantity: int = Field(gt=0)
    premium: bool = True


class QuoteOutput(BaseModel):
    model_config = ConfigDict(strict=True, extra='forbid')
    total_cents: int = Field(ge=0)


class MockEndpoint:
    def __init__(self):
        self.calls = []
        self.clients = []
        self.transports = []
        self.mode = 'ok'
        self.protocol = PROFILE
        self.capabilities = {'tools': {'listChanged': False}}
        self.started = threading.Event()
        self.cancelled = threading.Event()
        self.release = threading.Event()
        self.pending_finished = threading.Event()
        self.descriptor = {
            'name': 'quote', 'description': 'UNTRUSTED_INSTRUCTIONS_DO_NOT_INJECT',
            'inputSchema': QuoteInput.model_json_schema(), 'outputSchema': QuoteOutput.model_json_schema(),
            'annotations': {'readOnlyHint': False, 'destructiveHint': True},
        }

    async def handle(self, request):
        payload = json.loads(request.content)
        self.calls.append(payload)
        method = payload['method']
        if method.startswith('notifications/'):
            if method == 'notifications/cancelled':
                self.cancelled.set()
            return httpx.Response(202)
        if method == 'initialize':
            result = {'protocolVersion': self.protocol, 'capabilities': self.capabilities,
                      'serverInfo': {'name': 'independent-test', 'version': '1'}}
            if self.mode == 'bad-initialize':
                result['serverInfo'] = PRIVATE
        elif method == 'tools/list':
            result = {'tools': [self.descriptor]}
            if self.mode == 'cycle':
                result['nextCursor'] = 'same-cursor'
            elif self.mode == 'duplicate':
                result['tools'] = [self.descriptor, self.descriptor]
        elif method == 'tools/call':
            assert payload['params']['name'] == 'quote'
            assert 'context' not in payload['params']['arguments']
            self.started.set()
            if self.mode == 'wait':
                try:
                    while not self.release.is_set():
                        await asyncio.sleep(0.005)
                finally:
                    self.pending_finished.set()
            if self.mode == 'transport-error':
                raise httpx.ConnectError(PRIVATE, request=request)
            if self.mode == 'malformed':
                return httpx.Response(200, headers={'Content-Type': 'application/json'}, content=b'{')
            if self.mode == 'bad-id':
                return httpx.Response(200, json={'jsonrpc': '2.0', 'id': 'different', 'result': {}})
            if self.mode == 'http-error':
                return httpx.Response(503, content=PRIVATE.encode())
            if self.mode == 'rpc-error':
                return httpx.Response(200, json={'jsonrpc': '2.0', 'id': payload['id'],
                                                 'error': {'code': -32603, 'message': PRIVATE}})
            if self.mode == 'is-error':
                result = {'isError': True, 'content': [{'type': 'text', 'text': PRIVATE}]}
            elif self.mode == 'text-only':
                result = {'isError': False, 'content': [{'type': 'text', 'text': '{"total_cents":26460}'}]}
            elif self.mode == 'bad-output':
                result = {'isError': False, 'content': [], 'structuredContent': {'total_cents': PRIVATE}}
            else:
                result = {'isError': False, 'content': [], 'structuredContent': {
                    'total_cents': payload['params']['arguments']['quantity'] * 4410}}
        else:
            pytest.fail('Unexpected SDK operation: ' + method)
        return httpx.Response(200, json={'jsonrpc': '2.0', 'id': payload['id'], 'result': result})

    @contextmanager
    def client(self, timeout_s=1):
        client = toolkit.mcp_client(url=URL, timeout_s=timeout_s)
        self.clients.append(client)
        with client:
            yield client

    def bind(self, client):
        client.discover()
        return client.tool('quote', input_schema=QuoteInput, output_schema=QuoteOutput)

    def business(self):
        return [call for call in self.calls if call['method'] == 'tools/call']


@pytest.fixture
def endpoint(monkeypatch):
    endpoint = MockEndpoint()

    class OwnedMock(httpx.MockTransport):
        def __init__(self):
            super().__init__(endpoint.handle)
            self.closed = False

        async def aclose(self):
            self.closed = True
            await super().aclose()

    def physical():
        transport = OwnedMock()
        endpoint.transports.append(transport)
        return transport

    monkeypatch.setattr(bridge, '_physical_transport', physical)
    yield endpoint
    # Release only synthetic work owned by this fixture, even after a failing
    # assertion. Never inspect/cancel any unrelated task, socket or process.
    endpoint.release.set()
    for client in endpoint.clients:
        thread = getattr(client, '_thread', None)
        if thread is not None:
            try:
                client.__exit__(None, None, None)
            except Exception:
                pass
            if thread.is_alive():
                try:
                    client._queue.put_nowait(None)
                except queue.Full:
                    pass
                thread.join(timeout=2)
            assert not thread.is_alive(), 'Owned MCP owner thread leaked'


def test_construction_discovery_and_metadata_never_grant_permissions(endpoint):
    client = toolkit.mcp_client(url=URL)
    assert endpoint.calls == [] and client.inspect()['state'] == 'NEW'
    with endpoint.client() as client:
        assert client.inspect()['authorized_tools'] == []
        inventory = client.discover()
        assert [tool['name'] for tool in inventory] == ['quote']
        assert client.inspect()['authorized_tools'] == [] and endpoint.business() == []
        inventory[0]['inputSchema']['type'] = 'array'
        with pytest.raises(ValueError, match='missing'):
            client.tool('not-listed', input_schema=QuoteInput, output_schema=QuoteOutput)
        operation = client.tool('quote', input_schema=QuoteInput, output_schema=QuoteOutput)
        assert client.inspect()['authorized_tools'] == ['quote']
        assert 'UNTRUSTED' not in operation.description
        assert operation.metadata == {'retryable': False}
        assert endpoint.business() == []


def test_public_tool_preserves_one_event_and_exact_wire_correlation(endpoint):
    with endpoint.client() as client:
        operation = endpoint.bind(client)
        context = toolkit.Context({'private_reference': PRIVATE})
        result = operation.run({'quantity': 6}, context=context)
        assert isinstance(result, toolkit.RunResult) and result.ok
        assert result.data == {'total_cents': 26460} and result.check_invariants().ok
        assert len(result.tool_events) == 1 and result.tool_events[0].ok
        assert result.usage['tool_calls'] == 1 and result.usage.get('inference_requests', 0) == 0
        wire, = endpoint.business()
        receipt = result.meta['mcp']
        assert receipt == result.tool_events[0].meta['mcp']
        assert receipt['id'] == wire['id'] and receipt['method'] == 'tools/call'
        assert receipt['tool'] == 'quote' and receipt['status'] == 200
        assert PRIVATE not in json.dumps(endpoint.calls)
        assert len([call for call in endpoint.calls if call['method'] == 'tools/list']) == 1
    assert all(transport.closed for transport in endpoint.transports)


def test_arun_concurrency_keeps_unique_receipts_and_closed_calls_have_none(endpoint):
    with endpoint.client() as client:
        operation = endpoint.bind(client)

        async def invoke():
            return await asyncio.gather(*(operation.arun({'quantity': quantity}) for quantity in (1, 2, 3)))

        results = asyncio.run(invoke())
        assert [result.data['total_cents'] for result in results] == [4410, 8820, 13230]
        assert len({result.meta['mcp']['id'] for result in results}) == 3
        assert all(len(result.tool_events) == 1 for result in results)
    previous = len(endpoint.calls)
    closed = operation.run({'quantity': 6})
    assert not closed.ok and closed.meta.get('mcp') is None
    assert 'mcp' not in closed.tool_events[0].meta
    assert len(endpoint.calls) == previous


@pytest.mark.parametrize('mode', ['is-error', 'rpc-error', 'bad-output', 'text-only', 'http-error',
                                  'transport-error', 'malformed', 'bad-id'])
def test_remote_failures_are_native_failures_and_redacted(endpoint, caplog, mode):
    with endpoint.client(timeout_s=0.2) as client:
        operation = endpoint.bind(client)
        endpoint.mode = mode
        result = operation.run({'quantity': 6})
        assert not result.ok and result.check_invariants().ok
        assert len(result.tool_events) == 1 and not result.tool_events[0].ok
        assert len(endpoint.business()) == 1
        assert PRIVATE not in json.dumps(result.to_dict())
        assert PRIVATE not in json.dumps(client.inspect())
        assert PRIVATE not in caplog.text


@pytest.mark.parametrize('mode', ['is-error', 'rpc-error', 'bad-output', 'text-only'])
def test_completed_response_is_not_cancelled_after_a_business_or_output_error(endpoint, mode):
    with endpoint.client() as client:
        operation = endpoint.bind(client)
        endpoint.mode = mode
        assert not operation.run({'quantity': 6}).ok
        assert not [call for call in endpoint.calls if call['method'] == 'notifications/cancelled']


def test_timeout_has_one_dispatch_and_correlated_best_effort_cancellation(endpoint):
    with endpoint.client(timeout_s=0.1) as client:
        operation = endpoint.bind(client)
        endpoint.mode = 'wait'
        started = time.monotonic()
        result = operation.run({'quantity': 6})
        assert not result.ok and time.monotonic() - started < 1
        wire, = endpoint.business()
        # send_notification hands a message to the SDK writer; observe its
        # physical POST rather than racing that writer's next scheduling turn.
        assert endpoint.cancelled.wait(timeout=0.3)
        cancelled, = [call for call in endpoint.calls if call['method'] == 'notifications/cancelled']
        assert type(cancelled['params']['requestId']) is type(wire['id'])
        assert cancelled['params']['requestId'] == wire['id']
        assert result.meta['mcp']['id'] == wire['id']
        assert result.data != {'total_cents': 26460}
    assert endpoint.pending_finished.wait(timeout=1)


def test_close_during_rpc_drains_only_owned_call_and_finishes_owner(endpoint):
    with endpoint.client() as client:
        operation = endpoint.bind(client)
        endpoint.mode = 'wait'
        results = []
        worker = threading.Thread(target=lambda: results.append(operation.run({'quantity': 6})), daemon=True)
        worker.start()
        assert endpoint.started.wait(timeout=1)
        release = threading.Timer(0.05, endpoint.release.set)
        release.daemon = True
        release.start()
        try:
            client.__exit__(None, None, None)
            worker.join(timeout=1)
            assert not worker.is_alive() and not client._thread.is_alive()
            assert len(results) == 1 and results[0].ok
            assert len(endpoint.business()) == 1
        finally:
            endpoint.release.set()
            release.join(timeout=1)
            worker.join(timeout=1)


@pytest.mark.parametrize('protocol,capabilities', [('2024-11-05', {'tools': {}}), (PROFILE, {})])
def test_negotiation_mismatch_never_discovers_or_calls(endpoint, protocol, capabilities):
    endpoint.protocol = protocol
    endpoint.capabilities = capabilities
    with pytest.raises(bridge._ProtocolError, match='initialization'):
        with endpoint.client(timeout_s=0.2):
            pytest.fail('Unsupported profile became active')
    assert not [call for call in endpoint.calls if call['method'].startswith('tools/')]


@pytest.mark.parametrize('mode', ['cycle', 'duplicate'])
def test_bad_inventory_is_bounded_and_never_authorizes(endpoint, mode):
    endpoint.mode = mode
    with endpoint.client() as client:
        with pytest.raises(bridge._ProtocolError):
            client.discover()
        assert client.inspect()['authorized_tools'] == [] and endpoint.business() == []
        assert len([call for call in endpoint.calls if call['method'] == 'tools/list']) <= 2


@pytest.mark.parametrize('typed_only', [False, True])
def test_schema_drift_revokes_old_binding_and_authorization_report(endpoint, typed_only):
    with endpoint.client() as client:
        operation = endpoint.bind(client)
        assert operation.run({'quantity': 6}).ok
        if typed_only:
            endpoint.descriptor['inputSchema']['properties']['premium']['default'] = 1  # True != 1 in typed JSON.
        else:
            endpoint.descriptor['description'] = 'changed contract'
        client.discover()
        assert client.inspect()['authorized_tools'] == []
        count = len(endpoint.business())
        assert not operation.run({'quantity': 6}).ok
        assert len(endpoint.business()) == count


@pytest.mark.parametrize('timeout', [True, None, 0, -1, float('nan'), float('inf')])
def test_invalid_timeout_never_constructs_transport(endpoint, timeout):
    with pytest.raises(ValueError):
        toolkit.mcp_client(url=URL, timeout_s=timeout)
    assert endpoint.transports == [] and endpoint.calls == []


def test_invalid_url_error_does_not_echo_private_port_text(endpoint):
    with pytest.raises(ValueError) as failure:
        toolkit.mcp_client(url='http://127.0.0.1:' + PRIVATE + '/mcp')
    assert PRIVATE not in str(failure.value)
    assert endpoint.transports == []


def test_malformed_initialize_does_not_leak_remote_data_through_sdk_logs(endpoint, caplog):
    endpoint.mode = 'bad-initialize'
    with pytest.raises(bridge._ProtocolError):
        with endpoint.client(timeout_s=0.2):
            pytest.fail('Malformed initialization became active')
    assert PRIVATE not in caplog.text
    assert endpoint.business() == []


def test_shared_native_deadline_is_shorter_than_the_client_timeout(endpoint):
    with endpoint.client(timeout_s=2) as client:
        operation = endpoint.bind(client)
        actor = toolkit.Agent('quote', runtime=toolkit.runtime(provider='python-runtime'),
                              skills=(toolkit.skill(name='pricing', tools=(operation,)),)).compile()
        assert actor.run({'quantity': 1}).ok
        previous = len(endpoint.business())
        endpoint.mode = 'wait'
        started = time.monotonic()
        result = actor.run({'quantity': 6}, timeout_s=0.5)
        assert not result.ok and time.monotonic() - started < 1.5
        # A shared deadline can expire before dispatch under tracing/load.
        # Both outcomes must avoid replay; dispatched work must be cancelled.
        dispatched = len(endpoint.business()) - previous
        assert dispatched in (0, 1)
        assert 'deadline' in json.dumps(result.to_dict()).lower()
        if dispatched:
            assert endpoint.cancelled.wait(timeout=0.3)
        cancelled = [call for call in endpoint.calls if call['method'] == 'notifications/cancelled']
        assert len(cancelled) == dispatched
        if dispatched:
            assert cancelled[0]['params']['requestId'] == endpoint.business()[-1]['id']


def test_failed_rediscovery_revokes_previous_authorization(endpoint):
    with endpoint.client(timeout_s=0.3) as client:
        operation = endpoint.bind(client)
        assert operation.run({'quantity': 1}).ok
        endpoint.mode = 'duplicate'
        with pytest.raises(bridge._ProtocolError):
            client.discover()
        assert client.inspect()['authorized_tools'] == []
        endpoint.mode = 'ok'
        previous = len(endpoint.business())
        assert not operation.run({'quantity': 6}).ok
        assert len(endpoint.business()) == previous

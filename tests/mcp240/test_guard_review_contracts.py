"""Observable guard contracts identified by individual static diff review."""
import asyncio
import json

import httpx
import pytest

from test_guard_semantic_boundaries import (URL, URI, bridge, deny_physical,  # noqa: F401
                                           exchange, initialized, payload)


@pytest.mark.parametrize('case,expected', [
    ('ledger', 'MCP request ledger limit exceeded'), ('destination', 'MCP destination or method denied'),
    ('credential', 'MCP credentials or stateful transport denied'), ('request_size', 'MCP message limit exceeded'),
    ('version', 'MCP invalid request'), ('operation', 'MCP operation denied'),
    ('id', 'MCP request replay or invalid ID'), ('missing_id', 'MCP request ID required'),
    ('tool_list', 'MCP discovery outside explicit phase denied'),
    ('resource_list', 'MCP resource discovery outside explicit phase denied'),
    ('resource', 'MCP resource not authorized'), ('tool', 'MCP Tool not authorized'),
    ('redirect300', 'MCP redirect denied'), ('redirect302', 'MCP redirect denied'),
    ('state', 'MCP stateful profile denied'), ('encoding', 'MCP encoded response outside initial profile'),
    ('response_size', 'MCP response limit exceeded'),
    ('type', 'MCP requires JSON response; SSE not enabled'),
    ('correlation', 'MCP invalid response correlation'),
    ('model', 'MCP malformed operation result'), ('notification', 'MCP invalid notification response'),
    ('http400', 'MCP HTTP failure'), ('http201', 'MCP HTTP failure'), ('transport', 'MCP transport failure'),
])
def test_reason_is_observable_and_contains_no_remote_input(case, expected):
    message = payload()
    status = 300 if case == 'redirect300' else 302 if case == 'redirect302' else 400 if case == 'http400' else 201 if case == 'http201' else 200
    envelope = {'jsonrpc': '2.0', 'id': 2 if case == 'correlation' else 1,
                'result': {} if case == 'model' else initialized()}
    headers = {'content-type': 'text/plain' if case == 'type' else 'application/json'}
    if case == 'state':
        headers['mcp-session-id'] = 'inert-session'
    if case == 'encoding':
        headers['content-encoding'] = 'gzip'

    def wire(request):
        if case == 'transport':
            raise RuntimeError('SYNTHETIC_PRIVATE_INPUT')
        if case == 'response_size':
            return httpx.Response(200, content=b'x' * (bridge._LIMIT + 1), headers=headers)
        if case == 'encoding':
            class UnreadEncoded(httpx.AsyncByteStream):
                async def __aiter__(self):
                    pytest.fail('Encoded body must be denied before consumption')
                    yield b''
            return httpx.Response(status, headers=headers, stream=UnreadEncoded())
        return httpx.Response(status, content=json.dumps(envelope).encode(), headers=headers)

    guard = bridge._GuardTransport(URL, httpx.MockTransport(wire))
    if case == 'ledger':
        guard.records[:] = [{} for _ in range(4096)]
    if case == 'version':
        message['jsonrpc'] = '1.0'
    if case == 'operation':
        message['method'] = 'not-allowed'
    if case == 'id':
        message['id'] = True
    if case == 'missing_id':
        del message['id']
    if case in ('tool_list', 'resource_list', 'resource', 'tool'):
        message['method'] = {'tool_list': 'tools/list', 'resource_list': 'resources/list',
                             'resource': 'resources/read', 'tool': 'tools/call'}[case]
    if case == 'notification':
        message = {'jsonrpc': '2.0', 'method': 'notifications/initialized'}
    request = httpx.Request('POST', URL + '/wrong' if case == 'destination' else URL,
                           json=message, headers={'cookie': 'inert'} if case == 'credential' else {})
    if case == 'request_size':
        request = httpx.Request('POST', URL, content=b'x' * (bridge._LIMIT + 1))
    with pytest.raises(bridge._ProtocolError) as error:
        asyncio.run(guard.handle_async_request(request))
    assert error.value.args == (expected,)
    assert 'SYNTHETIC_PRIVATE_INPUT' not in str(error.value)


def test_sent_receipt_precedes_wire_and_return_preserves_request_identity():
    statuses = []

    def wire(request):
        statuses.append(guard.records[-1]['status'])
        return httpx.Response(200, json={'jsonrpc': '2.0', 'id': 1, 'result': initialized()})

    guard = bridge._GuardTransport(URL, httpx.MockTransport(wire))
    request = httpx.Request('POST', URL, json=payload())
    response = asyncio.run(guard.handle_async_request(request))
    assert statuses == ['SENT']
    assert response.request is request and response.request.url == request.url


def test_valid_request_at_exact_byte_limit_is_permitted():
    raw = json.dumps(payload()).encode()
    raw += b' ' * (bridge._LIMIT - len(raw))
    guard = bridge._GuardTransport(URL, httpx.MockTransport(lambda r: httpx.Response(
        200, json={'jsonrpc': '2.0', 'id': 1, 'result': initialized()})))
    request = httpx.Request('POST', URL, content=raw)
    assert len(raw) == bridge._LIMIT
    assert asyncio.run(guard.handle_async_request(request)).status_code == 200


@pytest.mark.parametrize('method', ['tools/list', 'tools/call', 'resources/list', 'resources/read'])
def test_each_operation_invalid_result_is_rejected_before_return(method):
    guard = bridge._GuardTransport(URL, httpx.MockTransport(lambda r: httpx.Response(
        200, json={'jsonrpc': '2.0', 'id': 1, 'result': {'tools': 3, 'content': 3, 'resources': 3, 'contents': 3}})))
    guard.list_allowed = guard.resource_list_allowed = True
    guard.authorized.add('quote')
    guard.resource_allowed = URI
    with pytest.raises(bridge._ProtocolError) as error:
        exchange(guard, payload(method))
    assert error.value.args == ('MCP malformed operation result',)


def test_missing_tool_params_rejects_as_unauthorized_not_transport_failure():
    guard = bridge._GuardTransport(URL, httpx.MockTransport(lambda r: pytest.fail('No wire')))
    message = payload('tools/call')
    del message['params']
    with pytest.raises(bridge._ProtocolError) as error:
        exchange(guard, message)
    assert error.value.args == ('MCP Tool not authorized',)
    assert guard.records[-1]['tool'] is None and guard.records[-1]['status'] == 'REJECTED'


def test_missing_content_type_has_json_profile_error_not_transport_failure():
    guard = bridge._GuardTransport(URL, httpx.MockTransport(lambda r: httpx.Response(
        200, content=json.dumps({'jsonrpc': '2.0', 'id': 1, 'result': initialized()}).encode())))
    with pytest.raises(bridge._ProtocolError) as error:
        exchange(guard, payload())
    assert error.value.args == ('MCP requires JSON response; SSE not enabled',)
    assert guard.records[-1]['status'] == 200


def test_error_rpc_envelope_is_returned_without_result_model_validation():
    envelope = {'jsonrpc': '2.0', 'id': 1, 'error': {'code': -32000, 'message': 'inert'}}
    guard = bridge._GuardTransport(URL, httpx.MockTransport(lambda r: httpx.Response(200, json=envelope)))
    assert exchange(guard, payload()).json() == envelope
    assert guard.records[-1]['completed'] is True


@pytest.mark.parametrize('oversize', [False, True])
def test_fragmented_stream_fidelity_and_cumulative_stop(oversize):
    class Wire(httpx.AsyncByteStream):
        count = 0
        closed = 0

        async def __aiter__(self):
            data = json.dumps({'jsonrpc': '2.0', 'id': 1, 'result': initialized()}).encode()
            chunks = [b'x' * 600000, b'x' * 600000, b'unread'] if oversize else [data[:9], data[9:]]
            for part in chunks:
                self.count += 1
                yield part

        async def aclose(self):
            self.closed += 1

    wire = Wire()
    guard = bridge._GuardTransport(URL, httpx.MockTransport(lambda r: httpx.Response(
        200, headers={'content-type': 'application/json; charset=utf-8'}, stream=wire)))
    if oversize:
        with pytest.raises(bridge._ProtocolError) as error:
            exchange(guard, payload())
        assert error.value.args == ('MCP response limit exceeded',)
    else:
        assert exchange(guard, payload()).json()['result'] == initialized()
    assert wire.count == 2 and wire.closed == 1

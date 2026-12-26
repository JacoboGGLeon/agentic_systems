"""Independent physical-wire contracts; real SDK with no sockets or models."""
import asyncio
from datetime import timedelta
import json

import pytest

pytest.importorskip('mcp')
httpx = pytest.importorskip('httpx')

from agentic_systems import _mcp as bridge  # noqa: E402


URL = 'http://127.0.0.1:8765/mcp'
PROFILE = '2025-11-25'
LIMIT = 1024 * 1024


def rpc(method='initialize', identity=1):
    params = {'protocolVersion': PROFILE, 'capabilities': {},
              'clientInfo': {'name': 'physical-test', 'version': '1'}}
    if method == 'tools/call':
        params = {'name': 'quote', 'arguments': {'quantity': 6}}
    elif method == 'tools/list':
        params = {}
    return {'jsonrpc': '2.0', 'id': identity, 'method': method, 'params': params}


def initialized_result():
    return {'protocolVersion': PROFILE, 'capabilities': {'tools': {'listChanged': False}},
            'serverInfo': {'name': 'synthetic-server', 'version': '1'}}


def fixture_transport(responder=None):
    seen = []

    def physical(request):
        seen.append(request)
        if responder is not None:
            return responder(request)
        payload = json.loads(request.content)
        return httpx.Response(200, json={'jsonrpc': '2.0', 'id': payload['id'],
                                         'result': initialized_result()})

    transport = bridge._GuardTransport(URL, httpx.MockTransport(physical))
    return transport, seen


def send(transport, payload=None, *, method='POST', url=URL, headers=None, raw=None, follow=False):
    async def exchange():
        async with httpx.AsyncClient(transport=transport, trust_env=False, follow_redirects=follow,
                                     timeout=1.0) as client:
            if raw is None:
                return await client.request(method, url, json=rpc() if payload is None else payload,
                                            headers=headers)
            return await client.request(method, url, content=raw,
                                        headers={'Content-Type': 'application/json', **(headers or {})})
    return asyncio.run(exchange())


def test_physical_initialize_records_only_safe_metadata():
    transport, seen = fixture_transport()
    response = send(transport)
    assert response.status_code == 200 and len(seen) == 1
    assert len(transport.records) == 1
    record = transport.records[0]
    assert set(record) == {'id', 'method', 'tool', 'status', 'completed'}
    assert record['completed'] is True
    assert record['id'] == 1 and record['method'] == 'initialize' and record['status'] == 200


@pytest.mark.parametrize('method', ['GET', 'DELETE', 'PUT', 'HEAD'])
def test_non_post_never_reaches_physical_transport(method):
    transport, seen = fixture_transport()
    with pytest.raises(bridge._ProtocolError):
        send(transport, method=method)
    assert seen == []


@pytest.mark.parametrize('url', [
    'http://127.0.0.1:8766/mcp', 'http://127.0.0.1:8765/other',
    'http://127.0.0.1:8765/mcp?extra=1', 'http://localhost:8765/mcp',
    'https://127.0.0.1:8765/mcp', 'http://192.0.2.1:8765/mcp',
])
def test_exact_destination_never_changes(url):
    transport, seen = fixture_transport()
    with pytest.raises(bridge._ProtocolError):
        send(transport, url=url)
    assert seen == []


@pytest.mark.parametrize('header', ['Authorization', 'Proxy-Authorization', 'Mcp-Session-Id', 'Last-Event-ID'])
def test_auth_session_and_resumption_headers_are_not_forwarded_or_logged(header):
    transport, seen = fixture_transport()
    marker = 'SYNTHETIC_PRIVATE_MARKER'
    with pytest.raises(bridge._ProtocolError) as failure:
        send(transport, headers={header: marker})
    assert seen == []
    assert marker not in str(failure.value)
    assert marker not in json.dumps(transport.records)


@pytest.mark.parametrize('identity', [1, 'wire-id'])
def test_duplicate_wire_id_is_reserved_before_second_send(identity):
    transport, seen = fixture_transport()

    async def exchange():
        async with httpx.AsyncClient(transport=transport, trust_env=False, timeout=1) as client:
            await client.post(URL, json=rpc(identity=identity))
            with pytest.raises(bridge._ProtocolError):
                await client.post(URL, json=rpc(identity=identity))

    asyncio.run(exchange())
    assert len(seen) == 1


@pytest.mark.parametrize('identity', [True, False, 1.0, None, [], {}])
def test_invalid_request_id_is_rejected_before_send(identity):
    transport, seen = fixture_transport()
    with pytest.raises(bridge._ProtocolError):
        send(transport, rpc(identity=identity))
    assert seen == []


@pytest.mark.parametrize('identity', [True, '1', 1.0, 2, None])
def test_response_id_requires_same_type_and_value(identity):
    transport, seen = fixture_transport(lambda request: httpx.Response(
        200, json={'jsonrpc': '2.0', 'id': identity, 'result': initialized_result()}))
    with pytest.raises(bridge._ProtocolError):
        send(transport)
    assert len(seen) == 1


@pytest.mark.parametrize('status', [301, 302, 303, 307, 308])
def test_redirect_is_rejected_even_when_httpx_would_follow(status):
    transport, seen = fixture_transport(lambda request: httpx.Response(
        status, headers={'Location': URL + '/other'}))
    with pytest.raises(bridge._ProtocolError):
        send(transport, follow=True)
    assert len(seen) == 1


def test_sse_is_rejected_without_get_or_resumption():
    transport, seen = fixture_transport(lambda request: httpx.Response(
        200, headers={'Content-Type': 'text/event-stream'},
        content=b'id: replay-token\ndata: {"jsonrpc":"2.0","id":1,"result":{}}\n\n'))
    with pytest.raises(bridge._ProtocolError):
        send(transport)
    assert [request.method for request in seen] == ['POST']


@pytest.mark.parametrize('raw', [b'{', b'[]', b'null', b'true', b'{"jsonrpc":"1.0","id":1,"method":"initialize"}',
                                  b'{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"value":NaN}}'])
def test_malformed_or_nonfinite_request_json_never_reaches_wire(raw):
    transport, seen = fixture_transport()
    with pytest.raises(bridge._ProtocolError):
        send(transport, raw=raw)
    assert seen == []


@pytest.mark.parametrize('raw', [b'{', b'[]', b'null', b'{"jsonrpc":"1.0","id":1,"result":{}}',
                                  b'{"jsonrpc":"2.0","id":1}',
                                  b'{"jsonrpc":"2.0","id":1,"result":{},"error":{"code":-1,"message":"x"}}',
                                  b'{"jsonrpc":"2.0","id":1,"result":{"value":Infinity}}'])
def test_malformed_or_nonfinite_response_is_a_protocol_failure(raw):
    transport, seen = fixture_transport(lambda request: httpx.Response(
        200, headers={'Content-Type': 'application/json'}, content=raw))
    with pytest.raises(bridge._ProtocolError):
        send(transport)
    assert len(seen) == 1


def test_tools_require_explicit_selection_and_list_phase():
    for method in ('tools/call', 'tools/list'):
        transport, seen = fixture_transport()
        with pytest.raises(bridge._ProtocolError):
            send(transport, rpc(method))
        assert seen == []


def test_selected_tool_arguments_and_output_are_not_in_records():
    marker = 'DO_NOT_RECORD_ARGUMENTS_OR_OUTPUT'
    transport, seen = fixture_transport(lambda request: httpx.Response(
        200, json={'jsonrpc': '2.0', 'id': 1,
                   'result': {'structuredContent': {'marker': marker}, 'isError': False, 'content': []}}))
    transport.authorized.add('quote')
    payload = rpc('tools/call')
    payload['params']['arguments'] = {'marker': marker}
    assert send(transport, payload).status_code == 200
    assert len(seen) == 1 and transport.records[-1]['tool'] == 'quote'
    assert marker not in json.dumps(transport.records)


def test_oversized_request_is_rejected_before_physical_send():
    transport, seen = fixture_transport()
    transport.authorized.add('quote')
    payload = rpc('tools/call')
    payload['params']['arguments'] = {'large': 'x' * LIMIT}
    with pytest.raises(bridge._ProtocolError):
        send(transport, payload)
    assert seen == []


@pytest.mark.parametrize('extra', [0, 1])
def test_response_byte_limit_has_an_exact_boundary(extra):
    template = {'jsonrpc': '2.0', 'id': 1, 'result': {**initialized_result(), 'padding': ''}}
    overhead = len(json.dumps(template, separators=(',', ':')).encode())
    template['result']['padding'] = 'x' * (LIMIT - overhead + extra)
    wire = json.dumps(template, separators=(',', ':')).encode()
    assert len(wire) == LIMIT + extra
    transport, seen = fixture_transport(lambda request: httpx.Response(
        200, headers={'Content-Type': 'application/json'}, content=wire))
    if extra:
        with pytest.raises(bridge._ProtocolError):
            send(transport)
    else:
        assert send(transport).status_code == 200
    assert len(seen) == 1


@pytest.mark.parametrize('is_error', [False, True])
def test_real_sdk_initializes_lists_and_calls_without_network_or_extra_requests(is_error):
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    input_schema = {'type': 'object', 'properties': {'quantity': {'type': 'integer'}},
                    'required': ['quantity'], 'additionalProperties': False}
    output_schema = {'type': 'object', 'properties': {'total': {'type': 'integer'}},
                     'required': ['total'], 'additionalProperties': False}

    def physical(request):
        payload = json.loads(request.content)
        method = payload['method']
        if method == 'notifications/initialized':
            return httpx.Response(202)
        if method == 'initialize':
            result = initialized_result()
        elif method == 'tools/list':
            result = {'tools': [{'name': 'quote', 'description': 'Quote bread.',
                                 'inputSchema': input_schema, 'outputSchema': output_schema}]}
        elif method == 'tools/call':
            assert payload['params']['name'] == 'quote'
            assert payload['params']['arguments'] == {'quantity': 6}
            result = ({'isError': True, 'content': [{'type': 'text', 'text': 'Synthetic denial'}]}
                      if is_error else {'isError': False, 'structuredContent': {'total': 26460},
                                        'content': [{'type': 'text', 'text': '{"total":26460}'}]})
        else:
            pytest.fail('Unexpected SDK method: ' + method)
        if method != 'initialize':
            assert request.headers['MCP-Protocol-Version'] == PROFILE
        return httpx.Response(200, json={'jsonrpc': '2.0', 'id': payload['id'], 'result': result})

    transport, seen = fixture_transport(physical)

    async def workflow():
        async with httpx.AsyncClient(transport=transport, trust_env=False, timeout=1) as http:
            async with streamable_http_client(URL, http_client=http) as (read, write, _):
                async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=1)) as session:
                    initialized = await session.initialize()
                    assert initialized.protocolVersion == PROFILE
                    transport.list_allowed = True
                    inventory = await session.list_tools()
                    transport.list_allowed = False
                    assert [tool.name for tool in inventory.tools] == ['quote']
                    transport.authorized.add('quote')
                    result = await session.call_tool('quote', {'quantity': 6})
                    assert result.isError is is_error
                    if not is_error:
                        assert result.structuredContent == {'total': 26460}

    asyncio.run(workflow())
    assert [json.loads(request.content)['method'] for request in seen] == [
        'initialize', 'notifications/initialized', 'tools/list', 'tools/call',
    ]
    assert all(request.method == 'POST' for request in seen)

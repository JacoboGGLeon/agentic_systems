"""Offline MCP exchanges against HTTPX's in-memory transport."""
import asyncio
import json

import anyio
import httpx
import pytest

from agentic_systems import _mcp as m

URL = 'http://127.0.0.1:8765/mcp'
URI = 'mcp://tokyo/menu'
INIT = {'protocolVersion': '2025-11-25', 'capabilities': {'tools': {}},
        'serverInfo': {'name': 'local', 'version': '1'}}
HEADERS = {'content-type': 'application/json; charset=utf-8', 'x-source': 'local'}


def request(method='initialize', headers=None, url=URL):
    data = {'jsonrpc': '2.0', 'method': method}
    if not method.startswith('notifications/'):
        data['id'] = 7
    if method == 'resources/read':
        data['params'] = {'uri': URI}
    if method == 'tools/call':
        data['params'] = {'name': 'quote', 'arguments': {}}
    if method == 'notifications/cancelled':
        data['params'] = {'requestId': 6}
    return httpx.Request('POST', url, json=data, headers=headers)


def body(result=INIT, identity=7, version='2.0'):
    return json.dumps({'jsonrpc': version, 'id': identity, 'result': result}).encode()


def exchange(transport, req):
    return asyncio.run(transport.handle_async_request(req))


def unexpected(req):
    raise AssertionError('Request reached the inner transport')


def test_rejected_destination_has_exact_receipt():
    guard = m._GuardTransport(URL, httpx.MockTransport(unexpected))
    with pytest.raises(m._ProtocolError, match='^MCP destination or method denied$'):
        exchange(guard, request(url=URL + '/other'))
    assert guard.records == [dict(id=None, method=None, tool=None, status='REJECTED')]


@pytest.mark.parametrize('header', ['authorization', 'proxy-authorization', 'last-event-id', 'mcp-session-id'])
def test_guard_rejects_injected_headers(header):
    guard = m._GuardTransport(URL, httpx.MockTransport(unexpected))
    with pytest.raises(m._ProtocolError, match='^MCP credentials or stateful transport denied$'):
        exchange(guard, request(headers={header: 'synthetic'}))


def test_guard_exact_limit_response_and_replay():
    payload = body().ljust(1_048_576)
    sent = []

    def reply(req):
        sent.append(req)
        return httpx.Response(200, headers=HEADERS, content=payload)

    guard = m._GuardTransport(URL, httpx.MockTransport(reply))
    req = request()
    response = exchange(guard, req)
    assert response.status_code == 200 and response.content == payload
    assert response.headers['x-source'] == 'local' and response.request is req
    assert guard.records == [dict(id=7, method='initialize', tool=None, status=200, completed=True)]
    with pytest.raises(m._ProtocolError, match='^MCP request replay or invalid ID$'):
        exchange(guard, request())
    assert sent == [req]


@pytest.mark.parametrize('method', ['tools/list', 'resources/list', 'tools/call', 'resources/read'])
def test_authorized_exchange(method):
    results = {'tools/list': {'tools': []}, 'resources/list': {'resources': []},
               'tools/call': {'content': []}, 'resources/read': {'contents': []}}
    wire = body(results[method])
    guard = m._GuardTransport(URL, httpx.MockTransport(lambda req: httpx.Response(
        200, headers=HEADERS, content=wire)))
    guard.list_allowed = method == 'tools/list'
    guard.resource_list_allowed = method == 'resources/list'
    if method == 'resources/read':
        guard.resource_allowed = URI
    if method == 'tools/call':
        guard.authorized.add('quote')
    assert exchange(guard, request(method)).content == wire
    row = dict(id=7, method=method, tool=None, status=200, completed=True)
    if method == 'resources/read':
        row['uri'] = URI
    if method == 'tools/call':
        row['tool'] = 'quote'
    assert guard.records == [row]


@pytest.mark.parametrize('method', ['initialized', 'cancelled'])
def test_notification_accepted_without_id(method):
    guard = m._GuardTransport(URL, httpx.MockTransport(lambda req: httpx.Response(202)))
    response = exchange(guard, request('notifications/' + method))
    assert response.status_code == 202 and response.content == b''
    assert guard.records == [dict(id=None, method='notifications/' + method, tool=None, status=202)]


def test_notification_content_forbidden_even_with_202():
    guard = m._GuardTransport(URL, httpx.MockTransport(lambda req: httpx.Response(202, content=b'x')))
    with pytest.raises(m._ProtocolError, match='^MCP invalid notification response$'):
        exchange(guard, request('notifications/initialized'))


def test_guard_wrong_rpc_version_with_right_id():
    guard = m._GuardTransport(URL, httpx.MockTransport(lambda req: httpx.Response(
        200, headers=HEADERS, content=body(version='1.0'))))
    with pytest.raises(m._ProtocolError, match='^MCP invalid response correlation$'):
        exchange(guard, request())


def session(handler=unexpected):
    return m._SessionTransport(URL, httpx.MockTransport(handler), 3.0)


def test_session_destination_and_initial_order():
    transport = session()
    with pytest.raises(m._ProtocolError, match='^MCP session destination or lifecycle denied$'):
        exchange(transport, request(url=URL + '/other'))
    with pytest.raises(m._ProtocolError, match='^MCP session initialization order denied$'):
        exchange(transport, request('tools/list'))


@pytest.mark.parametrize('header', ['cookie', 'proxy-authorization'])
def test_session_injection(header):
    with pytest.raises(m._ProtocolError, match='^MCP caller session or credential injection denied$'):
        exchange(session(), request(headers={header: 'synthetic'}))


def test_owned_session_reuses_id_and_closes_once():
    calls = []
    deadlines = []

    def reply(req):
        calls.append((req.method, req.headers.get('mcp-session-id')))
        if req.method == 'DELETE':
            deadlines.append(anyio.current_effective_deadline() - anyio.current_time())
            return httpx.Response(404)
        return httpx.Response(200, headers={**HEADERS, 'mcp-session-id': 'owned'}, content=body())

    async def scenario():
        transport = session(reply)
        async with transport:
            for method in ('initialize', 'tools/list'):
                response = await transport.handle_async_request(request(method))
                assert response.status_code == 200 and response.content == body()
                assert 'mcp-session-id' not in response.headers
                assert response.headers['content-type'] == 'application/json'
                assert response.extensions['mcp_stream']['session_owned'] is True
        await transport.aclose()
        assert transport.controls == [dict(method='session/close', status=404, completed=True)]

    asyncio.run(scenario())
    assert calls == [('POST', None), ('POST', 'owned'), ('DELETE', 'owned')]
    assert len(deadlines) == 1 and deadlines[0] <= 1.0


@pytest.mark.parametrize('case', ['cookie', 'space', 'mime', 'id'])
def test_session_invalid_initial_reply(case):
    headers = dict(HEADERS)
    if case == 'cookie':
        headers['set-cookie'] = 'synthetic=x'
    if case == 'space':
        headers['mcp-session-id'] = 'id with spaces'
    if case == 'mime':
        del headers['content-type']
    expected = {'cookie': 'cookie or encoded response denied', 'space': 'invalid session identifier',
                'mime': 'invalid session initialization response', 'id': 'response correlation failed'}
    wire = body(identity=8 if case == 'id' else 7)
    with pytest.raises(m._ProtocolError, match=expected[case] + '$'):
        exchange(session(lambda req: httpx.Response(200, headers=headers, content=wire)), request())


class Chunks(httpx.AsyncByteStream):
    def __init__(self, *chunks):
        self.chunks = chunks

    async def __aiter__(self):
        for chunk in self.chunks:
            yield chunk


def events(*chunks):
    return httpx.Response(200, headers={'content-type': 'text/event-stream; charset=utf-8'},
                          stream=Chunks(*chunks))


def test_guard_streamed_session_receipt():
    response = events(b'\xef', b'\xbb\xbf: priming\r\n\r\ndata: ' + body() + b'\r\n\r\n')
    guard = m._GuardTransport(URL, session(lambda req: response))
    result = exchange(guard, request())
    assert result.content == body() and result.headers['content-type'] == 'application/json'
    assert guard.records == [dict(id=7, method='initialize', status=200, tool=None, completed=True,
                                  transport='streamable-http', wire_mime='text/event-stream',
                                  events=2, session_owned=False)]


@pytest.mark.parametrize('case', ['aggregate', 'event', 'id', 'request'])
def test_rejected_stream(case):
    chunks = {
        'aggregate': (b':' + b'x' * 62000 + b'\n\n',) * 17,
        'event': (b':' + b'x' * 65536 + b'\n\n',),
        'id': (b'id: bad id\n\n',),
        'request': (b'data: {"jsonrpc":"2.0","id":1,"method":"notifications/message"}\n\n',),
    }
    expected = {'aggregate': 'SSE aggregate limit exceeded', 'event': 'SSE event size or framing denied',
                'id': 'invalid SSE event identifier', 'request': 'server request or unsupported notification denied'}
    with pytest.raises(m._ProtocolError, match=expected[case] + '$'):
        exchange(session(lambda req: events(*chunks[case])), request())

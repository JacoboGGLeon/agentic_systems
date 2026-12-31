"""Session handle only, inert physical stub; no variant/service execution."""
import asyncio
import json

import httpx
import pytest

from test_guard_semantic_boundaries import URL, bridge, deny_physical  # noqa: F401

SID = 'SYNTHETIC-OWNED-ID'


def request(method='initialize', identity=1, headers=None, extensions=None):
    return httpx.Request('POST', URL, json={'jsonrpc': '2.0', 'id': identity,
                        'method': method, 'params': {}}, headers=headers, extensions=extensions)


def initial(identity=1, profile='2025-11-25', tools=True):
    return {'jsonrpc': '2.0', 'id': identity, 'result': {'protocolVersion': profile,
            'capabilities': {'tools': {}} if tools else {},
            'serverInfo': {'name': 'inert', 'version': '1'}}}


class Wire(httpx.AsyncByteStream):
    def __init__(self, body):
        self.body = body
        self.closed = 0

    async def __aiter__(self):
        yield self.body

    async def aclose(self):
        self.closed += 1


def response(body=None, headers=None, status=200):
    content = json.dumps(initial() if body is None else body).encode()
    wire = Wire(content)
    return httpx.Response(status, stream=wire, headers={'content-type': 'application/json', **(headers or {})}), wire


def send(session, req=None):
    return asyncio.run(session.handle_async_request(request() if req is None else req))


@pytest.mark.parametrize('header', ['mcp-session-id', 'last-event-id', 'authorization', 'cookie', 'proxy-authorization'])
def test_caller_state_or_credential_never_reaches_wire(header):
    seen = []
    session = bridge._SessionTransport(URL, httpx.MockTransport(lambda r: seen.append(r)), 1)
    with pytest.raises(bridge._ProtocolError) as error:
        send(session, request(headers={header: 'SYNTHETIC_PRIVATE'}))
    assert not seen and 'SYNTHETIC_PRIVATE' not in str(error.value)


@pytest.mark.parametrize('state', ['closed', 'wrong_method', 'wrong_url', 'before_initialize'])
def test_lifecycle_and_route_fail_before_dispatch(state):
    seen = []
    session = bridge._SessionTransport(URL, httpx.MockTransport(lambda r: seen.append(r)), 1)
    session._closed = state == 'closed'
    req = request('tools/list' if state == 'before_initialize' else 'initialize')
    if state == 'wrong_method':
        req.method = 'GET'
    if state == 'wrong_url':
        req.url = httpx.URL(URL + '/other')
    with pytest.raises(bridge._ProtocolError):
        send(session, req)
    assert seen == []


def test_ownership_order_extensions_identity_and_sanitized_metadata():
    seen, responses = [], []

    def physical(req):
        seen.append(req)
        index = len(seen)
        raw, wire = response(initial() if index == 1 else {'jsonrpc': '2.0', 'id': 2, 'result': {}},
                             {'mcp-session-id': SID} if index == 1 else {})
        responses.append((raw, wire))
        return raw

    session = bridge._SessionTransport(URL, httpx.MockTransport(physical), 1)
    timeout = {'timeout': {'read': 0.4, 'write': 0.4, 'connect': 0.4, 'pool': 0.4}}
    req = request(extensions=timeout)
    result = send(session, req)
    assert seen[0].method == 'POST' and seen[0].content == req.content
    assert seen[0].extensions == req.extensions and seen[0].extensions['timeout'] == timeout['timeout']
    assert result.request is req and 'mcp-session-id' not in result.headers
    assert result.extensions == {'mcp_stream': {'transport': 'streamable-http',
           'wire_mime': 'application/json', 'events': 0, 'session_owned': True}}
    assert type(result.extensions['mcp_stream']['events']) is int
    with pytest.raises(bridge._ProtocolError):
        send(session)  # No duplicate initialize/replay.
    assert len(seen) == 1
    send(session, request('tools/list', 2))
    assert seen[1].headers['mcp-session-id'] == SID
    assert all(raw.is_closed and wire.closed == 1 for raw, wire in responses)
    assert SID not in json.dumps(result.extensions) + json.dumps(dict(result.headers))


@pytest.mark.parametrize('sid,valid', [('!', True), ('~', True), ('x' * 128, True),
                                     ('', False), ('x' * 129, False), (' ', False), ('\x7f', False)])
def test_exact_session_identifier_bounds_and_no_install_on_rejection(sid, valid):
    raw, wire = response(headers={'mcp-session-id': sid})
    session = bridge._SessionTransport(URL, httpx.MockTransport(lambda req: raw), 1)
    if valid:
        assert send(session).status_code == 200
        assert session._sid == sid and session._initialized
    else:
        with pytest.raises(bridge._ProtocolError):
            send(session)
        assert session._sid is None and not session._initialized
    assert raw.is_closed and wire.closed == 1


def test_duplicate_id_headers_rejected_without_claiming_session():
    raw = httpx.Response(200, headers=[('content-type', 'application/json'),
                        ('mcp-session-id', 'one'), ('mcp-session-id', 'two')],
                        stream=Wire(json.dumps(initial()).encode()))
    session = bridge._SessionTransport(URL, httpx.MockTransport(lambda req: raw), 1)
    with pytest.raises(bridge._ProtocolError):
        send(session)
    assert session._sid is None and not session._initialized and raw.is_closed


@pytest.mark.parametrize('kind', ['bad_id', 'typed_id', 'wrong_profile', 'missing_tools', 'status202', 'wrong_mime'])
def test_initialization_validated_before_state_commit(kind):
    body = initial(identity=2 if kind == 'bad_id' else True if kind == 'typed_id' else 1,
                   profile='2025-06-18' if kind == 'wrong_profile' else '2025-11-25',
                   tools=kind != 'missing_tools')
    raw, wire = response(body, {'mcp-session-id': SID,
                         'content-type': 'text/plain' if kind == 'wrong_mime' else 'application/json'},
                         status=202 if kind == 'status202' else 200)
    session = bridge._SessionTransport(URL, httpx.MockTransport(lambda req: raw), 1)
    with pytest.raises(bridge._ProtocolError):
        send(session)
    assert session._sid is None and not session._initialized and wire.closed == 1


@pytest.mark.parametrize('kind', ['rotation', 'cookie', 'encoding', 'redirect', 'http_failure'])
def test_rejected_followup_never_rotates_owned_id_and_closes(kind):
    responses = []

    def physical(req):
        headers = {'mcp-session-id': SID} if not responses else {
            'rotation': {'mcp-session-id': 'DIFFERENT-ID'}, 'cookie': {'set-cookie': 'inert'},
            'encoding': {'content-encoding': 'gzip'}, 'redirect': {}, 'http_failure': {}}[kind]
        raw, wire = response(headers=headers, status=(302 if kind == 'redirect' else 503 if kind == 'http_failure' else 200)
                             if responses else 200)
        responses.append((raw, wire))
        return raw

    session = bridge._SessionTransport(URL, httpx.MockTransport(physical), 1)
    send(session)
    with pytest.raises(bridge._ProtocolError) as error:
        send(session, request('tools/list', 2))
    assert session._sid == SID and session._initialized and len(responses) == 2
    assert all(raw.is_closed and wire.closed == 1 for raw, wire in responses)
    assert SID not in str(error.value) and 'DIFFERENT-ID' not in str(error.value)


@pytest.mark.parametrize('mime', [None, ''])
def test_followup_without_nonempty_mime_preserves_absence_and_wire_metadata(mime):
    session = bridge._SessionTransport(URL, httpx.MockTransport(lambda req: httpx.Response(
        202, headers={} if mime is None else {'content-type': mime}, stream=Wire(b''))), 1)
    session._initialized = True
    result = send(session, request('notifications/initialized'))
    assert 'content-type' not in result.headers
    assert result.extensions['mcp_stream']['wire_mime'] == ''
    assert result.extensions['mcp_stream']['session_owned'] is False


def test_json_mime_parameters_normalize_without_losing_response_binding():
    raw, _ = response(headers={'content-type': 'application/json; charset=utf-8'})
    session = bridge._SessionTransport(URL, httpx.MockTransport(lambda req: raw), 1)
    req = request()
    result = send(session, req)
    assert result.request is req and result.headers['content-type'] == 'application/json'
    assert result.extensions['mcp_stream']['wire_mime'] == 'application/json'


def test_handler_rebuilds_length_and_metadata_after_synthetic_sse_response():
    frame = b'event: message\ndata: ' + json.dumps(initial()).encode() + b'\n\n'
    raw = httpx.Response(200, stream=Wire(frame), headers={'content-type': 'text/event-stream',
                         'content-length': str(len(frame)), 'mcp-session-id': SID})
    session = bridge._SessionTransport(URL, httpx.MockTransport(lambda req: raw), 1)
    result = send(session)
    assert result.json() == initial()
    assert int(result.headers['content-length']) == len(result.content) < len(frame)
    assert result.headers['content-type'] == 'application/json' and 'mcp-session-id' not in result.headers
    assert result.extensions['mcp_stream'] == {'transport': 'streamable-http', 'wire_mime': 'text/event-stream',
                                              'events': 1, 'session_owned': True}
    assert raw.is_closed


@pytest.mark.parametrize('notification', [True, False])
def test_handler_denies_notification_or_non200_sse_before_consuming_body(notification):
    class MustNotRead(httpx.AsyncByteStream):
        async def __aiter__(self):
            pytest.fail('Handler should deny this SSE response before reading it')
            yield b''

    raw = httpx.Response(200 if notification else 202, stream=MustNotRead(),
                         headers={'content-type': 'text/event-stream'})
    session = bridge._SessionTransport(URL, httpx.MockTransport(lambda req: raw), 1)
    session._initialized = notification
    req = httpx.Request('POST', URL, json={'jsonrpc': '2.0', 'method': 'notifications/initialized'}) if notification else request()
    with pytest.raises(bridge._ProtocolError):
        send(session, req)
    assert raw.is_closed


def test_bounded_timeout_is_single_attempt_and_does_not_commit_state():
    attempts = []

    async def physical(req):
        attempts.append(req)
        await asyncio.sleep(0.1)
        pytest.fail('Deadline was not enforced')

    session = bridge._SessionTransport(URL, httpx.MockTransport(physical), 0.005)
    with pytest.raises(bridge._ProtocolError):
        send(session)
    assert len(attempts) == 1 and session._sid is None and not session._initialized


def test_physical_exception_is_redacted_and_never_retried():
    attempts = []

    def physical(req):
        attempts.append(req)
        raise RuntimeError('SYNTHETIC_PRIVATE_ERROR')

    session = bridge._SessionTransport(URL, httpx.MockTransport(physical), 1)
    with pytest.raises(bridge._ProtocolError) as error:
        send(session)
    assert len(attempts) == 1 and 'SYNTHETIC_PRIVATE_ERROR' not in str(error.value)
    assert session._sid is None and not session._initialized


def test_cancel_notification_preserves_correlation_payload_without_extra_dispatch():
    seen = []
    wire = Wire(b'')

    def physical(req):
        seen.append(req)
        return httpx.Response(202, stream=wire)

    session = bridge._SessionTransport(URL, httpx.MockTransport(physical), 1)
    session._initialized, session._sid = True, SID
    message = {'jsonrpc': '2.0', 'method': 'notifications/cancelled',
               'params': {'requestId': 7, 'reason': 'inert'}}
    req = httpx.Request('POST', URL, json=message)
    result = send(session, req)
    assert len(seen) == 1 and json.loads(seen[0].content) == message
    assert seen[0].headers['mcp-session-id'] == SID
    assert result.status_code == 202 and result.request is req and wire.closed == 1
    assert session._sid == SID and session._initialized

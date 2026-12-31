"""GuardTransport only: inert wire contracts, not a mutant-result claim."""
import asyncio
import json
from importlib.metadata import distribution
import os
from pathlib import Path
import socket
import sys

import httpx
import pytest

from agentic_systems import _mcp as bridge

URL = 'http://127.0.0.1:8765/mcp'
URI = 'mcp://tokyo/menu'


@pytest.fixture(autouse=True)
def deny_physical(monkeypatch):
    root = Path(__file__).resolve().parents[2] / "src"
    if os.environ.get("AGENTIC_TEST_REQUIRE_INSTALLED") == "1":
        root = Path(distribution("agentic-systems").locate_file("")).resolve()
        assert "site-packages" in root.parts
    assert Path(bridge.__file__).resolve() == root / "agentic_systems/_mcp.py"
    attempts = []

    def deny(*args, **kwargs):
        attempts.append(True)
        raise AssertionError('No physical network in semantic guard tests')

    async def deny_http(*args, **kwargs):
        deny()

    original_connect = socket.socket.connect
    pair_codes = {fn.__code__ for fn in (socket.socketpair, getattr(socket, '_fallback_socketpair', None))
                  if getattr(fn, '__code__', None) is not None and fn.__globals__ is socket.__dict__}

    def connect(own, address):
        frame = sys._getframe(1)
        if (frame.f_code in pair_codes and frame.f_globals is socket.__dict__
                and frame.f_locals.get('csock') is own
                and (frame.f_locals.get('addr'), frame.f_locals.get('port')) == address):
            return original_connect(own, address)  # Exact stdlib self-pipe IPC only.
        return deny()

    monkeypatch.setattr(socket.socket, 'connect', connect)
    monkeypatch.setattr(socket.socket, 'connect_ex', deny)
    monkeypatch.setattr(socket, 'getaddrinfo', deny)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, 'handle_async_request', deny_http)
    yield
    assert attempts == []


def payload(method='initialize', identity=1):
    return {'jsonrpc': '2.0', 'id': identity, 'method': method,
            'params': {'name': 'quote', 'uri': URI, 'arguments': {'quantity': 6}}}


def initialized():
    return {'protocolVersion': '2025-11-25', 'capabilities': {},
            'serverInfo': {'name': 'inert', 'version': '1'}}


def exchange(guard, message):
    return asyncio.run(guard.handle_async_request(httpx.Request('POST', URL, json=message)))


@pytest.mark.parametrize('method', ['tools/list', 'resources/list', 'tools/call', 'resources/read'])
def test_explicit_phase_and_selection_gate_before_wire(method):
    seen = []
    guard = bridge._GuardTransport(URL, httpx.MockTransport(lambda r: seen.append(r)))
    with pytest.raises(bridge._ProtocolError):
        exchange(guard, payload(method))
    assert not seen
    assert guard.records[-1]['status'] == 'REJECTED'


@pytest.mark.parametrize('identity', [True, False, None, 1.0, [], {}])
def test_non_rpc_id_types_never_dispatch(identity):
    seen = []
    guard = bridge._GuardTransport(URL, httpx.MockTransport(lambda r: seen.append(r)))
    with pytest.raises(bridge._ProtocolError):
        exchange(guard, payload(identity=identity))
    assert not seen


def test_string_and_integer_ids_are_distinct_but_each_replay_is_denied():
    seen = []

    def wire(request):
        identity = json.loads(request.content)['id']
        seen.append((type(identity), identity))
        return httpx.Response(200, json={'jsonrpc': '2.0', 'id': identity, 'result': initialized()})

    guard = bridge._GuardTransport(URL, httpx.MockTransport(wire))
    for identity in [7, '7']:
        assert exchange(guard, payload(identity=identity)).status_code == 200
    for identity in [7, '7']:
        with pytest.raises(bridge._ProtocolError):
            exchange(guard, payload(identity=identity))
    assert seen == [(int, 7), (str, '7')]


@pytest.mark.parametrize('identity', ['1', True, 2, None])
def test_response_correlation_requires_type_and_value(identity):
    response = httpx.Response(200, json={'jsonrpc': '2.0', 'id': identity, 'result': initialized()})
    guard = bridge._GuardTransport(URL, httpx.MockTransport(lambda r: response))
    with pytest.raises(bridge._ProtocolError):
        exchange(guard, payload())
    assert response.is_closed
    assert 'completed' not in guard.records[-1]


@pytest.mark.parametrize('envelope', [{}, {'result': initialized(), 'error': {'code': -1, 'message': 'inert'}}])
def test_response_result_error_exclusive_presence(envelope):
    response = httpx.Response(200, json={'jsonrpc': '2.0', 'id': 1, **envelope})
    guard = bridge._GuardTransport(URL, httpx.MockTransport(lambda r: response))
    with pytest.raises(bridge._ProtocolError):
        exchange(guard, payload())
    assert response.is_closed


@pytest.mark.parametrize('method,result', [
    ('initialize', initialized()), ('tools/list', {'tools': []}),
    ('tools/call', {'content': [], 'structuredContent': {'total': 26460}, 'isError': False}),
    ('resources/list', {'resources': []}),
    ('resources/read', {'contents': [{'uri': URI, 'mimeType': 'application/json', 'text': '{}'}]}),
])
def test_operation_models_validate_before_sdk_logs_and_close(method, result):
    seen = []

    def wire(request):
        response = httpx.Response(200, json={'jsonrpc': '2.0', 'id': 1, 'result': result})
        seen.append(response)
        return response

    guard = bridge._GuardTransport(URL, httpx.MockTransport(wire))
    guard.list_allowed = guard.resource_list_allowed = True
    guard.authorized.add('quote')
    guard.resource_allowed = URI
    assert exchange(guard, payload(method)).json()['result'] == result
    assert seen[0].is_closed
    assert guard.records[-1]['completed'] is True


def test_malformed_typed_result_is_complete_rpc_but_redacted():
    marker = 'SYNTHETIC_PRIVATE_INPUT'
    response = httpx.Response(200, json={'jsonrpc': '2.0', 'id': 1,
                                        'result': {'protocolVersion': marker}})
    guard = bridge._GuardTransport(URL, httpx.MockTransport(lambda r: response))
    with pytest.raises(bridge._ProtocolError) as error:
        exchange(guard, payload())
    assert marker not in str(error.value) + json.dumps(guard.records)
    assert guard.records[-1]['completed'] is True and response.is_closed


def test_transport_error_no_retry_redacted_and_id_not_reused():
    attempts = []

    def wire(request):
        attempts.append(True)
        raise RuntimeError('SYNTHETIC_PRIVATE_ERROR')

    guard = bridge._GuardTransport(URL, httpx.MockTransport(wire))
    with pytest.raises(bridge._ProtocolError) as error:
        exchange(guard, payload())
    assert str(error.value) == 'MCP transport failure'
    assert guard.records[-1]['status'] == 'FAILED'
    with pytest.raises(bridge._ProtocolError):
        exchange(guard, payload())
    assert len(attempts) == 1


@pytest.mark.parametrize('method', ['notifications/initialized', 'notifications/cancelled'])
@pytest.mark.parametrize('status,body,accepted', [(202, b'', True), (200, b'', False), (202, b' ', False)])
def test_notifications_require_exact_empty_202(method, status, body, accepted):
    response = httpx.Response(status, content=body)
    guard = bridge._GuardTransport(URL, httpx.MockTransport(lambda r: response))
    message = {'jsonrpc': '2.0', 'method': method}
    if accepted:
        assert exchange(guard, message).status_code == 202
    else:
        with pytest.raises(bridge._ProtocolError):
            exchange(guard, message)
    assert response.is_closed


@pytest.mark.parametrize('valid', [True, False])
def test_unconsumed_async_wire_stream_is_closed_after_success_or_rejection(valid):
    class Wire(httpx.AsyncByteStream):
        def __init__(self):
            self.closed = 0

        async def __aiter__(self):
            result = initialized() if valid else {'protocolVersion': 'inert-invalid'}
            yield json.dumps({'jsonrpc': '2.0', 'id': 1, 'result': result}).encode()

        async def aclose(self):
            self.closed += 1

    wire = Wire()
    response = httpx.Response(200, headers={'content-type': 'application/json'}, stream=wire)
    assert not response.is_closed and wire.closed == 0
    guard = bridge._GuardTransport(URL, httpx.MockTransport(lambda request: response))
    if valid:
        assert exchange(guard, payload()).json()['result'] == initialized()
    else:
        with pytest.raises(bridge._ProtocolError):
            exchange(guard, payload())
    assert response.is_closed and wire.closed == 1

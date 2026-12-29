"""Real server ASGI middleware, in memory only: no socket or server.run."""
import asyncio
import hashlib
import json
from pathlib import Path
import socket
import sys
import threading
import urllib.request

import anyio
import httpx
import pytest

import agentic_systems as toolkit
from test_client import QuoteInput, QuoteOutput
from test_guard_semantic_boundaries import bridge, deny_physical  # noqa: F401


SOURCE_SHA = '4c9a2beb645be996c4463a5923d7b804c6f3adca232357959ebc67a4856f769a'
URL = 'http://127.0.0.1:8765/mcp'
ORIGIN = 'http://127.0.0.1:8765'


@pytest.fixture(autouse=True)
def no_service_or_resolution(monkeypatch):
    attempts = []
    original_bind, original_listen = socket.socket.bind, socket.socket.listen
    pair_codes = {fn.__code__ for fn in (socket.socketpair, getattr(socket, '_fallback_socketpair', None))
                  if getattr(fn, '__code__', None) is not None and fn.__globals__ is socket.__dict__}

    def denied(*args, **kwargs):
        attempts.append(True)
        raise AssertionError('No service, resolver or thread in ASGI security tests')

    def own_pair_listener(own, frame):
        return (frame.f_code in pair_codes and frame.f_globals is socket.__dict__
                and frame.f_locals.get('lsock') is own
                and frame.f_locals.get('host') in ('127.0.0.1', '::1')
                and own.family in (socket.AF_INET, socket.AF_INET6)
                and own.type == socket.SOCK_STREAM and own.proto == 0)

    def bind(own, address):
        frame = sys._getframe(1)
        if own_pair_listener(own, frame) and address == (frame.f_locals['host'], 0):
            return original_bind(own, address)
        return denied()

    def listen(own, *args):
        frame = sys._getframe(1)
        if own_pair_listener(own, frame) and args == ():
            return original_listen(own)
        return denied()

    # Existing deny_physical permits connect only for the matching stdlib
    # socketpair csock/codeobject/globals/address. This adds its exact listener
    # half, not arbitrary loopback permission or an MCP server socket.
    monkeypatch.setattr(socket.socket, 'bind', bind)
    monkeypatch.setattr(socket.socket, 'listen', listen)
    monkeypatch.setattr(threading.Thread, 'start', denied)
    monkeypatch.setattr(urllib.request, 'urlopen', denied)
    for name in ('gethostbyname', 'gethostbyname_ex', 'gethostbyaddr', 'getnameinfo'):
        monkeypatch.setattr(socket, name, denied)
    yield
    assert attempts == []


def initialize():
    return {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {
        'protocolVersion': '2025-11-25', 'capabilities': {},
        'clientInfo': {'name': 'inert-security-fixture', 'version': '1'}}}


def encode(value):
    return json.dumps(value, separators=(',', ':')).encode('utf-8')


async def request(*, method='POST', headers=None, content=None):
    assert hashlib.sha256(Path(bridge.__file__).read_bytes()).hexdigest() == SOURCE_SHA
    calls = []

    def quote(payload):
        calls.append(payload)
        raise AssertionError('Server security tests must not execute a business Tool')

    tool = toolkit.tool(quote, name='quote', input_schema=QuoteInput, output_schema=QuoteOutput)
    server = toolkit.mcp_server(name='server-security', tools=(tool,))
    # Advanced application hook, not a new public toolkit API. Keep the real
    # Starlette route, MCP manager and security/body middleware unmodified.
    app = server._app(8765)
    assert app.routes[0].methods == {'POST'}
    selected = {'Accept': 'application/json, text/event-stream', 'Content-Type': 'application/json',
                'MCP-Protocol-Version': '2025-11-25'}
    selected.update(headers or {})
    if content is None:
        content = encode(initialize())
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), trust_env=False) as client:
            with anyio.fail_after(2):
                response = await client.request(method, URL, headers=selected, content=content)
    assert calls == []
    return response


@pytest.mark.parametrize('method', ['GET', 'HEAD', 'PUT', 'PATCH', 'DELETE'])
def test_route_admits_only_post_before_sdk_handler(method):
    response = asyncio.run(request(method=method))
    assert response.status_code == 405
    assert set(response.headers['allow'].split(', ')) == {'POST'}


@pytest.mark.parametrize('host', ['localhost:8765', '127.0.0.1:8766', 'example.invalid:8765'])
def test_exact_host_policy_rejects_rebinding_forms_without_resolution(host):
    assert asyncio.run(request(headers={'Host': host})).status_code == 421


@pytest.mark.parametrize('origin', [None, ORIGIN])
def test_absent_or_exact_allowed_origin_preserves_stateless_json_initialization(origin):
    response = asyncio.run(request(headers={} if origin is None else {'Origin': origin}))
    assert response.status_code == 200
    payload = response.json()
    assert payload['jsonrpc'] == '2.0' and type(payload['id']) is int and payload['id'] == 1
    assert payload['result']['protocolVersion'] == '2025-11-25'
    assert 'mcp-session-id' not in response.headers
    assert response.headers['content-type'].startswith('application/json')


@pytest.mark.parametrize('origin', ['https://127.0.0.1:8765', 'http://127.0.0.1:8766', 'https://example.invalid'])
def test_origin_allowlist_does_not_admit_scheme_port_or_host_changes(origin):
    assert asyncio.run(request(headers={'Origin': origin})).status_code == 403


@pytest.mark.parametrize('extra_byte', [0, 1])
def test_real_body_middleware_enforces_inclusive_one_mib_before_protocol(extra_byte):
    message = initialize()
    message['params']['_meta'] = {'public_padding': ''}
    message['params']['_meta']['public_padding'] = 'x' * (1_048_576 - len(encode(message)) + extra_byte)
    body = encode(message)
    assert len(body) == 1_048_576 + extra_byte
    response = asyncio.run(request(content=body))
    assert response.status_code == (413 if extra_byte else 200)


def test_actual_fragmented_body_limit_does_not_depend_on_content_length():
    async def run():
        async def chunks():
            for _ in range(17):
                yield b' ' * 65_536
        return await request(content=chunks())
    assert asyncio.run(run()).status_code == 413


def test_post_content_type_is_checked_by_real_security_middleware():
    assert asyncio.run(request(headers={'Content-Type': 'text/plain'})).status_code == 400

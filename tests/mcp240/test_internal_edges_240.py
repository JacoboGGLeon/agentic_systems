"""Observe limits and constructor calls without starting network services."""
import asyncio
from unittest.mock import Mock

import anyio
import httpx
import pytest
import uvicorn

from agentic_systems import _mcp as m

URL = 'http://127.0.0.1:8765/mcp'


def test_initial_grants_and_session():
    inner = httpx.MockTransport(lambda request: pytest.fail('unexpected request'))
    guard = m._GuardTransport(URL, inner)
    assert guard.list_allowed is False
    assert guard.resource_list_allowed is False
    assert guard.resource_allowed is None
    session = m._SessionTransport(URL, inner, 5)
    assert session._closed is False


def test_observe_pending_close(monkeypatch):
    pending = []

    def reply(request):
        pending.append(session.controls[-1].copy())
        return httpx.Response(204)

    session = m._SessionTransport(URL, httpx.MockTransport(reply), 5)
    session._sid = 'local'
    deadline = Mock(wraps=anyio.fail_after)
    monkeypatch.setattr(anyio, 'fail_after', deadline)
    asyncio.run(session.aclose())
    deadline.assert_called_once_with(1.0)
    assert pending == [{'method': 'session/close', 'status': 'SENT'}]
    assert session._sid is None
    assert session.controls[-1]['completed'] is True


def test_encoded_response_rejected_before_body():
    def reply(request):
        return httpx.Response(200, headers={'content-encoding': 'gzip'}, content=b'')

    session = m._SessionTransport(URL, httpx.MockTransport(reply), 5)
    session._initialized = True
    req = httpx.Request('POST', URL, json={'method': 'tools/list', 'id': 1})
    with pytest.raises(m._ProtocolError) as error:
        asyncio.run(session.handle_async_request(req))
    assert error.value.args == ('MCP session cookie or encoded response denied',)


def test_exact_partial_event_budget():
    reads = []

    class Parts(httpx.AsyncByteStream):
        async def __aiter__(self):
            for part in (b':' + b'x' * 65_535, b'\n'):
                reads.append(len(part))
                yield part

    session = m._SessionTransport(URL, httpx.MockTransport(Mock()), 5)
    with pytest.raises(m._ProtocolError) as error:
        asyncio.run(session._sse(httpx.Response(200, stream=Parts()), 1))
    assert reads == [65_536, 1]
    assert error.value.args == ('MCP SSE event size or framing denied',)


def test_manager_explicit_limits(monkeypatch):
    from mcp.server import streamable_http_manager, transport_security

    settings = Mock(wraps=transport_security.TransportSecuritySettings)
    manager = Mock()
    start = Mock()
    monkeypatch.setattr(transport_security, 'TransportSecuritySettings', settings)
    monkeypatch.setattr(streamable_http_manager, 'StreamableHTTPSessionManager', manager)
    monkeypatch.setattr(uvicorn, 'run', start)
    server = object.__new__(m._Server)
    server.name = 'inert'
    server._tools = {}
    server._resources = {}
    server.run(port=8765)
    settings.assert_called_once_with(enable_dns_rebinding_protection=True, allowed_hosts=['127.0.0.1:8765'],
                                     allowed_origins=['http://127.0.0.1:8765'])
    assert manager.call_args.kwargs['max_request_body_size'] == 1_048_576
    assert start.call_count == 1

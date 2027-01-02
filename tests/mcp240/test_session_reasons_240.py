"""Internal diagnostic snapshots. All responses are synthetic and in memory."""
import asyncio

import httpx
import pytest

from agentic_systems import _mcp as m

URL = 'http://127.0.0.1:8765/mcp'
REASONS = {
    263: 'MCP session destination or lifecycle denied',
    266: 'MCP caller session or credential injection denied',
    272: 'MCP session initialization order denied',
    286: 'MCP session cookie or encoded response denied',
    291: 'MCP invalid session identifier',
    298: 'MCP notification SSE denied',
    336: 'MCP session response limit exceeded',
    345: 'MCP session response correlation failed',
    357: 'MCP SSE aggregate limit exceeded',
    367: 'MCP SSE event size or framing denied',
    380: 'MCP invalid SSE event identifier',
    382: 'MCP SSE control or reconnect hint denied',
    398: 'MCP server request or unsupported notification denied',
    405: 'MCP SSE unterminated event limit exceeded',
}


async def reject(site):
    def reply(request):
        headers = {286: {'set-cookie': 'x'}, 291: {'mcp-session-id': 'two words'},
                   298: {'content-type': 'text/event-stream'}}
        return httpx.Response(200, headers=headers[site])

    transport = m._SessionTransport(URL, httpx.MockTransport(reply), 2)
    if site == 336:
        return await transport._body(httpx.Response(200, content=b'x' * 1_048_577))
    if site == 345:
        return transport._correlated(b'{"id":2,"jsonrpc":"2.0","result":{}}', 1)
    if site >= 357:
        event = {
            357: lambda: b'x' * 1_048_577,
            367: lambda: b'data: x\ry\n',
            380: lambda: b'id: two words\n',
            382: lambda: b'retry: 10\n',
            398: lambda: b'data: {"jsonrpc":"2.0","method":"other"}\n\n',
            405: lambda: b'x' * 65_537,
        }[site]()
        return await transport._sse(httpx.Response(200, content=event), 1)
    method = 'tools/list' if site == 272 else 'initialize'
    headers = {'cookie': 'synthetic'} if site == 266 else {}
    request = httpx.Request('GET' if site == 263 else 'POST', URL, headers=headers, json={'method': method})
    return await transport.handle_async_request(request)


@pytest.mark.parametrize('site', sorted(REASONS))
def test_internal_session_reason(site, request):
    with pytest.raises(m._ProtocolError) as error:
        asyncio.run(reject(site))
    assert error.value.args == (REASONS[site],)
    origin = error.traceback[-1]
    request.node.user_properties.append(('origin', f'{origin.path.name}:{origin.lineno + 1}'))

"""Internal diagnostic snapshots of rejection reasons on frozen 2.4 sources."""
import asyncio
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest
from pydantic import BaseModel

import agentic_systems as toolkit
from agentic_systems import _mcp as m
from agentic_systems._tool_sequence import ToolSequence
from agentic_systems._tools import transport_tools

URL = 'http://127.0.0.1:8765/mcp'
CASES = {
    26: (TypeError, 'Transport bindings require native Tools'),
    31: (ValueError, 'Ambiguous Tool name'),
    49: (ImportError, 'MCP requires agentic-systems[mcp] with mcp==1.30.0'),
    58: (m._ProtocolError, 'MCP JSON keys must be strings'),
    65: (m._ProtocolError, 'MCP requires finite JSON'),
    71: (m._ProtocolError, 'MCP requires finite JSON'),
    82: (m._ProtocolError, 'MCP duplicate JSON key'),
    90: (m._ProtocolError, 'MCP malformed JSON'),
    95: (m._ProtocolError, 'MCP JSON object required'),
    101: (TypeError, 'MCP url must be a string'),
    106: (ValueError, 'MCP invalid local endpoint'),
    117: (ValueError, 'MCP Tool name must be 1-64 letters, digits, dot, underscore or hyphen'),
    133: (m._ProtocolError, 'MCP resource limit exceeded'),
    154: (ValueError, 'MCP initial profile requires an object schema'),
    161: (ValueError, 'MCP requires JSON Schema 2020-12'),
    168: (ValueError, 'MCP only supports local schema references'),
    191: (m._ProtocolError, 'MCP schema validation failed'),
    283: (m._ProtocolError, 'MCP session HTTP failure or redirect'),
    293: (m._ProtocolError, 'MCP session rotation denied'),
    304: (m._ProtocolError, 'MCP invalid session initialization response'),
    309: (m._ProtocolError, 'MCP session protocol or capability mismatch'),
    327: (m._ProtocolError, 'MCP bounded session transport failed'),
    386: (m._ProtocolError, 'MCP SSE event count exceeded'),
    393: (m._ProtocolError, 'MCP unsupported SSE event type'),
    402: (m._ProtocolError, 'MCP trailing SSE data denied'),
    406: (m._ProtocolError, 'MCP SSE ended without a correlated response'),
    596: (ValueError, 'MCP transport must be json or streamable-http'),
    600: (ValueError, 'MCP timeout_s must be positive and finite'),
    646: (m._ProtocolError, 'MCP client cleanup deadline exceeded'),
    807: (m._ProtocolError, 'MCP call queue or deadline exceeded'),
    836: (ValueError, 'MCP resource missing; discover resources explicitly first'),
    845: (m._ProtocolError, 'MCP client is not open'),
    847: (ValueError, 'MCP duplicate Tool binding'),
    849: (ValueError, 'MCP Tool missing; discover explicitly before binding'),
    852: (TypeError, 'MCP binding requires explicit Pydantic schemas'),
    857: (ValueError, 'MCP execution requires an advertised structured output schema'),
    861: (ValueError, 'MCP schema mismatch'),
    880: (ValueError, 'MCP server name must be non-empty'),
    883: (ValueError, 'MCP server requires 1-64 native Tools'),
    885: (ValueError, 'MCP duplicate Tool names'),
    888: (TypeError, 'MCP resources must be an explicit URI-to-JSON mapping'),
    894: (ValueError, 'MCP resource inventory limit exceeded'),
    899: (ValueError, 'MCP exposed Tools require explicit input and output schemas'),
}


class Payload(BaseModel):
    value: int


def reject_server(site):
    def operation(payload):
        raise AssertionError("A declaration must never execute the tool")

    if site == 899:
        operation.__annotations__['return'] = dict
    native = toolkit.tool(operation, name='demo', input_schema=Payload,
                          output_schema=None if site == 899 else Payload)
    resources = {f'mcp://demo/k{i}': {} for i in range(65)} if site == 894 else None
    tools = {883: (), 885: (native, native)}.get(site, (native,))
    m._Server('' if site == 880 else 'demo', tools, [] if site == 888 else resources)


def reject_client(site):
    client = m._Client(URL, 0 if site == 600 else 1, 'other' if site == 596 else 'json')
    if site != 845:
        client._state = 'OPEN'
    if site == 646:
        client._loop = Mock()
        client._wake = Mock()
        client._thread = Mock()
        client._thread.is_alive.return_value = True
        return client.__exit__()
    if site == 807:
        for _ in range(client._queue.maxsize):
            client._queue.put_nowait(None)
        return client._submit('discover', None)
    if site == 836:
        return client.read_resource('mcp://demo/k')
    if site == 847:
        client._bound.add('demo')
    if site in (852, 857, 861):
        client._inventory['demo'] = {} if site != 861 else {'inputSchema': {}, 'outputSchema': {}}
    client.tool('demo', input_schema=None if site == 852 else Payload, output_schema=Payload)


async def reject_session(site):
    def reply(request):
        if site == 327:
            raise RuntimeError('synthetic transport failure')
        if site == 293:
            return httpx.Response(200, headers={'mcp-session-id': 'next'})
        if site == 309:
            return httpx.Response(200, json={'jsonrpc': '2.0', 'id': 1, 'result': {
                'protocolVersion': '2025-11-25', 'capabilities': {},
                'serverInfo': {'name': 'local', 'version': '1'}}})
        return httpx.Response(403 if site == 283 else 200, content=b'{}')

    transport = m._SessionTransport(URL, httpx.MockTransport(reply), 2)
    if site >= 386:
        body = {386: b'data:\n\n' * 129, 393: b'event: other\ndata: {}\n\n',
                402: b'data: {"jsonrpc":"2.0","id":1,"result":{}}\n\nextra', 406: b': comment\n\n'}[site]
        return await transport._sse(httpx.Response(200, content=body), 1)
    if site == 293:
        transport._initialized = True
        transport._sid = 'first'
    method = 'tools/list' if site == 293 else 'initialize'
    return await transport.handle_async_request(httpx.Request('POST', URL, json={'method': method, 'id': 1}))


def reject(site, monkeypatch):
    if site >= 880:
        return reject_server(site)
    if site >= 596:
        return reject_client(site)
    if site >= 283:
        return asyncio.run(reject_session(site))
    if site == 49:
        monkeypatch.setattr('importlib.metadata.version', lambda _: '0')
    probes = {
        26: lambda: transport_tools([object()]),
        31: lambda: ToolSequence([SimpleNamespace(name='x')] * 2)['x'],
        49: m._dependencies,
        58: lambda: m._json_bytes({1: True}),
        65: lambda: m._json_bytes(object()),
        71: lambda: m._json_bytes(float('nan')),
        82: lambda: m._decode(b'{"x":1,"x":2}'),
        90: lambda: m._decode(b'{'),
        95: lambda: m._object([]),
        101: lambda: m._endpoint(None),
        106: lambda: m._endpoint('http://127.0.0.1:65536/mcp'),
        117: lambda: m._name(''),
        133: lambda: m._resource_data({'a': 'x' * 262144}),
        154: lambda: m._schema({'type': 'array'}),
        161: lambda: m._schema({'type': 'object', '$schema': 'invalid'}),
        168: lambda: m._schema({'type': 'object', '$ref': 'outside'}),
        191: lambda: m._validate({'type': 'integer'}, 'x'),
    }
    return probes[site]()


@pytest.mark.parametrize('site', sorted(CASES))
def test_rejection_reason(site, monkeypatch, request):
    kind, message = CASES[site]
    with pytest.raises(kind) as caught:
        reject(site, monkeypatch)
    assert type(caught.value) is kind
    assert caught.value.args == (message,)
    origin = caught.traceback[-1]
    request.node.user_properties.append(('origin', f'{origin.path.name}:{origin.lineno + 1}'))

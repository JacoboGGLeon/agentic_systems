"""Offline evidence for context propagation and requests without params."""
import asyncio

import httpx
import pytest
from pydantic import BaseModel

import agentic_systems as toolkit
from agentic_systems import _mcp as m
from agentic_systems._tools import transport_tool


class Value(BaseModel):
    value: int


def test_context_reaches_transport_function():
    seen = []

    def echo(payload: Value, *, context: toolkit.Context) -> dict:
        seen.append(context)
        return {'value': payload.value}

    tool = transport_tool(echo, name='echo', input_schema=Value, output_schema=Value, receipt=lambda: None)
    selected = toolkit.Context({'source': 'synthetic'})
    result = tool.run({'value': 7}, context=selected)
    assert result.ok and result.data == {'value': 7}
    assert len(seen) == 1 and seen[0] is selected


def test_missing_resource_params_reach_uri_validation():
    url = 'http://127.0.0.1:8765/mcp'
    sent = []

    def transport(request):
        sent.append(request)
        pytest.fail('invalid resource must be rejected locally')

    guard = m._GuardTransport(url, httpx.MockTransport(transport))
    request = httpx.Request('POST', url, json={'jsonrpc': '2.0', 'id': 1, 'method': 'resources/read'})
    with pytest.raises(m._ProtocolError) as error:
        asyncio.run(guard.handle_async_request(request))
    assert not sent and guard.records[-1]['status'] == 'FAILED'
    assert error.value.args == ('MCP transport failure',)
    assert error.value.__suppress_context__ is True
    # Internal diagnostic only. Never include this cause in public responses.
    assert type(error.value.__context__) is ValueError
    assert error.value.__context__.args == ('MCP resource requires an exact mcp://namespace/path identifier',)

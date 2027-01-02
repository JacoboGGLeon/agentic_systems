"""MCP JSON is UTF-8; permissive Python JSON codec detection is not the wire contract."""
import asyncio
import json
import pytest

httpx = pytest.importorskip("httpx")
pytest.importorskip("mcp")
from agentic_systems import _mcp as bridge  # noqa: E402


@pytest.mark.parametrize("encoding", ["utf-16", "utf-32"])
def test_non_utf8_response_rejected_before_sdk_parser(encoding):
    url = "http://127.0.0.1:8765/mcp"
    response = {"jsonrpc": "2.0", "id": 1, "result": {
        "protocolVersion": "2025-11-25", "capabilities": {"tools": {}},
        "serverInfo": {"name": "synthetic", "version": "1"}}}
    inner = httpx.MockTransport(lambda request: httpx.Response(
        200, headers={"Content-Type": "application/json"}, content=json.dumps(response).encode(encoding)))
    guard = bridge._GuardTransport(url, inner)
    request = httpx.Request("POST", url, json={"jsonrpc": "2.0", "id": 1,
                                              "method": "initialize", "params": {}})
    with pytest.raises(bridge._ProtocolError):
        asyncio.run(guard.handle_async_request(request))

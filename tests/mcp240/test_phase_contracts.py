"""Offline boundary contracts for MCP declarations and JSON messages."""

import pytest
import uvicorn
from pydantic import BaseModel

import agentic_systems as sdk
from agentic_systems import _mcp as m


def test_endpoint_components():
    base = "http://127.0.0.1:8765/mcp"
    assert m._endpoint(base) == base
    for invalid in (
        base + "?a=b",
        base + "#a",
        base + "x",
        base.replace(":8765", ""),
        base.replace("http:", "https:"),
        base.replace("127.0.0.1", "localhost"),
        base.replace("//", "//u:p@"),
    ):
        with pytest.raises(ValueError) as exc:
            m._endpoint(invalid)
        assert (
            str(exc.value) == "MCP initial profile requires http://127.0.0.1:PORT/mcp"
        )


def test_json_boundaries():
    value = None
    for _ in range(32):
        value = [value]
    assert m._json_bytes(value) == b"[" * 32 + b"null" + b"]" * 32
    with pytest.raises(m._ProtocolError, match="^MCP JSON depth exceeded$"):
        m._json_bytes([value])
    assert len(m._json_bytes("a" * (m._LIMIT - 2))) == m._LIMIT
    with pytest.raises(m._ProtocolError, match="^MCP message limit exceeded$"):
        m._json_bytes("a" * (m._LIMIT - 1))
    assert m._json_bytes({"b": True, "a": "é"}) == '{"a":"é","b":true}'.encode()
    for item in (float("nan"), float("inf"), (1, 2)):
        with pytest.raises(m._ProtocolError, match="^MCP requires finite JSON$"):
            m._json_bytes(item)


def test_resource_keys():
    safe = {"items": [{"author": "test", "token_count": 1}]}
    assert m._resource_data(safe) == safe
    for key in (
        "Authorization",
        "Api_Key",
        "Password",
        "Secret_Key",
        "Access_Token",
        "Session_Token",
    ):
        with pytest.raises(
            m._ProtocolError, match="^MCP resource contains a credential field$"
        ):
            m._resource_data({"items": [{"example_" + key + "_field": None}]})


def test_identifiers():
    assert m._name("A-Z") == "A-Z"
    with pytest.raises(ValueError):
        m._name("bad name")
    for invalid in ("mcp://n/../a", "mcp://n/" + "x" * 249):
        with pytest.raises(ValueError) as exc:
            m._uri(invalid)
        assert (
            str(exc.value)
            == "MCP resource requires an exact mcp://namespace/path identifier"
        )


def test_schema_dialects():
    for scheme in ("http", "https"):
        modern = {
            "type": "object",
            "$schema": scheme + "://json-schema.org/draft/2020-12/schema",
        }
        assert m._schema(modern) == modern
        legacy = {
            "type": "object",
            "$schema": scheme + "://json-schema.org/draft-07/schema#",
        }
        with pytest.raises(ValueError, match="^MCP requires JSON Schema 2020-12$"):
            m._schema(legacy)
        assert m._schema(legacy, allow_draft7=True) == legacy
    with pytest.raises(ValueError, match="^MCP requires JSON Schema 2020-12$"):
        m._schema({"type": "object", "$schema": "urn:unknown"}, allow_draft7=True)


def test_nested_features():
    for key in ("$dynamicRef", "$recursiveRef", "$id", "$vocabulary"):
        with pytest.raises(ValueError, match="^MCP unsupported schema feature$"):
            m._schema({"type": "object", "allOf": [{key: "urn:local"}]})
    with pytest.raises(ValueError, match="^MCP only supports local schema references$"):
        m._schema({"type": "object", "properties": {"value": {"$ref": "urn:external"}}})


def test_validation_dispatch():
    with pytest.raises(m._ProtocolError, match="^MCP requires finite JSON$"):
        m._validate({"type": "object"}, {"data": (1, 2)})
    for scheme in ("http", "https"):
        # The dependencies keyword is enforced by draft 7 and ignored by 2020-12.
        schema = {
            "type": "object",
            "$schema": scheme + "://json-schema.org/draft-07/schema#",
            "dependencies": {"a": ["b"]},
        }
        assert m._validate(schema, {"a": 1, "b": 2}) is None
        with pytest.raises(m._ProtocolError, match="^MCP schema validation failed$"):
            m._validate(schema, {"a": 1})


class Payload(BaseModel):
    value: int


def operation(payload):
    raise AssertionError("declaration must never execute a tool")


def native(name="quote"):
    return sdk.tool(operation, name=name, input_schema=Payload, output_schema=Payload)


def test_server_declaration():
    for name in (" ", None):
        with pytest.raises(ValueError, match="^MCP server name must be non-empty$"):
            sdk.mcp_server(name=name, tools=[native()])
    for tools in ([], [native(f"tool{i}") for i in range(65)]):
        with pytest.raises(ValueError, match="^MCP server requires 1-64 native Tools$"):
            sdk.mcp_server(name="local", tools=tools)
    assert sdk.mcp_server(name="local", tools=[native()]).name == "local"
    with pytest.raises(TypeError, match="MCP resources must be"):
        sdk.mcp_server(name="local", tools=[native()], resources=[])
    resources = {f"mcp://local/r{i}": {"i": i} for i in range(65)}
    with pytest.raises(ValueError, match="^MCP resource inventory limit exceeded$"):
        sdk.mcp_server(name="local", tools=[native()], resources=resources)
    resources.pop("mcp://local/r64")
    assert (
        sdk.mcp_server(name="local", tools=[native()], resources=resources).name
        == "local"
    )


def test_startup(monkeypatch):
    calls = []
    monkeypatch.setattr(uvicorn, "run", lambda app, **kw: calls.append(kw))
    server = sdk.mcp_server(name="local", tools=[native()])
    server.run()
    assert [(c["host"], c["port"]) for c in calls] == [("127.0.0.1", 8765)]
    for kwargs in ({"host": "localhost"}, {"port": 65536}, {"port": 0}, {"port": True}):
        with pytest.raises(ValueError, match="MCP initial server profile"):
            server.run(**kwargs)
    assert len(calls) == 1


def test_manager_settings(monkeypatch):
    from mcp.server import streamable_http_manager as manager

    settings = []
    original = manager.StreamableHTTPSessionManager

    def capture(*args, **kwargs):
        instance = original(*args, **kwargs)
        settings.append(kwargs.get("security_settings"))
        return instance

    monkeypatch.setattr(manager, "StreamableHTTPSessionManager", capture)
    sdk.mcp_server(name="test", tools=[native()])._app(9876)
    (policy,) = settings
    assert policy is not None and policy.enable_dns_rebinding_protection is True
    assert policy.allowed_hosts == ["127.0.0.1:9876"]
    assert policy.allowed_origins == ["http://127.0.0.1:9876"]

"""Explicit server admission/configuration only; capture startup, never serve."""
import asyncio
import hashlib
from pathlib import Path

import anyio
import httpx
import pytest
import uvicorn

import agentic_systems as toolkit
from test_client import QuoteInput, QuoteOutput
from test_guard_semantic_boundaries import bridge, deny_physical  # noqa: F401
from test_server_app_security import initialize, no_service_or_resolution  # noqa: F401


SOURCE_SHA = '4c9a2beb645be996c4463a5923d7b804c6f3adca232357959ebc67a4856f769a'


@pytest.fixture(autouse=True)
def original_current_source_only():
    assert hashlib.sha256(Path(bridge.__file__).read_bytes()).hexdigest() == SOURCE_SHA


@pytest.fixture
def native_tools():
    called = []

    def make(name='quote', *, input_schema=QuoteInput, output_schema=QuoteOutput):
        def operation(payload):
            called.append(payload)
            raise AssertionError('Server declaration/configuration must not execute a Tool')
        return toolkit.tool(operation, name=name, input_schema=input_schema, output_schema=output_schema)

    yield make
    assert called == []


@pytest.mark.parametrize('name', [None, 1, '', ' \t'])
def test_server_name_requires_a_nonempty_string_before_activation(native_tools, name):
    with pytest.raises(ValueError):
        toolkit.mcp_server(name=name, tools=(native_tools(),))


@pytest.mark.parametrize('count', [0, 64, 65])
def test_native_tool_allowlist_has_inclusive_one_to_64_cardinality(native_tools, count):
    tools = tuple(native_tools('quote_' + str(n)) for n in range(count))
    if count in {0, 65}:
        with pytest.raises(ValueError):
            toolkit.mcp_server(name='tool-boundary', tools=tools)
    else:
        server = toolkit.mcp_server(name='tool-boundary', tools=tools)
        assert list(server._tools) == [t.name for t in tools]
        assert all(server._tools[t.name] is t for t in tools)


def test_non_native_objects_cannot_enter_the_exposed_tool_inventory():
    with pytest.raises(TypeError):
        toolkit.mcp_server(name='native-only', tools=(object(),))


def test_distinct_native_tools_with_duplicate_names_are_rejected(native_tools):
    left, right = native_tools(), native_tools()
    assert left is not right
    with pytest.raises(ValueError):
        toolkit.mcp_server(name='duplicate', tools=(left, right))


@pytest.mark.parametrize('count', [64, 65])
def test_explicit_resource_inventory_accepts_64_and_rejects_65(native_tools, count):
    selected = {'mcp://tokyo/item_' + str(n): {'selected': n} for n in range(count)}
    if count == 65:
        with pytest.raises(ValueError):
            toolkit.mcp_server(name='resource-boundary', tools=(native_tools(),), resources=selected)
    else:
        server = toolkit.mcp_server(name='resource-boundary', tools=(native_tools(),), resources=selected)
        assert server._resources == selected and server._resources is not selected


@pytest.mark.parametrize('resources', [[], 'not-a-mapping'])
def test_resources_are_an_explicit_mapping_not_an_implicit_container(native_tools, resources):
    with pytest.raises(TypeError):
        toolkit.mcp_server(name='resources', tools=(native_tools(),), resources=resources)


@pytest.mark.parametrize('side', ['input', 'output'])
def test_exposed_tools_require_each_explicit_schema(native_tools, side):
    options = {side + '_schema': None}
    with pytest.raises(ValueError):
        toolkit.mcp_server(name='schemas', tools=(native_tools(**options),))


def test_only_selected_native_tool_is_exposed_without_auto_registration(native_tools):
    chosen, other = native_tools('chosen'), native_tools('other')
    assert other.name == 'other'
    server = toolkit.mcp_server(name='selection', tools=(chosen,))
    assert list(server._tools) == ['chosen'] and server._tools['chosen'] is chosen
    assert server._resources == {}


@pytest.mark.parametrize('host,port', [('0.0.0.0', 8765), ('localhost', 8765),
                                      ('127.0.0.1', 0), ('127.0.0.1', 65536),
                                      ('127.0.0.1', True), ('127.0.0.1', 1.0)])
def test_invalid_start_destination_is_rejected_before_service_entry(native_tools, monkeypatch, host, port):
    calls = []
    monkeypatch.setattr(uvicorn, 'run', lambda *args, **kwargs: calls.append((args, kwargs)))
    server = toolkit.mcp_server(name='destination', tools=(native_tools(),))
    with pytest.raises(ValueError):
        server.run(host=host, port=port)
    assert calls == []


@pytest.mark.parametrize('port', [None, 1, 65535])
def test_start_configuration_is_captured_and_real_asgi_app_uses_that_port(native_tools, monkeypatch, port):
    captured = []

    def capture(app, **kwargs):
        captured.append((app, kwargs))  # Deliberately never call the service implementation.

    monkeypatch.setattr(uvicorn, 'run', capture)
    server = toolkit.mcp_server(name='captured-start', tools=(native_tools(),))
    if port is None:
        server.run()
    else:
        server.run(port=port)
    assert len(captured) == 1
    app, options = captured[0]
    expected_port = 8765 if port is None else port
    assert options == {'host': '127.0.0.1', 'port': expected_port, 'access_log': False, 'log_level': 'warning'}
    assert app is not None and app.routes[0].methods == {'POST'}

    async def check():
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), trust_env=False) as client:
                with anyio.fail_after(2):
                    response = await client.post(f'http://127.0.0.1:{expected_port}/mcp', json=initialize(),
                        headers={'Accept': 'application/json, text/event-stream', 'MCP-Protocol-Version': '2025-11-25'})
        assert response.status_code == 200
        assert response.json()['result']['protocolVersion'] == '2025-11-25'

    asyncio.run(check())

"""Local checks for gaps in the 2.4 trace index. No service or model is called."""
import asyncio
import inspect

import httpx
import pytest
from pydantic import BaseModel

import agentic_systems as toolkit
from agentic_systems import _mcp as m


@pytest.mark.parametrize('field', ['api_key', 'password'])
def test_nested_resource_rejection(field):
    with pytest.raises(m._ProtocolError) as error:
        m._resource_data({'items': [{field: 'inert'}]})
    assert error.value.args == ('MCP resource contains a credential field',)


@pytest.mark.parametrize('header', ['last-event-id', 'mcp-session-id'])
def test_guard_forbidden_header(header):
    url = 'http://127.0.0.1:8765/mcp'
    guard = m._GuardTransport(url, httpx.MockTransport(lambda r: pytest.fail('unexpected dispatch')))
    request = httpx.Request('POST', url, headers={header: 'inert'}, content=b'{}')
    with pytest.raises(m._ProtocolError) as error:
        asyncio.run(guard.handle_async_request(request))
    assert error.value.args == ('MCP credentials or stateful transport denied',)
    assert guard.records[-1]['status'] == 'REJECTED'


def test_server_explicit_rejection():
    server = object.__new__(m._Server)
    assert inspect.signature(server.run).parameters['host'].default == '127.0.0.1'
    with pytest.raises(ValueError) as error:
        server.run(host='not-loopback', port=0)
    assert error.value.args == ('MCP initial server profile requires loopback and a valid port',)


def test_skill_and_direct_tool():
    @toolkit.tool
    def echo(value: int) -> dict:
        return {'answer': value}

    assert toolkit.skill(name='test', tools=[echo]).inspect()['instructions'] == ''
    assert echo({'value': 7}) == {'answer': 7}
    with pytest.raises(TypeError) as error:
        echo.run({'value': 1}, context=object())
    assert error.value.args == ('Tool context must be a Context or None',)


def test_invalid_single_input_contract():
    class Payload(BaseModel):
        value: int

    def invalid(payload: str) -> dict:
        pytest.fail('never invoke an incompatible tool')

    with pytest.raises(TypeError) as error:
        toolkit.tool(invalid, input_schema=Payload)
    assert error.value.args == ('A single-parameter Tool with input_schema receives that Pydantic model; '
                                'annotate the parameter accordingly',)


def test_default_dialect_rejects_legacy():
    with pytest.raises(ValueError) as error:
        m._schema({'type': 'object', '$schema': 'http://json-schema.org/draft-07/schema#'})
    assert error.value.args == ('MCP requires JSON Schema 2020-12',)

"""Offline diagnostic probes for internal contracts. Never start a real client."""
from concurrent.futures import Future
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from agentic_systems import _mcp as m
from agentic_systems._tool_sequence import ToolSequence

URL = 'http://127.0.0.1:8765/mcp'


def test_entry_wait_and_failure(monkeypatch):
    client = m._Client(URL, 3)
    ready = Mock()
    ready.result.side_effect = RuntimeError('synthetic')
    monkeypatch.setattr(m, 'Future', lambda: ready)
    monkeypatch.setattr(m, 'threading', SimpleNamespace(Thread=Mock()))
    with pytest.raises(m._ProtocolError) as entry:
        client.__enter__()
    ready.result.assert_called_once_with(timeout=5)
    assert entry.value.args == ('MCP initialization failed',)
    assert client.inspect()['state'] == 'CLOSED'
    with pytest.raises(RuntimeError) as reopen:
        client.__enter__()
    assert reopen.value.args == ('MCP client cannot be reopened',)


def test_thread_failure_before_ready(monkeypatch):
    async def fail(ready):
        raise RuntimeError('synthetic')

    client = m._Client(URL, 3)
    monkeypatch.setattr(client, '_owner', fail)
    ready = Future()
    client._thread_main(ready)
    assert ready.done()
    error = ready.exception(timeout=0)
    assert type(error) is m._ProtocolError
    assert error.args == ('MCP initialization failed',)


def test_submit_and_close_limits(monkeypatch):
    client = m._Client(URL, 3)
    assert client._session_transport is None
    with pytest.raises(m._ProtocolError) as unopened:
        client._submit('discover', None)
    assert unopened.value.args == ('MCP client is not open',)
    future = Mock()
    future.result.return_value = ('ok', None)
    monkeypatch.setattr(m, 'Future', lambda: future)
    client._state = 'OPEN'
    client._loop = client._wake = client._thread = Mock()
    client._thread.is_alive.return_value = False
    assert client._submit('discover', None) == 'ok'
    future.result.assert_called_once_with(timeout=3.5)
    client._queue = Mock()
    client._queue.get_nowait.side_effect = m.queue.Empty
    client.__exit__()
    client._queue.put.assert_called_once_with(None, timeout=3)


def test_exact_boundary_rejections():
    with pytest.raises(ValueError) as endpoint:
        m._endpoint(URL + '#section')
    assert endpoint.value.args == ('MCP initial profile requires http://127.0.0.1:PORT/mcp',)
    with pytest.raises(ValueError) as uri:
        m._uri(42)
    assert uri.value.args == ('MCP resource requires an exact mcp://namespace/path identifier',)
    with pytest.raises(KeyError) as missing:
        ToolSequence([])['absent']
    assert missing.value.args == ('absent',)
    with pytest.raises(m._ProtocolError) as field:
        m._resource_data({'access_token': 'synthetic'})
    assert field.value.args == ('MCP resource contains a credential field',)
    with pytest.raises(ValueError) as schema:
        m._schema({'type': 'object', '$dynamicRef': '#/properties'})
    assert schema.value.args == ('MCP unsupported schema feature',)


def test_json_guards_before_validation():
    value = None
    for _ in range(33):
        value = [value]
    with pytest.raises(m._ProtocolError) as depth:
        m._json_bytes(value)
    assert depth.value.args == ('MCP JSON depth exceeded',)
    with pytest.raises(m._ProtocolError) as size:
        m._json_bytes('x' * 1_048_575)
    assert size.value.args == ('MCP message limit exceeded',)
    with pytest.raises(m._ProtocolError) as invalid:
        m._validate({}, float('nan'))
    assert invalid.value.args == ('MCP requires finite JSON',)


def test_validated_name_class_and_case():
    assert m._name('A') == 'A'
    with pytest.raises(ValueError):
        m._name('bad name')


def test_explicit_call_contract(monkeypatch):
    class Model(m.BaseModel):
        number: int

    client = m._Client(URL, 3, 'streamable-http')
    client._state = 'OPEN'
    client._guard = SimpleNamespace(authorized=set())
    schema = Model.model_json_schema()
    client._inventory['demo'] = {'inputSchema': schema, 'outputSchema': schema}
    observe = Mock(wraps=m._schema)
    monkeypatch.setattr(m, '_schema', observe)
    monkeypatch.setattr(m, 'transport_tool', lambda fn, **options: fn)
    submit = Mock(return_value='ok')
    monkeypatch.setattr(client, '_submit', submit)
    execute = client.tool('demo', input_schema=Model, output_schema=Model)
    assert [c.kwargs for c in observe.call_args_list] == [{'allow_draft7': True}] * 2
    assert execute(Model(number=1)) == 'ok'
    submit.assert_called_once_with('call', ('demo', {'number': 1}, schema, schema))

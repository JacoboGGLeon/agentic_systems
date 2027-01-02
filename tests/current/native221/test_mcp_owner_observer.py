"""Observe entry before binding or validation, independent of the owner's error translation."""
import asyncio
from concurrent.futures import Future
from contextlib import asynccontextmanager
from datetime import timedelta
from types import SimpleNamespace as NS

import anyio
import pytest
from mcp import types
from mcp.client import streamable_http
from agentic_systems import _mcp as bridge

SCENARIOS = ('call', 'read', 'resources_limit', 'resources_mime', 'resources_ninth',
             'resources', 'tools_bad_output', 'tools_limit', 'tools_ninth',
             'tools_no_output', 'tools')
URI = 'mcp://demo/item'
DRAFT = 'https://json-schema.org/draft-07/schema#'
INPUT = {'type': 'object', 'required': ['q'], 'properties': {'q': {'type': 'integer'}}}
OUTPUT = {'type': 'object', 'required': ['price'], 'properties': {'price': {'type': 'integer'}}}


def observe(log, name, target):
    async def entry(*args, **kwargs):
        # Even a missing argument must leave a record. A failed call has no completion.
        log.append(('entered', name))
        if name.startswith('list_'):
            log.append(('cursor', getattr(kwargs.get('params'), 'cursor', '<missing>')))
        result = await target(*args, **kwargs)
        log.append(('returned', name))
        return result
    return entry


@pytest.mark.parametrize('scenario', SCENARIOS)
def test_observe_owner(scenario, monkeypatch):
    async def check():
        log, notices, expected = [], [], {}
        client = object.__new__(bridge._Client)
        client.url = 'http://127.0.0.1:4242/mcp'
        client.timeout_s = 2.75
        client.transport = 'streamable-http'
        client._session_transport = None
        client._state = 'OPEN'
        future, ready = Future(), Future()
        if scenario == 'call':
            op, arg, method = 'call', ('quote', {'q': 6}, INPUT, OUTPUT), 'call_tool'
        elif scenario == 'read':
            op, arg, method = 'read_resource', URI, 'read_resource'
        elif scenario.startswith('resources'):
            op, arg, method = 'discover_resources', None, 'list_resources'
        else:
            op, arg, method = 'discover', None, 'list_tools'
        pending = [(op, arg, future, 100.5), None]
        client._queue = NS(get_nowait=lambda: pending.pop(0))
        physical, http, rx, tx = object(), object(), object(), object()

        @asynccontextmanager
        async def network(*, transport, timeout, trust_env, follow_redirects, headers):
            assert transport is client._guard and transport.inner.inner is physical
            assert timeout == transport.inner.timeout_s == 2.75
            assert not trust_env and not follow_redirects
            assert {k.lower(): v.lower() for k, v in headers.items()} == {'accept-encoding': 'identity'}
            if scenario == 'call':
                transport.records.append({'method': 'tools/call', 'id': 700, 'completed': True})
            yield http

        @asynccontextmanager
        async def channels(url, *, http_client):
            assert url == client.url and http_client is http
            yield rx, tx, None

        async def initialize():
            return NS(protocolVersion=bridge._PROFILE, capabilities=NS(tools=object()))

        async def notify(message):
            notices.append(message.root.params.requestId)

        async def call_tool(name, arguments=None, *, read_timeout_seconds=None):
            log.append(('arguments', name, arguments, read_timeout_seconds))
            assert anyio.current_effective_deadline() < float('inf')
            client._guard.records.append({'method': 'tools/call', 'id': 701, 'completed': True})
            return NS(isError=False, structuredContent={'price': 12})

        async def read_resource(uri):
            log.append(('uri', str(uri), client._guard.resource_allowed))
            client._guard.records.append({'method': 'resources/read', 'id': 701, 'completed': True})
            return NS(contents=[types.TextResourceContents(
                uri=URI, mimeType='application/json', text='{"price":12}')])

        async def inventory(*, params):
            resources = method == 'list_resources'
            assert client._guard.resource_list_allowed if resources else client._guard.list_allowed
            page = log.count(('entered', method)) - 1
            assert page < 9 and params.cursor == (str(page) if page else None)
            cursor = str(page + 1) if page == 0 or scenario.endswith('_ninth') else None
            values = []
            for k in range(65 if scenario.endswith('_limit') else 1):
                number = str(page + k)
                if resources:
                    mime = 'text/plain' if scenario == 'resources_mime' else 'application/json'
                    item = types.Resource(uri='mcp://demo/r'+number, name='r'+number, mimeType=mime)
                    key = str(item.uri)
                else:
                    output = dict(OUTPUT, **{'$schema': DRAFT})
                    if scenario == 'tools_no_output':
                        output = None
                    if scenario == 'tools_bad_output':
                        output = {'type': 'string'}
                    item = types.Tool(name='t'+number, inputSchema=dict(INPUT, **{'$schema': DRAFT}),
                                      outputSchema=output)
                    key = item.name
                expected[key] = item.model_dump(mode='json', exclude_none=True)
                values.append(item)
            return NS(nextCursor=cursor, **{'resources' if resources else 'tools': values})

        @asynccontextmanager
        async def session(read, write, *, read_timeout_seconds, allow_draft7):
            assert read is rx and write is tx and allow_draft7
            assert read_timeout_seconds == timedelta(seconds=2.75)
            yield NS(initialize=initialize, send_notification=notify,
                     call_tool=observe(log, 'call_tool', call_tool),
                     read_resource=observe(log, 'read_resource', read_resource),
                     list_tools=observe(log, 'list_tools', inventory),
                     list_resources=observe(log, 'list_resources', inventory))

        monkeypatch.setattr(bridge, '_dependencies', lambda: (NS(AsyncClient=network), None))
        monkeypatch.setattr(bridge, '_physical_transport', lambda: physical)
        monkeypatch.setattr(bridge, '_profile_session', session)
        monkeypatch.setattr(bridge, 'time', NS(perf_counter=lambda: 100.0))
        monkeypatch.setattr(streamable_http, 'streamable_http_client', channels)
        await client._owner(ready)
        # All observations below are outside the owner's catch block.
        if scenario == 'call':
            assert log == [('entered', method), ('arguments', 'quote', {'q': 6}, timedelta(seconds=0.5)),
                           ('returned', method)]
        elif scenario == 'read':
            assert log == [('entered', method), ('uri', URI, URI), ('returned', method)]
        else:
            count = 8 if scenario.endswith('_ninth') else 2 if scenario in (
                'resources', 'tools', 'tools_no_output') else 1
            events = []
            for index in range(count):
                events.extend([('entered', method), ('cursor', str(index) if index else None),
                               ('returned', method)])
            assert log == events
        assert ready.result(timeout=0) is True and not pending and not notices
        value, receipt = future.result(timeout=0)
        guard = client._guard
        assert guard.list_allowed is False and guard.resource_list_allowed is False
        assert guard.resource_allowed is None
        if scenario in ('call', 'read'):
            assert value == {'price': 12}
            assert receipt == guard.records[-1] and receipt is not guard.records[-1]
            assert receipt['id'] == 701
        else:
            assert receipt is None
            if scenario in ('resources', 'tools', 'tools_no_output'):
                assert value == expected and len(value) == 2
            else:
                assert type(value) is bridge._ProtocolError
                assert str(value) == 'MCP call failed or deadline exceeded'
    asyncio.run(check())


@pytest.mark.parametrize('failure', ('binding', 'cursor'))
def test_failed_entry_is_retained(failure):
    async def reject(*, params):
        raise ValueError('cursor')
    log = []
    call = observe(log, 'list_tools', reject)
    with pytest.raises(TypeError if failure == 'binding' else ValueError):
        asyncio.run(call(**({} if failure == 'binding' else {'params': NS(cursor='wrong')})))
    assert log == [('entered', 'list_tools'), ('cursor', '<missing>' if failure == 'binding' else 'wrong')]

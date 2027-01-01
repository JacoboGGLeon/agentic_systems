"""Exercise one real owner coroutine in the current event loop. No external I/O."""
import asyncio
import anyio
from concurrent.futures import Future
from contextlib import asynccontextmanager
from datetime import timedelta
import queue
from types import SimpleNamespace as NS

import pytest
from mcp import types
from mcp.client import streamable_http
from agentic_systems import _mcp as bridge


# New controls for #93, #140 and #244 only. Keep the original #29 source immutable.
SCENARIOS = ['expired', 'resources_cycle', 'tools_cycle']
URI = 'mcp://demo/item'
MIME = 'application/json'
DRAFT = 'https://json-schema.org/draft-07/schema#'
INPUT = {'type': 'object', 'required': ['q'], 'properties': {'q': {'type': 'integer'}}}
OUTPUT = {'type': 'object', 'required': ['price'], 'properties': {'price': {'type': 'integer'}}}
ANSWER = {'price': 12}
ERROR = 'MCP call failed or deadline exceeded'


@pytest.mark.parametrize('scenario', SCENARIOS)
def test_attempts_before_validation(scenario, monkeypatch):
    async def check():
        client = object.__new__(bridge._Client)
        client.url = 'http://127.0.0.1:4242/mcp'
        client.timeout_s = 2.75
        client.transport = 'streamable-http'
        client._session_transport = None
        client._state = 'CLOSING' if scenario == 'closing' else 'OPEN'
        ready = Future()
        future = Future()
        actions, pages, notifications, expected = [], [], [], {}
        # Assertions inside the owner can be translated into the same generic error.
        # Observe method entry first and check the log outside the catch block.
        attempts = []
        physical, http, rx, tx = object(), object(), object(), object()
        if scenario.startswith('resources'):
            op, args = 'discover_resources', None
        elif scenario.startswith('read'):
            op, args = 'read_resource', URI
        elif scenario.startswith('tools'):
            op, args = 'discover', None
        else:
            op = 'call'
            args = ('quote', {} if scenario == 'invalid_input' else {'q': 6}, INPUT, OUTPUT)
        # A deterministic synthetic monotonic clock makes boundary cases exact.
        deadline = 100.0 if scenario == 'expired' else 100.5
        entry = (op, args, future, deadline)
        pending = [entry, None]
        if scenario == 'second_poll':
            pending.insert(0, queue.Empty)
        if scenario == 'wake':
            pending[:0] = [queue.Empty, queue.Empty]
        if scenario == 'cancelled':
            discarded = Future()
            discarded.cancel()
            pending.insert(0, (op, args, discarded, deadline))

        def pull():
            if not pending:
                raise AssertionError('unexpected queue poll')
            item = pending.pop(0)
            if item is queue.Empty:
                if scenario == 'wake' and len(pending) == 2:
                    client._wake.set()
                raise queue.Empty
            return item

        client._queue = NS(get_nowait=pull)

        @asynccontextmanager
        async def network(*, transport, timeout, trust_env, follow_redirects, headers):
            assert client._loop is asyncio.get_running_loop()
            assert isinstance(client._wake, asyncio.Event)
            assert type(transport) is bridge._GuardTransport and transport is client._guard
            assert transport.url == client.url
            assert type(transport.inner) is bridge._SessionTransport
            assert transport.inner is client._session_transport
            assert transport.inner.inner is physical and transport.inner.url == client.url
            assert transport.inner.timeout_s == timeout == 2.75
            assert trust_env is False and follow_redirects is False
            assert {k.lower(): v.lower() for k, v in headers.items()} == {'accept-encoding': 'identity'}
            if scenario == 'call':
                # A previous completed call must not be mistaken for this receipt.
                transport.records.append({'method':'tools/call','id':700,'completed':True})
            yield http

        @asynccontextmanager
        async def channels(url, *, http_client):
            assert url == client.url and http_client is http
            yield rx, tx, None

        async def initialize():
            await asyncio.sleep(0)
            return NS(protocolVersion='unexpected' if scenario == 'bad_protocol' else bridge._PROFILE,
                      capabilities=NS(tools=object()))

        def emit(method):
            actions.append(method)
            receipt = {'method': method, 'id': 701}
            if scenario != 'absent_flag':
                receipt['completed'] = scenario not in ('call_error', 'read_error')
            client._guard.records.append(receipt)
            if scenario in ('call_error', 'read_error', 'completed_error', 'absent_flag'):
                raise RuntimeError('controlled failure')

        async def call_tool(name, values, *, read_timeout_seconds):
            attempts.append(('call', read_timeout_seconds))
            assert name == 'quote' and values == {'q': 6}
            assert read_timeout_seconds == timedelta(seconds=0.5)
            if scenario == 'call':
                assert anyio.current_effective_deadline() < float('inf')
            emit('tools/call')
            return NS(isError=False, structuredContent=ANSWER.copy())

        async def read_resource(uri):
            assert str(uri) == client._guard.resource_allowed == URI
            emit('resources/read')
            return NS(contents=[types.TextResourceContents(
                uri='mcp://demo/other' if scenario == 'read_uri' else URI,
                mimeType='text/plain' if scenario == 'read_mime' else MIME, text='{"price":12}')])

        async def notify(message):
            notifications.append(message.root.params.requestId)

        def inventory(params, resource):
            index = len(pages)
            assert index < 9 and params.cursor == (str(index) if index else None)
            pages.append(params.cursor)
            cycle = scenario.endswith('_cycle')
            ninth = scenario.endswith('_ninth')
            cursor = '1' if cycle else str(index + 1) if (index < 8 if ninth else index == 0) else None
            limit = scenario.endswith('_limit')
            count = 65 if limit else 1
            values = []
            for k in range(count):
                n = 0 if scenario.endswith('_duplicate') else k + index * count
                if resource:
                    obj = types.Resource(uri='mcp://demo/r'+str(n), name='r'+str(n),
                                         mimeType='text/plain' if scenario=='resources_mime' else MIME)
                    key = str(obj.uri)
                else:
                    output = None if scenario == 'tools_no_output' else (
                        {'type':'string'} if scenario == 'tools_bad_output' else dict(OUTPUT, **{'$schema':DRAFT}))
                    obj = types.Tool(name='t'+str(n), inputSchema=dict(INPUT, **{'$schema':DRAFT}), outputSchema=output)
                    key = obj.name
                expected[key] = obj.model_dump(mode='json', exclude_none=True)
                values.append(obj)
            return NS(nextCursor=cursor, **{'resources' if resource else 'tools':values})

        async def list_resources(*, params):
            attempts.append(('discover_resources', getattr(params, 'cursor', '<absent>')))
            assert client._guard.resource_list_allowed is True and op == 'discover_resources'
            return inventory(params, True)

        async def list_tools(*, params):
            attempts.append(('discover', getattr(params, 'cursor', '<absent>')))
            assert client._guard.list_allowed is True and op == 'discover'
            return inventory(params, False)

        @asynccontextmanager
        async def session(read, write, *, read_timeout_seconds, allow_draft7):
            assert read is rx and write is tx
            assert read_timeout_seconds == timedelta(seconds=2.75) and allow_draft7 is True
            yield NS(initialize=initialize, call_tool=call_tool, read_resource=read_resource,
                     list_tools=list_tools, list_resources=list_resources, send_notification=notify)

        monkeypatch.setattr(bridge,'_dependencies',lambda:(NS(AsyncClient=network),None))
        monkeypatch.setattr(bridge,'_physical_transport',lambda:physical)
        monkeypatch.setattr(bridge,'_profile_session',session)
        monkeypatch.setattr(bridge,'time',NS(perf_counter=lambda:100.0))
        monkeypatch.setattr(streamable_http,'streamable_http_client',channels)
        if scenario == 'bad_protocol':
            with pytest.raises(bridge._ProtocolError) as caught:
                await client._owner(ready)
            assert str(caught.value) == 'MCP protocol or capability mismatch'
            assert not ready.done() and not future.done()
            return
        await client._owner(ready)
        if scenario == 'expired':
            assert attempts == []
        else:
            assert attempts == [(op, None), (op, '1')]
        assert ready.done() and ready.result(timeout=0) is True
        assert not pending and future.done()
        value, receipt = future.result(timeout=0)
        guard = client._guard
        assert guard.list_allowed is False and guard.resource_list_allowed is False
        assert guard.resource_allowed is None
        cancel = scenario in ('call_error','read_error','absent_flag')
        assert notifications == ([701] if cancel else [])
        dispatched = scenario not in ('expired','invalid_input','closing') and op in ('call','read_resource')
        assert actions == (['tools/call' if op == 'call' else 'resources/read'] if dispatched else [])
        if dispatched:
            assert receipt == guard.records[-1] and receipt is not guard.records[-1]
        else:
            assert receipt is None
        if op in ('discover','discover_resources'):
            assert len(pages) == (8 if scenario.endswith('_ninth') else 1 if scenario.endswith(('_limit','_mime','_bad_output')) else 2)
        if scenario in ('resources','tools','tools_no_output'):
            assert value == expected and len(value) == 2
        elif scenario in ('transport','call','second_poll','wake','cancelled','read'):
            assert value == ANSWER
        else:
            assert type(value) is bridge._ProtocolError
            assert str(value) == ('MCP client is closing' if scenario == 'closing' else ERROR)
    asyncio.run(check())

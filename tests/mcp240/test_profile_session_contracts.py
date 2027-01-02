"""Real SDK session cache/validation controls on the private candidate seam."""
import asyncio
from contextlib import asynccontextmanager
from copy import deepcopy

import anyio
from mcp import types
from mcp.shared.message import SessionMessage
import pytest

from test_client import endpoint as endpoint  # noqa: F401
from test_draft7_output_diagnostic import schema_for
from test_guard_semantic_boundaries import bridge, deny_physical  # noqa: F401
from test_tool_binding_contracts import no_schema_retrieval  # noqa: F401


@asynccontextmanager
async def owned_session(*, extended=True):
    read_sender, read_receiver = anyio.create_memory_object_stream(0)
    write_sender, write_receiver = anyio.create_memory_object_stream(0)
    session = bridge._profile_session(read_receiver, write_sender, allow_draft7=extended)
    try:
        yield session, read_sender, write_receiver
    finally:
        for stream in (read_sender, read_receiver, write_sender, write_receiver):
            await stream.aclose()


@pytest.mark.parametrize('declared', [False, True])
def test_absent_schema_or_missing_content_uses_original_sdk_contract(declared):
    async def run():
        async with owned_session() as (session, _, wire):
            session._tool_output_schemas['quote'] = schema_for('https') if declared else None
            result = types.CallToolResult(content=[], isError=False)
            if declared:
                with pytest.raises(RuntimeError):
                    await session._validate_tool_result('quote', result)
            else:
                assert await session._validate_tool_result('quote', result) is None
            assert wire.statistics().current_buffer_used == 0
    asyncio.run(run())


@pytest.mark.parametrize('mode', ['declared', 'absent-schema', 'unlisted'])
def test_real_sdk_cache_refreshes_once_and_present_entries_do_not_refresh(mode, caplog):
    async def run():
        async with owned_session() as (session, peer, wire):
            observed = []

            async def respond():
                request = (await wire.receive()).message.root
                observed.append(request.method)
                assert request.method == 'tools/list'
                tool = {'name': 'quote', 'inputSchema': {'type': 'object'}}
                if mode == 'declared':
                    tool['outputSchema'] = schema_for('https')
                result = {'tools': [] if mode == 'unlisted' else [tool]}
                await peer.send(SessionMessage(types.JSONRPCMessage(types.JSONRPCResponse(
                    jsonrpc='2.0', id=request.id, result=result))))

            async with session:
                async with anyio.create_task_group() as tasks:
                    tasks.start_soon(respond)
                    with anyio.fail_after(1):
                        result = types.CallToolResult(content=[], isError=False, structuredContent={'line': [6, 'pieza']})
                        await session._validate_tool_result('quote', result)
                        if mode != 'unlisted':
                            await session._validate_tool_result('quote', result)
                    assert observed == ['tools/list']
            if mode == 'declared':
                assert session._tool_output_schemas['quote'] == schema_for('https')
            elif mode == 'absent-schema':
                assert session._tool_output_schemas['quote'] is None
            else:
                assert 'quote' not in session._tool_output_schemas
    asyncio.run(run())
    if mode == 'unlisted':
        assert 'cannot validate any structured content' in caplog.text


@pytest.mark.parametrize('bad', ['remote-ref', 'unknown-dialect', 'invalid-meta', 'json-profile'])
def test_profile_rejects_unsupported_schemas_without_fallback_or_fetch(bad):
    async def run():
        from jsonschema.exceptions import SchemaError
        async with owned_session(extended=bad != 'json-profile') as (session, _, wire):
            schema = schema_for('https')
            if bad == 'remote-ref':
                schema['$ref'] = 'https://example.invalid/not-authorized'
            elif bad == 'unknown-dialect':
                schema['$schema'] = 'https://example.invalid/unknown-draft'
            elif bad == 'invalid-meta':
                schema['properties']['line']['items'] = 17
            session._tool_output_schemas['quote'] = schema
            with pytest.raises((ValueError, SchemaError)):
                await session._validate_tool_result('quote', types.CallToolResult(
                    content=[], isError=False, structuredContent={'line': [6, 'pieza']}))
            assert wire.statistics().current_buffer_used == 0
    asyncio.run(run())


def test_validation_keeps_authored_cache_schema_and_result_unchanged():
    async def run():
        async with owned_session() as (session, _, wire):
            schema = schema_for('https')
            before = deepcopy(schema)
            result = types.CallToolResult(content=[], isError=False, structuredContent={'line': [6, 'pieza']})
            original_result = result.model_dump(mode='json')
            session._tool_output_schemas['quote'] = schema
            await session._validate_tool_result('quote', result)
            assert session._tool_output_schemas['quote'] is schema and schema == before
            assert schema['$schema'] == 'https://json-schema.org/draft-07/schema#'
            assert result.model_dump(mode='json') == original_result
            assert wire.statistics().current_buffer_used == 0
    asyncio.run(run())


def test_error_call_keeps_sdk_bypass_and_native_failure_without_schema_fallback(endpoint):
    with endpoint.client() as client:
        operation = endpoint.bind(client)
        endpoint.mode = 'is-error'
        result = operation.run({'quantity': 6})
        assert not result.ok and result.check_invariants().ok
        assert len(endpoint.business()) == 1

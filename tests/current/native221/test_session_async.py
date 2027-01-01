"""Additional clean checks of the changed MCP boundaries, with in-memory channels only."""
import asyncio
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock

import anyio
from copy import deepcopy
import pytest
from mcp import types
from agentic_systems import _mcp as bridge


@asynccontextmanager
async def channels():
    server, read = anyio.create_memory_object_stream(0)
    write, peer = anyio.create_memory_object_stream(0)
    async with server, read, write, peer:
        yield read, write


def test_unlisted_refresh_is_single_and_warning_matches_sdk(monkeypatch, caplog):
    async def check():
        async with channels() as (read, write):
            session = bridge._profile_session(read, write)
            refresh = AsyncMock(return_value=None)
            monkeypatch.setattr(session, 'list_tools', refresh)
            await session._validate_tool_result('quote', types.CallToolResult(content=[]))
            refresh.assert_awaited_once_with()
            assert 'quote' not in session._tool_output_schemas
    asyncio.run(check())
    assert [(r.name, r.levelname, r.getMessage()) for r in caplog.records if r.levelno >= 30] == [
        ('client', 'WARNING', 'Tool quote not listed by server, cannot validate any structured content')]


def test_declared_missing_requires_exact_sdk_failure(monkeypatch):
    async def check():
        async with channels() as (read, write):
            session = bridge._profile_session(read, write, allow_draft7=True)
            refresh = AsyncMock(return_value=None)
            monkeypatch.setattr(session, 'list_tools', refresh)
            session._tool_output_schemas['quote'] = {'type': 'object'}
            result = types.CallToolResult(content=[], isError=False)
            with pytest.raises(RuntimeError) as caught:
                await session._validate_tool_result('quote', result)
            assert type(caught.value) is RuntimeError
            assert str(caught.value) == 'Tool quote has an output schema but did not return structured content'
            refresh.assert_not_awaited()
    asyncio.run(check())


def test_https_tuple_keeps_schema_and_result(monkeypatch):
    async def check():
        async with channels() as (read, write):
            session = bridge._profile_session(read, write, allow_draft7=True)
            refresh = AsyncMock(return_value=None)
            monkeypatch.setattr(session, 'list_tools', refresh)
            schema = {'$schema': 'https://json-schema.org/draft-07/schema#', 'type': 'object',
                      'properties': {'line': {'type': 'array', 'items': [{'type': 'integer'}, {'type': 'string'}],
                                              'additionalItems': False, 'minItems': 2}},
                      'required': ['line'], 'additionalProperties': False}
            before = deepcopy(schema)
            session._tool_output_schemas['quote'] = schema
            result = types.CallToolResult(content=[], isError=False, structuredContent={'line': [6, 'pieza']})
            original = result.model_dump(mode='json')
            assert await session._validate_tool_result('quote', result) is None
            assert session._tool_output_schemas['quote'] is schema and schema == before
            assert result.model_dump(mode='json') == original
            refresh.assert_not_awaited()
    asyncio.run(check())

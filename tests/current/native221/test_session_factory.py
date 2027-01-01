"""Additional clean checks of the changed MCP boundaries, with in-memory channels only."""
import asyncio
from contextlib import asynccontextmanager
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import anyio
import httpx
import pytest
from mcp import types
from mcp.client import streamable_http
from agentic_systems import _mcp as bridge


@asynccontextmanager
async def channels():
    server, read = anyio.create_memory_object_stream(0)
    write, peer = anyio.create_memory_object_stream(0)
    async with server, read, write, peer:
        yield read, write


def test_session_preserves_timeout_streams_and_restrictive_default():
    async def check():
        async with channels() as (read, write):
            timeout = timedelta(seconds=2.75)
            session = bridge._profile_session(read, write, read_timeout_seconds=timeout)
            assert session._read_stream is read and session._write_stream is write
            assert session._session_read_timeout_seconds == timeout
            session._tool_output_schemas['quote'] = {
                'type': 'object', '$schema': 'https://json-schema.org/draft-07/schema#'}
            value = types.CallToolResult(content=[], structuredContent={'amount': 1})
            with pytest.raises(ValueError, match='requires JSON Schema 2020-12'):
                await session._validate_tool_result('quote', value)
    asyncio.run(check())

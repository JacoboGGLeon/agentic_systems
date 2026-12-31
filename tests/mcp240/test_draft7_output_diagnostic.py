"""Candidate correction roles; historical unmodified-SDK failures stay separate."""
import asyncio
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import urllib.request

import anyio
from mcp import types
import pytest
from pydantic import BaseModel, ConfigDict

from test_client import endpoint as endpoint, QuoteInput  # noqa: F401
from test_guard_semantic_boundaries import bridge, deny_physical  # noqa: F401
from test_owner_contracts import attach, streamable_client


SOURCE_SHA = '4c9a2beb645be996c4463a5923d7b804c6f3adca232357959ebc67a4856f769a'
SCHEMES = ['http', 'https']
CASES = [('valid', [6, 'pieza'], True), ('wrong-type', ['6', 'pieza'], False),
         ('extra-item', [6, 'pieza', 7], False)]


@pytest.fixture(autouse=True)
def no_external_schema_fetch(monkeypatch):
    assert hashlib.sha256(Path(bridge.__file__).read_bytes()).hexdigest() == SOURCE_SHA
    attempts = []

    def denied(*args, **kwargs):
        attempts.append(True)
        raise AssertionError('Diagnostic must never fetch a schema')

    monkeypatch.setattr(urllib.request, 'urlopen', denied)
    yield
    assert attempts == []


def schema_for(scheme):
    return {'$schema': scheme + '://json-schema.org/draft-07/schema#', 'type': 'object',
            'properties': {'line': {'type': 'array', 'items': [{'type': 'integer'}, {'type': 'string'}],
                                    'additionalItems': False, 'minItems': 2}},
            'required': ['line'], 'additionalProperties': False}


def chain_types(error):
    result = []
    seen = set()
    while error is not None and id(error) not in seen and len(result) < 8:
        seen.add(id(error))
        result.append(type(error).__name__)
        error = error.__cause__ if error.__cause__ is not None else error.__context__
    return result


def record(layer, scheme, case, expected_valid, actual, record_property):
    row = {'layer': layer, 'scheme': scheme, 'case': case, 'expected_valid': expected_valid, **actual}
    for key, value in row.items():
        record_property(key, json.dumps(value, sort_keys=True))


@pytest.mark.parametrize('scheme', SCHEMES)
@pytest.mark.parametrize('case,line,valid', CASES)
def test_public_selected_tool_obeys_declared_draft7_output(endpoint, scheme, case, line, valid, record_property):
    authored = schema_for(scheme)

    class LineOutput(BaseModel):
        model_config = ConfigDict(extra='forbid')
        line: list[object]

        @classmethod
        def model_json_schema(cls, *args, **kwargs):
            return deepcopy(authored)

    endpoint.descriptor['outputSchema'] = deepcopy(authored)
    attach(endpoint, lambda message: {'content': [], 'isError': False, 'structuredContent': {'line': line}}
           if message['method'] == 'tools/call' else None)
    with streamable_client(endpoint) as client:
        client.discover()
        operation = client.tool('quote', input_schema=QuoteInput, output_schema=LineOutput)
        result = operation.run({'quantity': 6})
        wire, = endpoint.business()
        record('public', scheme, case, valid,
               {'bound': True, 'actual_ok': result.ok, 'actual_data': result.data,
                'errors_count': len(result.errors), 'dispatches': 1, 'method': wire['method'],
                'native_invariants_ok': result.check_invariants().ok}, record_property)
        assert result.ok is valid
        if valid:
            assert result.data == {'line': line}


@pytest.mark.parametrize('scheme', SCHEMES)
@pytest.mark.parametrize('case,line,valid', CASES)
def test_explicit_adapter_helper_obeys_draft7_output(scheme, case, line, valid, record_property):
    error = None
    try:
        bridge._validate(schema_for(scheme), {'line': line})
    except bridge._ProtocolError as caught:
        error = caught
    record('helper', scheme, case, valid,
           {'actual_ok': error is None, 'exception_chain_types': chain_types(error)}, record_property)
    assert (error is None) is valid


@pytest.mark.parametrize('scheme', SCHEMES)
@pytest.mark.parametrize('case,line,valid', CASES)
def test_profile_session_output_validator_obeys_valid_draft7_schema(scheme, case, line, valid, record_property):
    async def run():
        read_sender, read_receiver = anyio.create_memory_object_stream(0)
        write_sender, write_receiver = anyio.create_memory_object_stream(0)
        session = bridge._profile_session(read_receiver, write_sender, allow_draft7=True)
        session._tool_output_schemas['quote'] = schema_for(scheme)
        error = None
        try:
            with anyio.fail_after(1):
                await session._validate_tool_result('quote', types.CallToolResult(
                    content=[], isError=False, structuredContent={'line': line}))
        except Exception as caught:
            error = caught
        finally:
            assert write_receiver.statistics().current_buffer_used == 0
            for stream in (read_sender, read_receiver, write_sender, write_receiver):
                await stream.aclose()
        return error

    error = asyncio.run(run())
    chain = chain_types(error)
    record('profile-session', scheme, case, valid, {'actual_ok': error is None, 'exception_chain_types': chain,
                                     'transport_requests': 0, 'memory_streams_closed': True}, record_property)
    if valid:
        assert error is None
    else:
        # Invalid instance rejection must be under the valid declared schema,
        # not rejection of that schema under a different draft meta-schema.
        assert error is not None and 'ValidationError' in chain and 'SchemaError' not in chain

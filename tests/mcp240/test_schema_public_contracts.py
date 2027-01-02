"""Schema contracts on original native declarations and real inert MCP discovery.

No server is started, no Tool is invoked, and no altered implementation is run.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import urllib.request

import pytest
from pydantic import BaseModel

import agentic_systems as toolkit
from test_client import endpoint as endpoint  # noqa: F401
from test_guard_semantic_boundaries import bridge, deny_physical  # noqa: F401


SOURCE_SHA = '4c9a2beb645be996c4463a5923d7b804c6f3adca232357959ebc67a4856f769a'
DRAFT7 = ('http://json-schema.org/draft-07/schema#', 'https://json-schema.org/draft-07/schema#')
DRAFT2020 = ('http://json-schema.org/draft/2020-12/schema', 'https://json-schema.org/draft/2020-12/schema')


@pytest.fixture(autouse=True)
def no_schema_retrieval(monkeypatch):
    assert hashlib.sha256(Path(bridge.__file__).read_bytes()).hexdigest() == SOURCE_SHA
    attempts = []

    def denied(*args, **kwargs):
        attempts.append(True)
        raise AssertionError('Schema retrieval is not permitted in this fixture')

    monkeypatch.setattr(urllib.request, 'urlopen', denied)
    yield
    assert attempts == []


def declare(authored):
    """An explicitly authored public Pydantic schema; no SDK method replacement."""
    calls = []

    class Declared(BaseModel):
        @classmethod
        def model_json_schema(cls, *args, **kwargs):
            return deepcopy(authored)

    class Output(BaseModel):
        total: int

    def quote(payload):
        calls.append(payload)
        raise AssertionError('Declaration must not execute business work')

    operation = toolkit.tool(quote, name='quote', input_schema=Declared, output_schema=Output)
    return operation, calls


def server_declaration(authored):
    operation, calls = declare(authored)
    server = toolkit.mcp_server(name='inert-schema', tools=(operation,))
    assert calls == []
    assert operation.inspect()['input_schema'] == authored
    return server


def nested(feature, value, location):
    branch = {'type': 'object', feature: value}
    if location == 'mapping':
        return {'type': 'object', 'properties': {'branch': branch}}
    return {'type': 'object', 'allOf': [branch]}


@pytest.mark.parametrize('feature,value', [('$dynamicRef', '#/properties'), ('$recursiveRef', '#/properties'),
                                         ('$id', 'https://example.invalid/schema'), ('$vocabulary', {})])
@pytest.mark.parametrize('location', ['mapping', 'list'])
def test_nested_prohibited_features_fail_before_server_start(feature, value, location):
    with pytest.raises(ValueError):
        server_declaration(nested(feature, value, location))


@pytest.mark.parametrize('reference', ['https://example.invalid/schema', 'file:///not-selected/schema',
                                      'urn:unselected:schema', 1, None])
@pytest.mark.parametrize('location', ['mapping', 'list'])
def test_nested_nonlocal_or_nonstr_reference_never_resolves(reference, location):
    with pytest.raises(ValueError):
        server_declaration(nested('$ref', reference, location))


@pytest.mark.parametrize('dialect', DRAFT2020)
def test_supported_2020_dialects_and_local_reference_preserve_declaration(dialect):
    authored = {'$schema': dialect, 'type': 'object', '$defs': {'quantity': {'type': 'integer'}},
                'properties': {'quantity': {'$ref': '#/$defs/quantity'}}}
    before = deepcopy(authored)
    assert server_declaration(authored).name == 'inert-schema'
    assert authored == before


@pytest.mark.parametrize('authored', [None, [], {'type': 'array'}, {'properties': {}}])
def test_server_requires_explicit_object_schema(authored):
    with pytest.raises((ValueError, bridge._ProtocolError)):
        server_declaration(authored)


@pytest.mark.parametrize('dialect', [*DRAFT7, 'https://example.invalid/dialect'])
def test_json_server_does_not_silently_accept_other_dialects(dialect):
    with pytest.raises(ValueError):
        server_declaration({'type': 'object', '$schema': dialect})


@pytest.mark.parametrize('value', [float('nan'), float('inf'), {1: 'nonstring-key'}])
def test_schema_extension_still_requires_portable_finite_json(value):
    with pytest.raises(bridge._ProtocolError):
        server_declaration({'type': 'object', 'x-explicit': value})


@pytest.mark.parametrize('depth,accepted', [(32, True), (33, False)])
def test_schema_unknown_extension_is_bounded_by_real_json_depth(depth, accepted):
    value = None
    for _ in range(depth - 1):
        value = {'child': value}
    authored = {'type': 'object', 'x-explicit': value}
    if accepted:
        assert server_declaration(authored).name == 'inert-schema'
    else:
        with pytest.raises(bridge._ProtocolError):
            server_declaration(authored)


@pytest.mark.parametrize('extra_byte', [0, 1])
def test_schema_exact_message_limit_without_starting_a_transport(extra_byte):
    authored = {'type': 'object', 'x-explicit': ''}
    def encode(value):
        return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                          separators=(',', ':')).encode('utf-8')
    authored['x-explicit'] = 'x' * (1_048_576 - len(encode(authored)) + extra_byte)
    assert len(encode(authored)) == 1_048_576 + extra_byte
    if extra_byte:
        with pytest.raises(bridge._ProtocolError):
            server_declaration(authored)
    else:
        assert server_declaration(authored).name == 'inert-schema'


def streamable(endpoint):
    client = toolkit.mcp_client(url='http://127.0.0.1:8765/mcp', transport='streamable-http', timeout_s=1)
    endpoint.clients.append(client)
    return client


@pytest.mark.parametrize('dialect', DRAFT7)
def test_explicit_streamable_draft7_tuple_items_are_valid_metadata_not_a_grant(endpoint, dialect):
    authored = {'type': 'object', '$schema': dialect,
                'properties': {'line': {'type': 'array', 'items': [{'type': 'integer'}]}}}
    endpoint.descriptor['inputSchema'] = deepcopy(authored)
    with streamable(endpoint) as client:
        assert client.discover()[0]['inputSchema'] == authored
        assert client.inspect()['authorized_tools'] == []
        assert endpoint.business() == []


@pytest.mark.parametrize('dialect', DRAFT2020)
def test_2020_schema_does_not_use_draft7_meta_schema_for_array_items(endpoint, dialect):
    endpoint.descriptor['inputSchema'] = {'type': 'object', '$schema': dialect,
        'properties': {'line': {'type': 'array', 'items': [{'type': 'integer'}]}}}
    with streamable(endpoint) as client:
        with pytest.raises(bridge._ProtocolError):
            client.discover()
        assert client.inspect()['authorized_tools'] == []
        assert endpoint.business() == []


@pytest.mark.parametrize('location', ['mapping', 'list'])
def test_remote_schema_is_rejected_without_authorization_or_business_call(endpoint, location):
    endpoint.descriptor['inputSchema'] = nested('$recursiveRef', '#/properties', location)
    with endpoint.client() as client:
        with pytest.raises(bridge._ProtocolError):
            client.discover()
        assert client.inspect()['authorized_tools'] == []
        assert endpoint.business() == []
        assert all(x['method'] in {'initialize', 'notifications/initialized', 'tools/list'} for x in endpoint.calls)


@pytest.mark.parametrize('dialect', [None, DRAFT2020[1]])
def test_default_and_explicit_2020_reject_nested_legacy_items_list(dialect):
    from jsonschema.exceptions import SchemaError

    authored = {'type': 'object',
                'properties': {'line': {'type': 'array', 'items': [{'type': 'integer'}]}}}
    if dialect is not None:
        authored['$schema'] = dialect
    # Declaration/meta-schema rejection, before any payload or Tool execution.
    with pytest.raises(SchemaError):
        server_declaration(authored)


@pytest.mark.parametrize('dialect', [None, DRAFT2020[1]])
@pytest.mark.parametrize('line,valid', [([6, 'pieza'], True), (['6', 'pieza'], False), ([6, 'otra'], False)])
def test_nested_prefix_items_2020_declaration_and_separate_pure_payload_contract(dialect, line, valid):
    from jsonschema import Draft202012Validator
    from jsonschema.exceptions import ValidationError

    authored = {'type': 'object', 'required': ['line'], 'properties': {
        'line': {'type': 'array', 'prefixItems': [{'type': 'integer', 'minimum': 1},
                                               {'type': 'string', 'const': 'pieza'}],
                 'items': False, 'minItems': 2}}}
    if dialect is not None:
        authored['$schema'] = dialect
    assert server_declaration(authored).name == 'inert-schema'
    # Separate jsonschema dependency validation: not bridge._validate,
    # a business Tool call, transport execution or an additional mutation scope.
    validator = Draft202012Validator(authored)
    if valid:
        validator.validate({'line': line})
    else:
        with pytest.raises(ValidationError):
            validator.validate({'line': line})

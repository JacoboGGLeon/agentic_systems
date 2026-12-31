"""Literal resource URI and explicit JSON sharing; original source, no sockets."""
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
from test_owner_contracts import attach, phases_reset


URI = 'mcp://tokyo/Menu_01/Part-A'
SOURCE_SHA = '4c9a2beb645be996c4463a5923d7b804c6f3adca232357959ebc67a4856f769a'
SYNTHETIC = 'PUBLIC_SYNTHETIC_CREDENTIAL_FIXTURE'


@pytest.fixture(autouse=True)
def no_resource_resolution(monkeypatch):
    assert hashlib.sha256(Path(bridge.__file__).read_bytes()).hexdigest() == SOURCE_SHA
    attempts = []

    def denied(*args, **kwargs):
        attempts.append(True)
        raise AssertionError('Resource identifiers must not be resolved externally')

    monkeypatch.setattr(urllib.request, 'urlopen', denied)
    yield
    assert attempts == []


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      separators=(',', ':')).encode('utf-8')


def declare(uri, value):
    calls = []

    class Input(BaseModel):
        quantity: int

    class Output(BaseModel):
        total: int

    def quote(payload):
        calls.append(payload)
        raise AssertionError('Resource declaration must not execute a Tool')

    operation = toolkit.tool(quote, name='quote', input_schema=Input, output_schema=Output)
    try:
        return toolkit.mcp_server(name='resource-only-fixture', tools=(operation,), resources={uri: value})
    finally:
        assert calls == []


@pytest.mark.parametrize('uri', [URI, 'mcp://t/A', 'mcp://' + 'n' * 63 + '/Part'])
def test_literal_resource_uri_is_preserved_as_application_identifier(uri):
    server = declare(uri, {'unit_cents': 4410})
    # Advanced snapshot inspection only: no public resource-inspection API is invented.
    assert list(server._resources) == [uri]


@pytest.mark.parametrize('size,accepted', [(256, True), (257, False)])
def test_uri_utf8_byte_boundary_is_inclusive(size, accepted):
    prefix = 'mcp://tokyo/'
    uri = prefix + 'A' * (size - len(prefix.encode('utf-8')))
    assert len(uri.encode('utf-8')) == size
    if accepted:
        assert list(declare(uri, {})._resources) == [uri]
    else:
        with pytest.raises(ValueError):
            declare(uri, {})


@pytest.mark.parametrize('uri', [None, False, 42, b'mcp://tokyo/menu', Path('public-fixture'), object()])
def test_resource_identifier_requires_a_string_not_an_object(uri):
    with pytest.raises(ValueError):
        declare(uri, {})


@pytest.mark.parametrize('uri', [
    'https://example.invalid/menu', 'file:///public-fixture/menu', 'mcp://Tokyo/menu',
    'mcp://tokyo/../menu', 'mcp://tokyo/%2e/menu', 'mcp://tokyo/menu?part=1',
    'mcp://tokyo/menu#part', 'mcp://caller@tokyo/menu', 'mcp://tokyo//menu',
    'mcp://tokyo/menu\\part', 'mcp://tokyo/メニュー',
])
def test_nonliteral_identifier_forms_are_rejected_without_resolution(uri):
    with pytest.raises(ValueError):
        declare(uri, {})


@pytest.mark.parametrize('field', ['authorization', 'secret_key', 'access_token', 'session_token'])
@pytest.mark.parametrize('upper', [False, True])
@pytest.mark.parametrize('location', ['mapping', 'list'])
def test_nested_credential_fields_are_rejected_case_insensitively_without_value_echo(field, upper, location, caplog):
    key = field.upper() if upper else field
    leaf = {key: SYNTHETIC}
    data = {'menu': leaf if location == 'mapping' else [leaf]}
    with pytest.raises(bridge._ProtocolError) as error:
        declare(URI, data)
    assert SYNTHETIC not in str(error.value) + caplog.text


@pytest.mark.parametrize('extra_byte', [0, 1])
def test_explicit_resource_exact_byte_limit_accepts_boundary_only(extra_byte):
    data = {'content': ''}
    data['content'] = 'x' * (262_144 - len(encode(data)) + extra_byte)
    assert len(encode(data)) == 262_144 + extra_byte
    if extra_byte:
        with pytest.raises(bridge._ProtocolError):
            declare(URI, data)
    else:
        assert encode(declare(URI, data)._resources[URI]) == encode(data)


@pytest.mark.parametrize('data', [None, [], toolkit.Context({'unit_cents': 4410}),
                                  {'value': object()}, {'value': b'bytes'}, {'value': float('nan')}])
def test_resources_require_explicit_finite_json_objects(data):
    with pytest.raises(bridge._ProtocolError):
        declare(URI, data)


def test_declaration_snapshots_nested_typed_json_without_injecting_context():
    data = {'menu': [{'label': '和食', 'unit_cents': 4410}], 'typed': [True, 1, 1.0, -0.0, None]}
    expected = encode(data)
    server = declare(URI, data)
    stored = server._resources[URI]
    assert stored is not data and stored['menu'] is not data['menu']
    assert encode(stored) == expected and not isinstance(stored, toolkit.Context)
    data['menu'][0]['unit_cents'] = 1
    data['typed'][0] = False
    assert encode(stored) == expected


def resource_result(message, value):
    if message['method'] == 'resources/list':
        return {'resources': [{'uri': URI, 'name': 'menu', 'mimeType': 'application/json'}]}
    if message['method'] == 'resources/read':
        assert message['params']['uri'] == URI
        return {'contents': [{'uri': URI, 'mimeType': 'application/json', 'text': encode(value).decode('utf-8')}]}
    return None


def test_public_read_returns_selected_copies_without_business_call_or_auto_context(endpoint):
    data = {'menu': [{'unit_cents': 4410}], 'typed': [True, 1, 1.0, -0.0, None]}
    before = deepcopy(data)
    attach(endpoint, lambda message: resource_result(message, data))
    with endpoint.client() as client:
        with pytest.raises(ValueError):
            client.read_resource(URI)
        assert client.discover_resources()[0]['uri'] == URI
        assert not any(x['method'] == 'resources/read' for x in endpoint.calls)
        first = client.read_resource(URI)
        assert encode(first) == encode(before) and not isinstance(first, toolkit.Context)
        first['menu'][0]['unit_cents'] = 1
        assert data == before
        assert encode(client.read_resource(URI)) == encode(before)
        assert client.inspect()['authorized_tools'] == [] and endpoint.business() == []
        phases_reset(client)


@pytest.mark.parametrize('field', ['authorization', 'session_token'])
def test_remote_selected_credential_content_is_redacted_and_never_activates_tools(endpoint, field, caplog):
    attach(endpoint, lambda message: resource_result(message, {'menu': [{field: SYNTHETIC}]}))
    with endpoint.client() as client:
        client.discover_resources()
        with pytest.raises(bridge._ProtocolError) as error:
            client.read_resource(URI)
        assert SYNTHETIC not in str(error.value) + json.dumps(client.inspect()) + caplog.text
        assert client.inspect()['authorized_tools'] == [] and endpoint.business() == []
        phases_reset(client)

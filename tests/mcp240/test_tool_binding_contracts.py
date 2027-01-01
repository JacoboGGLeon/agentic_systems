"""Explicit MCP Tool contracts through original pure boundaries and inert SDK."""
from copy import deepcopy
from datetime import date
import hashlib
import json
from pathlib import Path
import sys
import urllib.request

import pytest
from pydantic import BaseModel, ConfigDict, Field

import agentic_systems as toolkit
from test_client import endpoint as endpoint, PRIVATE, QuoteInput, QuoteOutput  # noqa: F401
from test_guard_semantic_boundaries import bridge, deny_physical  # noqa: F401
from test_owner_contracts import streamable_client


SOURCE_SHA = '4c9a2beb645be996c4463a5923d7b804c6f3adca232357959ebc67a4856f769a'
DRAFT7 = ['http://json-schema.org/draft-07/schema#', 'https://json-schema.org/draft-07/schema#']


@pytest.fixture(autouse=True)
def no_schema_retrieval(monkeypatch):
    assert hashlib.sha256(Path(bridge.__file__).read_bytes()).hexdigest() == SOURCE_SHA
    attempts = []

    def denied(*args, **kwargs):
        attempts.append(True)
        raise AssertionError('No external schema resolution in Tool contracts')

    monkeypatch.setattr(urllib.request, 'urlopen', denied)
    yield
    assert attempts == []


@pytest.mark.parametrize('name', ['Quote.UPPER_09-Delta', 'Q' * 64])
def test_valid_mcp_names_preserve_native_skill_named_lookup_without_execution(name):
    def quote(payload):
        raise AssertionError('Declarations must not invoke business work')

    operation = toolkit.tool(quote, name=name, input_schema=QuoteInput, output_schema=QuoteOutput)
    server = toolkit.mcp_server(name='names-only', tools=(operation,))
    skill = toolkit.skill(name='native-names', tools=(operation,), instructions='Explicit declaration only.')
    assert skill.tools[name] is skill.tools[0] is operation
    assert operation.name == name and list(server._tools) == [name]


@pytest.mark.parametrize('name', [None, 42, 1.0, '', 'bad name', 'bad/name', 'Q' * 65])
def test_invalid_mcp_name_rejects_before_closed_client_phase_or_discovery(name):
    client = toolkit.mcp_client(url='http://127.0.0.1:8765/mcp')
    with pytest.raises(ValueError):
        client.tool(name, input_schema=QuoteInput, output_schema=QuoteOutput)
    assert client.inspect()['state'] == 'NEW' and client.inspect()['requests'] == []


@pytest.mark.parametrize('dialect', DRAFT7)
def test_validate_uses_explicit_draft7_for_tuple_style_items(dialect):
    schema = {'type': 'object', '$schema': dialect, 'properties': {
        'line': {'type': 'array', 'items': [{'type': 'integer'}], 'additionalItems': False}}}
    value = {'line': [6]}
    before = deepcopy(value)
    assert bridge._validate(schema, value) is None and value == before
    with pytest.raises(bridge._ProtocolError):
        bridge._validate(schema, {'line': ['6']})


@pytest.mark.parametrize('dialect', [None, 'https://json-schema.org/draft/2020-12/schema'])
def test_validate_uses_default_or_explicit_2020_for_prefix_items(dialect):
    schema = {'type': 'object', 'properties': {
        'line': {'type': 'array', 'prefixItems': [{'type': 'integer'}], 'items': False}}}
    if dialect is not None:
        schema['$schema'] = dialect
    assert bridge._validate(schema, {'line': [6]}) is None
    with pytest.raises(bridge._ProtocolError):
        bridge._validate(schema, {'line': ['6']})


@pytest.mark.parametrize('kind', ['nonfinite', 'deep'])
def test_validate_checks_actual_json_value_before_permissive_schema(kind):
    value = float('nan')
    if kind == 'deep':
        value = None
        for _ in range(33):
            value = [value]
    with pytest.raises(bridge._ProtocolError):
        bridge._validate({}, value)


def test_validate_empty_registry_denies_external_resolution_without_fetching(caplog, monkeypatch):
    uri = 'https://example.invalid/PUBLIC_UNSELECTED_SCHEMA'
    attempted = []

    def reject_fetch(*args, **kwargs):
        attempted.append(True)
        raise AssertionError('Unexpected schema resolution during validation')

    # Defense-in-depth helper contract, not admission of this forbidden schema
    # through public discovery/binding (those paths reject it earlier).
    # Attribute a swallowed resolver error to this call. The outer guard
    # still watches the rest of the test lifecycle.
    with monkeypatch.context() as local:
        local.setattr(urllib.request, 'urlopen', reject_fetch)
        with pytest.raises(bridge._ProtocolError) as error:
            bridge._validate({'$ref': uri}, {})
    assert not attempted, 'Validation attempted to fetch an external schema'
    assert uri not in str(error.value) + caplog.text


def test_client_requires_open_discovery_selection_and_single_binding(endpoint):
    client = toolkit.mcp_client(url='http://127.0.0.1:8765/mcp')
    with pytest.raises(bridge._ProtocolError):
        client.tool('quote', input_schema=QuoteInput, output_schema=QuoteOutput)
    with endpoint.client() as client:
        before = len(endpoint.calls)
        with pytest.raises(ValueError):
            client.tool('quote', input_schema=QuoteInput, output_schema=QuoteOutput)
        assert len(endpoint.calls) == before
        client.discover()
        assert client.inspect()['authorized_tools'] == []
        with pytest.raises(ValueError):
            client.tool('unselected', input_schema=QuoteInput, output_schema=QuoteOutput)
        selected = client.tool('quote', input_schema=QuoteInput, output_schema=QuoteOutput)
        with pytest.raises(ValueError):
            client.tool('quote', input_schema=QuoteInput, output_schema=QuoteOutput)
        assert selected.name == 'quote' and client.inspect()['authorized_tools'] == ['quote']
        assert endpoint.business() == []


@pytest.mark.parametrize('side', ['input', 'output'])
@pytest.mark.parametrize('invalid', [None, int])
def test_binding_requires_explicit_pydantic_model_classes_without_grant(endpoint, side, invalid):
    with endpoint.client() as client:
        client.discover()
        models = {'input_schema': QuoteInput, 'output_schema': QuoteOutput}
        models[side + '_schema'] = invalid
        with pytest.raises(TypeError):
            client.tool('quote', **models)
        assert client.inspect()['authorized_tools'] == [] and endpoint.business() == []


def test_streamable_metadata_without_output_contract_cannot_bind_for_execution(endpoint):
    del endpoint.descriptor['outputSchema']
    with streamable_client(endpoint) as client:
        assert 'outputSchema' not in client.discover()[0]
        with pytest.raises(ValueError):
            client.tool('quote', input_schema=QuoteInput, output_schema=QuoteOutput)
        assert client.inspect()['authorized_tools'] == [] and endpoint.business() == []


@pytest.mark.parametrize('side', ['input', 'output'])
def test_different_local_schema_cannot_bind_to_same_named_descriptor(endpoint, side):
    class Different(BaseModel):
        other: int

    with endpoint.client() as client:
        client.discover()
        models = {'input_schema': QuoteInput, 'output_schema': QuoteOutput}
        models[side + '_schema'] = Different
        with pytest.raises(ValueError):
            client.tool('quote', **models)
        assert client.inspect()['authorized_tools'] == [] and endpoint.business() == []


@pytest.mark.parametrize('dialect', DRAFT7)
def test_streamable_draft7_binds_both_explicit_models_and_executes_selected_tool(endpoint, dialect):
    class DraftInput(QuoteInput):
        @classmethod
        def model_json_schema(cls, *args, **kwargs):
            return {**super().model_json_schema(*args, **kwargs), '$schema': dialect}

    class DraftOutput(QuoteOutput):
        @classmethod
        def model_json_schema(cls, *args, **kwargs):
            return {**super().model_json_schema(*args, **kwargs), '$schema': dialect}

    endpoint.descriptor['inputSchema'] = DraftInput.model_json_schema()
    endpoint.descriptor['outputSchema'] = DraftOutput.model_json_schema()
    with streamable_client(endpoint) as client:
        client.discover()
        operation = client.tool('quote', input_schema=DraftInput, output_schema=DraftOutput)
        result = operation.run({'quantity': 6})
        assert result.ok and result.data == {'total_cents': 26460}
        assert len(endpoint.business()) == 1


@pytest.mark.parametrize('payload', [{'quantity': 0}, {'quantity': '6'}, {'quantity': True},
                                    {'quantity': 6, 'context': {'public': True}}])
def test_native_input_failure_prevents_remote_business_dispatch(endpoint, payload):
    with endpoint.client() as client:
        operation = endpoint.bind(client)
        result = operation.run(payload)
        assert not result.ok and result.check_invariants().ok
        assert endpoint.business() == []


def test_remote_tool_remains_native_skill_with_private_context_and_one_receipt(endpoint):
    with endpoint.client() as client:
        remote = endpoint.bind(client)
        skill = toolkit.skill(name='pricing', tools=(remote,), instructions='Use the selected quote contract.')
        assert skill.tools['quote'] is skill.tools[0] is remote
        context = toolkit.Context({'private_reference': PRIVATE})
        result = skill.tools['quote'].run({'quantity': 6}, context=context)
        assert result.ok and result.data == {'total_cents': 26460} and result.check_invariants().ok
        assert len(result.tool_events) == 1 and result.usage['tool_calls'] == 1
        wire, = endpoint.business()
        assert result.meta['mcp'] == result.tool_events[0].meta['mcp']
        assert result.meta['mcp']['id'] == wire['id']
        assert PRIVATE not in json.dumps(endpoint.calls)
        assert result.usage.get('inference_requests', 0) == 0


def test_invalid_remote_output_is_native_failure_without_value_echo_or_replay(endpoint, caplog):
    with endpoint.client() as client:
        operation = endpoint.bind(client)
        endpoint.mode = 'bad-output'
        result = operation.run({'quantity': 6})
        assert not result.ok and result.check_invariants().ok and len(endpoint.business()) == 1
        assert PRIVATE not in json.dumps(result.to_dict()) + json.dumps(client.inspect()) + caplog.text


def _assert_selected_dump(modes, days):
    assert modes == ['json'], f'Selected MCP model_dump expected exactly one mode="json", observed {modes!r}'
    assert days == ['2026-12-28'], 'Selected MCP model_dump did not return the ISO date'


def test_selected_dump_diagnostics_reject_missing_ambiguous_or_non_json_observations():
    # Inert observations only. A bad mode must take precedence even if the
    # serializer raised before returning a value or produced the right date.
    for modes in ([], ['json', 'json'], [None], ['XXjsonXX'], ['JSON'], ['<omitted>']):
        with pytest.raises(AssertionError, match='Selected MCP model_dump expected') as error:
            _assert_selected_dump(modes, [] if modes == [None] else ['2026-12-28'])
        assert f'observed {modes!r}' in str(error.value)
    with pytest.raises(AssertionError, match='did not return the ISO date'):
        _assert_selected_dump(['json'], [date(2026, 12, 28)])


def test_business_model_uses_json_serialization_before_selected_call(endpoint):
    modes, days = [], []
    selected_code = None

    class DatedInput(BaseModel):
        model_config = ConfigDict(extra='forbid')
        quantity: int = Field(gt=0)
        day: date

        def model_dump(self, **kwargs):
            # Other engine calls also dump the model. Observe only the selected
            # transport closure, before Pydantic can reject or normalize a mode.
            caller = sys._getframe(1)
            selected = (caller.f_code is selected_code and caller.f_globals is vars(bridge)
                        and caller.f_locals.get('self') is client and caller.f_locals.get('payload') is self
                        and caller.f_locals.get('name') == 'quote')
            if selected:
                modes.append(kwargs.get('mode', '<omitted>'))
            data = super().model_dump(**kwargs)
            if selected:
                days.append(data.get('day'))
            return data

    endpoint.descriptor['inputSchema'] = DatedInput.model_json_schema()
    with endpoint.client() as client:
        client.discover()
        operation = client.tool('quote', input_schema=DatedInput, output_schema=QuoteOutput)
        assert operation._function.__globals__ is vars(bridge)
        selected_code = operation._function.__code__
        result = operation.run({'quantity': 6, 'day': '2026-12-28'})
        _assert_selected_dump(modes, days)
        assert result.ok and result.data == {'total_cents': 26460}
        wire, = endpoint.business()
        assert wire['params']['arguments'] == {'quantity': 6, 'day': '2026-12-28'}

"""Current-source metadata/authorization only, real SDK over owned mocks."""
import asyncio
import hashlib
import json
from pathlib import Path

import httpx
import pytest

import agentic_systems as toolkit
from test_client import (
    endpoint as endpoint,
    QuoteInput,
    QuoteOutput,
    test_failed_rediscovery_revokes_previous_authorization as assert_failed_rediscovery,
)
from test_guard_semantic_boundaries import bridge, deny_physical  # noqa: F401
from test_owner_contracts import attach, phases_reset, streamable_client


SOURCE_SHA = '4c9a2beb645be996c4463a5923d7b804c6f3adca232357959ebc67a4856f769a'
URL = 'http://127.0.0.1:8765/mcp'
URI = 'mcp://tokyo/menu'


@pytest.fixture(autouse=True)
def current_source_only():
    assert hashlib.sha256(Path(bridge.__file__).read_bytes()).hexdigest() == SOURCE_SHA


@pytest.mark.parametrize('method', ['tools/list', 'resources/list', 'resources/read', 'tools/call'])
def test_initial_guard_does_not_grant_metadata_or_resource_or_tool_phase(method):
    seen = []
    guard = bridge._GuardTransport(URL, httpx.MockTransport(lambda request: seen.append(request)))

    async def run():
        try:
            request = httpx.Request('POST', URL, json={'jsonrpc': '2.0', 'id': 1, 'method': method,
                'params': {'name': 'quote', 'uri': URI, 'arguments': {'quantity': 6}}})
            with pytest.raises(bridge._ProtocolError):
                await guard.handle_async_request(request)
            assert seen == [] and guard.records[-1]['status'] == 'REJECTED'
            assert guard.authorized == set()
        finally:
            await guard.aclose()
    asyncio.run(run())


@pytest.mark.parametrize('transport', ['json', 'streamable-http'])
def test_inspect_reports_profile_and_copy_without_grant_or_extra_rpc(endpoint, transport):
    unopened = toolkit.mcp_client(url=URL, transport=transport)
    assert unopened.inspect()['profile'] == '2025-11-25'
    assert unopened.inspect()['transport'] == transport and unopened.inspect()['requests'] == []
    with endpoint.client() if transport == 'json' else streamable_client(endpoint) as client:
        before = len(endpoint.calls)
        report = client.inspect()
        assert report['profile'] == '2025-11-25' and report['transport'] == transport
        assert report['authorized_tools'] == [] and report['requests']
        original_status = report['requests'][0]['status']
        report['profile'] = 'caller-copy'
        report['authorized_tools'].append('not-a-grant')
        report['requests'][0]['status'] = 'caller-copy'
        fresh = client.inspect()
        assert fresh['profile'] == '2025-11-25' and fresh['authorized_tools'] == []
        assert fresh['requests'][0]['status'] == original_status
        assert len(endpoint.calls) == before and endpoint.business() == []


def test_caller_inventory_copy_and_stable_rediscovery_preserve_only_explicit_binding(endpoint):
    with endpoint.client() as client:
        inventory = client.discover()
        assert client.inspect()['authorized_tools'] == [] and endpoint.business() == []
        inventory[0]['inputSchema']['properties']['quantity']['type'] = 'string'
        operation = client.tool('quote', input_schema=QuoteInput, output_schema=QuoteOutput)
        client.discover()
        assert client.inspect()['authorized_tools'] == ['quote']
        result = operation.run({'quantity': 6})
        assert result.ok and result.data == {'total_cents': 26460}
        assert len(endpoint.business()) == 1
        assert len([x for x in endpoint.calls if x['method'] == 'tools/list']) == 2
        phases_reset(client)


@pytest.mark.parametrize('before,after', [(1, 1.0), (True, 1), (0.0, -0.0)])
def test_typed_metadata_drift_revokes_without_dispatch_or_python_equality_shortcut(endpoint, before, after):
    endpoint.descriptor['_meta'] = {'contract_value': before}
    with endpoint.client() as client:
        original = client.discover()[0]['meta']['contract_value']
        assert type(original) is type(before)
        client.tool('quote', input_schema=QuoteInput, output_schema=QuoteOutput)
        assert client.inspect()['authorized_tools'] == ['quote']
        endpoint.descriptor['_meta']['contract_value'] = after
        current = client.discover()[0]['meta']['contract_value']
        assert type(current) is type(after)
        assert json.dumps(original) != json.dumps(current)
        assert client.inspect()['authorized_tools'] == [] and endpoint.business() == []
        assert len([x for x in endpoint.calls if x['method'] == 'tools/list']) == 2


def test_disappearing_named_descriptor_revokes_without_authorizing_replacement(endpoint):
    with endpoint.client() as client:
        endpoint.bind(client)
        endpoint.descriptor['name'] = 'replacement'
        assert [x['name'] for x in client.discover()] == ['replacement']
        assert client.inspect()['authorized_tools'] == [] and endpoint.business() == []


def test_resource_metadata_copy_never_auto_reads_and_only_internal_listed_uri_is_selected(endpoint):
    def result(message):
        if message['method'] == 'resources/list':
            return {'resources': [{'uri': URI, 'name': 'menu', 'mimeType': 'application/json'}]}
        if message['method'] == 'resources/read':
            assert message['params']['uri'] == URI
            return {'contents': [{'uri': URI, 'mimeType': 'application/json', 'text': '{"selected":true}'}]}
        return None

    attach(endpoint, result)
    with endpoint.client() as client:
        before = len(endpoint.calls)
        with pytest.raises(ValueError):
            client.read_resource(URI)
        assert len(endpoint.calls) == before
        inventory = client.discover_resources()
        assert not any(x['method'] == 'resources/read' for x in endpoint.calls)
        inventory[0]['uri'] = 'mcp://tokyo/not-listed'
        before = len(endpoint.calls)
        with pytest.raises(ValueError):
            client.read_resource(inventory[0]['uri'])
        assert len(endpoint.calls) == before
        selected = client.read_resource(URI)
        assert selected == {'selected': True} and not isinstance(selected, toolkit.Context)
        assert len([x for x in endpoint.calls if x['method'] == 'resources/list']) == 1
        assert len([x for x in endpoint.calls if x['method'] == 'resources/read']) == 1
        assert client.inspect()['authorized_tools'] == [] and endpoint.business() == []
        phases_reset(client)


def test_existing_failed_rediscovery_revocation_contract_is_retained_under_guards(endpoint):
    assert_failed_rediscovery(endpoint)

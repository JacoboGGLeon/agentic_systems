"""Client owner contracts through real public client and inert SDK transport."""
from concurrent.futures import ThreadPoolExecutor
import json

import httpx
import pytest

from test_client import endpoint as endpoint, QuoteInput, QuoteOutput
from test_guard_semantic_boundaries import bridge, deny_physical  # noqa: F401

URI = 'mcp://tokyo/menu'


def attach(endpoint, result_for):
    original = endpoint.handle

    async def handle(request):
        message = json.loads(request.content)
        result = result_for(message)
        if result is None:
            return await original(request)
        endpoint.calls.append(message)
        return httpx.Response(200, json={'jsonrpc': '2.0', 'id': message['id'], 'result': result})

    endpoint.handle = handle


def phases_reset(client):
    assert not client._guard.list_allowed
    assert not client._guard.resource_list_allowed
    assert client._guard.resource_allowed is None


def test_two_page_tools_are_combined_but_metadata_grants_nothing(endpoint):
    def result(message):
        if message['method'] != 'tools/list':
            return None
        cursor = message.get('params', {}).get('cursor')
        descriptor = {**endpoint.descriptor, 'name': 'quote' if cursor is None else 'other'}
        return {'tools': [descriptor], **({'nextCursor': 'page-two'} if cursor is None else {})}

    attach(endpoint, result)
    with endpoint.client() as client:
        inventory = client.discover()
        assert [x['name'] for x in inventory] == ['quote', 'other']
        pages = [x for x in endpoint.calls if x['method'] == 'tools/list']
        assert [x.get('params', {}).get('cursor') for x in pages] == [None, 'page-two']
        assert client.inspect()['authorized_tools'] == [] and endpoint.business() == []
        inventory[0]['name'] = 'caller-copy'
        remote = client.tool('quote', input_schema=QuoteInput, output_schema=QuoteOutput)
        assert remote.run({'quantity': 6}).data == {'total_cents': 26460}
        phases_reset(client)


def test_two_page_resources_read_only_explicit_selection_and_concurrent_results(endpoint):
    def result(message):
        if message['method'] == 'resources/list':
            cursor = message.get('params', {}).get('cursor')
            return {'resources': [{'uri': URI + ('2' if cursor else '1'), 'name': 'menu',
                                   'mimeType': 'application/json'}],
                    **({'nextCursor': 'resource-two'} if not cursor else {})}
        if message['method'] == 'resources/read':
            uri = message['params']['uri']
            return {'contents': [{'uri': uri, 'mimeType': 'application/json', 'text': json.dumps({'selected': uri})}]}
        return None

    attach(endpoint, result)
    with endpoint.client() as client:
        inventory = client.discover_resources()
        assert [x['uri'] for x in inventory] == [URI + '1', URI + '2']
        assert not any(x['method'] == 'resources/read' for x in endpoint.calls)
        assert client.inspect()['authorized_tools'] == []
        with ThreadPoolExecutor(max_workers=2) as pool:
            values = list(pool.map(client.read_resource, [URI + '1', URI + '2']))
        assert values == [{'selected': URI + '1'}, {'selected': URI + '2'}]
        phases_reset(client)


@pytest.mark.parametrize('resource', [False, True])
@pytest.mark.parametrize('count,valid', [(64, True), (65, False)])
def test_inventory_exact_cardinality_and_cleanup(endpoint, resource, count, valid):
    method = 'resources/list' if resource else 'tools/list'

    def result(message):
        if message['method'] != method:
            return None
        if resource:
            return {'resources': [{'uri': URI + str(i), 'name': 'menu', 'mimeType': 'application/json'} for i in range(count)]}
        return {'tools': [{**endpoint.descriptor, 'name': 'tool' + str(i)} for i in range(count)]}

    attach(endpoint, result)
    with endpoint.client() as client:
        discover = client.discover_resources if resource else client.discover
        if valid:
            assert len(discover()) == count
        else:
            with pytest.raises(bridge._ProtocolError):
                discover()
        phases_reset(client)
        assert client.inspect()['authorized_tools'] == [] and endpoint.business() == []


@pytest.mark.parametrize('resource', [False, True])
def test_pagination_eight_requests_bound_without_cursor_replay(endpoint, resource):
    method = 'resources/list' if resource else 'tools/list'
    seen = []

    def result(message):
        if message['method'] != method:
            return None
        seen.append(message.get('params', {}).get('cursor'))
        return {'resources' if resource else 'tools': [], 'nextCursor': 'unique-' + str(len(seen))}

    attach(endpoint, result)
    with endpoint.client() as client:
        with pytest.raises(bridge._ProtocolError):
            (client.discover_resources if resource else client.discover)()
        assert len(seen) == 8 and len(set(seen)) == 8
        phases_reset(client)


@pytest.mark.parametrize('kind', ['count', 'uri', 'mime', 'blob', 'array'])
def test_resource_payload_identity_type_and_singularity_error_is_recoverable(endpoint, kind):
    state = {'bad': True}

    def result(message):
        if message['method'] == 'resources/list':
            return {'resources': [{'uri': URI, 'name': 'menu', 'mimeType': 'application/json'}]}
        if message['method'] != 'resources/read':
            return None
        content = {'uri': URI, 'mimeType': 'application/json', 'text': '{"price":4410}'}
        if state['bad']:
            if kind == 'uri':
                content['uri'] = URI + '-different'
            if kind == 'mime':
                content['mimeType'] = 'text/plain'
            if kind == 'blob':
                del content['text']
                content['blob'] = 'AA=='
            if kind == 'array':
                content['text'] = '[]'
        return {'contents': [content, content] if state['bad'] and kind == 'count' else [content]}

    attach(endpoint, result)
    with endpoint.client() as client:
        client.discover_resources()
        with pytest.raises(bridge._ProtocolError) as error:
            client.read_resource(URI)
        assert error.value.__context__ is None and error.value.__cause__ is None
        phases_reset(client)
        assert client.inspect()['state'] == 'OPEN'
        state['bad'] = False
        assert client.read_resource(URI) == {'price': 4410}
        phases_reset(client)
        assert endpoint.business() == []


def test_resource_dto_omits_absent_optional_fields(endpoint):
    attach(endpoint, lambda m: {'resources': [{'uri': URI, 'name': 'menu', 'mimeType': 'application/json'}]}
           if m['method'] == 'resources/list' else None)
    with endpoint.client() as client:
        item = client.discover_resources()[0]
        assert 'description' not in item and 'annotations' not in item
        assert item['uri'] == URI


def test_resource_cycle_stops_on_second_page_not_only_global_page_limit(endpoint):
    pages = []

    def result(message):
        if message['method'] == 'resources/list':
            pages.append(message.get('params', {}).get('cursor'))
            return {'resources': [], 'nextCursor': 'same'}
        return None

    attach(endpoint, result)
    with endpoint.client() as client:
        with pytest.raises(bridge._ProtocolError):
            client.discover_resources()
        assert pages == [None, 'same']
        phases_reset(client)


def streamable_client(endpoint):
    import agentic_systems as toolkit
    client = toolkit.mcp_client(url='http://127.0.0.1:8765/mcp', transport='streamable-http', timeout_s=1)
    endpoint.clients.append(client)
    return client


def test_streamable_discovery_accepts_explicit_draft7_input_without_grant(endpoint):
    endpoint.descriptor['inputSchema']['$schema'] = 'http://json-schema.org/draft-07/schema#'
    with streamable_client(endpoint) as client:
        assert client.discover()[0]['inputSchema']['$schema'].endswith('draft-07/schema#')
        assert client.inspect()['authorized_tools'] == []
        phases_reset(client)


@pytest.mark.parametrize('transport,missing,valid', [('json', True, False),
                                                   ('streamable-http', True, True),
                                                   ('streamable-http', False, False)])
def test_output_schema_policy_is_profile_specific_and_not_silently_skipped(endpoint, transport, missing, valid):
    if missing:
        del endpoint.descriptor['outputSchema']
    else:
        endpoint.descriptor['outputSchema'] = {'type': 'array'}
    context = endpoint.client() if transport == 'json' else streamable_client(endpoint)
    with context as client:
        if valid:
            assert 'outputSchema' not in client.discover()[0]
        else:
            with pytest.raises(bridge._ProtocolError):
                client.discover()
        assert client.inspect()['authorized_tools'] == []
        phases_reset(client)


def test_owner_success_resource_receipt_preserves_identity_before_public_clear(endpoint):
    def result(message):
        if message['method'] == 'resources/list':
            return {'resources': [{'uri': URI, 'name': 'menu', 'mimeType': 'application/json'}]}
        if message['method'] == 'resources/read':
            return {'contents': [{'uri': URI, 'mimeType': 'application/json', 'text': '{"price":4410}'}]}
        return None

    attach(endpoint, result)
    with endpoint.client() as client:
        client.discover_resources()
        token = bridge._receipt.set(None)
        try:
            assert client._submit('read_resource', URI) == {'price': 4410}
            receipt = bridge._receipt.get()
            assert receipt['method'] == 'resources/read' and receipt['uri'] == URI and receipt['completed'] is True
            assert receipt['id'] == [x for x in endpoint.calls if x['method'] == 'resources/read'][-1]['id']
        finally:
            bridge._receipt.reset(token)
        assert client.read_resource(URI) == {'price': 4410}
        assert bridge._receipt.get() is None

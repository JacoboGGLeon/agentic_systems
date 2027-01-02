"""Exercise the public MCP client with an in-memory, case-insensitive HTTP peer."""
import json

import httpx
import pytest

import agentic_systems as toolkit
from test_client import PROFILE, URL, endpoint as endpoint  # noqa: F401


@pytest.mark.parametrize('framing', ['json', 'sse'])
def test_owned_session_headers_and_tool_result(endpoint, framing):
    original = endpoint.handle
    sid = 'local-CaseSensitive-ID'
    requests = []
    closes = []

    async def respond(request):
        if request.method == 'DELETE':
            closes.append((str(request.url), request.headers.get_list('Mcp-Session-Id'),
                           request.headers.get_list('Mcp-Protocol-Version')))
            return httpx.Response(204)
        method = json.loads(request.content)['method']
        algorithms = [value.strip().lower() for value in
                      request.headers.get_list('ACCEPT-ENCODING', split_commas=True)]
        requests.append((method, request.headers.get_list('MCP-SESSION-ID'), algorithms))
        response = await original(request)
        if response.status_code == 200:
            if framing == 'sse':
                response = httpx.Response(200, headers={'CoNtEnT-TyPe': 'text/event-stream'},
                                          content=b'data: ' + response.content + b'\n\n')
            else:
                response.headers['CoNtEnT-TyPe'] = 'application/json; charset=utf-8'
        if method == 'initialize':
            response.headers['McP-SeSsIoN-Id'] = sid
        return response

    endpoint.handle = respond
    client = toolkit.mcp_client(url=URL, transport='streamable-http', timeout_s=5)
    endpoint.clients.append(client)
    with client:
        result = endpoint.bind(client).run({'quantity': 6})
        assert result.ok and result.data == {'total_cents': 26460}
        assert result.check_invariants().ok and not closes
        wire, = endpoint.business()
        receipt = result.meta['mcp']
        assert receipt['id'] == wire['id'] and receipt['status'] == 200
        assert sid not in json.dumps(client.inspect()) and sid not in json.dumps(receipt)
    assert requests == [('initialize', [], ['identity']),
                        ('notifications/initialized', [sid], ['identity']),
                        ('tools/list', [sid], ['identity']),
                        ('tools/call', [sid], ['identity'])]
    assert closes == [(URL, [sid], [PROFILE])]

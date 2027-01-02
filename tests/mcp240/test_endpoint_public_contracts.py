"""Endpoint constructor validation only: no client entry, service or DNS."""
import hashlib
from pathlib import Path
import socket
import threading
import traceback
import urllib.request

import pytest

import agentic_systems as toolkit
from test_guard_semantic_boundaries import bridge, deny_physical  # noqa: F401


SOURCE_SHA = '4c9a2beb645be996c4463a5923d7b804c6f3adca232357959ebc67a4856f769a'


@pytest.fixture(autouse=True)
def constructor_has_no_external_activity(monkeypatch):
    assert hashlib.sha256(Path("/opt/project/src/agentic_systems/_mcp.py").read_bytes()).hexdigest() == SOURCE_SHA
    assert Path(bridge.__file__) == Path("/opt/project/mutants/src/agentic_systems/_mcp.py")
    assert hashlib.sha256(Path(bridge.__file__).read_bytes()).hexdigest() == 'e9a08a4178079abcf285055b7a9e8f17ed9ef5ba4b6a5c2ae96387067f133f7e'
    attempts = []

    def denied(*args, **kwargs):
        attempts.append(True)
        raise AssertionError('Endpoint construction must remain inert')

    for name in ('gethostbyname', 'gethostbyname_ex', 'gethostbyaddr', 'getnameinfo'):
        monkeypatch.setattr(socket, name, denied)
    monkeypatch.setattr(socket.socket, 'bind', denied)
    monkeypatch.setattr(socket.socket, 'listen', denied)
    monkeypatch.setattr(threading.Thread, 'start', denied)
    monkeypatch.setattr(urllib.request, 'urlopen', denied)
    yield
    assert attempts == []


@pytest.mark.parametrize('url', ['http://127.0.0.1:1/mcp', 'http://127.0.0.1:8765/mcp',
                                 'http://127.0.0.1:65535/mcp'])
@pytest.mark.parametrize('transport', ['json', 'streamable-http'])
def test_valid_literal_endpoint_is_preserved_without_starting_client(url, transport):
    client = toolkit.mcp_client(url=url, transport=transport)
    assert client.url == url
    assert client.inspect() == {'profile': '2025-11-25', 'transport': transport, 'state': 'NEW',
                                'session_controls': [], 'authorized_tools': [], 'requests': []}
    assert not hasattr(client, '_thread')


@pytest.mark.parametrize('value', [None, False, 0, 1.0, b'http://127.0.0.1:8765/mcp',
                                  Path('public-fixture'), [], {}])
def test_nonstring_endpoint_is_rejected_before_any_external_activity(value):
    with pytest.raises(TypeError):
        toolkit.mcp_client(url=value)


@pytest.mark.parametrize('url', [
    'https://127.0.0.1:8765/mcp',
    'http://localhost:8765/mcp',
    'http://127.0.0.2:8765/mcp',
    'http://[::1]:8765/mcp',
    'http://example.invalid:8765/mcp',
    'http://127.0.0.1/mcp',
    'http://127.0.0.1:0/mcp',
    'http://127.0.0.1:8765/',
    'http://127.0.0.1:8765/mcp/',
    'http://127.0.0.1:8765/MCP',
    'http://127.0.0.1:8765/mcp?selected=1',
    'http://127.0.0.1:8765/mcp#section',
    'http://caller@127.0.0.1:8765/mcp',
    'http://caller:placeholder@127.0.0.1:8765/mcp',
    'http://:placeholder@127.0.0.1:8765/mcp',
])
def test_forbidden_profile_forms_are_rejected_without_resolution(url):
    with pytest.raises(ValueError):
        toolkit.mcp_client(url=url)


@pytest.mark.parametrize('url', [
    'http://127.0.0.1:PUBLIC_INVALID_PORT/mcp',
    'http://127.0.0.1:65536/mcp',
    'http://127.0.0.1:-1/mcp',
    'http://[127.0.0.1:8765/mcp',
])
def test_malformed_authority_is_rejected_without_publishing_input(url):
    with pytest.raises(ValueError) as error:
        toolkit.mcp_client(url=url)
    rendered = ''.join(traceback.format_exception_only(error.type, error.value))
    assert url not in rendered and 'PUBLIC_INVALID_PORT' not in rendered
    assert error.value.__suppress_context__ is True

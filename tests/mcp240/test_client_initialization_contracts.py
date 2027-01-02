"""Final15 MCP initialization IDs; declarations only, no owner or socket."""
import hashlib
from pathlib import Path
import queue

import pytest

import agentic_systems as toolkit
from test_boundary_gaps import (
    test_optional_dependency_exact_version_or_missing_is_actionable as assert_optional_dependency,
)
from test_guard_semantic_boundaries import URL, bridge, deny_physical  # noqa: F401


SOURCE_SHA = '4c9a2beb645be996c4463a5923d7b804c6f3adca232357959ebc67a4856f769a'


@pytest.fixture(autouse=True)
def declaration_only(monkeypatch):
    assert hashlib.sha256(Path(bridge.__file__).read_bytes()).hexdigest() == SOURCE_SHA
    attempts = []

    def forbidden():
        attempts.append(True)
        raise AssertionError('Constructing a client must not create a transport')

    monkeypatch.setattr(bridge, '_physical_transport', forbidden)
    yield
    assert attempts == []


def test_public_default_and_private_constructor_default_preserve_declared_configuration():
    public = toolkit.mcp_client(url=URL)
    direct = bridge._Client(URL, 5)
    for client in (public, direct):
        assert client.url == URL and client.timeout_s == 5
        assert client.inspect() == {'profile': '2025-11-25', 'transport': 'json', 'state': 'NEW',
                                    'session_controls': [], 'authorized_tools': [], 'requests': []}
        assert not hasattr(client, '_thread')
    assert public._queue is not direct._queue


@pytest.mark.parametrize('timeout', [0.01, 5, 5.0])
@pytest.mark.parametrize('transport', ['json', 'streamable-http'])
def test_explicit_accepted_configuration_is_preserved_without_implicit_start(timeout, transport):
    client = toolkit.mcp_client(url=URL, timeout_s=timeout, transport=transport)
    assert client.timeout_s == timeout and type(client.timeout_s) is type(timeout)
    assert client.inspect()['transport'] == transport and client.inspect()['state'] == 'NEW'
    assert client.inspect()['requests'] == [] and not hasattr(client, '_thread')


@pytest.mark.parametrize('timeout', [True, False, 0, -1, float('inf'), float('nan'), '5'])
def test_rejected_timeout_declarations_never_create_transport(timeout):
    with pytest.raises(ValueError):
        toolkit.mcp_client(url=URL, timeout_s=timeout)


@pytest.mark.parametrize('transport', ['JSON', 'stdio', ''])
def test_unknown_or_wrong_case_transport_is_rejected_before_start(transport):
    with pytest.raises(ValueError):
        toolkit.mcp_client(url=URL, transport=transport)


def test_constructor_queue_accepts_exactly64_pending_entries_then_rejects65th():
    client = toolkit.mcp_client(url=URL)
    # Exercise bounded admission; no owner consumes or dispatches these objects.
    entries = [object() for _ in range(64)]
    try:
        for entry in entries:
            client._queue.put_nowait(entry)
        with pytest.raises(queue.Full):
            client._queue.put_nowait(object())
        assert [client._queue.get_nowait() for _ in entries] == entries
        with pytest.raises(queue.Empty):
            client._queue.get_nowait()
        assert client.inspect()['requests'] == [] and client.inspect()['state'] == 'NEW'
    finally:
        while not client._queue.empty():
            client._queue.get_nowait()


@pytest.mark.parametrize('missing', [False, True])
def test_existing_optional_dependency_control_restores_state_without_install_or_transport(monkeypatch, missing):
    # Reuse the existing test body, rather than clone version/import fault logic.
    assert_optional_dependency(monkeypatch, missing)

"""C2 byte boundaries, typed envelopes and retry configuration; no lifecycle."""
import asyncio
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

from test_guard_semantic_boundaries import bridge, deny_physical  # noqa: F401


SOURCE_SHA = '4c9a2beb645be996c4463a5923d7b804c6f3adca232357959ebc67a4856f769a'


@pytest.fixture(autouse=True)
def current_source_only():
    assert hashlib.sha256(Path(bridge.__file__).read_bytes()).hexdigest() == SOURCE_SHA


class Chunks(httpx.AsyncByteStream):
    def __init__(self, chunks):
        self.chunks = chunks
        self.consumed = 0

    async def __aiter__(self):
        for chunk in self.chunks:
            self.consumed += 1
            yield chunk


def test_default_physical_transport_explicitly_disables_retries_without_construction(monkeypatch):
    calls = []
    sentinel = object()

    def capture(**kwargs):
        calls.append(kwargs)
        return sentinel

    # Capture configuration only: do not create a real transport, pool or socket.
    monkeypatch.setattr(bridge, '_dependencies', lambda: (
        SimpleNamespace(AsyncHTTPTransport=capture), object()))
    assert bridge._physical_transport() is sentinel
    assert calls == [{'retries': 0}] and type(calls[0]['retries']) is int


@pytest.mark.parametrize('chunks', [[], [b'a'], [b'a', b'\x00\xff', b'bc']])
def test_body_returns_exact_ordered_bytes_without_separator(chunks):
    stream = Chunks(chunks)
    response = httpx.Response(200, stream=stream)
    assert asyncio.run(bridge._SessionTransport._body(response)) == b''.join(chunks)
    assert stream.consumed == len(chunks)


def test_body_accepts_exact_aggregate_limit_in_multiple_chunks():
    chunks = [b'a' * (bridge._LIMIT - 1), b'z']
    stream = Chunks(chunks)
    response = httpx.Response(200, stream=stream)
    result = asyncio.run(bridge._SessionTransport._body(response))
    assert result == b''.join(chunks) and len(result) == bridge._LIMIT
    assert stream.consumed == 2


def test_body_rejects_cumulative_overflow_at_second_chunk_without_reading_tail():
    stream = Chunks([b'a' * (bridge._LIMIT - 1), b'zz', b'unread-tail'])
    response = httpx.Response(200, stream=stream)
    with pytest.raises(bridge._ProtocolError):
        asyncio.run(bridge._SessionTransport._body(response))
    assert stream.consumed == 2


@pytest.mark.parametrize('identity,envelope', [
    (7, {'result': {'total_cents': 26460}}),
    ('7', {'result': None}),
    (7, {'error': {'code': -1, 'message': 'synthetic-denial'}}),
    ('7', {'error': None}),
])
def test_correlation_preserves_exact_typed_identity_and_single_result_or_error(identity, envelope):
    message = {'jsonrpc': '2.0', 'id': identity, **envelope}
    content = json.dumps(message, ensure_ascii=False).encode('utf-8')
    result = bridge._SessionTransport._correlated(content, identity)
    assert result == message and type(result['id']) is type(identity)


@pytest.mark.parametrize('wire,expected', [(8, 7), ('7', 7), (True, 1), (1.0, 1)])
def test_correlation_rejects_wrong_value_or_python_equal_wrong_type(wire, expected):
    content = json.dumps({'jsonrpc': '2.0', 'id': wire, 'result': {}}).encode()
    with pytest.raises(bridge._ProtocolError):
        bridge._SessionTransport._correlated(content, expected)


@pytest.mark.parametrize('extra', [
    {}, {'result': {}, 'error': None}, {'ERROR': None}, {'XXerrorXX': None},
])
def test_correlation_requires_case_sensitive_exclusive_result_error_presence(extra):
    content = json.dumps({'jsonrpc': '2.0', 'id': 7, **extra}).encode()
    with pytest.raises(bridge._ProtocolError):
        bridge._SessionTransport._correlated(content, 7)


@pytest.mark.parametrize('version', ['1.0', None])
def test_correlation_rejects_wrong_version_even_when_id_and_result_match(version):
    content = json.dumps({'jsonrpc': version, 'id': 7, 'result': {}}).encode()
    with pytest.raises(bridge._ProtocolError):
        bridge._SessionTransport._correlated(content, 7)

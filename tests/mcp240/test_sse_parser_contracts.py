"""Only _SessionTransport._sse; inert bytes and controlled response ownership."""
import asyncio
import json

import httpx
import pytest

from test_guard_semantic_boundaries import URL, bridge, deny_physical  # noqa: F401

TERMINAL = b'{"jsonrpc":"2.0","id":1,"result":{}}'


class Parts(httpx.AsyncByteStream):
    def __init__(self, parts):
        self.parts, self.reads, self.closed = parts, 0, 0

    async def __aiter__(self):
        for part in self.parts:
            self.reads += 1
            yield part

    async def aclose(self):
        self.closed += 1


def parse(parts, identity=1):
    stream = Parts(parts)
    response = httpx.Response(200, stream=stream)
    session = bridge._SessionTransport(URL, httpx.MockTransport(lambda req: pytest.fail('No dispatch')), 1)

    async def run():
        try:
            return await session._sse(response, identity)
        finally:
            await response.aclose()  # Caller owns cleanup; parser doesn't.

    return asyncio.run(run()), stream


def frame(content=TERMINAL):
    return b'data: ' + content + b'\n\n'


@pytest.mark.parametrize('parts', [
    [frame()], [frame()[:1], frame()[1:9], frame()[9:]],
    [b'\xef', b'\xbb', b'\xbf', frame()], [b'\xef\xbb\xbf' + frame()],
    [frame().replace(b'\n', b'\r\n')],
])
def test_fragmentation_leading_bom_crlf_default_event_and_exact_return(parts):
    (content, events), stream = parse(parts)
    assert content == TERMINAL and events == 1 and type(events) is int
    assert stream.closed == 1


@pytest.mark.parametrize('prefix', [b':\n\n', b'event: unused\n\n'])
def test_empty_priming_resets_default_event_and_counters(prefix):
    (content, events), stream = parse([prefix, frame()])
    assert content == TERMINAL and events == 2 and stream.closed == 1


def test_interior_bom_is_not_a_new_stream_start_after_three_byte_priming():
    with pytest.raises(bridge._ProtocolError):
        parse([b':\n\n', b'\xef\xbb\xbf' + frame()])


def test_multiline_data_join_is_exact_newline_not_normalized_json():
    parts = b'data: {"jsonrpc":"2.0",\ndata: "id":1,"result":{}}\n\n'
    (content, events), _ = parse([parts])
    assert content == b'{"jsonrpc":"2.0",\n"id":1,"result":{}}' and events == 1


@pytest.mark.parametrize('value,valid', [(b'!', True), (b'~', True), (b'x' * 128, True),
                                       (b'x' * 129, False), (b'\x7f', False), (b'\x1f', False)])
def test_event_id_byte_length_and_ascii_bounds(value, valid):
    parts = [b'id:' + value + b'\n' + frame()]
    if valid:
        assert parse(parts)[0] == (TERMINAL, 1)
    else:
        with pytest.raises(bridge._ProtocolError):
            parse(parts)


@pytest.mark.parametrize('parts', [[b'data:{"jsonrpc":"2.0",\r"id":1,"result":{}}\n\n'],
                                    [b'retry: 100\n' + frame()], [b'unknown: x\n' + frame()],
                                    [b'event: MESSAGE\n' + frame()], [b'data: not-json\n\n'],
                                    [b'data: []\n\n'], [frame() + b'trailing'],
                                    [frame()[:-1]], [b': no terminal\n\n'], []])
def test_framing_control_invalid_payload_trailing_and_eof_fail_closed(parts):
    with pytest.raises(bridge._ProtocolError):
        parse(parts)


@pytest.mark.parametrize('parts', [[b': \xff\n\n'], [b': \xc3\n\n']])
def test_invalid_utf8_is_a_decode_error_not_an_unknown_codec_handler(parts):
    with pytest.raises(UnicodeDecodeError):
        parse(parts)


@pytest.mark.parametrize('identity', [True, '1', 2])
def test_terminal_identity_type_and_value_are_exact(identity):
    with pytest.raises(bridge._ProtocolError):
        parse([frame()], identity=identity)


@pytest.mark.parametrize('method', ['notifications/message', 'notifications/progress'])
def test_allowed_notifications_are_skipped_not_returned_or_injected(method):
    notification = json.dumps({'jsonrpc': '2.0', 'method': method,
                                'params': {'data': 'SYNTHETIC_PRIVATE_NOTIFICATION'}}).encode()
    (content, events), _ = parse([frame(notification) + frame()])
    assert content == TERMINAL and events == 2 and b'SYNTHETIC_PRIVATE' not in content


@pytest.mark.parametrize('notification', [
    {'jsonrpc': '1.0', 'method': 'notifications/message'},
    {'jsonrpc': '2.0', 'id': 7, 'method': 'notifications/message'},
    {'jsonrpc': '2.0', 'method': 'server/tool'},
])
def test_server_request_bad_version_or_unapproved_notification_is_denied(notification):
    with pytest.raises(bridge._ProtocolError):
        parse([frame(json.dumps(notification).encode()) + frame()])


@pytest.mark.parametrize('count,valid', [(128, True), (129, False)])
def test_exact_event_count_bound_includes_priming_events(count, valid):
    parts = [b':\n\n' * (count - 1) + frame()]
    if valid:
        assert parse(parts)[0] == (TERMINAL, count)
    else:
        with pytest.raises(bridge._ProtocolError):
            parse(parts)


def exact_event(length):
    raw = b'data:' + TERMINAL
    return raw + b' ' * (length - len(raw) - 2) + b'\n\n'


@pytest.mark.parametrize('priming', [False, True])
def test_exact_event_byte_limit_is_accepted_after_counter_reset(priming):
    parts = ([b':\n\n'] if priming else []) + [exact_event(bridge._EVENT_LIMIT)]
    (content, count), _ = parse(parts)
    assert json.loads(content) == json.loads(TERMINAL) and count == (2 if priming else 1)


@pytest.mark.parametrize('parts', [[exact_event(bridge._EVENT_LIMIT + 1)],
                                    [b'data:' + TERMINAL + b' ' * 33000 + b'\ndata:' + b' ' * 33000 + b'\n\n']])
def test_event_budget_counts_all_lines_and_delimiters(parts):
    with pytest.raises(bridge._ProtocolError):
        parse(parts)


def test_aggregate_budget_accepts_exact_boundary():
    remaining = bridge._SSE_LIMIT - len(frame())
    chunks = []
    while remaining > 60000:
        chunks.append(b':' + b'x' * 59997 + b'\n\n')
        remaining -= 60000
    chunks += [b':' + b'x' * (remaining - 3) + b'\n\n', frame()]
    assert sum(map(len, chunks)) == bridge._SSE_LIMIT
    assert parse(chunks)[0] == (TERMINAL, len(chunks))


def test_aggregate_and_unterminated_budgets_stop_before_more_chunks():
    for chunks, expected_reads in [([b':' + b'x' * 59997 + b'\n\n'] * 18 + [frame()], 18),
                                   ([b':' + b'x' * 40000 + b'\n' + b'y' * 30000, b'unread'], 1)]:
        stream = Parts(chunks)
        response = httpx.Response(200, stream=stream)
        session = bridge._SessionTransport(URL, httpx.MockTransport(lambda r: pytest.fail('No wire')), 1)

        async def run():
            try:
                await session._sse(response, 1)
            finally:
                await response.aclose()

        with pytest.raises(bridge._ProtocolError):
            asyncio.run(run())
        assert stream.reads == expected_reads and stream.closed == 1

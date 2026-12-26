"""Real SDK through bounded physical Streamable HTTP, no socket/model needed."""

import asyncio
import json

import pytest
from pydantic import BaseModel

pytest.importorskip("mcp")
import httpx  # noqa: E402
from agentic_systems import _mcp as bridge  # noqa: E402
from agentic_systems import _mcp as streams  # noqa: E402
import agentic_systems as toolkit  # noqa: E402
from test_client import PROFILE, QuoteInput, QuoteOutput, URL  # noqa: E402


def result(identity=1, value=None):
    return {
        "jsonrpc": "2.0",
        "id": identity,
        "result": value
        or {
            "protocolVersion": PROFILE,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "fixture", "version": "1"},
        },
    }


def event(payload, *, prefix=b""):
    return prefix + b"event: message\ndata: " + json.dumps(payload).encode() + b"\n\n"


def test_session_ownership_and_once_only_delete_without_trace_identifier():
    seen = []

    async def physical(request):
        seen.append(request)
        if request.method == "DELETE":
            return httpx.Response(200)
        body = json.loads(request.content)
        if body["method"] == "initialize":
            assert "mcp-session-id" not in request.headers
            return httpx.Response(
                200,
                headers={
                    "content-type": "text/event-stream",
                    "mcp-session-id": "PRIVATE_SESSION",
                },
                content=event(result(body["id"]), prefix=b": comment\r\n\r\n"),
            )
        assert request.headers["mcp-session-id"] == "PRIVATE_SESSION"
        return httpx.Response(202)

    async def exercise():
        session = streams._SessionTransport(URL, httpx.MockTransport(physical), 0.5)
        guard = bridge._GuardTransport(URL, session)
        async with httpx.AsyncClient(transport=guard) as client:
            response = await client.post(
                URL, json={"jsonrpc": "2.0", "id": 1, "method": "initialize"}
            )
            assert (
                response.json()["id"] == 1 and "mcp-session-id" not in response.headers
            )
            await client.post(
                URL, json={"jsonrpc": "2.0", "method": "notifications/initialized"}
            )
        await session.aclose()
        assert len([r for r in seen if r.method == "DELETE"]) == 1
        assert session.controls == [
            {"method": "session/close", "status": 200, "completed": True}
        ]
        assert "PRIVATE_SESSION" not in repr(guard.records) + repr(
            session.controls
        ) + repr(session)
        assert guard.records[0]["wire_mime"] == "text/event-stream"

    asyncio.run(exercise())


@pytest.mark.parametrize(
    "wire",
    [
        event(result(999)),
        event({"jsonrpc": "2.0", "id": 1, "result": {}, "error": {}}),
        b"data: {bad}\n\n",
        b'data: {"jsonrpc":"2.0","id":1,"id":1,"result":{}}\n\n',
        event(
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "sampling/createMessage",
                "params": {},
            }
        ),
        event({"jsonrpc": "2.0", "method": "notifications/tools/list_changed"}),
        b"retry: 1\n\n" + event(result()),
        b"id: invalid\x00\n\n" + event(result()),
        b"event: endpoint\ndata: https://example.invalid\n\n",
        b"data: \xff\n\n",
        b"data: {}",
        event(result()) + event(result()),
    ],
)
def test_bad_stream_never_reaches_sdk_or_retries(wire):
    seen = []

    def physical(request):
        seen.append(request)
        return httpx.Response(
            200, headers={"content-type": "text/event-stream"}, content=wire
        )

    async def exercise():
        adapter = streams._SessionTransport(URL, httpx.MockTransport(physical), 0.2)
        async with httpx.AsyncClient(
            transport=bridge._GuardTransport(URL, adapter)
        ) as client:
            with pytest.raises(bridge._ProtocolError):
                await client.post(
                    URL, json={"jsonrpc": "2.0", "id": 1, "method": "initialize"}
                )
        assert len(seen) == 1

    asyncio.run(exercise())


@pytest.mark.parametrize(
    "kind",
    [
        "event",
        "count",
        "aggregate",
        "timeout",
        "redirect",
        "cookie",
        "encoding",
        "session-id",
    ],
)
def test_bounded_sse_and_headers_fail_closed(kind, monkeypatch):
    seen = []
    if kind == "event":
        monkeypatch.setattr(streams, "_EVENT_LIMIT", 8)
    if kind == "count":
        monkeypatch.setattr(streams, "_EVENT_COUNT", 1)
    if kind == "aggregate":
        monkeypatch.setattr(streams, "_SSE_LIMIT", 8)

    async def physical(request):
        seen.append(request)
        if kind == "timeout":
            await asyncio.sleep(0.2)
        headers = {"content-type": "text/event-stream"}
        if kind == "cookie":
            headers["set-cookie"] = "private=value"
        if kind == "encoding":
            headers["content-encoding"] = "gzip"
        if kind == "session-id":
            headers["mcp-session-id"] = "bad id"
        return httpx.Response(
            307 if kind == "redirect" else 200,
            headers=headers,
            content=b": first\n\n" + event(result()),
        )

    async def exercise():
        adapter = streams._SessionTransport(URL, httpx.MockTransport(physical), 0.03)
        async with httpx.AsyncClient(
            transport=bridge._GuardTransport(URL, adapter)
        ) as client:
            with pytest.raises(bridge._ProtocolError):
                await client.post(
                    URL, json={"jsonrpc": "2.0", "id": 1, "method": "initialize"}
                )
        assert len(seen) == 1

    asyncio.run(exercise())


def test_mixed_metadata_requires_explicit_output_contract_and_no_auto_permission(
    monkeypatch,
):
    seen = []
    descriptor = {
        "name": "quote",
        "inputSchema": QuoteInput.model_json_schema(),
        "outputSchema": QuoteOutput.model_json_schema(),
    }

    def physical(request):
        seen.append(request)
        if request.method == "DELETE":
            return httpx.Response(200)
        message = json.loads(request.content)
        method = message["method"]
        if method.startswith("notifications/"):
            return httpx.Response(202)
        if method == "initialize":
            value = None
        elif method == "tools/list":
            value = {
                "tools": [
                    descriptor,
                    {"name": "text-only", "inputSchema": {"type": "object"}},
                ]
            }
        else:
            assert method == "tools/call" and message["params"]["name"] == "quote"
            value = {
                "content": [],
                "structuredContent": {"total_cents": 26460},
                "isError": False,
            }
        return httpx.Response(
            200,
            headers={
                "content-type": "text/event-stream",
                **({"mcp-session-id": "owned"} if method == "initialize" else {}),
            },
            content=event(result(message["id"], value)),
        )

    monkeypatch.setattr(
        bridge, "_physical_transport", lambda: httpx.MockTransport(physical)
    )
    with toolkit.mcp_client(url=URL, transport="streamable-http") as client:
        assert (
            len(client.discover()) == 2 and client.inspect()["authorized_tools"] == []
        )
        with pytest.raises(ValueError, match="structured output"):
            client.tool("text-only", input_schema=QuoteInput, output_schema=QuoteOutput)
        operation = client.tool(
            "quote", input_schema=QuoteInput, output_schema=QuoteOutput
        )
        output = operation.run({"quantity": 6})
        assert (
            output.ok
            and output.data == {"total_cents": 26460}
            and output.check_invariants().ok
        )
        assert output.tool_events[0].meta["mcp"]["wire_mime"] == "text/event-stream"
    assert client.inspect()["session_controls"][0]["completed"]
    assert (
        len(
            [
                r
                for r in seen
                if r.method == "POST"
                and json.loads(r.content)["method"] == "tools/call"
            ]
        )
        == 1
    )


def test_transport_is_explicit_and_draft7_is_not_silently_coerced():
    with pytest.raises(ValueError):
        toolkit.mcp_client(url=URL, transport="auto")
    schema = {"type": "object", "$schema": "http://json-schema.org/draft-07/schema#"}
    with pytest.raises(ValueError):
        bridge._schema(schema)
    assert bridge._schema(schema, allow_draft7=True) == schema
    bridge._validate(schema, {})


class Empty(BaseModel):
    pass


def test_session_injection_rotation_replay_and_disallowed_tool_do_not_escape():
    seen = []

    def physical(request):
        seen.append(request)
        if request.method == "DELETE":
            return httpx.Response(404)
        message = json.loads(request.content)
        assert request.headers.get("mcp-session-id") == (
            None if message["method"] == "initialize" else "owner"
        )
        return httpx.Response(
            200,
            headers={
                "mcp-session-id": "owner"
                if message["method"] == "initialize"
                else "different"
            },
            json=result(message["id"]),
        )

    async def exercise():
        adapter = streams._SessionTransport(URL, httpx.MockTransport(physical), 0.2)
        guard = bridge._GuardTransport(URL, adapter)
        async with httpx.AsyncClient(transport=guard, follow_redirects=False) as client:
            init = {"jsonrpc": "2.0", "id": 1, "method": "initialize"}
            await client.post(URL, json=init)
            before = len(seen)
            for message, headers in [
                (init, {}),
                ({"jsonrpc": "2.0", "id": 2, "method": "initialize"}, {}),
                (
                    {
                        "jsonrpc": "2.0",
                        "id": 3,
                        "method": "tools/call",
                        "params": {"name": "unselected"},
                    },
                    {},
                ),
                (
                    {"jsonrpc": "2.0", "id": 4, "method": "initialize"},
                    {"mcp-session-id": "forged"},
                ),
            ]:
                with pytest.raises(bridge._ProtocolError):
                    await client.post(URL, json=message, headers=headers)
            assert len(seen) == before
            guard.list_allowed = True
            with pytest.raises(bridge._ProtocolError, match="rotation"):
                await client.post(
                    URL, json={"jsonrpc": "2.0", "id": 5, "method": "tools/list"}
                )
            assert len(seen) == before + 1
        assert adapter.controls == [
            {"method": "session/close", "status": 404, "completed": True}
        ]
        assert "owner" not in repr(guard.records) + repr(adapter.controls)

    asyncio.run(exercise())


@pytest.mark.parametrize("mode", ["redirect", "timeout"])
def test_session_cleanup_is_once_bounded_and_observable(mode):
    sent = []

    async def physical(request):
        sent.append(request.method)
        if request.method == "DELETE":
            if mode == "timeout":
                await asyncio.sleep(0.2)
            return httpx.Response(307)
        return httpx.Response(200, headers={"mcp-session-id": "own"}, json=result())

    async def exercise():
        adapter = streams._SessionTransport(URL, httpx.MockTransport(physical), 0.03)
        async with httpx.AsyncClient(
            transport=bridge._GuardTransport(URL, adapter)
        ) as client:
            await client.post(
                URL, json={"jsonrpc": "2.0", "id": 1, "method": "initialize"}
            )
        await adapter.aclose()
        assert sent == ["POST", "DELETE"]
        assert adapter.controls[0]["completed"] is False
        assert adapter.controls[0]["status"] == ("FAILED" if mode == "timeout" else 307)
        with pytest.raises(bridge._ProtocolError):
            await adapter.handle_async_request(httpx.Request("POST", URL, json={}))

    asyncio.run(exercise())


def test_fragmented_utf8_comments_and_notifications_keep_original_terminal_message():
    original = result()
    content = (
        b"\xef\xbb\xbf: snow \xe2\x98\x83\r\n\r\n"
        + event(
            {
                "jsonrpc": "2.0",
                "method": "notifications/message",
                "params": {"data": "PRIVATE_NOT_FOR_LOGS"},
            }
        )
        + event(original)
    )

    class Bytes(httpx.AsyncByteStream):
        async def __aiter__(self):
            for byte in content:
                yield bytes((byte,))

    async def exercise():
        adapter = streams._SessionTransport(
            URL,
            httpx.MockTransport(
                lambda request: httpx.Response(
                    200, headers={"content-type": "text/event-stream"}, stream=Bytes()
                )
            ),
            1,
        )
        async with httpx.AsyncClient(
            transport=bridge._GuardTransport(URL, adapter)
        ) as client:
            output = await client.post(
                URL, json={"jsonrpc": "2.0", "id": 1, "method": "initialize"}
            )
            assert output.json() == original
            assert "PRIVATE_NOT_FOR_LOGS" not in repr(output.extensions)

    asyncio.run(exercise())


@pytest.mark.parametrize("request_kind", ["foreign-route", "get", "spoof", "pre-init"])
def test_session_layer_also_confines_its_physical_destination(request_kind):
    seen = []

    async def exercise():
        adapter = streams._SessionTransport(
            URL, httpx.MockTransport(lambda request: seen.append(request)), 0.1
        )
        message = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize" if request_kind != "pre-init" else "tools/list",
        }
        request = httpx.Request(
            "GET" if request_kind == "get" else "POST",
            URL + "/other" if request_kind == "foreign-route" else URL,
            headers={"last-event-id": "forged"} if request_kind == "spoof" else {},
            json=message,
        )
        with pytest.raises(bridge._ProtocolError):
            await adapter.handle_async_request(request)
        assert seen == []
        await adapter.aclose()

    asyncio.run(exercise())


@pytest.mark.parametrize(
    "mode",
    [
        "notification-sse",
        "initialize-mime",
        "initialize-status",
        "protocol",
        "capability",
        "json-body-size",
        "unfinished-event",
    ],
)
def test_session_operation_boundaries_are_rejected_before_sdk_parsing(
    mode, monkeypatch
):
    sent = []
    if mode == "json-body-size":
        monkeypatch.setattr(bridge, "_LIMIT", 512)
    if mode == "unfinished-event":
        monkeypatch.setattr(bridge, "_EVENT_LIMIT", 16)

    def physical(request):
        message = json.loads(request.content)
        sent.append(message["method"])
        if mode == "notification-sse" and message["method"] != "initialize":
            return httpx.Response(
                200,
                headers={"content-type": "text/event-stream"},
                content=event(result()),
            )
        value = result(message["id"])
        if mode == "protocol":
            value["result"]["protocolVersion"] = "2025-06-18"
        if mode == "capability":
            value["result"]["capabilities"] = {}
        if mode == "json-body-size":
            value["result"]["padding"] = "x" * 600
        if mode == "unfinished-event":
            return httpx.Response(
                200,
                headers={"content-type": "text/event-stream"},
                content=b"data: " + b"x" * 32,
            )
        return httpx.Response(
            202 if mode == "initialize-status" else 200,
            headers={
                "content-type": "text/plain"
                if mode == "initialize-mime"
                else "application/json"
            },
            content=json.dumps(value).encode(),
        )

    async def exercise():
        adapter = streams._SessionTransport(URL, httpx.MockTransport(physical), 1)
        async with adapter:
            async with httpx.AsyncClient(
                transport=bridge._GuardTransport(URL, adapter)
            ) as client:
                initial = {"jsonrpc": "2.0", "id": 1, "method": "initialize"}
                if mode == "notification-sse":
                    await client.post(URL, json=initial)
                    message = {"jsonrpc": "2.0", "method": "notifications/initialized"}
                else:
                    message = initial
                with pytest.raises(bridge._ProtocolError):
                    await client.post(URL, json=message)
        assert len(sent) == (2 if mode == "notification-sse" else 1)

    asyncio.run(exercise())

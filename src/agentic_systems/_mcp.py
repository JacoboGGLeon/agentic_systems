"""Optional, explicit local MCP transport for native Tools (2025-11-25)."""
from __future__ import annotations

import asyncio
from concurrent.futures import Future, TimeoutError as FutureTimeout
from contextvars import ContextVar
from datetime import timedelta
import json
import math
import queue
import re
import threading
import time
from urllib.parse import urlsplit

from pydantic import BaseModel

from ._context import _active_execution
from ._tools import _Tool, tool

_LIMIT = 1024 * 1024
_PROFILE = "2025-11-25"
_receipt = ContextVar("mcp_invocation_receipt", default=None)


class _ProtocolError(RuntimeError):
    """Safe error category; never includes remote text or credentials."""


def _dependencies():
    try:
        import httpx
        import mcp
        from importlib.metadata import version
        if version("mcp") != "1.30.0":
            raise ImportError
        return httpx, mcp
    except ImportError:
        raise ImportError("MCP requires agentic-systems[mcp] with mcp==1.30.0") from None


def _json_bytes(value):
    def check(item, depth=0):
        if depth > 32:
            raise _ProtocolError("MCP JSON depth exceeded")
        if isinstance(item, dict):
            if any(not isinstance(k, str) for k in item):
                raise _ProtocolError("MCP JSON keys must be strings")
            for child in item.values():
                check(child, depth + 1)
        elif isinstance(item, list):
            for child in item:
                check(child, depth + 1)
        elif type(item) not in (str, int, float, bool, type(None)):
            raise _ProtocolError("MCP requires finite JSON")
    check(value)
    try:
        data = json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                          separators=(",", ":")).encode("utf-8")
    except (ValueError, TypeError, UnicodeError):
        raise _ProtocolError("MCP requires finite JSON") from None
    if len(data) > _LIMIT:
        raise _ProtocolError("MCP message limit exceeded")
    return data


def _decode(data):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise _ProtocolError("MCP duplicate JSON key")
            result[key] = value
        return result
    try:
        result = json.loads(data, object_pairs_hook=pairs)
        _json_bytes(result)
        return result
    except (ValueError, TypeError, RecursionError, UnicodeError):
        raise _ProtocolError("MCP malformed JSON") from None


def _endpoint(url):
    if not isinstance(url, str):
        raise TypeError("MCP url must be a string")
    try:
        parsed = urlsplit(url)
        port = parsed.port
    except ValueError:
        raise ValueError("MCP invalid local endpoint") from None
    if (parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or
            parsed.username is not None or parsed.password is not None or
            parsed.query or parsed.fragment or parsed.path != "/mcp" or
            not port):
        raise ValueError("MCP initial profile requires http://127.0.0.1:PORT/mcp")
    return url


def _name(name):
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", name):
        raise ValueError("MCP Tool name must be 1-64 letters, digits, dot, underscore or hyphen")
    return name


def _schema(schema):
    from jsonschema import Draft202012Validator
    _json_bytes(schema)
    if not isinstance(schema, dict) or schema.get("type") != "object":
        raise ValueError("MCP initial profile requires an object schema")
    if schema.get("$schema", "https://json-schema.org/draft/2020-12/schema") not in {
        "https://json-schema.org/draft/2020-12/schema", "http://json-schema.org/draft/2020-12/schema"
    }:
        raise ValueError("MCP requires JSON Schema 2020-12")
    def walk(item):
        if isinstance(item, dict):
            for key, value in item.items():
                if key in {"$dynamicRef", "$recursiveRef", "$id", "$vocabulary"}:
                    raise ValueError("MCP unsupported schema feature")
                if key == "$ref" and (not isinstance(value, str) or not value.startswith("#/")):
                    raise ValueError("MCP only supports local schema references")
                walk(value)
        elif isinstance(item, list):
            for value in item:
                walk(value)
    walk(schema)
    Draft202012Validator.check_schema(schema)
    return schema


def _validate(schema, value):
    from jsonschema import Draft202012Validator
    from referencing import Registry
    _json_bytes(value)
    try:
        Draft202012Validator(schema, registry=Registry()).validate(value)
    except Exception:
        raise _ProtocolError("MCP schema validation failed") from None


def _physical_transport():
    httpx, _ = _dependencies()
    return httpx.AsyncHTTPTransport(retries=0)


class _GuardTransport:
    """Physical send boundary, wrapped by HTTPX; no SDK globals patched."""

    def __init__(self, url, inner):
        self.url = _endpoint(url)
        self.inner = inner
        self.records = []
        self.seen = set()
        self.authorized = set()
        self.list_allowed = False

    async def __aenter__(self):
        await self.inner.__aenter__()
        return self

    async def __aexit__(self, *args):
        await self.aclose()

    async def aclose(self):
        await self.inner.aclose()

    async def handle_async_request(self, request):
        httpx, _ = _dependencies()
        row = {"id": None, "method": None, "tool": None, "status": "REJECTED"}
        if len(self.records) >= 4096:
            raise _ProtocolError("MCP request ledger limit exceeded")
        self.records.append(row)
        try:
            if str(request.url) != self.url or request.method != "POST":
                raise _ProtocolError("MCP destination or method denied")
            if any(h in request.headers for h in ("authorization", "proxy-authorization", "cookie",
                                                  "last-event-id", "mcp-session-id")):
                raise _ProtocolError("MCP credentials or stateful transport denied")
            body = await request.aread()
            if len(body) > _LIMIT:
                raise _ProtocolError("MCP message limit exceeded")
            message = _decode(body)
            if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
                raise _ProtocolError("MCP invalid request")
            method, identity = message.get("method"), message.get("id")
            row.update(id=identity, method=method)
            if method not in {"initialize", "notifications/initialized", "notifications/cancelled",
                              "tools/list", "tools/call"}:
                raise _ProtocolError("MCP operation denied")
            if "id" in message:
                if type(identity) not in (str, int) or (type(identity), identity) in self.seen:
                    raise _ProtocolError("MCP request replay or invalid ID")
                self.seen.add((type(identity), identity))
            elif method not in {"notifications/initialized", "notifications/cancelled"}:
                raise _ProtocolError("MCP request ID required")
            if method == "tools/list" and not self.list_allowed:
                raise _ProtocolError("MCP discovery outside explicit phase denied")
            if method == "tools/call":
                name = message.get("params", {}).get("name")
                row["tool"] = name
                if name not in self.authorized:
                    raise _ProtocolError("MCP Tool not authorized")
            row["status"] = "SENT"
            response = await self.inner.handle_async_request(request)
            try:
                row["status"] = response.status_code
                if 300 <= response.status_code < 400:
                    raise _ProtocolError("MCP redirect denied")
                if "mcp-session-id" in response.headers:
                    raise _ProtocolError("MCP stateful profile denied")
                if response.headers.get("content-encoding", "identity") != "identity":
                    raise _ProtocolError("MCP encoded response outside initial profile")
                chunks, size = [], 0
                async for chunk in response.aiter_bytes():
                    size += len(chunk)
                    if size > _LIMIT:
                        raise _ProtocolError("MCP response limit exceeded")
                    chunks.append(chunk)
                content = b"".join(chunks)
                if "id" in message and response.status_code == 200:
                    if response.headers.get("content-type", "").split(";")[0] != "application/json":
                        raise _ProtocolError("MCP requires JSON response; SSE not enabled")
                    decoded = _decode(content)
                    if (not isinstance(decoded, dict) or decoded.get("jsonrpc") != "2.0" or
                            type(decoded.get("id")) is not type(identity) or decoded.get("id") != identity or
                            (("result" in decoded) == ("error" in decoded))):
                        raise _ProtocolError("MCP invalid response correlation")
                    row["completed"] = True
                    # Reject malformed SDK results before its transport/parser can
                    # log a Pydantic error containing remote input values.
                    from mcp import types
                    models = {"initialize": types.InitializeResult,
                              "tools/list": types.ListToolsResult,
                              "tools/call": types.CallToolResult}
                    if "result" in decoded and method in models:
                        try:
                            models[method].model_validate(decoded["result"])
                        except Exception:
                            raise _ProtocolError("MCP malformed operation result") from None
                elif "id" not in message and (response.status_code != 202 or content):
                    raise _ProtocolError("MCP invalid notification response")
                elif "id" in message and response.status_code != 200:
                    raise _ProtocolError("MCP HTTP failure")
                return httpx.Response(response.status_code, headers=response.headers, content=content,
                                      request=request)
            finally:
                await response.aclose()
        except _ProtocolError:
            raise
        except Exception:
            row["status"] = "FAILED"
            raise _ProtocolError("MCP transport failure") from None


class _MCPTool(_Tool):
    """Private native Tool adapter; enrich the existing event, never duplicate it."""

    def _to_engine(self, *, context=None):
        engine = super()._to_engine(context=context)
        original = engine.run
        def run(input_payload=None, context=None):
            token = _receipt.set(None)
            try:
                output = original(input_payload, context)
                receipt = _receipt.get()
                if receipt is not None:
                    output.meta["mcp"] = receipt
                    for event in output.tool_events:
                        event.meta["mcp"] = receipt
                return output
            finally:
                _receipt.reset(token)
        engine.run = run
        return engine


class _Client:
    def __init__(self, url, timeout_s):
        self.url = _endpoint(url)
        if type(timeout_s) not in (int, float) or not math.isfinite(timeout_s) or timeout_s <= 0:
            raise ValueError("MCP timeout_s must be positive and finite")
        self.timeout_s = timeout_s
        self._queue = queue.Queue(maxsize=64)
        self._state = "NEW"
        self._lock = threading.Lock()
        self._inventory = {}
        self._bound = set()

    def __repr__(self):
        return f"MCPClient(profile={_PROFILE!r}, state={self._state!r})"

    def __enter__(self):
        _dependencies()
        with self._lock:
            if self._state != "NEW":
                raise RuntimeError("MCP client cannot be reopened")
            self._state = "OPENING"
        ready = Future()
        self._thread = threading.Thread(target=self._thread_main, args=(ready,), daemon=True)
        self._thread.start()
        try:
            ready.result(timeout=self.timeout_s + 2)
        except Exception:
            self._state = "CLOSED"
            raise _ProtocolError("MCP initialization failed") from None
        self._state = "OPEN"
        return self

    def __exit__(self, *args):
        with self._lock:
            if self._state != "OPEN":
                return
            self._state = "CLOSING"
        while True:
            try:
                queued = self._queue.get_nowait()
            except queue.Empty:
                break
            if queued is not None:
                queued[2].cancel()
        self._queue.put(None, timeout=self.timeout_s)
        self._loop.call_soon_threadsafe(self._wake.set)
        self._thread.join(timeout=self.timeout_s + 2)
        self._state = "CLOSED"
        if self._thread.is_alive():
            raise _ProtocolError("MCP client cleanup deadline exceeded")

    def _thread_main(self, ready):
        try:
            asyncio.run(self._owner(ready))
        except BaseException:
            if not ready.done():
                ready.set_exception(_ProtocolError("MCP initialization failed"))
            self._state = "CLOSED"
        finally:
            try:
                self._queue.put_nowait(None)
            except queue.Full:
                pass

    async def _owner(self, ready):
        import anyio
        self._loop = asyncio.get_running_loop()
        self._wake = asyncio.Event()
        httpx, _ = _dependencies()
        from mcp import ClientSession, types
        from mcp.client.streamable_http import streamable_http_client
        guard = _GuardTransport(self.url, _physical_transport())
        self._guard = guard
        async with httpx.AsyncClient(transport=guard, timeout=self.timeout_s, trust_env=False,
                                    follow_redirects=False, headers={"Accept-Encoding": "identity"}) as http:
            async with streamable_http_client(self.url, http_client=http) as (read, write, _):
                async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=self.timeout_s)) as session:
                    initialized = await session.initialize()
                    if initialized.protocolVersion != _PROFILE or initialized.capabilities.tools is None:
                        raise _ProtocolError("MCP protocol or capability mismatch")
                    ready.set_result(True)
                    while True:
                        try:
                            entry = self._queue.get_nowait()
                        except queue.Empty:
                            self._wake.clear()
                            try:
                                entry = self._queue.get_nowait()
                            except queue.Empty:
                                await self._wake.wait()
                                continue
                        if entry is None:
                            break
                        operation, arguments, future, deadline = entry
                        if future.cancelled():
                            continue
                        if self._state != "OPEN":
                            if not future.done():
                                future.set_result((_ProtocolError("MCP client is closing"), None))
                            continue
                        before = len(guard.records)
                        try:
                            remaining = deadline - time.perf_counter()
                            if remaining <= 0:
                                raise TimeoutError
                            with anyio.fail_after(remaining):
                                if operation == "discover":
                                    guard.list_allowed = True
                                    found, cursor, cursors = {}, None, set()
                                    for _ in range(8):
                                        page = await session.list_tools(cursor=cursor)
                                        for descriptor in page.tools:
                                            name = _name(descriptor.name)
                                            if name in found or len(found) >= 64:
                                                raise _ProtocolError("MCP duplicate or excessive Tool inventory")
                                            item = descriptor.model_dump(mode="json", exclude_none=True)
                                            _schema(item["inputSchema"])
                                            _schema(item.get("outputSchema"))
                                            found[name] = item
                                        cursor = page.nextCursor
                                        if cursor is None:
                                            break
                                        if cursor in cursors:
                                            raise _ProtocolError("MCP cyclic pagination")
                                        cursors.add(cursor)
                                    else:
                                        raise _ProtocolError("MCP pagination limit exceeded")
                                    result = found
                                else:
                                    result = await session.call_tool(arguments[0], arguments[1],
                                                                    read_timeout_seconds=timedelta(seconds=remaining))
                                    if result.isError:
                                        raise _ProtocolError("MCP remote Tool failed")
                                    if not isinstance(result.structuredContent, dict):
                                        raise _ProtocolError("MCP structured output required")
                                    result = result.structuredContent
                                    _json_bytes(result)
                            receipt = next((dict(r) for r in guard.records[before:] if r["method"] == "tools/call"), None)
                            if not future.done():
                                future.set_result((result, receipt))
                        except (Exception, asyncio.CancelledError):
                            receipt = next((dict(r) for r in guard.records[before:] if r["method"] == "tools/call"), None)
                            if receipt is not None and not receipt.get("completed", False):
                                try:
                                    with anyio.fail_after(0.2):
                                        await session.send_notification(types.ClientNotification(
                                            types.CancelledNotification(params=types.CancelledNotificationParams(
                                                requestId=receipt["id"], reason="Local call abandoned"))))
                                except Exception:
                                    pass
                            if not future.done():
                                future.set_result((_ProtocolError("MCP call failed or deadline exceeded"), receipt))
                        finally:
                            guard.list_allowed = False

    def _submit(self, operation, arguments):
        if self._state != "OPEN":
            raise _ProtocolError("MCP client is not open")
        timeout = self.timeout_s
        active = _active_execution.get()
        if active is not None and active.remaining_s is not None:
            timeout = min(timeout, active.remaining_s)
        if timeout <= 0:
            raise _ProtocolError("MCP shared deadline exceeded")
        future = Future()
        try:
            self._queue.put_nowait((operation, arguments, future, time.perf_counter() + timeout))
            self._loop.call_soon_threadsafe(self._wake.set)
            result, receipt = future.result(timeout=timeout + 0.5)
        except (queue.Full, FutureTimeout):
            future.cancel()
            raise _ProtocolError("MCP call queue or deadline exceeded") from None
        _receipt.set(receipt)
        if isinstance(result, Exception):
            raise result
        return result

    def discover(self):
        try:
            inventory = self._submit("discover", None)
        except Exception:
            if hasattr(self, "_guard"):
                self._guard.authorized.clear()
            raise
        for name in self._bound:
            if _json_bytes(inventory.get(name)) != _json_bytes(self._inventory.get(name)):
                self._guard.authorized.discard(name)
        self._inventory = inventory
        return json.loads(_json_bytes(list(inventory.values())))

    def tool(self, name, *, input_schema, output_schema):
        name = _name(name)
        if self._state != "OPEN":
            raise _ProtocolError("MCP client is not open")
        if name in self._bound:
            raise ValueError("MCP duplicate Tool binding")
        if name not in self._inventory:
            raise ValueError("MCP Tool missing; discover explicitly before binding")
        for schema in (input_schema, output_schema):
            if not isinstance(schema, type) or not issubclass(schema, BaseModel):
                raise TypeError("MCP binding requires explicit Pydantic schemas")
        descriptor = self._inventory[name]
        if (_json_bytes(_schema(input_schema.model_json_schema())) != _json_bytes(descriptor["inputSchema"]) or
                _json_bytes(_schema(output_schema.model_json_schema())) != _json_bytes(descriptor["outputSchema"])):
            raise ValueError("MCP schema mismatch")
        self._bound.add(name)
        self._guard.authorized.add(name)
        def execute(payload):
            return self._submit("call", (name, payload.model_dump(mode="json")))
        native = tool(execute, name=name, description=f"Explicitly authorized MCP Tool {name}",
                      input_schema=input_schema, output_schema=output_schema, metadata={"retryable": False})
        return _MCPTool(native.name, native.description, native._function, native._input_schema,
                        native._output_schema, native.metadata)

    def inspect(self):
        return {"profile": _PROFILE, "state": self._state,
                "authorized_tools": sorted(self._guard.authorized) if hasattr(self, "_guard") else [],
                "requests": [dict(r) for r in getattr(self, "_guard", ()).records] if hasattr(self, "_guard") else []}


class _Server:
    def __init__(self, name, tools):
        if not isinstance(name, str) or not name.strip():
            raise ValueError("MCP server name must be non-empty")
        items = tuple(tools)
        if not items or len(items) > 64 or any(not isinstance(t, _Tool) for t in items):
            raise ValueError("MCP server requires 1-64 native Tools")
        if len({_name(t.name) for t in items}) != len(items):
            raise ValueError("MCP duplicate Tool names")
        self.name = name
        self._tools = {t.name: t for t in items}
        for operation in items:
            for schema in (operation._input_schema, operation._output_schema):
                if schema is None:
                    raise ValueError("MCP exposed Tools require explicit input and output schemas")
                _schema(schema.model_json_schema())

    def _app(self, port):
        _dependencies()
        from contextlib import asynccontextmanager
        from mcp import types
        from mcp.server.lowlevel import Server
        from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
        from mcp.server.transport_security import TransportSecuritySettings
        from starlette.applications import Starlette
        from starlette.routing import Route
        sdk = Server(self.name)
        @sdk.list_tools()
        async def inventory():
            return [types.Tool(name=t.name, description=t.description,
                               inputSchema=t._input_schema.model_json_schema(),
                               outputSchema=t._output_schema.model_json_schema()) for t in self._tools.values()]
        @sdk.call_tool(validate_input=False)
        async def call(name, arguments):
            operation = self._tools.get(name)
            if operation is None:
                return types.CallToolResult(isError=True, content=[types.TextContent(type="text", text="Tool denied")])
            try:
                _validate(operation._input_schema.model_json_schema(), arguments)
            except _ProtocolError:
                return types.CallToolResult(isError=True, content=[types.TextContent(type="text", text="Invalid Tool input")])
            output = await operation.arun(arguments)
            if not output.ok:
                return types.CallToolResult(isError=True, content=[types.TextContent(type="text", text="Tool failed")])
            _validate(operation._output_schema.model_json_schema(), output.data)
            return types.CallToolResult(isError=False, content=[], structuredContent=output.data)
        manager = StreamableHTTPSessionManager(
            sdk, json_response=True, stateless=True, event_store=None, max_request_body_size=_LIMIT,
            security_settings=TransportSecuritySettings(enable_dns_rebinding_protection=True,
                allowed_hosts=[f"127.0.0.1:{port}"], allowed_origins=[f"http://127.0.0.1:{port}"]))
        @asynccontextmanager
        async def lifespan(app):
            async with manager.run():
                yield
        class Endpoint:
            async def __call__(self, scope, receive, send):
                await manager.handle_request(scope, receive, send)
        return Starlette(routes=[Route("/mcp", Endpoint(), methods=["POST"])], lifespan=lifespan)

    def run(self, *, host="127.0.0.1", port=8765):
        if host != "127.0.0.1" or type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("MCP initial server profile requires loopback and a valid port")
        _dependencies()
        import uvicorn
        uvicorn.run(self._app(port), host=host, port=port, access_log=False, log_level="warning")


def mcp_server(*, name, tools):
    """Declare an optional MCP server exposing only the selected native Tools."""
    return _Server(name, tools)


def mcp_client(*, url, timeout_s=5):
    """Declare a bounded local MCP client; connect only inside its context manager."""
    return _Client(url, timeout_s)

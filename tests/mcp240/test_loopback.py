"""Real loopback transport, synthetic Tools only, no model providers."""
import asyncio
import importlib.util
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time

import pytest

pytest.importorskip("mcp")
import httpx
import uvicorn
import agentic_systems as toolkit

spec = importlib.util.spec_from_file_location("mcp_tokyo", Path(__file__).parents[2] / "examples/mcp_tokyo/example.py")
tokyo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tokyo)


@pytest.fixture
def local_server():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    declaration = toolkit.mcp_server(name="tokyo", tools=(tokyo.quote, tokyo.check_budget),
                                    resources={"mcp://tokyo/menu": {"unit_cents": 4410, "currency": "MXN"}})
    server = uvicorn.Server(uvicorn.Config(declaration._app(port), host="127.0.0.1", port=port,
                                          access_log=False, log_level="critical"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 5
        while not server.started and thread.is_alive() and time.monotonic() < deadline:
            time.sleep(0.01)
        assert server.started
        yield f"http://127.0.0.1:{port}/mcp"
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        assert not thread.is_alive(), "Owned local server did not stop"


def test_tokyo_public_entry_point(local_server):
    result, receipt = tokyo.run(local_server)
    assert result.check_invariants().ok
    assert all(row["status"] in (200, 202) for row in receipt["requests"])
    assert len([r for r in receipt["requests"] if r["method"] == "tools/call"]) == 5
    assert all(r["method"] != "GET" for r in receipt["requests"])


def test_async_native_tool_and_closed_client(local_server):
    with toolkit.mcp_client(url=local_server) as client:
        assert client.inspect()["authorized_tools"] == []
        client.discover()
        operation = client.tool("quote", input_schema=tokyo.QuoteInput, output_schema=tokyo.QuoteOutput)
        async def invoke():
            return await asyncio.gather(*(operation.arun({"quantity": n}) for n in (1, 2, 3)))
        results = asyncio.run(invoke())
        assert [r.data["total_cents"] for r in results] == [4410, 8820, 13230]
        assert len({r.meta["mcp"]["id"] for r in results}) == 3
        before = len(client.inspect()["requests"])
        assert not operation.run({"quantity": True}).ok
        assert len(client.inspect()["requests"]) == before
    assert not operation.run({"quantity": 1}).ok
    assert not client._thread.is_alive()


def test_denied_discovery_and_server_headers(local_server):
    with toolkit.mcp_client(url=local_server) as client:
        with pytest.raises(ValueError):
            client.tool("quote", input_schema=tokyo.QuoteInput, output_schema=tokyo.QuoteOutput)
        client.discover()
        assert not any(r["method"] == "tools/call" for r in client.inspect()["requests"])
        with pytest.raises(ValueError):
            client.tool("missing", input_schema=tokyo.QuoteInput, output_schema=tokyo.QuoteOutput)
    with httpx.Client(trust_env=False) as http:
        reply = http.post(local_server, headers={"Origin": "http://invalid.test", "Accept": "application/json, text/event-stream"},
                          json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        assert reply.status_code == 403


def test_contracts_and_non_loopback_rejected():
    for url in ("https://provider.test/mcp", "http://localhost:8765/mcp", "http://127.0.0.1:8765/mcp?key=secret"):
        with pytest.raises(ValueError):
            toolkit.mcp_client(url=url)
    with pytest.raises(ValueError):
        toolkit.mcp_server(name="duplicates", tools=(tokyo.quote, tokyo.quote))
    if os.environ.get("AGENTIC_MCP_REQUIRE_MINIMAL") == "1":
        assert importlib.util.find_spec("agents") is None
        assert importlib.util.find_spec("strands") is None


def test_context_stays_local_and_native_contract_is_preserved(local_server):
    with toolkit.mcp_client(url=local_server) as client:
        client.discover()
        operation = client.tool("quote", input_schema=tokyo.QuoteInput, output_schema=tokyo.QuoteOutput)
        context = toolkit.Context({"private_rule": "LOCAL_ONLY_SYNTHETIC"}, sources=("local-policy",))
        result = operation.run({"quantity": 6}, context=context)
        assert result.ok and result.data == {"total_cents": 26460}
        assert result.meta["context"]["fingerprint"] == context.fingerprint
        assert result.tool_events[0].input == {"quantity": 6}
        assert "LOCAL_ONLY_SYNTHETIC" not in str(client.inspect())


def test_public_server_and_client_cli():
    """The documented two-process entry point, with cleanup only of our server."""
    root = Path(__file__).parents[2]
    script = root / "examples/mcp_tokyo/example.py"
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    options = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
    owned = subprocess.Popen([sys.executable, "-B", str(script), "server", "--port", str(port)],
                             cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **options)
    try:
        deadline = time.monotonic() + 20
        while True:
            assert owned.poll() is None, "Owned CLI server exited before readiness"
            with socket.socket() as connection:
                connection.settimeout(0.1)
                if connection.connect_ex(("127.0.0.1", port)) == 0:
                    break
            assert time.monotonic() < deadline, "Owned CLI server readiness deadline"
            time.sleep(0.02)
        completed = subprocess.run([sys.executable, "-B", str(script), "client", "--port", str(port)],
                                   cwd=root, capture_output=True, text=True, timeout=15, **options)
        assert completed.returncode == 0, completed.stderr
        assert "264.60 MXN" in completed.stdout and "300.00 MXN" in completed.stdout
        assert "observed 26460. PASS." in completed.stdout
    finally:
        if owned.poll() is None:
            owned.terminate()
        try:
            stdout, stderr = owned.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            owned.kill()
            stdout, stderr = owned.communicate(timeout=5)
        log = root / "evidence/m4-cli-server.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_bytes(stdout + stderr)
        assert owned.poll() is not None
        with socket.socket() as connection:
            connection.settimeout(0.1)
            assert connection.connect_ex(("127.0.0.1", port)) != 0

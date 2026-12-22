"""Exercise both client factories without importing a network client."""
import asyncio
from types import SimpleNamespace

import pytest
from pydantic import SecretStr

import agentic_systems as sdk
from agentic_systems._engine.providers import openai_runtime, vllm_runtime


@pytest.mark.parametrize("module,provider", [
    (openai_runtime, openai_runtime.OpenAIRuntimeProvider),
    (vllm_runtime, vllm_runtime.VLLMRuntimeProvider),
])
@pytest.mark.parametrize("asynchronous", [False, True])
def test_agent_connection_is_scoped_to_each_invocation(monkeypatch, module, provider, asynchronous):
    calls = []

    def client(**options):
        calls.append(options)
        return object()

    async def async_loop(*args, **kwargs):
        return None

    monkeypatch.setattr(module, "_openai_module", lambda: SimpleNamespace(
        OpenAI=client, AsyncOpenAI=client,
    ))
    monkeypatch.setattr(module, "_build_messages", lambda *_: [])
    monkeypatch.setattr(module, "_openai_tools", lambda *_: [])
    monkeypatch.setattr(module, "_run_chat_loop", lambda *args, **kwargs: None)
    monkeypatch.setattr(module, "_run_chat_loop_async", async_loop)
    if module is vllm_runtime:
        monkeypatch.setattr(module, "_as_vllm_result", lambda result: result)
    monkeypatch.setenv("VLLM_BASE_URL", "https://fallback.invalid/v1")
    monkeypatch.setenv("VLLM_API_KEY", "fallback-test")
    adapter = provider()
    for name in ("first", "second", None):
        config = SimpleNamespace(endpoint=f"https://{name}.invalid/v1", api_key=SecretStr(name)) if name else None
        actor = SimpleNamespace(runtime_config=config)
        if asynchronous:
            asyncio.run(adapter.arun(actor, "test", None))
        else:
            adapter.run(actor, "test", None)
    assert calls[:2] == [
        {"base_url": f"https://{name}.invalid/v1", "api_key": name}
        for name in ("first", "second")
    ]
    assert calls[2:] == ([{}] if module is openai_runtime else [
        {"base_url": "https://fallback.invalid/v1", "api_key": "fallback-test"}
    ])


@pytest.mark.parametrize("module,provider", [
    (openai_runtime, "openai-runtime"),
    (vllm_runtime, "vllm-runtime"),
])
def test_public_agent_forwards_connection_without_exposing_key(monkeypatch, module, provider):
    calls = []

    def stop_before_transport(**options):
        calls.append(options)
        raise RuntimeError("offline stop")

    clients = SimpleNamespace(OpenAI=stop_before_transport, AsyncOpenAI=stop_before_transport)
    monkeypatch.setattr(module, "_openai_module", lambda: clients)
    endpoint = "https://configured.invalid/v1"
    key = "synthetic-agent-only"
    runtime = sdk.runtime(provider=provider, model="offline", endpoint=endpoint,
                          api_key=key, max_retries=0)
    result = sdk.Agent("probe", runtime=runtime).run("test")
    assert not result.ok
    assert calls == [{"base_url": endpoint, "api_key": key}]
    assert key not in repr(result.evidence())

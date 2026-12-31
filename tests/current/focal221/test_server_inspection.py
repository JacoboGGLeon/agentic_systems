"""Inspect a declared server offline without launching a process."""

import json

import agentic_systems as toolkit


def test_inspection_replaces_engine_endpoint_and_detaches_public_configuration(
    monkeypatch,
):
    from agentic_systems._engine.serving import vllm

    monkeypatch.setattr(vllm.shutil, "which", lambda name: None)
    artifact = toolkit.model_artifact(
        "tokyo-weights",
        base_model="tokyo-base",
        tokenizer="tokyo-tokens",
        metadata={"labels": ["pricing"], "access_token": "synthetic-metadata"},
    )
    server = toolkit.model_server(
        artifact, served_model_name="quotes", port=9123, api_key="synthetic-key"
    )
    view = server.inspect()
    assert set(view) == {"backend", "installed", "command", "endpoint", "configuration"}
    assert view["installed"] is False
    assert view["endpoint"] == {
        "url": "http://127.0.0.1:9123/v1",
        "model": "quotes",
        "backend": "vllm",
        "api_key_configured": "[REDACTED]",
        "pid": None,
        "owned": False,
    }
    assert server.endpoint.api_key_configured is True
    assert view["command"] == list(server.command)
    assert "synthetic-" not in json.dumps(view)
    public = view["configuration"]["artifact"]
    assert (public["model"], public["base_model"], public["tokenizer"]) == (
        "tokyo-weights",
        "tokyo-base",
        "tokyo-tokens",
    )
    assert {"model_id", "base_model_id", "tokenizer_id"}.isdisjoint(public)
    assert public["metadata"]["access_token"] == "[REDACTED]"
    public["metadata"]["labels"].clear()
    view["endpoint"]["model"] = "edited"
    again = server.inspect()
    assert again["endpoint"]["model"] == "quotes"
    assert again["configuration"]["artifact"]["metadata"]["labels"] == ["pricing"]

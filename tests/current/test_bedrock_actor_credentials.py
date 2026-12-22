"""Inspect the final signed request without sending it to AWS."""
import io
import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor

from botocore.awsrequest import AWSResponse
from botocore.httpsession import URLLib3Session
import pytest

import agentic_systems as sdk


class _Body(io.BytesIO):
    def stream(self, *args, **kwargs):
        yield self.read()


def _agent(model, token, framework="native"):
    config = sdk.runtime(provider="bedrock-runtime", model=model, api_key=token,
                         region="us-east-2", max_tool_calls=0, max_retries=0)
    return sdk.Agent("probe", runtime=config, framework=sdk.framework(framework))


def _response(request):
    payload = {"output": {"message": {"role": "assistant", "content": [{"text": "7"}]}},
               "stopReason": "end_turn", "usage": {"inputTokens": 1, "outputTokens": 1, "totalTokens": 2},
               "metrics": {"latencyMs": 1}}
    return AWSResponse(request.url, 200, {"content-type": "application/json"},
                       _Body(json.dumps(payload).encode()))


@pytest.mark.parametrize("framework", ["native", "openai-agents", "strands"])
@pytest.mark.parametrize("ambient", [None, "synthetic-environment"])
def test_explicit_key_reaches_signed_transport(monkeypatch, framework, ambient):
    monkeypatch.delenv("AWS_EC2_METADATA_DISABLED", raising=False)
    monkeypatch.setenv("OPENAI_AGENTS_DISABLE_TRACING", "1")
    monkeypatch.setenv("AWS_ENDPOINT_URL_BEDROCK_RUNTIME", "https://wrong.invalid")
    monkeypatch.delenv("AWS_BEARER_TOKEN_BEDROCK", raising=False)
    if ambient:
        monkeypatch.setenv("AWS_BEARER_TOKEN_BEDROCK", ambient)
    seen = []

    def intercept(client, request):
        assert request.url.startswith("https://bedrock-runtime.us-east-2.amazonaws.com/")
        assert os.getenv("AWS_BEARER_TOKEN_BEDROCK") == ambient
        seen.append(request.headers["Authorization"])
        return _response(request)

    monkeypatch.setattr(URLLib3Session, "send", intercept)
    result = _agent("qwen-fixture", "synthetic-actor", framework).run("Return 7")
    assert result.ok, result.errors
    assert seen == [b"Bearer synthetic-actor"]
    assert "synthetic-" not in json.dumps(result.evidence())
    assert os.getenv("AWS_BEARER_TOKEN_BEDROCK") == ambient


def test_two_actors_and_environment_fallback_are_independent(monkeypatch):
    # The fallback actor uses boto3's default session. Keep its metadata
    # discovery offline even under mutmut, which runs pytest directly.
    monkeypatch.setenv("AWS_EC2_METADATA_DISABLED", "true")
    monkeypatch.setenv("AWS_BEARER_TOKEN_BEDROCK", "synthetic-ambient")
    actors = [_agent("qwen-first", "synthetic-first"), _agent("qwen-second", "synthetic-second"),
              _agent("qwen-ambient", None)]
    gate = threading.Barrier(len(actors))
    seen = {}

    def intercept(client, request):
        assert request.url.startswith("https://bedrock-runtime.us-east-2.amazonaws.com/model/")
        name = request.url.split("/model/")[1].split("/")[0]
        gate.wait(timeout=15)
        assert os.environ["AWS_BEARER_TOKEN_BEDROCK"] == "synthetic-ambient"
        seen[name] = request.headers["Authorization"]
        return _response(request)

    monkeypatch.setattr(URLLib3Session, "send", intercept)
    with ThreadPoolExecutor(max_workers=len(actors)) as pool:
        results = list(pool.map(lambda actor: actor.run("Return 7"), actors))
    assert all(result.ok for result in results), [result.errors for result in results]
    assert seen == {"qwen-" + name: ("Bearer synthetic-" + name).encode()
                    for name in ("first", "second", "ambient")}

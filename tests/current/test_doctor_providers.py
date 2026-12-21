"""Offline checks with synthetic credentials and transport doubles."""
import json
import os
import sys
from types import SimpleNamespace

import pytest

from agentic_systems import _doctor, _doctor_providers as dp
from agentic_systems.cli import main


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for keys in dp.FIELDS.values():
        for key in keys:
            monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(_doctor, "report", lambda: {
        "version": "test", "requirements_source": "metadata",
        "dependencies": {"example": {"required": True, "status": "ok"}}})


def test_local(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(dp, "_call", lambda *a: pytest.fail("unexpected network"))
    path = tmp_path / ".env"
    path.write_text("export OPENAI_API_KEY='hidden123' # note\nVLLM_API_KEY=hidden123\n"
                    "AWS_REGION=hidden123\nAWS_BEARER_TOKEN_BEDROCK=hidden123\nUNKNOWN=hidden123\n")
    main(["doctor", "--json"])
    captured = capsys.readouterr()
    assert "hidden123" not in str(captured)
    report = json.loads(captured.out)
    assert report["env_file_loaded"] and report["providers"]["openai"]["configured"]
    assert report["providers"]["bedrock"]["configured"]
    assert "UNKNOWN" not in report["configuration"] and not report["services_checked"]
    assert "OPENAI_API_KEY" not in os.environ
    monkeypatch.setenv("OPENAI_API_KEY", "")
    main(["doctor", "--text", "--provider", "openai", "--env-file", str(path)])
    captured = capsys.readouterr()
    assert "OPENAI_API_KEY: unset" in captured.out and "VLLM" not in captured.out
    assert "hidden123" not in str(captured)
    main(["doctor", "--check-connections"])
    assert not json.loads(capsys.readouterr().out)["env_file_loaded"]


def test_errors(tmp_path, capsys):
    (tmp_path / ".env").write_text('OPENAI_API_KEY="hidden123')
    for args in [[], ["--env-file", "absent"], ["--live"], ["--live", "--provider", "vllm"],
                 ["--live", "--check-connections"], ["--json", "--text"]]:
        with pytest.raises(SystemExit) as exc:
            main(["doctor", *args])
        assert exc.value.code == 2 and "hidden123" not in str(capsys.readouterr())


def test_inherited_token_never_goes_to_file_host(monkeypatch, tmp_path):
    monkeypatch.setenv("VLLM_API_KEY", "hidden123")
    path = tmp_path / "settings"
    path.write_text("VLLM_BASE_URL=https://example.invalid/v1")
    with pytest.raises(ValueError):
        dp._settings(path, True, dp.FIELDS["vllm"])


@pytest.mark.parametrize("name", ["openai", "vllm", "ollama", "bedrock"])
@pytest.mark.parametrize("live", [False, True])
def test_provider(monkeypatch, capsys, name, live):
    for key in dp.FIELDS[name]:
        monkeypatch.setenv(key, "hidden123")
    monkeypatch.setenv("AWS_REGION", "us-east-1")
    monkeypatch.setenv("VLLM_BASE_URL", "https://local/v1")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://localhost:11434")
    calls = []

    def request(url, token, body):
        calls.append(url)
        assert bool(body) == live
        assert token == ("" if name == "ollama" else "hidden123")
        assert url.endswith(("/converse", "/chat/completions") if live else ("/foundation-models", "/models"))
        return 200, json.dumps({"choices": [{"message": {"content": "hidden123"}}],
                                "output": {"message": {"content": ["hidden123"]}},
                                "data": [], "modelSummaries": []}).encode()

    monkeypatch.setattr(dp, "_request", request)
    main(["doctor", "--provider", name, "--live" if live else "--check-connections"])
    captured = capsys.readouterr()
    assert "hidden123" not in str(captured) and len(calls) == 1
    report = json.loads(captured.out)
    assert report["inference_executed"] == live
    assert report["services_checked"] and list(report["providers"]) == [name]
    row = report["providers"][name]
    assert row["reachable"] and row["authenticated"] is (True if name in ("openai", "bedrock") else None)


def test_bad_responses(monkeypatch, capsys):
    monkeypatch.setenv("OPENAI_API_KEY", "hidden123")
    monkeypatch.setenv("OPENAI_MODEL", "test")
    denied = RuntimeError("hidden123")
    denied.response = {"ResponseMetadata": {"HTTPStatusCode": 403}}
    for value, error in [((401, b"hidden123"), "http_401"), ((200, b'{"data":false}'), "invalid_response"),
                         (TimeoutError("hidden123"), "request_failed"), (denied, "http_403"),
                         ((200, b'{"choices":[{"message":{}}]}'), "invalid_response")]:
        def call(*args):
            if isinstance(value, Exception):
                raise value
            return value
        monkeypatch.setattr(dp, "_call", call)
        main(["doctor", "--provider", "openai", "--live" if "choices" in str(value) else "--check-connections"])
        captured = capsys.readouterr()
        assert "hidden123" not in str(captured)
        row = json.loads(captured.out)["providers"]["openai"]
        assert row["error"] == error and not row["verified"]


def test_iam(monkeypatch):
    calls = []
    client = SimpleNamespace(converse=lambda **kw: calls.append("live"),
                             list_foundation_models=lambda: calls.append("list"))
    session = SimpleNamespace(client=lambda *a, **kw: client)
    monkeypatch.setitem(sys.modules, "boto3", SimpleNamespace(Session=lambda **kw: session))
    monkeypatch.setitem(sys.modules, "botocore.config", SimpleNamespace(Config=lambda **kw: kw))
    env = dict.fromkeys(dp.FIELDS["bedrock"], "")
    env.update(AWS_PROFILE="profile", AWS_REGION="us-west-2", BEDROCK_MODEL_ID="test")
    assert dp._configured("bedrock", env)
    for live in (False, True):
        dp._call("bedrock", env, live)
    assert calls == ["list", "live"]
    with pytest.raises(ValueError):
        dp._call("bedrock", dict(env, AWS_REGION="invalid/host"), False)


def test_transport(monkeypatch):
    for url in ["https://user@host", "http://remote", "https://host/?secret", "file:///tmp"]:
        with pytest.raises(ValueError):
            dp._request(url, "hidden123", None)
    calls = []
    response = SimpleNamespace(status=200, read=lambda n: b"{}")
    conn = SimpleNamespace(request=lambda *a: calls.append(a), close=lambda: calls.append("close"),
                           getresponse=lambda: response)
    for protocol in ("HTTPConnection", "HTTPSConnection"):
        monkeypatch.setattr(dp.http.client, protocol, lambda *a, **kw: conn)
    dp._request("http://localhost/v1/models", "", None)
    dp._request("https://host/v1/chat/completions", "hidden123", {"test": True})
    assert calls[0][0] == "GET" and calls[2][0] == "POST"
    assert calls[2][3]["Authorization"] == "Bearer hidden123" and calls[-1] == "close"

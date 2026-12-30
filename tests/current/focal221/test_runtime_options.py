"""Exercise public runtime configuration without constructing provider clients."""

from unittest.mock import Mock

import agentic_systems as toolkit


def test_runtime_keeps_explicit_region_and_synthetic_key_private():
    marker = "synthetic-token"
    config = toolkit.runtime(
        provider="bedrock-runtime", region="us-east-2", api_key=marker
    )
    assert config.region == "us-east-2"
    assert config.model is config.endpoint is config.session is None
    assert config.api_key.get_secret_value() == marker
    assert "api_key" not in config.model_dump()
    assert marker not in config.model_dump_json() + repr(config.inspect())


def test_runtime_borrows_session_without_resolving_credentials():
    session = Mock(region_name="us-west-2")
    config = toolkit.runtime(provider="bedrock-runtime", session=session)
    assert config.session is session
    assert config.region == "us-west-2"
    assert config.inspect()["authentication_mode"] == "aws-session-iam"
    assert "session" not in config.model_dump()
    assert config.api_key is None
    assert not session.mock_calls


def test_runtime_preserves_nondefault_limits_and_local_endpoint():
    options = dict(
        provider="ollama-runtime",
        model="tokyo",
        endpoint="http://127.0.0.1:11434",
        timeout_s=2.5,
        max_retries=3,
        max_tool_calls=0,
        max_turns=4,
        max_tokens=128,
        backoff_s=0.125,
        max_concurrency=2,
    )
    config = toolkit.runtime(**options)
    assert config.model_dump(include=set(options)) == options

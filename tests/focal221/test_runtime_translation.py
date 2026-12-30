"""Check runtime translation without constructing any provider clients."""

from unittest.mock import Mock

import agentic_systems as toolkit


def test_endpoint_and_key_reach_only_the_selected_runtime():
    marker = "synthetic-key"
    runtime = toolkit.runtime(
        provider="openai-runtime",
        model="tokyo-small",
        endpoint="https://tokyo.invalid/v1",
        api_key=marker,
    )
    config = runtime._to_engine()
    local = toolkit.runtime(provider="python-runtime")._to_engine()
    assert (config.provider, config.model_id, config.endpoint) == (
        "openai-runtime",
        "tokyo-small",
        "https://tokyo.invalid/v1",
    )
    assert config.api_key.get_secret_value() == marker
    assert marker not in repr(config) + repr(runtime.inspect())
    assert config.session is config.region_name is None
    assert (local.provider, local.model_id) == ("python-runtime", "python-runtime")
    assert local.api_key is local.endpoint is local.session is None


def test_borrowed_session_preserves_identity_and_region_without_client_creation():
    session = Mock(region_name="us-east-2")
    config = toolkit.runtime(
        provider="bedrock-runtime", model="tokyo", session=session
    )._to_engine()
    assert config.session is session
    assert config.region_name == "us-east-2"
    assert config.api_key is config.endpoint is None
    session.client.assert_not_called()


def test_scheduler_preserves_explicit_limits_including_zero_tool_budget():
    limits = dict(
        timeout_s=2.5,
        max_concurrency=3,
        max_retries=2,
        backoff_s=0.25,
        max_turns=4,
        max_tool_calls=0,
    )
    scheduler = (
        toolkit.runtime(provider="python-runtime", **limits)._to_engine().scheduler
    )
    assert {field: getattr(scheduler, field) for field in limits} == limits

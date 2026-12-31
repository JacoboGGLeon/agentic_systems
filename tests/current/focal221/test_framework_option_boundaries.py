"""Protect toolkit ownership without constructing SDK clients or invoking models."""

from collections import UserDict
from types import SimpleNamespace

import pytest

import agentic_systems as toolkit


@pytest.mark.parametrize("field", ["agent_kwargs", "run_kwargs"])
@pytest.mark.parametrize(
    "container",
    ["model_settings", "model_kwargs", "generation_config", "run_config", "config"],
)
def test_nested_limits_apply_to_each_sdk_settings_channel(field, container):
    # An unset field and an unrelated first item must not mask a later override.
    settings = {
        "max_tokens": None,
        "extra": [{"temperature": 0}, UserDict({"max_retries": 0})],
    }
    with pytest.raises(
        ValueError,
        match="Nested SDK options cannot override toolkit-owned configuration",
    ):
        toolkit.framework("strands", **{field: {"tag": "Tokyo", container: settings}})


@pytest.mark.parametrize("adapter", ["strands", "openai-agents"])
def test_unowned_values_and_unset_limits_survive_translation(adapter):
    agent = {
        "model_settings": {
            "max_tokens": None,
            "temperature": 0,
            "extra": [{}, {"enabled": False}],
        }
    }
    run = {"run_config": SimpleNamespace(max_turns=None, custom=("Tokyo",))}
    selected = toolkit.framework(adapter, agent_kwargs=agent, run_kwargs=run)
    translated = selected._to_engine()
    assert translated.name == adapter
    assert translated.agent_kwargs == {
        "model_settings": {
            "max_tokens": None,
            "temperature": 0,
            "extra": [{}, {"enabled": False}],
        }
    }
    assert translated.run_kwargs["run_config"] is run["run_config"]
    assert vars(run["run_config"]) == {"max_turns": None, "custom": ("Tokyo",)}


@pytest.mark.parametrize(
    "field,reserved",
    [
        ("agent_kwargs", "instructions"),
        ("agent_kwargs", "system_prompt"),
        ("run_kwargs", "agent"),
        ("run_kwargs", "starting_agent"),
        ("run_kwargs", "prompt"),
    ],
)
def test_adapter_owned_options_are_scoped_to_their_phase(field, reserved):
    with pytest.raises(
        ValueError,
        match="Framework options cannot override toolkit-owned configuration",
    ):
        toolkit.framework("openai-agents", **{field: {reserved: "Tokyo"}})
    other = "run_kwargs" if field == "agent_kwargs" else "agent_kwargs"
    selected = toolkit.framework("openai-agents", **{other: {reserved: "Tokyo"}})
    assert getattr(selected._to_engine(), other) == {reserved: "Tokyo"}


def test_native_accepts_empty_options():
    assert toolkit.framework("native", agent_kwargs={}, run_kwargs={}).inspect() == {
        "name": "native",
        "agent_kwargs": {},
        "run_kwargs": {},
    }


def test_second_channel_cannot_replace_limits_even_with_valid_first_channel():
    with pytest.raises(
        ValueError,
        match="Nested SDK options cannot override toolkit-owned configuration",
    ):
        toolkit.framework(
            "openai-agents",
            agent_kwargs={"tag": "Tokyo"},
            run_kwargs={"config": SimpleNamespace(timeout_s=0, max_tokens=None)},
        )


@pytest.mark.parametrize(
    "key,value", [("timeout_s", 0), ("policy", False), ("limits", None)]
)
def test_direct_toolkit_field_is_reserved_even_if_falsy(key, value):
    with pytest.raises(
        ValueError,
        match="Framework options cannot override toolkit-owned configuration",
    ):
        toolkit.framework("strands", agent_kwargs={key: value})


def test_only_immediate_sdk_defaults_are_ignored():
    with pytest.raises(
        ValueError,
        match="Nested SDK options cannot override toolkit-owned configuration",
    ):
        toolkit.framework(
            "openai-agents",
            run_kwargs={
                "config": {"max_tokens": None, "overrides": {"max_tokens": None}}
            },
        )

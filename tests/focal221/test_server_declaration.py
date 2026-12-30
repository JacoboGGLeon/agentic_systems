"""Check declarations without starting a server or loading weights."""

import pytest

import agentic_systems as toolkit


@pytest.mark.parametrize("invalid", ["weights", None, {"model": "weights"}])
def test_server_requires_a_model_artifact(invalid):
    with pytest.raises(TypeError) as caught:
        toolkit.model_server(invalid)
    assert str(caught.value) == "Pass model_artifact(...)"


@pytest.mark.parametrize("profile", ["Fast", "fast ", "CUSTOM", ""])
def test_profile_is_an_exact_public_identifier(profile):
    with pytest.raises(ValueError, match="^Unknown exact server profile$"):
        toolkit.model_server(toolkit.model_artifact("weights"), profile=profile)


@pytest.mark.parametrize(
    "extra",
    [
        ("--dtype", "auto", "--port", "9000"),
        ("--dtype", "auto", "--host="),
        ("--dtype", "auto", "--enable-auto-tool-choice"),
        ("--dtype", "auto", 7),
    ],
)
def test_later_options_cannot_override_owned_configuration(extra):
    with pytest.raises(
        ValueError, match="^extra_args cannot override managed server parameters$"
    ):
        toolkit.model_server(toolkit.model_artifact("weights"), extra_args=extra)


@pytest.mark.parametrize(
    ("profile", "expected"),
    [
        ("fast", (0.40, 2048, 4)),
        ("medium", (0.55, 4096, 4)),
        ("power", (0.90, 32768, 1)),
        ("custom", (0.40, 2048, 4)),
    ],
)
def test_profile_limits_reach_configuration_and_command(profile, expected, monkeypatch):
    from agentic_systems._engine.serving import vllm

    monkeypatch.setattr(vllm.shutil, "which", lambda name: None)
    server = toolkit.model_server(toolkit.model_artifact("weights"), profile=profile)
    config = server.inspect()["configuration"]
    assert config["profile"] == profile
    command = server.command
    for field, value in zip(
        ("gpu_memory_utilization", "max_model_len", "max_num_seqs"),
        expected,
        strict=True,
    ):
        assert config[field] == value
        flag = "--" + field.replace("_", "-")
        assert command.count(flag) == 1 and command[command.index(flag) + 1] == str(
            value
        )


def test_custom_command_preserves_options_and_redacts_key(monkeypatch):
    from agentic_systems._engine.serving import vllm

    monkeypatch.setattr(vllm.shutil, "which", lambda name: None)
    extra = ("--dtype", "auto", "--metadata=region=tokyo")
    server = toolkit.model_server(
        toolkit.model_artifact("weights"),
        profile="custom",
        served_model_name="tokyo",
        port=9123,
        binary="fixture-server",
        api_key="synthetic-token",
        reasoning_parser="fixture-parser",
        enable_auto_tool_choice=False,
        tool_call_parser=None,
        extra_args=extra,
        log_path="synthetic.log",
        startup_timeout_s=35,
        max_num_seqs=2,
        gpu_memory_utilization=0.6,
        max_model_len=3072,
    )
    view = server.inspect()
    assert "synthetic-token" not in str(view)
    assert (
        server.endpoint.model == "tokyo"
        and server.endpoint.url == "http://127.0.0.1:9123/v1"
    )
    command = server.command
    assert (
        command[:3] == ("fixture-server", "serve", "weights")
        and command[-len(extra) :] == extra
    )
    assert (
        "--enable-auto-tool-choice" not in command
        and "--tool-call-parser" not in command
    )
    assert command[command.index("--api-key") + 1] == "[REDACTED]"
    assert command[command.index("--reasoning-parser") + 1] == "fixture-parser"
    assert view["command"] == list(command)
    assert view["configuration"]["startup_timeout_s"] == 35
    assert view["configuration"]["log_path"] == "synthetic.log"


def test_default_declaration_preserves_local_identity_and_tool_choice(monkeypatch):
    from agentic_systems._engine.serving import vllm

    monkeypatch.setattr(vllm.shutil, "which", lambda name: None)
    server = toolkit.model_server(toolkit.model_artifact("weights"))
    view = server.inspect()
    assert server.endpoint.url == "http://127.0.0.1:8000/v1"
    assert server.endpoint.model == "weights"
    assert view["configuration"]["profile"] == "fast"
    assert view["configuration"]["startup_timeout_s"] == 600.0
    assert view["configuration"]["log_path"] == "vllm-server.log"
    command = server.command
    assert command[0] == "vllm"
    assert "--enable-auto-tool-choice" in command
    assert command[command.index("--tool-call-parser") + 1] == "hermes"
    assert "--reasoning-parser" not in command

"""Deterministic actor boundary. No provider client is constructed."""

from dataclasses import replace
from types import SimpleNamespace
import pytest
import agentic_systems as toolkit
from agentic_systems._contracts import _invoke_actor_with_connection
from agentic_systems._engine import factories
from agentic_systems._results import _Event


@pytest.fixture
def invoke(monkeypatch):
    def call(result, *, provider="openai-runtime", framework="native", structured=True):
        calls = []
        configs = []

        def factory(**kwargs):
            configs.append(kwargs)

            def run(value):
                calls.append(value)
                return result

            return SimpleNamespace(run=run)

        monkeypatch.setattr(factories, "agent", factory)
        owner = SimpleNamespace(
            name="Tokyo",
            instructions="Quote.",
            skills=tuple(toolkit.skill(name=n) for n in ("pricing", "budget")),
        )
        runtime = toolkit.runtime(provider=provider, model="fixture", max_tokens=None)
        selected = toolkit.framework(framework)
        contract = {"output_schema": {"type": "object"}} if structured else {}
        answer = _invoke_actor_with_connection(
            owner, runtime, selected, contract, {}, {"quantity": 6}
        )
        assert calls == [{"quantity": 6}]
        (config,) = configs
        assert config["framework"] == selected._to_engine()
        assert config["runtime"].provider == provider
        assert config["runtime"].scheduler.max_turns == runtime.max_turns
        assert [skill.name for skill in config["skills"]] == ["pricing", "budget"]
        assert "max_tokens" not in config["policy"]
        assert answer.usage == {
            "inference_requests": 0,
            "tool_calls": len(result.tool_events),
        }
        return answer

    return call


def envelope(text, **fields):
    return toolkit.RunResult(text=text, data={"final_output": text}, **fields)


def test_complete_model_object_preserves_transport_evidence(invoke):
    text = ' {"total":26460,"paid":false,"lines":[6,null]} '
    result = envelope(text, raw_responses=({"id": "tokyo"},))
    answer = invoke(result)
    assert answer.ok and answer.data == {
        "total": 26460,
        "paid": False,
        "lines": [6, None],
    }
    assert answer.text == text and answer.raw_responses == ({"id": "tokyo"},)
    assert result.data == {"final_output": text}


@pytest.mark.parametrize(
    "text", ['{"total":6} trailing', "[]", "null", '"receipt"', "1", '{"total":']
)
@pytest.mark.parametrize(
    "existing", [(), ({"code": "prior", "message": "Earlier failure"},)]
)
def test_invalid_document_retains_original_and_appends_error(invoke, text, existing):
    result = envelope(text, errors=existing, raw_responses=({"id": "receipt"},))
    answer = invoke(result)
    assert answer.ok is False
    assert answer.errors[:-1] == existing
    issue = answer.errors[-1]
    assert (
        set(issue) == {"code", "message"}
        and issue["code"] == "invalid_structured_output"
    )
    expected = "Structured model output must be a JSON object"
    if text in ("[]", "null", '"receipt"', "1"):
        assert issue["message"] == expected
    else:
        assert isinstance(issue["message"], str) and issue["message"].strip()
    assert answer.data == {"final_output": text}
    assert answer.raw_responses == ({"id": "receipt"},) and answer.text == text
    assert result.errors == existing


@pytest.mark.parametrize(
    "options",
    [
        {"provider": "python-runtime"},
        {"framework": "strands"},
        {"framework": "openai-agents"},
        {"structured": False},
    ],
)
def test_only_schema_bound_native_model_decodes_transport(invoke, options):
    result = envelope('{"total":26460}')
    assert invoke(result, **options) == replace(
        result, usage={"inference_requests": 0, "tool_calls": len(result.tool_events)}
    )


@pytest.mark.parametrize(
    "data", [{"final_output": "different"}, {"final_output": "{}", "total": 26460}, {}]
)
def test_business_fields_are_not_transport(invoke, data):
    result = toolkit.RunResult(text="{}", data=data)
    assert invoke(result) == replace(
        result, usage={"inference_requests": 0, "tool_calls": len(result.tool_events)}
    )


@pytest.mark.parametrize(
    "payload", [{"data": 6}, {"data": [{"total": 26460}]}, {"total": 26460}]
)
def test_python_requires_recorded_object_for_projection(invoke, payload):
    event = _Event("id", "quote", output=payload)
    result = toolkit.RunResult(data={"receipt": 1}, tool_events=(event,))
    assert invoke(result, provider="python-runtime") == replace(
        result, usage={"inference_requests": 0, "tool_calls": len(result.tool_events)}
    )


def test_model_tool_event_does_not_replace_final_answer(invoke):
    event = _Event("id", "quote", output={"data": {"subtotal": 26460}})
    result = toolkit.RunResult(data={"total": 30000}, tool_events=(event,))
    assert invoke(result) == replace(
        result, usage={"inference_requests": 0, "tool_calls": len(result.tool_events)}
    )

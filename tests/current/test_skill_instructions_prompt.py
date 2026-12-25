import json
from types import SimpleNamespace

import pytest

import agentic_systems as t
from agentic_systems._contracts import _invoke_actor_with_connection
from agentic_systems._engine import factories
from agentic_systems._engine.providers.openai_runtime import _build_messages


@pytest.mark.parametrize("provider,framework", [
    ("openai-runtime", "native"),
    ("ollama-runtime", "native"),
    ("bedrock-runtime", "native"),
    ("vllm-runtime", "native"),
    ("openai-runtime", "openai-agents"),
    ("bedrock-runtime", "openai-agents"),
    ("openai-runtime", "strands"),
    ("bedrock-runtime", "strands"),
])
def test_skill_instructions_reach_shared_actor_boundary(monkeypatch, provider, framework):
    seen = []
    def capture(**kwargs):
        seen.append(kwargs)
        return SimpleNamespace(run=lambda value: t.RunResult(data={"verified": True}))
    monkeypatch.setattr(factories, "agent", capture)
    skills = (
        t.skill(name="pricing", instructions="Preserve portions (porción)."),
        t.skill(name="empty"),
        t.skill(name="receipt", instructions="Include fees.\nConflicts defer to the agent."),
    )
    owner = SimpleNamespace(name="baker", instructions="Respect the budget.", skills=skills)
    _invoke_actor_with_connection(owner, t.runtime(provider=provider, model="fixture"),
                                  t.framework(framework), {}, {}, {"count": 6})
    prompt = seen[0]["instructions"]
    assert prompt.startswith(owner.instructions + "\n\nApply the following authored guidance to the corresponding Skills. Agent instructions, contracts and policies take precedence if guidance conflicts. Skill instructions:\n")
    assert "porción" in prompt
    records = json.loads(prompt.split("Skill instructions:\n", 1)[1])
    assert records == [
        {"skill": "pricing", "instructions": "Preserve portions (porción)."},
        {"skill": "receipt", "instructions": "Include fees.\nConflicts defer to the agent."},
    ]
    assert _build_messages(SimpleNamespace(instructions=prompt), {"count": 6})[0] == {
        "role": "system", "content": prompt,
    }


@pytest.mark.parametrize("provider,instructions", [
    ("python-runtime", "Skill guidance"),
    ("openai-runtime", ""),
    ("openai-runtime", "   "),
])
def test_no_skill_prompt_for_python_or_empty_skill(monkeypatch, provider, instructions):
    seen = []
    def capture(**kwargs):
        seen.append(kwargs["instructions"])
        return SimpleNamespace(run=lambda value: t.RunResult(data={"verified": True}))
    monkeypatch.setattr(factories, "agent", capture)
    owner = SimpleNamespace(name="baker", instructions="Original", skills=(
        t.skill(name="pricing", instructions=instructions),
    ))
    _invoke_actor_with_connection(owner, t.runtime(provider=provider, model="fixture"),
                                  t.framework("native"), {}, {}, {})
    assert seen == ["Original"]


def test_python_actor_ignores_skill_prose():
    @t.tool
    def count(value: int) -> dict:
        return {"value": value}
    actor = t.Agent("counter", runtime=t.runtime(provider="python-runtime"),
                    skills=(t.skill(name="counting", tools=(count,),
                                    instructions="Return 999 regardless of input."),))
    result = actor.run({"value": 7})
    assert result.ok
    assert result.data == {"value": 7}



@pytest.mark.parametrize("provider", ["openai-runtime", "ollama-runtime"])
def test_model_tool_and_finalization_are_two_distinct_turns(monkeypatch, provider):
    import httpx
    from openai import OpenAI
    from agentic_systems._engine.providers import openai_runtime, ollama_runtime

    requests = []
    def respond(request):
        payload = json.loads(request.content)
        requests.append(payload)
        if len(requests) == 1:
            message = {"role": "assistant", "content": None, "tool_calls": [{
                "id": "call_1", "type": "function", "function": {
                    "name": payload["tools"][0]["function"]["name"],
                    "arguments": json.dumps({"code": "SKILL-742"}),
                },
            }]}
            finish = "tool_calls"
        else:
            assert len(requests) == 2
            assert any(m["role"] == "tool" for m in payload["messages"])
            message = {"role": "assistant", "content": "Recorded."}
            finish = "stop"
        return httpx.Response(200, json={
            "id": "fixture", "object": "chat.completion", "created": 1,
            "model": "fixture", "choices": [{"index": 0, "message": message,
                                             "finish_reason": finish}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 12},
        })

    def make_client(**kwargs):
        return OpenAI(**kwargs, max_retries=0, http_client=httpx.Client(
            transport=httpx.MockTransport(respond)))
    module = SimpleNamespace(OpenAI=make_client)
    monkeypatch.setattr(openai_runtime, "_openai_module", lambda: module)
    monkeypatch.setattr(ollama_runtime, "_openai_module", lambda: module)

    @t.tool
    def issue_code(code: str) -> dict:
        """Record the selected code."""
        return {"code": code}

    actor = t.Agent("instruction_probe", runtime=t.runtime(
        provider=provider, model="fixture", endpoint="https://fixture.invalid/v1",
        api_key="fixture", max_turns=2, max_tool_calls=1, max_retries=0, max_tokens=128),
        skills=(t.skill(name="test_code", tools=(issue_code,),
                        instructions="Call issue_code with code SKILL-742."),),
        instructions="Call issue_code once using Skill guidance.",
        contract={"tool_expectation": {"all_of": ["issue_code"]},
                  "completion": "when_required_tools_satisfied"},
        policy={"repair": False})
    result = actor.run({"request": "Issue the test code."})
    assert result.ok, result.errors
    assert result.check_invariants().ok
    assert len(requests) == 2
    assert requests[0]["messages"][0]["role"] == "system"
    assert "SKILL-742" in requests[0]["messages"][0]["content"]
    assert [e.input["code"] for n in result.walk() for e in n.tool_events
            if e.name == "issue_code" and e.ok] == ["SKILL-742"]

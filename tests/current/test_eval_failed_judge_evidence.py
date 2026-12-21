"""A failed judge parser must retain the successful actor response underneath it."""

import asyncio
from dataclasses import replace
import json

import pydantic
import pytest

import agentic_systems as toolkit
from agentic_systems import _grammar


INVALID_RESPONSE = '```json\n{"criteria":{"correct":0},"findings":[],"rationale":"fixture"}\n```'


class State(pydantic.BaseModel):
    value: int = 0


class Request(pydantic.BaseModel):
    input: dict
    expected: dict
    result: dict
    rubric: dict
    criteria: dict = pydantic.Field(default_factory=dict)
    findings: list = pydantic.Field(default_factory=list)
    rationale: str = ""


class Verdict(pydantic.BaseModel):
    criteria: dict
    findings: list
    rationale: str


def make_evaluation(monkeypatch, response=INVALID_RESPONSE):
    calls = []

    def simulated_actor(*args):
        calls.append(response)
        return toolkit.RunResult(
            text=response, engine="bedrock-runtime", model="offline-fixture",
            raw_responses=({"response_text": response, "stopReason": "end_turn"},),
            usage={"inference_requests": 1},
        )

    # Replace the actor boundary, before any provider/client construction or network.
    monkeypatch.setattr(_grammar, "_invoke_actor", simulated_actor)
    actor = toolkit.Agent(
        "simulated-model", runtime=toolkit.runtime(
            provider="bedrock-runtime", model="offline-fixture", region="us-east-1"),
        framework=toolkit.framework("native"),
    )

    def parse(request: Request):
        answer = actor.run({"result": request.result})
        return json.loads(answer.text)

    graph = toolkit.Graph(Request, output_schema=Verdict)
    graph.add_node("strict-parser", parse)
    graph.add_edge(toolkit.START, "strict-parser")
    graph.add_edge("strict-parser", toolkit.END)
    judge = toolkit.Agent("judge-with-parser", graph=graph)
    target_graph = toolkit.Graph(State)
    target_graph.add_node("target", lambda state: {"value": state.value * 2})
    target_graph.add_edge(toolkit.START, "target")
    target_graph.add_edge("target", toolkit.END)
    target = toolkit.Agent("target", graph=target_graph)
    evaluation = toolkit.Eval(
        "isolated-eval", unit=target,
        cases=({"input": {"value": 3}, "expected": {"ok": True}},),
        judge=judge, rubric={"criteria": ["correct"], "threshold": 0.8},
    )
    return evaluation, calls


@toolkit.tool
def increment(value: int) -> dict:
    return {"value": value + 1}


@pytest.mark.parametrize("response,error_code", [
    (INVALID_RESPONSE, "JSONDecodeError"),
    ('{"criteria":{"other":1},"findings":[],"rationale":"fixture"}', "ValueError"),
    ('{"criteria":{"correct":1},"findings":[],"rationale":"fixture"}', None),
])
def test_tool_judgment_preserves_target_response_checks_and_usage(monkeypatch, response, error_code):
    evaluation, calls = make_evaluation(monkeypatch, response)
    evaluation = replace(evaluation, unit=increment,
                         rubric={**evaluation.rubric, "certification_tool": "increment"})
    report = evaluation.compile().run()
    row, = report.data["cases"]
    assert row["checks"] == [{"ok": True, "path": "ok"}]
    actual, = [n for n in report.walk() if n.execution_id == row["execution_id"]]
    assert actual.data == {"value": 4} and actual.tool_events[0].ok
    assert calls == [response]
    assert any(n.raw_responses and n.text == response for n in report.walk())
    assert report.usage["inference_requests"] == report.usage["tool_calls"] == 1
    if error_code is None:
        assert report.ok and row["judge"]["certification_recorded"]
        assert row["judge"]["raw"] == json.loads(response)
    else:
        assert not report.ok and not row["ok"] and row["judge"] is None
        assert any(error["code"] == error_code for error in report.errors)
    assert report.check_invariants().ok
    assert toolkit.RunResult(**report.evidence()).evidence() == report.evidence()


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("compiled", [False, True])
def test_failed_parser_retains_actor_response_and_original_error(monkeypatch, asynchronous, compiled):
    evaluation, calls = make_evaluation(monkeypatch)
    owner = evaluation.compile() if compiled else evaluation
    result = asyncio.run(owner.arun()) if asynchronous else owner.run()

    assert calls == [INVALID_RESPONSE]
    assert not result.ok
    responses = [node for node in result.walk()
                 if node.engine == "bedrock-runtime" and node.text == INVALID_RESPONSE]
    assert responses, "Eval discarded the successful actor response after the judge parser failed"
    parser = next(node for node in result.walk() if node.meta.get("name") == "strict-parser")
    assert any(error["code"] == "JSONDecodeError" for error in parser.errors)
    assert any(node.raw_responses for node in responses)
    assert result.check_invariants().ok
    ids = [node.execution_id for node in result.walk()]
    assert len(ids) == len(set(ids)), "Retained calls must not be duplicated"
    assert toolkit.RunResult(**result.to_dict()).evidence() == result.evidence()
    assert result.usage["inference_requests"] == 1


@pytest.mark.parametrize("score,accepted", [(1, True), (0, False)])
def test_valid_judge_outcome_retains_single_actor_call(monkeypatch, score, accepted):
    response = json.dumps({"criteria": {"correct": score}, "findings": [] if accepted else [
        {"criterion": "correct", "evidence": "value is 6"}], "rationale": "fixture"})
    evaluation, calls = make_evaluation(monkeypatch, response)
    result = evaluation.run()
    assert result.ok is accepted
    assert calls == [response]
    assert result.data["cases"][0]["judge"]["criteria"]["correct"] == score
    assert result.usage["inference_requests"] == 1
    assert result.check_invariants().ok


def test_invalid_verdict_retains_judge_and_target(monkeypatch):
    evaluation, calls = make_evaluation(monkeypatch, '{"criteria":{"other":1}}')
    result = evaluation.run()
    assert not result.ok
    assert len(calls) == 1
    assert any(node.text == calls[0] for node in result.walk())
    assert any(node.meta.get("name") == "target" and node.data["value"] == 6
               for node in result.walk())
    assert any(error["code"] == "ValueError" for error in result.errors)
    assert result.check_invariants().ok


def test_failed_acceptance_callback_keeps_completed_target():
    graph = toolkit.Graph(State)
    graph.add_node("completed-target", lambda state: {"value": 12})
    graph.add_edge(toolkit.START, "completed-target")
    graph.add_edge("completed-target", toolkit.END)

    def broken_check(result, case):
        raise ValueError("acceptance callback failed")

    evaluation = toolkit.Eval("broken-check", toolkit.Agent("target", graph=graph),
                              ({"input": {"value": 3}},), checks=(broken_check,))
    result = evaluation.run()
    assert not result.ok
    assert any(node.data.get("value") == 12 for node in result.walk())
    assert result.check_invariants().ok

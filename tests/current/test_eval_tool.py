"""Direct Tool targets share Eval's acceptance and evidence contracts."""

import asyncio
import json
from types import SimpleNamespace

from pydantic import BaseModel, Field
import pytest

import agentic_systems as sdk
from agentic_systems import _grammar


CASE = {"input": {"value": 3}, "expected": {"ok": True, "data": {"value": 4}}}


def test_compile_accepts_tool_without_running_it():
    calls = []

    @sdk.tool
    def increment(value: int) -> dict:
        calls.append(value)
        return {"value": value + 1}

    compiled = sdk.Eval("increment", unit=increment, cases=(CASE,)).compile()
    assert compiled.inspect()["kind"] == "eval"
    assert calls == []


def test_skill_still_requires_an_executor():
    @sdk.tool
    def increment(value: int) -> dict:
        return {"value": value + 1}

    skill = sdk.skill(name="arithmetic", tools=(increment,))
    with pytest.raises(TypeError, match="Eval targets"):
        sdk.Eval("unsupported", unit=skill, cases=(CASE,)).compile()


def test_each_case_runs_the_public_tool_once_even_for_repeated_inputs(monkeypatch):
    @sdk.tool
    def increment(value: int) -> dict:
        return {"value": value + 1}

    calls = []
    original = type(increment).run

    def observe(tool, input=None):
        calls.append((tool, input))
        return original(tool, input)

    monkeypatch.setattr(type(increment), "run", observe)
    report = sdk.Eval("two", increment, cases=(CASE, CASE)).run()
    assert report.ok and report.data["passed"] == 2
    assert calls == [(increment, {"value": 3})] * 2
    nodes = list(report.walk())
    assert not any(node.meta.get("kind") == "agent" for node in nodes)
    tools = [node for node in nodes if node.meta.get("kind") == "tool"]
    assert len(tools) == len({node.execution_id for node in tools}) == 2
    assert [node.execution_id for node in tools] == [row["execution_id"] for row in report.data["cases"]]
    assert report.usage["tool_calls"] == 2
    assert report.usage["inference_requests"] == 0
    assert report.check_invariants().ok


class Number(BaseModel):
    value: int = Field(strict=True, ge=0)


@sdk.tool(input_schema=Number, output_schema=Number)
def increment(payload: Number, *, context: sdk.Context) -> dict:
    assert isinstance(payload, Number)
    if payload.value == 7:
        raise LookupError("unavailable item")
    if payload.value == 8:
        return {"value": -1}
    return {"value": payload.value + context.data.get("step", 1)}


def target_of(report):
    target, = [node for node in report.walk() if node.meta.get("kind") == "tool"]
    return target


@pytest.mark.parametrize("compiled", [False, True])
@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("value,code,detail", [
    (3, None, None),
    (7, "LookupError", "unavailable item"),
    (8, "ValidationError", "greater_than_equal"),
    ("bad", "ValidationError", "int_type"),
])
def test_direct_and_evaluated_tool_agree(compiled, asynchronous, value, code, detail):
    payload = Number(value=3) if value == 3 else {"value": value}
    direct = asyncio.run(increment.arun(payload)) if asynchronous else increment.run(payload)

    def check(result, case):
        if code is None:
            return {"ok": result.data == {"value": 4}}
        error = next(e["error"] for e in result.errors if e["code"] == "tool_failed")
        return {"ok": error["code"] == code and detail in error["message"]}

    evaluation = sdk.Eval("typed", increment, checks=(check,), cases=(
        {"input": payload, "expected": {"ok": code is None}},
    ))
    owner = evaluation.compile() if compiled else evaluation
    report = asyncio.run(owner.arun()) if asynchronous else owner.run()
    assert report.ok and report.check_invariants().ok
    actual = target_of(report)
    assert actual.ok == direct.ok == (code is None)
    assert actual.data == direct.data
    assert actual.usage == direct.usage
    assert actual.tool_events[0].ok == direct.tool_events[0].ok


def test_different_failure_is_not_accepted_as_the_expected_error():
    def lookup_failed(result, case):
        return {"ok": result.data.get("code") == "LookupError"}

    report = sdk.Eval("wrong-error", increment, checks=(lookup_failed,), cases=(
        {"input": {"value": "bad"}, "expected": {"ok": False}},
    )).run()
    assert not report.ok
    assert target_of(report).data["code"] == "ValidationError"
    assert report.data["cases"][0]["checks"][-1] == {"ok": False}


def test_nested_eval_uses_inherited_context():
    evaluation = sdk.Eval("nested", increment, cases=(
        {"input": {"value": 3}, "expected": {"data": {"value": 5}}},
    )).compile()

    def nested(state: Number):
        return target_of(evaluation.run()).data

    graph = sdk.Graph(Number)
    graph.add_node("nested", nested)
    graph.add_edge(sdk.START, "nested")
    graph.add_edge("nested", sdk.END)
    report = sdk.Agent("parent", graph=graph, context=sdk.Context({"step": 2})).run({"value": 3})
    assert report.ok and report.data == {"value": 5}
    assert target_of(report).tool_events[0].input == {"value": 3}
    assert report.check_invariants().ok


def test_shared_deadline_keeps_completed_work_and_skips_remaining_actions(monkeypatch):
    clock = SimpleNamespace(now=0.0)
    monkeypatch.setattr(_grammar, "time", SimpleNamespace(perf_counter=lambda: clock.now))
    calls = []

    @sdk.tool
    def slow(value: int) -> dict:
        calls.append(value)
        clock.now += 3
        return {"value": value + 1}

    def late_check(result, case):
        pytest.fail("A check started after the shared deadline")

    report = sdk.Eval("bounded", slow, cases=(CASE, CASE), checks=(late_check,)).run(timeout_s=2)
    assert not report.ok and calls == [3]
    assert any(e["code"] == "TimeoutError" for e in report.errors)
    assert target_of(report).data == {"value": 4}
    assert report.check_invariants().ok


def test_exact_data_and_first_rejection_stop_the_run():
    report = sdk.Eval("exact", increment, cases=(
        CASE,
        {"input": {"value": 4}, "expected": {"data": {}}},
        CASE,
    )).run()
    assert not report.ok and report.usage["tool_calls"] == 2
    assert [row["ok"] for row in report.data["cases"]] == [True, False]
    assert report.data["cases"][1]["checks"] == [{"ok": False, "path": "data"}]
    assert report.check_invariants().ok


def test_tool_and_checks_share_only_their_cases_memory():
    memory = sdk.Memory()
    memory.remember(sdk.RunResult(data={"seed": True}))
    baseline = memory.read()

    @sdk.tool
    def observe(value: int) -> dict:
        seen = len(memory.read())
        memory.remember(sdk.RunResult(data={"temporary": value}))
        return {"seen": seen}

    def check(result, case):
        count = len(memory.read())
        memory.remember(result)
        return {"ok": count == 2, "metrics": {"entries": count}}

    case = {"input": {"value": 3}, "expected": {"data": {"seen": 1}}}
    compiled = sdk.Eval("isolated", observe, cases=(case, case), checks=(check,)).compile()
    assert compiled.run().ok and asyncio.run(compiled.arun()).ok
    assert memory.read() == baseline


@pytest.mark.parametrize("raises", [False, True])
def test_rejected_check_retains_completed_result_and_earlier_verdict(raises):
    def first(result, case):
        return {"ok": result.data["value"] == 4, "metrics": {"observed": 4}}

    def reject(result, case):
        if raises:
            raise ValueError("counter rejected")
        return {"ok": False, "issues": ["counter rejected"]}

    report = sdk.Eval("reject", increment, cases=(CASE, CASE), checks=(first, reject)).run()
    assert not report.ok and report.usage["tool_calls"] == 1
    actual = target_of(report)
    assert actual.ok and actual.data == {"value": 4}
    assert actual.tool_events[0].output["data"] == actual.data
    row, = report.data["cases"]
    assert not row["ok"] and row["execution_id"] == actual.execution_id
    assert row["checks"][2] == {"ok": True, "metrics": {"observed": 4}}
    if raises:
        assert {"code": "ValueError", "message": "counter rejected"} in report.errors
    else:
        assert row["checks"][-1] == {"ok": False, "issues": ["counter rejected"]}
    assert report.check_invariants().ok


@pytest.mark.parametrize("field", [
    "api_key", "Authorization", "password", "access_token", "secret_key", "session_token",
])
def test_complete_tool_evidence_roundtrip_and_redaction(field):
    secret = "private-test-marker"

    @sdk.tool
    def echo(value: int, settings: dict) -> dict:
        return {"value": value + 1, "settings": settings}

    def audit(result, case):
        return {"ok": True, "metrics": {"settings": case["input"]["settings"]}}

    case = {"input": {"value": 3, "settings": {field: secret}}, "expected": {"ok": True}}
    report = sdk.Eval("evidence", echo, cases=(case, case), checks=(audit,)).run()
    assert report.ok and report.check_invariants().ok
    encoded = json.dumps(report.evidence(), allow_nan=False)
    assert secret not in encoded
    restored = sdk.RunResult(**json.loads(encoded))
    assert restored.evidence() == report.to_dict()
    assert restored.check_invariants().ok
    nodes = list(restored.walk())
    assert len(nodes) == len({n.execution_id for n in nodes})
    for parent in nodes:
        for child in parent.children:
            assert child.parent_execution_id == parent.execution_id
    events = [e for n in nodes for e in n.tool_events]
    assert len(events) == len({e.id for e in events}) == restored.usage["tool_calls"] == 2
    assert restored.usage["inference_requests"] == 0
    assert len(restored.children) == 2
    for node, row in zip(restored.children, restored.data["cases"], strict=True):
        outcome, = node.children
        actual, = outcome.children
        assert outcome.meta["kind"] == "eval-case"
        assert actual.execution_id == row["execution_id"]
        event, = actual.tool_events
        assert event.name == "echo" and event.ok
        assert event.input == row["input"]
        assert event.output["data"] == actual.data
        assert actual.data["settings"][field] == "[REDACTED]"
        assert row["checks"][-1]["metrics"]["settings"][field] == "[REDACTED]"

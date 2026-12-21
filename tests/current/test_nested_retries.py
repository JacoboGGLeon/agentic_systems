"""Node and actor retries have independent budgets and a single evidence tree."""

import asyncio
import json
import time
from types import SimpleNamespace

from langgraph.types import RetryPolicy
from pydantic import BaseModel
import pytest

import agentic_systems as sdk
from agentic_systems import _grammar
from agentic_systems._engine.integrations.adapters.native import NativeFrameworkAdapter
from agentic_systems._engine.results import RunResult as EngineRun


class State(BaseModel):
    value: int


def recovering_system(monkeypatch, after_recovery):
    effects = []
    adapter = NativeFrameworkAdapter.run

    def transient(self, agent, engine, input_value, policy, *, mode):
        effects.append("dispatch")
        if effects.count("dispatch") % 2:
            return EngineRun(ok=False, data={"error": {"retryable": True}},
                             errors=[{"code": "transient", "retryable": True}],
                             usage={"requests": 1, "input_tokens": 2})
        return adapter(self, agent, engine, input_value, policy, mode=mode)

    monkeypatch.setattr(NativeFrameworkAdapter, "run", transient)

    @sdk.tool
    def increment(value: int) -> dict:
        effects.append("tool")
        return {"value": value + 1}

    actor = sdk.Agent("counter", runtime=sdk.runtime(provider="python-runtime", max_retries=1),
                      skills=(sdk.skill(name="arithmetic", tools=(increment,)),))

    def prepare(state: State):
        effects.append("prepare")
        return {"value": state.value}

    def work(state: State):
        effects.append("node")
        outcome = actor.run({"value": state.value})
        if effects.count("node") == 1:
            raise ValueError("retry the node")
        return outcome.data

    graph = sdk.Graph(State)
    graph.add_node("prepare", prepare)
    graph.add_node("work", work, retry_policy=RetryPolicy(
        max_attempts=2, initial_interval=0, jitter=False, retry_on=ValueError))
    graph.add_node("after", after_recovery)
    graph.add_edge(sdk.START, "prepare")
    graph.add_edge("prepare", "work")
    graph.add_edge("work", "after")
    graph.add_edge("after", sdk.END)
    return sdk.System("outer", graph=graph), effects


def assert_recovery(report, effects):
    assert effects == ["prepare"] + ["node", "dispatch", "dispatch", "tool"] * 2
    nodes = list(report.walk())
    assert len(nodes) == len({node.execution_id for node in nodes})
    group, = [node for node in nodes if node.meta.get("kind") == "graph-retry"]
    failed, recovered = group.children
    assert failed.errors[0]["message"] == "retry the node"
    assert group.meta["recovered_attempt_ids"] == [failed.execution_id]
    assert [failed.meta["retry_attempt"], recovered.meta["retry_attempt"]] == [1, 2]
    for attempt in group.children:
        history, = [n.meta["scheduler_execution"]["attempt_history"] for n in attempt.walk()
                    if "scheduler_execution" in n.meta]
        assert [a["status"] for a in history] == ["failed", "completed"]
        assert history[0]["result"]["errors"][0]["code"] == "transient"
        # Only the transient fixture declares a request. The successful
        # native Python operation contributes an event, not an inference.
        assert [a["result"]["usage"].get("requests", 0) for a in history] == [1, 0]
    assert group.usage["requests"] == 2 and group.usage["input_tokens"] == 4
    assert report.usage["requests"] == group.usage["requests"]
    assert report.usage["input_tokens"] == group.usage["input_tokens"]
    assert group.usage["tool_calls"] == 2 and group.usage["inference_requests"] == 0
    assert report.check_invariants().ok, report.check_invariants().issues
    saved = json.loads(json.dumps(report.evidence(), allow_nan=False))
    assert sdk.RunResult(**saved).evidence() == saved
    return group.execution_id


@pytest.mark.parametrize("asynchronous", [False, True])
def test_pause_after_nested_recovery(monkeypatch, asynchronous):
    def approve(state: State):
        return {"value": state.value + sdk.pause("additional units")}

    owner, effects = recovering_system(monkeypatch, approve)
    program = owner.compile()
    data = {"value": 3}
    paused = asyncio.run(program.arun(data)) if asynchronous else program.run(data)
    assert paused.status == "paused", paused.errors
    original = paused.evidence()
    identity = assert_recovery(paused, effects)
    resumed = asyncio.run(program.aresume(paused, 2)) if asynchronous else program.resume(paused, 2)
    assert resumed.ok and resumed.data == {"value": 6}
    assert paused.evidence() == original
    assert assert_recovery(resumed, effects) == identity


def test_deadline_after_nested_recovery(monkeypatch):
    # Start in the same clock domain as the actor scheduler.
    clock = SimpleNamespace(now=time.perf_counter())
    monkeypatch.setattr(_grammar, "time", SimpleNamespace(perf_counter=lambda: clock.now))

    def late(state: State):
        clock.now += 60
        return {"value": state.value}

    owner, effects = recovering_system(monkeypatch, late)
    report = owner.run({"value": 3}, timeout_s=30)
    assert not report.ok and any(error["code"] == "TimeoutError" for error in report.errors)
    assert_recovery(report, effects)


def test_judge_failure_after_nested_recovery(monkeypatch):
    owner, effects = recovering_system(monkeypatch, lambda state: {"value": state.value})

    class Request(BaseModel):
        result: dict

    def judge(state: Request):
        assert state.result["data"] == {"value": 4}
        raise ValueError("judge rejected the request")

    graph = sdk.Graph(Request)
    graph.add_node("judge", judge)
    graph.add_edge(sdk.START, "judge")
    graph.add_edge("judge", sdk.END)
    evaluation = sdk.Eval("assessment", unit=owner, cases=({"input": {"value": 3}},),
                          judge=sdk.Agent("judge", graph=graph))
    report = evaluation.run()
    assert not report.ok and any(e.get("message") == "judge rejected the request" for e in report.errors)
    assert_recovery(report, effects)

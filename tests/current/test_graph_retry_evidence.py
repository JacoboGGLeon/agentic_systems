import asyncio
import pydantic
import pytest
import agentic_systems as t
from langgraph.types import RetryPolicy


class State(pydantic.BaseModel):
    x: int
    y: int = 0


def make(work, policy, default=True):
    g = t.Graph(State)
    if default:
        g.set_node_defaults(retry_policy=policy)
    g.add_node("work", work, **({} if default else {"retry_policy": policy}))
    g.add_edge(t.START, "work")
    g.add_edge("work", t.END)
    return t.Agent("retry", graph=g)


@pytest.mark.parametrize("default", [True, False])
@pytest.mark.parametrize("asynchronous", [True, False])
def test_recovered_attempts(default, asynchronous):
    calls = []

    def work(s):
        calls.append(s.x)
        if len(calls) == 1:
            raise ValueError("first")
        return {"y": s.x * 2}

    actor = make(
        work,
        RetryPolicy(
            max_attempts=2, initial_interval=0, jitter=False, retry_on=ValueError
        ),
        default,
    )
    r = asyncio.run(actor.arun({"x": 3})) if asynchronous else actor.run({"x": 3})
    assert calls == [3, 3] and r.ok and r.data["y"] == 6, r.errors
    assert r.check_invariants().ok, r.check_invariants().issues
    groups = [n for n in r.walk() if n.meta.get("kind") == "graph-retry"]
    assert len(groups) == 1
    assert [n.ok for n in groups[0].children] == [False, True]
    assert [n.meta["retry_attempt"] for n in groups[0].children] == [1, 2]
    assert groups[0].children[0].errors[0]["message"] == "first"


@pytest.mark.parametrize("error,attempts", [(ValueError, 3), (TypeError, 1)])
def test_exhaustion_and_unmatched(error, attempts):
    calls = []

    def work(s):
        calls.append(1)
        raise error("failure")

    r = make(
        work,
        RetryPolicy(
            max_attempts=3, initial_interval=0, jitter=False, retry_on=ValueError
        ),
    ).run({"x": 1})
    assert not r.ok and len(calls) == attempts
    group = next(n for n in r.walk() if n.meta.get("kind") == "graph-retry")
    assert len(group.children) == attempts and all(not n.ok for n in group.children)
    assert r.check_invariants().ok


def test_deadline_stops_backoff():
    calls = []

    def work(s):
        calls.append(1)
        raise ValueError("retry")

    # Allow the first call to start under coverage. The retry must outlast the run budget.
    r = make(
        work,
        RetryPolicy(
            max_attempts=3, initial_interval=3, jitter=False, retry_on=ValueError
        ),
    ).run({"x": 1}, timeout_s=1.0)
    assert not r.ok and calls == [1]
    assert any("deadline" in e["message"].lower() for e in r.errors)


def test_override_and_fresh_runs():
    calls = []

    def work(s):
        calls.append(1)
        raise ValueError("error")

    g = t.Graph(State)
    g.set_node_defaults(retry_policy=RetryPolicy(max_attempts=3, retry_on=ValueError))
    g.add_node(
        "work", work, retry_policy=RetryPolicy(max_attempts=1, retry_on=ValueError)
    )
    g.add_edge(t.START, "work")
    g.add_edge("work", t.END)
    a = t.Agent("override", graph=g)
    assert not a.run({"x": 1}).ok and not a.run({"x": 1}).ok and len(calls) == 2


def test_async_callback_and_nested_owner_evidence():
    calls = []

    async def work(s):
        calls.append(1)
        if len(calls) == 1:
            raise ValueError("async transient")
        return {"y": 8}

    actor = make(
        work,
        RetryPolicy(
            max_attempts=2, initial_interval=0, jitter=False, retry_on=[ValueError]
        ),
    )
    g = t.Graph(State)
    g.add_node("actor", actor)
    g.add_edge(t.START, "actor")
    g.add_edge("actor", t.END)
    r = asyncio.run(t.System("outer", graph=g).arun({"x": 4}))
    assert r.ok and r.data["y"] == 8 and r.check_invariants().ok
    assert len([n for n in r.walk() if n.meta.get("retry_attempt")]) == 2


def test_pause_on_second_attempt_resumes_without_repeating_first_failure():
    calls = []

    def work(s):
        calls.append(1)
        if len(calls) == 1:
            raise ValueError("retry first")
        return {"y": t.pause("approve")}

    c = make(
        work,
        RetryPolicy(
            max_attempts=2, initial_interval=0, jitter=False, retry_on=ValueError
        ),
    ).compile()
    paused = c.run({"x": 1})
    assert paused.status == "paused"
    r = c.resume(paused, 9)
    assert r.ok and r.data["y"] == 9 and calls == [1, 1, 1], r.errors
    assert r.check_invariants().ok, r.check_invariants().issues


def test_classifier_error_preserves_failed_attempt():
    def work(s):
        raise ValueError("original")

    def classifier(error):
        raise TypeError("classifier")

    r = make(work, RetryPolicy(max_attempts=2, retry_on=classifier)).run({"x": 1})
    assert not r.ok
    assert any(
        n.errors and any(e["message"] == "original" for e in n.errors) for n in r.walk()
    )


@pytest.mark.parametrize(
    "policy",
    [
        RetryPolicy(max_attempts=0),
        RetryPolicy(initial_interval=-1),
        RetryPolicy(retry_on=1),
        RetryPolicy(retry_on=[str]),
    ],
)
def test_invalid_policy_fails_before_business(policy):
    calls = []

    def work(s):
        calls.append(1)
        return {"y": 1}

    with pytest.raises((TypeError, ValueError)):
        make(work, policy).compile()
    assert calls == []


def test_default_cache_is_rejected_instead_of_silently_ignored():
    from langgraph.types import CachePolicy

    g = t.Graph(State)
    g.set_node_defaults(cache_policy=CachePolicy())
    g.add_node("work", lambda s: {"y": 1})
    g.add_edge(t.START, "work")
    g.add_edge("work", t.END)
    with pytest.raises(ValueError, match="caching"):
        t.Agent("cache", graph=g).compile()


def test_tool_evidence_and_usage_survive_a_failure_after_work():
    calls = []

    @t.tool
    def operation(x: int) -> dict:
        calls.append(x)
        return {"y": x * 2}

    def work(s):
        value = operation.run({"x": s.x})
        if len(calls) == 1:
            raise ValueError("after_tool")
        return value.data

    r = make(
        work,
        RetryPolicy(
            max_attempts=2, initial_interval=0, jitter=False, retry_on=ValueError
        ),
    ).run({"x": 4})
    assert r.ok and calls == [4, 4] and r.usage["tool_calls"] == 2
    events = [e for n in r.walk() for e in n.tool_events]
    assert len(events) == len({e.id for e in events}) == 2
    assert r.check_invariants().ok


def test_completed_retry_node_is_not_reexecuted_after_downstream_pause():
    calls = []

    def work(state):
        calls.append(state.x)
        return {"y": state.x * 2}

    graph = t.Graph(State)
    graph.add_node("work", work, retry_policy=RetryPolicy(max_attempts=2))
    graph.add_node("approval", lambda state: {"y": t.pause("approve")})
    graph.add_edge(t.START, "work")
    graph.add_edge("work", "approval")
    graph.add_edge("approval", t.END)
    program = t.Agent("retry_then_pause", graph=graph).compile()
    paused = program.run({"x": 4})
    assert paused.status == "paused"
    finished = program.resume(paused, 11)
    assert finished.ok and finished.data["y"] == 11 and calls == [4]
    assert finished.check_invariants().ok
    assert len([n for n in finished.walk() if n.meta.get("retry_attempt")]) == 1


def test_retry_preserves_command_routing_and_jitter(monkeypatch):
    from langgraph.types import Command
    from agentic_systems import _langgraph

    calls = []
    jitter = []

    def fixed_jitter(low, high):
        jitter.append((low, high))
        return 0

    monkeypatch.setattr(_langgraph.random, "uniform", fixed_jitter)

    def work(state):
        calls.append(state.x)
        if len(calls) == 1:
            raise ValueError("transient")
        return Command(update={"y": 9}, goto=t.END)

    outcome = make(
        work, RetryPolicy(max_attempts=2, initial_interval=0, retry_on=ValueError)
    ).run({"x": 1})
    assert outcome.ok and outcome.data["y"] == 9
    assert calls == [1, 1] and jitter == [(0, 1)]
    assert outcome.check_invariants().ok


def test_expired_retry_dispatch_records_deadline_without_business_work():
    from agentic_systems._context import _active_execution
    from agentic_systems._grammar import _ExecutionContext
    from agentic_systems._langgraph import _compile_graph, _NodeFailure

    calls = []
    graph = t.Graph(State)
    graph.add_node(
        "work",
        lambda state: calls.append(state.x) or {"y": 1},
        retry_policy=RetryPolicy(max_attempts=2),
    )
    graph.add_edge(t.START, "work")
    graph.add_edge("work", t.END)
    compiled = _compile_graph(graph, "expired", owner_kind="agent")
    execution = _ExecutionContext(timeout_s=1)
    execution.elapsed = 2
    execution.frame = "expired"
    execution.frames[execution.frame] = []
    token = _active_execution.set(execution)
    try:
        with pytest.raises(_NodeFailure, match="deadline"):
            compiled.invoke({"x": 1})
    finally:
        _active_execution.reset(token)
    root = execution.evidence.roots()[0]
    assert not root.ok and not root.children and calls == []
    assert any("deadline" in e["message"].lower() for e in root.errors)


def test_default_error_handler_is_rejected_before_business_work():
    graph = t.Graph(State)
    graph.set_node_defaults(error_handler="handler")
    graph.add_node("work", lambda state: {"y": 1})
    graph.add_edge(t.START, "work")
    graph.add_edge("work", t.END)
    with pytest.raises(ValueError, match="error-handler"):
        t.Agent("handler", graph=graph).compile()


def test_same_execution_dispatch_reuses_completed_retry_evidence():
    from agentic_systems._context import _active_execution
    from agentic_systems._grammar import _ExecutionContext
    from agentic_systems._langgraph import _compile_graph

    calls = []
    graph = t.Graph(State)
    graph.add_node(
        "work",
        lambda state: calls.append(state.x) or {"y": 7},
        retry_policy=RetryPolicy(max_attempts=2),
    )
    graph.add_edge(t.START, "work")
    graph.add_edge("work", t.END)
    compiled = _compile_graph(graph, "same_execution", owner_kind="agent")
    execution = _ExecutionContext()
    execution.frame = "same_execution"
    execution.frames[execution.frame] = []
    token = _active_execution.set(execution)
    try:
        first = compiled.invoke({"x": 1})
        second = compiled.invoke({"x": 1})
    finally:
        _active_execution.reset(token)
    assert first == second and first["y"] == 7 and calls == [1]
    assert len(execution.evidence.roots()) == 1

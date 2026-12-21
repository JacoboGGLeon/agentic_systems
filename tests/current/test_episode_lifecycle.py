"""Episode controls, lazy resources and continuation ownership remain explicit."""

import asyncio
import threading
from types import SimpleNamespace

import pydantic
import pytest

import agentic_systems as toolkit


class State(pydantic.BaseModel):
    value: int


def graph(operation):
    builder = toolkit.Graph(State)
    builder.add_node("work", operation)
    builder.add_edge(toolkit.START, "work")
    builder.add_edge("work", toolkit.END)
    return builder


def keep(state):
    return {"value": state.value}


def test_episode_arun_and_invalid_stop_preserve_evidence():
    environment = toolkit.Environment("day", graph(keep), ({"value": 3},))
    result = asyncio.run(environment.arun())
    assert result.ok and result.data["outputs"] == [{"value": 3}]
    assert "records_observed" in result.human_results()
    invalid = toolkit.Environment("invalid-stop", graph(keep), ({"value": 3},), stop=lambda state, result: 1).run()
    assert not invalid.ok and "stop must return bool" in str(invalid.errors)


@pytest.mark.parametrize("options,error", [
    ({"records": ()}, ValueError),
    ({"records": [{"value": 3}]}, ValueError),
    ({"records": ({"value": 3},), "observe": 3}, TypeError),
])
def test_invalid_episode_declarations_fail_before_consumption(options, error):
    with pytest.raises(error):
        toolkit.Environment("invalid", graph(keep), **options).compile()


def test_lazy_source_close_failure_is_recorded():
    class Source:
        def __iter__(self):
            return self

        def __next__(self):
            return {"value": 3}

        def close(self):
            raise RuntimeError("source close failed")

    result = toolkit.Environment("close", graph(keep), Source, max_steps=1).run()
    assert not result.ok and "source close failed" in str(result.errors)


def test_continuation_is_owned_and_cannot_be_resumed_concurrently():
    entered, release = threading.Event(), threading.Event()

    def approve(state):
        answer = toolkit.pause({"value": state.value})
        entered.set()
        assert release.wait(3)
        return {"value": state.value + int(answer)}

    program = toolkit.Agent("approval", graph(approve)).compile()
    paused = program.run({"value": 3})
    assert paused.status == "paused"
    with pytest.raises(ValueError, match="paused RunResult"):
        program.resume(toolkit.RunResult(), True)
    results = []
    worker = threading.Thread(target=lambda: results.append(program.resume(paused, True)))
    worker.start()
    assert entered.wait(2)
    try:
        with pytest.raises(ValueError, match="already running"):
            program.resume(paused, True)
    finally:
        release.set()
        worker.join(3)
    assert not worker.is_alive() and results[0].ok and results[0].data == {"value": 4}


def test_expired_root_deadline_prevents_business_effects():
    calls = []

    def operation(state):
        calls.append(state.value)
        return {"value": state.value}

    result = toolkit.Agent("expired", graph(operation)).run({"value": 3}, timeout_s=1e-12)
    assert not result.ok and not calls
    assert result.errors[0]["code"] == "TimeoutError"
    assert result.meta["nodes_observed"] == 0
    assert toolkit.RunResult(**result.evidence()).evidence() == result.evidence()


def test_sub_tick_deadline_counts_active_segments_only(monkeypatch):
    from agentic_systems import _grammar

    # The coarse clock stays on the same tick while the performance counter advances.
    tick = 1 / 4096
    now = 16.0
    clock = SimpleNamespace(monotonic=lambda: 500.0, perf_counter=lambda: now)
    monkeypatch.setattr(_grammar, "time", clock)
    root = _grammar._ExecutionContext(timeout_s=4 * tick)
    nested = root.at("child")
    now += tick
    root.end_segment()
    now += 60  # Human wait is outside the active budget.
    root.begin_segment()
    now += 2 * tick
    nested.check()
    assert nested.remaining_s == tick
    now += tick
    with pytest.raises(TimeoutError, match="Shared run deadline"):
        nested.check()
    assert root.limit_reason == "deadline"


def test_actor_and_scheduler_share_sub_tick_deadline(monkeypatch):
    from agentic_systems import _grammar
    from agentic_systems._engine.core import scheduler

    tick = 1 / 4096
    now = 32.0
    clock = SimpleNamespace(monotonic=lambda: 500.0, perf_counter=lambda: now)
    monkeypatch.setattr(_grammar, "time", clock)
    monkeypatch.setattr(scheduler, "time", clock)
    policy = scheduler.SchedulerConfig(timeout_s=1, backoff_s=1)
    observations = []

    def actor(*args):
        nonlocal now
        now += tick
        observations.append((scheduler._effective_timeout(policy), scheduler._backoff_delay(policy)))
        now += tick
        observations.append(scheduler._root_expired())
        return toolkit.RunResult(data={"completed": True}, usage={"requests": 1})

    monkeypatch.setattr(_grammar, "_invoke_actor", actor)

    @toolkit.tool
    def echo(value: int) -> dict:
        return {"value": value}

    unit = toolkit.Agent("bounded", runtime=toolkit.runtime(provider="python-runtime"),
                         skills=(toolkit.skill(name="work", tools=(echo,)),))
    result = unit.run({"value": 3}, timeout_s=2 * tick)
    assert observations == [(tick, tick), True]
    assert not result.ok and any(error["code"] == "TimeoutError" for error in result.errors)
    assert result.usage["requests"] == 1
    assert any(node.data == {"completed": True} for node in result.walk())
    assert toolkit.RunResult(**result.evidence()).evidence() == result.evidence()
    assert scheduler._EXECUTION_DEADLINE.get() is None


def test_prepared_nested_runs_share_root_deadline():
    prepared = toolkit.Agent("child", graph(keep)).compile()

    def parent(state):
        result = prepared.run({"value": state.value})
        assert result.ok
        return result.data

    result = toolkit.System("parent", graph(parent)).run({"value": 3})
    assert result.ok and result.data == {"value": 3}

    def invalid(state):
        return prepared.run({"value": state.value}, timeout_s=2).data

    result = toolkit.System("invalid", graph(invalid)).run({"value": 3})
    assert not result.ok and "root deadline" in str(result.errors)

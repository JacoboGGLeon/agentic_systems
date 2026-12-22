"""The async facade waits for the same synchronous execution in a worker."""

import asyncio
import inspect
from threading import Event

import pytest
from pydantic import BaseModel

import agentic_systems as sdk


class Counter(BaseModel):
    value: int


def test_owner_and_compiled_signatures_and_results():
    @sdk.tool
    def step(value: int) -> dict:
        return {"value": value + 1}

    graph = sdk.Graph(Counter)
    graph.add_node("step", step)
    graph.add_edge(sdk.START, "step")
    graph.add_edge("step", sdk.END)
    data = {"value": 3}
    actor = sdk.Agent("actor", runtime=sdk.runtime(provider="python-runtime"),
                      skills=(sdk.skill(name="math", tools=(step,)),))
    for unit in (step, actor, sdk.Agent("graph", graph=graph), sdk.System("system", graph=graph),
                 sdk.Environment("episode", graph=graph, records=(data,)),
                 sdk.Eval("check", step, cases=({"input": data, "expected": {"data": {"value": 4}}},))):
        configured = isinstance(unit, (sdk.Environment, sdk.Eval))
        owners = [unit] if unit is step else [unit, unit.compile()]
        for owner in owners:
            params = "(input=None, *, context=None)" if unit is step else (
                "(*, timeout_s=None)" if configured and owner is unit else "(input=None, *, timeout_s=None)"
            )
            assert str(inspect.signature(owner.run)) == str(inspect.signature(owner.arun)) == params
            assert inspect.iscoroutinefunction(owner.arun)
            args = () if configured else (data,)
            sync = owner.run(*args)
            asynchronous = asyncio.run(owner.arun(*args))
            for report in (sync, asynchronous):
                assert report.ok and report.check_invariants().ok
                assert report.usage["tool_calls"] == 1 and report.usage["inference_requests"] == 0
            assert sync.status == asynchronous.status
            assert [n.meta.get("kind") for n in sync.walk()] == [n.meta.get("kind") for n in asynchronous.walk()]
            if not configured:
                assert sync.data == asynchronous.data == {"value": 4}


def test_cancelling_the_wait_does_not_stop_an_inflight_tool():
    started, release, finished = Event(), Event(), Event()
    writes = []

    @sdk.tool
    def late(value: int) -> dict:
        started.set()
        if not release.wait(10):
            raise TimeoutError("test failed to release worker")
        writes.append(value)
        finished.set()
        return {"value": value}

    async def cancel_wait():
        task = asyncio.create_task(late.arun({"value": 7}))
        try:
            assert await asyncio.to_thread(started.wait, 5)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
            assert writes == []
        finally:
            release.set()
        assert await asyncio.to_thread(finished.wait, 5)

    asyncio.run(cancel_wait())
    assert writes == [7]

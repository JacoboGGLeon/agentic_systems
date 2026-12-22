"""Root deadlines must hold even when the OS wakes a sleeper early."""
import asyncio
from types import SimpleNamespace

import pytest

from agentic_systems._engine.core import scheduler


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("delay", [0.125, 0.25, 0.5])
def test_retry_must_fit_before_shared_deadline(monkeypatch, asynchronous, delay):
    waits, calls = [], []
    policy = scheduler.SchedulerConfig(max_retries=1, backoff_s=delay)
    monkeypatch.setattr(scheduler, "time", SimpleNamespace(perf_counter=lambda: 10.0, sleep=waits.append))

    async def wake_early(seconds):
        waits.append(seconds)

    monkeypatch.setattr(scheduler.asyncio, "sleep", wake_early)

    def run():
        calls.append(1)
        if len(calls) == 1:
            raise ConnectionError("retry")
        return "ok"

    async def arun():
        return run()

    def execute():
        if asynchronous:
            return asyncio.run(scheduler.execute_async(arun, policy))
        return scheduler.execute_sync(run, policy, inline=True)

    token = scheduler._EXECUTION_DEADLINE.set(10.25)
    try:
        if delay < 0.25:
            assert execute()[0] == "ok"
            assert calls == [1, 1] and waits == [delay]
        else:
            with pytest.raises(scheduler.SchedulerTimeoutError) as caught:
                execute()
            assert caught.value._agentic_scheduler_attempts == 1
            assert calls == [1] and waits == []
    finally:
        scheduler._EXECUTION_DEADLINE.reset(token)

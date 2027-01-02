"""Diagnostic for early owner return. A clock deadline is never a verdict."""
from concurrent.futures import ThreadPoolExecutor
import queue
import threading

import pytest

import agentic_systems as toolkit
from agentic_systems import _mcp as bridge
from test_client import URL, endpoint as endpoint  # noqa: F401


def check_snapshot(observation):
    event, done, cancelled = observation
    if event == 'returned' and done == (True, False) and cancelled == (False, False):
        raise AssertionError('owner returned with second admitted waiter unresolved')
    assert event == 'settled' and done == (True, True) and cancelled == (False, False)


def test_owner_finishes_both_before_return(endpoint, monkeypatch):
    from mutmut.mutation.trampoline import get_mutant_under_test
    if get_mutant_under_test() == 'fail':
        from concurrent.futures import Future
        probe, ready = object.__new__(bridge._Client), Future()
        import asyncio

        async def trigger():
            await bridge._Client._owner(probe, ready)

        asyncio.run(trigger())
        pytest.fail("missing forced trampoline")
    held = threading.Event()
    second_queued = threading.Event()
    draining = threading.Event()
    resume_owner = threading.Event()
    resume_close = threading.Event()
    client = toolkit.mcp_client(url=URL, timeout_s=10)
    futures = []
    outcome = queue.Queue()
    owner = client._owner

    def capture(event):
        outcome.put_nowait((event, tuple(f.done() for f in futures),
                            tuple(f.cancelled() for f in futures)))

    async def observed_owner(ready):
        await owner(ready)
        capture('returned')

    monkeypatch.setattr(client, '_owner', observed_owner)

    class ScheduledQueue(queue.Queue):
        def put_nowait(self, item):
            super().put_nowait(item)
            if item is not None:
                futures.append(item[2])
                if len(futures) == 2:
                    item[2].add_done_callback(lambda _: capture('settled'))
                    second_queued.set()

        def get_nowait(self):
            if threading.current_thread() is not client._thread:
                draining.set()
                assert resume_close.wait(8)
            item = super().get_nowait()
            if item is not None and not held.is_set():
                held.set()
                assert resume_owner.wait(8)
            return item

    client._queue = ScheduledQueue(maxsize=64)
    endpoint.clients.append(client)
    client.__enter__()
    with ThreadPoolExecutor(max_workers=3) as pool:
        try:
            first = pool.submit(client.discover)
            assert held.wait(3)
            second = pool.submit(client.discover)
            assert second_queued.wait(3)
            assert len(futures) == 2 and not any(f.done() for f in futures)
            closing = pool.submit(client.__exit__, None, None, None)
            assert draining.wait(3) and client.inspect()['state'] == 'CLOSING'
            resume_owner.set()
            check_snapshot(outcome.get(timeout=3))
            for waiter in (first, second):
                with pytest.raises(bridge._ProtocolError, match='^MCP client is closing$'):
                    waiter.result(timeout=3)
            assert all(f.done() and not f.cancelled() for f in futures)
            assert not any(c['method'] == 'tools/list' for c in endpoint.calls)
        finally:
            resume_owner.set()
            resume_close.set()
        closing.result(timeout=4)
    assert client.inspect()['state'] == 'CLOSED'
    assert not client._thread.is_alive()

"""Exercise the actor boundary with a synthetic lease and no provider client."""

from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import Mock
import os

import pytest
import agentic_systems as toolkit
from agentic_systems import _contracts, _session
from agentic_systems._context import _active_execution


@pytest.mark.parametrize("failure", [None, "acquire", "invoke"])
def test_actor_call_is_bound_to_the_borrowed_session(monkeypatch, failure):
    session = Mock(region_name="us-east-2")
    runtime = toolkit.runtime(
        provider="bedrock-runtime", model="fixture", session=session, timeout_s=5
    )
    args = (
        SimpleNamespace(name="Tokyo"),
        runtime,
        toolkit.framework("native"),
        {"output_schema": {"type": "object"}},
        {"max_turns": 2},
        {"quantity": 6},
    )
    result = {"total_cents": 26460}
    events = []
    error = TimeoutError("synthetic timeout")

    @contextmanager
    def lease(borrowed, timeout_s, *, owner_pid):
        assert borrowed is session
        assert timeout_s == 1.25
        assert owner_pid == os.getpid()
        events.append("acquire")
        if failure == "acquire":
            raise error
        try:
            yield
        finally:
            events.append("release")

    def invoke(owner, config, selected_framework, contract, policy, value):
        received = (owner, config, selected_framework, contract, policy, value)
        assert all(
            actual is expected for actual, expected in zip(received, args, strict=True)
        )
        events.append("invoke")
        if failure == "invoke":
            raise error
        return result

    monkeypatch.setattr(_session, "session_scope", lease)
    monkeypatch.setattr(_contracts, "_invoke_actor_with_connection", invoke)
    token = _active_execution.set(SimpleNamespace(remaining_s=1.25))
    try:
        if failure is None:
            assert _contracts._invoke_actor(*args) is result
        else:
            with pytest.raises(TimeoutError) as caught:
                _contracts._invoke_actor(*args)
            assert caught.value is error
    finally:
        _active_execution.reset(token)
    assert events == (
        ["acquire"] if failure == "acquire" else ["acquire", "invoke", "release"]
    )
    session.close.assert_not_called()
    session.client.assert_not_called()

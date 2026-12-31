"""RunResult construction and reopening of detached public evidence."""

import pytest
import agentic_systems as toolkit


@pytest.mark.parametrize("status", ["", "failed", "completed"])
@pytest.mark.parametrize("ok, expected", [(True, "completed"), (False, "failed")])
def test_terminal_status_follows_outcome(status, ok, expected):
    run = toolkit.RunResult(status=status, ok=ok)
    assert run.status == expected
    assert run.to_dict()["status"] == expected


def test_paused_snapshot_preserves_nested_resume_evidence():
    interrupts = [{"question": "approve", "orders": [6]}]
    continuation = {"cursor": {"step": 2}}
    run = toolkit.RunResult(
        status="paused", interrupts=interrupts, continuation=continuation
    )
    interrupts[0]["orders"].clear()
    continuation["cursor"]["step"] = 99
    for item in (run, toolkit.RunResult(**run.evidence())):
        assert item.status == "paused"
        assert item.interrupts == ({"question": "approve", "orders": [6]},)
        assert item.continuation == {"cursor": {"step": 2}}


def test_mix_live_and_saved_children_and_events_in_order():
    event = {
        "id": "q",
        "name": "quote",
        "input": {"quantity": 6},
        "output": {"totals": [26460]},
        "meta": {"api_key": "synthetic-marker"},
        "duration_ms": 2.5,
    }
    child = toolkit.RunResult(
        execution_id="child", parent_execution_id="root", tool_events=[event]
    )
    saved = {
        "execution_id": "other",
        "parent_execution_id": "root",
        "data": {"lines": [6]},
    }
    root = toolkit.RunResult(
        execution_id="root",
        children=[child, saved],
        tool_events=[
            child.tool_events[0],
            {"id": "b", "name": "budget", "ok": False, "error": {"code": "declined"}},
        ],
    )
    assert event["meta"]["api_key"] == "synthetic-marker"
    event["output"]["totals"].clear()
    saved["data"]["lines"].clear()
    child.tool_events[0].output["totals"].clear()
    assert isinstance(root.children, tuple)
    first, other = root.children
    assert isinstance(other, toolkit.RunResult)
    assert first.execution_id == "child" and other.execution_id == "other"
    assert other.data == {"lines": [6]}
    assert isinstance(root.tool_events, tuple)
    quote, budget = root.tool_events
    assert (quote.id, quote.name, quote.duration_ms) == ("q", "quote", 2.5)
    assert quote.input == {"quantity": 6} and quote.output == {"totals": [26460]}
    assert quote.meta == {"api_key": "[REDACTED]"}
    assert (
        budget.id == "b" and budget.ok is False and budget.error == {"code": "declined"}
    )


@pytest.mark.parametrize(
    "field",
    [
        "data",
        "final",
        "usage",
        "meta",
        "messages",
        "raw_responses",
        "validation",
        "errors",
    ],
)
def test_evidence_channels_detach_and_redact(field):
    value = {"nested": {"api_key": "synthetic-marker", "items": [6]}}
    sequence = field in ("messages", "raw_responses", "errors")
    run = toolkit.RunResult(**{field: [value] if sequence else value})
    assert value["nested"]["api_key"] == "synthetic-marker"
    value["nested"]["items"].clear()
    safe = {"nested": {"api_key": "[REDACTED]", "items": [6]}}
    assert getattr(run, field) == ((safe,) if sequence else safe)

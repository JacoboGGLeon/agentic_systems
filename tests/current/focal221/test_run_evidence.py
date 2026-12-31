"""Public evidence preserves event records and protects the export boundary."""

import json

import pytest

import agentic_systems as toolkit


def test_evidence_preserves_order_and_detaches_complete_tool_records():
    events = [
        dict(
            id="q",
            name="quote",
            input={"quantity": 6},
            output={"total": 26460},
            ok=True,
            error=None,
            duration_ms=1.25,
            meta={"units": ["piece"]},
        ),
        dict(
            id="b",
            name="check_budget",
            input={"limit": 20000},
            output={},
            ok=False,
            error={"code": "over_budget"},
            duration_ms=None,
            meta={},
        ),
    ]
    child = toolkit.RunResult(
        execution_id="pricing",
        parent_execution_id="tokyo",
        ok=False,
        tool_events=events,
    )
    result = toolkit.RunResult(execution_id="tokyo", ok=False, children=(child,))
    exported = result.evidence()
    assert exported["tool_events"] == []
    rows = exported["children"][0]["tool_events"]
    assert rows == events
    assert (
        toolkit.RunResult(
            **json.loads(json.dumps(exported, allow_nan=False))
        ).evidence()
        == exported
    )
    rows[0]["meta"]["units"].clear()
    rows[1]["error"]["code"] = "changed"
    assert child.evidence()["tool_events"] == events


def test_export_rechecks_nested_data_added_after_construction():
    result = toolkit.RunResult(data={"details": {}})
    details = result.data["details"]
    details.update(authorization="synthetic-only", quantities=(6, 0))
    assert result.evidence()["data"]["details"] == {
        "authorization": "[REDACTED]",
        "quantities": [6, 0],
    }
    assert details["authorization"] == "synthetic-only"
    details["total"] = float("inf")
    with pytest.raises(TypeError):
        result.evidence()

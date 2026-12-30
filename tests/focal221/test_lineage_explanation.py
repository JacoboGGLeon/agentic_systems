"""Machine-readable explanations preserve the complete recorded lineage."""

import json

import agentic_systems as toolkit


def test_explanation_keeps_all_tool_rows_in_order_and_detaches_nested_evidence():
    events = tuple(
        {"id": f"quote-{i}", "name": "quote", "output": {"items": [i]}}
        for i in range(14)
    )
    view = toolkit.RunResult(
        execution_id="tokyo-6", text="Cotizaci\u00f3n \u6771\u4eac", tool_events=events
    ).lineage(name="Tokyo", metadata={"channel": "synthetic"})
    explanation = view.explain()
    assert explanation == {
        "execution_id": "tokyo-6",
        "answer": "Cotizaci\u00f3n \u6771\u4eac",
        "ok": True,
        "status": "completed",
        "steps": view.to_dict()["steps"],
    }
    assert json.loads(json.dumps(explanation)) == explanation
    rows = explanation["steps"]
    assert [row["step_id"] for row in rows] == [
        "tokyo-6",
        *(event["id"] for event in events),
    ]
    rows[-1]["evidence"]["output"]["items"].append(99)
    rows.clear()
    assert view.explain()["steps"][-1]["evidence"]["output"]["items"] == [13]


def test_paused_explanation_keeps_the_recorded_status_and_data_fallback():
    view = toolkit.RunResult(
        execution_id="awaiting-approval",
        text="",
        data={"quantity": 6},
        status="paused",
        interrupts=({"id": "approve"},),
        continuation={"cursor": 2},
    ).lineage()
    explanation = view.explain()
    assert explanation["status"] == "paused"
    assert json.loads(explanation["answer"]) == {"quantity": 6}
    assert explanation["ok"] is view.ok
    assert "continuation" not in explanation

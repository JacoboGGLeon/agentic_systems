"""Human-readable lineage uses recorded outcomes and bounded step evidence."""

from dataclasses import replace

import pytest

import agentic_systems as toolkit


@pytest.mark.parametrize(
    ("fields", "label"),
    [
        ({}, "OK"),
        ({"ok": False}, "FAILED"),
        (
            {
                "status": "paused",
                "interrupts": ({"id": "approve"},),
                "continuation": {"cursor": 2},
            },
            "PAUSED",
        ),
    ],
)
def test_render_preserves_recorded_status_answer_and_distinct_step_fields(
    fields, label
):
    result = toolkit.RunResult(
        execution_id="order-6",
        text="Total: 26460",
        meta={"name": "Cotizaci\u00f3n"},
        tool_events=(
            {"id": "call-7", "name": "quote", "output": {"internal": "omit-me"}},
        ),
        **fields,
    )
    view = result.lineage(name="Tokyo \u6771\u4eac")
    before = view.to_dict()
    assert view.render() == (
        f"Tokyo \u6771\u4eac: {label}\nTotal: 26460\n"
        "- Cotizaci\u00f3n: Total: 26460 [order-6]\n"
        "- quote: completed [call-7]"
    )
    assert view.to_dict() == before


@pytest.mark.parametrize("size", [0, 11])
def test_short_views_have_no_omission_footer(size):
    view = toolkit.RunResult(text="Ready").lineage(name="Tokyo")
    steps = tuple(
        {"step_id": f"id-{i}", "title": f"step-{i}", "summary": f"record-{i}"}
        for i in range(size)
    )
    assert replace(view, steps=steps).render().splitlines() == [
        "Tokyo: OK",
        "Ready",
        *[f"- step-{i}: record-{i} [id-{i}]" for i in range(size)],
    ]


@pytest.mark.parametrize(
    "extra",
    [
        {},
        {"evidence": {}},
        {"evidence": {"ok": None}},
        {"evidence": {"ok": 0}},
        {"evidence": {"ok": True}},
    ],
)
def test_only_explicit_false_outside_visible_window_counts_as_failure(extra):
    view = toolkit.RunResult(text="Summary").lineage()
    visible = tuple(
        {
            "step_id": str(i),
            "title": "step",
            "summary": "recorded",
            "evidence": {"ok": i != 11},
        }
        for i in range(12)
    )
    hidden = (
        {"step_id": "unknown", **extra},
        {"step_id": "retry", "evidence": {"ok": False}},
        {"step_id": "failed", "evidence": {"ok": False}},
    )
    lines = replace(view, steps=visible + hidden).render().splitlines()
    assert lines[-3:] == [
        "- step: recorded [11]",
        "3 more steps; retrieve evidence by execution_id.",
        "2 failures outside this view: retry, failed",
    ]


def test_hidden_failure_sample_uses_first_three_failures_in_recorded_order():
    events = tuple(
        {"id": f"call-{i}", "name": "quote", "ok": i not in {10, 12, 14, 15, 16}}
        for i in range(17)
    )
    view = toolkit.RunResult(
        execution_id="root", text="Observed", tool_events=events
    ).lineage()
    assert view.render().splitlines()[-3:] == [
        "- quote: failed [call-10]",
        "6 more steps; retrieve evidence by execution_id.",
        "4 failures outside this view: call-12, call-14, call-15",
    ]
    assert view.steps[-1]["step_id"] == "call-16"

"""RunResult.lineage through the public API, with synthetic Tokyo records only."""

import json

import pytest
import agentic_systems as toolkit


def test_default_record_round_trips_the_public_v2_envelope():
    run = toolkit.RunResult(
        execution_id="order",
        data={"total": 26460, "shop": "東京"},
        meta={"input": {"units": 6, "item": "パン"}},
    )
    report = run.lineage()
    assert report.tags == () and report.steps == tuple(report.steps)
    assert json.loads(json.dumps(report.to_dict())) == {
        "schema_version": "agentic_systems.lineage.v2",
        "execution_id": "order",
        "name": "run",
        "goal": "",
        "tags": [],
        "metadata": {},
        "ok": True,
        "status": "completed",
        "question": '{"units": 6, "item": "パン"}',
        "answer": '{"total": 26460, "shop": "東京"}',
        "usage": {},
        "validation": None,
        "steps": [
            {
                "step_id": "order",
                "kind": "execution",
                "title": "default",
                "summary": "completed",
                "source": "python-runtime",
                "why": "Recorded execution evidence",
                "evidence": {
                    "ok": True,
                    "data": {"total": 26460, "shop": "東京"},
                    "errors": [],
                },
            }
        ],
    }


def test_explicit_report_metadata_and_routing_are_independent_of_the_input():
    tags = ["Tokyo", "bakery"]
    meta = {"context": {"order": 7}}
    run = toolkit.RunResult(
        execution_id="order-7",
        mode="sequence",
        engine="fixture",
        data={"total": 26460},
        usage={"requests": 2},
        validation={"ok": True, "issues": []},
        meta={
            "name": "Price",
            "input": "not the question",
            "graph_node": "pricing",
            "next": "budget",
        },
        text="Price checked",
    )
    report = run.lineage(
        name="review",
        goal="Check budget",
        question="How much?",
        tags=tags,
        metadata=meta,
    )
    tags.reverse()
    meta["context"]["order"] = 99
    run.usage["requests"] = 42
    run.validation["issues"].append({"message": "later"})
    assert (report.name, report.goal, report.question, report.answer) == (
        "review",
        "Check budget",
        "How much?",
        "Price checked",
    )
    assert report.tags == ("Tokyo", "bakery")
    assert report.metadata == {"context": {"order": 7}}
    assert report.usage == {"requests": 2} and report.validation == {
        "ok": True,
        "issues": [],
    }
    assert report.steps == (
        {
            "step_id": "order-7",
            "kind": "execution",
            "title": "Price",
            "summary": "Price checked",
            "source": "fixture",
            "why": "Recorded execution evidence",
            "evidence": {"ok": True, "data": {"total": 26460}, "errors": []},
        },
        {
            "step_id": "order-7:decision",
            "kind": "decision",
            "title": "Next node",
            "summary": "budget",
            "source": "pricing",
            "why": "Recorded graph routing result",
            "evidence": {"next": "budget"},
        },
    )
    assert run.lineage(question="").question == ""


def test_walk_keeps_root_actions_models_and_leaves_but_collapses_wrappers():
    def node(label, kind, *children):
        return toolkit.RunResult(
            execution_id=label, mode=label, meta={"kind": kind}, children=children
        )

    tree = node(
        "root",
        "system",
        node(
            "internal",
            "agent",
            node("a", "action", node("price", "node")),
            node("m", "model", node("check", "node")),
        ),
        node("done", "node"),
    )
    assert [(s["step_id"], s["title"]) for s in tree.lineage().steps] == [
        ("root", "root"),
        ("a", "a"),
        ("price", "price"),
        ("m", "m"),
        ("check", "check"),
        ("done", "done"),
    ]


def test_paused_and_failed_envelopes_retain_status_and_failure_evidence():
    paused = toolkit.RunResult(
        execution_id="hold",
        status="paused",
        interrupts=[{"q": "approve"}],
        continuation={"step": 1},
    )
    assert paused.lineage().status == "paused"
    run = toolkit.RunResult(
        execution_id="denied", ok=False, errors=({"code": "budget"},)
    )
    report = run.lineage()
    assert report.status == "failed" and report.ok is False
    assert report.steps[0]["summary"] == "failed"
    assert report.steps[0]["evidence"] == {
        "ok": False,
        "data": {},
        "errors": [{"code": "budget"}],
    }
    assert report.question == "null"


def test_text_limits_use_characters_and_keep_complete_original():
    text = "あ" * 200 + "b" * 200 + "!"
    run = toolkit.RunResult(text=text, data={"fallback": True})
    report = run.lineage()
    assert report.steps[0]["summary"] == "あ" * 200
    assert report.answer == "あ" * 200 + "b" * 200
    assert run.text == text


def history(*attempts):
    return (
        toolkit.RunResult(
            execution_id="quote",
            engine="fixture",
            meta={"scheduler_execution": {"attempt_history": list(attempts)}},
        )
        .lineage()
        .steps[1:]
    )


def test_one_completed_attempt_is_implicit_but_multiple_completions_are_not():
    first = {"number": 1, "status": "completed"}
    assert history(first) == ()
    assert [
        step["step_id"] for step in history(first, {"number": 2, "status": "completed"})
    ] == ["quote:attempt:1", "quote:attempt:2"]


def test_single_failure_keeps_scheduler_error_even_without_result():
    steps = history({"number": 3, "status": "failed", "error": {"code": "capacity"}})
    assert steps == (
        {
            "step_id": "quote:attempt:3",
            "kind": "attempt",
            "title": "Actor attempt 3",
            "summary": "failed",
            "source": "fixture",
            "why": "Observed scheduler attempt; retries retain prior evidence",
            "evidence": {"ok": False, "usage": {}, "errors": {"code": "capacity"}},
        },
    )
    assert history({"number": 1, "status": "cancelled"})[0]["evidence"] == {
        "ok": False,
        "usage": {},
        "errors": [],
    }


def test_retry_keeps_each_attempt_usage_and_prefers_recorded_result_errors():
    steps = history(
        {
            "number": 1,
            "status": "failed",
            "error": {"code": "fallback"},
            "result": {"usage": {"requests": 1}, "errors": [{"code": "declined"}]},
        },
        {
            "number": 2,
            "status": "completed",
            "result": {"usage": {"requests": 2}, "errors": []},
        },
    )
    assert [(s["summary"], s["evidence"]) for s in steps] == [
        (
            "failed",
            {"ok": False, "usage": {"requests": 1}, "errors": [{"code": "declined"}]},
        ),
        ("completed", {"ok": True, "usage": {"requests": 2}, "errors": []}),
    ]


@pytest.mark.parametrize("limit", [-1, True, False, None, 1.5, "1"])
def test_tool_row_budget_must_be_a_nonnegative_integer(limit):
    with pytest.raises(ValueError) as raised:
        toolkit.RunResult().lineage(max_tool_rows=limit)
    assert str(raised.value) == "max_tool_rows must be nonnegative"


def test_tool_projection_limits_every_nested_list_and_never_changes_the_receipt():
    output = {
        "price": [{"parts": [1, 2, 3, 4]}, 2, 3, 4],
        "other": {"items": ["a", "b", "c", "d"]},
        "unit": "piece",
    }
    run = toolkit.RunResult(
        tool_events=[{"id": "q", "name": "quote", "output": output}]
    )
    before = run.evidence()

    def projected(**kwargs):
        return run.lineage(**kwargs).steps[1]["evidence"]["output"]

    assert projected() == {
        "price": [{"parts": [1, 2, 3]}, 2, 3],
        "other": {"items": ["a", "b", "c"]},
        "unit": "piece",
    }
    assert projected(max_tool_rows=1) == {
        "price": [{"parts": [1]}],
        "other": {"items": ["a"]},
        "unit": "piece",
    }
    assert projected(max_tool_rows=0) == {
        "price": [],
        "other": {"items": []},
        "unit": "piece",
    }
    assert projected(max_tool_rows=4) == output
    assert run.evidence() == before


def test_decision_and_tool_events_keep_ids_order_and_failure_details():
    run = toolkit.RunResult(
        execution_id="branch",
        ok=False,
        meta={"next": "reject"},
        tool_events=[
            {"id": "q", "name": "quote", "output": {"total": 26460}},
            {
                "id": "b",
                "name": "check_budget",
                "ok": False,
                "error": {"code": "limit"},
                "output": {"allowed": False},
            },
        ],
    )
    assert run.lineage().steps[1:] == (
        {
            "step_id": "branch:decision",
            "kind": "decision",
            "title": "Next node",
            "source": "graph",
            "summary": "reject",
            "why": "Recorded graph routing result",
            "evidence": {"next": "reject"},
        },
        {
            "step_id": "q",
            "kind": "tool",
            "title": "quote",
            "summary": "completed",
            "source": "quote",
            "why": "Recorded Tool event",
            "evidence": {"ok": True, "output": {"total": 26460}, "error": None},
        },
        {
            "step_id": "b",
            "kind": "tool",
            "title": "check_budget",
            "summary": "failed",
            "source": "check_budget",
            "why": "Recorded Tool event",
            "evidence": {
                "ok": False,
                "output": {"allowed": False},
                "error": {"code": "limit"},
            },
        },
    )


def test_previews_bound_large_payloads_and_redact_sensitive_fields():
    payload = {"text": "日" * 500, "access_token": "synthetic-marker"}
    run = toolkit.RunResult(
        data=payload,
        meta={"input": payload},
        tool_events=[
            {
                "id": "q",
                "name": "quote",
                "output": payload,
                "error": {"password": "synthetic-marker"},
                "ok": False,
            }
        ],
    )
    report = run.lineage(metadata={"authorization": "synthetic-marker"})
    preview = {"preview": '{"text":"' + "日" * 391, "omitted": True}
    assert json.loads(report.question) == json.loads(report.answer) == preview
    assert (
        report.steps[0]["evidence"]["data"]
        == report.steps[1]["evidence"]["output"]
        == preview
    )
    assert report.steps[1]["evidence"]["error"] == {"password": "[REDACTED]"}
    assert "synthetic-marker" not in json.dumps(report.to_dict())


def test_routing_and_attempts_survive_an_omitted_intermediate_execution():
    middle = toolkit.RunResult(
        execution_id="router",
        meta={
            "kind": "node",
            "scheduler_execution": {
                "attempt_history": [
                    {"number": 1, "status": "failed", "error": {"code": "temporary"}},
                    {"number": 2, "status": "completed"},
                ]
            },
            "next": "payment",
        },
        tool_events=[
            {"id": "event", "name": "check_budget", "output": {"allowed": True}}
        ],
        children=(toolkit.RunResult(execution_id="payment"),),
    )
    report = toolkit.RunResult(execution_id="root", children=(middle,)).lineage()
    assert [s["step_id"] for s in report.steps] == [
        "root",
        "router:attempt:1",
        "router:attempt:2",
        "router:decision",
        "event",
        "payment",
    ]
    assert report.explain()["steps"] == list(report.steps)
    assert report.to_dict()["steps"] == list(report.steps)


def test_nested_evidence_previews_preserve_omission_signals():
    issue = {"detail": "x" * 500}
    run = toolkit.RunResult(
        ok=False,
        errors=[issue],
        meta={
            "scheduler_execution": {
                "attempt_history": [
                    {"status": "failed", "number": 1, "result": {"errors": [issue]}}
                ]
            }
        },
        tool_events=[{"id": "failure", "name": "charge", "ok": False, "error": issue}],
    )
    execution, attempt, tool = run.lineage().steps
    for step, key in [(execution, "errors"), (attempt, "errors"), (tool, "error")]:
        preview = step["evidence"][key]
        assert preview["omitted"] is True and len(preview["preview"]) == 400

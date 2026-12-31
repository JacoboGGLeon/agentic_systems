"""Public trace views retain ordering, limits and safe evidence."""

import json

import pytest

import agentic_systems as toolkit


@pytest.mark.parametrize("limit", [True, False, 0, -1, 1.0, "1", None])
def test_compact_step_budget_requires_a_positive_integer(limit):
    with pytest.raises(ValueError, match="^max_steps must be a positive integer$"):
        toolkit.RunResult().trace("compact", max_steps=limit)


@pytest.mark.parametrize(
    ("limit", "expected"),
    [
        (1, ["quote"]),
        (2, ["quote", "budget"]),
        (3, ["tokyo", "quote", "budget"]),
        (4, ["tokyo", "bakery", "quote", "budget"]),
        (8, ["tokyo", "bakery", "quote", "budget"]),
    ],
)
def test_nested_failures_get_priority_but_display_in_tree_order(limit, expected):
    quote = toolkit.RunResult(
        execution_id="quote",
        parent_execution_id="bakery",
        ok=False,
        meta={"name": "quote"},
    )
    bakery = toolkit.RunResult(
        execution_id="bakery", parent_execution_id="tokyo", children=(quote,)
    )
    budget = toolkit.RunResult(
        execution_id="budget",
        parent_execution_id="tokyo",
        ok=False,
        meta={"name": "check_budget"},
    )
    root = toolkit.RunResult(
        execution_id="tokyo", children=(bakery, budget), meta={"name": "Tokyo"}
    )
    before = root.evidence()
    compact = root.trace(max_steps=limit)
    steps = compact["steps"]
    assert [step["execution_id"] for step in steps] == expected
    assert compact["omitted_steps"] == 4 - len(expected)
    assert compact["ok"] is True and compact["status"] == "completed"
    assert next(step for step in steps if step["execution_id"] == "quote") == {
        "execution_id": "quote",
        "parent_execution_id": "bakery",
        "name": "quote",
        "ok": False,
    }
    if "bakery" in expected:
        assert steps[1]["name"] is None
    assert root.evidence() == before


@pytest.mark.parametrize("length", [400, 401])
def test_data_and_errors_bound_unicode_independently_after_redaction(length):
    def sized(size, wrap):
        payload = wrap("")
        remaining = size - len(json.dumps(payload, separators=(",", ":")))
        return wrap("\u6771" * remaining)

    data = sized(length, lambda text: {"city": text})
    errors = sized(801 - length, lambda text: [{"message": text}])
    run = toolkit.RunResult(
        ok=False,
        data=data,
        errors=tuple(errors),
        raw_responses=({"api_key": "fixture-only"},),
    )
    compact = run.trace()
    for field, original in (("data", data), ("errors", errors)):
        encoded = json.dumps(original, ensure_ascii=False, separators=(",", ":"))
        assert compact[field] == (
            original
            if len(encoded) == 400
            else {"preview": encoded[:400], "omitted": True}
        )
    assert "raw_responses" not in compact
    full = run.trace("full", max_steps=0)
    assert full["data"] == data and full["errors"] == errors
    assert full["raw_responses"] == [{"api_key": "[REDACTED]"}]
    assert "fixture-only" not in json.dumps(full)


def test_paused_compact_view_is_detached_and_full_preserves_continuation():
    run = toolkit.RunResult(
        execution_id="review",
        status="paused",
        data={"items": [6]},
        interrupts=({"id": "approval"},),
        continuation={"step": 2},
    )
    before = run.to_dict()
    view = run.trace()
    assert view["status"] == "paused" and view["ok"] is True
    assert "continuation" not in view and "interrupts" not in view
    view["data"]["items"].clear()
    view["steps"][0]["name"] = "modified"
    assert run.trace("full", max_steps=False) == before
    assert run.trace()["data"] == {"items": [6]}

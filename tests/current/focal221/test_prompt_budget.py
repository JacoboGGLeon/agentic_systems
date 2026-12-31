"""Bounded prompt context keeps recorded evidence in order and safe to share."""

from dataclasses import replace
import json

import pytest

import agentic_systems as toolkit


def test_prompt_reserves_late_failure_skips_oversize_and_restores_recorded_order():
    early = {"step_id": "z", "evidence": {"ok": True}}
    late = {"step_id": "a", "evidence": {"ok": False}}
    large = {"step_id": "large", "summary": "x" * 1000}
    other = {"step_id": "b", "evidence": {"ok": True}}
    view = replace(
        toolkit.RunResult(execution_id="tokyo", ok=False, text="x" * 400).lineage(),
        steps=(large, early, other, late),
    )
    expected = {
        "ok": False,
        "steps": [early, late],
        "omitted_steps": 2,
        "failed_steps": 1,
        "execution_id": "tokyo",
    }
    budget = len(json.dumps(expected, separators=(",", ":")))
    exact = view.to_prompt_context(max_chars=budget)
    assert len(exact) == budget
    assert json.loads(exact) == expected
    smaller = json.loads(view.to_prompt_context(max_chars=budget - 1))
    assert smaller == {**expected, "steps": [late], "omitted_steps": 3}


def test_prompt_checks_nested_evidence_at_serialization_time():
    view = toolkit.RunResult(execution_id="tokyo", text="\u6771\u4eac").lineage()
    data = view.steps[0]["evidence"]["data"]
    data.update(api_key="synthetic-only", quantity=6)
    prompt = view.to_prompt_context()
    assert "synthetic-only" not in prompt
    assert "\u6771\u4eac" in prompt
    assert json.loads(prompt)["steps"][0]["evidence"]["data"] == {
        "api_key": "[REDACTED]",
        "quantity": 6,
    }
    assert data["api_key"] == "synthetic-only"
    data["quantity"] = float("inf")
    with pytest.raises(TypeError):
        view.to_prompt_context()

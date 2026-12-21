"""Evidence boundaries for composition and Pydantic state snapshots."""
from datetime import date
import math
import re

from pydantic import BaseModel, field_serializer
import pytest

from agentic_systems import RunResult
from agentic_systems._results import result, snapshot


def test_parallel_result_links_copies_without_promoting_a_branch_output():
    first = RunResult(execution_id="first", parent_execution_id="previous",
                      text="first", final={"value": 1}, usage={"requests": 2})
    last = RunResult(execution_id="last", engine="external",
                     text="last", final={"value": 2}, usage={"requests": 3})
    parent = result("fanout", "parallel", {"merged": [1, 2]}, children=(first, last))

    assert re.fullmatch(r"run-[0-9a-f]{32}", parent.execution_id)
    assert parent.engine == "python-runtime"
    assert parent.text == "" and parent.final is None
    assert parent.usage == {"requests": 5}
    assert "allowed_error_ids" not in parent.meta
    assert [child.execution_id for child in parent.children] == ["first", "last"]
    assert all(child.parent_execution_id == parent.execution_id for child in parent.children)
    assert first.parent_execution_id == "previous" and last.parent_execution_id is None
    assert parent.children[-1].final == {"value": 2}
    assert RunResult(**parent.evidence()).evidence() == parent.evidence()


def test_only_explicitly_tolerated_failures_propagate_permission_to_parent():
    accepted = RunResult(execution_id="accepted", ok=False, errors=({"code": "retry"},),
                         meta={"allowed_error_ids": ["accepted"]})
    healthy = RunResult(execution_id="healthy")
    failed = RunResult(execution_id="failed", ok=False, errors=({"code": "fatal"},))

    tolerated = result("group", "sequence", {}, children=(accepted, healthy))
    assert tolerated.meta["allowed_error_ids"] == sorted(["accepted", tolerated.execution_id])
    mixed = result("group", "sequence", {}, children=(accepted, failed))
    assert mixed.meta["allowed_error_ids"] == ["accepted"]
    assert mixed.errors == accepted.errors + failed.errors
    own_error = result("group", "sequence", {}, children=(accepted,), error=ValueError("stop"))
    assert own_error.meta["allowed_error_ids"] == ["accepted"]


class Schedule(BaseModel):
    start: date
    end: date = date(2030, 1, 2)
    note: str | None = None
    score: float | None = None

    @field_serializer("score", when_used="json-unless-none")
    def serialize_score(self, value: float) -> float | None:
        return value if math.isfinite(value) else None


def test_snapshot_serializes_supplied_and_default_fields_and_preserves_explicit_null():
    schedule = Schedule(start=date(2030, 1, 1), note=None)
    assert snapshot(schedule) == {"start": "2030-01-01", "end": "2030-01-02", "note": None}


def test_snapshot_rejects_nonfinite_model_fields_before_json_can_turn_them_into_null():
    schedule = Schedule(start=date(2030, 1, 1), score=float("inf"))
    assert schedule.model_dump(mode="json")["score"] is None
    with pytest.raises(TypeError, match="finite JSON"):
        snapshot(schedule)

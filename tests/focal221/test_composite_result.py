"""Evidence for composed runs, built without providers or external services."""

from uuid import UUID

import pytest
from pydantic import BaseModel

import agentic_systems as toolkit
from agentic_systems._results import result


class Order(BaseModel):
    quantity: int
    note: str | None = None


@pytest.mark.parametrize("kind", ["sequence", "parallel"])
def test_empty_composition_has_no_promoted_output(kind):
    state = {"orders": [Order(quantity=6), Order(quantity=2, note=None)]}
    parent = result("Tokyo", kind, state, region="local")
    state["orders"].clear()
    assert parent.ok is True and parent.status == "completed"
    assert parent.text == "" and parent.final is None
    assert parent.children == () and parent.errors == () and parent.usage == {}
    assert parent.meta == {"kind": kind, "name": "Tokyo", "region": "local"}
    assert parent.data == {"orders": [{"quantity": 6}, {"quantity": 2, "note": None}]}
    parsed = UUID(parent.execution_id.removeprefix("run-"))
    assert parsed.version == 4 and parent.execution_id == "run-" + parsed.hex


@pytest.mark.parametrize("kind", ["sequence", "parallel"])
def test_promotion_and_usage_follow_composition_kind(kind):
    quote = toolkit.RunResult(
        execution_id="quote",
        parent_execution_id="previous",
        text="price",
        final={"cents": 26460},
        usage={"calls": 2, "duration": 0.5, "debug": True, "label": "quote", "zero": 0},
    )
    budget = toolkit.RunResult(
        execution_id="budget",
        text="approved",
        final={"allowed": True},
        usage={
            "calls": 3,
            "duration": 1.25,
            "label": None,
            "tokens": 4,
            "debug": False,
        },
    )
    parent = result(
        "bakery", kind, {"total": 26460}, children=(quote, budget), currency="JPY"
    )
    assert parent.ok is True
    assert parent.text == ("approved" if kind == "sequence" else "")
    assert parent.final == ({"allowed": True} if kind == "sequence" else None)
    assert parent.usage == {"calls": 5, "duration": 1.75, "tokens": 4, "zero": 0}
    assert parent.meta == {"name": "bakery", "kind": kind, "currency": "JPY"}
    assert [c.execution_id for c in parent.children] == ["quote", "budget"]
    assert all(c.parent_execution_id == parent.execution_id for c in parent.children)
    assert (
        quote.parent_execution_id == "previous" and budget.parent_execution_id is None
    )
    assert toolkit.RunResult(**parent.evidence()).evidence() == parent.evidence()


@pytest.mark.parametrize("children", [(), (toolkit.RunResult(execution_id="ok"),)])
def test_local_exception_is_sufficient_for_failure(children):
    parent = result(
        "order",
        "sequence",
        {},
        children=children,
        error=ValueError("quantity must be positive"),
    )
    assert parent.ok is False and parent.status == "failed"
    assert parent.errors == (
        {"code": "ValueError", "message": "quantity must be positive"},
    )
    assert "allowed_error_ids" not in parent.meta


@pytest.mark.parametrize("local_failure", [False, True])
@pytest.mark.parametrize("accept_second", [False, True])
def test_error_order_and_scope_survive_composition(local_failure, accept_second):
    def failed(identity, allowed):
        return toolkit.RunResult(
            execution_id=identity,
            ok=False,
            errors=({"code": identity},),
            meta={"allowed_error_ids": [identity]} if allowed else {},
        )

    children = (
        failed("quote", True),
        failed("budget", accept_second),
        toolkit.RunResult(execution_id="receipt"),
    )
    error = RuntimeError("halt") if local_failure else None
    parent = result("order", "sequence", {}, children=children, error=error)
    assert parent.ok is False
    own = ({"code": "RuntimeError", "message": "halt"},) if local_failure else ()
    assert parent.errors == own + ({"code": "quote"}, {"code": "budget"})
    allowed = ["quote"]
    if accept_second:
        allowed.append("budget")
        if not local_failure:
            allowed.append(parent.execution_id)
    assert parent.meta["allowed_error_ids"] == sorted(allowed)
    assert parent.check_invariants().ok


def test_silent_child_failure_and_successful_child_are_not_interchangeable():
    failed = toolkit.RunResult(execution_id="failed", ok=False)
    healthy = toolkit.RunResult(execution_id="healthy", ok=True)
    parent = result("order", "sequence", {}, children=(failed, healthy))
    assert parent.ok is False and parent.errors == ()
    assert "allowed_error_ids" not in parent.meta


def test_tolerated_error_on_success_is_visible_without_invalidating_parent():
    accepted = toolkit.RunResult(
        execution_id="quote",
        errors=({"code": "retry"},),
        meta={"allowed_error_ids": ["quote", "prior"]},
    )
    parent = result("order", "sequence", {}, children=(accepted,))
    assert parent.ok is True
    assert parent.errors == accepted.errors
    assert parent.meta["allowed_error_ids"] == sorted(
        ["prior", "quote", parent.execution_id]
    )
    assert parent.check_invariants().ok
    assert accepted.meta["allowed_error_ids"] == ["quote", "prior"]


def test_inherited_permission_without_errors_does_not_grant_parent_permission():
    child = toolkit.RunResult(
        execution_id="quote", meta={"allowed_error_ids": ["prior"]}
    )
    parent = result("order", "sequence", {}, children=(child,))
    assert parent.meta["allowed_error_ids"] == ["prior"]
    assert parent.errors == () and parent.ok is True

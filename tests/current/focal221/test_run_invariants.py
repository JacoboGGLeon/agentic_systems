"""Public integrity reports over synthetic execution trees."""

import pytest
import agentic_systems as toolkit


def assert_report(run, *issues):
    before = run.evidence()
    expected = {
        "ok": not issues,
        "issues": [{"code": code, "path": path} for code, path in issues],
    }
    assert run.check_invariants().to_dict() == expected
    assert run.evidence() == before
    assert toolkit.RunResult(**before).check_invariants().to_dict() == expected


def test_root_allowance_is_scoped_to_the_named_run():
    def child(name):
        return toolkit.RunResult(
            execution_id=name,
            parent_execution_id="tokyo",
            errors=({"code": "declined"},),
            meta={"allowed_error_ids": [name]},
        )

    root = toolkit.RunResult(
        execution_id="tokyo",
        children=(child("quote"), child("budget")),
        meta={"allowed_error_ids": ["quote"]},
    )
    assert_report(root, ("success_with_failed_evidence", "budget"))


@pytest.mark.parametrize(
    "accepted,valid", [(["quote", "budget"], True), (["quote"], False), ([], False)]
)
def test_expected_failures_belong_to_the_immediate_parent(accepted, valid):
    children = tuple(
        toolkit.RunResult(
            execution_id=name,
            parent_execution_id="bakery",
            ok=False,
            errors=({"code": "failed"},),
        )
        for name in ("quote", "budget")
    )
    bakery = toolkit.RunResult(
        execution_id="bakery",
        parent_execution_id="tokyo",
        children=children,
        meta={"expected_failure_ids": accepted},
    )
    root = toolkit.RunResult(
        execution_id="tokyo",
        children=(bakery,),
        meta={"expected_failure_ids": ["quote", "budget"]},
    )
    if valid:
        assert_report(root)
    else:
        assert_report(root, ("success_with_failed_evidence", "bakery"))


def test_allowed_error_does_not_exempt_tree_structure_or_accounting():
    child = toolkit.RunResult(
        execution_id="quote", ok=False, parent_execution_id="other"
    )
    root = toolkit.RunResult(
        execution_id="tokyo",
        children=(child,),
        usage={"cost": -0.5},
        meta={"allowed_error_ids": ["tokyo"]},
    )
    assert_report(root, ("parent_mismatch", "quote"), ("negative_usage", "tokyo"))


@pytest.mark.parametrize("values", [[-1], [-0.25], [-1, -2]])
def test_negative_counters_emit_one_issue_for_the_offending_node(values):
    child = toolkit.RunResult(
        execution_id="quote",
        parent_execution_id="tokyo",
        usage={"requests": 0, **{str(i): v for i, v in enumerate(values)}},
    )
    assert_report(
        toolkit.RunResult(execution_id="tokyo", children=(child,)),
        ("negative_usage", "quote"),
    )


def test_zero_counters_and_metadata_are_not_negative_usage():
    assert_report(
        toolkit.RunResult(
            usage={
                "tokens": 0,
                "cost": 0.0,
                "cached": False,
                "label": "-1",
                "optional": None,
            }
        )
    )


def test_duplicate_ids_across_siblings_use_separate_run_and_event_namespaces():
    def child():
        return toolkit.RunResult(
            execution_id="quote",
            parent_execution_id="tokyo",
            tool_events=({"id": "quote", "name": "price"},),
        )

    assert_report(
        toolkit.RunResult(execution_id="tokyo", children=(child(), child())),
        ("duplicate_execution_id", "quote"),
        ("inconsistent_tool_event", "quote"),
    )


@pytest.mark.parametrize("ok", [True, False])
def test_tool_error_is_inconsistent_only_for_successful_event(ok):
    event = {"id": "call", "name": "quote", "ok": ok, "error": {"code": "unavailable"}}
    run = toolkit.RunResult(execution_id="tokyo", ok=False, tool_events=(event,))
    if ok:
        assert_report(run, ("inconsistent_tool_event", "call"))
    else:
        assert_report(run)


def test_tolerated_child_failure_does_not_hide_parents_own_error():
    child = toolkit.RunResult(
        execution_id="quote", parent_execution_id="tokyo", ok=False
    )
    root = toolkit.RunResult(
        execution_id="tokyo",
        children=(child,),
        meta={"expected_failure_ids": ["quote"]},
        errors=({"code": "other"},),
    )
    assert_report(root, ("success_with_failed_evidence", "tokyo"))


def test_wrong_parent_is_reported_at_child_even_if_both_succeeded():
    child = toolkit.RunResult(execution_id="quote", parent_execution_id="stale")
    root = toolkit.RunResult(execution_id="tokyo", children=(child,))
    assert_report(root, ("parent_mismatch", "quote"))


def test_execution_id_collision_across_branches_has_no_event_issue():
    def branch(name):
        child = toolkit.RunResult(execution_id="shared", parent_execution_id=name)
        return toolkit.RunResult(
            execution_id=name, parent_execution_id="tokyo", children=(child,)
        )

    root = toolkit.RunResult(
        execution_id="tokyo", children=(branch("quote"), branch("budget"))
    )
    assert_report(root, ("duplicate_execution_id", "shared"))

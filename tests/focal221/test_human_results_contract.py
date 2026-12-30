"""Business summaries should stay useful and bounded even for nested runs."""

import json

import pytest

import agentic_systems as toolkit


def test_environment_prefers_owned_observations_over_saved_history():
    def observation(name, owner, kind, payload):
        return toolkit.RunResult(
            meta={"name": name, "owner_name": owner, "owner_kind": kind}, data=payload
        )

    day = toolkit.RunResult(
        execution_id="episode",
        meta={"name": "Tokyo", "kind": "environment", "input": "internal"},
        children=(
            observation("observe", "Tokyo", "environment", {"row": {"units": 6}}),
            observation("observe", "other", "environment", {"row": "another day"}),
            observation("observe", "Tokyo", "eval", {"row": "another kind"}),
            observation("observe", "Tokyo", "environment", {}),
            observation("update", "Tokyo", "environment", {"row": "not observed"}),
            observation("observe", "Tokyo", "environment", {"row": {"units": 0}}),
        ),
        data={
            "summary": {"processed": 2},
            "history": [{"record": "stale"}],
            "outputs": [26460, 0],
            "debug": "omit",
        },
    )
    assert day.human_results().splitlines() == [
        "Tokyo: COMPLETED",
        "Execution: episode",
        'Input: {"records_observed":[{"units":6},{"units":0}]}',
        'Output: {"outputs":[26460,0],"summary":{"processed":2}}',
        "Process:",
        "- No business operation recorded.",
    ]


def test_eval_includes_missing_inputs_as_null_and_only_reportable_totals():
    cases = [
        {"input": {"price": 0}, "expected": "hidden"},
        {"result": "hidden"},
        {"input": False},
    ]
    result = toolkit.RunResult(
        data={"cases": cases, "failed": 1, "total": 3, "passed": 2, "notes": "hidden"},
        meta={"kind": "eval", "input": "not executed"},
    )
    assert result.human_results().splitlines()[2:4] == [
        'Input: {"cases_executed":[{"price":0},null,false]}',
        'Output: {"total":3,"passed":2,"failed":1}',
    ]


@pytest.mark.parametrize(
    "kind,field",
    [
        ("environment", "summary"),
        ("environment", "outputs"),
        ("eval", "total"),
        ("eval", "passed"),
        ("eval", "failed"),
    ],
)
def test_sparse_summary_does_not_fabricate_missing_fields(kind, field):
    result = toolkit.RunResult(data={field: 0, "other": "omit"}, meta={"kind": kind})
    assert json.loads(
        result.human_results().splitlines()[3].removeprefix("Output: ")
    ) == {field: 0}


def test_mixed_operations_use_failure_priority_then_original_order():
    first = toolkit.RunResult(meta={"kind": "agent", "name": "price"})
    middle = toolkit.RunResult(meta={"kind": "system", "name": "receipt"})
    last = toolkit.RunResult(ok=False, meta={"kind": "node", "name": "budget"})
    result = toolkit.RunResult(
        ok=False,
        children=(first, middle, last),
        tool_events=[
            {
                "id": "a",
                "name": "notify",
                "ok": False,
                "output": {"sent": True},
                "error": {"code": "offline"},
            }
        ],
        meta={"next": "review"},
    )
    assert result.human_results(max_steps=3).split("Process:\n")[1].splitlines() == [
        "- Agent price: completed",
        "- Step budget: failed",
        '- Tool notify: failed -> {"code":"offline"}',
        "2 operations omitted; inspect lineage for full evidence.",
    ]


def test_internal_routing_is_hidden_but_child_and_tool_evidence_remain_in_order():
    leaf = toolkit.RunResult(meta={"kind": "node", "tool_name": "mix\ndough"})
    wrapper = toolkit.RunResult(
        meta={"kind": "node", "internal": True, "next": "debug"},
        children=(leaf,),
        tool_events=[
            {"id": "tool", "name": "quote", "output": {"data": {"amount": 26460}}}
        ],
    )
    parent = toolkit.RunResult(
        meta={"name": "route", "kind": "node", "next": "oven"}, children=(wrapper,)
    )
    result = toolkit.RunResult(children=(parent,))
    assert result.human_results().split("Process:\n")[1].splitlines() == [
        "- Step mix dough: completed",
        '- Tool quote: completed -> {"amount":26460}',
        '- Decision route -> "oven"',
    ]


def test_tool_failure_is_not_duplicated_as_a_generic_leaf_failure():
    child = toolkit.RunResult(
        ok=False,
        meta={"name": "external"},
        tool_events=[
            {"id": "fail", "name": "pay", "ok": False, "error": {"detail": "declined"}}
        ],
    )
    parent = toolkit.RunResult(ok=False, children=(child,), meta={"name": "wrapper"})
    result = toolkit.RunResult(ok=False, children=(parent,))
    assert (
        result.human_results().split("Process:\n")[1]
        == '- Tool pay: failed -> {"detail":"declined"}'
    )


def test_false_input_is_recorded_single_attempt_is_implicit_and_evidence_stays_detached():
    result = toolkit.RunResult(
        execution_id="tokyo",
        meta={
            "tool_name": "quote",
            "input": False,
            "scheduler_execution": {
                "attempt_history": [{"number": 1, "status": "completed"}]
            },
        },
        tool_events=[
            {
                "id": "a",
                "name": "quote",
                "output": {"data": {"label": "パン", "amount": 0}, "origin": "Tokyo"},
            }
        ],
    )
    before = result.evidence()
    assert result.human_results().splitlines() == [
        "quote: COMPLETED",
        "Execution: tokyo",
        "Input: false",
        "Output: {}",
        "Process:",
        '- Tool quote: completed -> {"data":{"label":"パン","amount":0},"origin":"Tokyo"}',
    ]
    assert result.evidence() == before


@pytest.mark.parametrize(
    "budget,capacity", [(256, 24), (259, 24), (260, 25), (2160, 500), (2400, 500)]
)
def test_field_allocation_changes_only_on_whole_character_boundaries(budget, capacity):
    run = toolkit.RunResult(execution_id="id", meta={"input": "日" * 520})
    assert (
        run.human_results(max_chars=budget).splitlines()[2]
        == 'Input: "' + "日" * (capacity - 2) + "…"
    )


def test_projection_redacts_structured_fields_even_if_data_changed_after_construction():
    run = toolkit.RunResult(data={"entry": {}}, meta={"input": {"shop": "東京"}})
    run.data["entry"]["authorization"] = "synthetic-marker"
    assert (
        run.human_results().splitlines()[3]
        == 'Output: {"entry":{"authorization":"[REDACTED]"}}'
    )
    assert run.data["entry"]["authorization"] == "synthetic-marker"

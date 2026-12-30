"""Context/Memory contracts; public data and scoped local helpers only."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import threading

import pytest

import agentic_systems as toolkit
from test_native_adaptation_contracts import diagnostic
from agentic_systems import _context as semantic


def result(label, *, context=None, ok=True):
    return toolkit.RunResult(
        execution_id="synthetic-" + label,
        data={"total_cents": 26460},
        ok=ok,
        meta={} if context is None else {"context": context},
    )


def test_public_fingerprint_is_canonical_compact_ordered_unicode_json():
    first = toolkit.Context({"z": 1, "a": "東京"}, sources=("synthetic-source",))
    second = toolkit.Context({"a": "東京", "z": 1}, sources=("synthetic-source",))
    golden = (
        '{"data":{"a":"東京","z":1},"episodes":[],"lineage":[],'
        '"sources":["synthetic-source"]}'
    ).encode("utf-8")
    assert first.fingerprint == second.fingerprint == hashlib.sha256(golden).hexdigest()


def test_context_constructor_and_all_returned_data_are_detached():
    authored = {"nested": {"values": [1, {"label": "before"}]}}
    context = toolkit.Context(authored, sources=("synthetic-source",))
    before = context.to_dict()
    fingerprint = context.fingerprint
    authored["nested"]["values"].clear()
    returned = context.data
    returned["nested"]["values"][1]["label"] = "edited"
    exported = context.to_dict()
    exported["data"].clear()
    exported["sources"].append("not-a-source")
    exported["episodes"].append({"execution_id": "not-an-episode"})
    exported["lineage"].append({"execution_id": "not-lineage"})
    assert context.to_dict() == before and context.fingerprint == fingerprint
    assert (
        context.sources == ("synthetic-source",)
        and context.episodes == context.lineage == []
    )


@pytest.mark.parametrize(
    "sources", [[], ["synthetic"], ("",), (None,), (1,), ("synthetic", "")]
)
def test_context_rejects_invalid_explicit_source_identifiers(sources):
    with diagnostic(
        TypeError, "Context sources must be a tuple of nonempty source identifiers"
    ):
        toolkit.Context({}, sources=sources)


@pytest.mark.parametrize(
    "data", [[], (), "not-a-dictionary", None, {1: "non-string-key"}]
)
def test_context_rejects_non_dictionary_or_invalid_json_data(data):
    # Values rejected by JSON validation fail before the top-level shape check.
    if isinstance(data, list):
        with diagnostic(TypeError, "Context data must be a JSON dictionary"):
            toolkit.Context(data)
    else:
        with pytest.raises(TypeError):
            toolkit.Context(data)


def test_scope_merge_preserves_data_sources_and_parent_without_implicit_overwrite():
    parent = toolkit.Context(
        {"shared": {"quantity": 6}, "price": 4410},
        sources=("synthetic-parent", "synthetic-shared"),
    )
    local = toolkit.Context(
        {"shared": {"quantity": 6}, "unit": "pieza"},
        sources=("synthetic-shared", "synthetic-local"),
    )
    before = parent.to_dict()
    scoped = semantic._scope_context(parent, local)
    assert scoped.data == {"shared": {"quantity": 6}, "price": 4410, "unit": "pieza"}
    assert scoped.sources == ("synthetic-parent", "synthetic-shared", "synthetic-local")
    assert parent.to_dict() == before and scoped is not parent
    inherited = semantic._scope_context(parent, None)
    assert inherited.to_dict() == before and inherited is not parent


@pytest.mark.parametrize("parent_value,local_value", [(True, 1), (1, 1.0), (0.0, -0.0)])
def test_scope_conflicts_use_typed_json_not_python_scalar_equality(
    parent_value, local_value
):
    parent = toolkit.Context({"value": parent_value})
    local = toolkit.Context({"value": local_value})
    before = parent.to_dict()
    with diagnostic(ValueError, "Conflicting Context key: value"):
        semantic._scope_context(parent, local)
    assert parent.to_dict() == before


def test_scoped_lineage_is_exactly_last_eight_detached_observations():
    parent = toolkit.Context({"quantity": 6})
    observations = [
        {"execution_id": "synthetic-step-" + str(i), "value": i} for i in range(10)
    ]
    scoped = semantic._scope_context(parent, None, lineage=observations)
    assert scoped.lineage == observations[-8:] and len(scoped.lineage) == 8
    observations[-1]["value"] = -1
    returned = scoped.lineage
    returned[0]["value"] = -2
    assert [entry["value"] for entry in scoped.lineage] == list(range(2, 10))
    assert parent.lineage == []


@pytest.mark.parametrize("capacity", [0, -1, True, 1.0, "20", None])
def test_memory_capacity_rejects_non_positive_or_non_integer_declarations(capacity):
    with diagnostic(ValueError, "Memory capacity must be a positive integer"):
        toolkit.Memory(capacity=capacity)


def test_default_memory_retains_exactly_twenty_last_entries_with_monotonic_revisions():
    memory = toolkit.Memory()
    for i in range(21):
        memory.remember(result(str(i)))
    entries = memory.read()
    assert len(entries) == 20
    assert [entry["execution_id"] for entry in entries] == [
        "synthetic-" + str(i) for i in range(1, 21)
    ]
    assert [entry["revision"] for entry in entries] == list(range(2, 22))


def test_minimal_capacity_one_accepts_one_entry_and_evicts_only_oldest():
    memory = toolkit.Memory(capacity=1)
    first, second = result("first"), result("second")
    memory.remember(first)
    assert memory.read()[0]["revision"] == 1
    memory.remember(second)
    assert [entry["execution_id"] for entry in memory.read()] == [second.execution_id]
    assert memory.read()[0]["revision"] == 2


def test_memory_record_schema_revision_context_defaults_and_failure_evidence():
    memory = toolkit.Memory(capacity=3)
    context = {"fingerprint": "synthetic-context", "sources": ["synthetic-menu"]}
    first = result("success", context=context)
    second = result("failed", ok=False)
    memory.remember(first)
    memory.remember(first)
    memory.remember(second)
    entries = memory.read()
    assert len(entries) == 2 and [entry["revision"] for entry in entries] == [1, 2]
    assert all(
        set(entry) == {"execution_id", "revision", "ok", "context", "lineage"}
        for entry in entries
    )
    assert entries[0]["context"] == context and entries[1]["context"] == {}
    assert [entry["ok"] for entry in entries] == [True, False]
    assert entries[0]["lineage"] == json.loads(first.lineage().to_prompt_context())
    assert entries[1]["lineage"] == json.loads(second.lineage().to_prompt_context())


def test_memory_rejects_non_run_result_without_changing_history():
    memory = toolkit.Memory()
    memory.remember(result("before"))
    before = memory.read()
    with diagnostic(TypeError, "Memory remembers public RunResult values"):
        memory.remember({"data": {}, "ok": True})
    assert memory.read() == before


def test_scoped_snapshot_revision_and_entries_refer_to_same_isolated_memory():
    memory = toolkit.Memory()
    memory.remember(result("root"))
    before = memory.read()
    # Caller-bound internal isolation with public Memory operations; not a new
    # public helper API or a universal framework behavior claim.
    with semantic._isolated_memory():
        memory.remember(result("scoped"))
        revision, entries = memory._snapshot()
        assert revision == 2 and [entry["revision"] for entry in entries] == [1, 2]
        assert [entry["execution_id"] for entry in entries] == [
            "synthetic-root",
            "synthetic-scoped",
        ]
    assert memory.read() == before


def test_two_memories_have_disjoint_views_inside_same_scope():
    first, second = toolkit.Memory(), toolkit.Memory()
    first.remember(result("first-root"))
    second.remember(result("second-root"))
    with semantic._isolated_memory():
        first.remember(result("first-local"))
        second.remember(result("second-local"))
        assert [x["execution_id"] for x in first.read()] == [
            "synthetic-first-root",
            "synthetic-first-local",
        ]
        assert [x["execution_id"] for x in second.read()] == [
            "synthetic-second-root",
            "synthetic-second-local",
        ]
    assert [x["execution_id"] for x in first.read()] == ["synthetic-first-root"]
    assert [x["execution_id"] for x in second.read()] == ["synthetic-second-root"]


def test_nested_scope_inherits_parent_view_and_never_commits_back_to_parent_or_root():
    memory = toolkit.Memory()
    memory.remember(result("root"))
    with semantic._isolated_memory():
        memory.remember(result("outer"))
        outer = memory.read()
        with semantic._isolated_memory():
            assert memory.read() == outer
            memory.remember(result("inner"))
            assert [x["execution_id"] for x in memory.read()] == [
                "synthetic-root",
                "synthetic-outer",
                "synthetic-inner",
            ]
        assert memory.read() == outer
    assert [x["execution_id"] for x in memory.read()] == ["synthetic-root"]


def test_concurrent_local_scopes_do_not_share_mutable_memory_views():
    memory = toolkit.Memory()
    memory.remember(result("root"))
    barrier = threading.Barrier(2)

    def observe(label):
        with semantic._isolated_memory():
            memory.remember(result(label))
            barrier.wait(timeout=3)
            return [entry["execution_id"] for entry in memory.read()]

    with ThreadPoolExecutor(max_workers=2) as workers:
        first = workers.submit(observe, "scope-a")
        second = workers.submit(observe, "scope-b")
        assert first.result(timeout=5) == ["synthetic-root", "synthetic-scope-a"]
        assert second.result(timeout=5) == ["synthetic-root", "synthetic-scope-b"]
    assert [entry["execution_id"] for entry in memory.read()] == ["synthetic-root"]


def test_fresh_context_owns_its_history_even_with_inherited_defaults():
    # Use a distinct subclass so no live context or base class is patched.
    # A missing instance field would expose evidence from the class instead.
    class PriorDefaults(toolkit.Context):
        _episodes = '[{"execution_id":"prior-episode"}]'
        _lineage = '[{"execution_id":"prior-run"}]'

    fresh = PriorDefaults({"quantity": 6})
    assert fresh.episodes == []
    assert fresh.lineage == []
    assert fresh.fingerprint == toolkit.Context({"quantity": 6}).fingerprint
    inherited = semantic._scope_context(fresh, None)
    assert inherited.to_dict() == fresh.to_dict()

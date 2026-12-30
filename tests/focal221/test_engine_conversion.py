"""Offline conversion of mixed live results into public RunResult evidence."""

from copy import deepcopy
from uuid import UUID

import pytest

import agentic_systems as toolkit
from agentic_systems._engine.results import RunResult as EngineRun
from agentic_systems._results import _from_engine


class ProviderNode:
    def __init__(self, payload, children=()):
        self.payload = payload
        self.children = children
        self.engine = payload["engine"]
        self.tool_events = payload.get("tool_events", [])
        self.exports = 0

    def to_dict(self):
        self.exports += 1
        return deepcopy(self.payload)


def test_live_children_replace_stale_export_and_keep_separate_usage():
    quote = ProviderNode(
        {
            "execution_id": "quote",
            "engine": "python-runtime",
            "data": {"total_cents": 26460},
            "usage": {"requests": 12, "inference_requests": 9, "tool_calls": 0},
            "tool_events": [{"id": "q1", "name": "quote"}],
        }
    )
    budget = EngineRun(
        execution_id="budget",
        engine="openai-runtime",
        usage={"requests": 3, "inference_requests": 1, "tool_calls": 5},
        data={"limit": 30000},
        parent_execution_id="obsolete",
    )
    root = ProviderNode(
        {
            "engine": "openai-runtime",
            "execution_id": "tokyo",
            "parent_execution_id": "old",
            "children": [{"execution_id": "stale"}],
            "usage": {"requests": 2, "tokens": 42},
        },
        (quote, budget),
    )
    converted = _from_engine(root, parent_id="outer")
    assert root.exports == quote.exports == 1
    assert converted.parent_execution_id == "outer"
    assert converted.usage == {
        "requests": 2,
        "tokens": 42,
        "inference_requests": 2,
        "tool_calls": 0,
    }
    assert [child.execution_id for child in converted.children] == ["quote", "budget"]
    first, second = converted.children
    assert first.parent_execution_id == second.parent_execution_id == "tokyo"
    assert first.usage == {"requests": 12, "inference_requests": 0, "tool_calls": 1}
    assert second.usage == {"requests": 3, "inference_requests": 1, "tool_calls": 0}
    assert first.data == {"total_cents": 26460} and second.data == {"limit": 30000}
    assert budget.parent_execution_id == "obsolete"
    assert root.payload["children"] == [{"execution_id": "stale"}]
    assert quote.payload["usage"]["inference_requests"] == 9
    saved = converted.evidence()
    assert toolkit.RunResult(**saved).evidence() == saved


@pytest.mark.parametrize("missing", [None, ""])
def test_generated_ids_are_canonical_and_link_each_generation(missing):
    def node(*children):
        return ProviderNode(
            {"engine": "python-runtime", "execution_id": missing}, children
        )

    root = _from_engine(node(node(node()), node()))
    first, second = root.children
    (grandchild,) = first.children
    ids = {item.execution_id for item in (root, first, second, grandchild)}
    assert len(ids) == 4
    for identity in ids:
        parsed = UUID(identity.removeprefix("run-"))
        assert parsed.version == 4 and identity == "run-" + parsed.hex
    assert root.parent_execution_id is None
    assert first.parent_execution_id == second.parent_execution_id == root.execution_id
    assert grandchild.parent_execution_id == first.execution_id


@pytest.mark.parametrize("engine", ["python-runtime", "openai-runtime"])
def test_empty_usage_keeps_only_observed_counters(engine):
    result = _from_engine(ProviderNode({"engine": engine}))
    assert result.usage == {"inference_requests": 0, "tool_calls": 0}
    assert result.children == () and result.tool_events == ()


def test_paused_provider_evidence_survives_without_reinvoking_provider():
    node = ProviderNode(
        {
            "engine": "openai-runtime",
            "status": "paused",
            "interrupts": [{"id": "review"}],
            "continuation": {"step": 2},
            "usage": {"inference_requests": 0, "requests": 1},
        }
    )
    result = _from_engine(node)
    reopened = toolkit.RunResult(**result.evidence())
    assert reopened.status == "paused"
    assert reopened.interrupts == ({"id": "review"},)
    assert reopened.continuation == {"step": 2}
    assert reopened.usage == {"inference_requests": 0, "requests": 1, "tool_calls": 0}
    assert node.exports == 1

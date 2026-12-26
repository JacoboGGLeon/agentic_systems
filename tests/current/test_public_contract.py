"""Baseline public surface with the phase 4 extension to Eval targets."""

import inspect
import json
import re
from pathlib import Path

import pytest
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, Send
from pydantic import BaseModel

import agentic_systems as sdk


def test_public_surface():
    reference = Path(__file__).parents[2] / "docs/API_214_SURFACE.md"
    signatures = dict(re.findall(
        r"^```python\n(\w+)(\(.*)$", reference.read_text(encoding="utf-8"), re.M
    ))
    reexports = dict(Graph=StateGraph, START=START, END=END, Command=Command, Send=Send)
    assert len(signatures) == 15
    # Preserve every 2.2 signature; 2.3 adds only the declarative package handle.
    assert len(sdk.__all__) == 22
    assert set(sdk.__all__) == signatures.keys() | reexports.keys() | {"__version__", "SkillPackage"}
    assert str(inspect.signature(sdk.SkillPackage)) == "(path)"
    for name, signature in signatures.items():
        assert str(inspect.signature(getattr(sdk, name))) == signature, name
    for name, original in reexports.items():
        assert getattr(sdk, name) is original


class State(BaseModel):
    value: int


@sdk.tool
def increment(value: int) -> dict:
    return {"value": value + 1}


def graph_for(node):
    graph = sdk.Graph(State)
    graph.add_node("step", node)
    graph.add_edge(sdk.START, "step")
    graph.add_edge("step", sdk.END)
    return graph


def test_execution_and_evidence():
    skill = sdk.skill(name="arithmetic", tools=(increment,))
    actor = sdk.Agent("actor", runtime=sdk.runtime(provider="python-runtime"), skills=(skill,))
    composed = sdk.Agent("counter", graph=graph_for(increment))
    system = sdk.System("workflow", graph=graph_for(composed))
    for unit in (increment, composed, actor, system):
        result = unit.run({"value": 3})
        assert result.ok and result.data == {"value": 4}
        assert result.final == (
            {"value": 4, "ok": True, "tool": "increment"} if unit is actor else {"value": 4}
        )
        assert result.check_invariants().ok
        assert result.evidence() == result.to_dict()
        saved = json.loads(json.dumps(result.evidence(), allow_nan=False))
        restored = sdk.RunResult(**saved)
        assert restored.evidence() == result.evidence()
        assert restored.check_invariants().ok
        if unit is system:
            assert [node.meta["name"] for node in restored.walk()] == [
                "workflow", "step", "counter", "step", "increment"
            ]
            assert sum(len(node.tool_events) for node in restored.walk()) == 1


def test_invalid_construction_and_compile_boundaries():
    graph = graph_for(increment)
    runtime = sdk.runtime(provider="python-runtime")
    for kwargs in ({}, {"graph": graph, "runtime": runtime}):
        with pytest.raises(ValueError, match="Agent needs graph"):
            sdk.Agent("invalid", **kwargs)
    with pytest.raises(TypeError, match="Pass graph"):
        sdk.System("invalid").compile()
    case = {"input": {"value": 3}, "expected": {"ok": True}}
    direct = sdk.Eval("direct", unit=increment, cases=(case,)).compile().run()
    assert direct.ok and direct.usage["tool_calls"] == 1
    skill = sdk.skill(name="arithmetic", tools=(increment,))
    with pytest.raises(TypeError, match="Skill.*explicit Agent"):
        sdk.Eval("unsupported", unit=skill, cases=(case,)).compile()
    with pytest.raises(ValueError, match="records must be a nonempty tuple"):
        sdk.Environment("records", graph=graph, records=[{"value": 3}]).compile()
    with pytest.raises(ValueError, match="Eval needs a nonempty tuple"):
        sdk.Eval("cases", unit=sdk.Agent("counter", graph=graph), cases=[case]).compile()

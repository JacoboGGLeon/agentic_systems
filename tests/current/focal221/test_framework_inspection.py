"""Framework inspection reports option types without evaluating SDK objects."""

import json

import pytest

import agentic_systems as toolkit


class SyntheticHook:
    def __repr__(self):
        raise AssertionError("Inspection must not render hook contents")

    def __call__(self):
        raise AssertionError("Inspection must not invoke hooks")


@pytest.mark.parametrize("name", ["openai-agents", "strands"])
def test_inspection_separates_agent_and_run_types_without_exposing_values(name):
    hook = SyntheticHook()
    framework = toolkit.framework(
        name,
        agent_kwargs={"tag": "synthetic-only", "enabled": False, "hook": hook},
        run_kwargs={"tag": 0, "extras": {"nested": hook}, "optional": None},
    )
    expected = {
        "name": name,
        "agent_kwargs": {"tag": "str", "enabled": "bool", "hook": "SyntheticHook"},
        "run_kwargs": {"tag": "int", "extras": "dict", "optional": "NoneType"},
    }
    view = framework.inspect()
    assert json.loads(json.dumps(view)) == expected
    view["agent_kwargs"].clear()
    view["run_kwargs"]["tag"] = "edited"
    assert framework.inspect() == expected
    assert framework.agent_kwargs["hook"] is hook
    assert framework.run_kwargs["extras"]["nested"] is hook

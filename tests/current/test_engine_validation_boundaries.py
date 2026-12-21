"""Keep private adapter and budget checks visible in the canonical suite."""

import pytest

from agentic_systems._engine.integrations.config import FrameworkConfig
from agentic_systems._engine.schemas.execution import ContractExecutionBudget


def test_private_framework_coercion_is_separate_from_public_selector():
    config = FrameworkConfig.coerce("langgraph")
    assert FrameworkConfig.coerce(config) is config
    assert FrameworkConfig.coerce(None).name == FrameworkConfig.coerce(" ").name == "native"
    assert config.to_dict() == {"name": "langgraph", "agent_kwargs": {}, "run_kwargs": {}}
    with pytest.raises(ValueError, match="Unknown framework"):
        FrameworkConfig(name="unknown")
    with pytest.raises(TypeError, match="must be mappings"):
        FrameworkConfig(agent_kwargs=[])


def test_framework_inspection_describes_forwarded_values_without_serializing_them():
    options = {"temperature": 0.25}
    config = FrameworkConfig(agent_kwargs=options, run_kwargs=None)
    options.clear()
    assert config.inspect()["agent_kwargs"] == {"temperature": "float"}
    assert config.run_kwargs == {}


def test_engine_budget_keeps_inferred_and_explicit_limits_distinct():
    inferred = ContractExecutionBudget(required_tool_calls=2)
    assert inferred.effective_max_turns == inferred.minimum_turns == 6
    assert inferred.effective_max_tool_calls == 2
    explicit = ContractExecutionBudget(required_tool_calls=2, max_turns=8, max_tool_calls=4)
    assert explicit.effective_max_turns == 8 and explicit.effective_max_tool_calls == 4
    with pytest.raises(ValueError, match="max_turns"):
        ContractExecutionBudget(required_tool_calls=2, max_turns=4)
    with pytest.raises(ValueError, match="max_tool_calls"):
        ContractExecutionBudget(required_tool_calls=2, max_tool_calls=1)

"""Agent compilation checks the serialized policy before any actor runs."""

import pytest
from pydantic import field_serializer

import agentic_systems as toolkit
from agentic_systems._contracts import _Policy


class FinalizationPolicy(_Policy):
    @field_serializer("finalize", when_used="json")
    def disable_finalization(self, value):
        return "never"


def test_compilation_distinguishes_omitted_and_explicit_policy_defaults():
    @toolkit.tool
    def quote(quantity: int) -> dict:
        raise AssertionError("Compiling a policy must not call a Tool")

    def agent(policy):
        return toolkit.Agent(
            "Tokyo",
            runtime=toolkit.runtime(provider="python-runtime"),
            skills=(toolkit.skill(name="pricing", tools=(quote,)),),
            contract={"completion": "always_finalize"},
            policy=policy,
        )

    agent(FinalizationPolicy()).compile()
    with pytest.raises(ValueError, match="Conflicting completion and finalize rules"):
        agent(FinalizationPolicy(finalize="on_max_turns")).compile()

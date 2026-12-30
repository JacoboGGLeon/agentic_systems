"""Compile-only contract checks for native Skills. No provider is invoked."""

from copy import deepcopy

import pytest

import agentic_systems as toolkit
from agentic_systems._contracts import _validate_contract


@pytest.fixture
def compile_contract():
    @toolkit.tool
    def quote(quantity: int) -> dict:
        raise AssertionError("Compilation must never run quote")

    @toolkit.tool
    def check_budget(total: int) -> dict:
        raise AssertionError("Compilation must never run check_budget")

    pricing = toolkit.skill(name="pricing", tools=(quote, check_budget))

    def compile_only(contract):
        agent = toolkit.Agent(
            "Tokyo",
            skills=(pricing,),
            contract=contract,
            runtime=toolkit.runtime(
                provider="openai-runtime", model="compile-only", max_tool_calls=1
            ),
        )
        return agent.compile()

    return compile_only


@pytest.mark.parametrize("field", ["all_of", "any_of", "allowed", "forbidden"])
def test_unknown_tool_rejected_even_alongside_known_name(compile_contract, field):
    with pytest.raises(ValueError, match="^Contract references unavailable Tools$"):
        compile_contract({"tool_expectation": {field: ["quote", "missing"]}})


@pytest.mark.parametrize("field", ["input_schema", "output_schema"])
def test_local_references_only_in_both_schema_channels(compile_contract, field):
    with pytest.raises(ValueError, match="Schema references must be local"):
        compile_contract(
            {field: {"anyOf": [{"type": "object"}, {"$ref": "urn:external:quote"}]}}
        )


def test_no_viable_alternative_after_combining_both_restrictions(compile_contract):
    with pytest.raises(ValueError, match="No any_of Tool can satisfy"):
        compile_contract(
            {
                "tool_expectation": {
                    "any_of": ["quote", "check_budget"],
                    "allowed": ["check_budget"],
                    "forbidden": ["check_budget"],
                }
            }
        )


def test_duplicate_requirements_consume_one_distinct_tool_slot(compile_contract):
    compile_contract(
        {
            "tool_expectation": {
                "all_of": ["quote", "quote"],
                "any_of": ["check_budget", "quote"],
                "forbidden": ["check_budget"],
                "min_count": 1,
            }
        }
    )


@pytest.mark.parametrize("names", [[], ["quote"], ["check_budget", "quote"]])
def test_empty_alternatives_impose_no_requirement(names):
    expectation = {"allowed": names, "any_of": []}
    contract = {"tool_expectation": expectation}
    assert _validate_contract(contract, ("quote", "check_budget")) == contract


def test_expected_business_data_and_schema_are_detached_from_input():
    declared = {
        "expected_output": {"receipt": {"amount": 26460}},
        "expected_tool_outputs": {"quote": {"items": [6]}},
        "input_schema": {
            "type": "object",
            "properties": {"quantity": {"type": "integer"}},
        },
        "output_schema": {"type": "object", "required": ["receipt"]},
    }
    original = deepcopy(declared)
    checked = _validate_contract(declared, ("quote",))
    assert checked == declared == original
    declared["expected_output"]["receipt"]["amount"] = 0
    declared["expected_tool_outputs"]["quote"]["items"].clear()
    declared["input_schema"]["properties"].clear()
    declared["output_schema"]["required"].clear()
    assert checked == original


def test_explicit_empty_allowlist_cannot_satisfy_required_tool(compile_contract):
    with pytest.raises(
        ValueError, match="Contradictory required/allowed/forbidden Tools"
    ):
        compile_contract({"tool_expectation": {"all_of": ["quote"], "allowed": []}})


def test_repeated_calls_with_local_schema_do_not_require_distinct_tools():
    schema = {
        "$defs": {"item": {"type": "integer"}},
        "properties": {"quantity": {"$ref": "#/$defs/item"}},
    }
    contract = {
        "tool_expectation": {"min_count": 2},
        "expected_tool_outputs": {"quote": {}},
        "input_schema": schema,
    }
    assert (
        _validate_contract(
            contract,
            ("quote",),
            toolkit.runtime(provider="python-runtime", max_tool_calls=2),
        )
        == contract
    )

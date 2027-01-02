"""Declared native capabilities and tuple-compatible ordered selection."""

import copy
import json

import pytest

import agentic_systems as toolkit
from agentic_systems._tool_sequence import ToolSequence
from test_native_adaptation_contracts import Quantity, Total, diagnostic


@pytest.fixture
def operations():
    calls = []

    def quote(payload: Quantity) -> dict:
        """Synthetic callable pricing documentation."""
        calls.append(("quote", payload.quantity))
        return {"total_cents": payload.quantity * 4410}

    def budget(total_cents: int) -> dict:
        calls.append(("budget", total_cents))
        return {"within_budget": total_cents <= 30000}

    priced = toolkit.tool(
        quote,
        name="quote",
        input_schema=Quantity,
        output_schema=Total,
        description="Authored pricing capability",
        metadata={"retryable": False},
    )
    checked = toolkit.tool(
        budget, name="budget", description="Authored budget capability"
    )
    return priced, checked, calls


def test_empty_skill_defaults_are_exact_declarative_values():
    declared = toolkit.skill(name="synthetic-empty")
    assert declared.inspect() == {
        "name": "synthetic-empty",
        "description": "",
        "version": "0.1.0",
        "instructions": "",
        "tools": [],
        "metadata": {},
    }
    assert isinstance(declared.tools, tuple) and declared.tools == ()


def test_explicit_skill_and_real_engine_preserve_all_authored_fields_and_tool_order(
    operations,
):
    quote, budget, calls = operations
    metadata = {"kind": "synthetic", "typed": [True, 1, 1.0, -0.0]}
    declared = toolkit.skill(
        name="synthetic-pricing",
        tools=(quote, budget),
        description="Authored pricing and budget",
        instructions="Use the explicitly selected quote then budget.",
        version="legacy-version",
        metadata=metadata,
    )
    report = declared.inspect()
    assert set(report) == {
        "name",
        "description",
        "version",
        "instructions",
        "tools",
        "metadata",
    }
    assert (
        report["name"] == "synthetic-pricing"
        and report["description"] == "Authored pricing and budget"
    )
    assert report["version"] == "legacy-version"
    assert report["instructions"] == "Use the explicitly selected quote then budget."
    assert json.dumps(report["metadata"]) == json.dumps(metadata)
    assert [tool["name"] for tool in report["tools"]] == [
        "quote",
        "budget",
    ] and calls == []
    engine = declared._to_engine()
    assert engine.name == report["name"] and engine.description == report["description"]
    assert engine.version == report["version"] and engine.prompts == {
        "instructions": report["instructions"]
    }
    assert json.dumps(engine.metadata) == json.dumps(metadata)
    assert [tool.name for tool in engine.tools] == ["quote", "budget"] and calls == []
    priced = engine.tools[0].run({"quantity": 6})
    checked = engine.tools[1].run(priced.data)
    assert priced.ok and priced.data == {"total_cents": 26460}
    assert checked.ok and checked.data == {"within_budget": True}
    assert calls == [("quote", 6), ("budget", 26460)]


def test_tool_and_skill_metadata_constructor_and_inspection_are_detached():
    authored = {"tags": ["synthetic-before"], "typed": [True, 1, 1.0, -0.0]}

    def identity(value: int) -> dict:
        return {"value": value}

    operation = toolkit.tool(
        identity, name="identity", description="Authored identity", metadata=authored
    )
    declared = toolkit.skill(
        name="synthetic-copy",
        tools=(operation,),
        description="Authored copy",
        metadata=authored,
    )
    before = declared.inspect()
    authored["tags"].append("caller-edit")
    tool_report = operation.inspect()
    assert set(tool_report) == {
        "name",
        "description",
        "metadata",
        "input_schema",
        "output_schema",
    }
    tool_report["metadata"]["tags"].clear()
    skill_report = declared.inspect()
    skill_report["metadata"]["tags"].clear()
    skill_report["tools"][0]["metadata"]["tags"].append("returned-copy-edit")
    assert json.dumps(declared.inspect(), sort_keys=True) == json.dumps(
        before, sort_keys=True
    )
    assert operation.inspect() == before["tools"][0]


@pytest.mark.parametrize(
    "description,expected",
    [
        (None, "Synthetic documented callable."),
        ("", ""),
        ("Authored override", "Authored override"),
    ],
)
def test_tool_description_uses_explicit_value_or_docstring_only_when_omitted(
    description, expected
):
    def documented(value: int) -> dict:
        """Synthetic documented callable."""
        return {"value": value}

    operation = toolkit.tool(documented, description=description)
    assert operation.inspect()["description"] == expected


def test_undocumented_tool_default_description_stays_empty():
    def bare(value: int) -> dict:
        return {"value": value}

    assert bare.__doc__ is None
    assert toolkit.tool(bare).inspect()["description"] == ""


class AnonymousQuote:
    def __call__(self, payload: Quantity) -> dict:
        return {"total_cents": payload.quantity * 4410}


def test_callable_without_function_name_requires_explicit_native_identity():
    callable_ = AnonymousQuote()
    assert not hasattr(callable_, "__name__")
    with diagnostic(ValueError, "Tool name is required"):
        toolkit.tool(callable_, input_schema=Quantity, output_schema=Total)
    named = toolkit.tool(
        callable_, name="named-quote", input_schema=Quantity, output_schema=Total
    )
    report = named.run({"quantity": 6})
    assert report.ok and report.data == {"total_cents": 26460}


@pytest.mark.parametrize("field", ["description", "instructions", "version"])
def test_skill_textual_fields_reject_non_strings_without_running_tools(
    operations, field
):
    quote, budget, calls = operations
    with diagnostic(
        TypeError, "Skill description, instructions and version must be strings"
    ):
        toolkit.skill(name="synthetic-invalid", tools=(quote, budget), **{field: 1})
    assert calls == []


def test_skill_rejects_duplicate_identity_and_non_native_tools_before_execution(
    operations,
):
    quote, _, calls = operations
    with diagnostic(ValueError, "Duplicate Tool identity in Skill"):
        toolkit.skill(name="synthetic-duplicate", tools=(quote, quote))
    with diagnostic(TypeError, "Skills contain @tool operations"):
        toolkit.skill(name="synthetic-nonnative", tools=(lambda: {},))
    assert calls == []


@pytest.mark.parametrize("field", ["input_schema", "output_schema"])
def test_invalid_schema_classes_are_rejected_without_executing_callable(field):
    calls = []

    def identity(value: int) -> dict:
        calls.append(True)
        return {"value": value}

    for invalid in (dict, Quantity(quantity=1)):
        with diagnostic(TypeError, "Tool schemas must be Pydantic model classes"):
            toolkit.tool(identity, **{field: invalid})
    assert calls == []


def test_two_skills_share_capabilities_but_not_business_inputs_or_execution_results(
    operations,
):
    quote, budget, calls = operations
    first = toolkit.skill(
        name="synthetic-first", tools=(quote, budget), metadata={"owner": "first"}
    )
    second = toolkit.skill(
        name="synthetic-second", tools=(quote, budget), metadata={"owner": "second"}
    )
    assert first.tools is not second.tools and first.tools == second.tools
    assert calls == []
    assert first.tools[0] is first.tools["quote"] and first.tools[1] is first.tools["budget"]
    assert second.tools[0] is second.tools["quote"] and second.tools[1] is second.tools["budget"]
    a = first.tools[0].run({"quantity": 6})
    b = second.tools[0].run({"quantity": 2})
    assert (
        a.ok
        and b.ok
        and a.data == {"total_cents": 26460}
        and b.data == {"total_cents": 8820}
    )
    assert a.execution_id != b.execution_id
    assert first.tools[1].run(a.data).data == {"within_budget": True}
    assert second.tools[1].run(b.data).data == {"within_budget": True}
    assert calls == [("quote", 6), ("quote", 2), ("budget", 26460), ("budget", 8820)]
    assert first.inspect()["metadata"] == {"owner": "first"}
    assert second.inspect()["metadata"] == {"owner": "second"}


def test_native_tuple_indices_slices_and_order(operations):
    quote, budget, calls = operations
    selected = toolkit.skill(name="synthetic-sequence", tools=(quote, budget)).tools
    assert type(selected) is ToolSequence and isinstance(selected, tuple)
    assert selected["quote"] is selected[0] and selected["budget"] is selected[-1]
    assert type(selected[:]) is tuple
    assert selected[0] is quote and selected[-1] is budget
    assert selected[:] == (quote, budget)
    with pytest.raises(IndexError):
        selected[2]
    with pytest.raises(TypeError):
        selected[0] = budget
    assert calls == []


def test_skill_requires_nonblank_identity(operations):
    quote, budget, calls = operations
    with diagnostic(ValueError, "Skill name is required"):
        toolkit.skill(name="  ", tools=(quote, budget))
    assert calls == []


def test_reject_async_callable_at_declaration():
    async def quote(quantity: int) -> dict:
        raise AssertionError("declaration must never invoke business logic")

    with diagnostic(TypeError, "A Tool wraps a synchronous deterministic callable"):
        toolkit.tool(quote)


def test_tool_rejects_untyped_context_before_execution(operations):
    quote, _, calls = operations
    with diagnostic(TypeError, "Tool context must be a Context or None"):
        quote.run({"quantity": 6}, context={"price": 1})
    assert calls == []


def test_named_collection_preserves_tuple_indices_slices_copy_equality_and_missing_key(operations):
    quote, budget, calls = operations
    selected = toolkit.skill(name='synthetic-sequence', tools=(quote, budget)).tools
    assert isinstance(selected, tuple)
    assert selected[0] is selected['quote'] is quote and selected[-1] is selected['budget'] is budget
    assert list(selected) == [quote, budget] and selected == (quote, budget)
    assert selected[:] == (quote, budget) and type(selected[:]) is tuple
    assert selected + (quote,) == (quote, budget, quote) and type(selected + (quote,)) is tuple
    cloned = copy.copy(selected)
    assert type(cloned) is type(selected) and cloned == selected and cloned['quote'] is quote
    with pytest.raises(KeyError) as missing:
        selected['missing-synthetic-tool']
    assert missing.value.args == ('missing-synthetic-tool',)
    with pytest.raises(IndexError):
        selected[2]
    with pytest.raises(TypeError):
        selected[0] = budget
    assert calls == []

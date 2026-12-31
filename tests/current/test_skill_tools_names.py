"""Additive native Skill ergonomics, independent of MCP and model SDKs."""
import copy
import json
import pickle

import pytest
import agentic_systems as toolkit
from agentic_systems._tool_sequence import ToolSequence


@toolkit.tool
def quote(quantity: int) -> dict:
    return {"total_cents": quantity * 4410}


@toolkit.tool
def check_budget(total_cents: int) -> dict:
    return {"within_budget": total_cents <= 30000}


def test_tuple_and_named_access_preserve_identity_and_order():
    pricing = toolkit.skill(name="pricing", tools=(quote, check_budget))
    assert pricing.tools[0] is pricing.tools["quote"] is quote
    assert pricing.tools[-1] is pricing.tools["check_budget"] is check_budget
    assert pricing.tools[:] == (quote, check_budget)
    assert type(pricing.tools[:]) is tuple
    assert isinstance(pricing.tools, tuple) and type(pricing.tools) is not tuple
    assert tuple(pricing.tools) == (quote, check_budget)
    assert list(pricing.tools) == [quote, check_budget] and len(pricing.tools) == 2
    assert pricing.tools + (quote,) == (quote, check_budget, quote)
    assert (quote,) + pricing.tools == (quote, quote, check_budget)
    assert copy.copy(pricing.tools) == pricing.tools
    # Legacy Tool metadata uses mappingproxy: deepcopy of its tuple already
    # fails. Preserve that behavior rather than inventing Tool serialization.
    for sequence in ((quote, check_budget), pricing.tools):
        with pytest.raises(TypeError):
            copy.deepcopy(sequence)
    assert pricing.inspect()["tools"][0]["name"] == "quote"
    with pytest.raises(TypeError):
        pricing.tools[0] = check_budget
    with pytest.raises(AttributeError):
        pricing.tools.new_field = 1


@pytest.mark.parametrize("key,exception", [(2, IndexError), (-3, IndexError), ("absent", KeyError),
                                          (1.5, TypeError), (None, TypeError)])
def test_errors_keep_tuple_and_name_semantics(key, exception):
    pricing = toolkit.skill(name="pricing", tools=(quote, check_budget))
    with pytest.raises(exception):
        pricing.tools[key]


def test_duplicates_still_rejected_by_native_constructor_and_ambiguous_view():
    with pytest.raises(ValueError, match="Duplicate Tool identity"):
        toolkit.skill(name="ambiguous", tools=(quote, quote))
    with pytest.raises(ValueError, match="Ambiguous"):
        ToolSequence((quote, quote))["quote"]


def test_tuple_serialization_of_data_and_native_runtime_evidence():
    class Named:
        name = "one"
    view = ToolSequence((Named(),))
    assert view[0] is view["one"]
    assert json.loads(json.dumps(ToolSequence(()))) == []
    assert pickle.loads(pickle.dumps(ToolSequence(()))) == ()
    pricing = toolkit.skill(name="pricing", tools=(quote,))
    actor = toolkit.Agent("quote", runtime=toolkit.runtime(provider="python-runtime"), skills=(pricing,))
    result = actor.run({"quantity": 6})
    assert result.ok and result.data == {"total_cents": 26460} and result.check_invariants().ok

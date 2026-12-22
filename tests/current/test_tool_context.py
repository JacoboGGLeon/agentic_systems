"""Direct Tool context is invocation-local and independent of business arguments."""
import asyncio
import inspect
import json

import pytest
from pydantic import BaseModel

import agentic_systems as sdk


class Ticket(BaseModel):
    count: int
    total: int = 0


@sdk.tool(input_schema=Ticket)
def price(ticket: Ticket, *, context: sdk.Context) -> dict:
    """Calculate the ticket with the supplied price."""
    if ticket.count < 0:
        raise ValueError("bad quantity")
    return {"total": ticket.count * context.data.get("price", 1)}


def test_direct_context_contract():
    menu = sdk.Context({"price": 18, "private_reference": "unrelated-data"}, sources=("menu-v2",))
    for method in (price.run, price.arun):
        arg = inspect.signature(method).parameters["context"]
        assert arg.kind == inspect.Parameter.KEYWORD_ONLY and arg.default is None
        with pytest.raises(TypeError):
            method({"count": 4}, menu)
    with pytest.raises(TypeError, match="Context"):
        price.run({"count": 4}, context={})
    original = price.inspect()
    assert "context" not in original["input_schema"]["properties"]
    for count in [4, -1]:
        result = price.run({"count": count}, context=menu)
        assert result.ok == (count > 0)
        if count > 0:
            assert result.data == {"total": 72}
        else:
            assert result.errors
        assert result.meta["context"] == {"fingerprint": menu.fingerprint, "sources": ["menu-v2"]}
        assert result.check_invariants().ok
        assert "unrelated-data" not in json.dumps(result.evidence())
        assert sdk.RunResult(**result.evidence()).evidence() == result.evidence()
    assert price.inspect() == original
    fallback = price.run(input={"count": 4})
    assert fallback.data == {"total": 4} and "context" not in fallback.meta


def test_concurrent_contexts():
    async def exercise():
        with pytest.raises(TypeError, match="Context"):
            await price.arun({"count": 4}, context=False)
        return await asyncio.gather(*(price.arun({"count": 2}, context=sdk.Context({"price": n}))
                                      for n in range(10)), price.arun({"count": 2}))
    results = asyncio.run(exercise())
    assert [r.data["total"] for r in results] == [n * 2 for n in range(10)] + [2]
    assert len({r.execution_id for r in results}) == 11


def test_explicit_override_preserves_graph_context():
    @sdk.tool
    def compare(count: int, *, context: sdk.Context) -> dict:
        """Compare a special menu with the inherited menu."""
        special = price.run({"count": count}, context=sdk.Context({"price": 9}))
        ordinary = price.run({"count": count})
        assert context.data == {"price": 18}
        return {"total": special.data["total"] + ordinary.data["total"]}

    graph = sdk.Graph(Ticket)
    graph.add_node("compare", compare)
    graph.add_edge(sdk.START, "compare")
    graph.add_edge("compare", sdk.END)
    result = sdk.System("shop", graph=graph, context=sdk.Context({"price": 18})).run({"count": 2})
    assert result.ok and result.data["total"] == 54
    assert result.check_invariants().ok

"""Independent Tokyo lesson. Run with the candidate installed, no model required."""
from pathlib import Path
import tempfile

import pydantic
import agentic_systems as toolkit


@toolkit.tool
def quote(portions: int) -> dict:
    """Quote fictional bread portions at 3 units each."""
    if portions < 1:
        raise ValueError("Request at least one portion")
    return {"total": portions * 3}


class State(pydantic.BaseModel):
    portions: int
    total: int = 0


def demonstrate():
    root = Path(__file__).parent
    packages = toolkit.SkillPackage.discover(root)
    assert [p.metadata["name"] for p in packages] == ["tokyo-quote"]
    package = packages[0]
    pricing = package.bind(tools=(quote,))
    baker = toolkit.Agent("tokyo_baker", skills=(pricing,),
                          runtime=toolkit.runtime(provider="python-runtime"))
    result = baker.run({"portions": 4})
    assert result.ok and result.data == {"total": 12}
    # Python executes the Tool deterministically; prose is not model inference.
    graph = toolkit.Graph(State)
    graph.add_node("quote", quote)
    graph.add_edge(toolkit.START, "quote")
    graph.add_edge("quote", toolkit.END)
    bakery = toolkit.System("tokyo", graph=graph)
    composed = bakery.run({"portions": 4})
    assert composed.ok and composed.data["total"] == 12
    assert composed.check_invariants().ok
    assert "3 units" in package.read_reference("references/prices.md")
    with tempfile.TemporaryDirectory() as temporary:
        archive = package.export(Path(temporary) / "tokyo.zip")
        restored = toolkit.SkillPackage(archive)
        assert restored.verify()
        assert restored.read_instructions() == package.read_instructions()
    print({"python_total": result.data["total"], "graph_total": composed.data["total"],
           "roundtrip": "PASS", "provider_requests": 0})


if __name__ == "__main__":
    demonstrate()

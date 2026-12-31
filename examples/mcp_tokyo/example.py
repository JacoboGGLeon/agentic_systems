"""Tokyo MCP, entirely deterministic; server and client run separately."""
import argparse

from pydantic import BaseModel, ConfigDict, Field
import agentic_systems as toolkit


class QuoteInput(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    quantity: int = Field(gt=0, le=100)


class QuoteOutput(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    total_cents: int = Field(ge=0)


class BudgetInput(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    total_cents: int = Field(ge=0)
    budget_cents: int = Field(ge=0)


class BudgetOutput(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    within_budget: bool


@toolkit.tool(input_schema=QuoteInput, output_schema=QuoteOutput)
def quote(order: QuoteInput) -> dict:
    """Calculate a synthetic Tokyo bakery price in whole centavos."""
    return {"total_cents": order.quantity * 4410}


@toolkit.tool(input_schema=BudgetInput, output_schema=BudgetOutput)
def check_budget(order: BudgetInput) -> dict:
    """Compare the quote with the caller's explicit budget."""
    return {"within_budget": order.total_cents <= order.budget_cents}


class Order(BaseModel):
    quantity: int
    budget_cents: int
    total_cents: int = 0
    within_budget: bool = False


def run(url="http://127.0.0.1:8765/mcp"):
    with toolkit.mcp_client(url=url, timeout_s=5) as client:
        client.discover_resources()
        menu = toolkit.Context(client.read_resource("mcp://tokyo/menu"), sources=("mcp://tokyo/menu",))
        inventory = client.discover()
        assert {item["name"] for item in inventory} == {"quote", "check_budget"}
        remote_quote = client.tool("quote", input_schema=QuoteInput, output_schema=QuoteOutput)
        remote_budget = client.tool("check_budget", input_schema=BudgetInput, output_schema=BudgetOutput)
        pricing = toolkit.skill(name="pricing", tools=(remote_quote, remote_budget),
                                instructions="Use quote for prices; check the explicit budget.")
        direct = remote_quote.run({"quantity": 6})
        assert direct.ok and direct.data == quote.run({"quantity": 6}).data == {"total_cents": 26460}
        single = toolkit.Agent("quote", runtime=toolkit.runtime(provider="python-runtime"),
                               skills=(toolkit.skill(name="quote-only", tools=(remote_quote,)),))
        assert single.run({"quantity": 6}).ok
        graph = toolkit.Graph(Order)
        assert pricing.tools[0] is pricing.tools["quote"]
        graph.add_node("quote", pricing.tools["quote"])
        graph.add_node("budget", pricing.tools["check_budget"])
        graph.add_edge(toolkit.START, "quote")
        graph.add_edge("quote", "budget")
        graph.add_edge("budget", toolkit.END)
        agent = toolkit.Agent("pricing", graph=graph)
        outer = toolkit.Graph(Order)
        outer.add_node("pricing", agent)
        outer.add_edge(toolkit.START, "pricing")
        outer.add_edge("pricing", toolkit.END)
        system = toolkit.System("tokyo", graph=outer, context=menu)
        result = system.run({"quantity": 6, "budget_cents": 30000})
        assert result.ok and result.data["total_cents"] == 26460 and result.data["within_budget"] is True
        assert result.check_invariants().ok
        evaluation = toolkit.Eval("Tokyo exact price", unit=remote_quote,
            cases=({"input": {"quantity": 6}, "expected": {"data": {"total_cents": 26460}}},))
        evaluated = evaluation.run()
        assert evaluated.ok
        events = [event for node in result.walk() for event in node.tool_events]
        assert len(events) == 2 and all(event.meta["mcp"]["method"] == "tools/call" for event in events)
        receipt = client.inspect()
        print("Tokyo: six items cost 264.60 MXN; budget 300.00 MXN. Within budget: yes.")
        print("Eval: expected 26460 centavos; observed 26460. PASS.")
        return result, receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("server", "client"))
    parser.add_argument("--port", type=int, default=8765)
    options = parser.parse_args()
    if options.mode == "server":
        toolkit.mcp_server(name="tokyo", tools=(quote, check_budget),
                           resources={"mcp://tokyo/menu": {"unit_cents": 4410, "currency": "MXN"}}).run(port=options.port)
    else:
        run(f"http://127.0.0.1:{options.port}/mcp")

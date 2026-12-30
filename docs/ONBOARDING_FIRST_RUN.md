# Your first result · Agentic Systems 2.2.1

**Try changing the exchange rate.** Run the quote Tool with the same subtotal and a different rate. Then follow the full route in the notebook. A Skill makes the Tools available together. The Graph supplies order, branches and retries. Give each operation its own node when you need to see its result in the trace. A Graph can run Tools directly. Wrap it in an Agent when pricing is a responsibility you want to reuse across Systems.

[London bakery](../examples/bakery/London.ipynb) combines a runtime Agent, a graph Agent and an Environment. In a separate environment with SDK 2.2.0, use the paired Wallet installation to carry the receipts into a second kernel.

Use Python 3.10–3.14. Install the SDK in a clean virtual environment using
[checkout installation instructions](../INSTALL.md#run-this-checkout). No model account is needed here.

Save the following blocks in order in `first_result.py`. Run the file after each addition.

## 1. Call the operation directly

```python
import agentic_systems as toolkit
assert toolkit.__version__ == "2.2.1"

@toolkit.tool
def increment(value: int) -> dict:
    return {"value": value + 1}

result = increment.run({"value": 3})
assert result.ok and result.data == {"value": 4}
print(result.data)
```


Run `python first_result.py`. The value is 4. You chose the operation and the Tool validated its input. On a failed run, start with `result.errors`.

## 2. Give the graph control

A graph-backed Agent owns the counter capability. Its edges determine the next operation. You can later [branch on state](../tutorials/core/02_agent_flows.md) without introducing a model.

```python
from pydantic import BaseModel

class State(BaseModel):
    value: int

steps = toolkit.Graph(State)
steps.add_node("add_one", increment)
steps.add_edge(toolkit.START, "add_one")
steps.add_edge("add_one", toolkit.END)
counter = toolkit.Agent("counter", graph=steps)
assert counter.run({"value": 3}).data == {"value": 4}
```

## 3. Give a runtime one operation

Reuse the same Tool with a Python runtime. Its single operation makes the result predictable. A model-backed runtime can instead select an action from the available Tools. Each Agent takes exactly one of `graph` and `runtime`.

```python
arithmetic = toolkit.skill(name="arithmetic", tools=(increment,))
actor = toolkit.Agent(
    "increment_actor",
    runtime=toolkit.runtime(provider="python-runtime"),
    skills=(arithmetic,),
)
assert actor.run({"value": 3}).data == {"value": 4}
```

## 4. Coordinate the stages

A System owns an application workflow. Here it uses the graph-backed counter to prepare a quantity and a second actor to double it. The System controls ordering. Each Agent owns its calculation. A composed Agent could itself use an actor as a node.

```python
@toolkit.tool
def double(value: int) -> dict:
    return {"value": 2 * value}

multiplier = toolkit.Agent(
    "multiplier",
    runtime=toolkit.runtime(provider="python-runtime"),
    skills=(toolkit.skill(name="scaling", tools=(double,)),),
)
workflow = toolkit.Graph(State)
workflow.add_node("prepare", counter)
workflow.add_node("scale", multiplier)
workflow.add_edge(toolkit.START, "prepare")
workflow.add_edge("prepare", "scale")
workflow.add_edge("scale", toolkit.END)
system = toolkit.System("quantities", graph=workflow)
answer = system.run({"value": 3})
assert answer.ok and answer.data == {"value": 8}
assert answer.check_invariants().ok
print(answer.data)
```

Inspect `answer.walk()` to follow 3 → 4 → 8. Keep `answer.evidence()` for later review.

| When you need to… | Continue with |
|---|---|
| Process a series and stop early | [Environment](../tutorials/core/04_environment.md) |
| Separate current state, reference data and prior episodes | [Context and Memory](CONTEXT_MEMORY.md) |
| Check the increment Tool directly in this checkout or test a Skill via an Agent | [Eval](EVALUATION.md) and [worked notebook](../tutorials/core/05_eval.md) |
| Examine a trajectory or fixture judge | [Contracts and judges](../tutorials/api/02_contracts_judges.md) |
| Let a model choose an action | [Provider options](INTEGRATIONS.md) and [window comparison](WINDOW_COMPARISON.md) |
| Inspect the environment or copy the authoring Skill | [CLI](CLI.md) |

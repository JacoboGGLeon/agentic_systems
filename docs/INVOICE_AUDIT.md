# Advanced tutorial 1 - Investigate an invoice discrepancy

Use Systems 2.3.0rc1. The supplier billed 100 units at 25 USD each. The warehouse counted 92. Run the blocks in order.

### Level 1 — The driver has already left

It's your first afternoon covering the receiving desk. A truck has just pulled away when Maya from Finance calls.

> “I've got a hundred units at $25 each. Can I put this one through?”

The receiving slip says 92. You reach for a calculator, then remember there are two more invoices in your inbox. You write the check once.

*Run the Python blocks in order in one file. Everything works offline. The optional model in Level 3 stays idle until you call it.*

```python
import agentic_systems as toolkit

@toolkit.tool
def reconcile(invoiced: int, received: int, unit_usd: int) -> dict:
    """Flag billed units missing from the delivery."""
    if min(invoiced, received, unit_usd) < 0:
        raise ValueError("Quantities and price must be nonnegative")
    missing = max(invoiced - received, 0)
    return {"missing": missing, "disputed_usd": missing * unit_usd}

invoice = {"invoiced": 100, "received": 92, "unit_usd": 25}

result = reconcile.run(invoice)
assert result.ok and result.data == {"missing": 8, "disputed_usd": 200}
print(f"{result.data['missing']} units short. ${result.data['disputed_usd']} in dispute.")
```

```text
8 units short. $200 in dispute.
```

“Give me ten minutes,” you tell Maya.

### Level 2 — Did someone miss a pallet?

You walk back to the dock. The crew checks the staging area and counts again. Still 92.

That second count matters. Your code can check the arithmetic, but someone had to look behind the forklift. You give the warehouse its own Agent so the next shift can run the same check against its count.

```python
from pydantic import BaseModel

class Invoice(BaseModel):
    invoiced: int
    received: int
    unit_usd: int
    missing: int = 0
    disputed_usd: int = 0
    action: str = "pending"

steps = toolkit.Graph(Invoice)
steps.add_node("compare", reconcile)
steps.add_edge(toolkit.START, "compare")
steps.add_edge("compare", toolkit.END)

warehouse = toolkit.Agent("warehouse", graph=steps)
count = warehouse.run(invoice)
assert count.ok and count.data["missing"] == 8
```

### Level 3 — “Can I promise the customer Friday?”

Sales is already drafting the email. A message from the supplier has just landed.

```python
note = "Eight units were damaged in transit. We will ship replacements on Friday."

def investigate(model):
    investigator = toolkit.Agent(
        "investigator",
        runtime=toolkit.runtime(provider="openai-runtime", model=model,
                                max_turns=1, max_tokens=256, max_retries=0),
        framework=toolkit.framework("native"),
        instructions="Quote the cause and the shipping commitment. Is arrival confirmed?",
    )
    return investigator.run(note)
```

Read the last sentence as if your name were going on that email. **The replacements leave on Friday. Nobody has said when they'll arrive.**

You call Sales back. “Tell them we'll have a dispatch update on Friday. Leave the delivery date open.”

That's your reading of the note. To get a second opinion, [configure a model](https://github.com/JacoboGGLeon/agentic_systems#runtime-and-providers) and call `investigate(model)`. That optional call sends the note to the provider. The example continues offline.

Maya is still on the line. “So what do I do with the invoice?” The rule at your desk is simple. Any shortage goes to review.

```python
@toolkit.tool
def recommend(missing: int, invoiced: int = 0, received: int = 0,
              unit_usd: int = 0, disputed_usd: int = 0, action: str = 'pending') -> dict:
    """Send short deliveries to a reviewer."""
    return {"action": "review" if missing else "clear"}

policy = toolkit.skill(name="payment_policy", tools=(recommend,))
finance = toolkit.Agent("finance", runtime=toolkit.runtime(provider="python-runtime"),
                        skills=(policy,))
decision = finance.run({"missing": count.data["missing"]})
assert decision.ok and decision.data["action"] == "review"
print(f"Finance recommendation: {decision.data['action']}")
```

```text
Finance recommendation: review
```

### Level 4 — Maya wants the numbers in writing

“Which amount am I questioning? The whole invoice?”

You connect the warehouse Agent and Finance in one System. Now the recommendation travels with the count that triggered it.

```mermaid
flowchart LR
    accTitle: Warehouse flags eight units and Finance requests review of USD 200
    A["100 billed / 92 received"] --> B["Warehouse"]
    B -->|"8 missing"| C["Finance"]
    C --> D["Review USD 200"]
```

```python
workflow = toolkit.Graph(Invoice)
workflow.add_node("count", warehouse)
workflow.add_node("decide", finance)
workflow.add_edge(toolkit.START, "count")
workflow.add_edge("count", "decide")
workflow.add_edge("decide", toolkit.END)

audit = toolkit.System("invoice_review", graph=workflow)
answer = audit.run(invoice)
assert answer.ok and answer.data["action"] == "review"
assert answer.data["disputed_usd"] == 200
print(f"Received {answer.data['received']} of {answer.data['invoiced']}. "
      f"Amount to {answer.data['action']}: ${answer.data['disputed_usd']}.")
```

```text
Received 92 of 100. Amount to review: $200.
```

Maya opens a review for the eight missing units. The System hasn't issued a payment.

### Level 5 — What if the count changes tomorrow?

The replacements might arrive next week. By then the warehouse screen could show all 100 units. Maya needs a record of what you knew **today**.

```python
assert answer.check_invariants().ok
snapshot = answer.evidence()
recovered = toolkit.RunResult(**snapshot)
assert recovered.evidence() == snapshot
assert recovered.usage["inference_requests"] == 0
print(f"Original decision: {recovered.data['action']}. "
      f"Model requests: {recovered.usage['inference_requests']}.")
```

```text
Original decision: review. Model requests: 0.
```

The snapshot reconstructs the original decision in memory. [Wallet](https://github.com/JacoboGGLeon/agentic_wallet/blob/main/INVOICE_AUDIT.md) keeps it available after Python exits.

### Level 6 — “Would this have caught last month's mistake?”

Last month somebody cleared a short delivery. Before trusting the workflow with the rest of the inbox, Maya asks you to try to reproduce that mistake. You test the calculation, the Finance Skill through its Agent and the complete System. Then you give the last test a deliberately wrong answer.

```python
def check(name, target, inputs, expected):
    cases = ({"input": inputs, "expected": {"data": expected}},)
    return toolkit.Eval(name, unit=target, cases=cases).run()

operation = check("amount", reconcile, invoice, {"missing": 8, "disputed_usd": 200})
capability = check("policy", finance, {"missing": 8}, {"action": "review"})
expected = dict(invoice, missing=8, disputed_usd=200, action="review")
application = check("workflow", audit, invoice, expected)
assert operation.ok and capability.ok and application.ok
assert operation.usage["tool_calls"] == 1
wrong = check("premature_clearance", audit, invoice, dict(expected, action="clear"))
assert not wrong.ok and wrong.check_invariants().ok
print(f"Review accepted: {application.ok}. Clearance accepted: {wrong.ok}.")
```

```text
Review accepted: True. Clearance accepted: False.
```

The failed Eval is the one Maya wanted to see. The workflow caught the premature clearance.

### Level 7 — The second invoice changes the afternoon

Two more invoices are waiting. Each bills 100 units. The receiving slips say 98 and 90. Maya asks you to stop as soon as the day's disputed total reaches $250 so she can review the cases together.

You put all three invoices in an Environment. It starts with the original delivery and carries the running total from one invoice to the next.

```python
batch = toolkit.Graph(Invoice)
batch.add_node("audit", audit)
batch.add_edge(toolkit.START, "audit")
batch.add_edge("audit", toolkit.END)

def update(state, record, result):
    return {"usd": state["usd"] + result.data["disputed_usd"]}

def stop(state, result):
    return state["usd"] >= 250

queue = toolkit.Environment(
    "queue", graph=batch,
    records=(invoice, dict(invoice, received=98), dict(invoice, received=90)),
    state={"usd": 0}, update=update, stop=stop, max_steps=3,
)
round_result = queue.run()
assert round_result.ok and len(round_result.data["outputs"]) == 2
total = round_result.data["summary"]["state"]["usd"]
assert total == 250
print(f"Stopped after {len(round_result.data['outputs'])} invoices. ${total} in dispute.")
```

```text
Stopped after 2 invoices. $250 in dispute.
```

### Level 8 — Where did the extra $50 come from?

Maya remembers the $200. Now her screen says $250. You open the lineage and follow the two calls to `reconcile`.

```mermaid
flowchart LR
    accTitle: Two invoices reach the review limit and leave a trace for the reviewer
    A["Environment"] --> B["Invoice 1 · USD 200"]
    A --> C["Invoice 2 · USD 50"]
    B --> D["Stop at USD 250"]
    C --> D
    D --> E["Inspect lineage"]
```

```python
trace = round_result.lineage(question="Why did the queue stop?").to_dict()
assert trace["execution_id"] == round_result.execution_id
checks = [step for step in trace["steps"]
          if step["kind"] == "tool" and step["title"] == "reconcile"]
amounts = [step["evidence"]["output"]["data"]["disputed_usd"] for step in checks]
assert amounts == [200, 50]
print(" + ".join(f"${amount}" for amount in amounts), "=", f"${sum(amounts)}")
```

```text
$200 + $50 = $250
```

The second delivery was two units short. At $25 each, those two units brought the batch exactly to Maya's limit. The third invoice is still waiting.

At the start of your shift you had a calculator and a phone call. By closing time the next shift can run the same checks, challenge a decision and trace every dollar back to a delivery.

Then Maya asks one last question. **“Can I open this tomorrow after you log off?”**

[Pick up the story in Agentic Wallet](https://github.com/JacoboGGLeon/agentic_wallet/blob/main/INVOICE_AUDIT.md) · [Explore lineage](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/RESULTS.md)

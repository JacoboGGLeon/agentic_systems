# Agentic Systems

<p align="center">
  <img src="https://raw.githubusercontent.com/JacoboGGLeon/agentic_systems/main/docs/assets/logo_agentic_systems.png" alt="Agentic Systems" width="360">
</p>

<p align="center">
  <a href="https://pypi.org/project/agentic-systems/"><img src="https://img.shields.io/pypi/v/agentic-systems" alt="Latest version on PyPI"></a>
  <a href="https://github.com/JacoboGGLeon/agentic_systems/blob/main/INSTALL.md"><img src="https://img.shields.io/badge/Python-3.10%20%E2%80%93%203.14-blue" alt="Python 3.10 through 3.14"></a>
  <a href="https://github.com/JacoboGGLeon/agentic_systems/actions/workflows/quality.yml"><img src="https://github.com/JacoboGGLeon/agentic_systems/actions/workflows/quality.yml/badge.svg?branch=main" alt="Quality on main"></a>
  <a href="https://github.com/JacoboGGLeon/agentic_systems/actions/workflows/mutation.yml"><img src="https://github.com/JacoboGGLeon/agentic_systems/actions/workflows/mutation.yml/badge.svg?branch=main" alt="Mutation tests on main"></a>
</p>

**Build intelligent systems in Python and inspect how each decision was made.** Agentic Systems gives you a small computational grammar for combining functions, graphs and language models. You decide which steps follow rules, which call a model and which need independent evaluation.

**The truck has left. The invoice is for $2,500. Your team can only find $2,300 worth of stock.**

You have an afternoon to work out what happened before Finance closes the payment run.

[Install](https://github.com/JacoboGGLeon/agentic_systems/blob/main/INSTALL.md) · [Build the example](#from-zero-to-hero) · [Choose a runtime](#runtime-and-providers) · [Tutorials](#tutorials) · [API](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/API_214_SURFACE.md) · [CLI](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/CLI.md)

## Installation

This guide covers **2.2.0** on Python 3.10–3.14. Activate a clean virtual environment. If your [package index](https://pypi.org/project/agentic-systems/) lists this version, install it directly.

```bash
python -m pip install "agentic-systems==2.2.0"
```

Alternatively, install a matching wheel with `python -m pip install ./agentic_systems-2.2.0-py3-none-any.whl` or run this command from the **2.2.0 repository root**.

```bash
python -m pip install .
```

Check your installation before running the examples.

```bash
python -m pip check
agentic-systems version
agentic-systems doctor --text
```

Check the reported interpreter and SDK version before continuing. The walkthrough runs offline without API keys. See [installation and optional dependencies](https://github.com/JacoboGGLeon/agentic_systems/blob/main/INSTALL.md) for notebook kernels and provider extras.

## Why Agentic Systems

Which rule flagged the invoice? Can you reproduce the decision after the supplier responds?

Every example below produces a run you can inspect. You can start with one function, reuse it inside an Agent and put the Agent in a System. The same operation can be tested on its own. When a case fails, you can follow its execution record back to the step that produced the value.

## A grammar you can execute

```mermaid
flowchart LR
    accTitle: Tools power graph and runtime Agents that compose a System
    T[Tool] --> G[Graph]
    T --> K[Skill]
    K --> R[Runtime]
    G --> A[Agent]
    R --> A
    A --> S[System]
    S --> E[Environment]
    S --> V[Eval]
```

These pieces can be used independently. You can run a Tool directly, compose Agents without a provider account, or evaluate a System without introducing an Environment.

## Two operating patterns

| Question | Agent with a graph | Agent with a runtime |
| --- | --- | --- |
| Who chooses the next step? | The graph follows edges and conditions you define. | A Python runtime can run one operation. A model can choose among available Tools. |
| Where does a model belong? | Inside any node that needs one. Other nodes can stay deterministic. | In the runtime of the actor that needs it. |
| What can another workflow reuse? | A capability with its own internal steps. | An actor with its own instructions, Skills and execution limits. |

A **composed Agent** owns a capability such as reconciling quantities. A **System** owns the application workflow, such as receiving a shipment. Both can use graphs. The distinction is the responsibility you want to expose. A warehouse can reuse the same check in receiving, inventory and returns.

## What you can build

| Application | What to inspect | Working material |
| --- | --- | --- |
| Order processing | Validation failures and the sequence of operations | [Order challenge](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/core/07_order_challenge.md) |
| Change detection | How repeated observations trigger a review | [Compare two windows](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/WINDOW_COMPARISON.md) |
| A workflow with several frameworks | Where control moves between actors | [Interoperability](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/frameworks/04_interoperability.md) |
| A notebook that keeps an audit trail | Which run can be read after a kernel restart | [Agentic Wallet](https://github.com/JacoboGGLeon/agentic_wallet) |

## From zero to hero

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

That's your reading of the note. To get a second opinion, [configure a model](#runtime-and-providers) and call `investigate(model)`. That optional call sends the note to the provider. The example continues offline.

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

The snapshot reconstructs the original decision in memory. [Wallet](https://github.com/JacoboGGLeon/agentic_wallet#from-zero-to-hero) keeps it available after Python exits.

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

[Pick up the story in Agentic Wallet](https://github.com/JacoboGGLeon/agentic_wallet#from-zero-to-hero) · [Explore lineage](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/RESULTS.md)

## Core model

| What changes over time? | Where it belongs |
| --- | --- |
| The value moving between nodes | Typed graph state |
| A shared rule or reference for a run | Context |
| Earlier episodes available to the next step | Bounded, process-local Memory |
| A decision you want to audit | RunResult and its nested evidence |
| A record you need after restarting Python | Exported evidence or a Wallet capture |

Work through [Context and Memory](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/core/08_context_memory.md) to apply a rule to a sequence of records. The [results guide](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/RESULTS.md) covers interpretation and recovery.

## Runtime and providers

Provider selection determines where inference runs. Framework selection determines how the actor loop runs. A graph can contain two actors with different providers and deterministic checks between them.

| Runtime | Prepare | Example |
| --- | --- | --- |
| `python-runtime` | Base SDK and one operation | [Python](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/providers/00_python.md) |
| `openai-runtime` | OpenAI extra, model and credentials | [OpenAI](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/providers/01_openai.md) |
| `ollama-runtime` | Local server or a separate cloud profile | [Ollama](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/providers/02_ollama.md) |
| `bedrock-runtime` | Bedrock extra, region and either IAM session or API key | [Bedrock](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/providers/03_bedrock.md) |
| `vllm-runtime` | Client and a separately running compatible endpoint | [vLLM](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/providers/04_vllm_serving.md) |

Call `investigate(model)` from Level 3 only after configuring the OpenAI extra and credentials. Check the returned evidence before relying on the interpretation.

With Bedrock, supplying `session=` alone selects IAM. An explicit `api_key=` selects the actor's own bearer credential. Combining both raises an error. Keep credentials outside notebooks and source files. Review [provider boundaries](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/INTEGRATIONS.md) before enabling real calls.

## Integrations

Use [LangGraph](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/frameworks/01_langgraph.md) to study orchestration. Compare the native loop with [OpenAI Agents](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/frameworks/02_openai_agents.md) and [Strands](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/frameworks/03_strands.md). Review supported operations for each provider and framework before switching a production workflow.

### Wallet and persistent request budgets

For Systems 2.2.0, pair [Wallet 1.5.0](https://github.com/JacoboGGLeon/agentic_wallet) with Python 3.11–3.14. The earlier Wallet 1.4.1 does not accept Systems 2.2.0. Follow the [two-wheel installation](https://github.com/JacoboGGLeon/agentic_systems/blob/main/INSTALL.md#optional-wallet-candidate) to check a local pair.

Wallet can capture runs on disk or in S3. Inference credentials and storage access are configured separately. A persistent request budget counts failed attempts and retries. Review [storage identity and portability](https://github.com/JacoboGGLeon/agentic_wallet/blob/main/PORTABILITY.md) before moving evidence between environments.

### Studio reference application

Explore the [Studio example](https://github.com/JacoboGGLeon/agentic_systems/blob/main/examples/agentic_systems_studio/README.md) to see how an application presents runs and results. Its dependencies and setup are documented separately.

## CLI and authoring Skill

```bash
agentic-systems api
agentic-systems doctor --text
agentic-systems doctor --json --provider openai
agentic-systems skill info
```

Doctor reports local configuration and installed dependencies. A detected credential still needs a separate service check. [CLI reference](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/CLI.md) explains which options make network requests.

To give a coding assistant the version-matched authoring guide, choose a new folder or export the bundled material.

```bash
agentic-systems skill install
agentic-systems skill export agentic-systems-skill-2.2.0.zip
```

The authoring Skill helps a person build software with ChatGPT or Codex. The runtime Skill in the receiving example gives an Agent its operations. [Authoring guide](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/AUTHORING_SKILL.md).

## Tutorials

1. [Start offline](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/core/00_start.md) and build [Tools and Skills](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/core/01_tools_skills.md).
2. Compose [Agents](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/core/02_agent_flows.md) and [Systems](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/core/03_system_flows.md).
3. Inspect [results](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/core/06_results.md) and [evaluate behavior](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/core/05_eval.md).
4. Add [execution controls](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/api/03_execution_controls.md) or [contracts and judges](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/api/02_contracts_judges.md).
5. Choose a provider and read the cost and credential requirements before running live cells.

The [notebook index](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/NOTEBOOKS.md) links the readable lessons and runnable notebooks. Browse [examples by task](https://github.com/JacoboGGLeon/agentic_systems/blob/main/examples/README.md) for larger projects.

## Documentation

[Documentation home](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/README.md) · [Public API](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/API_214_SURFACE.md) · [Architecture](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/ARCHITECTURE.md) · [Release notes](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/RELEASE_NOTES_220.md) · [Roadmap](https://github.com/JacoboGGLeon/agentic_systems/blob/main/ROADMAP.md)

## Quality gate

Review [validation scope](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/VALIDATION_220.md), [quality runs](https://github.com/JacoboGGLeon/agentic_systems/actions/workflows/quality.yml) and [mutation results](https://github.com/JacoboGGLeon/agentic_systems/actions/workflows/mutation.yml). The badges describe the current branch. Use the release manifest to identify exact distribution bytes. A successful offline test does not establish access to an external service.

## Design principles

- Put each decision where it can be tested. Keep deterministic rules explicit.
- Give each Agent a capability and each System a workflow.
- Keep failed executions and successful ones inspectable.
- Distinguish a provider configuration from a measured live result.

## Contact

[Report a reproducible issue](https://github.com/JacoboGGLeon/agentic_systems/issues) · [Project repository](https://github.com/JacoboGGLeon/agentic_systems) · [Author](https://www.linkedin.com/in/jacoboggleon/)

## Historical ADA validation

The [dated ADA report](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/VALIDATION_ADA_2026-12-17.md) covers Systems 2.1.11 and Wallet 1.4.1. Corporate acceptance for a later pair requires its own execution and evidence.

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

**“Give me media docena, please?”** A customer switches languages halfway through an order. Can a London bakery keep breakfast for six within her budget?

[Install](https://github.com/JacoboGGLeon/agentic_systems/blob/main/INSTALL.md) · [Build the example](#from-zero-to-hero) · [Choose a runtime](#runtime-and-providers) · [Tutorials](#tutorials) · [API](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/API_214_SURFACE.md) · [CLI](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/CLI.md) · [Skill](https://github.com/JacoboGGLeon/agentic_systems/blob/main/skills/agentic-systems/SKILL.md) · [Download ChatGPT/Codex Skill (.zip)](https://raw.githubusercontent.com/JacoboGGLeon/agentic_systems/main/downloads/agentic-systems-skill-2.2.0.zip)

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

Which parts of a bilingual order need a model, and which should follow exact rules?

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

A **composed Agent** owns a capability such as checking stock. A **System** connects that capability to the rest of the order process. Both can use graphs.

## What you can build

| Application | What to inspect | Working material |
| --- | --- | --- |
| Order processing | Validation failures and the sequence of operations | [Order challenge](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/core/07_order_challenge.md) |
| Change detection | How repeated observations trigger a review | [Compare two windows](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/WINDOW_COMPARISON.md) |
| A workflow with several frameworks | Where control moves between actors | [Interoperability](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/frameworks/04_interoperability.md) |
| A notebook that keeps an audit trail | Which run can be read after a kernel restart | [Agentic Wallet](https://github.com/JacoboGGLeon/agentic_wallet) |

## From zero to hero

<!-- london-start -->
### Chapter I · “Give me media docena, please?”

November is almost here. Marisol has spent eleven months in London. On Sunday her brother sends a photo of the bread the family bought for their *ofrenda* back in Mexico.

“Where’s mine?” she writes back.

He drops a pin. A Mexican bakery has just opened two stops away.

At the counter she can smell orange blossom. The bakery is automated, and the screen greets her in English. She gets halfway through the order before she slips into Spanish.

> One of those with little bones for the ofrenda. Give me media docena of something sweet, please.

The little bones are strips of dough. They suggest *pan de muerto*. They tell the cashier nothing about which filling Marisol likes. The system pauses.

> **Bakery**  ¿Pan de muerto tradicional sin relleno? ¿Qué sabores y presupuesto prefieres?
>
> **Marisol**  ¡Ese mero! One person doesn't eat chocolate. Surprise me. Máximo 300 MXN.

```mermaid
flowchart TD
    accTitle: From a bilingual request to a basket Marisol can approve
    A[Marisol speaks] --> B[Reception · runtime Agent]
    B --> C{Preferences confirmed?}
    C -->|Ask| A
    C -->|Yes| D[Planner · graph Agent]
    D --> E[Check stock, price and card fee]
    E --> F{Within 300 MXN?}
    F -->|Regulars exceed budget| G[Try six minis]
    G --> H[Show revised total]
    F -->|Yes| H
    H --> I{Marisol approves?}
    I -->|Yes| J[Prepare in the simulated shop]
    I -->|No| K[Leave stock unchanged]
```

### The two pesos that change the order

A traditional loaf costs £3. Six regular conchas at £1.50 bring the total to £12. At 24 pesos to the pound, Marisol expects to spend 288 pesos. Her card adds 5%.

Try the price check in a fresh Python session. This small Tool uses integer pence and centavos. No credentials are needed.

```python
import agentic_systems as toolkit

@toolkit.tool
def breakfast(unit_pence: int) -> dict:
    """Price a loaf and six pastries with a simulated conversion fee."""
    base = (300 + 6 * unit_pence) * 24
    total = base + (base * 5 + 50) // 100
    return {"centavos": total, "fits": total <= 30000}

for price in (150, 125):
    result = breakfast.run({"unit_pence": price})
    print(f"{result.data['centavos'] / 100:.2f} MXN", result.data["fits"])
```

```text
302.40 MXN False
264.60 MXN True
```

There are six people waiting for breakfast. Selling five conchas would solve the arithmetic and leave someone out. Tomás, the owner, also bakes a smaller size. His planner checks the shelf and finds three vanilla minis and three chocolate minis.

### What the model gets to decide

In the [complete example](https://github.com/JacoboGGLeon/agentic_systems/tree/main/examples/bakery), an Agent with a runtime interprets the conversation. A second Agent follows a graph to find a basket that respects servings, flavours, inventory and budget. A System connects them. An Environment updates stock only after explicit approval.

Give the price rule a regression test before opening the shop. Continue in the same session.

```python
check = toolkit.Eval("Breakfast", unit=breakfast, cases=tuple(
    {"input": {"unit_pence": price},
     "expected": {"data": {"centavos": total, "fits": fits}}}
    for price, total, fits in [(150, 30240, False), (125, 26460, True)]
))
assert check.run().ok
```

We ran the same scripted exchange three ways. Both live models extracted six servings, at least one vanilla option and a 300 MXN limit. We evaluated the saved interpretations without asking the models again. The offline route replays reviewed answers.

| Reception | Model requests | First decision | Revised quote |
| --- | ---: | --- | ---: |
| Python fixture | 0 | Ask | 264.60 MXN |
| GPT-4.1 mini locally via OpenAI | 2 | Ask | 264.60 MXN |
| Nova Pro via Bedrock IAM in Studio | 2 | Ask | 264.60 MXN |

“Perfect. I’ll take them.”

Marisol leaves with seven pastries in one paper bag and 35.40 pesos left in her breakfast budget. The conversation used real inference in the two online runs. Prices, consent and preparation were simulated. No card was charged.

**Why four Tools for one quote?** Marisol changes the size of the conchas. The till needs a new subtotal, but it already understands her order. In the [notebook](https://github.com/JacoboGGLeon/agentic_systems/blob/main/examples/bakery/London.ipynb), each Tool has one job. A Skill groups the four Tools and their instructions. The Graph connects them and decides when to loop back. You can run that route directly or give a pricing Agent responsibility for it. The System coordinates that Agent with the one listening to Marisol.

A week later she wants the same assortment. Tomás has a different question. How much did it cost the bakery to understand her?

**[Continue in Agentic Wallet → The invisible receipt](https://github.com/JacoboGGLeon/agentic_wallet#from-zero-to-hero)**
<!-- london-end -->

<details>
<summary>Earlier tutorial · Three orders at the eight-concha counter</summary>

The following independent exercises use different prices and receipts. Start in a new directory.

### Eight conchas on the counter

A concha is a sweet Mexican bread with a shell-shaped topping. At opening time you have eight, at 18 pesos each. Your first customer wants four.

Save the Python blocks in order as `bakery.py`. The walkthrough runs offline. Each customer starts with the same eight conchas so you can compare decisions. No stock is deducted and no payment is taken.

```python
import agentic_systems as toolkit

@toolkit.tool
def prepare(quantity: int) -> dict:
    """Record a prepared order."""
    return {"quantity": quantity, "status": "ready"}

result = prepare.run({"quantity": 4})
print(result.data)
```

```text
{'quantity': 4, 'status': 'ready'}
```

### “Could I have some conchas?”

Your hand is already reaching for a bag. How many should go in it? The cashier needs to ask. And if someone orders twelve, the owner has to decide whether to bake more.

Give Inventory its own graph and Skill. The System decides when the baker can start.

```mermaid
flowchart TD
    accTitle: Only confirmed orders reach the baker
    A[Customer] --> B[Inventory]
    B -->|Quantity missing| C[Ask how many]
    B -->|Enough stock| D[Prepare the order]
    B -->|Short on bread| E[Ask the owner]
```

```python
from pydantic import BaseModel

class Order(BaseModel):
    quantity: int | None = None
    status: str = "new"
    total: int = 0

@toolkit.tool(input_schema=Order)
def check(order: Order, *, context: toolkit.Context) -> dict:
    """Check availability before promising an order."""
    n = order.quantity
    if n is None or n <= 0:
        return {"status": "ask"}
    if n > context.data["stock"]:
        return {"status": "ask owner"}
    return {"status": "confirmed", "total": n * context.data["price"]}

morning = toolkit.Context({"price": 18, "stock": 8})

inventory = toolkit.Graph(Order)
inventory.add_node("check", check)
inventory.add_edge(toolkit.START, "check")
inventory.add_edge("check", toolkit.END)
stock = toolkit.Agent("Inventory", graph=inventory,
                      skills=(toolkit.skill(name="availability", tools=(check,)),))

flow = toolkit.Graph(Order)
flow.add_node("inventory", stock)
flow.add_node("prepare", prepare)
flow.add_edge(toolkit.START, "inventory")
flow.add_conditional_edges("inventory",
    lambda order: "prepare" if order.status == "confirmed" else toolkit.END,
    ["prepare", toolkit.END])
flow.add_edge("prepare", toolkit.END)
bakery = toolkit.System("bakery", graph=flow, context=morning)

for n in (4, None, 12):
    order = bakery.run({"quantity": n})
    tools = [s["title"] for s in order.lineage().to_dict()["steps"] if s["kind"] == "tool"]
    print(n, " / ", " -> ".join(tools), " / ", order.data["status"], sep="")
```

```text
4 / check -> prepare / ready
None / check / ask
12 / check / ask owner
```

To check the same price at the counter without starting the whole System, pass the menu directly to the Tool. In a notebook you can also use `await check.arun({"quantity": 4}, context=morning)`.

```python
quote = check.run({"quantity": 4}, context=morning)
print("Counter quote:", quote.data["total"], "MXN")
```

```text
Counter quote: 72 MXN
```

All three runs completed. Only one bag went across the counter. The lineage shows exactly where the other two stopped.

### “Me das media docena, por favor?”

Customers rarely hand you a Python dictionary. A cashier with a model runtime can turn *media docena* into six. Give it only the customer's words. Inventory still owns the price and the stock check.

```python
class Quantity(BaseModel):
    quantity: int | None

def take_order(text, session, model):
    cashier = toolkit.Agent(
        "Cashier", framework=toolkit.framework("native"),
        runtime=toolkit.runtime(provider="bedrock-runtime", session=session,
                                region="us-east-1", model=model, max_tokens=128,
                                max_turns=1, max_tool_calls=0, max_retries=0),
        instructions="Extract the quantity of conchas as JSON. Use null if missing.",
        contract={"output_schema": Quantity.model_json_schema()},
    )
    parsed = cashier.run({"text": text})
    if not parsed.ok:
        return parsed
    return bakery.run(Quantity.model_validate(parsed.data).model_dump())
```

Calling `take_order` uses Bedrock. See [runtime setup](#runtime-and-providers) before sending a request. To follow the half-dozen order offline, use the quantity observed in the original notebook.

```python
half_dozen = bakery.run({"quantity": 6})
print(half_dozen.data["status"], half_dozen.data["total"], "MXN")
```

```text
ready 108 MXN
```

**What happened with five customer messages?** Five independent prompts in a personal SageMaker Studio run used Amazon Nova Pro in `us-east-1`, Systems 2.1.11 and Wallet 1.4.1. The notebook used a Spanish schema and a single graph. These are recorded results, separate from the offline examples above.

| Customer message | Quantity | What happened |
| --- | ---: | --- |
| Quiero cuatro conchas | 4 | Prepared for 72 pesos |
| Hola, quiero conchas, por favor | Unknown | Asked how many |
| Necesito doce conchas | 12 | Referred to the owner |
| Me das media docena de conchas, por favor | 6 | Prepared for 108 pesos |
| ¿Me preparas ocho conchas? | 8 | Prepared for 144 pesos |

The five requests used 783 input tokens and 75 output tokens. The last customer could take all eight. Asking for even one more would have sent the order to the owner.

### “Give me media docena, please?”

Ana has lived in London for eleven months. She misses Mexico most on Sunday evenings, when her family sends photos of the bread they’ve picked out for supper. This week her brother sends a different photo. A Mexican bakery has just opened two stops from her flat.

On the first morning of November she gets there before the doors open. She wants to put something beside her grandmother’s photograph. She also promised her flatmates breakfast.

> **Ana:** One for the ofrenda, like the one with the little bones on top. And those over there… give me media docena, please? I’ve got 300 pesos left on my card.
>
> **Cashier:** ¿Un pan de muerto para la ofrenda? And which ones did you mean for breakfast? I can’t see where you’re pointing.
>
> **Ana:** Sí, uno. And six of the chocolate conchas.

The little bones are strips of dough. That clue and the occasion suggest *pan de muerto*. The word *those* tells a text-only cashier nothing about which tray Ana meant. A fluent translation would leave exactly the same gap.

Give an Agent the shop’s menu and the conversation. Let it suggest an interpretation, ask for missing details and wait for Ana to confirm the basket. The dialogue above is illustrative. Calling this optional function uses your configured runtime.

```python
class Basket(BaseModel):
    loaves: int | None
    conchas: int | None
    flavor: str | None
    budget_mxn: int | None
    question: str | None

def interpret(dialogue, runtime):
    clerk = toolkit.Agent(
        "LondonCashier", runtime=runtime,
        instructions=(
            "Menu: pan de muerto (loaves), chocolate conchas, vanilla conchas. "
            "Understand English and Mexican Spanish together. Use cultural clues "
            "to suggest an item, then ask for confirmation. Never guess what a "
            "gesture means. Keep card balance separate from quantities. "
            "Use null for uncertain fields and ask one natural follow-up. "
            "Set question to null only after the customer confirms the order."
        ),
        contract={"output_schema": Basket.model_json_schema()},
    )
    return clerk.run({"text": dialogue})
```

**Can she afford it?** The London till says £12. Ana’s phone says 288 MXN. She’s about to tap her card when the cashier asks whether her bank charges a conversion fee.

Try the confirmed order offline. Save the next block as `london.py`. The prices, exchange rate and fee are fictional. The Tool calculates in pence and centavos, rounding the fee to the nearest centavo.

```python
import agentic_systems as toolkit

terms = toolkit.Context({"mxn_per_gbp": 24, "fee_percent": 5})

@toolkit.tool
def london_quote(loaves: int, conchas: int, *, context: toolkit.Context) -> dict:
    """Quote the confirmed basket without charging a card."""
    pence = 300 * loaves + 150 * conchas
    base = pence * context.data["mxn_per_gbp"]
    fee = (base * context.data["fee_percent"] + 50) // 100
    return {"pence": pence, "base": base, "fee": fee, "total": base + fee}
```

For a successful Agent result, use `Basket.model_validate(result.data)`. Here we supply the confirmed details directly. Compare the original order with five conchas.

```python
basket = Basket(loaves=1, conchas=6, flavor="chocolate", budget_mxn=300, question=None)

def quote_basket(order):
    if order.question or None in (order.loaves, order.conchas, order.flavor, order.budget_mxn):
        return order.question or "Could you confirm the order and budget?"
    bill = london_quote.run({"loaves": order.loaves, "conchas": order.conchas},
                            context=terms).data
    balance = order.budget_mxn * 100 - bill["total"]
    return f'{order.conchas} conchas: {bill["total"]/100:.2f} MXN, balance {balance/100:+.2f} MXN'

print(quote_basket(basket))
print(quote_basket(basket.model_copy(update={"conchas": 5})))
```

```text
6 conchas: 302.40 MXN, balance -2.40 MXN
5 conchas: 264.60 MXN, balance +35.40 MXN
```

The card fee added 14.40 pesos. “Five, then. We’ll share the last one.” Ana keeps the pan de muerto. [See how Wallet explains the difference the next morning](https://github.com/JacoboGGLeon/agentic_wallet#where-did-the-extra-1440-pesos-come-from).

### The owner brings out a fresh tray

The owner counts 20 conchas. Can the customer who asked for twelve come back now? Change the Context and keep the graph.

```python
fresh = toolkit.Context({"price": 18, "stock": 20})
restocked = toolkit.System("restocked", graph=flow, context=fresh)
dozen = restocked.run({"quantity": 12})
print(dozen.data["status"], dozen.data["total"], "MXN")
```

```text
ready 216 MXN
```

### At closing time, a ticket is one peso off

Someone wrote 73 pesos on the first ticket. Replay the three opening scenarios in an Environment and test both prices with an Eval.

```python
day = toolkit.Graph(Order)
day.add_node("order", bakery)
day.add_edge(toolkit.START, "order")
day.add_edge("order", toolkit.END)
shift = toolkit.Environment("shift", graph=day,
    records=tuple({"quantity": n} for n in (4, None, 12)),
    state={"count": 0}, update=lambda state, record, result: {"count": state["count"] + 1})
episodes = shift.run()
print(episodes.data["summary"]["state"]["count"], "orders checked")

def correct_price(price):
    case = {"input": {"quantity": 4}, "expected": {"data": {
        "quantity": 4, "status": "ready", "total": price}}}
    return toolkit.Eval("price", unit=bakery, cases=(case,)).run()

for price in (72, 73):
    print(price, "accepted" if correct_price(price).ok else "rejected")
```

```text
3 orders checked
72 accepted
73 rejected
```

Four times eighteen is 72. The ticket needs correcting. Tomorrow the owner wants to see the original calculation, even after you shut down Python.

### Keep the receipt

With the [paired Wallet installation](https://github.com/JacoboGGLeon/agentic_systems/blob/main/INSTALL.md#optional-wallet-candidate), add this function to `bakery.py`. It captures a fresh set of three orders. Earlier runs stay in memory.

```python
def save_shift():
    from pathlib import Path
    import agentic_wallet as walletkit

    with walletkit.capture(path="./my-wallet") as wallet:
        for n in (4, None, 12):
            order = bakery.run({"quantity": n})
            if n == 4:
                Path("receipt.txt").write_text(order.execution_id, encoding="utf-8")
        print(wallet.history().total, "orders saved")
```

In a fresh folder with `bakery.py`, run `python -c "from bakery import save_shift; save_shift()"`. The last line reads **3 orders saved**. Keep `receipt.txt` and `my-wallet` together.

[Open the same receipt in Wallet](https://github.com/JacoboGGLeon/agentic_wallet#from-zero-to-hero) · [Advanced tutorial: investigate an invoice discrepancy](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/INVOICE_AUDIT.md)

</details>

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

For the optional cashier, install the Bedrock extra and supply a boto3 session with access to your chosen model in us-east-1. Agree on a request budget before calling `take_order` or `interpret`.

With Bedrock, supplying `session=` alone selects IAM. An explicit `api_key=` selects the actor's own bearer credential. Combining both raises an error. Keep credentials outside notebooks and source files. Review [provider boundaries](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/INTEGRATIONS.md) before enabling real calls.

## Integrations

Use [LangGraph](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/frameworks/01_langgraph.md) to study orchestration. Compare the native loop with [OpenAI Agents](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/frameworks/02_openai_agents.md) and [Strands](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/frameworks/03_strands.md). Review supported operations for each provider and framework before switching a production workflow.

### Wallet and persistent request budgets

For Systems 2.2.0, pair [Wallet 1.5.0](https://github.com/JacoboGGLeon/agentic_wallet) with Python 3.11–3.14. The earlier Wallet 1.4.1 does not accept Systems 2.2.0. Follow the [two-wheel installation](https://github.com/JacoboGGLeon/agentic_systems/blob/main/INSTALL.md#optional-wallet-candidate) to check a local pair.

Wallet can capture runs on disk or in S3. Inference credentials and storage access are configured separately. A persistent request budget counts failed attempts and retries. Review [storage identity and portability](https://github.com/JacoboGGLeon/agentic_wallet/blob/main/PORTABILITY.md) before moving evidence between environments.

### Studio reference application

Explore the [Studio example](https://github.com/JacoboGGLeon/agentic_systems/blob/main/examples/agentic_systems_studio/README.md) to see how an application presents runs and results. Its dependencies and setup are documented separately.

## CLI and authoring Skill

**[Download the Agentic Systems 2.2.0 Skill for ChatGPT or Codex (.zip)](https://raw.githubusercontent.com/JacoboGGLeon/agentic_systems/main/downloads/agentic-systems-skill-2.2.0.zip)**

The ZIP guides your assistant. Install the [Python packages](#installation) separately. Check the active environment with `python -m pip show agentic-systems` or `%pip show agentic-systems` in a notebook. This guide targets Systems 2.2.0.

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

The authoring Skill helps a person build software with ChatGPT or Codex. The runtime Skill in the bakery example gives an Agent its operations. [Authoring guide](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/AUTHORING_SKILL.md).

## Tutorials

[Run the London bakery notebook](https://github.com/JacoboGGLeon/agentic_systems/blob/main/examples/bakery/London.ipynb) with the paired packages in a fresh kernel.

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

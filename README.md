# Agentic Systems

<p align="center">
  <img src="https://raw.githubusercontent.com/JacoboGGLeon/agentic_systems/main/docs/assets/logo_agentic_systems.png" alt="Agentic Systems" width="220">
</p>

<p align="center">
  <a href="https://pypi.org/project/agentic-systems/"><img src="https://img.shields.io/pypi/v/agentic-systems" alt="Latest version on PyPI"></a>
  <a href="https://github.com/JacoboGGLeon/agentic_systems/blob/main/INSTALL.md"><img src="https://img.shields.io/badge/Python-3.10%20%E2%80%93%203.14-blue" alt="Python 3.10 through 3.14"></a>
  <a href="https://github.com/JacoboGGLeon/agentic_systems/actions/workflows/quality.yml"><img src="https://github.com/JacoboGGLeon/agentic_systems/actions/workflows/quality.yml/badge.svg?branch=main" alt="Quality on main"></a>
  <a href="https://github.com/JacoboGGLeon/agentic_systems/actions/workflows/mutation.yml"><img src="https://github.com/JacoboGGLeon/agentic_systems/actions/workflows/mutation.yml/badge.svg?branch=main" alt="Mutation tests on main"></a>
</p>

**Build agentic systems you can understand, control and evaluate.**

Start with ordinary Python functions. Reuse them in deterministic workflows or model-backed Agents, combine Agents into Systems, and inspect the actual work through one result contract. Choose supported providers and actor frameworks independently without rewriting the business rules. LangGraph handles explicit orchestration; Agentic Systems gives the pieces a shared grammar and independent evaluations.

[First Tool](#1-tool--one-basket-one-price) · [The grammar](#why-agentic-systems) · [Installation](#installation) · [Providers](#runtime-providers-and-integrations) · [API](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/API_214_SURFACE.md) · [Skill ZIP](https://raw.githubusercontent.com/JacoboGGLeon/agentic_systems/main/downloads/agentic-systems-skill-2.2.0.zip)

## Why Agentic Systems

Start with one function that prices a basket. Give an Agent responsibility for finding an option, then connect it to another Agent that handles the conversation. Add a morning queue without rewriting the price rules.

The same grammar lets you run each part, inspect its result and evaluate its behaviour. Use a Graph for explicit decisions and a Runtime for a Python operation or a language model. Every handoff stays visible as the application grows.

<details>

<summary>Explore the grammar · Context, Memory, Skills and execution choices</summary>

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#e8f0fc","primaryTextColor":"#1b2a43","lineColor":"#94a3b8","fontFamily":"Arial","fontSize":"16px","clusterBkg":"#f7f9fc","clusterBorder":"#cbd5e1"},"flowchart":{"curve":"basis","nodeSpacing":30,"rankSpacing":35,"subGraphTitleMargin":{"top":12,"bottom":24},"padding":16}}}%%
flowchart TB
    accTitle: Components of the corrected bakery
    E["Environment
    Records and shift state"]:::owner --> S["System
    Coordinates a team"]:::owner
    S <-->|call / result| A["Agent
    One responsibility"]:::owner
    A -. choose one .-> G["Graph + State
    Explicit route"]:::execute
    A -. choose one .-> R["Runtime
    Model or Python"]:::execute
    subgraph K["Skill"]
        T("Tools
        Independent operations"):::tool
        I["Instructions"]:::knowledge
    end
    G -. Tool nodes .-> T
    R <-->|call / output| T
    I -. model prompt only .-> A
    A -. uses .-> K
    C["Context
    One set of business rules"]:::knowledge -. supplies .-> A
    A <-->|read / remember| M[("Memory
    Conversation summaries")]:::knowledge
    S --> O["RunResult
    Data and lineage"]:::output
    V["Eval
    Tests runnable units"]:::check -. checks .-> S
    classDef input fill:#f1f5f9,stroke:#94a3b8,color:#334155,stroke-width:1.5px
    classDef owner fill:#ede9fe,stroke:#8b5cf6,color:#4c1d95,stroke-width:2px
    classDef execute fill:#dbeafe,stroke:#60a5fa,color:#1e3a8a,stroke-width:1.5px
    classDef tool fill:#e0f2fe,stroke:#38bdf8,color:#0c4a6e,stroke-width:1.5px
    classDef knowledge fill:#fef3c7,stroke:#eab308,color:#713f12,stroke-width:1.5px
    classDef output fill:#dcfce7,stroke:#4ade80,color:#14532d,stroke-width:1.5px
    classDef check fill:#ffe4e6,stroke:#fb7185,color:#881337,stroke-width:1.5px
    classDef decision fill:#fff7ed,stroke:#fb923c,color:#7c2d12,stroke-width:1.5px

```

Context supplies the shared business rules. State carries one order between graph nodes. A Skill groups Tools and reusable instructions. A model-backed Agent receives its Skills' instructions together with its own. Graphs and Python runtimes follow code, not prose. An Agent executes a graph or uses a runtime. A System coordinates participants. An Environment applies the workflow to a sequence of records.

</details>

| Grammar | Example use |
| --- | --- |
| **Tool** | Calculate the price of a basket. |
| **Skill** | Group pricing Tools with reusable instructions. |
| **Context** | Supply the menu, exchange rate and fee. |
| **Graph + State** | Carry the order through explicit steps and decisions. |
| **Agent** | Own a responsibility, such as pricing or reception. |
| **Runtime** | Choose Python or a model provider for the Agent. |
| **Framework** | Choose Native, OpenAI Agents or AWS Strands execution. |
| **System** | Coordinate reception and pricing. |
| **Memory** | Remember earlier quotes and follow-up details. |
| **Environment** | Process a queue of customer orders and track its state. |
| **Eval** | Check whether prices and decisions are correct. |
| **RunResult** | Inspect outputs, usage and the evidence behind a decision. |

### One order at Ken's bakery in Tokyo

Ken wants to keep baking while his agentic system helps customers order. Marisol asks in two languages and sets a **300 MXN budget**. The shop prices are in yen.

**Input · the complete request used in the recorded run**

```text
A baguette and media docena of sweet rolls to share. Do you have minis? Yes, those. Somos seis. Que no pase de trescientos pesos.
```

**Customer-facing message · recorded live offer**

> Baguette + 6 mini rolls · 264.60 MXN · 35.40 MXN left

The regular basket costs **302.40 MXN** with the card fee. The minis cost **264.60 MXN** and keep all six rolls. This is a simulated quote. The later approval step records Marisol's choice; the example processes no payment.

**The application path**

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#e8f0fc","primaryTextColor":"#1b2a43","lineColor":"#94a3b8","fontFamily":"Arial","fontSize":"16px","clusterBkg":"#f7f9fc","clusterBorder":"#cbd5e1"},"flowchart":{"curve":"basis","nodeSpacing":30,"rankSpacing":35,"subGraphTitleMargin":{"top":12,"bottom":24},"padding":16}}}%%
flowchart TD
    accTitle: Application path from Marisol's request to a quote and explicit acceptance
    I["Customer message
    6 rolls · budget 300 MXN"]:::input --> R
    C["Context
    One menu and set of rates"]:::knowledge -. shared rules .-> R
    C -. shared rules .-> P
    subgraph S["Bakery System · ServiceOrder State"]
        R["Reception Agent
        Python runtime + reviewed dialogue Skill"]:::owner --> Q{"Complete, available
        and supported?"}:::decision
        Q -->|Yes| P["Pricing Agent
        Graph + pricing Skill
        Prepare → price → verify → explain"]:::owner
        Q -->|No| A("ask_details Tool"):::tool
    end
    P --> O["RunResult
    Offer: 264.60 MXN
    Same 6 rolls · decision: offer"]:::output
    A --> N["Ask the customer
    No price"]:::output
    O -->|Customer approves this amount and currency| T("accept_quote Tool
    Separate simulated approval"):::tool
    T -->|Accepted fields| M[("Conversation Memory
    Quote reference and amount")]:::knowledge
    classDef input fill:#f1f5f9,stroke:#94a3b8,color:#334155,stroke-width:1.5px
    classDef owner fill:#ede9fe,stroke:#8b5cf6,color:#4c1d95,stroke-width:2px
    classDef execute fill:#dbeafe,stroke:#60a5fa,color:#1e3a8a,stroke-width:1.5px
    classDef tool fill:#e0f2fe,stroke:#38bdf8,color:#0c4a6e,stroke-width:1.5px
    classDef knowledge fill:#fef3c7,stroke:#eab308,color:#713f12,stroke-width:1.5px
    classDef decision fill:#fff7ed,stroke:#fb923c,color:#7c2d12,stroke-width:1.5px
    classDef output fill:#dcfce7,stroke:#4ade80,color:#14532d,stroke-width:1.5px
    classDef check fill:#ffe4e6,stroke:#fb7185,color:#881337,stroke-width:1.5px
```

This view shows the System's handoff and its outcome. Pricing is one Agent node with its own internal Graph, shown in full below. Context links supply rules. Approval is a separate step after the quote. An Environment will later reuse the same team for four customers.

The offer above comes from the [recorded OpenAI walkthrough](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/tokyo/revision18/Tokyo_Corrected.executed.ipynb). The walkthrough below runs on its own with a Python runtime. Its human-readable answers are derived from the actual RunResult fields; structured evidence remains in the notebook files.

## Installation

Get started with Python 3.10-3.14. Install the published SDK with pip:

```bash
python -m pip install agentic-systems
```

This installs the core SDK, including Tools, the Python runtime, LangGraph orchestration, Memory and Evals. No model credentials are needed for the main walkthrough.

**Version for this tutorial: 2.2.0.** Check `agentic-systems version`. If pip installs an earlier release, install the matching 2.2.0 wheel below before running the tutorial. The example uses the updated Eval and Skill APIs.

**From a wheel**

For offline installation, download the matching 2.2.0 wheel from the GitHub release and install it from its directory:

```bash
python -m pip install ./agentic_systems-2.2.0-py3-none-any.whl
```

**Choose your runtime and provider**

Install only the extra you need:

- **Python and native Graphs:** included in the core SDK.
- **OpenAI:** `python -m pip install "agentic-systems[openai]"`
- **Ollama:** `python -m pip install "agentic-systems[openai]"` (uses an OpenAI-compatible API; requires a running Ollama endpoint).
- **Amazon Bedrock:** `python -m pip install "agentic-systems[bedrock]"`
- **vLLM:** `python -m pip install "agentic-systems[vllm-client]"` (connects to a running vLLM server). To host a model yourself, see the [GPU server guide](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/VLLM_GPU_214.md) and the `vllm-server` extra.

**Choose your agent framework**

Native execution and LangGraph are included. Add an alternative actor framework when you need it:

- **OpenAI Agents SDK:** `python -m pip install "agentic-systems[openai-agents]"`
- **AWS Strands Agents:** `python -m pip install "agentic-systems[strands]"`

Combine extras in one installation. For example, AWS Strands Agents with Amazon Bedrock:

```bash
python -m pip install "agentic-systems[strands,bedrock]"
```

The same extras work with the wheel: `python -m pip install "./agentic_systems-2.2.0-py3-none-any.whl[strands,bedrock]"`.

In Jupyter, use `%pip` in your active kernel. Check the installed version with `agentic-systems version`. For live inference, configure the provider's endpoint, model and credentials separately. The optional OpenAI recipe later in this walkthrough requires `OPENAI_API_KEY` and can make paid requests.

For configuration examples, see [Runtime, Providers and Integrations](#runtime-providers-and-integrations).

## From Zero to Hero

### “Give me media docena, please?”

Ken builds an agentic system for his Mexican bakery in Tokyo so he can keep baking while customers find a breakfast they can afford.

🤖 I’m that system. Marisol wants a baguette and six sweet rolls. Her budget is 300 pesos. My menu is in yen.

Follow the example in order. Each diagram and Eval is available when you want to look closer. The main recipe below uses reviewed interpretations. The optional OpenAI recipe is shown separately at the Runtime step. Prices are fictional and payments are simulated.

[Open the executed notebook](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/tokyo/revision18/Tokyo_Corrected.executed.ipynb) · [Read it with outputs](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/tokyo/revision18/Tokyo_Corrected.executed.html)

### 1. Tool · one basket, one price

Ken needs a price he can trust. One baguette costs ¥600. Six rolls cost ¥300 each. The first Tool does only the arithmetic.

<details>

<summary>See the connections</summary>

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#e8f0fc","primaryTextColor":"#1b2a43","lineColor":"#94a3b8","fontFamily":"Arial","fontSize":"16px","clusterBkg":"#f7f9fc","clusterBorder":"#cbd5e1"},"flowchart":{"curve":"basis","nodeSpacing":30,"rankSpacing":35,"subGraphTitleMargin":{"top":12,"bottom":24},"padding":16}}}%%
flowchart LR
    accTitle: Run and evaluate one pure operation
    I["6 rolls
    ¥300 each + ¥600 baguette"]:::input --> T("subtotal Tool"):::tool
    T --> O["¥2,400"]:::output
    E["Eval
    Expected amount: 2,400"]:::check -. checks .-> T
    classDef input fill:#f1f5f9,stroke:#94a3b8,color:#334155,stroke-width:1.5px
    classDef owner fill:#ede9fe,stroke:#8b5cf6,color:#4c1d95,stroke-width:2px
    classDef execute fill:#dbeafe,stroke:#60a5fa,color:#1e3a8a,stroke-width:1.5px
    classDef tool fill:#e0f2fe,stroke:#38bdf8,color:#0c4a6e,stroke-width:1.5px
    classDef knowledge fill:#fef3c7,stroke:#eab308,color:#713f12,stroke-width:1.5px
    classDef output fill:#dcfce7,stroke:#4ade80,color:#14532d,stroke-width:1.5px
    classDef check fill:#ffe4e6,stroke:#fb7185,color:#881337,stroke-width:1.5px
    classDef decision fill:#fff7ed,stroke:#fb923c,color:#7c2d12,stroke-width:1.5px

```

</details>

```python
import agentic_systems as toolkit


@toolkit.tool
def subtotal(count: int, unit_yen: int, baguette_yen: int) -> dict:
    """Price the basket using whole yen."""
    return {"yen": baguette_yen + count * unit_yen}


basket = {"count": 6, "unit_yen": 300, "baguette_yen": 600}
price = subtotal.run(basket)
print(f"Baguette and six rolls cost ¥{price.data['yen']:,}.")
```

```text
Baguette and six rolls cost ¥2,400.
```

<details>

<summary>Evaluate · the menu price</summary>

This case checks Ken’s arithmetic. No model is needed.

```python
menu_test = toolkit.Eval(
    "Menu price",
    unit=subtotal,
    cases=({"input": basket, "expected": {"data": {"yen": 2400}}},),
)
menu_report = menu_test.run()
expected_yen = menu_test.cases[0]["expected"]["data"]["yen"]
print(
    f"Menu price: expected ¥{expected_yen:,}; observed ¥{price.data['yen']:,}. "
    f"{'PASS' if menu_report.ok else 'FAIL'}."
)
```

```text
Menu price: expected ¥2,400; observed ¥2,400. PASS.
```

**Two different meanings of a negative case**

Ken gives the checker a deliberately wrong price. The Tool still returns the correct amount, so this Eval should fail. Later, a different Eval expects the budget guard to refuse an expensive basket. That rejection is the correct business outcome, so its Eval should pass.

```python
# This expectation is deliberately wrong. The actual menu price is ¥2,400.
wrong_expectation = toolkit.Eval(
    "Deliberately wrong price",
    unit=subtotal,
    cases=({"input": basket, "expected": {"data": {"yen": 2401}}},),
)
wrong_report = wrong_expectation.run()
print(
    f"Deliberately wrong expectation: ¥2,401. Observed menu price: ¥{price.data['yen']:,}. "
    + (
        "Eval failed as intended."
        if not wrong_report.ok
        else "Unexpected pass: inspect this evaluation."
    )
)
```

```text
Deliberately wrong expectation: ¥2,401. Observed menu price: ¥2,400. Eval failed as intended.
```

</details>

**Human display example** · Baguette + six rolls cost ¥2,400.

### 2. Context · the rules belong to the shop

Marisol has 300 pesos. Ken sets prices, supported currencies and fees once. Reception and Pricing will read this same Context.

<details>

<summary>See the connections</summary>

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#e8f0fc","primaryTextColor":"#1b2a43","lineColor":"#94a3b8","fontFamily":"Arial","fontSize":"16px","clusterBkg":"#f7f9fc","clusterBorder":"#cbd5e1"},"flowchart":{"curve":"basis","nodeSpacing":30,"rankSpacing":35,"subGraphTitleMargin":{"top":12,"bottom":24},"padding":16}}}%%
flowchart LR
    accTitle: One Context supplies product prices and currency terms
    C["Context
    Menu + currency terms"]:::knowledge --> M("read_menu"):::tool
    C --> P("payment_terms"):::tool
    C --> R("prepare_order"):::tool
    R --> T("subtotal → convert"):::tool
    M --> A["Reception
    Availability"]:::owner
    P --> A
    T --> B["Pricing
    Exact amount"]:::owner
    classDef input fill:#f1f5f9,stroke:#94a3b8,color:#334155,stroke-width:1.5px
    classDef owner fill:#ede9fe,stroke:#8b5cf6,color:#4c1d95,stroke-width:2px
    classDef execute fill:#dbeafe,stroke:#60a5fa,color:#1e3a8a,stroke-width:1.5px
    classDef tool fill:#e0f2fe,stroke:#38bdf8,color:#0c4a6e,stroke-width:1.5px
    classDef knowledge fill:#fef3c7,stroke:#eab308,color:#713f12,stroke-width:1.5px
    classDef output fill:#dcfce7,stroke:#4ade80,color:#14532d,stroke-width:1.5px
    classDef check fill:#ffe4e6,stroke:#fb7185,color:#881337,stroke-width:1.5px
    classDef decision fill:#fff7ed,stroke:#fb923c,color:#7c2d12,stroke-width:1.5px

```

</details>

```python
rules = toolkit.Context(
    {
        "menu": {"baguette": 600, "regular": 300, "mini": 250},
        "currencies": {
            "MXN": {
                "units_per_100_yen": 1200,
                "fee_percent": 5,
                "decimals": 2,
            },
            "JPY": {
                "units_per_100_yen": 100,
                "fee_percent": 0,
                "decimals": 0,
            },
            "EUR": {
                "units_per_100_yen": 60,
                "fee_percent": 0,
                "decimals": 2,
            },
            "sats": {
                "units_per_100_yen": 600,
                "fee_percent": 0,
                "decimals": 0,
            },
        },
    }
)


@toolkit.tool
def convert(yen: int, rate: int, fee_percent: int) -> dict:
    """Convert to the destination's smallest unit, rounding to a whole unit."""
    base = (yen * rate + 50) // 100
    fee = (base * fee_percent + 50) // 100
    return {"fee": fee, "total": base + fee}


card = rules.data["currencies"]["MXN"]
card_input = {
    "yen": price.data["yen"],
    "rate": card["units_per_100_yen"],
    "fee_percent": card["fee_percent"],
}
charge = convert.run(card_input).data
print(
    f"Breakfast {(charge['total'] - charge['fee']) / 100:.2f} MXN + "
    f"card fee {charge['fee'] / 100:.2f} MXN = {charge['total'] / 100:.2f} MXN."
)
currency_test = toolkit.Eval(
    "Card fee",
    unit=convert,
    cases=(
        {
            "input": card_input,
            "expected": {"data": {"fee": 1440, "total": 30240}},
        },
    ),
)
currency_report = currency_test.run()
expected_charge = currency_test.cases[0]["expected"]["data"]
print(
    f"Card charge: expected {expected_charge['total'] / 100:.2f} MXN including "
    f"{expected_charge['fee'] / 100:.2f} MXN fee; observed {charge['total'] / 100:.2f} MXN "
    f"including {charge['fee'] / 100:.2f} MXN fee. {'PASS' if currency_report.ok else 'FAIL'}."
)
```

```text
Breakfast 288.00 MXN + card fee 14.40 MXN = 302.40 MXN.
Card charge: expected 302.40 MXN including 14.40 MXN fee; observed 302.40 MXN including 14.40 MXN fee. PASS.
```

### 3. Skill · group the pricing capabilities

Minis cost less and still give each guest a roll. A presentation Tool explains the offer. A Skill groups the operations with reusable instructions. A model-backed Agent automatically receives the instructions when it uses the Skill. Here, the next Graph chooses the order explicitly; the Tools and checks enforce the business rules.

<details>

<summary>See the connections</summary>

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#e8f0fc","primaryTextColor":"#1b2a43","lineColor":"#94a3b8","fontFamily":"Arial","fontSize":"16px","clusterBkg":"#f7f9fc","clusterBorder":"#cbd5e1"},"flowchart":{"curve":"basis","nodeSpacing":30,"rankSpacing":35,"subGraphTitleMargin":{"top":12,"bottom":24},"padding":16}}}%%
flowchart LR
    accTitle: Pricing capabilities remain independently callable
    subgraph S["Pricing Skill"]
        A("subtotal"):::tool
        B("convert"):::tool
        C("explain_offer"):::tool
        I["Preserve portions
        Include fees"]:::knowledge
    end
    R["Example
    Choose regular or mini"]:::input --> A
    A --> B
    B --> O["302.40 or 264.60 MXN"]:::output
    classDef input fill:#f1f5f9,stroke:#94a3b8,color:#334155,stroke-width:1.5px
    classDef owner fill:#ede9fe,stroke:#8b5cf6,color:#4c1d95,stroke-width:2px
    classDef execute fill:#dbeafe,stroke:#60a5fa,color:#1e3a8a,stroke-width:1.5px
    classDef tool fill:#e0f2fe,stroke:#38bdf8,color:#0c4a6e,stroke-width:1.5px
    classDef knowledge fill:#fef3c7,stroke:#eab308,color:#713f12,stroke-width:1.5px
    classDef output fill:#dcfce7,stroke:#4ade80,color:#14532d,stroke-width:1.5px
    classDef check fill:#ffe4e6,stroke:#fb7185,color:#881337,stroke-width:1.5px
    classDef decision fill:#fff7ed,stroke:#fb923c,color:#7c2d12,stroke-width:1.5px

```

</details>

```python
@toolkit.tool
def explain_offer(
    count: int,
    size: str,
    currency: str,
    total: int,
    limit: int,
    decimals: int,
    verified: bool,
) -> dict:
    """Explain the verified price or hold a basket that costs too much."""
    scale = 10**decimals
    price_text = f"{total / scale:,.{decimals}f} {currency}"
    if total > limit:
        return {
            "summary": f"Even the minis cost {price_text}. Please choose another basket.",
            "decision": "hold",
        }
    if not verified:
        return {
            "summary": "Please ask the baker to check this quote.",
            "decision": "hold",
        }
    left = f"{(limit - total) / scale:,.{decimals}f} {currency}"
    return {
        "summary": f"Baguette + {count} {size} rolls · {price_text} · {left} left",
        "decision": "offer",
    }


pricing = toolkit.skill(
    name="pricing",
    tools=(subtotal, convert, explain_offer),
    instructions="Keep the guest count. Include fees. Show a verified offer.",
)

for size in ("regular", "mini"):
    local = subtotal.run(
        {
            "count": 6,
            "unit_yen": rules.data["menu"][size],
            "baguette_yen": rules.data["menu"]["baguette"],
        }
    )
    cost = convert.run(
        {
            **local.data,
            "rate": card["units_per_100_yen"],
            "fee_percent": card["fee_percent"],
        }
    )
    print(size, f"{cost.data['total'] / 100:.2f} MXN")
```

```text
regular 302.40 MXN
mini 264.60 MXN
```

### 4. State · carry one order

Order carries data between graph nodes. It is different from Context, which supplies the rules for every order.

```python
from pydantic import BaseModel


class Order(BaseModel):
    message: str = ""
    count: int = 0
    currency: str = ""
    limit: int = 0
    size: str = "regular"
    baguette_yen: int = 0
    unit_yen: int = 0
    rate: int = 0
    fee_percent: int = 0
    decimals: int = 0
    yen: int = 0
    fee: int = 0
    total: int = 0
    verified: bool = False
    status: str = ""
    decision: str = ""
    summary: str = ""
```

### 5. Graph · prepare the operations

These Tools supply business inputs, change size and ask for missing information. They belong to the pricing capability. Routing remains the Graph’s job.

```python
@toolkit.tool(input_schema=Order)
def prepare_order(order: Order, *, context: toolkit.Context) -> dict:
    """Read the shared rules only after required order details are known."""
    if (
        order.count <= 0
        or order.limit <= 0
        or order.currency not in context.data["currencies"]
    ):
        return {"status": "ask"}
    menu = context.data["menu"]
    terms = context.data["currencies"][order.currency]
    return {
        "status": "ready",
        "baguette_yen": menu["baguette"],
        "unit_yen": menu[order.size],
        "rate": terms["units_per_100_yen"],
        "fee_percent": terms["fee_percent"],
        "decimals": terms["decimals"],
    }


@toolkit.tool
def downsize() -> dict:
    """Change only the size, preserving the quantity."""
    return {"size": "mini"}


@toolkit.tool
def ask_details() -> dict:
    """Do not quote an incomplete or unsupported order."""
    return {
        "summary": "Please confirm the quantity, currency and budget.",
        "decision": "ask",
        "total": 0,
    }


@toolkit.tool
def check_amount(count: int, total: int, limit: int) -> dict:
    """Test whether a complete offer fits the given budget."""
    return {"allowed": count > 0 and 0 < total <= limit}


@toolkit.tool
def verify_offer(count: int, total: int, limit: int) -> dict:
    """Evaluate this proposal before the graph presents it."""
    report = toolkit.Eval(
        "Current offer",
        unit=check_amount,
        cases=(
            {
                "input": {
                    "count": count,
                    "total": total,
                    "limit": limit,
                },
                "expected": {"data": {"allowed": True}},
            },
        ),
    ).run()
    return {"verified": report.ok}


# Each operation has a name; the Graph will use those names explicitly.
pricing = toolkit.skill(
    name="pricing",
    tools=(
        prepare_order,
        subtotal,
        convert,
        downsize,
        verify_offer,
        explain_offer,
        ask_details,
    ),
    instructions="Preserve portions and show only a verified offer.",
)
```

#### Connect the route

The Graph describes the route. It does not execute by itself. We will give it to the Pricing Agent in the next cell.

<details>

<summary>See the connections</summary>

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#e8f0fc","primaryTextColor":"#1b2a43","lineColor":"#94a3b8","fontFamily":"Arial","fontSize":"16px","clusterBkg":"#f7f9fc","clusterBorder":"#cbd5e1"},"flowchart":{"curve":"basis","nodeSpacing":30,"rankSpacing":35,"subGraphTitleMargin":{"top":12,"bottom":24},"padding":16}}}%%
flowchart TD
    accTitle: Verify before presenting an offer
    P("prepare_order"):::tool --> Q{"Complete?"}:::decision
    Q -->|No| A("ask_details"):::tool
    Q -->|Yes| S("subtotal"):::tool
    S --> C("convert"):::tool
    C --> B{"Over budget?"}:::decision
    B -->|No| V("verify_offer
    Eval of current amount"):::check
    B -->|Yes - regular| D("downsize"):::tool
    D --> P
    B -->|Yes - already mini| X("explain_offer
    Ask for another basket"):::tool
    V --> Y("explain_offer
    Present verified quote"):::tool
    A --> END["Return decision + explanation"]:::output
    X --> END
    Y --> END
    classDef input fill:#f1f5f9,stroke:#94a3b8,color:#334155,stroke-width:1.5px
    classDef owner fill:#ede9fe,stroke:#8b5cf6,color:#4c1d95,stroke-width:2px
    classDef execute fill:#dbeafe,stroke:#60a5fa,color:#1e3a8a,stroke-width:1.5px
    classDef tool fill:#e0f2fe,stroke:#38bdf8,color:#0c4a6e,stroke-width:1.5px
    classDef knowledge fill:#fef3c7,stroke:#eab308,color:#713f12,stroke-width:1.5px
    classDef output fill:#dcfce7,stroke:#4ade80,color:#14532d,stroke-width:1.5px
    classDef check fill:#ffe4e6,stroke:#fb7185,color:#881337,stroke-width:1.5px
    classDef decision fill:#fff7ed,stroke:#fb923c,color:#7c2d12,stroke-width:1.5px

```

</details>

```python
prices = toolkit.Graph(Order)
for tool in pricing.tools:
    prices.add_node(tool.name, tool)


def after_prepare(order: Order):
    return "subtotal" if order.status == "ready" else "ask_details"


def after_conversion(order: Order):
    if order.total > order.limit:
        return (
            "downsize" if order.size == "regular" else "explain_offer"
        )
    return "verify_offer"


prices.add_edge(toolkit.START, "prepare_order")
prices.add_conditional_edges("prepare_order", after_prepare)
prices.add_edge("subtotal", "convert")
prices.add_conditional_edges("convert", after_conversion)
prices.add_edge("downsize", "prepare_order")
prices.add_edge("verify_offer", "explain_offer")
prices.add_edge("explain_offer", toolkit.END)
prices.add_edge("ask_details", toolkit.END)
```

### 6. Agent with a Graph · try three budgets

Ken tries a generous budget, a tight one and one where neither size fits. Each execution returns its own explanation.

```python
till = toolkit.Agent(
    "Pricing", graph=prices, skills=(pricing,), context=rules
)
quotes = {}
for pesos in (310, 300, 260):
    result = till.run(
        {"count": 6, "currency": "MXN", "limit": pesos * 100}
    )
    if not result.ok:
        raise RuntimeError("Pricing failed. Inspect its errors.")
    quotes[pesos] = result
    print(f"{pesos} MXN → {result.data['summary']}")
```

```text
310 MXN → Baguette + 6 regular rolls · 302.40 MXN · 7.60 MXN left
300 MXN → Baguette + 6 mini rolls · 264.60 MXN · 35.40 MXN left
260 MXN → Even the minis cost 264.60 MXN. Please choose another basket.
```

<details>

<summary>Evaluate the route</summary>

Check the quantity, the amount and whether the customer gets an offer or a request to choose again.

```python
def correct_budget(result, case):
    expected = {
        "regular": (30240, "offer"),
        "mini": (26460, "offer"),
        "hold": (26460, "hold"),
    }[case["name"]]
    return {
        "ok": result.ok
        and result.data["count"] == 6
        and (result.data["total"], result.data["decision"]) == expected
    }


budget_test = toolkit.Eval(
    "Three budgets",
    unit=till,
    cases=tuple(
        {
            "name": name,
            "input": {
                "count": 6,
                "currency": "MXN",
                "limit": pesos * 100,
            },
        }
        for name, pesos in [
            ("regular", 310),
            ("mini", 300),
            ("hold", 260),
        ]
    ),
    checks=(correct_budget,),
)
report = budget_test.run()
for case in report.data["cases"]:
    observed = quotes[case["input"]["limit"] // 100].data
    expected_choice = {
        "regular": "a regular offer for six",
        "mini": "a mini offer for six",
        "hold": "a hold, with no roll removed",
    }[case["name"]]
    print(
        f"Budget {case['input']['limit'] / 100:.0f} MXN: expected {expected_choice}; "
        f"observed {observed['summary']} {'PASS' if case['ok'] else 'FAIL'}."
    )

boundary_test = toolkit.Eval(
    "One cent above budget",
    unit=check_amount,
    cases=(
        {
            "input": {"count": 6, "total": 30001, "limit": 30000},
            "expected": {"data": {"allowed": False}},
        },
    ),
)
boundary_report = boundary_test.run()
print(
    "Budget guard: expected rejection of 300.01 MXN against a 300.00 MXN limit; "
    + (
        "observed rejection. PASS."
        if boundary_report.ok
        else "check failed. FAIL."
    )
)
```

```text
Budget 310 MXN: expected a regular offer for six; observed Baguette + 6 regular rolls · 302.40 MXN · 7.60 MXN left PASS.
Budget 300 MXN: expected a mini offer for six; observed Baguette + 6 mini rolls · 264.60 MXN · 35.40 MXN left PASS.
Budget 260 MXN: expected a hold, with no roll removed; observed Even the minis cost 264.60 MXN. Please choose another basket. PASS.
Budget guard: expected rejection of 300.01 MXN against a 300.00 MXN limit; observed rejection. PASS.
```

</details>

### 7. RunResult and lineage · explain the price change

Marisol wants to know why the price dropped. Read the recorded execution instead of running the price calculation again.

```python
def tool_names(result):
    return [
        event.name
        for child in result.walk()
        for event in child.tool_events
    ]


recorded = quotes[300]
events = tool_names(recorded)
print(f"The basket still contains {recorded.data['count']} rolls.")
print(
    f"Subtotal calculated {events.count('subtotal')} times; "
    f"minis tried: {'yes' if 'downsize' in events else 'no'}."
)
```

```text
The basket still contains 6 rolls.
Subtotal calculated 2 times; minis tried: yes.
```

### 8. Agent with a Runtime · understand the conversation

OrderDetails describes what Reception returns. Order is the larger State that later gains a price and a decision.

For the main recipe, Reception runs one Python Tool over reviewed dialogue. This makes the whole story executable without an API key. New phrasing can be handled with the opt-in OpenAI Agent below. Reception owns the task, while the customer-service Skill tells the model how to use its Tools. The runtime combines both automatically.

<details>

<summary>See the connections</summary>

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#e8f0fc","primaryTextColor":"#1b2a43","lineColor":"#94a3b8","fontFamily":"Arial","fontSize":"16px","clusterBkg":"#f7f9fc","clusterBorder":"#cbd5e1"},"flowchart":{"curve":"basis","nodeSpacing":30,"rankSpacing":35,"subGraphTitleMargin":{"top":12,"bottom":24},"padding":16}}}%%
flowchart TD
    accTitle: A direct Python runtime for the main recipe and a separate OpenAI opt-in
    I["Customer conversation"]:::input --> A["Main recipe · Reception Agent
    python-runtime"]:::owner
    A --> F("reviewed_dialogue Tool
    Saved interpretations"):::tool
    F --> O["OrderDetails
    Quantity · currency · budget
    Availability · support"]:::output
    I -. separate opt-in .-> B["OpenAI recipe · Reception Agent
    openai-runtime · GPT-4.1 mini"]:::owner
    subgraph K["Customer service Skill"]
        M("read_menu"):::tool
        P("payment_terms"):::tool
        SI["Instructions
        Check menu and payment terms"]:::knowledge
    end
    SI -. model prompt .-> B
    B <-->|calls / reads| M
    B <-->|calls / reads| P
    C["Shared business Context"]:::knowledge -. supplies .-> M
    C -. supplies .-> P
    B --> O
    classDef input fill:#f1f5f9,stroke:#94a3b8,color:#334155,stroke-width:1.5px
    classDef owner fill:#ede9fe,stroke:#8b5cf6,color:#4c1d95,stroke-width:2px
    classDef execute fill:#dbeafe,stroke:#60a5fa,color:#1e3a8a,stroke-width:1.5px
    classDef tool fill:#e0f2fe,stroke:#38bdf8,color:#0c4a6e,stroke-width:1.5px
    classDef knowledge fill:#fef3c7,stroke:#eab308,color:#713f12,stroke-width:1.5px
    classDef output fill:#dcfce7,stroke:#4ade80,color:#14532d,stroke-width:1.5px
    classDef check fill:#ffe4e6,stroke:#fb7185,color:#881337,stroke-width:1.5px
    classDef decision fill:#fff7ed,stroke:#fb923c,color:#7c2d12,stroke-width:1.5px

```

</details>

```python
first = "A baguette and media docena of sweet rolls to share. Do you have minis?"

confirmed = (
    first + " Yes, those. Somos seis. Que no pase de trescientos pesos."
)

paraphrase = "One baguette and half a dozen rolls. Please keep it within 300 Mexican pesos."

yui = "バゲットを一つと、甘いパンを四つ。予算は二千円です。"

lea = "Une baguette et six petits pains sucrés, s’il vous plaît. J’ai douze euros."

sam = (
    "Can I pay in bitcoin? A baguette and two rolls. I have 8,000 sats."
)


class OrderDetails(BaseModel):
    count: int
    currency: str
    limit: int
    available: bool
    supported: bool


fixtures = {
    first: (6, "", 0, True, False),
    confirmed: (6, "MXN", 30000, True, True),
    paraphrase: (6, "MXN", 30000, True, True),
    yui: (4, "JPY", 2000, True, True),
    lea: (6, "EUR", 1200, True, True),
    sam: (2, "sats", 8000, True, True),
}


class Message(BaseModel):
    message: str


@toolkit.tool(input_schema=Message)
def reviewed_dialogue(request: Message) -> dict:
    """Replay known facts only. This mode does not demonstrate language understanding."""
    values = fixtures.get(request.message, (0, "", 0, False, False))
    return dict(zip(OrderDetails.model_fields, values))


reception = toolkit.Agent(
    "Reception fixtures",
    runtime=toolkit.runtime(provider="python-runtime"),
    skills=(
        toolkit.skill(
            name="reviewed_dialogue", tools=(reviewed_dialogue,)
        ),
    ),
)
# This recipe executes one Python Tool with reviewed dialogue.
for message in (first, confirmed):
    result = reception.run({"message": message})
    if not result.ok:
        raise RuntimeError("Reception failed. Inspect its evidence.")
    details = result.data
    if not details["limit"]:
        print(
            f"{details['count']} rolls understood. Please confirm your currency and budget."
        )
    else:
        print(
            f"{details['count']} rolls understood; "
            f"budget {details['limit'] / 100:.2f} {details['currency']}."
        )
```

```text
6 rolls understood. Please confirm your currency and budget.
6 rolls understood; budget 300.00 MXN.
```

<details>

<summary>Evaluate understanding</summary>

These cases check all five fields, including the currency. The paraphrase is not a sentence taught in the prompt. These cases exercise the reviewed examples. Evals over a model-backed Agent would make provider requests.

```python
def understood(result, case):
    expected = fixtures[case["input"]["message"]]
    return {
        "ok": result.ok
        and tuple(
            result.data.get(key) for key in OrderDetails.model_fields
        )
        == expected
    }


language_test = toolkit.Eval(
    "Understand three requests",
    unit=reception,
    cases=tuple(
        {"input": {"message": text}}
        for text in (first, confirmed, paraphrase)
    ),
    checks=(understood,),
)
report = language_test.run()
observed_orders = {run.execution_id: run.data for run in report.walk()}
for case in report.data["cases"]:
    expected = fixtures[case["input"]["message"]]
    seen = observed_orders[case["execution_id"]]
    expected_budget = (
        f"{expected[2] / 100:.2f} {expected[1]}"
        if expected[2]
        else "not stated"
    )
    observed_budget = (
        f"{seen['limit'] / 100:.2f} {seen['currency']}"
        if seen["limit"]
        else "not stated"
    )
    print(
        f"Request {int(case['name']) + 1}: expected {expected[0]} rolls and budget {expected_budget}; "
        f"observed {seen['count']} rolls and budget {observed_budget}. {'PASS' if case['ok'] else 'FAIL'}."
    )
    print(
        f"Products expected {'available' if expected[3] else 'not confirmed'}, "
        f"observed {'available' if seen['available'] else 'not confirmed'}; "
        f"currency support expected {'confirmed' if expected[4] else 'not confirmed'}, "
        f"observed {'confirmed' if seen['supported'] else 'not confirmed'}."
    )
```

```text
Request 1: expected 6 rolls and budget not stated; observed 6 rolls and budget not stated. PASS.
Products expected available, observed available; currency support expected not confirmed, observed not confirmed.
Request 2: expected 6 rolls and budget 300.00 MXN; observed 6 rolls and budget 300.00 MXN. PASS.
Products expected available, observed available; currency support expected confirmed, observed confirmed.
Request 3: expected 6 rolls and budget 300.00 MXN; observed 6 rolls and budget 300.00 MXN. PASS.
Products expected available, observed available; currency support expected confirmed, observed confirmed.
```

</details>

<details>

<summary>Use OpenAI for new wording · explicit paid recipe</summary>

The main walkthrough does not run this code. The separate [OpenAI notebook](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/tokyo/Agentic_Systems_Tokyo_Skills.openai.ipynb) supplies the same Context, output contract and two business Tools. Set OPENAI_API_KEY through your environment and choose a request budget before executing its paid cell.

The Agent sets the goal; the Skill supplies reusable instructions about its Tools. The runtime composes them into the model prompt. Agent instructions, contracts and policies take precedence if guidance conflicts; critical constraints are still checked in code.

The updated recipe below is opt-in and was not run again for this README. A separate native-actor test passed on OpenAI GPT-4.1 mini, Ollama Cloud Gemma 4 31B and local Qwen3 4B: each followed its Skill, called a Tool once and returned the receipt it actually received. All three completed successfully. The earlier [recorded OpenAI walkthrough](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/tokyo/revision18/Tokyo_Corrected.executed.ipynb) remains historical live evidence.

```python
import os


@toolkit.tool
def read_menu(*, context: toolkit.Context) -> dict:
    """Check which requested products the shop offers."""
    return {"products_yen": context.data["menu"]}


@toolkit.tool
def payment_terms(currency: str, *, context: toolkit.Context) -> dict:
    """Check whether the shop can quote the requested currency."""
    terms = context.data["currencies"]
    return {
        "supported": currency in terms,
        "terms": terms.get(currency),
        "available_currencies": list(terms),
    }


reception_openai = toolkit.Agent(
    "Reception",
    context=rules,
    runtime=toolkit.runtime(
        provider="openai-runtime",
        model="gpt-4.1-mini",
        api_key=os.environ["OPENAI_API_KEY"],
        max_retries=0,
        max_turns=4,
        max_tool_calls=2,
        max_tokens=256,
    ),
    instructions=(
        "Read the customer's conversation in message. "
        "Extract the sweet-roll quantity excluding the baguette. "
        "Do not invent a budget. "
        "Express an explicit budget in the smallest unit: MXN/EUR cents, whole JPY or sats. "
        "Use currency empty, limit 0 and supported false when the budget is missing. "
        "Never treat an order as permission to pay. Do not calculate a price."
    ),
    skills=(
        toolkit.skill(
            name="customer_service",
            tools=(read_menu, payment_terms),
            instructions=(
                "Verify product availability by calling read_menu. "
                "Call payment_terms with the requested currency, or an empty "
                "currency if none is known. It supplies support and available currencies. "
                "Return available and supported based on these Tools."
            )
        ),
    ),
    policy={"tool_choice": "required"},
    contract={
        "output_schema": OrderDetails.model_json_schema(),
        "tool_expectation": {
            "all_of": ["read_menu", "payment_terms"],
            "allowed": ["read_menu", "payment_terms"],
            "min_count": 2,
        },
        "completion": "when_required_tools_satisfied",
        "failure_policy": "no_unresolved",
    },
)
# This is the paid provider call. Run it only after choosing a request budget.
interpretation = reception_openai.run({"message": confirmed})
if not interpretation.ok:
    raise RuntimeError("Reception failed. Inspect its evidence.")
details = interpretation.data
print(
    f"Reception understood {details['count']} rolls and a budget of "
    f"{details['limit'] / 100:.2f} {details['currency']}."
)
```

</details>

### 9. System · let the Agents work together

Reception decides what the customer meant and checks availability. Pricing owns the arithmetic. The System runs both and keeps the decision in its output.

<details>

<summary>See the connections</summary>

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#e8f0fc","primaryTextColor":"#1b2a43","lineColor":"#94a3b8","fontFamily":"Arial","fontSize":"16px","clusterBkg":"#f7f9fc","clusterBorder":"#cbd5e1"},"flowchart":{"curve":"basis","nodeSpacing":30,"rankSpacing":35,"subGraphTitleMargin":{"top":12,"bottom":24},"padding":16}}}%%
flowchart TD
    accTitle: The System asks or passes a complete supported order to Pricing
    subgraph S["Bakery System · ServiceOrder State"]
        R["Reception Agent
        Python runtime + reviewed dialogue Skill"]:::owner --> Q{"Complete, available
        and supported?"}:::decision
        Q -->|No| A("ask_details"):::tool
        Q -->|Yes| P["Pricing Agent
        Graph + pricing Skill"]:::owner
        P --> V["Current amount Eval
        Before explanation"]:::check
        V --> O["Offer or hold
        No payment"]:::output
        A --> X["Ask
        No price"]:::output
    end
    classDef input fill:#f1f5f9,stroke:#94a3b8,color:#334155,stroke-width:1.5px
    classDef owner fill:#ede9fe,stroke:#8b5cf6,color:#4c1d95,stroke-width:2px
    classDef execute fill:#dbeafe,stroke:#60a5fa,color:#1e3a8a,stroke-width:1.5px
    classDef tool fill:#e0f2fe,stroke:#38bdf8,color:#0c4a6e,stroke-width:1.5px
    classDef knowledge fill:#fef3c7,stroke:#eab308,color:#713f12,stroke-width:1.5px
    classDef output fill:#dcfce7,stroke:#4ade80,color:#14532d,stroke-width:1.5px
    classDef check fill:#ffe4e6,stroke:#fb7185,color:#881337,stroke-width:1.5px
    classDef decision fill:#fff7ed,stroke:#fb923c,color:#7c2d12,stroke-width:1.5px

```

</details>

```python
class ServiceOrder(Order):
    available: bool = False
    supported: bool = False


team = toolkit.Graph(ServiceOrder)
team.add_node("reception", reception)
team.add_node("pricing", till)
team.add_node("ask_details", ask_details)


def after_reception(order: ServiceOrder):
    ready = (
        order.available
        and order.supported
        and order.count > 0
        and order.limit > 0
    )
    return "pricing" if ready else "ask_details"


team.add_edge(toolkit.START, "reception")
team.add_conditional_edges("reception", after_reception)
team.add_edge("pricing", toolkit.END)
team.add_edge("ask_details", toolkit.END)
bakery = toolkit.System("Bakery", graph=team, context=rules)

for text in (first, confirmed):
    response = bakery.run({"message": text})
    if not response.ok:
        raise RuntimeError("The service failed.")
    print(response.data["summary"])
    if text == confirmed:
        offer = response
```

```text
Please confirm the quantity, currency and budget.
Baguette + 6 mini rolls · 264.60 MXN · 35.40 MXN left
```

<details>

<summary>Evaluate the handoff</summary>

An incomplete request must have no price. A confirmed request must keep all six portions and the fee-inclusive total. Both branches are part of the test.

```python
def right_handoff(result, case):
    d = result.data
    if case["name"] == "ask":
        return {
            "ok": result.ok
            and d["decision"] == "ask"
            and d["total"] == 0
        }
    return {
        "ok": result.ok
        and d["count"] == 6
        and d["currency"] == "MXN"
        and d["total"] == 26460
        and d["verified"]
        and d["decision"] == "offer"
    }


team_test = toolkit.Eval(
    "Ask or quote",
    unit=bakery,
    cases=(
        {"name": "ask", "input": {"message": first}},
        {"name": "offer", "input": {"message": confirmed}},
    ),
    checks=(right_handoff,),
)
report = team_test.run()
observed_orders = {run.execution_id: run.data for run in report.walk()}
for case in report.data["cases"]:
    seen = observed_orders[case["execution_id"]]
    expected_step = (
        "a question with no price"
        if case["name"] == "ask"
        else "six rolls for 264.60 MXN"
    )
    print(
        f"Team handoff: expected {expected_step}; observed {seen['summary']} "
        f"{'PASS' if case['ok'] else 'FAIL'}."
    )
```

```text
Team handoff: expected a question with no price; observed Please confirm the quantity, currency and budget. PASS.
Team handoff: expected six rolls for 264.60 MXN; observed Baguette + 6 mini rolls · 264.60 MXN · 35.40 MXN left PASS.
```

</details>

### 10. Approval · record the choice separately

Marisol says yes to the amount she saw. Record that explicit choice separately from the model’s interpretation. This is a simulated approval, not a payment.

```python
@toolkit.tool
def accept_quote(
    quote_id: str,
    count: int,
    currency: str,
    total: int,
    approved_currency: str,
    approved_total: int,
    approved: bool,
) -> dict:
    """Accept only the amount and currency the customer explicitly approved."""
    if not approved or (currency, total) != (
        approved_currency,
        approved_total,
    ):
        return {"accepted": False}
    return {
        "accepted": True,
        "quote_id": quote_id,
        "count": count,
        "currency": currency,
        "total": total,
    }


approval = {
    "quote_id": offer.execution_id,
    "count": offer.data["count"],
    "currency": offer.data["currency"],
    "total": offer.data["total"],
    "approved_currency": "MXN",
    "approved_total": 26460,
    "approved": True,
}
accepted = accept_quote.run(approval)
print(
    f"Marisol accepted {accepted.data['total'] / 100:.2f} {accepted.data['currency']}."
)

approval_test = toolkit.Eval(
    "Reject changed price",
    unit=accept_quote,
    cases=(
        {
            "input": {**approval, "approved_total": 26461},
            "expected": {"data": {"accepted": False}},
        },
    ),
)
approval_report = approval_test.run()
print(
    "Approval check: expected a changed amount to be rejected; "
    + (
        "observed rejection. PASS."
        if approval_report.ok
        else "check failed. FAIL."
    )
)
```

```text
Marisol accepted 264.60 MXN.
Approval check: expected a changed amount to be rejected; observed rejection. PASS.
```

<details>

<summary>What this approval step verifies</summary>

The application supplies the quote ID, amount and currency from its existing RunResult. The Tool compares the submitted amount and currency with the customer's explicit approval. It does not authenticate a customer or retrieve a quote from a durable registry. No payment is made.

</details>

### 11. Memory · answer the follow-up

In this order, Marisol and five roommates each take one roll. The count field measures rolls; the receipt lesson assumes six equal shares for these six people. The receipt Agent searches by quote ID, not by the last entry. Each answer carries that same accepted quote forward, so repeated questions do not turn the assistant’s reply into a new price.

<details>

<summary>See the connections</summary>

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#e8f0fc","primaryTextColor":"#1b2a43","lineColor":"#94a3b8","fontFamily":"Arial","fontSize":"16px","clusterBkg":"#f7f9fc","clusterBorder":"#cbd5e1"},"flowchart":{"curve":"basis","nodeSpacing":30,"rankSpacing":35,"subGraphTitleMargin":{"top":12,"bottom":24},"padding":16}}}%%
flowchart LR
    accTitle: Remember an explicit acceptance and find it by quote ID
    O["Verified quote"]:::input --> A("accept_quote
    Exact approved amount"):::tool
    U["Marisol approves
    Currency + amount"]:::input --> A
    A --> M[("Conversation Memory
    Accepted quote reference")]:::knowledge
    Q["Split this quote ID"]:::input --> R["Receipt Agent
    Python Runtime"]:::owner
    R --> T("split_receipt"):::tool
    M -. find by ID .-> T
    T --> X["44.10 MXN each
    Same accepted amount"]:::output
    X -. remember same quote reference .-> M
    classDef input fill:#f1f5f9,stroke:#94a3b8,color:#334155,stroke-width:1.5px
    classDef owner fill:#ede9fe,stroke:#8b5cf6,color:#4c1d95,stroke-width:2px
    classDef execute fill:#dbeafe,stroke:#60a5fa,color:#1e3a8a,stroke-width:1.5px
    classDef tool fill:#e0f2fe,stroke:#38bdf8,color:#0c4a6e,stroke-width:1.5px
    classDef knowledge fill:#fef3c7,stroke:#eab308,color:#713f12,stroke-width:1.5px
    classDef output fill:#dcfce7,stroke:#4ade80,color:#14532d,stroke-width:1.5px
    classDef check fill:#ffe4e6,stroke:#fb7185,color:#881337,stroke-width:1.5px
    classDef decision fill:#fff7ed,stroke:#fb923c,color:#7c2d12,stroke-width:1.5px

```

</details>

```python
memory = toolkit.Memory(capacity=2)
memory.remember(accepted)


@toolkit.tool
def split_receipt(quote_id: str) -> dict:
    """Find the accepted quote in this conversation and split the original total."""
    for entry in reversed(memory.read()):
        root = next(
            step
            for step in entry["lineage"]["steps"]
            if step["step_id"] == entry["execution_id"]
        )
        saved = root["evidence"]["data"]
        if saved.get("accepted") and saved.get("quote_id") == quote_id:
            each, extra = divmod(saved["total"], saved["count"])
            return {**saved, "each": each, "extra_cents": extra}
    return {"accepted": False, "needs_receipt": True}


receipt_agent = toolkit.Agent(
    "Receipt assistant",
    memory=memory,
    runtime=toolkit.runtime(provider="python-runtime"),
    skills=(toolkit.skill(name="receipts", tools=(split_receipt,)),),
)

answers = []
for number in range(1, 5):
    split = receipt_agent.run({"quote_id": offer.execution_id})
    if not split.ok or not split.data.get("accepted"):
        raise RuntimeError("The accepted quote was lost.")
    answers.append(split.data)

# Read only this conversation's accepted quote. Other IDs must not match.
missing = receipt_agent.run({"quote_id": "another-customer"})
answer = answers[0]
same_quote = all(a["quote_id"] == offer.execution_id for a in answers)
same_total = all(a["total"] == offer.data["total"] for a in answers)
print(
    f"Each person owes {answer['each'] / 100:.2f} {answer['currency']}, including the fee."
)
if answer["extra_cents"]:
    print(f"Allocate one extra cent to {answer['extra_cents']} people.")
print(
    f"Checked {len(answers)} follow-up questions: "
    f"{'the same quote and amount every time' if same_quote and same_total else 'CHECK FAILED'}."
)
print(
    "A different quote needs its own receipt."
    if missing.data.get("needs_receipt")
    else "Receipt lookup check failed."
)
sale = {
    "count": offer.data["count"],
    "yen": offer.data["yen"],
    "fee": offer.data["fee"],
    "total": offer.data["total"],
    "unit": rules.data["menu"][offer.data["size"]],
}
```

```text
Each person owes 44.10 MXN, including the fee.
Checked 4 follow-up questions: the same quote and amount every time.
A different quote needs its own receipt.
```

### 12. Environment · serve the morning queue

Yui orders in Japanese, Léa in French and Sam asks for a bitcoin quote in satoshis. Each gets a named System and a fresh order State. The team definitions and menu are shared. This example does not process payments.

<details>

<summary>See the connections</summary>

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#e8f0fc","primaryTextColor":"#1b2a43","lineColor":"#94a3b8","fontFamily":"Arial","fontSize":"16px","clusterBkg":"#f7f9fc","clusterBorder":"#cbd5e1"},"flowchart":{"curve":"basis","nodeSpacing":30,"rankSpacing":35,"subGraphTitleMargin":{"top":12,"bottom":24},"padding":16}}}%%
flowchart TD
    accTitle: Separate customer Systems reuse the same team and rules
    E["Saturday Environment
    Customer records + shift state"]:::owner --> M["Marisol System"]:::owner
    E --> Y["Yui System"]:::owner
    E --> L["Léa System"]:::owner
    E --> S["Sam System"]:::owner
    M --> T["Shared team definition
    Reception + Pricing"]:::execute
    Y --> T
    L --> T
    S --> T
    C["Context
    Menu + currency rules"]:::knowledge -. same source .-> T
    T --> O["One result per customer"]:::output
    O --> U["Update state
    Count offers only"]:::execute
    O -. record .-> V["Eval
    All four prices and decisions"]:::check
    classDef input fill:#f1f5f9,stroke:#94a3b8,color:#334155,stroke-width:1.5px
    classDef owner fill:#ede9fe,stroke:#8b5cf6,color:#4c1d95,stroke-width:2px
    classDef execute fill:#dbeafe,stroke:#60a5fa,color:#1e3a8a,stroke-width:1.5px
    classDef tool fill:#e0f2fe,stroke:#38bdf8,color:#0c4a6e,stroke-width:1.5px
    classDef knowledge fill:#fef3c7,stroke:#eab308,color:#713f12,stroke-width:1.5px
    classDef output fill:#dcfce7,stroke:#4ade80,color:#14532d,stroke-width:1.5px
    classDef check fill:#ffe4e6,stroke:#fb7185,color:#881337,stroke-width:1.5px
    classDef decision fill:#fff7ed,stroke:#fb923c,color:#7c2d12,stroke-width:1.5px

```

</details>

```python
customers = {"Marisol": confirmed, "Yui": yui, "Léa": lea, "Sam": sam}


class CustomerOrder(ServiceOrder):
    customer: str


floor = toolkit.Graph(CustomerOrder)
for name in customers:
    service = toolkit.System(
        name + " service", graph=team, context=rules
    )
    floor.add_node(name, service)
    floor.add_edge(name, toolkit.END)


def select_customer(order: CustomerOrder):
    return order.customer


floor.add_conditional_edges(toolkit.START, select_customer)


def update_shift(state, record, result):
    return {
        "offers": state["offers"]
        + int(result.ok and result.data["decision"] == "offer")
    }


shift = toolkit.Environment(
    "Saturday",
    graph=floor,
    context=rules,
    records=tuple(
        {"customer": name, "message": text}
        for name, text in customers.items()
    ),
    state={"offers": 0},
    update=update_shift,
)
day = shift.run()
if not day.ok:
    raise RuntimeError("The shift failed.")
for name, row in zip(customers, day.data["outputs"]):
    print(name, "→", row["summary"])
```

```text
Marisol → Baguette + 6 mini rolls · 264.60 MXN · 35.40 MXN left
Yui → Baguette + 4 regular rolls · 1,800 JPY · 200 JPY left
Léa → Even the minis cost 12.60 EUR. Please choose another basket.
Sam → Baguette + 2 regular rolls · 7,200 sats · 800 sats left
```

<details>

<summary>Evaluate the morning</summary>

Ken wants to leave the counter with the same confidence he has in the oven timer. Check each customer's identity, currency, amount and decision independently, then check the whole morning and count its offers. Three baskets fit; Léa still needs another choice. This Eval repeats the four reviewed conversations. An Eval targeting a model-backed team would repeat provider calls.

```python
expected_morning = {
    "Marisol": ("MXN", 26460, "offer"),
    "Yui": ("JPY", 1800, "offer"),
    "Léa": ("EUR", 1260, "hold"),
    "Sam": ("sats", 7200, "offer"),
}


def customer_checks(rows):
    checks = []
    for name, expected in expected_morning.items():
        matches = [row for row in rows if row.get("customer") == name]
        observed = (
            tuple(matches[0].get(key) for key in ("currency", "total", "decision"))
            if len(matches) == 1 else None
        )
        checks.append((name, expected, observed, observed == expected))
    return checks


def right_morning(result, case):
    rows = result.data["outputs"]
    return {
        "ok": result.ok
        and len(rows) == len(expected_morning)
        and all(passed for _, _, _, passed in customer_checks(rows))
        and result.data["summary"]["state"]["offers"] == 3
    }


shift_test = toolkit.Eval(
    "Four customer decisions",
    unit=shift,
    cases=({"input": {}},),
    checks=(right_morning,),
)
report = shift_test.run()
observed_morning = next(
    run.data
    for run in report.walk()
    if run.execution_id == report.data["cases"][0]["execution_id"]
)


def describe_outcome(outcome):
    if outcome is None:
        return "missing or duplicate customer"
    currency, total, decision = outcome
    decimals = rules.data["currencies"].get(currency, {}).get("decimals")
    if decimals is None or not isinstance(total, int):
        return f"{total} {currency} / {decision}"
    return f"{total / 10**decimals:,.{decimals}f} {currency} / {decision}"


for name, expected, observed, passed in customer_checks(observed_morning["outputs"]):
    print(
        f"{name}: expected {describe_outcome(expected)}; "
        f"observed {describe_outcome(observed)}. {'PASS' if passed else 'FAIL'}."
    )

offers = observed_morning["summary"]["state"]["offers"]
print(f"Morning: expected 3 offers; observed {offers}. {'PASS' if report.ok else 'FAIL'}.")
```

```text
Marisol: expected 264.60 MXN / offer; observed 264.60 MXN / offer. PASS.
Yui: expected 1,800 JPY / offer; observed 1,800 JPY / offer. PASS.
Léa: expected 12.60 EUR / hold; observed 12.60 EUR / hold. PASS.
Sam: expected 7,200 sats / offer; observed 7,200 sats / offer. PASS.
Morning: expected 3 offers; observed 3. PASS.
```

</details>

<details>

<summary>Recorded OpenAI walkthrough · measured usage</summary>

These measurements belong to the recorded OpenAI walkthrough. The main recipe on this page uses reviewed examples and makes no provider requests. The business functions and graph are unchanged.

| Execution | HTTP requests | Input tokens | Output tokens |
| --- | ---: | ---: | ---: |
| Reception · two turns | 4 | 2,467 | 153 |
| Reception Eval · three cases | 6 | 3,962 | 232 |
| System · two turns | 4 | 2,959 | 153 |
| System Eval · both branches | 4 | 3,057 | 153 |
| Environment · four customers | 8 | 9,451 | 312 |
| Environment Eval | 8 | 9,493 | 312 |

**Measured total · 34 provider requests, 31,389 input tokens and 1,315 output tokens.** The SDK inference_requests counts matched the HTTP ledger. Model answers can vary between runs. These are measured tokens, not a provider invoice.

</details>

The [validation notes](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/tokyo/Agentic_Systems_Tokyo_Reviewed.verification.md) distinguish the recorded live run, this offline check and the unexecuted opt-in recipe. [Structured execution evidence](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/tokyo/Systems_Tokyo_JACA_v3.evidence.json) retains data, IDs and events.

### Keep the story after the kernel closes

Marisol has her price, the number of rolls and a record of the amount she accepted. Next Saturday she asks for the same basket. Memory belongs to this process. To keep the record after it closes, [continue with Agentic Wallet](https://github.com/JacoboGGLeon/agentic_wallet/blob/main/README.md#from-zero-to-hero).

## Tutorials

Run this example in the [offline notebook](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/tokyo/Agentic_Systems_Tokyo_Reviewed.executed.ipynb) and inspect [its outputs](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/tokyo/Agentic_Systems_Tokyo_Reviewed.executed.html). The main recipe directly declares a Python runtime. The separate OpenAI recipe directly declares the model runtime. Start offline, then choose a request budget before enabling the model-backed cells.

Explore the concepts separately in the [tutorial index](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/README.md).

## Runtime, Providers and Integrations

A provider runs the model. A framework controls how an agent uses it. You can combine agents that use different providers and check their work between steps.

| Runtime | Prepare | Example |
| --- | --- | --- |
| `python-runtime` | Base SDK and one operation | [Python](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/providers/00_python.md) |
| `openai-runtime` | OpenAI extra, model and credentials | [OpenAI](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/providers/01_openai.md) |
| `ollama-runtime` | Local server or a separate cloud profile | [Ollama](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/providers/02_ollama.md) |
| `bedrock-runtime` | Bedrock extra, region and either IAM session or API key | [Bedrock](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/providers/03_bedrock.md) |
| `vllm-runtime` | Client and a separately running compatible endpoint | [vLLM](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/providers/04_vllm_serving.md) |

Use [LangGraph](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/frameworks/01_langgraph.md) to study orchestration. Compare the native loop with [OpenAI Agents](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/frameworks/02_openai_agents.md) and [Strands](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/frameworks/03_strands.md). Review supported operations for each provider and framework before switching a production workflow.

[Agentic Wallet](https://github.com/JacoboGGLeon/agentic_wallet) can persist the execution history locally or on S3. To continue into chapter II, use Wallet 1.5.0 with Systems 2.2.0 on Python 3.11–3.14.

## Documentation

[Documentation home](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/README.md) · [Public API](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/API_214_SURFACE.md) · [Architecture](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/ARCHITECTURE.md) · [Release notes](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/RELEASE_NOTES_220.md) · [Roadmap](https://github.com/JacoboGGLeon/agentic_systems/blob/main/ROADMAP.md)

### Install the Agentic Systems Skill

[Download the ChatGPT or Codex Skill](https://raw.githubusercontent.com/JacoboGGLeon/agentic_systems/main/downloads/agentic-systems-skill-2.2.0.zip) and import it into your assistant. Ask it to check for Systems 2.2.0 and help you build your first Tool. Check the version in the Python environment where you will run the example. The ZIP contains guidance for your assistant. Install the Python package separately.

## CLI and Diagnostics

```bash
# Inspect the available API and check local configuration.
agentic-systems api
agentic-systems doctor --text
agentic-systems doctor --json --provider openai
agentic-systems skill info
```

Doctor reports local configuration and installed dependencies. A detected credential still needs a separate service check. [CLI reference](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/CLI.md) explains which options make network requests.

## Quality gate

[Runnable Tokyo notebook](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/tokyo/Agentic_Systems_Tokyo_Reviewed.ipynb)

Review [validation scope](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/VALIDATION_220.md), [quality runs](https://github.com/JacoboGGLeon/agentic_systems/actions/workflows/quality.yml) and [mutation results](https://github.com/JacoboGGLeon/agentic_systems/actions/workflows/mutation.yml). The badges describe the current branch. Use the release manifest to identify exact distribution bytes. A successful offline test does not establish access to an external service.

## Design principles

- Put each decision where it can be tested. Keep deterministic rules explicit.
- Give each Agent a capability and each System a workflow.
- Keep failed executions and successful ones inspectable.
- Distinguish a provider configuration from a measured live result.

## Contact

[Report a reproducible issue](https://github.com/JacoboGGLeon/agentic_systems/issues) · [Project repository](https://github.com/JacoboGGLeon/agentic_systems) · [Author](https://www.linkedin.com/in/jacoboggleon/)

## Optional native MCP · local 2.4 candidate

The approved Tokyo walkthrough above targets published 2.2.0. The isolated
2.4.0.dev0 candidate adds optional native MCP Tools and explicitly selected JSON
resources, with no model or actor framework required. Native Skills also support
`pricing.tools[0]` and `pricing.tools['quote']`. See the [local MCP guide](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/MCP_240.md)
for the two-process synthetic Tokyo example and the initial loopback-only profile.
This candidate has not been published or certified as a release.

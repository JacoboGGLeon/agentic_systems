"""Two-turn bakery demonstration. Offline by default."""

import agentic_systems as toolkit
from pydantic import BaseModel, ConfigDict

from .counter import MENU, Order, Decision, _quote, _prepare

FIRST = "One of those with little bones for the ofrenda. Give me media docena of something sweet, please."
QUESTION = (
    "¿Pan de muerto tradicional sin relleno? ¿Qué sabores y presupuesto prefieres?"
)
SECOND = (
    FIRST
    + "\n"
    + QUESTION
    + "\n¡Ese mero! One person doesn't eat chocolate. Surprise me. Máximo 300 MXN."
)


class Intent(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    traditional_confirmed: bool
    servings: int | None
    vanilla_required: bool | None
    budget_mxn: int | None


class Message(BaseModel):
    text: str


@toolkit.tool(input_schema=Message)
def transcript(message: Message) -> dict:
    """Replay reviewed fixtures only. Unknown requests require clarification."""
    text = message.text
    if text == SECOND:
        return Intent(
            traditional_confirmed=True,
            servings=6,
            vanilla_required=True,
            budget_mxn=300,
        ).model_dump()
    return Intent(
        traditional_confirmed=False,
        servings=6 if text == FIRST else None,
        vanilla_required=None,
        budget_mxn=None,
    ).model_dump()


def receptionist(mode="offline", *, session=None):
    if mode == "offline":
        return toolkit.Agent(
            "Reception",
            runtime=toolkit.runtime(provider="python-runtime"),
            skills=(toolkit.skill(name="fixtures", tools=(transcript,)),),
        )
    if mode == "local":
        options = dict(provider="openai-runtime", model="gpt-4.1-mini")
    elif mode == "aws" and session is not None:
        options = dict(
            provider="bedrock-runtime",
            model="amazon.nova-pro-v1:0",
            region="us-east-1",
            session=session,
        )
    else:
        raise ValueError("Choose offline, local or aws with an IAM session")
    return toolkit.Agent(
        "Reception",
        runtime=toolkit.runtime(
            **options, max_retries=0, max_turns=1, max_tool_calls=0, max_tokens=256
        ),
        instructions="""Read the bilingual bakery dialogue in text. Return JSON only.
        Ofrenda and bones suggest pan de muerto but require explicit confirmation
        of traditional unfilled bread. Ese mero confirms the proposed bread.
        Media docena means six pastries. A guest avoiding chocolate needs vanilla.
        Extract whole Mexican pesos separately from servings. Use null for unknowns
        and false for unconfirmed bread. Never infer consent to buy.
        Use exactly four flat fields: traditional_confirmed (boolean),
        servings (integer or null), vanilla_required (boolean or null),
        budget_mxn (integer or null). Until the customer answers, leave
        unmentioned preferences and budget null. Omit prose and Markdown.""",
        contract={"output_schema": Intent.model_json_schema()},
    )


def language_eval():
    def expected(confirmed, count, vanilla, pesos):
        return dict(
            traditional_confirmed=confirmed,
            servings=count,
            vanilla_required=vanilla,
            budget_mxn=pesos,
        )

    return toolkit.Eval(
        "Dialogue",
        unit=receptionist(),
        cases=tuple(
            {"input": {"text": text}, "expected": {"data": data}}
            for text, data in [
                (FIRST, expected(False, 6, None, None)),
                (SECOND, expected(True, 6, True, 300)),
                ("Those!", expected(False, None, None, None)),
            ]
        ),
    )


class Visit(BaseModel):
    text: str
    traditional_confirmed: bool = False
    servings: int | None = None
    vanilla_required: bool | None = None
    budget_mxn: int | None = None
    proposals: list[dict] = []
    decision: str = ""
    question: str = ""


@toolkit.tool(input_schema=Visit)
def plan(v: Visit, *, context: toolkit.Context) -> dict:
    """Try regular then mini, maintaining servings and respecting stock."""
    if not (
        v.traditional_confirmed
        and v.servings
        and 1 <= v.servings <= 12
        and v.vanilla_required is not None
        and v.budget_mxn is not None
        and v.budget_mxn >= 0
    ):
        return {"decision": "clarify", "proposals": [], "question": QUESTION}
    proposals = []
    menu = context.data or MENU.data
    for prefix in ("", "mini_"):
        vanilla, chocolate = prefix + "vanilla", prefix + "chocolate"
        count = v.servings
        low = max(int(v.vanilla_required), count - menu["stock"].get(chocolate, 0))
        high = min(count, menu["stock"].get(vanilla, 0))
        if low > high:
            continue
        n = min(high, max(low, (count + 1) // 2))
        items = {"traditional": 1, vanilla: n, chocolate: count - n}
        result = _quote(
            Order(
                folio="LON-0211",
                items={k: q for k, q in items.items() if q},
                budget=v.budget_mxn * 100,
            ),
            menu,
        )
        proposals.append(result)
        if result["status"] == "ask":
            return {"decision": "confirm", "proposals": proposals}
    return {"decision": "no_offer", "proposals": proposals}


def sequence(state, *nodes):
    graph = toolkit.Graph(state)
    previous = toolkit.START
    for name, node in nodes:
        graph.add_node(name, node)
        graph.add_edge(previous, name)
        previous = name
    graph.add_edge(previous, toolkit.END)
    return graph


def bakery(mode="offline", *, session=None, menu=MENU):
    planner = toolkit.Agent(
        "Planner", graph=sequence(Visit, ("options", plan)), context=menu
    )
    return toolkit.System(
        "Bakery",
        graph=sequence(
            Visit,
            ("reception", receptionist(mode, session=session)),
            ("planner", planner),
        ),
        context=menu,
    )


class Sale(BaseModel):
    items: dict[str, int]
    folio: str
    budget: int
    accepted_offer: dict | None = None
    stock: dict[str, int]
    sold: list[str]
    status: str = ""


@toolkit.tool(input_schema=Sale)
def checkout(s: Sale) -> dict:
    """Recheck availability and consent using the current episode inventory."""
    if s.folio in s.sold:
        return {"status": "duplicate"}
    order = Decision.model_validate(s.model_dump(exclude={"status", "stock", "sold"}))
    result = _prepare(order, dict(MENU.data, stock=s.stock))
    return {"status": result["status"]}


def day(records, stock=None):
    def observe(record, state):
        return {**record, "stock": state["stock"], "sold": state["sold"]}

    def update(state, record, result):
        if not result.ok:
            raise ValueError(result.errors)
        outcome = result.data["status"]
        next_stock = dict(state["stock"])
        sold = list(state["sold"])
        if outcome == "ready":
            for sku, q in record["items"].items():
                next_stock[sku] -= q
            sold.append(record["folio"])
        return {
            "stock": next_stock,
            "sold": sold,
            "outcomes": [*state["outcomes"], outcome],
        }

    return toolkit.Environment(
        "Saturday",
        graph=sequence(Sale, ("checkout", checkout)),
        records=tuple(records),
        state={
            "stock": dict(MENU.data["stock"] if stock is None else stock),
            "sold": [],
            "outcomes": [],
        },
        observe=observe,
        update=update,
    )

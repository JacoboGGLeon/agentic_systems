"""Offline London bakery fixture. All monetary amounts use integer minor units."""

import json

import agentic_systems as toolkit
from pydantic import BaseModel, ConfigDict, Field


class Order(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    folio: str = Field(min_length=1)
    items: dict[str, int]
    budget: int = Field(ge=0)


CATALOG = {
    "traditional": (300, 20),
    "filled": (450, 10),
    "chocolate": (150, 30),
    "vanilla": (150, 30),
    "mini_chocolate": (125, 24),
    "mini_vanilla": (125, 24),
}
MENU = toolkit.Context(
    {
        "prices": {sku: price for sku, (price, _) in CATALOG.items()},
        "stock": {sku: stock for sku, (_, stock) in CATALOG.items()},
        "mxn_per_gbp": 24,
        "fee_bps": 500,
    }
)


def selections():
    """Return fresh confirmed preferences for two candidate sizes."""
    for prefix in ("", "mini_"):
        yield Order(
            folio="LON-0211",
            items={"traditional": 1, prefix + "chocolate": 3, prefix + "vanilla": 3},
            budget=30000,
        ).model_dump()


def _quote(order, menu):
    menu = menu or MENU.data
    if not all(key in menu for key in ("stock", "prices")):
        return {"status": "missing_terms"}
    items = order.items
    if not items or any(q <= 0 for q in items.values()):
        return {"status": "invalid_quantity"}
    if not items.keys() <= menu["prices"].keys():
        return {"status": "unknown_product"}
    if any(q > menu["stock"].get(k, 0) for k, q in items.items()):
        return {"status": "unavailable"}
    rate = menu.get("mxn_per_gbp")
    fee_bps = menu.get("fee_bps")
    if type(rate) is not int or rate <= 0 or type(fee_bps) is not int or fee_bps < 0:
        return {"status": "missing_terms"}
    pence = sum(menu["prices"][k] * q for k, q in items.items())
    base = pence * rate
    fee = (base * fee_bps + 5000) // 10000
    total = base + fee
    return {
        "status": "ask" if total <= order.budget else "over_budget",
        "remaining": order.budget - total,
        "offer": {
            "folio": order.folio,
            "items": items,
            "gbp_pence": pence,
            "mxn_per_gbp": rate,
            "fee_bps": fee_bps,
            "base_mxn_cents": base,
            "fee_mxn_cents": fee,
            "total_mxn_cents": total,
        },
    }


@toolkit.tool(input_schema=Order)
def quote(order: Order, *, context: toolkit.Context) -> dict:
    """Check inventory and price the basket without reserving stock."""
    return _quote(order, context.data)


class Decision(Order):
    accepted_offer: dict | None = None


def _prepare(order: Decision, menu: dict) -> dict:
    current = _quote(order, menu)
    if current["status"] != "ask":
        return {"status": current["status"]}
    if json.dumps(order.accepted_offer, sort_keys=True) != json.dumps(
        current["offer"], sort_keys=True
    ):
        return {"status": "confirmation_required"}
    return {"status": "ready", "folio": order.folio, "items": order.items}


@toolkit.tool(input_schema=Decision)
def prepare(order: Decision, *, context: toolkit.Context) -> dict:
    """Simulate readiness only for the agreed basket at current terms."""
    return _prepare(order, context.data)


counter = toolkit.skill(name="bakery", tools=(quote, prepare))

"""Read two restricted receipts without resubmitting an order."""

import json
from pathlib import Path

import agentic_systems as toolkit
import agentic_wallet as walletkit

from .counter import MENU, quote

# Reference cents per million input and output tokens, excluding infrastructure.
RATES = {
    "offline": (0, 0),
    "gpt-4.1-mini": (40, 160),
    "amazon.nova-pro-v1:0": (80, 320),
}


@toolkit.tool
def digital_receipt(folio: str, model: str, turns: list[dict]) -> dict:
    """Compute inference expense in hundred-millionths of a USD."""
    rates = RATES[model]
    if len(turns) != 2 or len({t["id"] for t in turns}) != 2:
        raise ValueError("Expected two distinct root executions")
    for t in turns:
        for k in ("requests", "input_tokens", "output_tokens"):
            if type(t[k]) is not int or t[k] < 0:
                raise ValueError("Missing usage")
        if t["requests"] != int(model != "offline") or (
            model == "offline" and (t["input_tokens"] or t["output_tokens"])
        ):
            raise ValueError("Inconsistent inference accounting")
    incoming = sum(t["input_tokens"] for t in turns)
    outgoing = sum(t["output_tokens"] for t in turns)
    return dict(
        folio=folio,
        model=model,
        input_tokens=incoming,
        output_tokens=outgoing,
        requests=sum(t["requests"] for t in turns),
        cents_per_million=list(rates),
        usd_1e8=incoming * rates[0] + outgoing * rates[1],
    )


def save_cost(root, model, opening, visit, *, destination=None):
    turns = []
    for result in (opening, visit):
        usage = result.usage
        default = 0 if model == "offline" else None
        turns.append(
            dict(
                id=result.execution_id,
                requests=usage.get("inference_requests", default),
                input_tokens=usage.get("input_tokens", default),
                output_tokens=usage.get("output_tokens", default),
            )
        )
    options = (
        destination("business") if destination else {"path": str(root / "business")}
    )
    with walletkit.capture(**options):
        cost = digital_receipt.run(
            dict(
                folio=visit.data["proposals"][-1]["offer"]["folio"],
                model=model,
                turns=turns,
            )
        )
    if not cost.ok:
        raise ValueError(cost.errors)
    with (root / "business" / "cost-id.json").open("x", encoding="utf8") as file:
        json.dump({"execution_id": cost.execution_id}, file)
    return cost.data


def read(folder, kind="receipt", *, destination=None):
    folder = Path(folder).resolve()
    key = json.loads((folder / (kind + "-id.json")).read_bytes())["execution_id"]
    options = destination(folder.name) if destination else {"path": str(folder)}
    return walletkit.open(**options).execution(key).result().data


@toolkit.tool
def reconcile(personal: dict, business: dict) -> dict:
    """Check the Saturday fixture against the original FX terms."""
    base = business["gbp_pence"] * 24
    fee = (base * 500 + 5000) // 10000
    return {
        "matches": all(
            personal[k] == business[k] for k in ("folio", "gbp_pence", "items")
        )
        and personal["mxn_per_gbp"] == 24
        and personal["fee_mxn_cents"] == fee
        and personal["total_mxn_cents"] == base + fee
    }


def verify(root, *, destination=None):
    personal, business = (
        read(root / role, destination=destination) for role in ("personal", "business")
    )
    cost = read(root / "business", "cost", destination=destination)
    if cost["folio"] != business["folio"]:
        raise ValueError("Wrong digital receipt")
    cases = tuple(
        {
            "input": {"personal": {**personal, **change}, "business": business},
            "expected": {"data": {"matches": not change}},
        }
        for change in (
            {},
            {"folio": "other"},
            {"total_mxn_cents": personal["total_mxn_cents"] + 1},
            {"items": {}},
            {"fee_mxn_cents": 0},
        )
    )
    result = toolkit.Eval("Reconciliation", unit=reconcile, cases=cases).run()
    if not result.ok or not result.check_invariants().ok:
        raise ValueError("Reconciliation failed")
    return {"folio": personal["folio"], "matches": True, "cost": cost}


def ask(folder, question, *, new_folio=None, budget=None, menu=MENU, destination=None):
    """Answer a small set of explicit questions using only one receipt folder."""
    folder = Path(folder)
    receipt = read(folder, destination=destination)
    if folder.name == "personal":
        if question == "¿Qué compré?":
            return {
                "items": receipt["items"],
                "total_mxn_cents": receipt["total_mxn_cents"],
            }
        if question == "¿Puedo pedir lo mismo?":
            if not new_folio or new_folio == receipt["folio"] or budget is None:
                raise ValueError("Supply a fresh reference and budget")
            result = quote.run(
                dict(folio=new_folio, items=receipt["items"], budget=budget),
                context=menu,
            )
            if not result.ok:
                raise ValueError(result.errors)
            return result.data
    if folder.name == "business":
        if question == "¿Por qué minis?":
            return {
                "proposals_gbp_pence": receipt["attempts"],
                "selected": receipt["items"],
                "steps": receipt["steps"],
            }
        if question == "¿Cuánto costó la inferencia?":
            return read(folder, "cost", destination=destination)
    raise ValueError("Unsupported question for this receipt")

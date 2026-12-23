"""Record two restricted views of a completed simulated checkout."""

from pathlib import Path

import agentic_systems as toolkit
import agentic_wallet as walletkit


@toolkit.tool
def customer_receipt(
    folio: str,
    items: dict,
    gbp_pence: int,
    mxn_per_gbp: int,
    fee_mxn_cents: int,
    total_mxn_cents: int,
) -> dict:
    """Keep the customer's basket and conversion terms."""
    return dict(
        folio=folio,
        items=items,
        gbp_pence=gbp_pence,
        mxn_per_gbp=mxn_per_gbp,
        fee_mxn_cents=fee_mxn_cents,
        total_mxn_cents=total_mxn_cents,
    )


@toolkit.tool
def shop_receipt(
    folio: str, items: dict, gbp_pence: int, steps: list[str], attempts: list[int]
) -> dict:
    """Keep only the shop amounts, proposed prices and execution route."""
    return dict(
        folio=folio, items=items, gbp_pence=gbp_pence, steps=steps, attempts=attempts
    )


def record(root, visit, shift, index, *, destination=None):
    """Project before capture. Use a new local directory per demonstration."""
    if not visit.ok or not shift.ok or visit.data["decision"] != "confirm":
        raise ValueError("Missing quote or shift")
    offer = visit.data["proposals"][-1]["offer"]
    sale = shift.data["outputs"][index]
    if sale["status"] != "ready" or sale["accepted_offer"] != offer:
        raise ValueError("Offer was not prepared")
    common = {k: offer[k] for k in ("folio", "items", "gbp_pence")}
    customer = {
        **common,
        **{k: offer[k] for k in ("mxn_per_gbp", "fee_mxn_cents", "total_mxn_cents")},
    }
    shop = dict(
        common,
        steps=[s["title"] for s in visit.lineage().to_dict()["steps"]],
        attempts=[
            p["offer"]["gbp_pence"] for p in visit.data["proposals"] if "offer" in p
        ],
    )
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=False)
    ids = {}
    for label, tool, data in [
        ("personal", customer_receipt, customer),
        ("business", shop_receipt, shop),
    ]:
        (root / label).mkdir()
        options = destination(label) if destination else {"path": str(root / label)}
        with walletkit.capture(**options):
            result = tool.run(data)
        if (
            not result.ok
            or walletkit.open(**options).execution(result.execution_id).evidence()
            != result.evidence()
        ):
            raise ValueError("Could not verify " + label)
        ids[label] = result.execution_id
    return ids

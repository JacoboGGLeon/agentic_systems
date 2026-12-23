"""Run python -m examples.bakery.saturday NEW_DIRECTORY with both SDKs."""

import argparse
import json
from pathlib import Path

import agentic_systems as toolkit

from .receipts import record
from .review import save_cost
from .service import FIRST, SECOND, bakery, day, language_eval


def saturday(root):
    restaurant = bakery()
    opening = restaurant.run({"text": FIRST})
    if not opening.ok or opening.data["decision"] != "clarify":
        raise ValueError("Clarification required")
    print(opening.data["question"])
    visit = restaurant.run({"text": SECOND})
    if not visit.ok or visit.data["decision"] != "confirm":
        raise ValueError("No viable basket")
    for proposal in visit.data["proposals"]:
        print(proposal["status"], proposal["offer"]["total_mxn_cents"] / 100, "MXN")
    offer = visit.data["proposals"][-1]["offer"]
    # Scripted customer approval of exactly the reviewed price and basket.
    if (
        offer["items"] != {"traditional": 1, "mini_chocolate": 3, "mini_vanilla": 3}
        or offer["total_mxn_cents"] != 26460
    ):
        raise ValueError("Ask the customer again")
    purchase = dict(
        folio=offer["folio"], items=offer["items"], budget=30000, accepted_offer=offer
    )
    environment = day([purchase])
    shift = environment.run()
    if not shift.ok or shift.data["summary"]["state"]["outcomes"] != ["ready"]:
        raise ValueError("Checkout stopped")
    checks = [
        language_eval(),
        toolkit.Eval(
            "Selection",
            unit=restaurant,
            cases=({"input": {"text": SECOND}},),
            checks=(lambda r, c: {"ok": r.data["proposals"][-1]["offer"] == offer},),
        ),
        toolkit.Eval(
            "Inventory",
            unit=environment,
            cases=({"input": {}},),
            checks=(
                lambda r, c: {
                    "ok": r.data["summary"]["state"]["stock"]["traditional"] == 19
                },
            ),
        ),
    ]
    for check in checks:
        result = check.run()
        if not result.ok or not result.check_invariants().ok:
            raise ValueError(check.name)
        print(check.name, "PASS")
    ids = record(root, visit, shift, 0)
    for role, key in ids.items():
        (root / role / "receipt-id.json").write_text(
            json.dumps({"execution_id": key}), encoding="utf8"
        )
    print(save_cost(root, "offline", opening, visit))
    print("Ready", offer["folio"], "· local receipts", root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    saturday(parser.parse_args().directory)

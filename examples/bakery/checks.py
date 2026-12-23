"""Run from the repository root with python -m examples.bakery.checks."""

import agentic_systems as toolkit

from .counter import MENU, prepare, quote, selections


def case(data, **expected):
    return {"input": data, "expected": {"data": expected}}


def evaluations():
    regular, mini = selections()
    full = dict(
        folio="LON-0211",
        items=regular["items"],
        gbp_pence=1200,
        mxn_per_gbp=24,
        fee_bps=500,
        base_mxn_cents=28800,
        fee_mxn_cents=1440,
        total_mxn_cents=30240,
    )
    small = dict(
        full,
        items=mini["items"],
        gbp_pence=1050,
        base_mxn_cents=25200,
        fee_mxn_cents=1260,
        total_mxn_cents=26460,
    )
    approved = dict(mini, accepted_offer=small)
    yield toolkit.Eval(
        "Quotes",
        unit=quote,
        cases=(
            case(regular, status="over_budget", remaining=-240, offer=full),
            case(mini, status="ask", remaining=3540, offer=small),
            case(dict(mini, budget=26460), status="ask", remaining=0, offer=small),
            case(
                dict(mini, budget=26459),
                status="over_budget",
                remaining=-1,
                offer=small,
            ),
            case(dict(mini, items={"traditional": 21}), status="unavailable"),
            case(dict(mini, items={"other": 1}), status="unknown_product"),
            case(dict(mini, items={"vanilla": 0}), status="invalid_quantity"),
            case(dict(mini, items={"vanilla": -1}), status="invalid_quantity"),
            case(dict(mini, items={}), status="invalid_quantity"),
        ),
    )
    yield toolkit.Eval(
        "Consent",
        unit=prepare,
        cases=(
            case(mini, status="confirmation_required"),
            case(approved, status="ready", folio="LON-0211", items=mini["items"]),
            case(dict(regular, accepted_offer=full), status="over_budget"),
            case(dict(approved, budget=26459), status="over_budget"),
            case(dict(approved, folio="OTHER"), status="confirmation_required"),
            case(
                dict(approved, items={"traditional": 1}), status="confirmation_required"
            ),
            case(
                dict(mini, accepted_offer=dict(small, total_mxn_cents=26461)),
                status="confirmation_required",
            ),
        ),
    )


def main():
    for evaluation in evaluations():
        result = evaluation.run()
        if not result.ok or not result.check_invariants().ok:
            raise ValueError((evaluation.name, result.errors, result.data))
        print(evaluation.name, len(evaluation.cases), "PASS")
    for basket in selections():
        result = quote.run(basket, context=MENU)
        if not result.ok:
            raise ValueError(result.errors)
        print(result.data)


if __name__ == "__main__":
    main()

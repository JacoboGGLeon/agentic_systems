"""Offline acceptance tests for the London bakery."""

from copy import deepcopy

import pytest

from examples.bakery.checks import evaluations
from examples.bakery.counter import MENU, prepare, quote, selections
from agentic_systems import Context


@pytest.mark.parametrize("evaluation", list(evaluations()), ids=lambda unit: unit.name)
def test_evaluations(evaluation):
    result = evaluation.run()
    assert result.ok and result.check_invariants().ok
    assert not result.usage.get("inference_requests", 0)


def test_two_choices_preserve_breakfast_and_inventory():
    initial = deepcopy(MENU.data)
    for basket in selections():
        assert basket["items"]["traditional"] == 1
        assert sum(basket["items"].values()) == 7
        assert any(key.endswith("vanilla") for key in basket["items"])
        assert quote.run(basket, context=MENU).ok
    assert MENU.data == initial


@pytest.mark.parametrize("change", ["stock", "price", "fee", "missing_rate"])
def test_recheck_before_preparation(change):
    _, mini = selections()
    offer = quote.run(mini, context=MENU).data["offer"]
    changed = deepcopy(MENU.data)
    expected = "confirmation_required"
    if change == "stock":
        changed["stock"]["mini_vanilla"] = 2
        expected = "unavailable"
    elif change == "price":
        changed["prices"]["traditional"] += 1
    elif change == "fee":
        changed["fee_bps"] += 1
    else:
        del changed["mxn_per_gbp"]
        expected = "missing_terms"
    result = prepare.run(dict(mini, accepted_offer=offer), context=Context(changed))
    assert result.ok and result.data == {"status": expected}


def test_round_half_up_once_for_the_basket():
    _, mini = selections()
    menu = Context(dict(MENU.data, mxn_per_gbp=1))
    offer = quote.run(mini, context=menu).data["offer"]
    assert offer["fee_mxn_cents"] == 53  # 52.5 centavos
    assert offer["total_mxn_cents"] == 1103

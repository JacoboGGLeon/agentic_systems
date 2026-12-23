"""Reader acceptance checks. No model or cloud access."""

import pytest

walletkit = pytest.importorskip("agentic_wallet", minversion="1.5.0")


def test_readback(tmp_path):
    from examples.bakery.review import ask, verify
    from examples.bakery.saturday import saturday

    root = tmp_path / "new"
    saturday(root)
    a, b = root / "personal", root / "business"

    def snapshot():
        return [walletkit.open(path=str(path)).usage().to_dict() for path in (a, b)]

    before = snapshot()
    assert verify(root)["cost"]["requests"] == 0
    assert ask(a, "¿Qué compré?")["total_mxn_cents"] == 26460
    assert ask(b, "¿Por qué minis?")["proposals_gbp_pence"] == [1200, 1050]
    with pytest.raises(ValueError):
        ask(a, "¿Cuánto costó la inferencia?")
    with pytest.raises(ValueError):
        ask(b, "¿Qué compré?")
    with pytest.raises(ValueError):
        ask(a, "¿Puedo pedir lo mismo?", new_folio="LON-0211", budget=30000)
    assert (
        ask(a, "¿Puedo pedir lo mismo?", new_folio="next", budget=1)["status"]
        == "over_budget"
    )
    assert snapshot() == before


@pytest.mark.parametrize(
    "model,amount", [("gpt-4.1-mini", 56000), ("amazon.nova-pro-v1:0", 112000)]
)
def test_rate_examples(model, amount):
    from examples.bakery.review import digital_receipt

    turns = [
        dict(id=str(i), requests=1, input_tokens=464, output_tokens=59)
        for i in range(2)
    ]
    payload = dict(folio="test", model=model, turns=turns)
    assert digital_receipt.run(payload).data["usd_1e8"] == amount
    assert not digital_receipt.run(dict(payload, turns=[turns[0]] * 2)).ok

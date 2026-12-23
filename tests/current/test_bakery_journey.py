"""Bilingual bakery acceptance tests without provider traffic."""

import json
from unittest.mock import Mock

import pytest
import agentic_systems as toolkit

from examples.bakery.service import (
    FIRST,
    QUESTION,
    SECOND,
    MENU,
    bakery,
    day,
    receptionist,
    language_eval,
)


def test_routes():
    assert receptionist("local").runtime.model == "gpt-4.1-mini"
    session = Mock(region_name="us-east-1")
    runtime = receptionist("aws", session=session).runtime
    assert runtime.model == "amazon.nova-pro-v1:0" and runtime.region == "us-east-1"
    session.client.assert_not_called()
    with pytest.raises(ValueError):
        receptionist("aws")


def test_dialogue():
    assert language_eval().run().ok
    for text in (FIRST, "Those!"):
        r = bakery().run({"text": text})
        assert r.ok and r.data["question"] == QUESTION and not r.data["proposals"]


@pytest.fixture
def trip():
    visit = bakery().run({"text": SECOND})
    assert visit.ok and visit.check_invariants().ok
    offers = [q["offer"] for q in visit.data["proposals"]]
    assert [o["total_mxn_cents"] for o in offers] == [30240, 26460]
    o = offers[-1]
    assert o["items"] == {"traditional": 1, "mini_vanilla": 3, "mini_chocolate": 3}
    a = dict(folio=o["folio"], items=o["items"], budget=30000, accepted_offer=o)
    b = dict(a, folio="second", accepted_offer=dict(o, folio="second"))
    shift = day(
        [dict(a, accepted_offer=None), dict(a, budget=1), a, a, b],
        dict(MENU.data["stock"], traditional=1),
    ).run()
    assert shift.ok and shift.check_invariants().ok
    return visit, shift


def test_shift(trip):
    state = trip[1].data["summary"]["state"]
    assert state["outcomes"] == [
        "confirmation_required",
        "over_budget",
        "ready",
        "duplicate",
        "unavailable",
    ]
    assert state["stock"] == dict(
        MENU.data["stock"], traditional=0, mini_vanilla=21, mini_chocolate=21
    )
    assert state["sold"] == ["LON-0211"]


def test_alternative_requires_vanilla():
    stock = {k: v for k, v in MENU.data["stock"].items() if "vanilla" not in k}
    r = bakery(menu=toolkit.Context(dict(MENU.data, stock=stock))).run({"text": SECOND})
    assert r.ok and r.data["decision"] == "no_offer"


def test_wallet_views(trip, tmp_path):
    w = pytest.importorskip("agentic_wallet", minversion="1.5.0")
    from examples.bakery.receipts import record

    root = tmp_path / "receipts"
    with pytest.raises(ValueError):
        record(root, *trip, 0)
    ids = record(root, *trip, 2)
    for role, other, forbidden in [
        ("personal", "business", ["attempts", "steps", "Reception"]),
        ("business", "personal", ["fee_mxn_cents", "total_mxn_cents", "mxn_per_gbp"]),
    ]:
        reader = w.open(path=str(root / role))
        assert reader.usage().execution_count == 1
        row = reader.execution(ids[role])
        assert row.result().data["folio"] == "LON-0211"
        evidence = json.dumps(row.evidence())
        assert not any(
            k in evidence for k in forbidden + ["budget", "ofrenda", "stock"]
        )
        with pytest.raises(w.NotFoundError):
            reader.execution(ids[other]).result()
    with pytest.raises(FileExistsError):
        record(root, *trip, 2)

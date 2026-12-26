"""Bilingual bakery acceptance tests without provider traffic."""

import json
from unittest.mock import Mock

import pytest
import agentic_systems as toolkit

@pytest.fixture
def service():
    # The example creates Context on import. Do that during test setup so an
    # invalid mutated Context is a test error, not a broken collection session.
    from examples.bakery import service
    return service


def test_routes(service):
    assert service.receptionist("local").runtime.model == "gpt-4.1-mini"
    session = Mock(region_name="us-east-1")
    runtime = service.receptionist("aws", session=session).runtime
    assert runtime.model == "amazon.nova-pro-v1:0" and runtime.region == "us-east-1"
    session.client.assert_not_called()
    with pytest.raises(ValueError):
        service.receptionist("aws")


def test_dialogue(service):
    assert service.language_eval().run().ok
    for text in (service.FIRST, "Those!"):
        r = service.bakery().run({"text": text})
        assert r.ok and r.data["question"] == service.QUESTION and not r.data["proposals"]


@pytest.fixture
def trip(service):
    visit = service.bakery().run({"text": service.SECOND})
    assert visit.ok and visit.check_invariants().ok
    offers = [q["offer"] for q in visit.data["proposals"]]
    assert [o["total_mxn_cents"] for o in offers] == [30240, 26460]
    o = offers[-1]
    assert o["items"] == {"traditional": 1, "mini_vanilla": 3, "mini_chocolate": 3}
    a = dict(folio=o["folio"], items=o["items"], budget=30000, accepted_offer=o)
    b = dict(a, folio="second", accepted_offer=dict(o, folio="second"))
    shift = service.day(
        [dict(a, accepted_offer=None), dict(a, budget=1), a, a, b],
        dict(service.MENU.data["stock"], traditional=1),
    ).run()
    assert shift.ok and shift.check_invariants().ok
    return visit, shift


def test_shift(trip, service):
    state = trip[1].data["summary"]["state"]
    assert state["outcomes"] == [
        "confirmation_required",
        "over_budget",
        "ready",
        "duplicate",
        "unavailable",
    ]
    assert state["stock"] == dict(
        service.MENU.data["stock"], traditional=0, mini_vanilla=21, mini_chocolate=21
    )
    assert state["sold"] == ["LON-0211"]


def test_alternative_requires_vanilla(service):
    stock = {k: v for k, v in service.MENU.data["stock"].items() if "vanilla" not in k}
    r = service.bakery(menu=toolkit.Context(dict(service.MENU.data, stock=stock))).run({"text": service.SECOND})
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

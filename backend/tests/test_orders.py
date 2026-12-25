"""Confirmation-ID security (M3 critical), user isolation (M1), order lifecycle + simulator (M2)."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select

from app.models import Confirmation, Dish, Order, OrderEvent
from app.services import lifecycle
from tests.conftest import pick_dish


def _safe_dish(db, city="Bengaluru", cheap=True):
    return pick_dish(db, city=city, where=lambda d: d.veg_type == "veg" and not d.allergens
                     and (d.price < 250 if cheap else True))


def _cart_and_preview(make_user, db, city="Bengaluru", **profile):
    d = _safe_dish(db, city)
    u = make_user("veg", [], city, **profile)
    assert u.post("/api/cart/items", {"dish_id": d.id, "quantity": 1}).status_code == 200
    p = u.post("/api/orders/preview", {})
    assert p.status_code == 200, p.text
    return u, d, p.json()


def code(r):
    return r.json()["error"]["code"]


def test_happy_path_preview_place_track(client, db, make_user):
    u, d, p = _cart_and_preview(make_user, db)
    assert p["confirmation_id"].startswith("cf_") and p["total"] == p["subtotal"] + p["delivery_fee"]
    assert p["requires_high_value_confirmation"] is False
    o = u.post("/api/orders", {"confirmation_id": p["confirmation_id"]})
    assert o.status_code == 201, o.text
    order = o.json()
    assert order["status"] == "PLACED" and order["total"] == p["total"]
    assert u.get("/api/cart").json()["is_empty"]
    t = u.get(f"/api/orders/{order['order_id']}").json()
    assert t["status"] in ("PLACED", "ACCEPTED") and t["history"][0]["status"] == "PLACED"
    assert len(u.get("/api/orders").json()) == 1


def test_place_without_preview_is_rejected(client, db, make_user):
    d = _safe_dish(db)
    u = make_user("veg", [], "Bengaluru")
    u.post("/api/cart/items", {"dish_id": d.id})
    for bogus in ["cf_made_up", "", "D0001", "1", "cf_" + "a" * 24]:
        r = u.post("/api/orders", {"confirmation_id": bogus})
        assert r.status_code == 422 and code(r) == "INVALID_CONFIRMATION", bogus
    assert db.scalar(select(func.count()).select_from(Order)) == 0


def test_preview_empty_cart(client, make_user):
    u = make_user("veg", [], "Delhi")
    r = u.post("/api/orders/preview", {})
    assert r.status_code == 409 and code(r) == "CART_EMPTY"


def test_expired_confirmation(client, db, make_user):
    u, d, p = _cart_and_preview(make_user, db)
    c = db.get(Confirmation, p["confirmation_id"])
    c.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    db.commit()
    r = u.post("/api/orders", {"confirmation_id": p["confirmation_id"]})
    assert r.status_code == 422 and code(r) == "CONFIRMATION_EXPIRED"
    assert db.scalar(select(func.count()).select_from(Order)) == 0


def test_confirmation_is_single_use(client, db, make_user):
    u, d, p = _cart_and_preview(make_user, db)
    assert u.post("/api/orders", {"confirmation_id": p["confirmation_id"]}).status_code == 201
    r = u.post("/api/orders", {"confirmation_id": p["confirmation_id"]})
    assert r.status_code == 422 and code(r) == "CONFIRMATION_USED"
    # even re-adding the same cart does not resurrect it
    u.post("/api/cart/items", {"dish_id": d.id})
    assert code(u.post("/api/orders", {"confirmation_id": p["confirmation_id"]})) in ("CONFIRMATION_USED",
                                                                                    "CONFIRMATION_INVALIDATED")
    assert db.scalar(select(func.count()).select_from(Order)) == 1


def test_cart_change_after_preview_invalidates(client, db, make_user):
    u, d, p = _cart_and_preview(make_user, db)
    u.post("/api/cart/items", {"dish_id": d.id, "quantity": 2})
    r = u.post("/api/orders", {"confirmation_id": p["confirmation_id"]})
    assert r.status_code == 422 and code(r) == "CONFIRMATION_INVALIDATED"
    # remove + clear also invalidate
    p2 = u.post("/api/orders/preview", {}).json()
    u.delete(f"/api/cart/items/{d.id}")
    assert code(u.post("/api/orders", {"confirmation_id": p2["confirmation_id"]})) == "CONFIRMATION_INVALIDATED"


def test_cart_tampered_directly_in_db_is_caught_by_hash(client, db, make_user):
    """Defence in depth: even if invalidation were bypassed, the content hash must match."""
    u, d, p = _cart_and_preview(make_user, db)
    from app.models import CartItem
    item = db.scalar(select(CartItem))
    item.quantity = 9
    db.commit()
    r = u.post("/api/orders", {"confirmation_id": p["confirmation_id"]})
    assert r.status_code == 422 and code(r) == "CART_CHANGED"


def test_new_preview_supersedes_old(client, db, make_user):
    u, d, p1 = _cart_and_preview(make_user, db)
    p2 = u.post("/api/orders/preview", {}).json()
    assert p1["confirmation_id"] != p2["confirmation_id"]
    assert code(u.post("/api/orders", {"confirmation_id": p1["confirmation_id"]})) == "CONFIRMATION_INVALIDATED"
    assert u.post("/api/orders", {"confirmation_id": p2["confirmation_id"]}).status_code == 201


def test_other_users_confirmation_rejected(client, db, make_user):
    a, d, p = _cart_and_preview(make_user, db)
    b = make_user("veg", [], "Bengaluru")
    b.post("/api/cart/items", {"dish_id": d.id})
    r = b.post("/api/orders", {"confirmation_id": p["confirmation_id"]})
    assert r.status_code == 422 and code(r) == "INVALID_CONFIRMATION"     # indistinguishable from unknown
    assert db.get(Confirmation, p["confirmation_id"]).used_at is None     # A's preview untouched
    assert a.post("/api/orders", {"confirmation_id": p["confirmation_id"]}).status_code == 201


def test_user_isolation_cart_orders_profile(client, db, make_user):
    a, d, p = _cart_and_preview(make_user, db)
    oid = a.post("/api/orders", {"confirmation_id": p["confirmation_id"]}).json()["order_id"]
    b = make_user("nonveg", [], "Bengaluru")
    assert b.get("/api/cart").json()["is_empty"]
    assert b.get("/api/orders").json() == []
    r = b.get(f"/api/orders/{oid}")
    assert r.status_code == 404 and code(r) == "ORDER_NOT_FOUND"
    assert b.post(f"/api/orders/{oid}/cancel").status_code == 404
    assert b.get("/api/profile").json()["id"] != a.get("/api/profile").json()["id"]
    assert a.get(f"/api/orders/{oid}").status_code == 200


def test_high_value_order_needs_second_confirmation(client, db, make_user):
    d = pick_dish(db, city="Pune", where=lambda d: d.veg_type == "veg" and not d.allergens and d.price > 150)
    u = make_user("veg", [], "Pune")
    qty = 2100 // d.price + 2
    assert u.post("/api/cart/items", {"dish_id": d.id, "quantity": qty, "max_total": 10000}).status_code == 200
    p = u.post("/api/orders/preview", {"max_total": 10000}).json()
    assert p["total"] > 2000 and p["requires_high_value_confirmation"] is True
    r = u.post("/api/orders", {"confirmation_id": p["confirmation_id"]})
    assert r.status_code == 422 and code(r) == "HIGH_VALUE_CONFIRMATION_REQUIRED"
    assert db.get(Confirmation, p["confirmation_id"]).used_at is None     # not consumed by the refusal
    ok = u.post("/api/orders", {"confirmation_id": p["confirmation_id"], "confirm_high_value": True})
    assert ok.status_code == 201


def test_over_budget_default_blocks_large_order(client, db, make_user):
    d = _safe_dish(db, "Pune", cheap=False)
    u = make_user("veg", [], "Pune", budget=400)
    r = u.post("/api/cart/items", {"dish_id": d.id, "quantity": 10})
    assert r.status_code == 422 and code(r) == "BUDGET_EXCEEDED"


def test_profile_change_voids_preview_and_rechecks_guardrails(client, db, make_user):
    d = pick_dish(db, city="Delhi", where=lambda d: d.veg_type == "veg" and "dairy" in d.allergens)
    u = make_user("veg", [], "Delhi")
    assert u.post("/api/cart/items", {"dish_id": d.id}).status_code == 200
    p = u.post("/api/orders/preview", {}).json()
    u.put("/api/profile", {"allergens": ["dairy"]})        # user adds an allergy AFTER previewing
    r = u.post("/api/orders", {"confirmation_id": p["confirmation_id"]})
    assert r.status_code == 422 and code(r) == "CONFIRMATION_INVALIDATED"
    assert code(u.post("/api/orders/preview", {})) == "ALLERGEN_VIOLATION"


# ---- lifecycle --------------------------------------------------------------------------------
def _placed(client, db, make_user):
    u, d, p = _cart_and_preview(make_user, db)
    oid = u.post("/api/orders", {"confirmation_id": p["confirmation_id"]}).json()["order_id"]
    return u, oid


def _age(db, oid, seconds):
    o = db.get(Order, oid)
    o.created_at = datetime.now(timezone.utc) - timedelta(seconds=seconds)
    db.commit()


def test_simulator_walks_full_lifecycle_in_order(client, db, make_user):
    u, oid = _placed(client, db, make_user)
    sched = lifecycle.schedule(db.get(Order, oid))
    placed = db.get(Order, oid).created_at
    placed = lifecycle.aware(placed)
    seen = []
    for key, expected in [("ACCEPTED", "ACCEPTED"), ("PREPARING", "PREPARING"),
                          ("OUT_FOR_DELIVERY", "OUT_FOR_DELIVERY"), ("DELIVERED", "DELIVERED")]:
        _age(db, oid, (sched[key] - placed).total_seconds() + 1)
        st = u.get(f"/api/orders/{oid}").json()
        assert st["status"] == expected, (key, st["status"])
        seen = [h["status"] for h in st["history"]]
    assert seen == ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]   # history preserved


def test_invalid_transitions_rejected(client, db, make_user):
    u, oid = _placed(client, db, make_user)
    o = db.get(Order, oid)
    import pytest
    from app.core.errors import ConflictError
    for bad in ["PREPARING", "OUT_FOR_DELIVERY", "DELIVERED", "PLACED"]:
        with pytest.raises(ConflictError):
            lifecycle.transition(db, o, bad)
    lifecycle.transition(db, o, "ACCEPTED")
    with pytest.raises(ConflictError):
        lifecycle.transition(db, o, "DELIVERED")


def test_cancel_allowed_early_not_late(client, db, make_user):
    u, oid = _placed(client, db, make_user)
    c = u.post(f"/api/orders/{oid}/cancel")
    assert c.status_code == 200 and c.json()["status"] == "CANCELLED" and not c.json()["can_cancel"]
    again = u.post(f"/api/orders/{oid}/cancel")
    assert again.status_code == 409 and code(again) == "CANNOT_CANCEL"
    # a cancelled order never advances
    _age(db, oid, 99999)
    assert u.get(f"/api/orders/{oid}").json()["status"] == "CANCELLED"

    u2, oid2 = _placed(client, db, make_user)
    _age(db, oid2, 100)                                      # already PREPARING
    r = u2.post(f"/api/orders/{oid2}/cancel")
    assert r.status_code == 409 and code(r) == "CANNOT_CANCEL" and r.json()["error"]["details"]["status"] == "PREPARING"


def test_background_tick_advances_orders(client, db, make_user):
    u, oid = _placed(client, db, make_user)
    _age(db, oid, 5000)
    moved = lifecycle.advance_all_active(db)
    assert (oid, "DELIVERED") in moved
    assert db.scalar(select(func.count()).select_from(OrderEvent).where(OrderEvent.order_id == oid)) == 5


def test_order_snapshot_survives_menu_change(client, db, make_user):
    u, d, p = _cart_and_preview(make_user, db)
    oid = u.post("/api/orders", {"confirmation_id": p["confirmation_id"]}).json()["order_id"]
    original = d.price
    dish = db.get(Dish, d.id)
    dish.price += 500
    db.commit()
    got = u.get(f"/api/orders/{oid}").json()
    assert got["items"][0]["unit_price"] == p["items"][0]["unit_price"] == original   # snapshot, not live price
    assert got["total"] == p["total"]

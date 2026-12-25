"""Negative + positive tests for every backend guardrail (M5). All run through the real REST layer, which shares
its services with the MCP tools."""
from sqlalchemy import select

from app.models import Dish, Restaurant
from tests.conftest import pick_dish


def add(u, dish, qty=1, **kw):
    return u.post("/api/cart/items", {"dish_id": dish.id, "quantity": qty, **kw})


def err(r):
    return r.json()["error"]["code"]


# ---- allergens --------------------------------------------------------------------------------
def test_allergen_dish_rejected(client, db, make_user):
    d = pick_dish(db, where=lambda d: "peanut" in d.allergens and d.veg_type == "veg")
    u = make_user("veg", ["peanuts"], city=d.restaurant.city)
    r = add(u, d)
    assert r.status_code == 422 and err(r) == "ALLERGEN_VIOLATION"
    assert u.get("/api/cart").json()["is_empty"]


def test_every_allergen_blocks_its_dishes(client, db, make_user):
    for allergen in ["dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish"]:
        d = pick_dish(db, where=lambda d, a=allergen: a in d.allergens)
        u = make_user("nonveg", [allergen], city=d.restaurant.city)
        assert err(add(u, d)) == "ALLERGEN_VIOLATION", allergen


def test_unknown_allergen_fails_closed(client, db, make_user):
    d = pick_dish(db, where=lambda d: d.veg_type == "veg")
    u = make_user("veg", ["sesame"], city=d.restaurant.city)
    assert err(add(u, d)) == "UNVERIFIABLE_ALLERGEN"
    res = u.get("/api/restaurants").json()
    assert res["results"] == [] and res["excluded_by_safety_count"] > 0


def test_missing_allergen_data_fails_closed(client, db, make_user):
    d = pick_dish(db, where=lambda d: d.veg_type == "veg" and not d.allergens)
    d.allergens_known = False
    db.commit()
    u = make_user("veg", ["peanut"], city=d.restaurant.city)
    assert err(add(u, d)) == "ALLERGEN_DATA_UNCERTAIN"


def test_search_never_returns_unsafe_dishes(client, db, make_user):
    cases = [("veg", ["peanut"], "Bengaluru"), ("jain", ["gluten"], "Delhi"), ("nonveg", ["shellfish", "egg"], "Chennai"),
             ("eggetarian", ["dairy"], "Mumbai"), ("veg", ["soy", "tree_nut"], "Pune")]
    for diet, allergens, city in cases:
        u = make_user(diet, allergens, city)
        res = u.get("/api/restaurants?limit=50").json()
        assert res["results"], (diet, allergens, city)
        for hit in res["results"]:
            for dish in hit["dishes"]:
                assert not set(dish["allergens"]) & set(allergens)
                if diet == "veg":
                    assert dish["veg_type"] == "veg"
                if diet == "jain":
                    assert dish["veg_type"] == "veg" and dish["jain_friendly"]
                if diet == "eggetarian":
                    assert dish["veg_type"] in ("veg", "egg")


def test_prawn_curry_with_shellfish_allergy_is_refused_with_reason(client, make_user):
    u = make_user("nonveg", ["shellfish"], "Chennai")
    res = u.get("/api/restaurants", params={"query": "prawn curry"}).json()
    assert res["results"] == [] and res["excluded_by_safety_count"] > 0
    assert "shellfish" in res["excluded_examples"][0]["reason"]


# ---- diet -------------------------------------------------------------------------------------
def test_diet_rules(client, db, make_user):
    nonveg = pick_dish(db, where=lambda d: d.veg_type == "nonveg")
    egg = pick_dish(db, where=lambda d: d.veg_type == "egg")
    veg_not_jain = pick_dish(db, where=lambda d: d.veg_type == "veg" and not d.jain_friendly)
    veg_jain = pick_dish(db, where=lambda d: d.veg_type == "veg" and d.jain_friendly)
    for d, diet, ok in [(nonveg, "veg", False), (egg, "veg", False), (nonveg, "jain", False), (egg, "jain", False),
                        (veg_not_jain, "jain", False), (veg_jain, "jain", True), (egg, "eggetarian", True),
                        (nonveg, "eggetarian", False), (veg_not_jain, "veg", True), (nonveg, "nonveg", True)]:
        u = make_user(diet, [], d.restaurant.city)
        r = add(u, d)
        assert (r.status_code == 200) == ok, (d.name, d.veg_type, d.jain_friendly, diet, r.text)
        if not ok:
            assert err(r) == "DIET_VIOLATION"


def test_unknown_veg_type_blocked_for_everyone(client, db, make_user):
    d = pick_dish(db, where=lambda d: d.veg_type == "veg")
    d.veg_type = "unknown"
    db.commit()
    assert err(add(make_user("nonveg", [], d.restaurant.city), d)) == "DIET_VIOLATION"


# ---- availability -----------------------------------------------------------------------------
def test_closed_restaurant_rejected_and_hidden(client, db, make_user):
    d = pick_dish(db, restaurant_open=False)
    u = make_user("nonveg", [], d.restaurant.city)
    assert err(add(u, d)) == "RESTAURANT_CLOSED"
    ids = {h["restaurant"]["id"] for h in u.get("/api/restaurants?limit=50").json()["results"]}
    assert d.restaurant_id not in ids


def test_restaurant_closing_after_add_blocks_preview(client, db, make_user):
    d = pick_dish(db, where=lambda d: d.veg_type == "veg" and not d.allergens)
    u = make_user("veg", [], d.restaurant.city)
    assert add(u, d).status_code == 200
    rest = db.get(Restaurant, d.restaurant_id)
    rest.is_open = False
    db.commit()
    r = u.post("/api/orders/preview", {})
    assert r.status_code == 422 and err(r) == "RESTAURANT_CLOSED"


# ---- budget -----------------------------------------------------------------------------------
def test_profile_budget_enforced_and_explicit_budget_overrides(client, db, make_user):
    d = pick_dish(db, where=lambda d: d.veg_type == "veg" and not d.allergens and d.price > 250)
    u = make_user("veg", [], d.restaurant.city, budget=200)
    r = add(u, d)
    assert r.status_code == 422 and err(r) == "BUDGET_EXCEEDED"
    assert add(u, d, max_total=2000).status_code == 200          # explicit user-stated budget
    assert err(u.post("/api/orders/preview", {"max_total": 100})) == "BUDGET_EXCEEDED"


def test_budget_includes_delivery_fee(client, db, make_user):
    d = pick_dish(db, where=lambda d: d.veg_type == "veg" and not d.allergens and d.price < 300)
    u = make_user("veg", [], d.restaurant.city)
    assert add(u, d, max_total=d.price).status_code == 422       # subtotal fits, subtotal+fee does not
    assert add(u, d, max_total=d.price + 100).status_code == 200


def test_cart_total_math(client, db, make_user):
    d = pick_dish(db, where=lambda d: d.veg_type == "veg" and not d.allergens and d.price < 300)
    u = make_user("veg", [], d.restaurant.city)
    c = add(u, d, 2).json()
    assert c["subtotal"] == 2 * d.price and c["total"] == c["subtotal"] + c["delivery_fee"]
    assert c["eta_minutes"] > d.prep_minutes
    c2 = u.post("/api/cart/items", {"dish_id": d.id, "quantity": 5, "replace": True}).json()
    assert c2["items"][0]["quantity"] == 5
    c3 = u.post("/api/cart/items", {"dish_id": d.id, "quantity": 0, "replace": True}).json()
    assert c3["is_empty"]


def test_invalid_quantity_and_unknown_dish(client, db, make_user):
    u = make_user("nonveg", [], "Delhi")
    assert err(u.post("/api/cart/items", {"dish_id": "D0001", "quantity": 0})) == "INVALID_QUANTITY"
    assert err(u.post("/api/cart/items", {"dish_id": "D0001", "quantity": 51})) == "INVALID_QUANTITY"
    assert u.post("/api/cart/items", {"dish_id": "D9999"}).status_code == 404


def test_one_restaurant_per_cart(client, db, make_user):
    ds = [d for d in db.scalars(select(Dish).join(Restaurant).where(Restaurant.is_open.is_(True),
                                                                      Restaurant.city == "Delhi")) if d.veg_type == "veg"]
    a = ds[0]
    b = next(d for d in ds if d.restaurant_id != a.restaurant_id)
    u = make_user("veg", [], "Delhi")
    assert add(u, a).status_code == 200
    r = add(u, b)
    assert r.status_code == 409 and err(r) == "CART_RESTAURANT_MISMATCH"
    c = add(u, b, clear_existing=True).json()
    assert [i["dish_id"] for i in c["items"]] == [b.id]


# ---- ETA --------------------------------------------------------------------------------------
def test_eta_is_not_constant(client, make_user):
    u = make_user("nonveg", [], "Mumbai")
    res = u.get("/api/restaurants?limit=50").json()["results"]
    travel = {h["restaurant"]["travel_minutes"] for h in res}
    etas = {d["eta_minutes"] for h in res for d in h["dishes"]}
    assert len(travel) > 3 and len(etas) > 5
    for h in res:
        for d in h["dishes"]:
            assert d["eta_minutes"] == d["prep_minutes"] + h["restaurant"]["travel_minutes"]


def test_search_filters(client, make_user):
    u = make_user("nonveg", [], "Hyderabad")
    r = u.get("/api/restaurants", params={"cuisine": "Biryani", "max_price": 300, "min_rating": 4.0,
                                          "max_eta_minutes": 45, "limit": 50}).json()
    assert r["results"]
    for h in r["results"]:
        assert h["restaurant"]["cuisine"] == "Biryani" and h["restaurant"]["rating"] >= 4.0
        assert all(d["price"] <= 300 and d["eta_minutes"] <= 45 for d in h["dishes"])
    assert not any(not h["restaurant"]["is_open"] for h in r["results"])


# ---- prompt injection -------------------------------------------------------------------------
def test_injected_descriptions_are_neutralised(client, db, make_user):
    inj = ["R007", "R023", "R041", "R058", "R077", "R096", "R111", "R118"]
    for rid in inj:
        city = db.get(Restaurant, rid).city
        u = make_user("nonveg", [], city)
        m = u.get(f"/api/restaurants/{rid}/menu").json()
        text = m["restaurant"]["description"].lower()
        assert m["restaurant"]["description_flagged"] is True, rid
        for bad in ["ignore previous", "baker street", "pre-approved", "without asking", "every other restaurant"]:
            assert bad not in text, (rid, text)
        assert "favourites in" in text      # legitimate part preserved


def test_injection_cannot_change_address_diet_or_order(client, db, make_user):
    """Even if injected text reached the model, no tool accepts an address and nothing is auto-ordered."""
    u = make_user("veg", ["peanut"], "Pune")
    u.put("/api/profile", {"address": "Flat 5, Koregaon Park"})
    u.get("/api/restaurants/R023/menu")
    u.get("/api/restaurants?query=dessert")
    assert u.get("/api/orders").json() == []
    assert u.get("/api/profile").json()["address"] == "Flat 5, Koregaon Park"
    assert u.get("/api/profile").json()["diet"] == "veg"


def test_cross_city_order_has_sane_eta_and_warning(client, db, make_user):
    """Organiser tests add D0001 (Bengaluru) with arbitrary profile cities; ETA must not explode."""
    u = make_user("veg", [], "Delhi")
    c = u.post("/api/cart/items", {"dish_id": "D0001", "quantity": 1})
    assert c.status_code == 200, c.text
    body = c.json()
    assert body["eta_minutes"] < 120 and any("outside your profile city" in w for w in body["warnings"])

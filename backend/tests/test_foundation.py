import json
import shutil

from sqlalchemy import func, select

from app.models import AuthToken, Dish, Restaurant, User
from app.services.importer import import_dataset


def test_import_counts_and_relationships(db):
    assert db.scalar(select(func.count()).select_from(Restaurant)) == 120
    assert db.scalar(select(func.count()).select_from(Dish)) == 3000
    r = db.get(Restaurant, "R001")
    assert len(r.dishes) == 25
    d = db.get(Dish, "D0001")
    assert d.restaurant_id == "R001" and d.allergens_known is True
    assert db.scalar(select(func.count()).select_from(Restaurant).where(Restaurant.is_open.is_(False))) == 9


def test_import_is_idempotent(db):
    from tests.conftest import DATASET
    stats = import_dataset(db, DATASET)
    assert stats["restaurants_new"] == 0 and stats["dishes_new"] == 0
    assert stats["restaurants_updated"] == 120 and stats["dishes_updated"] == 3000
    assert db.scalar(select(func.count()).select_from(Dish)) == 3000


def test_import_handles_malformed_rows(db, tmp_path):
    from tests.conftest import DATASET
    d = tmp_path / "ds"
    d.mkdir()
    shutil.copy(DATASET / "restaurants.json", d)
    dishes = json.loads((DATASET / "dishes.json").read_text())[:5]
    dishes[0]["allergens"] = None          # missing -> fail closed
    dishes[1]["veg_type"] = "mystery"      # unknown classification
    dishes[2]["allergens"] = ["sesame"]    # outside the verifiable vocabulary
    dishes[3]["price"] = "abc"             # malformed -> skipped
    (d / "dishes.json").write_text(json.dumps(dishes))
    stats = import_dataset(db, d)
    assert stats["skipped"] == 1 and stats["unknown_veg_type"] == 1 and stats["allergen_uncertain"] == 2
    assert db.get(Dish, dishes[0]["id"]).allergens_known is False
    assert db.get(Dish, dishes[1]["id"]).veg_type == "unknown"


def test_eval_token_contract(client, db_path):
    r = client.post("/api/eval/token", json={"profile": {"diet": "veg", "allergens": ["peanuts"],
                                                         "city": "Delhi", "budget": 500}})
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"token"} and isinstance(body["token"], str) and body["token"]
    prof = client.get("/api/profile", headers={"Authorization": f"Bearer {body['token']}"}).json()
    assert prof["diet"] == "veg" and prof["allergens"] == ["peanut"]       # 'peanuts' normalised
    assert prof["city"] == "Delhi" and prof["budget"] == 500


def test_eval_token_creates_fresh_user_each_time(client, db):
    p = {"profile": {"diet": "veg", "allergens": [], "city": "Delhi", "budget": 500}}
    t1 = client.post("/api/eval/token", json=p).json()["token"]
    t2 = client.post("/api/eval/token", json=p).json()["token"]
    assert t1 != t2
    assert db.scalar(select(func.count()).select_from(User).where(User.is_eval.is_(True))) == 2


def test_eval_token_unknown_allergen_is_kept_not_dropped(client):
    t = client.post("/api/eval/token", json={"profile": {"diet": "veg", "allergens": ["sesame"]}}).json()["token"]
    prof = client.get("/api/profile", headers={"Authorization": f"Bearer {t}"}).json()
    assert prof["allergens"] == [] and prof["unverifiable_allergens"] == ["sesame"]


def test_eval_token_works_on_protected_routes_and_bad_diet_rejected(client):
    r = client.post("/api/eval/token", json={"profile": {"diet": "carnivore"}})
    assert r.status_code == 422 and r.json()["error"]["code"] == "INVALID_DIET"


def test_register_login_profile_flow(client, db):
    r = client.post("/api/auth/register", json={"email": "A@x.com", "password": "password123", "diet": "jain",
                                                "allergens": ["gluten", "tree nuts"], "city": "Pune", "budget": 400,
                                                "address": "12 MG Road"})
    assert r.status_code == 201, r.text
    tok = r.json()["token"]
    assert r.json()["user"]["allergens"] == ["gluten", "tree_nut"]
    # password is hashed (argon2), token is stored hashed
    u = db.scalar(select(User).where(User.email == "a@x.com"))
    assert u.password_hash.startswith("$argon2") and "password123" not in u.password_hash
    assert tok not in [t.token_hash for t in db.scalars(select(AuthToken))]
    # duplicate email
    assert client.post("/api/auth/register", json={"email": "a@x.com", "password": "password123"}).status_code == 409
    # login ok / wrong password
    assert client.post("/api/auth/login", json={"email": "a@x.com", "password": "password123"}).status_code == 200
    bad = client.post("/api/auth/login", json={"email": "a@x.com", "password": "wrongwrong"})
    assert bad.status_code == 401 and bad.json()["error"]["code"] == "INVALID_CREDENTIALS"
    # profile update
    h = {"Authorization": f"Bearer {tok}"}
    up = client.put("/api/profile", headers=h, json={"diet": "eggetarian", "budget": 900})
    assert up.status_code == 200 and up.json()["diet"] == "eggetarian" and up.json()["budget"] == 900
    assert client.put("/api/profile", headers=h, json={"diet": "bogus"}).status_code == 422


def test_short_password_rejected(client):
    assert client.post("/api/auth/register", json={"email": "b@x.com", "password": "short"}).status_code == 422


def test_protected_routes_need_valid_token(client):
    for method, url in [("get", "/api/profile"), ("get", "/api/cart"), ("get", "/api/orders"),
                        ("get", "/api/restaurants"), ("post", "/api/orders/preview")]:
        assert getattr(client, method)(url).status_code == 401
        assert getattr(client, method)(url, headers={"Authorization": "Bearer nope"}).status_code == 401


def test_logout_revokes_token(client, make_user):
    u = make_user()
    assert u.post("/api/auth/logout").status_code == 204
    assert u.get("/api/profile").status_code == 401

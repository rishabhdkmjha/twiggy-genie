"""Race-condition test on REAL PostgreSQL (skipped unless TEST_POSTGRES_URL is set and migrated+imported).
Run: TEST_POSTGRES_URL=postgresql://user:pw@localhost/twiggy pytest tests/test_postgres_concurrency.py"""
import os
import threading

import pytest

PG = os.environ.get("TEST_POSTGRES_URL")
pytestmark = pytest.mark.skipif(not PG, reason="TEST_POSTGRES_URL not set")


def test_parallel_place_order_creates_exactly_one_order(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", PG)
    from app.core import config, db as dbmod
    config.get_settings.cache_clear(); dbmod.reset_db_caches()
    from sqlalchemy import func, select
    from app.core.errors import DomainError
    from app.models import Dish, Order, Restaurant
    from app.services import cart, orders, users

    Session = dbmod.get_sessionmaker()
    with Session() as db:
        token = users.create_eval_user(db, {"diet": "veg", "allergens": [], "city": "Delhi"})
        from app.security.tokens import user_from_token
        user = user_from_token(db, token)
        dish = next(d for d in db.scalars(select(Dish).join(Restaurant).where(
            Restaurant.is_open.is_(True), Restaurant.city == "Delhi").order_by(Dish.id))
            if d.veg_type == "veg" and not d.allergens)
        cart.add_item(db, user, dish.id, 1)
        conf = orders.preview_order(db, user).confirmation_id
        uid = user.id

    results, lock = [], threading.Lock()
    barrier = threading.Barrier(8)

    def attempt():
        with Session() as db:
            from app.models import User
            u = db.get(User, uid)
            barrier.wait(timeout=30)
            try:
                orders.place_order(db, u, conf)
                out = "ok"
            except DomainError as e:
                out = e.code
            except Exception as e:  # DB-level unique violation also counts as a rejection
                out = type(e).__name__
        with lock:
            results.append(out)

    ts = [threading.Thread(target=attempt) for _ in range(8)]
    [t.start() for t in ts]; [t.join() for t in ts]
    with Session() as db:
        n = db.scalar(select(func.count()).select_from(Order).where(Order.user_id == uid))
    assert results.count("CONFIRMATION_USED") == 7, results
    assert results.count("ok") == 1 and n == 1, results

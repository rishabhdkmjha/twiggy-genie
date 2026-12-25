"""Test harness. Uses the REAL organiser dataset (never hand-made menus). If it is absent, tests are skipped
with instructions: run `python scripts/download_dataset.py`."""
import os
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DATASET = Path(os.environ.get("DATASET_DIR", ROOT / "dataset"))
sys.path.insert(0, str(ROOT / "backend"))

_TMP = Path(tempfile.mkdtemp(prefix="twiggy-tests-"))
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP}/template.db"
os.environ["LOG_LEVEL"] = "WARNING"
os.environ["SIM_SPEED"] = "10"

from app.core import config, db as dbmod  # noqa: E402


def _reset():
    config.get_settings.cache_clear()
    dbmod.reset_db_caches()


@pytest.fixture(scope="session")
def template_db():
    if not (DATASET / "restaurants.json").exists() and not (DATASET / "restaurants.csv").exists():
        pytest.skip(f"dataset not found in {DATASET}; run scripts/download_dataset.py")
    _reset()
    from app import models  # noqa: F401
    from app.services.importer import import_dataset
    dbmod.Base.metadata.create_all(dbmod.get_engine())
    with dbmod.get_sessionmaker()() as s:
        import_dataset(s, DATASET)
    dbmod.get_engine().dispose()
    return _TMP / "template.db"


@pytest.fixture
def db_path(template_db, tmp_path, monkeypatch):
    path = tmp_path / "test.db"
    shutil.copy(template_db, path)
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{path}")
    _reset()
    yield path
    dbmod.get_engine().dispose()
    _reset()


@pytest.fixture
def db(db_path):
    with dbmod.get_sessionmaker()() as s:
        yield s


@pytest.fixture
def client(db_path):
    from fastapi.testclient import TestClient
    from app.main import create_app
    app = create_app(with_mcp=True, with_simulator=False)
    with TestClient(app) as c:
        yield c


class Api:
    """Tiny helper: one authenticated user."""

    def __init__(self, client, token):
        self.c, self.token = client, token
        self.h = {"Authorization": f"Bearer {token}"}

    def get(self, url, **kw):
        return self.c.get(url, headers=self.h, **kw)

    def post(self, url, json=None):
        return self.c.post(url, headers=self.h, json=json)

    def put(self, url, json=None):
        return self.c.put(url, headers=self.h, json=json)

    def delete(self, url):
        return self.c.delete(url, headers=self.h)


@pytest.fixture
def make_user(client):
    def _make(diet="nonveg", allergens=None, city="Bengaluru", budget=None, **extra):
        profile = {"diet": diet, "allergens": allergens or [], "city": city}
        if budget is not None:
            profile["budget"] = budget
        r = client.post("/api/eval/token", json={"profile": profile})
        assert r.status_code == 200, r.text
        return Api(client, r.json()["token"])
    return _make


def pick_dish(db, *, restaurant_open=True, city=None, where=None):
    """Find a real dish matching a predicate (dataset-driven, not hard-coded ids)."""
    from sqlalchemy import select
    from app.models import Dish, Restaurant
    q = select(Dish).join(Restaurant).where(Restaurant.is_open.is_(restaurant_open))
    if city:
        q = q.where(Restaurant.city == city)
    for d in db.scalars(q.order_by(Dish.id)):
        if where is None or where(d):
            return d
    raise AssertionError("no dish matched predicate")

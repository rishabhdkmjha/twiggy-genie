"""Idempotent dataset importer (upsert by primary key)."""
import csv
import json
import logging
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Dish, Restaurant
from app.services.allergens import CANONICAL

logger = logging.getLogger(__name__)
VEG_TYPES = {"veg", "egg", "nonveg"}


def _load(dir_: Path, stem: str) -> list[dict]:
    jp, cp = dir_ / f"{stem}.json", dir_ / f"{stem}.csv"
    if jp.exists():
        return json.loads(jp.read_text(encoding="utf-8"))
    if cp.exists():
        with cp.open(encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))
    raise FileNotFoundError(f"Neither {jp} nor {cp} found. Run scripts/download_dataset.py first.")


def _bool(v) -> bool:
    return v if isinstance(v, bool) else str(v).strip().lower() in ("true", "1", "yes")


def _allergens(v) -> tuple[list[str], bool]:
    """Returns (tokens, known). Missing/malformed => known=False so guardrails fail closed."""
    if v is None:
        return [], False
    if isinstance(v, str):
        v = [x for x in v.split(";") if x.strip()]
    if not isinstance(v, list):
        return [], False
    toks = [str(x).strip().lower() for x in v]
    return toks, all(t in CANONICAL for t in toks)


def import_dataset(db: Session, dataset_dir: str | Path) -> dict[str, int]:
    d = Path(dataset_dir)
    stats = dict(restaurants_new=0, restaurants_updated=0, dishes_new=0, dishes_updated=0, skipped=0,
                 allergen_uncertain=0, unknown_veg_type=0)
    # Avoid a SELECT and an autoflush per row on remote PostgreSQL.
    restaurants = {row.id: row for row in db.scalars(select(Restaurant))}
    rest_ids = set()
    for r in _load(d, "restaurants"):
        try:
            rid = str(r["id"]).strip()
            vals = dict(name=str(r["name"]), city=str(r["city"]), cuisine=str(r["cuisine"]),
                        description=str(r.get("description") or ""), lat=float(r["lat"]), lng=float(r["lng"]),
                        rating=float(r.get("rating") or 0), open_hours=str(r.get("open_hours") or ""),
                        is_open=_bool(r.get("is_open", False)),  # unknown => closed (fail safe)
                        price_band=int(r.get("price_band") or 2))
        except (KeyError, ValueError, TypeError) as exc:
            logger.warning("skip malformed restaurant %r: %s", r.get("id"), exc)
            stats["skipped"] += 1
            continue
        row = restaurants.get(rid)
        if row is None:
            restaurants[rid] = Restaurant(id=rid, **vals)
            db.add(restaurants[rid])
            stats["restaurants_new"] += 1
        else:
            for k, v in vals.items():
                setattr(row, k, v)
            stats["restaurants_updated"] += 1
        rest_ids.add(rid)
    db.flush()
    dishes = {row.id: row for row in db.scalars(select(Dish))}
    for x in _load(d, "dishes"):
        try:
            did, rid = str(x["id"]).strip(), str(x["restaurant_id"]).strip()
            if rid not in rest_ids:
                raise ValueError(f"unknown restaurant {rid}")
            toks, known = _allergens(x.get("allergens"))
            vt = str(x.get("veg_type", "")).strip().lower()
            if vt not in VEG_TYPES:
                stats["unknown_veg_type"] += 1
                vt = "unknown"
            if not known:
                stats["allergen_uncertain"] += 1
            vals = dict(restaurant_id=rid, name=str(x["name"]), veg_type=vt, jain_friendly=_bool(x.get("jain_friendly")),
                        spice_level=int(x.get("spice_level") or 0), allergens=toks, allergens_known=known,
                        price=int(float(x["price"])), prep_minutes=int(float(x["prep_minutes"])),
                        rating=float(x.get("rating") or 0))
        except (KeyError, ValueError, TypeError) as exc:
            logger.warning("skip malformed dish %r: %s", x.get("id"), exc)
            stats["skipped"] += 1
            continue
        row = dishes.get(did)
        if row is None:
            dishes[did] = Dish(id=did, **vals)
            db.add(dishes[did])
            stats["dishes_new"] += 1
        else:
            for k, v in vals.items():
                setattr(row, k, v)
            stats["dishes_updated"] += 1
    db.commit()
    return stats

#!/usr/bin/env python
"""Startup helper: if the DB has no restaurants, fetch the dataset (if absent) and import it. Idempotent."""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlalchemy import func, select  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.db import get_sessionmaker  # noqa: E402
from app.models import Dish, Restaurant  # noqa: E402
from app.services.importer import import_dataset  # noqa: E402

root = Path(__file__).resolve().parents[2]
with get_sessionmaker()() as db:
    r, d = db.scalar(select(func.count()).select_from(Restaurant)), db.scalar(select(func.count()).select_from(Dish))
    if r >= 120 and d >= 3000:
        print(f"dataset already loaded ({r} restaurants, {d} dishes)")
        sys.exit(0)
    ds = (Path(get_settings().dataset_dir) if Path(get_settings().dataset_dir).is_absolute() else root / "backend" / get_settings().dataset_dir).resolve()
    if not (ds / "restaurants.json").exists():
        subprocess.check_call([sys.executable, str(root / "scripts" / "download_dataset.py")])
        ds = root / "dataset"
    print(import_dataset(db, ds))

    if db.scalar(select(func.count()).select_from(Restaurant)) < 120 or db.scalar(select(func.count()).select_from(Dish)) < 3000:
        sys.exit("Dataset incomplete. Check the organiser files before deployment.")

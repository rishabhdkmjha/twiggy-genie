#!/usr/bin/env python
"""Import the Twiggy dataset into the configured DATABASE_URL (idempotent).
Usage: python scripts/import_dataset.py [dataset_dir]      (default: ../dataset)"""
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.config import get_settings  # noqa: E402
from app.core.db import get_sessionmaker  # noqa: E402
from app.services.importer import import_dataset  # noqa: E402

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    d = Path(sys.argv[1]) if len(sys.argv) > 1 else (Path(__file__).resolve().parents[1] / get_settings().dataset_dir)
    with get_sessionmaker()() as db:
        print(import_dataset(db, d))

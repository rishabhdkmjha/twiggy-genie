#!/usr/bin/env python
"""Download + extract the organiser dataset into ./dataset (kept out of git). Usage: python scripts/download_dataset.py"""
import io
import sys
import zipfile
from pathlib import Path
from urllib.request import urlopen

URL = "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip"
DEST = Path(__file__).resolve().parents[1] / "dataset"
NEEDED = {"restaurants.json", "dishes.json", "intents.json", "README.md"}

if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else URL
    data = open(src, "rb").read() if Path(src).exists() else urlopen(src, timeout=60).read()
    DEST.mkdir(exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for name in z.namelist():
            base = Path(name).name
            if base and not name.endswith("/") and ".." not in name:   # flatten, no path traversal
                (DEST / base).write_bytes(z.read(name))
    missing = NEEDED - {p.name for p in DEST.iterdir()}
    sys.exit(f"missing after extract: {missing}") if missing else print(f"dataset ready in {DEST}")

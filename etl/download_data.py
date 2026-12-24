"""Download UCI Online Retail II and convert it to CSV.

    python etl/download_data.py

Source: Chen, D. (2012). Online Retail II [Dataset]. UCI Machine Learning Repository.
https://doi.org/10.24432/C5CG6D  License: CC BY 4.0.

Writes data/raw/online_retail_II.zip (not committed), data/raw/online_retail_ii.csv (both sheets stacked,
with a `source_sheet` column) and data/raw/MANIFEST.json with row counts and SHA-256 checksums.
"""
from __future__ import annotations

import hashlib
import json
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

URL = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"
RAW = Path(__file__).resolve().parents[1] / "data" / "raw"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    zpath = RAW / "online_retail_II.zip"
    if not zpath.exists():
        print("Downloading", URL)
        req = urllib.request.Request(URL, headers={"User-Agent": "portfolio-analytics-etl"})
        with urllib.request.urlopen(req, timeout=300) as r, zpath.open("wb") as out:
            out.write(r.read())
    with zipfile.ZipFile(zpath) as z:
        names = [n for n in z.namelist() if n.lower().endswith(".xlsx")]
        assert len(names) == 1, names
        # Only the workbook is extracted, by its member name's basename (no paths from the archive are used).
        xlsx = RAW / "online_retail_II.xlsx"
        xlsx.write_bytes(z.read(names[0]))
    sheets = pd.read_excel(xlsx, sheet_name=None, dtype={"Invoice": str, "StockCode": str})
    frames = []
    for name, df in sheets.items():
        df = df.copy()
        df["source_sheet"] = name
        frames.append(df)
    data = pd.concat(frames, ignore_index=True)
    csv = RAW / "online_retail_ii.csv"
    data.to_csv(csv, index=False)
    manifest = {
        "downloaded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": URL, "doi": "10.24432/C5CG6D", "license": "CC BY 4.0",
        "zip_sha256": sha256(zpath), "csv_sha256": sha256(csv),
        "sheets": {k: len(v) for k, v in sheets.items()}, "rows": len(data),
    }
    (RAW / "MANIFEST.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()

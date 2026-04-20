#!/usr/bin/env python
"""
Lee todos los JSON del ZIP y genera data/processed/raw_cards.parquet
Usage:
    python scripts/load_jsons.py --zip data/raw/cards.zip
"""
import argparse, json, zipfile, pathlib, pandas as pd

def main(zip: str, out: str):
    rows = []
    with zipfile.ZipFile(zip) as z:
        for name in z.namelist():
            rows.extend(json.loads(z.read(name)))
    out = pathlib.Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_parquet(out, index=False)
    print(f"✅  Escribí {len(rows):,} filas en {out}")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", default="data/raw/cards.zip")
    ap.add_argument("--out", default="data/processed/raw_cards.parquet")
    main(**vars(ap.parse_args()))
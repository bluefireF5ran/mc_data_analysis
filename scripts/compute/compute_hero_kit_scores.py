"""
compute_hero_kit_scores.py
==========================
Pipeline script — evaluates every hero kit in the card pool using the
Hero Kit Model and writes `data/processed/hero_kit_scores.json`.

For each unique set_code that contains at least one hero card:
    1. Load the hero kit (hero form(s), alter-ego, signature cards, nemesis pack).
    2. Evaluate the kit using HeroEvaluator.evaluate_kit().
    3. Output a dict with kit_ert, kit_efficiency, effective stats, and components.

Kit ERT is a hero-vs-hero ranking tool only. Not comparable to card ERT.

Run with:
    python -m scripts.compute.compute_hero_kit_scores
from the project root.

Output: data/processed/hero_kit_scores.json
"""

import sys
from pathlib import Path

import json
import pandas as pd

# ─── Paths ───────────────────────────────────────────────────────────────────
ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(SRC))
DATA_PATH = ROOT / "data" / "processed" / "raw_cards.parquet"
OUTPUT_PATH = ROOT / "data" / "processed" / "hero_kit_scores.json"

sys.stdout.reconfigure(encoding="utf-8")


def main() -> None:
    df = pd.read_parquet(DATA_PATH)

    hero_sets = df[df["type_code"] == "hero"]["set_code"].unique().tolist()
    hero_sets.sort()

    from mcda.analytics.core.villain_context import ContextualValues
    from mcda.analytics.balance.hero_evaluator import HeroEvaluator

    ctx = ContextualValues()
    evaluator = HeroEvaluator(ctx)

    results = []
    skipped = 0

    for set_code in hero_sets:
        try:
            kit_eval = evaluator.evaluate_kit(set_code, df)
            if kit_eval is None:
                skipped += 1
                continue

            row = {
                "set_code": kit_eval.set_code,
                "hero_name": kit_eval.hero_name,
                "kit_ert": kit_eval.kit_ert,
                "kit_efficiency": kit_eval.kit_efficiency,
                "effective_atk": kit_eval.effective_atk,
                "effective_thw": kit_eval.effective_thw,
                "effective_def": kit_eval.effective_def,
                "effective_rec": kit_eval.effective_rec,
                "effective_hp": kit_eval.effective_hp,
                "components": kit_eval.components or {},
            }
            results.append(row)
        except Exception as e:
            skipped += 1
            print(f"  SKIP {set_code}: {e}", file=sys.stderr)

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    print(f"Wrote {len(results)} hero kit scores to {OUTPUT_PATH}")
    if skipped:
        print(f"Skipped {skipped} kits (missing data or errors)")


if __name__ == "__main__":
    main()

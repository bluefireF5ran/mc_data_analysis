"""
compute_tier_thresholds.py  —  Phase 5 reproducibility pipeline.

Evaluates all player cards with the universal context, computes ER efficiency
percentile breakpoints for each tier, and writes tier_thresholds.json.

Usage:
    python -m scripts.compute_tier_thresholds

Percentile targets (matching original tier intent):
    S+  top  2%  →  98th percentile cutoff
    S   top  7%  →  93rd percentile cutoff
    A   top 15%  →  85th percentile cutoff
    B   top 30%  →  70th percentile cutoff
    C   top 50%  →  50th percentile cutoff
    D   top 75%  →  25th percentile cutoff
    E   top 95%  →   5th percentile cutoff
    F   everything below E
"""
import sys
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

import numpy as np
import pandas as pd

from mcda.analytics.core.universal_context import build_universal_context
from mcda.analytics.balance.text_parser import CardTextParser
from mcda.analytics.balance.effect_valuer import EffectValuer
from mcda.analytics.balance.card_evaluator import CardEvaluator

from mcda.services.scoring.card_tiering_engine import (
    load_player_cards,
    evaluate_all,
    row_to_card_dict,
)
from mcda.analytics.balance.hero_ability_parser import HeroAbilityParser

OUTPUT_PATH = ROOT / "data" / "processed" / "tier_thresholds.json"

# Tier names ordered best → worst (excluding F which has no numeric threshold)
TIER_ORDER = ["S+", "S", "A", "B", "C", "D", "E"]

# Percentile cutoffs (from-bottom): top N% → (100 - N)th percentile
PERCENTILE_TARGETS = {
    "S+": 98,   # top 2%
    "S":  93,   # top 7%
    "A":  85,   # top 15%
    "B":  70,   # top 30%
    "C":  50,   # top 50%
    "D":  25,   # top 75%
    "E":   5,   # top 95%
}


def _build_hero_lookups(data_dir: Path) -> dict:
    all_cards = pd.read_parquet(data_dir / "raw_cards.parquet")
    hero_cards = all_cards[all_cards["type_code"] == "hero"]
    alter_ego_cards = all_cards[all_cards["type_code"] == "alter_ego"]

    hero_atk_lookup: dict = {}
    hero_thw_lookup: dict = {}
    hero_def_lookup: dict = {}
    hero_recovery_lookup: dict = {}
    hero_atk_boosted_lookup: dict = {}
    hero_thw_boosted_lookup: dict = {}
    hero_def_boosted_lookup: dict = {}

    for _, row in hero_cards.iterrows():
        sc = str(row.get("set_code", ""))
        atk = row.get("attack")
        thw = row.get("thwart")
        defense = row.get("defense")
        if atk and not pd.isna(atk):
            hero_atk_lookup[sc] = int(atk)
        if thw and not pd.isna(thw):
            hero_thw_lookup[sc] = int(thw)
        if defense and not pd.isna(defense):
            hero_def_lookup[sc] = int(defense)

        base_atk = int(atk) if atk and not pd.isna(atk) else 1
        base_thw = int(thw) if thw and not pd.isna(thw) else 1
        base_def = int(defense) if defense and not pd.isna(defense) else 1
        ba, bt, bd = HeroAbilityParser.get_hero_boosted_stats(sc, base_atk, base_thw, base_def)
        if ba != base_atk:
            hero_atk_boosted_lookup[sc] = ba
        if bt != base_thw:
            hero_thw_boosted_lookup[sc] = bt
        if bd != base_def:
            hero_def_boosted_lookup[sc] = bd

    for _, row in alter_ego_cards.iterrows():
        sc = str(row.get("set_code", ""))
        rec = row.get("recover")
        if rec and not pd.isna(rec):
            hero_recovery_lookup[sc] = int(rec)

    return dict(
        hero_atk_lookup=hero_atk_lookup,
        hero_thw_lookup=hero_thw_lookup,
        hero_def_lookup=hero_def_lookup,
        hero_recovery_lookup=hero_recovery_lookup,
        hero_atk_boosted_lookup=hero_atk_boosted_lookup,
        hero_thw_boosted_lookup=hero_thw_boosted_lookup,
        hero_def_boosted_lookup=hero_def_boosted_lookup,
    )


def compute_thresholds(data_dir: Path) -> dict:
    """Run full evaluation, return percentile threshold dict."""
    import re as _re

    df = load_player_cards(data_dir)
    lookups = _build_hero_lookups(data_dir)

    ctx = build_universal_context()
    parser = CardTextParser()
    valuer = EffectValuer(ctx)
    evaluator = CardEvaluator(valuer, parser)

    results = evaluate_all(evaluator, df, **lookups)

    # Exclude campaign-only cards from the distribution (they skew low)
    scores = []
    for ev, is_campaign, is_hero_specific, is_pvp in results:
        if is_campaign or is_pvp:
            continue
        if not math.isfinite(ev.er_efficiency):
            continue
        scores.append(ev.er_efficiency)

    scores_arr = np.array(scores)
    thresholds = {}
    for tier, pct in PERCENTILE_TARGETS.items():
        thresholds[tier] = round(float(np.percentile(scores_arr, pct)), 3)

    return {
        "num_cards_scored": len(scores),
        "num_cards_total": len(results),
        "score_min": round(float(scores_arr.min()), 3),
        "score_max": round(float(scores_arr.max()), 3),
        "score_mean": round(float(scores_arr.mean()), 3),
        "score_median": round(float(np.median(scores_arr)), 3),
        "thresholds": thresholds,
    }


def _load_existing() -> dict:
    if OUTPUT_PATH.exists():
        with open(OUTPUT_PATH, encoding="utf-8") as f:
            return json.load(f)
    return {}


def main():
    data_dir = ROOT / "data" / "processed"

    print("compute_tier_thresholds.py — Phase 5")
    print(f"  Percentile targets: {PERCENTILE_TARGETS}")

    old = _load_existing()

    print("\nEvaluating player cards...")
    result = compute_thresholds(data_dir)

    thresholds = result["thresholds"]

    # Delta report
    if old and "thresholds" in old:
        old_thr = old["thresholds"]
        print("\nDelta report:")
        print(f"  {'Tier':<4}  {'Old':>7}  {'New':>7}  {'Δ':>7}")
        for tier in TIER_ORDER:
            o = old_thr.get(tier, float("nan"))
            n = thresholds[tier]
            delta = n - o if isinstance(o, float) else 0.0
            flag = "  ← CHANGED" if abs(delta) > 0.001 else ""
            print(f"  {tier:<4}  {o:>7.3f}  {n:>7.3f}  {delta:>+7.3f}{flag}")
    else:
        print("\nNew thresholds:")
        for tier in TIER_ORDER:
            print(f"  {tier}: {thresholds[tier]:.3f}")

    print(f"\n  Cards scored: {result['num_cards_scored']} / {result['num_cards_total']}")
    print(f"  Score range: [{result['score_min']}, {result['score_max']}]")
    print(f"  Mean: {result['score_mean']:.3f}  Median: {result['score_median']:.3f}")

    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    print(f"\nSaved → {OUTPUT_PATH}")


if __name__ == "__main__":
    main()

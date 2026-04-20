"""
compute_attachment_env_ev.py  —  Phase 8 exploration script.

Parses attachment and environment encounter cards to compute data-driven EV.
Prints results and writes data/processed/attachment_env_ev.json.

Usage:
    python -m scripts.compute_attachment_env_ev
"""
import sys
import re
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd
import numpy as np

import mcda.analytics.core.mechanic_values as mv

DATA_DIR = ROOT / "data" / "processed"
OUTPUT_PATH = DATA_DIR / "attachment_env_ev.json"


def load_encounter_cards(type_code: str) -> pd.DataFrame:
    df = pd.read_parquet(DATA_DIR / "raw_cards.parquet")
    return df[df["type_code"] == type_code].copy()


# ---------------------------------------------------------------------------
# Stat debuff parsing (attachment cards): attack/scheme/hp reductions
# ---------------------------------------------------------------------------

STAT_DEBUFF_PATTERNS = [
    # e.g. "gets -2 ATK"  / "gets -1 THW"  / "-2 attack"
    (r'gets?\s*([+-]\d+)\s*(?:atk|attack)', "atk_delta"),
    (r'gets?\s*([+-]\d+)\s*(?:thw|thwart|sch|scheme)', "sch_delta"),
    (r'gets?\s*([+-]\d+)\s*(?:def|defense|guard)', "def_delta"),
    (r'gets?\s*([+-]\d+)\s*(?:hit\s*point|hp|health)', "hp_delta"),
    # "hero gets -X ATK" / "hero has -X ATK"
    (r'(?:hero|character|player)\s+(?:gets?|has)\s*([+-]\d+)\s*(?:atk|attack)', "hero_atk_delta"),
    (r'(?:hero|character|player)\s+(?:gets?|has)\s*([+-]\d+)\s*(?:thw|thwart)', "hero_thw_delta"),
    (r'(?:hero|character|player)\s+(?:gets?|has)\s*([+-]\d+)\s*(?:def|defense)', "hero_def_delta"),
]

FORCED_ACTION_PATTERNS = [
    r'\bforced\b',
    r'\bwhen revealed\b',
    r'\beach round\b',
    r'\beach player\s+(?:must|cannot|discards?)\b',
    r'\bcannot\s+(?:attack|thwart|use)\b',
    r'\bmust\s+(?:attack|deal)\b',
    r'\bplace\s+\d+\s+(?:threat|damage)\b',
    r'\bdeal\s+\d+\s+damage\b',
]

DAMAGE_PATTERN = re.compile(r'\bdeal\s+(\d+)\s+damage\b|\bplace\s+(\d+)\s+(?:damage|counter)', re.IGNORECASE)
THREAT_PATTERN = re.compile(r'\bplace\s+(\d+)\s+threat\b|\badd\s+(\d+)\s+threat\b|\bthreat\s+per\s+player\b', re.IGNORECASE)
SCHEME_BOOST_PATTERN = re.compile(r'\bgets?\s*\+(\d+)\s*(?:sch|scheme|thw)\b', re.IGNORECASE)


def parse_card_ev(text: str, name: str = "") -> dict:
    """Heuristic EV estimation for a single encounter card text."""
    text_l = text.lower()
    ev_components = {}

    # Damage
    for m in DAMAGE_PATTERN.finditer(text_l):
        dmg = int(m.group(1) or m.group(2) or 0)
        if dmg:
            ev_components["damage"] = ev_components.get("damage", 0) - dmg * mv.ER_BASELINES["damage_er"]

    # Threat placement
    for m in THREAT_PATTERN.finditer(text_l):
        thr = int(m.group(1) or m.group(2) or 0)
        if thr:
            ev_components["threat"] = ev_components.get("threat", 0) - thr * mv.ER_BASELINES["threat_er"]

    # Hero stat debuffs on attachment cards (-1 ATK etc.)
    for pattern, key in STAT_DEBUFF_PATTERNS:
        for m in re.finditer(pattern, text_l):
            delta = int(m.group(1))
            if delta < 0:
                # Attach to hero: hero loses delta stat each turn it stays
                if "atk" in key:
                    ev_components[key] = ev_components.get(key, 0) - abs(delta) * mv.ER_BASELINES["damage_er"]
                elif "thw" in key or "sch" in key:
                    ev_components[key] = ev_components.get(key, 0) - abs(delta) * mv.ER_BASELINES["threat_er"]
                elif "hp" in key:
                    ev_components[key] = ev_components.get(key, 0) - abs(delta) * mv.ER_BASELINES["heal_er"]

    # Forced-action / restriction penalty (flat -0.5 per forced action phrase)
    forced_count = sum(1 for p in FORCED_ACTION_PATTERNS if re.search(p, text_l))
    if forced_count > 0:
        ev_components["forced_action"] = -0.4 * min(forced_count, 3)

    # Cannot perform a basic action (exhaust restriction): -1 ER
    if re.search(r'cannot\s+(?:attack|thwart|basic\s+power|use\s+your)', text_l):
        ev_components["restriction"] = ev_components.get("restriction", 0) - 1.0

    total = sum(ev_components.values())
    return {"total": round(total, 3), "components": {k: round(v, 3) for k, v in ev_components.items()}}


def compute_type_ev(type_code: str) -> dict:
    df = load_encounter_cards(type_code)
    if df.empty:
        return {"count": 0, "mean_ev": None}

    results = []
    for _, row in df.iterrows():
        text = str(row.get("text", "") or "")
        name = str(row.get("name", ""))
        parsed = parse_card_ev(text, name)
        results.append({
            "name": name,
            "text_snippet": text[:120].replace("\n", " "),
            **parsed,
        })

    totals = [r["total"] for r in results if r["total"] != 0.0]
    all_totals = [r["total"] for r in results]
    non_zero = [r for r in results if r["total"] != 0.0]

    # Sort for inspection
    results_sorted = sorted(results, key=lambda r: r["total"])

    return {
        "count": len(results),
        "non_zero_count": len(totals),
        "mean_ev_all": round(float(np.mean(all_totals)), 3) if all_totals else None,
        "mean_ev_non_zero": round(float(np.mean(totals)), 3) if totals else None,
        "median_ev_all": round(float(np.median(all_totals)), 3) if all_totals else None,
        "worst_5": results_sorted[:5],
        "best_5": results_sorted[-5:],
        "sample_non_zero": non_zero[:10],
    }


def main():
    print("compute_attachment_env_ev.py — Phase 8")

    print("\n=== ATTACHMENT cards ===")
    att = compute_type_ev("attachment")
    print(f"  Total cards: {att['count']}")
    print(f"  Cards with parsed EV ≠ 0: {att['non_zero_count']}")
    print(f"  Mean EV (all):      {att['mean_ev_all']}")
    print(f"  Mean EV (non-zero): {att['mean_ev_non_zero']}")
    print(f"  Median EV (all):    {att['median_ev_all']}")
    print(f"\n  Worst 5:")
    for c in att["worst_5"]:
        print(f"    [{c['total']:+.3f}] {c['name']}: {c['text_snippet'][:80]}")
    print(f"\n  Sample non-zero:")
    for c in att["sample_non_zero"][:6]:
        print(f"    [{c['total']:+.3f}] {c['name']}  comps={c['components']}")

    print("\n=== ENVIRONMENT cards ===")
    env = compute_type_ev("environment")
    print(f"  Total cards: {env['count']}")
    print(f"  Cards with parsed EV ≠ 0: {env['non_zero_count']}")
    print(f"  Mean EV (all):      {env['mean_ev_all']}")
    print(f"  Mean EV (non-zero): {env['mean_ev_non_zero']}")
    print(f"  Median EV (all):    {env['median_ev_all']}")
    print(f"\n  Worst 5:")
    for c in env["worst_5"]:
        print(f"    [{c['total']:+.3f}] {c['name']}: {c['text_snippet'][:80]}")

    print("\n=== CURRENT vs DERIVED ===")
    print(f"  Current attachment EV: -1.500")
    print(f"  Derived attachment EV: {att['mean_ev_all']} (all) / {att['mean_ev_non_zero']} (non-zero cards only)")
    print(f"  Current environment EV: -1.500")
    print(f"  Derived environment EV: {env['mean_ev_all']} (all) / {env['mean_ev_non_zero']} (non-zero cards only)")

    result = {"attachment": att, "environment": env}
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, default=str)
    print(f"\nSaved → {OUTPUT_PATH}")


if __name__ == "__main__":
    main()

"""
compute_resource_er_scores.py - Score all resource cards using ERT baseline.

ERT baseline: 1 wild resource = 1.0 ERT (Phase 1 anchor).
Typed resources: discounted by RESOURCE_VALUES["typed_discount_factor"].
Conditionality tiers: per-card classification from RESOURCE_CONDITIONALITY.

Outputs: data/processed/resource_card_scores.json

Usage:
    python -m scripts.compute.compute_resource_er_scores
"""
import json
import sys
import pandas as pd
from pathlib import Path

# Ensure src/ is on the path for mcda imports
_ROOT = Path(__file__).resolve().parents[2]
_SRC = _ROOT / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from mcda.analytics.balance.card_evaluator import CardEvaluator
from mcda.analytics.balance.text_parser import CardTextParser
from mcda.analytics.balance.effect_valuer import EffectValuer
from mcda.analytics.core.universal_context import build_universal_context

ROOT = _ROOT
DATA_DIR = ROOT / "data" / "processed"

# Keys that are NOT rider effects (base resources, penalties, meta)
_RESOURCE_BASE_KEYS = {
    "resource_base_wild", "resource_base_typed",
    "resource_base_wild_baseline", "resource_base_wild_bonus",
    "resource_base_mental_baseline", "resource_base_mental_bonus",
    "resource_base_energy_baseline", "resource_base_energy_bonus",
    "resource_base_physical_baseline", "resource_base_physical_bonus",
    "resource_doubling_bonus", "resource_conditional_bonus",
    "form_restriction", "conditionality_penalty", "restriction_tier",
    "guaranteed_base", "leader_format_penalty",
}


def _explain_resource(breakdown: dict, name: str) -> str:
    """Format a human-readable explanation of a resource card's breakdown."""
    parts = []
    db = breakdown.get("resource_doubling_bonus", 0)
    cb = breakdown.get("resource_conditional_bonus", 0)
    fr = breakdown.get("form_restriction", 0)
    cp = breakdown.get("conditionality_penalty", 0)
    tier = breakdown.get("restriction_tier", "none")

    # Phase 1.3: data-driven model - baseline 1.0 + per-type bonus
    # Split keys: resource_base_*_baseline (1.0 per icon) + resource_base_*_bonus (type bonus)
    for rtype, div in [("wild", 1.5), ("mental", 1.169), ("energy", 1.172), ("physical", 1.159)]:
        bl = breakdown.get(f"resource_base_{rtype}_baseline", 0)
        bn = breakdown.get(f"resource_base_{rtype}_bonus", 0)
        total = bl + bn
        if total > 0:
            count = round(total / div)
            parts.append(f"{count:.0f} {rtype} × {div:.3f} = {total:.3f} ERT")
    if db > 0:
        parts.append(f"doubling bonus: +{db:.3f} ERT")
    if cb > 0:
        parts.append(f"conditional bonus: +{cb:.3f} ERT")
    if fr != 0:
        parts.append(f"form restriction: {fr:+.3f} ERT")
    if cp != 0:
        parts.append(f"conditionality ({tier}): {cp:+.3f} ERT")

    # Add rider effects
    rider_keys = [k for k in breakdown if k not in _RESOURCE_BASE_KEYS]
    for k in rider_keys:
        v = breakdown[k]
        if isinstance(v, (int, float)) and abs(v) > 0.001:
            parts.append(f"{k}: {v:+.3f} ERT")

    return "; ".join(parts) if parts else "no value components"


def main():
    df = pd.read_parquet(DATA_DIR / "raw_cards.parquet")
    resources = df[df["type_code"] == "resource"].copy()

    ctx = build_universal_context()  # 2P standard, average villain
    valuer = EffectValuer(ctx)
    evaluator = CardEvaluator(valuer)

    results = []
    for _, row in resources.iterrows():
        card = row.to_dict()
        ev = evaluator.evaluate_card(card)
        bd = ev.effect_breakdown
        rider_value = sum(v for k, v in bd.items()
                          if k not in _RESOURCE_BASE_KEYS)
        results.append({
            "code": ev.code,
            "name": ev.name,
            "cost": ev.cost,
            "er_efficiency": ev.er_efficiency,
            "raw_score": ev.raw_score,
            "base_resource_value": ev.base_stat_value,
            "rider_value": rider_value,
            "breakdown": bd,
            "restriction_factor": round(ev.restriction_factor, 3),
            "restriction_tier": bd.get("restriction_tier", "none"),
            "notes": _explain_resource(bd, ev.name),
        })

    # Sort by efficiency descending
    results.sort(key=lambda x: x["er_efficiency"], reverse=True)

    out = DATA_DIR / "resource_card_scores.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    print(f"Scored {len(results)} resource cards -> {out}")

    # Sanity checks: verify ERT baseline per resource unit
    # Wild resources (no rider/bonus, tier=none): efficiency / base should = 1.0
    for r in results:
        bd = r["breakdown"]
        base = r["base_resource_value"]
        eff = r["er_efficiency"]
        tier = bd.get("restriction_tier", "none")
        _wild_keys = {"resource_base_wild_baseline", "resource_base_wild_bonus", "restriction_tier", "guaranteed_base"}
        has_only_base = all(k in _wild_keys for k in bd if k != "restriction_tier")
        if tier == "none" and base > 0 and abs(base - round(base)) < 0.01:
            per_unit = eff / base
            if abs(per_unit - 1.0) < 0.02:
                print(f"Wild ERT verified: {r['name']} = {per_unit:.3f} ERT/resource (expected 1.000)")
                break

    # Typed resources (no rider/bonus, tier=none): per resource should = 0.95
    for r in results:
        bd = r["breakdown"]
        base = r["base_resource_value"]
        eff = r["er_efficiency"]
        tier = bd.get("restriction_tier", "none")
        if tier == "none" and base > 0 and abs(base / 0.95 - round(base / 0.95)) < 0.01:
            _typed_base = {
                "resource_base_mental_baseline", "resource_base_mental_bonus",
                "resource_base_energy_baseline", "resource_base_energy_bonus",
                "resource_base_physical_baseline", "resource_base_physical_bonus",
                "restriction_tier", "guaranteed_base",
            }
            has_only_base = all(k in _typed_base for k in bd if k != "restriction_tier")
            if has_only_base:
                per_unit = eff / (base / 0.95)
                if abs(per_unit - 0.95) < 0.02:
                    print(f"Typed ERT verified: {r['name']} = {per_unit:.3f} ERT/resource (expected 0.950)")
                    break

    # Show top 10
    print("\nTop 10 resource cards by ERT efficiency:")
    for r in results[:10]:
        tier = r.get("restriction_tier", "?")
        print(f"  {r['name']:30s}: {r['er_efficiency']:.3f} ERT/ER  "
              f"(base={r['base_resource_value']:.2f}, tier={tier})")


if __name__ == "__main__":
    main()

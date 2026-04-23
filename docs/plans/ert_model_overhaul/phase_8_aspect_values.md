# Phase 8 — Aspect Values: Aggregate ERT Per Aspect

## Context

Marvel Champions has 5 player aspects (plus Basic): Aggression, Justice, Leadership, Protection, Pool. Each aspect has a distinct role and identity in the game. After all card types are correctly scored (Phases 1–7), this phase **aggregates** ERT scores by aspect to derive:

1. The **average ERT efficiency per aspect** — which aspect provides the most value per resource?
2. The **role profile per aspect** — what fraction of each aspect's value comes from damage, threat, healing, etc.?
3. The **cross-aspect comparison** — used for deckbuilding advice and the tier list.

---

## Problem Statement

1. **No aspect-level aggregation exists**. The current model produces per-card scores but no rolled-up view.
2. **Basic cards are shared** across all aspects. Their value must be apportioned correctly (or reported separately).
3. **Hero-specific (signature) cards cannot be compared across aspects** directly — they belong to a hero, not an aspect. Exclude them from aspect averages.
4. **Multiplayer scaling**: some aspects scale better with more players (Leadership benefits more from ally synergies at 3-4P). The 2P baseline (Phase 1 anchor) should be the comparison point.
5. **Value per role**: each aspect fulfills a gameplay role — Aggression = damage, Justice = threat, Leadership = ally/team, Protection = defense/healing, Pool = situational. The model should confirm whether ERT confirms these assumed roles.

---

## Aspect ERT Definition

For each aspect A, define:

```
aspect_avg_ert(A) = mean(efficiency) over all cards in aspect A
                    (excluding hero signature cards, excluding Basic)

aspect_total_budget(A) = sum(er_value) over all cards in aspect A
                          (this is the "value pool" of that aspect)

aspect_role_profile(A) = {
  "damage_fraction": sum(damage_er_value) / aspect_total_budget,
  "threat_fraction": sum(threat_er_value) / aspect_total_budget,
  "healing_fraction": sum(heal_er_value) / aspect_total_budget,
  "status_fraction": sum(stun_confuse_tough_er) / aspect_total_budget,
  "draw_fraction": sum(draw_er_value) / aspect_total_budget,
  "ally_fraction": sum(ally_er_value) / aspect_total_budget,
  "other_fraction": remainder,
}
```

---

## Acceptance Criteria

- [ ] `scripts/compute/compute_aspect_values.py` runs and produces `data/processed/aspect_values.json`.
- [ ] Each aspect has: `avg_efficiency`, `total_value`, `card_count`, `role_profile`.
- [ ] Basic cards reported separately (not included in aspect averages).
- [ ] Hero signature cards excluded from aspect averages.
- [ ] A markdown table is printed showing aspect comparison (and saved to `docs/plans/ert_model_overhaul/aspect_comparison.md`).
- [ ] Tests: 108 passed, 3 skipped.

---

## Prerequisite

This phase REQUIRES Phases 1–7 to be complete. The following files must exist:
- `data/processed/resource_card_scores.json`
- `data/processed/ally_card_scores.json`
- `data/processed/pss_scores.json`
- `data/processed/signature_card_scores.json`
- OR a unified `data/processed/all_card_scores.json` (produced by a combined compute script)

---

## Step-by-Step Implementation Plan

### Step 8.1 — Create a unified all-cards scorer

Before aggregating by aspect, score ALL player cards in one pass:

```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -m scripts.compute.compute_all_card_scores
```

This script:
1. Loads `raw_cards.parquet`
2. Filters to player cards (non-encounter)
3. Enriches signature cards with hero stats (from Phase 7 pipeline)
4. Scores each card using `CardEvaluator`
5. Saves to `data/processed/all_card_scores.json` with fields:
   - `code`, `name`, `type_code`, `faction_code`, `set_code`
   - `cost`, `er`, `er_value`, `efficiency`, `tier`
   - `is_signature` (bool)
   - `breakdown` (dict of component values)

### Step 8.2 — Create `compute_aspect_values.py`

```python
"""
compute_aspect_values.py - Aggregate ERT statistics by aspect.

Output: data/processed/aspect_values.json

Usage:
    python -m scripts.compute.compute_aspect_values
"""
import json
import statistics
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = ROOT / "data" / "processed"

ASPECT_FACTIONS = {
    "aggression": "aggression",
    "justice": "justice", 
    "leadership": "leadership",
    "protection": "protection",
    "pool": "pool",
    "basic": "basic",
}

def main():
    all_scores = json.load(open(DATA_DIR / "all_card_scores.json"))
    
    # Separate into groups
    aspect_cards = defaultdict(list)
    for card in all_scores:
        faction = card.get("faction_code", "")
        is_sig = card.get("is_signature", False)
        
        if is_sig:
            continue  # Exclude signature cards from aspect averages
        
        if faction in ASPECT_FACTIONS:
            aspect_cards[faction].append(card)
    
    # Compute per-aspect stats
    results = {}
    for aspect, cards in aspect_cards.items():
        efficiencies = [c["efficiency"] for c in cards if c.get("efficiency") is not None]
        er_values = [c["er_value"] for c in cards if c.get("er_value") is not None]
        
        # Role profile: sum up breakdown components by category
        role_totals = defaultdict(float)
        total_value = sum(max(0, v) for v in er_values)
        
        for card in cards:
            bd = card.get("breakdown", {})
            for effect_name, val in bd.items():
                if val <= 0:
                    continue
                # Categorize effect
                cat = categorize_effect(effect_name)
                role_totals[cat] += val
        
        role_profile = {
            cat: round(v / total_value, 3) if total_value > 0 else 0
            for cat, v in role_totals.items()
        }
        
        results[aspect] = {
            "card_count": len(cards),
            "avg_efficiency": round(statistics.mean(efficiencies), 3) if efficiencies else 0,
            "median_efficiency": round(statistics.median(efficiencies), 3) if efficiencies else 0,
            "stdev_efficiency": round(statistics.stdev(efficiencies), 3) if len(efficiencies) > 1 else 0,
            "total_value": round(total_value, 2),
            "role_profile": role_profile,
            "tier_distribution": compute_tier_dist(cards),
        }
    
    out = DATA_DIR / "aspect_values.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    
    print(f"Aspect values computed → {out}")
    print_comparison_table(results)
    save_comparison_markdown(results)


def categorize_effect(effect_name: str) -> str:
    """Map effect name to a role category."""
    if "damage" in effect_name: return "damage"
    if "threat" in effect_name: return "threat"
    if "heal" in effect_name: return "healing"
    if "stun" in effect_name or "confuse" in effect_name or "tough" in effect_name: return "status"
    if "draw" in effect_name or "search" in effect_name: return "card_advantage"
    if "ally" in effect_name or "ready" in effect_name: return "team_synergy"
    if "resource" in effect_name or "cost" in effect_name: return "economy"
    if "prevent" in effect_name or "block" in effect_name: return "defense"
    return "other"


def compute_tier_dist(cards: list) -> dict:
    """Compute tier distribution for a set of cards."""
    tiers = defaultdict(int)
    for c in cards:
        t = c.get("tier", "?")
        tiers[t] += 1
    return dict(tiers)


def print_comparison_table(results: dict):
    """Print a markdown comparison table."""
    print()
    print("| Aspect | Cards | Avg ERT | Median | Dmg% | Thrt% | Heal% | Status% | Economy% |")
    print("|--------|-------|---------|--------|------|-------|-------|---------|----------|")
    for aspect, data in sorted(results.items(), key=lambda x: -x[1]["avg_efficiency"]):
        rp = data["role_profile"]
        print(
            f"| {aspect:12s} | {data['card_count']:5d} | "
            f"{data['avg_efficiency']:7.3f} | {data['median_efficiency']:6.3f} | "
            f"{rp.get('damage',0)*100:4.0f}% | {rp.get('threat',0)*100:5.0f}% | "
            f"{rp.get('healing',0)*100:5.0f}% | {rp.get('status',0)*100:7.0f}% | "
            f"{rp.get('economy',0)*100:8.0f}% |"
        )


def save_comparison_markdown(results: dict):
    """Save the comparison table to a markdown file."""
    lines = ["# Aspect Value Comparison\n\n"]
    lines.append("Generated from compute_aspect_values.py\n\n")
    lines.append("| Aspect | Cards | Avg ERT | Median ERT | Role Profile |\n")
    lines.append("|--------|-------|---------|------------|-------------|\n")
    for aspect, data in sorted(results.items(), key=lambda x: -x[1]["avg_efficiency"]):
        rp = data["role_profile"]
        top_roles = sorted(rp.items(), key=lambda x: -x[1])[:3]
        role_str = ", ".join(f"{r}({v*100:.0f}%)" for r, v in top_roles)
        lines.append(
            f"| {aspect:12s} | {data['card_count']:5d} | "
            f"{data['avg_efficiency']:7.3f} | {data['median_efficiency']:10.3f} | {role_str} |\n"
        )
    
    out = Path(__file__).resolve().parents[3] / "docs/plans/ert_model_overhaul/aspect_comparison.md"
    out.write_text("".join(lines), encoding="utf-8")
    print(f"\nComparison table saved → {out}")


if __name__ == "__main__":
    main()
```

### Step 8.3 — Verify expected aspect profiles

The game design intent (from rules knowledge and community consensus) gives us expected role profiles:

| Aspect | Expected primary role | Expected secondary |
|--------|----------------------|-------------------|
| Aggression | Damage (50%+) | Status (stun) |
| Justice | Threat removal (50%+) | Status (confuse) |
| Leadership | Team synergy (allies) | Economy |
| Protection | Defense/healing | Status (tough) |
| Pool | Mixed (situational) | Damage |
| Basic | Mixed | Card advantage |

If the computed role profiles diverge significantly from expected, it may indicate:
- Damage/threat ER baselines need recalibration
- Status effects are over/under-valued
- The categorization function needs refinement

### Step 8.4 — Cross-aspect efficiency check

Expected: all aspects should be roughly balanced (each should be roughly equally efficient per resource spent). If one aspect is dramatically higher ERT, it may indicate:
- That aspect's cards are actually stronger (power creep)
- The model incorrectly values that aspect's primary effect type

Document the findings in `docs/plans/ert_model_overhaul/aspect_comparison.md`.

### Step 8.5 — Run tests

```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -m pytest tests/ --tb=short -q
```

---

## Known Risks

- Some cards in the database have `faction_code = "hero"` (hero signature cards). These must be excluded from aspect averages. Verify the `is_signature` field is correctly set in `all_card_scores.json`.
- Basic cards are shared across all heroes and aspects. Including them in all aspect averages would skew results. Report them separately.
- The `Pool` aspect (Deadpool hero) has unusual mechanics. Its cards may cluster at extremes (very high for combo cards, very low for penalty cards). The mean may be misleading — report median as the primary metric for Pool.
- Cards that are technically `faction_code = "basic"` but belong to a hero kit (obligation, nemesis) should be excluded.

# Phase 1 — Resource Cards: ERT Normalization & Rider Effects

## Context

Resource cards (53 in the database) are the "currency" cards in Marvel Champions. They provide resources when played and often carry rider effects. The current model evaluates them but doesn't normalize their output to ERT correctly. Resource cards are also the best anchor for establishing the ERT baseline because their primary value is directly measurable.

This phase establishes the **ERT baseline calibration** using resource cards as the reference point.

---

## Problem Statement

1. **Resource cards are the ERT anchor but aren't scored as such.** A basic Wild resource card should be worth exactly 1 ERT (it provides 1 resource). The model doesn't enforce this constraint.
2. **Typed vs. wild resource differential is computed but not consistently applied.** The `resource_economy.json` has this data but `effect_valuer.py` doesn't always use it.
3. **Rider effects on resource cards** (charge counters, progress counters, hand-size exemptions, acceleration) are partially modeled but inconsistently valued.
4. **Resource cards have no "cost penalty"** in the current model because cost=0. But they DO have an action cost (playing them is your action). This should be reflected.
5. **The `_evaluate_resource` method in `card_evaluator.py` is the simplest type** — good place to establish the canonical ERT pattern other types will follow.

---

## ERT Baseline Definition (derive here, use everywhere)

```
1 ERT  = value of spending 1 resource in the average game state
       = 1 ER (Effective Resource)

A basic Wild resource card:
  - Printed cost: 0
  - ER = printed_cost + 1 = 1
  - Provides: 1 wild resource = 1 ERT
  → ERT efficiency = 1.0 (breaks even by definition)

A basic Physical resource card:
  - Provides: 1 physical resource
  - If the card needs physical, value = 1.0 ERT
  - If the card accepts wild, value = resource_economy["wild_value"]
  - Typed resources have a small discount because they restrict playability
  → Typed ERT ≈ 0.95 * Wild ERT (from resource_economy.json data)

A resource card with a rider (e.g., Energy Siphon: 1 resource + 2.5 ER avg):
  - Base: 1 ERT (the resource)
  - Rider: X ERT (the effect)
  - Total ERT = 1 + X
  - Efficiency = (1 + X) / 1 ER = 1 + X
```

---

## Resource Card Schema (from raw_cards.parquet)

Resource cards have:
- `resource_wild`, `resource_mental`, `resource_physical`, `resource_energy` (count of each type)
- `text`: rider effect description
- `cost`: always 0 (or null)
- `charge_counter_amount`, `all_purpose_counter`, `deck_top_recovery`, `acceleration_resource`, `hand_size_exempt`, `progress_counter` (special fields)

---

## Acceptance Criteria

- [ ] A basic 1-wild resource card scores exactly **1.0 ERT** (efficiency = 1.0).
- [ ] Typed resource cards score **0.93–0.97 ERT** (slight restriction discount vs wild).
- [ ] Resource cards with pure riders (no restriction) score **1.0 + rider_value ERT**.
- [ ] All 53 resource cards are evaluated and saved to `data/processed/resource_card_scores.json`.
- [ ] `scripts/compute/compute_resource_er_scores.py` runs cleanly and produces the above file.
- [ ] Tests: 108 passed, 3 skipped.

---

## Step-by-Step Implementation Plan

### Step 1.1 — Load and verify resource_economy.json data

```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -c "
import json
data = json.load(open('data/processed/resource_economy.json'))
print(json.dumps(data, indent=2))
"
```

Expected fields:
- `wild_value`: value of 1 wild resource (should be ≈ 1.0)
- `typed_value`: value of 1 typed resource (should be ≈ 0.93–0.97 × wild_value)
- `typed_discount_factor`: ratio typed/wild

If these fields don't exist or differ significantly from expected, re-run:
```powershell
.venv\Scripts\python.exe -m scripts.compute.compute_resource_economy
```

### Step 1.2 — Confirm `_evaluate_resource` in `card_evaluator.py` exists

Find the method:
```python
def _evaluate_resource(self, card: dict) -> CardEvaluation:
```

It should:
1. Count total resources provided (sum of resource_wild + resource_mental + etc.)
2. Compute the typed/wild mix value
3. Add rider effects (same as event effects, but no cost penalty since cost=0)
4. Return `CardEvaluation` with ERT = resource_value + rider_value

If the method is missing or incomplete, implement it following this template:

```python
def _evaluate_resource(self, card: dict) -> CardEvaluation:
    """
    Resource cards provide resources + optional rider effects.
    
    ERT baseline: 1 wild resource = 1.0 ERT.
    Typed resources: discount by resource_economy typed_discount_factor.
    Rider effects: valued same as event effects (one-shot).
    No cost penalty: cost is always 0 for resource cards.
    """
    from mcda.analytics.core.mechanic_values import CARD_EVAL_SCALING, RESOURCE_VALUES
    
    text = str(card.get("text", "") or "")
    parsed = self.parser.parse(text)
    valuer = self._get_valuer_for_card(card)
    
    # 1. Base resource value
    wild = _safe_float(card.get("resource_wild", 0))
    mental = _safe_float(card.get("resource_mental", 0))
    physical = _safe_float(card.get("resource_physical", 0))
    energy = _safe_float(card.get("resource_energy", 0))
    
    typed_count = mental + physical + energy
    wild_count = wild
    
    # From resource_economy.json: typed resources worth slightly less than wild
    typed_factor = RESOURCE_VALUES["typed_discount_factor"]  # ≈ 0.95
    base_resource_value = wild_count * 1.0 + typed_count * typed_factor
    
    # 2. Rider effect value (treat as one-shot, no lifetime scaling)
    breakdown = valuer.value_effects(parsed, "resource")
    rider_value = sum(breakdown.values())
    
    # 3. Total ERT
    total_value = base_resource_value + rider_value
    
    ev = CardEvaluation(
        code=card.get("code", ""),
        name=card.get("name", ""),
        card_type="resource",
        cost=0,
        faction=card.get("faction_code", ""),
        base_stat_value=base_resource_value,
        effect_value=rider_value,
        cost_penalty=0.0,   # Resources always cost 0
        lifetime_factor=1.0,
        effect_breakdown=breakdown,
    )
    
    ev.er_value = total_value
    ev.efficiency = total_value / 1.0  # ER = cost+1 = 0+1 = 1
    return ev
```

### Step 1.3 — Add `RESOURCE_VALUES` to `mechanic_values.py`

Add to Section I (Resource Economy Values):

```python
# =========================================================================
# SECTION I: RESOURCE ECONOMY VALUES
# =========================================================================
# Resource card valuations. Source: compute_resource_economy.py
# ER of 1 wild resource = 1.0 (definition/anchor).
# Typed resource discount: from analysis of card pool pricing.
#   In practice, typed resources appear on the same cards as their aspect,
#   so the restriction penalty is minimal. Mean discount ≈ 5%.

RESOURCE_VALUES = {
    "wild_value": 1.0,              # STRUCTURAL: anchor of the ERT scale
    "typed_discount_factor": 0.95,  # DATA: from resource_economy.json
    # Rider effect categories observed in resource cards:
    # charge_counter, progress_counter, all_purpose_counter, deck_top_recovery,
    # acceleration_resource, hand_size_exempt
    # These are valued by the standard effect_valuer pipeline.
}
```

### Step 1.4 — Create `scripts/compute/compute_resource_er_scores.py`

```python
"""
compute_resource_er_scores.py - Score all resource cards.

Outputs: data/processed/resource_card_scores.json

Usage:
    python -m scripts.compute.compute_resource_er_scores
"""
import json
import pandas as pd
from pathlib import Path

from mcda.analytics.balance.card_evaluator import CardEvaluator
from mcda.analytics.balance.text_parser import CardTextParser
from mcda.analytics.balance.effect_valuer import EffectValuer
from mcda.analytics.core.villain_context import ContextualValues, build_universal_context

ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = ROOT / "data" / "processed"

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
        results.append({
            "code": ev.code,
            "name": ev.name,
            "cost": ev.cost,
            "er": ev.er,
            "er_value": ev.er_value,
            "efficiency": ev.efficiency,
            "base_resource_value": ev.base_stat_value,
            "rider_value": ev.effect_value,
            "breakdown": ev.effect_breakdown,
            "tier": ev.tier,
        })
    
    # Sort by efficiency descending
    results.sort(key=lambda x: x["efficiency"], reverse=True)
    
    out = DATA_DIR / "resource_card_scores.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    
    print(f"Scored {len(results)} resource cards → {out}")
    
    # Sanity check: basic Wild resources should score ≈ 1.0 ERT
    basics = [r for r in results if r["rider_value"] == 0.0 and r["base_resource_value"] == 1.0]
    if basics:
        print(f"Basic 1-wild cards: efficiency = {basics[0]['efficiency']:.3f} (expected 1.000)")
    
    # Show top 10
    print("\nTop 10 resource cards by ERT efficiency:")
    for r in results[:10]:
        print(f"  {r['name']:30s}: {r['efficiency']:.3f} ERT/ER (rider={r['rider_value']:.2f})")

if __name__ == "__main__":
    main()
```

### Step 1.5 — Verify with known cards

Check these specific cards manually after running the script:

| Card | Expected ERT | Reasoning |
|------|-------------|-----------|
| Any basic 1-wild | 1.00 | Anchor definition |
| Energy resource (1 energy) | ≈ 0.95 | Typed discount |
| Energy Siphon (1 energy + 2-3 ER rider) | ≈ 3.0–3.5 | Rider adds ≈ 2.5 ER |
| Band Together (wild + effect) | ≈ 2.5 | Resource + gather |

### Step 1.6 — Run tests

```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -m pytest tests/ --tb=short -q
```

Expected: **108 passed, 3 skipped**.

---

## Known Risks

- `build_universal_context()` might not exist — check `villain_context.py`. If missing, use `compute_contextual_values(profile, "standard", 2)` from the existing API.
- The `er_value` and `efficiency` fields must exist on `CardEvaluation` dataclass. If they don't, add them with defaults.
- Resource cards with `hand_size_exempt=True` (like Worldmind) should NOT get a "rider bonus" for that field — being exempt from hand size is a passive structural benefit, not an effect. Mark it STRUCTURAL in the parser and assign 0.0 ERT until Phase 3.

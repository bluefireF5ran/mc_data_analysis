# Phase 9 — Validation, Regression Tests & Tier List Generation

## Context

This is the final validation phase. After all card types are correctly modeled (Phases 1–8), this phase:
1. Verifies the model against known ground truth (community-accepted tier rankings)
2. Updates regression test fixtures
3. Creates a production-ready tier list output
4. Documents known limitations and calibration decisions

This phase produces the **final deliverables** of the ERT Model Overhaul project.

---

## Validation Strategy

### A. Sanity Checks (Objective)

These checks have objectively correct answers based on game rules:

| Check | Expected result |
|-------|----------------|
| Basic 1-wild resource card | Efficiency = 1.000 ± 0.001 |
| Card with no text (just resources) | Efficiency ≈ typed_discount_factor |
| A 0-cost card with no effect | Efficiency = 0.0 (ER=1, value=0) |
| An X-cost event with large effect | Higher efficiency than equivalent fixed-cost |
| Upgrade with Temporary keyword | lifetime = 1.0 used in valuation |
| Permanent keyword card | Modeled at max lifetime |

### B. Relative Ranking Checks (Semi-objective)

For a sampling of cards with clear community consensus:

| Card | Expected tier | Reasoning |
|------|-------------|-----------|
| Nick Fury (5-cost, 8 ATK, draw 3) | S or A | Extremely high value |
| Quinjet (2-cost support, discount allies) | A | Strong persistent discount |
| Haymaker (2-cost event, 7 damage) | B | Simple, efficient damage |
| Iron Fist ally (3-cost, 4 damage basic) | B/C | Standard combat ally |
| Desperate Defense (1-cost, cancel attack) | A/B | High value cancel |
| Heroic Strike (3-cost, deal 4 damage) | C | Slightly overcosted |
| any basic 1-ATK ally at cost 3 | D | Poor stats/cost ratio |

If the model ranks any of these "obviously wrong" (e.g., Nick Fury as F tier), the model needs recalibration.

### C. Distribution Check

The tier list should produce a reasonable distribution:

| Tier | Expected % of cards | Notes |
|------|-------------------|-------|
| S+ | < 3% | Truly exceptional |
| S | 3–7% | Excellent |
| A | 8–15% | Very good |
| B | 15–25% | Above average |
| C | 20–30% | Average |
| D | 15–25% | Below average |
| E | 5–15% | Weak |
| F | < 5% | Strictly suboptimal |

If the distribution is heavily skewed (e.g., 60% of cards are A or S), the tier thresholds need recalibration.

---

## Acceptance Criteria

- [ ] All sanity checks pass.
- [ ] Nick Fury, Quinjet, Desperate Defense are in S or A tier.
- [ ] Tier distribution is within ±5% of expected ranges.
- [ ] `data/processed/card_tier_list.json` is regenerated with updated scores.
- [ ] Regression fixtures updated: `python -m scripts.diagnostics.gen_regression_fixtures`.
- [ ] 108+ tests passed (may add new tests in this phase).
- [ ] `docs/plans/ert_model_overhaul/final_model_summary.md` exists with calibration notes.

---

## Step-by-Step Implementation Plan

### Step 9.1 — Run full model over all player cards

```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -m scripts.compute.compute_all_card_scores
```

### Step 9.2 — Run sanity checks

Create `scripts/diagnostics/run_sanity_checks.py`:

```python
"""
run_sanity_checks.py - Validate key model properties.

Usage:
    python -m scripts.diagnostics.run_sanity_checks
"""
import json
from pathlib import Path

DATA_DIR = Path("data/processed")

def main():
    scores = json.load(open(DATA_DIR / "all_card_scores.json"))
    score_by_code = {c["code"]: c for c in scores}
    
    failures = []
    
    # 1. Basic wild resource = 1.0 efficiency
    for s in scores:
        if s["type_code"] == "resource" and s["cost"] == 0:
            if abs(s.get("efficiency", 0) - 1.0) > 0.05 and s.get("base_stat_value", 0) == 1.0:
                failures.append(f"FAIL: Basic resource {s['name']} efficiency={s.get('efficiency',0):.3f}, expected 1.0")
    
    # 2. Nick Fury in S or A tier
    nick_fury = next((s for s in scores if "nick fury" in s.get("name","").lower()), None)
    if nick_fury:
        if nick_fury.get("tier", "?") not in ("S+", "S", "A"):
            failures.append(f"FAIL: Nick Fury is tier {nick_fury.get('tier')} (expected S/A)")
    
    # 3. Check tier distribution
    tier_counts = {}
    for s in scores:
        t = s.get("tier", "?")
        tier_counts[t] = tier_counts.get(t, 0) + 1
    
    total = sum(tier_counts.values())
    sp_pct = tier_counts.get("S+", 0) / total * 100
    if sp_pct > 8:
        failures.append(f"WARN: S+ tier is {sp_pct:.1f}% of cards (expected < 8%)")
    
    # Report
    if failures:
        print("SANITY CHECK FAILURES:")
        for f in failures:
            print(f"  {f}")
        print(f"\n{len(failures)} failure(s)")
    else:
        print("All sanity checks passed!")
    
    print("\nTier distribution:")
    for tier in ("S+", "S", "A", "B", "C", "D", "E", "F"):
        count = tier_counts.get(tier, 0)
        pct = count / total * 100 if total > 0 else 0
        print(f"  {tier:3s}: {count:4d} ({pct:5.1f}%)")

if __name__ == "__main__":
    main()
```

### Step 9.3 — Fix tier thresholds if distribution is wrong

If the distribution is skewed:

```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -m scripts.compute.compute_tier_thresholds
```

This script (already exists) recalculates percentile-based thresholds. Run it after all scores are finalized, then re-score to get the final tier assignments.

The tier threshold computation must run AFTER all cards are scored, because thresholds are percentile-based across the full card pool.

Order:
1. Score all cards (Phase 1–8 outputs)
2. Recompute tier thresholds
3. Re-score all cards with new thresholds
4. Validate distribution

### Step 9.4 — Generate final tier list

```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -m scripts.compute.compute_all_card_scores
.venv\Scripts\python.exe -m scripts.compute.compute_tier_thresholds
.venv\Scripts\python.exe -m scripts.compute.compute_all_card_scores  # Re-run with new thresholds
```

The final output `data/processed/card_tier_list.json` should contain all player cards with:
- `code`, `name`, `type_code`, `faction_code`, `set_code`
- `cost`, `er`, `er_value`, `efficiency`, `tier`
- `breakdown` (component values)
- `hero_name` (if signature card)
- `is_signature`, `is_basic`

### Step 9.5 — Update regression fixtures

```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -m scripts.diagnostics.gen_regression_fixtures
```

This will update `tests/regression_fixtures.json` with new expected scores. Review the diff carefully — if scores changed, verify each change is intentional (result of a model improvement, not a regression).

```powershell
git diff tests/regression_fixtures.json
```

Look for any unexpected changes. Cards that should NOT have changed (e.g., simple single-effect events) should have identical scores.

### Step 9.6 — Run full test suite

```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -m pytest tests/ --tb=short -q
```

Expected: **≥108 passed, ≤3 skipped**.

If new tests were added in this phase, the count may be higher.

### Step 9.7 — Write final model summary

Create `docs/plans/ert_model_overhaul/final_model_summary.md`:

Include:
1. **ERT definition**: 1 ERT = 1 resource unit of value in average 2P game state
2. **Card type model summary**: how each type is evaluated
3. **Known limitations**: what the model CANNOT model (yet)
4. **Calibration decisions**: which constants are CALIBRATED (not derived) and why
5. **Aspect findings**: which aspect is most efficient, which is least
6. **Future work**: what Phase 10+ would improve

---

## Known Limitations of the Final Model

Document these explicitly so future phases have clear targets:

1. **Combo synergies are not modeled**: Cards that are dramatically better together (e.g., Web-Shooter + Spider-Man abilities) are scored independently, not as a system.

2. **Villain-specific strategy not fully captured**: The villain context adjusts stun/confuse/tough values, but doesn't capture "this card only matters against villain X."

3. **Scenario-specific effects ignored**: Some cards are only useful in specific scenarios (e.g., cards that interact with villain stages or specific encounter sets).

4. **Deckbuilding synergies**: Cards that enable other cards (tutors, cost reducers for specific types) are valued at face value without modeling their multiplier effect on the rest of the deck.

5. **Card text parsing coverage ≈ 85%**: ~15% of card text patterns are still unhandled by the parser and fall to structural_utility fallback or zero.

6. **Multiplayer balance**: The 2P baseline is used throughout. Cards that scale dramatically better at 3-4P are undervalued.

---

## Known Risks

- The percentile-based tier thresholds will shift when more cards are added to the database. The model is relative — tier A today may be tier B after a power-crept expansion.
- Regression fixtures will need to be regenerated for every model change. Keep a version in git history for each major phase completion.
- If more than 20 regression tests fail after Phase 9, do NOT blindly regenerate fixtures — investigate which cards changed and whether the change is correct.

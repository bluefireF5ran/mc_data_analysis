# NEW IMPROVEMENT PLAN: Data-Driven Model Refinement

> Successor to IMPROVEMENT_ROADMAP.md (Phases 7-10 completed).
> Goal: Convert ~113 ESTIMATION values to DATA or DERIVED where possible.
> Priority: highest model impact first.

---

## Current State Summary

| Category | DATA | DERIVED | ESTIMATION | Total |
|----------|------|---------|------------|-------|
| Foundations (A) | 25 | 8 | 10 | 43 |
| Keywords (B) | 4 | 0 | 0 | 4 |
| Spawn Costs (B2) | 1 | 10 | 1 | 12 |
| Derived Context (C) | 4 | 7 | 0 | 11 |
| UI/Display (C1) | 1 | 0 | 9 | 10 |
| Effect Modifiers (C2) | 0 | 5 | **~80** | ~85 |
| Sections D-K | 11 | 42 | 10 | 63 |
| **TOTAL** | **46** | **72** | **~110** | **~228** |

**See MECHANIC_VALUES_ANALYSIS.md for full per-value classification.**

---

## Phase 1: Data Infrastructure — Reproducible Stats Pipeline
**Priority: CRITICAL (foundation for all other phases)**
**Effort: Medium**

All downstream improvements depend on having a single, reproducible script that computes stats from `raw_cards.parquet`. Currently values were computed ad-hoc and some are stale.

| # | Task | Details |
|---|------|---------|
| 1.1 | Create `scripts/compute_foundational_stats.py` | Single script that reads `raw_cards.parquet` and outputs ALL Section A values: hero stats, ally stats, minion stats (with encounter/nemesis split), encounter distribution, encounter rates, hand sizes |
| 1.2 | Reconcile minion counts | Mechanic_values uses 484/101/585 but raw_cards shows 429 unique. Document quantity-expansion methodology and which sets are included |
| 1.3 | Reconcile encounter distribution | Mechanic_values uses 2108 expanded cards, our check gives 2173. Determine canonical card set (exclude obligation? nemesis? environment?) |
| 1.4 | Reconcile surge_rate | Claims 369/2108=0.175, our unique-card check gives 260/1723=0.151. Methodology difference: expanded vs unique, which card types included |
| 1.5 | Reconcile side_scheme stats | avg_threat: 3.15 vs 3.22, hinder_rate: 0.244 vs 0.259. Different denominators (390 vs 367) |
| 1.6 | Fix villain_stats_corrected.csv usage | CSV shows DMG_standard=3.285 but mechanic_values uses 3.070. Clarify: CSV column meanings vs the augment computation methodology |
| 1.7 | Auto-compute ENCOUNTER_RATES from card text | Parse surge, hinder, accel, hazard, crisis keywords from card text rather than manual counts |
| 1.8 | Wire `mechanic_values.py` to load from stats output | Section A should import/load from the pipeline output, not hardcode numbers |

**Deliverable:** Running `python scripts/compute_foundational_stats.py` produces a JSON that `mechanic_values.py` consumes. All Section A values become reproducible.

---

## Phase 2: ER Baselines Recomputation Pipeline
**Priority: HIGH (ER baselines are the currency of the model)**
**Effort: Medium**

The existing scripts (`heal_er_analysis.py`, `comprehensive_damage_analysis.py`, `comprehensive_threat_analysis.py`) already parse card text for damage/heal/threat amounts. They need to be unified into a single pipeline that outputs ER baselines.

| # | Task | Details |
|---|------|---------|
| 2.1 | Unify effect extraction scripts | Create `scripts/compute_er_baselines.py` that extracts damage, threat, heal, prevent, draw amounts from ALL event cards |
| 2.2 | Validate sample sizes | prevent_er has only 7 events. Check if support/upgrade/ally "prevent" effects can supplement |
| 2.3 | Compute block_er independently | Currently assumed = damage_er. Check if defense-specific events support independent computation |
| 2.4 | Output baseline JSON | Pipeline outputs `data/processed/er_baselines.json` consumed by mechanic_values.py |

**Deliverable:** `er_baselines.json` is auto-generated and loaded by `mechanic_values.py`.

---

## Phase 3: Encounter Rate Text Parser
**Priority: HIGH (6 stale/estimated encounter rates)**
**Effort: Medium**

The `accel_rate`, `hazard_rate`, `crisis_rate`, `hinder` stats, and `avg_retaliate_amount` are all estimations that need text parsing.

| # | Task | Details |
|---|------|---------|
| 3.1 | Parse acceleration/hazard/crisis from side_scheme & main_scheme text | These keywords appear in card text, not the `scheme_*` columns (which are mostly empty) |
| 3.2 | Parse hinder amount from side_scheme text | Extract "Hinder N" patterns to compute avg_hinder and hinder_threshold |
| 3.3 | Parse retaliate amount from minion text | Extract "Retaliate N" to compute avg_retaliate_amount (currently estimated as 1.0) |
| 3.4 | Parse villain keywords from villain text | Auto-count stalwart/steady/piercing/overkill per villain set instead of manual list |
| 3.5 | Compute avg_treachery_damage from text | Already done in comprehensive scripts — wire into pipeline |

**Deliverable:** Encounter keyword rates become auto-computed. ~8 estimations → DATA.

---

## Phase 4: Heal Effectiveness from Data
**Priority: HIGH (single most impactful estimation in the model)**
**Effort: High**

`heal_effectiveness = 0.70` is an estimation that affects ALL heal values, recovery, AE form value, and form_lock_cost. Deriving it requires modeling damage intake.

| # | Task | Details |
|---|------|---------|
| 4.1 | Compute avg damage per villain phase | avg_atk (villain) + expected_active_minions × avg_atk (minion) + treachery_damage_fraction |
| 4.2 | Compute avg hero survival budget | avg_hero_HP / avg_damage_per_round = expected_rounds_to_death |
| 4.3 | Model heal utilization curve | If hero takes X damage/round and has Y HP, what fraction of heals land on actual damage? |
| 4.4 | Cross-validate against game length | avg_game_length (from villain total HP / player DPR) × damage_per_round vs hero_HP |
| 4.5 | Replace 0.70 with derived value | Document the formula and compute at import time |

**Deliverable:** `heal_effectiveness` becomes DERIVED with documented formula. If the derived value differs significantly from 0.70, all downstream values auto-update.

---

## Phase 5: Tier Thresholds from Distribution
**Priority: MEDIUM**
**Effort: Low**

Current tier thresholds (S+=5.0, S=3.0, A=2.0, etc.) are arbitrary. They should come from the actual ER score distribution.

| # | Task | Details |
|---|------|---------|
| 5.1 | Score all 1,516 player cards | Run the full evaluation pipeline to get ER scores |
| 5.2 | Compute percentile breakpoints | S+ = top 2%, S = top 7%, A = top 15%, etc. |
| 5.3 | Replace TIER_THRESHOLDS | Use distribution-derived breakpoints |

**Deliverable:** Tiers reflect actual card distribution rather than arbitrary numbers.

---

## Phase 6: Derivable Section C2 Multipliers
**Priority: MEDIUM (affects card-by-card accuracy)**
**Effort: Medium-High**

Many C2 estimations can be partially derived from existing data. Attack these in groups.

### 6A: Values derivable from existing stats
| Value | Current | Derivation |
|-------|---------|------------|
| `villain_portion_each_enemy = 0.6` | ESTIMATION | `1 / (1 + expected_active_minions)` = 1/1.55 = 0.645 |
| `minion_pressure_component = 0.4` | ESTIMATION | `1 - villain_portion` = 0.355 |
| `ally` heal modifier = 0.75 | ESTIMATION | `ALLY_AVG_STATS["avg_hp"] / avg_hero_hp` = 3.01/10.79 = 0.279 → too low. Or: ally_HP is what's being healed (3 HP pool) vs hero (11 HP pool), the heal is still 1:1 HP. The 0.75 represents ally's shorter lifespan. Could use `1 - (avg_cd / avg_hp)` = 1 - 1.12/3.01 = 0.628. Not exact. **Keep as CALIBRATED.** |
| `free_ally_avg_cost = 3.0` | ESTIMATION | DATA available: avg ally cost = 2.952. Use data. |
| `ignore_cost_play_assumed_cost = 3.5` | ESTIMATION | Use median player card cost from data |
| `splash_other_targets = 1.5` | ESTIMATION | `num_players - 1 + expected_active_minions` = 1 + 0.55 = 1.55 |
| `damage_sustained_default = 10.0` | ESTIMATION | `avg_hero_hp` from data = 10.79 |
| `READY_VALUES["ally"] = 1.0` | ESTIMATION | `ALLY_AVG_STATS["avg_atk"] * damage_er` = 1.68 × 0.766 = 1.287. Or avg of ATK and THW values |
| `accelerate = -1.0` | ESTIMATION | Should be `-1.0 * ER_BASELINES["threat_er"]` = -0.879 |
| `encounter_tuck_value = 1.5` | ESTIMATION | Could use `abs(SURGE_CHAIN_EV)` which already exists |

### 6B: Values derivable with new text-parsing data
| Value | Current | Needs |
|-------|---------|-------|
| `SEARCH_MULTIPLIERS` (7 values) | ESTIMATION | Compute actual search pool sizes: deck ~40 cards, discard ~10, top-5, encounter ~30. Then success_rate = pool_overlap / pool_size |
| `per_technique_damage = 4` | ESTIMATION | Parse technique-trait cards for avg damage |
| `cost_reduction_superpower = 0.8` | ESTIMATION | Count cards with Superpower trait / total playable cards |
| `cost_reduction_trait = 0.85` | ESTIMATION | Count trait-restricted cards / total |
| `stun_base / confuse_base = 0.8` | ESTIMATION | Analyze stun/confuse event cards: what ER do players pay per stun? Compare to derived stun_value |

### 6C: Values that need game simulation (keep as CALIBRATED)
| Value | Status |
|-------|--------|
| `RECURSION_VALUES` (5 values) | These depend on game-flow timing — keep CALIBRATED |
| `SELF_DAMAGE_PARAMS` (4 values) | Recovery scaling curve — keep CALIBRATED |
| `SCOUT_MODIFIERS` (7 values) | Information value is theoretical — keep CALIBRATED |
| `TRIGGER_MULTIPLIERS` (6 values) | Frequency estimates need Monte Carlo sim — keep CALIBRATED |
| `STATUS_TARGET_MULTIPLIERS` (7 values) | Timing/targeting value — keep CALIBRATED |
| Remaining `INLINE_EFFECT_PARAMS` (~15 values) | Niche edge cases — keep CALIBRATED |

---

## Phase 7: card_evaluator.py Centralization (from prior roadmap Phase 9)
**Priority: MEDIUM**
**Effort: Low**

Still ~20 inline magic numbers in `card_evaluator.py` not yet centralized.

| # | Task | Details |
|---|------|---------|
| 7.1 | Move hero stat fallbacks to mechanic_values.py imports | Replace 1.69, 1.53, 1.97, 3.52 with AVG_HERO_STATS references |
| 7.2 | Centralize alliance_bonus, form_restriction, lifetime scaling | Create CARD_EVALUATOR_PARAMS dict in mechanic_values.py |
| 7.3 | Update card_evaluator.py to import from mechanic_values | Mechanical replacement |

---

## Phase 8: Attachment & Environment EV from Data
**Priority: LOW-MEDIUM**
**Effort: Medium**

The encounter EV calculation uses `-1.5` for both attachment and environment cards — a pure estimation.

| # | Task | Details |
|---|------|---------|
| 8.1 | Parse attachment card text for ER impact | Categorize: stat debuffs, forced actions, restrictions |
| 8.2 | Parse environment card text for ER impact | Similar categorization |
| 8.3 | Compute weighted mean ER cost per type | Replace -1.5 with data-derived values |

---

## Phase 9: Resource Economy from Card Pool Analysis
**Priority: LOW**
**Effort: Low**

| # | Task | Details |
|---|------|---------|
| 9.1 | Compute typed_resource value | Count cards requiring specific resource types → restriction frequency → penalty |
| 9.2 | Compute resource_requirement_penalty | From actual card pool: what fraction of deck can't play a typed card? |

---

## Phase 10: Validation Framework
**Priority: HIGH (should run after every phase)**
**Effort: Medium**

| # | Task | Details |
|---|------|---------|
| 10.1 | Create `tests/test_mechanic_values_consistency.py` | Assert all DERIVED values match their formulas, all DATA values match pipeline output |
| 10.2 | Create `tests/test_er_model_regression.py` | Score a reference set of ~50 well-known cards, assert scores within ±5% of expected |
| 10.3 | CI integration | Run tests on every commit touching analytics/ |

---

## Execution Order & Dependencies

```
Phase 1 (Data Infrastructure) ──┐
                                 ├──→ Phase 2 (ER Baselines)
Phase 3 (Encounter Parser) ─────┤
                                 ├──→ Phase 4 (Heal Effectiveness)
                                 │
                                 ├──→ Phase 6A (Derivable C2 values)
                                 │
                                 └──→ Phase 6B (Text-parsing C2 values)

Phase 5 (Tier Thresholds) ───────── Depends on Phase 2

Phase 7 (card_evaluator.py) ─────── Independent

Phase 8 (Attachment/Env EV) ─────── Depends on Phase 3

Phase 9 (Resource Economy) ──────── Depends on Phase 1

Phase 10 (Validation) ──────────── Run after each phase
```

**Recommended execution:** 1 → 10 → 3 → 2 → 7 → 6A → 4 → 5 → 6B → 8 → 9

---

## Expected Impact

| Phase | Estimations Eliminated | Impact on Model |
|-------|----------------------|-----------------|
| 1 (Infrastructure) | ~10 (stale → refreshed DATA) | Foundation accuracy |
| 2 (ER Baselines) | 0 (already DATA, but reproducible) | Reproducibility |
| 3 (Encounter Parser) | ~8 (encounter rates) | Keyword/encounter accuracy |
| 4 (Heal Effectiveness) | 1 (but high-impact) | All heal/recovery values |
| 5 (Tier Thresholds) | ~8 (tier boundaries) | Display/ranking accuracy |
| 6A (Derivable C2) | ~10 | Per-card effect accuracy |
| 6B (Text-parsing C2) | ~10 | Per-card effect accuracy |
| 7 (card_evaluator) | ~20 (centralized) | Consistency |
| 8 (Attach/Env EV) | 2 | Encounter economy |
| 9 (Resource Economy) | 3 | Resource valuation |
| 10 (Validation) | 0 | Regression safety |
| **TOTAL** | **~72 of ~110** | |

After all phases: **~38 remaining estimations** (game-sim calibrated values in 6C that genuinely need Monte Carlo or expert judgment).

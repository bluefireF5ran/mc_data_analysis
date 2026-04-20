# Codebase Audit Report: Magic Numbers, Duplication & Data-Driven Gaps

## Scope

Full audit of the ER (Effective Resources) model codebase covering:
- `analytics/core/mechanic_values.py` — Single source of truth (~1400 lines)
- `analytics/core/villain_context.py` — Per-villain contextual values (~400 lines)
- `analytics/balance/effect_valuer.py` — Effect valuation engine (~1000 lines)
- `analytics/balance/card_evaluator.py` — Card evaluation pipeline (~300+ lines)
- `analytics/mathematical/er_model.py` — ER scoring & cost penalties (~400 lines)
- `pages/1_ER_Model_Stats.py` — Streamlit UI dashboard
- `scripts/` — Analysis scripts & legacy prototypes

---

## Summary of Findings

| Category | Count | Severity |
|----------|-------|----------|
| Duplicated constants (villain_context.py vs mechanic_values.py) | 15+ | **HIGH** |
| Stale values in analysis scripts | 3 scripts | **HIGH** |
| Wrong default value (hero_recovery=3.0 vs 3.52) | 1 | **HIGH** |
| Inconsistent formulas (stun/confuse/tough) | 3 | **HIGH** |
| Inline magic numbers in effect_valuer.py | 40+ | **MEDIUM** |
| Inline magic numbers in card_evaluator.py | ~20 | **MEDIUM** |
| Hardcoded display constants in pages/ | ~15 | **MEDIUM** |
| Fully redundant legacy scripts | 4 files | **LOW** |

---

## 1. HIGH SEVERITY: Duplicated & Stale Constants

### 1.1 villain_context.py duplicates mechanic_values.py

`villain_context.py` defines 15+ module-level constants that duplicate values already in `mechanic_values.py`. If `mechanic_values.py` is updated, `villain_context.py` silently stays stale.

| villain_context.py | Value | mechanic_values.py source | Match? |
|---|---|---|---|
| `MINION_AVG_ATK` | 1.76 | `MINION_STATS["encounter"]["avg_atk"]` | ✅ |
| `MINION_AVG_SCH` | 1.21 | `MINION_STATS["encounter"]["avg_sch"]` | ✅ |
| `MINION_AVG_HEALTH` | 4.53 | `MINION_STATS["encounter"]["avg_hp"]` | ✅ |
| `MINION_GUARD_RATE` | 0.152 | `MINION_STATS["guard_rate"]` | ✅ |
| `MINION_RETALIATE_RATE` | 0.082 | `MINION_STATS["retaliate_rate"]` | ✅ |
| `ENCOUNTER_SURGE_RATE` | 0.175 | `ENCOUNTER_RATES["surge_rate"]` | ✅ |
| `SIDE_SCHEME_AVG_THREAT` | 3.15 | `ENCOUNTER_RATES["side_scheme_avg_threat"]` | ✅ |
| `SIDE_SCHEME_ACCEL_RATE` | 0.264 | `ENCOUNTER_RATES["accel_rate"]` | ✅ |
| `SIDE_SCHEME_HAZARD_RATE` | 0.202 | `ENCOUNTER_RATES["hazard_rate"]` | ✅ |
| `SIDE_SCHEME_CRISIS_RATE` | 0.166 | `ENCOUNTER_RATES["crisis_rate"]` | ✅ |
| `AVG_ENCOUNTER_BOOST` | 1.344 | `GAME_CONSTANTS["avg_encounter_boost"]` | ✅ |
| `AVG_HAND_SIZE` | 4.8 | `GAME_CONSTANTS["avg_hand_size"]` | ✅ |
| `READY_VALUE` | 1.334 | `mechanic_values.READY_VALUE` = 1.320 | ❌ **DRIFT** |
| `DRAW_VALUE` | 1.277 | `DRAW_VALUE_UI` | ✅ |
| `SEARCH_DECK` | 1.9 | `CARD_EFFECTS["search_deck"]["value"]` = 2.0 | ❌ **DRIFT** |
| `SEARCH_TOP_X` | 0.77 | `CARD_EFFECTS["search_top_x"]["value"]` = 0.75 | ❌ **DRIFT** |

**3 values have already drifted** between the two files.

### 1.2 ContextualValues dataclass defaults duplicate hero stats

The `ContextualValues` dataclass has hardcoded defaults:
- `hero_recovery = 3.0` — **WRONG**, should be `AVG_HERO_STATS["avg_rec"] = 3.52`
- `hero_atk = 1.69`, `hero_thw = 1.53`, `hero_def = 1.97` — correct but fragile
- `damage_er = 0.766`, `threat_er = 0.879`, `heal_er = 1.148` — correct but fragile

### 1.3 Inconsistent formulas between villain_context.py and mechanic_values.py

| Formula | villain_context.py | mechanic_values.py |
|---|---|---|
| `compute_confuse_value` | `sch + 1.5` (magic 1.5 = "threat accumulation") | `avg_sch × threat_er × keyword_factor` |
| `compute_tough_value` | `2 × block` (normal), `block × 0.8` (overkill) | `avg_atk × prevent_er × piercing_factor` |
| `compute_stun_value` | `atk × block_er × stalwart_adj` | Similar but different factors |

These formulas produce **different results** for the same villain, meaning the output depends on which path is called.

### 1.4 Three analysis scripts with stale SECONDARY_VALUES

| Script | Stale Values |
|---|---|
| `scripts/comprehensive_damage_analysis.py` | `draw_1=0.708` (should be 1.277), `threat_1=0.867` (should be 0.879), `heal_1=1.0` (should be 1.148) |
| `scripts/comprehensive_threat_analysis.py` | `damage_1=0.667` (should be 0.766), `draw_1=0.708` (should be 1.277) |
| `scripts/comprehensive_heal_prevention_analysis.py` | `AVG_VILLAIN_ATK=3.285` (should be 3.070), `deal_damage_1=0.667` (should be 0.766), `threat_1=1.000` (should be 0.879) |

None import from `mechanic_values.py`. If re-run, they'd produce incorrect results.

---

## 2. MEDIUM SEVERITY: Inline Magic Numbers

### 2.1 effect_valuer.py — 40+ magic numbers not in mechanic_values.py

These values are inline in methods with comments but not centralized:

**Status effect target multipliers:**
| Method | Value | Meaning |
|---|---|---|
| `value_stun` | 0.9 | villain target |
| `value_stun` | 0.4 | minion target |
| `value_stun` | 0.8 | entry trigger |
| `value_stun` | 0.6 | after_attack trigger |
| `value_stun` | 1.0 | each_enemy multiplier |
| `value_confuse` | 0.9, 0.4, 1.0 | same pattern as stun |
| `value_tough` | 1.2, 0.2, 0.9 | hero/leader/character targets |

**Conditional/trigger multipliers:**
| Method | Value | Meaning |
|---|---|---|
| `value_draw` | 0.6, 0.4, 0.5 | conditional triggers (side_scheme/confused/generic) |
| `value_scout` | 0.3, 0.2, 0.7 | reorder/add_to_hand/player_deck bonuses |
| `value_scout` | 1.0, 1.3, 1.6 | trigger frequency factors |
| `value_recursion` | 0.4 | spend penalty |
| `value_heal` | 0.5 | non-response penalty |
| `value_heal` | 2.5, 1.0, 1.0 | trigger frequencies (damage_dealt/attack/minion_defeated) |
| `value_search` | 0.6 | alter_ego penalty |
| `value_search` | 1.2 | exhaust search premium |

**Inline calculations in `value_effects()`:**
| Value | Context |
|---|---|
| 1.5 | other targets for splash damage |
| 2 | average villain stage |
| 3.0 | scout_continuous value |
| 2.0 | extra ready value for hero_and_weapons |
| 3.0 × 0.8 | free ally savings |
| 2.5 | sneak_attack ally savings |
| 0.5 | exhaust ally cost |
| -1.5 | sacrifice ally penalty |
| 1.0 | basic power boost per point |
| 0.5 | shuffle into deck per card |
| 0.8, 0.85 | cost reduction target multipliers (superpower/trait) |
| 0.7 | minion synergy bonus |
| 2 | event min instances |
| 0.6 | ally stat boost multiplier |
| 4 × damage_er | per technique value |
| 0.5 | exhaust resource net |
| 0.5 | all-purpose counter |
| 0.25 | deck top recovery factor |
| 1.5 | avg acceleration tokens |
| 0.5 | progress counter probability |
| 1 × damage_er | leader boost |
| 2.0 × 0.6 | leader minion move factors |
| 0.01 | shuffle encounter value |
| 0.08 | remove from game value |
| 0.12 | cannot be canceled bonus |
| 0.4 × 0.5 | prevent encounter factors |
| 0.70 | self-damage base penalty |
| (recovery - 2.0) / 10.0 | recovery factor formula |

### 2.2 card_evaluator.py — ~20 inline magic numbers

| Value | Meaning | Context |
|---|---|---|
| 1.69 / 1.53 / 1.97 / 3.52 | Hero stat defaults | Fallbacks in `_get_context_for_card()` |
| 6 | damage_equals_damage_taken default | Event context |
| 2 | avg ally THW (rounded) | Ally evaluation |
| 3 | avg ally cost | Ally evaluation |
| 0.1 | Alliance keyword bonus | Upgrade evaluation |
| 0.5 | Partial block factor | Ally evaluation |
| 0.9 | Form-restriction penalty | Card restriction |
| 0.95 | Resource-restriction penalty | Resource card |
| 0.5, 0.3, 0.4 | Lifetime scaling factors | Upgrade/support evaluation |
| 0.8, 0.5, 1.2 | Resource doubling rates | Resource evaluation |
| -0.5, -0.2 | Fragility penalties | Ally fragility |

### 2.3 pages/1_ER_Model_Stats.py — ~15 hardcoded display values

- Cost penalty tables duplicating `er_model.COST_PENALTIES`
- Lifetime/tempo tables duplicating `er_model.EXPECTED_LIFETIME`
- Treachery stats as hardcoded strings ("2.934", "2.642", "15.9%")
- Draw value curves (1.0, 2.5, 4.5, 7.5)
- Encounter mill penalty as string ("-0.500")

---

## 3. LOW SEVERITY: Legacy Dead Code

### 3.1 Four fully redundant effect_valuation scripts

| File | Status |
|---|---|
| `scripts/effect_valuation.py` | Pre-ER prototype. 100% superseded by `analytics/balance/effect_valuer.py` |
| `scripts/effect_valuation_v2.py` | Copy of v1 with minor parsing improvements |
| `scripts/effect_valuation_final.py` | "Final" version, still pre-ER |
| `scripts/effect_valuation_er.py` | First ER attempt, predates full pipeline |

None are imported by production code. All compute villain stats from raw data instead of using `mechanic_values.py`.

### 3.2 Three stale analysis scripts (archival)

`comprehensive_damage_analysis.py`, `comprehensive_threat_analysis.py`, `comprehensive_heal_prevention_analysis.py` — used to derive the original ER baselines, now stale. Not imported by production code but dangerous if re-run.

---

## 4. What's Working Well

### er_model.py is clean
- `COST_PENALTY_PARAMS`: Power law parameters documented as CALIBRATED
- `EXPECTED_LIFETIME`, `TEMPO_TAX`, `BOARD_SLOT_COST`: All documented with derivations
- `compute_restriction_factor`: Well-structured with named sets (`IDENTITY_TRAITS`, `AE_FORM_TRAITS`)

### mechanic_values.py is comprehensive
- Sections A-K cover all game mechanics
- Most values are DATA or DERIVED with documented formulas
- The C2 section (effect modifiers) is the one area with remaining empirical magic numbers (~60 values), but these were audited in ANALYSIS_C2_MAGIC_NUMBERS.md

### Architecture intent is sound
- Single source of truth in mechanic_values.py
- Contextual valuation through villain_context.py → effect_valuer.py pipeline
- Type-specific evaluation in card_evaluator.py dispatching to er_model.py
- The problem is execution gaps, not design flaws

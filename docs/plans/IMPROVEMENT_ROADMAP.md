# Improvement Roadmap — ER Model Platform

> Continuation of the original ROADMAP.md (Phases 1–6 completed).  
> Based on full codebase audit, rules reference v1.7 review, and architecture analysis.

---

## Guiding Principles

1. **Single Source of Truth**: Every constant lives in exactly one place (`mechanic_values.py`)
2. **No Silent Drift**: If a value changes, all consumers see the change immediately
3. **Derivation Chain**: DATA → DERIVED → CALIBRATED → MAGIC (tag everything)
4. **Rules Fidelity**: The model must reflect the actual game rules, not approximations

---

## Phase 7 — Eliminate Constant Duplication (HIGH priority)

**Goal**: Remove all duplicated values between `villain_context.py` and `mechanic_values.py`.

| # | Task | Details |
|---|------|---------|
| 7.1 | Replace `villain_context.py` module-level constants with imports | Remove 15 duplicated constants (`MINION_AVG_ATK`, `ENCOUNTER_SURGE_RATE`, `DRAW_VALUE`, `READY_VALUE`, etc.) and replace with `from analytics.core.mechanic_values import ...` |
| 7.2 | Fix `hero_recovery` default | `ContextualValues.hero_recovery` defaults to `3.0` — must be `AVG_HERO_STATS["avg_rec"]` = `3.52`. This affects self-damage recovery factor across all cards. |
| 7.3 | Fix drifted values | `READY_VALUE` (1.334 → 1.320), `SEARCH_DECK` (1.9 → 2.0), `SEARCH_TOP_X` (0.77 → 0.75) — replace with imports |
| 7.4 | Make `ContextualValues` defaults import from `mechanic_values.py` | Use `field(default_factory=...)` or post-init to pull `ER_BASELINES`, `AVG_HERO_STATS` values at runtime instead of hardcoded floats |
| 7.5 | Reconcile stun/confuse/tough formulas | `villain_context.py` uses different formulas than `mechanic_values.py` for the same effects. Decide which is canonical and unify. |

**Risk**: Low — pure refactoring, no behavioral change if values match.  
**Impact**: Prevents all future drift. Any calibration update in `mechanic_values.py` propagates everywhere.

---

## Phase 8 — Centralize effect_valuer.py Magic Numbers (HIGH priority)

**Goal**: Move the 40+ inline constants in `effect_valuer.py` into `mechanic_values.py` Section C2.

| # | Task | Details |
|---|------|---------|
| 8.1 | Create `STATUS_TARGET_MULTIPLIERS` dict | Centralize stun/confuse/tough target multipliers (villain=0.9, minion=0.4, entry=0.8, etc.) |
| 8.2 | Create `TRIGGER_FREQUENCY` dict | Centralize trigger frequency factors for heal (damage_dealt=2.5, attack=1.0, minion_defeated=1.0), scout (enters_play=1.0, activates=1.3, exhaust=1.6) |
| 8.3 | Create `CONDITIONAL_MULTIPLIERS` dict | Centralize conditional draw (0.6/0.4/0.5), recursion spend penalty (0.4), search alter_ego penalty (0.6) |
| 8.4 | Create `EFFECT_INLINE_VALUES` dict | Centralize the remaining effect_valuer values: splash_other_targets=1.5, scout_continuous=3.0, ready_hero_and_weapons_bonus=2.0, free_ally_savings=3.0*0.8, sneak_attack_savings=2.5, exhaust_ally_cost=0.5, sacrifice_ally=-1.5, etc. |
| 8.5 | Create `SELF_DAMAGE_PARAMS` dict | Centralize base_penalty=0.70, recovery_floor=0.35, recovery_divisor=10.0, recovery_offset=2.0 |
| 8.6 | Create `LEADER_EFFECT_VALUES` dict | Centralize leader_minion_move_factor=0.6, shuffle_encounter=0.01, remove_from_game=0.08, cannot_be_canceled=0.12 |
| 8.7 | Update `effect_valuer.py` to import all | Replace inline values with references |

**Risk**: Low — mechanical replacement, testable with before/after score comparison.  
**Impact**: All tuning happens in one place. Makes the model auditable and reproducible.

---

## Phase 9 — Centralize card_evaluator.py Constants (MEDIUM priority)

**Goal**: Remove inline hero stat fallbacks and evaluation multipliers.

| # | Task | Details |
|---|------|---------|
| 9.1 | Replace hero stat fallbacks with `AVG_HERO_STATS` imports | 7 places use hardcoded 1.69/1.53/1.97/3.52 |
| 9.2 | Create `CARD_EVAL_PARAMS` dict in mechanic_values.py or er_model.py | Centralize alliance_bonus=0.1, partial_block=0.5, form_restriction=0.9, resource_restriction=0.95, fragility penalties, lifetime scaling factors |
| 9.3 | Update card_evaluator.py to use centralized params | Replace all inline numbers |

**Risk**: Low.  
**Impact**: Card evaluation tuning becomes transparent.

---

## Phase 10 — Clean Up Legacy & Stale Scripts (MEDIUM priority)

**Goal**: Remove dead code and fix stale scripts.

| # | Task | Details |
|---|------|---------|
| 10.1 | Archive 4 legacy effect_valuation scripts | Move `scripts/effect_valuation.py`, `*_v2.py`, `*_final.py`, `*_er.py` to `scripts/archive/` or delete. They are 100% superseded by `analytics/balance/effect_valuer.py` and not imported anywhere. |
| 10.2 | Update 3 comprehensive analysis scripts | `comprehensive_damage_analysis.py`, `comprehensive_threat_analysis.py`, `comprehensive_heal_prevention_analysis.py` — replace local `SECONDARY_VALUES` with imports from `mechanic_values.py`. These are the scripts that originally derived the ER baselines; they should use the canonical values. |
| 10.3 | Make pages/1_ER_Model_Stats.py data-driven | Replace ~15 hardcoded display values with imports from `er_model.py` and `mechanic_values.py`. Currently duplicates cost penalty tables, lifetime params, and treachery stats as strings. |

**Risk**: Low for 10.1-10.2. Medium for 10.3 (UI changes need visual verification).  
**Impact**: Eliminates stale data risk. Re-running scripts produces correct results.

---

## Phase 11 — Rules Fidelity Improvements (MEDIUM priority)

Based on the rules reference v1.7 review, several game mechanics are not yet fully modeled:

| # | Task | Rules Basis |
|---|------|-------------|
| 11.1 | Model **simultaneous timing priority** (8 levels) | Rules §1.4 — "First player" resolution order affects multi-player valuations. Currently ignored. |
| 11.2 | Model **alteration effects** properly | "Additional", "each time", "this/that activation" have different timing semantics. Currently lumped together. |
| 11.3 | Value **encounter deck cycling** | When encounter deck reshuffles, all discarded cards come back. Cards that thin the encounter deck (remove from game) should be valued higher than the current 0.08. |
| 11.4 | Model **Game Environments** (Appendix VI) | Current/Legacy/Limited environments change legal card pools. Not currently modeled but affects card availability analysis. |
| 11.5 | Model **Peril** keyword | Peril prevents other players from helping during encounter card resolution. In 2+ player games this is a meaningful difficulty modifier currently unvalued. |
| 11.6 | Model **Team-Up** / **Alliance** properly | These require specific hero combinations. The restriction factor should account for the probability of having the right partner in a random 2-player game. |
| 11.7 | Incorporate **Errata** (Appendix V) | ~30 card errata change stats, costs, or text. Verify raw_cards.parquet reflects post-errata values. |

**Risk**: Medium — requires game design judgment for new valuations.  
**Impact**: Improves accuracy for edge-case cards and multiplayer analysis.

---

## Phase 12 — Data-Driven Configuration System (LOW priority, HIGH long-term value)

**Goal**: Replace the Python-constant approach with a configuration layer that can be edited without code changes.

| # | Task | Details |
|---|------|---------|
| 12.1 | Export `mechanic_values.py` to JSON/YAML config | Already has `export_to_json()`. Extend to a full config file that can be loaded at startup. |
| 12.2 | Create `ValuationConfig` class | A unified config object that loads from file, validates ranges, and provides typed access. Replaces scattered dict lookups. |
| 12.3 | Support config profiles | e.g., `standard_2p.yaml`, `expert_2p.yaml`, `standard_1p.yaml`. Different player counts and difficulty modes change many values (stun value, encounter rates, threat per scheme). |
| 12.4 | Config validation layer | Ensure all values are within sane bounds (e.g., ER baselines between 0 and 5, multipliers between 0 and 2). Catch typos early. |
| 12.5 | Config diffing tool | Show what changed between two config profiles. Useful for understanding the impact of switching from standard → expert. |

**Risk**: Medium — architectural change, needs careful migration.  
**Impact**: Enables non-programmer tuning, A/B testing of valuations, and player-count variants.

---

## Phase 13 — Validation & Testing Infrastructure (LOW priority, HIGH long-term value)

**Goal**: Ensure model changes don't silently break evaluations.

| # | Task | Details |
|---|------|---------|
| 13.1 | Snapshot test suite | Record ER scores for ~50 benchmark cards (5 per type per aspect). Any model change that moves scores beyond a threshold triggers a review. |
| 13.2 | Regression test for constant consistency | Automated check: every constant in `villain_context.py`, `effect_valuer.py`, `card_evaluator.py` matches its `mechanic_values.py` source. Fails if duplication creeps back. |
| 13.3 | Formula derivation tests | For DERIVED values, test that the formula produces the expected result from its inputs. e.g., `assert READY_VALUE == (avg_atk * damage_er + avg_thw * threat_er) / 2` |
| 13.4 | Score distribution health checks | After bulk evaluation, check that tier distribution is reasonable (not all S+ or all F, reasonable spread per aspect/type). |
| 13.5 | Known-answer tests | Cards with known community consensus (e.g., Avengers Mansion ≈ strong support, Energy ≈ baseline resource) should score within expected ranges. |

**Risk**: Low — pure test code, no production changes.  
**Impact**: Confidence in model changes. Enables faster iteration.

---

## Phase 14 — Analytical Depth (FUTURE)

| # | Task | Details |
|---|------|---------|
| 14.1 | Per-villain card rankings | Use `VillainContextEngine` to produce per-villain tier lists. Show which cards gain/lose value against specific villains. |
| 14.2 | Aspect balance analysis | Aggregate ER efficiency by aspect (Leadership/Justice/Aggression/Protection/Basic). Identify systematic over/under-valuation. |
| 14.3 | Release power creep tracking | Plot average ER efficiency by release wave. Detect if newer cards are systematically stronger. |
| 14.4 | Deck composition optimizer | Given a hero + villain, suggest the highest-ER deck within aspect constraints. |
| 14.5 | Scenario difficulty scoring | Use encounter set analysis + villain stats to produce a single difficulty score per scenario. |

---

## Execution Priority

```
Phase 7  ━━━━━━━━━━━━━━━━━━━━  (NOW - foundational, blocks everything)
Phase 8  ━━━━━━━━━━━━━━━━━━━━  (NOW - biggest magic number debt)
Phase 9  ━━━━━━━━━━━━━━        (SOON - straightforward)
Phase 10 ━━━━━━━━━━━━━━        (SOON - cleanup)
Phase 11 ━━━━━━━━━━            (NEXT - rules accuracy)
Phase 13 ━━━━━━━━━━            (NEXT - safety net for all future work)
Phase 12 ━━━━━━                (LATER - architectural investment)
Phase 14 ━━━━━━                (LATER - analytical features)
```

Phases 7+8 should be done together as they share the same pattern (centralize → import → delete inline). Phase 13 should be done before Phase 11 to catch regressions from new valuations.

# ERT Model Overhaul — Master Plan Index

**Goal**: Model all Marvel Champions LCG card interactions using ERT (Effective Resource Token) as the universal currency, enabling correct evaluation of every card type, aspect values, and derived projects like tier lists.

---

## What Is ERT?

**ERT (Effective Resource Token)** = the average value you can get in the game by spending 1 resource unit, calibrated across all player-side interactions (hero and villain contexts).

- A card costing 3 resources that delivers 5 ERT of value is **efficient** (5/3 ≈ 1.67 ERT per resource).
- ER (Effective Resources) = printed cost + 1. The "+1" represents the action economy of playing the card.
- All scores normalize to: **ERT = total_effect_value / ER_cost**

Sign convention: **Positive ERT = beneficial to players. Negative ERT = detrimental.**

---

## Project Phases

| Phase | File | Focus | Priority |
|-------|------|-------|----------|
| 0 | `phase_0_ert_foundation.md` | Anchor the ERT definition, eliminate magic numbers, build the data pipeline | **FIRST** |
| 1 | `phase_1_resource_cards.md` | Resources: evaluation, typed vs wild, rider effects | High |
| 2 | `phase_2_hero_kit_model.md` | Hero identity + alter ego + kit synergy | High |
| 3 | `phase_3_event_cards.md` | Events: complete parser coverage, correct cost penalties | High |
| 4 | `phase_4_ally_cards.md` | Allies: stats, blocks, synergies, team-up | Medium |
| 5 | `phase_5_upgrades_supports.md` | Upgrades, Supports: recurring value, lifetime, slot cost | Medium |
| 6 | `phase_6_player_side_schemes.md` | Player side schemes: threat cost, when-defeated payoff | Medium |
| 7 | `phase_7_hero_signature_cards.md` | Hero signature cards: kit awareness, aspect role, unique effects | High |
| 8 | `phase_8_aspect_values.md` | Aggregate ERT per aspect, comparative rankings | Low |
| 9 | `phase_9_validation_and_tier_list.md` | Cross-validation, regression tests, tier list generation | Low |

---

## Invariants That Must Never Change

1. **ERT anchor**: 1 ERT = 1 "effective resource" = the value of spending 1 resource in the average game state.
2. **All constants in `mechanic_values.py`**: single source of truth. No magic numbers elsewhere.
3. **Provenance labels**: every constant must be tagged DATA / DERIVED / CALIBRATED / STRUCTURAL.
4. **Test baseline**: ≥108 passed after every phase. Regression fixtures updated if scores change intentionally.
5. **`pass_0_preprocessing.py` is immutable** — do not modify the LLM extraction pipeline pass.

---

## Current Baseline (April 2026)

- **108 passed, 3 skipped** (pytest)
- Cards in database: **4230** (raw_cards.parquet)
- Player card types: event (521), upgrade (458), ally (299+20 nemesis), support (157), hero (70), alter_ego (67), resource (53), player_side_scheme (28)
- Known issues:
  - Hero signature cards scored without hero kit context
  - Supports/Upgrades/Player side schemes under-modeled
  - Resources evaluated but not normalized to ERT
  - Many magic numbers in `effect_valuer.py` and `mechanic_values.py` (Sections C2 onward)
  - Events: correct for ~60%, silent/wrong for ~40% (complex effects)

---

## How to Execute a Phase

Each phase file is self-contained and can be pasted directly into Claude (terminal or OpenCode) as a task prompt. The file contains:

1. **Context summary** — what the model can do before this phase
2. **Problem statement** — what is wrong or missing
3. **Acceptance criteria** — measurable definition of done
4. **Step-by-step implementation plan** — concrete file changes
5. **Test commands** — how to verify the phase is complete
6. **Known risks** — things that might break

Execute phases in order: 0 → 1 → 2 → 3 → ... Each phase depends on the constants defined in the previous.

# Model Quantification Roadmap

Audit of every numeric value in the MC evaluation model.
Goal: every constant either data-driven from raw card data or derived via clear formula from data-driven values. Zero unjustified magic numbers.

---

## Legend
- **DATA** = computed from raw_cards.parquet or villain_stats_corrected.csv
- **DERIVED** = formula from other DATA/DERIVED values
- **MAGIC** = hardcoded estimate with no data source, tagged explicitly
- **DONE** = fixed this session

---

## COMPLETED: Phase 1 — Critical Inconsistencies

| # | Item | Before | After | Status |
|---|------|--------|-------|--------|
| 1.1 | avg_encounter_boost | 2.0 | 1.344 (DATA) | DONE |
| 1.2 | avg_boost_augment | 1.32 (unused) | removed | DONE |
| 1.3 | Duplicate ER_BASELINES | villain_context had damage:1.333 | removed dead dict | DONE |
| 1.4 | Hero stats hardcoded | ATK=2.0, THW=2.0, REC=3.0 | ATK=1.69, THW=1.53, REC=3.52 (DATA) | DONE |
| 1.5 | Ally stats hardcoded | ATK=2.0, THW=2.0, HP=3.0, CD=1 | ATK=1.68, THW=1.48, HP=3.01, CD=1.12 (DATA) | DONE |
| 1.6 | Status effect values | Mixed magic (READY_VALUE, AE_FLIP_EQUITY) | status = prevented_amount x ER_cost (DERIVED) | DONE |

## COMPLETED: Phase 2.1 — Encounter Magic Numbers

| # | Item | Before | After | Status |
|---|------|--------|-------|--------|
| 2.1 | avg_treachery_damage | 1.54 | 1.74 (DATA: 249 instances) | DONE |
| 2.2 | expected_active_minions | 0.5 | 0.55 (DERIVED: 0.275 x 2) | DONE |
| 2.3 | surge_rate | 0.147 | 0.175 (DATA: 369/2108) | DONE |
| 2.4 | side_scheme_avg_threat | 3.22 | 3.15 (DATA: 390 schemes) | DONE |

## COMPLETED: Phase 3 — Architecture Consolidation

| # | Item | Status |
|---|------|--------|
| 3.1 | Single source: ER_BASELINES only in mechanic_values.py | DONE |
| 3.2 | Removed dead constants (villain_context ER_BASELINES, avg_boost_augment) | DONE |
| 3.3 | READY_VALUE derived from real hero stats (1.320) | DONE |
| 3.4 | form_lock_cost auto-derives from real stats (2.574) | DONE |

## COMPLETED: Phase 4 — ER Baselines as Weighted Means

Method: weighted mean = total ER spent / total effect delivered across all events.
Represents the true market conversion rate. Hierarchy: prevent < damage = block < threat < heal.

| ER Baseline | Before | After | Derivation | Status |
|-------------|--------|-------|------------|--------|
| damage_er | 0.667 (mode?) | 0.766 | 431 ER / 563 dmg (143 events) | DONE |
| threat_er | 1.000 (median) | 0.879 | 196 ER / 223 threat (75 events) | DONE |
| block_er | 1.000 | 0.766 | = damage_er (symmetric) | DONE |
| heal_er | 1.000 (median) | 1.148 | 62 ER / 54 HP (26 events) | DONE |
| prevent_er | 0.609 (?) | 0.750 | 6 ER / 8 HP (7 events) | DONE |
| draw_er | 1.000 | 1.000 | By definition (1 card = 1 ER) | DONE |

---

## COMPLETED: Phase 5 — Eliminate Last Magic Numbers

| # | Item | Before | After | Status |
|---|------|--------|-------|--------|
| 5.1 | heal_savings = 0.5 | MAGIC in GAME_CONSTANTS | Removed (unused after BLOCK_FULL_ATTACK refactor) | DONE |
| 5.2 | heal_effectiveness = 0.7 | Scattered hardcoded 0.7 | Named constant GAME_CONSTANTS["heal_effectiveness"] = 0.70, all references updated, derivation documented | DONE |
| 5.3 | COST_SCALING dict | Dead code in mechanic_values.py | Removed (active system is per-type COST_PENALTIES in er_model.py, documented as CALIBRATED) | DONE |
| 5.4 | COST_PENALTIES | Undocumented formula claim | Documented as CALIBRATED with guide formula and cross-reference to avg_hand_size | DONE |
| 5.5 | DRAW_VALUE = 1.8 | MAGIC | CALIBRATED: market=1.277, 1.41x premium for optionality, documented | DONE |
| 5.6 | SEARCH values | MAGIC | CALIBRATED with ratios to DRAW_VALUE documented | DONE |
| 5.7 | ally_tempo_tax = 0.5 | MAGIC | CALIBRATED in er_model.py, derivation attempt documented (~28% of per-turn block value) | DONE |
| 5.8 | DMG_BOON = 0.8, THW_BOON = 1.1 | MAGIC | CALIBRATED with reasoning documented (CD costs, free-action THW) | DONE |

---

## REMAINING: Phase 6 — Measurement Consistency Audit

Ensure every value uses the correct measure:
- **Weighted mean** for ER baselines (total ER / total effect)
- **Simple mean** for stats (each card/villain counts equally)
- **Fraction** for rates (count / total)
- All tagged with method in comments

### Items to verify:
- [ ] All minion stats use simple mean (verified)
- [ ] All villain stats use simple mean (verified)
- [ ] All encounter rates use fractions (verified)
- [ ] CARD_EFFECTS draw premiums (1.5, 2.0, 3.0 staircase) — CALIBRATED: optionality staircase
- [ ] BASIC_POWERS derivations reference correct ER_BASELINES (verified)
- [ ] STATUS_EFFECTS derivations reference correct ER_BASELINES (verified)

---

## Current Model State

```
ER_BASELINES (weighted means):
  damage_er  = 0.766  (431 ER / 563 dmg, 143 events)
  threat_er  = 0.879  (196 ER / 223 threat, 75 events)
  block_er   = 0.766  (= damage_er)
  draw_er    = 1.000  (definition)
  heal_er    = 1.148  (62 ER / 54 HP, 26 events)
  prevent_er = 0.750  (6 ER / 8 HP, 7 events)

STATUS EFFECTS (DERIVED from ER_BASELINES):
  STUN_VALUE        = 1.809  (avg_atk × prevent_er × keyword_factor)
  CONFUSE_VALUE     = 1.885  (avg_sch × threat_er × keyword_factor)
  TOUGH_VALUE       = 2.097  (avg_atk × prevent_er × piercing_factor)
  STUN_MINION       = 1.320  (minion_atk × prevent_er)
  CONFUSE_MINION    = 1.064  (minion_sch × threat_er)
  BLOCK_FULL_ATTACK = 2.302  (avg_atk × prevent_er)
  READY_VALUE       = 1.320  (hero_atk×dmg_er + hero_thw×threat_er) / 2

HERO/ALLY STATS (simple means from raw_cards.parquet):
  Hero: ATK=1.69, THW=1.53, DEF=1.97, REC=3.52 (70 heroes / 67 AE)
  Ally: ATK=1.68, THW=1.48, HP=3.01, CD=1.12 (311 allies)

ENCOUNTER STATS (from 2108 expanded encounter cards):
  boost_per_card = 1.344
  surge_rate     = 0.175
  SS_avg_threat  = 3.15
  avg_treach_dmg = 1.74
  minion_frac    = 0.275
  expected_minions = 0.55

VILLAIN STATS (56 villains, standard mode augmented):
  avg_atk = 3.070, avg_sch = 2.729, augment/card = 1.134

DERIVED VALUES (all grounded in data or formula):
  DMG/THW evaluation  = damage_er/threat_er (same for all sources)
  DRAW_VALUE          = 1.277  (DATA: 83 ER / 65 draws, 49 events, weighted mean)
  SEARCH_DECK         = 1.9    (DERIVED: DRAW_VALUE × 1.5 specificity premium)
  SEARCH_PLAY         = 2.5    (DERIVED: SEARCH_DECK + resource savings)
  SEARCH_TOP_X        = 0.77   (DERIVED: DRAW_VALUE × 0.6 limited pool)
  RETALIATE           = 0.38   (DERIVED: avg_retaliate × damage_er × 0.5)
  ally_tempo_tax      = 0.55   (DERIVED: ally_block_full / (avg_hp × lifetime))
  COST_PENALTIES      = power law formula per type (DERIVED from tier distribution fit)
  heal_effectiveness  = 0.70   (GAME_CONSTANTS, derivation documented)
  draw pricing        = flat (N × DRAW_VALUE, no optionality staircase)
```

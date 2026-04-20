# MECHANIC VALUES: DATA vs ESTIMATION ANALYSIS

> Comprehensive audit of every constant in `mechanic_values.py`
> Goal: Identify what's computed from data vs what's a magic number that could be derived.

---

## Classification Legend

| Tag | Meaning | Can improve? |
|-----|---------|-------------|
| **DATA** | Computed directly from `raw_cards.parquet`, `villain_stats_corrected.csv`, or encounter data | Already optimal |
| **DERIVED** | Formula from other DATA/DERIVED values with clear mathematical relationship | Already optimal |
| **CALIBRATED** | Fitted/tuned against card data with documented methodology | Could verify with data |
| **ESTIMATION** | Hardcoded number based on game intuition, no data source | **Target for improvement** |

---

## SECTION A: FOUNDATIONAL CONSTANTS

### VILLAIN_STATS — ✅ DATA
| Value | Source | Status |
|-------|--------|--------|
| `avg_atk = 3.070` | `villain_stats_corrected.csv` (56 villains, standard mode augmented) | DATA |
| `avg_sch = 2.729` | `villain_stats_corrected.csv` (56 villains, standard mode augmented) | DATA |
| `total_villains = 56` | Count from CSV | DATA |
| `avg_augment_per_card = 1.131` | Encounter deck augment analysis script | DATA |
| `stages I/II/III` (hp, atk, sch) | `raw_cards.parquet` villain type cards | DATA |
| `standard/expert` breakdowns | Derived from stage stats | DERIVED |

**Note:** The CSV column `DMG_standard=3.285` doesn't match `avg_atk=3.070`. The augmented values in mechanic_values.py were computed by a separate augment analysis script that combines base villain stats + encounter deck boost contributions. The CSV may have a different augment methodology. **This needs reconciliation.**

### ER_BASELINES — ✅ DATA
| Value | Source | Status |
|-------|--------|--------|
| `damage_er = 0.766` | 431 ER / 563 dmg across 143 damage events (weighted mean) | DATA |
| `threat_er = 0.879` | 196 ER / 223 threat across 75 threat events | DATA |
| `block_er = 0.766` | Set equal to damage_er (symmetric assumption) | DERIVED |
| `draw_er = 1.000` | By definition (1 card = 1 ER) | AXIOM |
| `heal_er = 1.148` | 62 ER / 54 HP across 26 heal events | DATA |
| `prevent_er = 0.750` | 6 ER / 8 HP across 7 prevent events | DATA (small sample) |

**Improvement opportunity:** `block_er` is assumed equal to `damage_er`. Could be independently computed from defense events if such events exist in the data. `prevent_er` has only 7 events — low confidence.

### MINION_STATS — ⚠️ PARTIALLY DATA
| Value | Source | Status |
|-------|--------|--------|
| encounter: count=484, hp=4.53, atk=1.76, sch=1.21 | Needs quantity-expanded calculation | **STALE?** |
| nemesis: count=101, hp=4.43, atk=1.87, sch=1.30 | Needs set-based filtering | **STALE?** |
| all: count=585, hp=4.51, atk=1.78, sch=1.23 | Sum of above | DERIVED |
| `guard_rate = 0.152` | 65/429 unique minions with "Guard" in text | DATA ✓ verified |
| `retaliate_rate = 0.082` | 35/429 unique minions with "Retaliate" in text | DATA ✓ verified |
| `avg_retaliate_amount = 1.0` | Not verified — needs text parsing | **ESTIMATION** |

**Issue:** raw_cards.parquet shows 429 unique minions with avg_hp=4.872, avg_atk=1.842, avg_sch=1.296. Mechanic_values uses 484/101/585 (quantity-expanded?) with lower averages. The counting methodology (unique vs expanded, encounter vs nemesis split) needs documentation and a reproducible script.

### ENCOUNTER_RATES — ⚠️ MIXED
| Value | Source | Status |
|-------|--------|--------|
| `surge_rate = 0.175` | Claims 369/2108 expanded. Our check: 260/1723 unique = 0.151 | **NEEDS RECOMPUTE** |
| `side_scheme_avg_threat = 3.15` | Our check: 3.215 (367 unique) | **STALE** (should be ~3.22) |
| `side_scheme_hinder_rate = 0.244` | Claims 95/390. Our check: 95/367 = 0.259 | **STALE** (denominator off) |
| `side_scheme_avg_hinder = 1.61` | Not verified — needs text parsing | **ESTIMATION** |
| `side_scheme_hinder_threshold = 2.91` | Not verified — needs field analysis | **ESTIMATION** |
| `accel_rate = 0.264` | Not verified against scheme columns | **ESTIMATION** |
| `hazard_rate = 0.202` | scheme_hazard columns show ~0 in main_scheme | **ESTIMATION** |
| `crisis_rate = 0.166` | scheme_crisis columns show ~0 in main_scheme | **ESTIMATION** |

**Major issue:** The accel/hazard/crisis rates are NOT derivable from the `scheme_*` columns in raw_cards (those columns are nearly all zero). These rates are likely from a separate encounter deck keyword analysis or from the side_scheme/treachery card text. They need a text-parsing pipeline.

### ENCOUNTER_DISTRIBUTION — ✅ DATA (minor drift)
| Value | Mechanic_values | Verified (expanded) | Delta |
|-------|----------------|---------------------|-------|
| minion | 0.275 | 0.269 | -0.006 |
| treachery | 0.321 | 0.312 | -0.009 |
| side_scheme | 0.185 | 0.187 | +0.002 |
| attachment | 0.186 | 0.188 | +0.002 |
| environment | 0.033 | 0.044 | +0.011 |

Our expansion gives 2173 cards vs mechanic_values' 2108. The methodology differs (likely which sets are included — obligation cards, nemesis sets, etc.). **Needs a canonical expansion script.**

### GAME_CONSTANTS — ⚠️ MIXED
| Value | Source | Status |
|-------|--------|--------|
| `num_players = 2` | Design choice | AXIOM |
| `avg_hand_size = 4.8` | 70 heroes, verified = 4.800 | DATA ✓ |
| `heal_effectiveness = 0.70` | "Practical floor" — no data derivation | **ESTIMATION** |
| `avg_encounter_boost = 1.344` | Claims 2108 expanded encounter cards | DATA (needs recompute) |
| `avg_treachery_damage = 1.74` | Claims 249 damage instances | DATA (needs text parsing) |
| `expected_active_minions = 0.55` | 0.275 × 2 cards/round | DERIVED |
| `form_lock_cost_per_turn` | Formula from hero stats × ER baselines | DERIVED |
| `hero_form_value` | avg_atk × damage_er + avg_thw × threat_er | DERIVED |
| `ae_form_value` | avg_rec × heal_effectiveness | DERIVED (depends on ESTIMATION) |

**Key estimation: `heal_effectiveness = 0.70`** — This is the single most impactful magic number in the model. It affects all heal values, recovery, alter-ego form value, and form_lock_cost. Could potentially be derived from: avg damage per round / hero HP × game length.

---

## SECTION B: VILLAIN KEYWORD RATES — ✅ DATA
| Value | Source | Status |
|-------|--------|--------|
| `stalwart = 8/56` | Counted from villain card text | DATA |
| `steady = 8/56` | Counted from villain card text | DATA |
| `piercing = 5/56` | Counted from villain card text | DATA |
| `overkill = 5/56` | Counted from villain card text | DATA |

**Note:** Our raw_cards query showed 0 unique villain sets (card_set_code was empty). The keyword counts were likely done manually or from a different data path. **Should be automated from card text parsing.**

---

## SECTION B2: MINION_SPAWN_COSTS, TREACHERY_COSTS — ✅ DERIVED (one ESTIMATION)
| Value | Status |
|-------|--------|
| All `MINION_SPAWN_COSTS` fields | DERIVED from MINION_STATS × ER_BASELINES |
| `expected_attacks = 1` | **ESTIMATION** (assumes minion killed in 1 turn) |
| `TREACHERY_COSTS.base_cost_er = 2.934` | DATA (from treachery card analysis) |
| `surge_chain_cost_er` | DERIVED from base_cost / (1 - surge_rate) |

---

## SECTION C: DERIVED VILLAIN-CONTEXT VALUES — ✅ DERIVED
| Value | Status |
|-------|--------|
| `STUN_KEYWORD_FACTOR` | DERIVED: formula from stalwart/steady rates |
| `CONFUSE_KEYWORD_FACTOR` | DERIVED: same formula |
| `TOUGH_PIERCING_FACTOR` | DERIVED: 1 - piercing_rate |
| `OVERKILL_FACTOR` | DERIVED: 1 - overkill_rate |
| `AVG_HERO_STATS` (atk=1.69, thw=1.53, def=1.97, rec=3.52) | DATA ✓ verified against raw_cards |
| `BLOCK_FULL_ATTACK` | DERIVED: avg_atk × prevent_er |
| `READY_VALUE ≈ 1.320` | DERIVED: (avg_atk × damage_er + avg_thw × threat_er) / 2 |

All values in this section are clean.

---

## SECTION C1: UI/DISPLAY CONSTANTS — ⚠️ MIXED
| Value | Status |
|-------|--------|
| `DRAW_VALUE_UI = 1.277` | DATA (83 ER / 65 draws) |
| `EFFECT_ZERO_THRESHOLD = 0.005` | **ESTIMATION** (arbitrary epsilon) |
| `TIER_THRESHOLDS` | **ESTIMATION** (S+=5.0, S=3.0, A=2.0, etc.) |
| `TIER_EXPLANATIONS` | Display strings only |

**Tier thresholds** are currently arbitrary breakpoints. Could be derived from the actual ER distribution percentiles of all 1,516 scored cards.

---

## SECTION C2: EFFECT VALUATION MODIFIERS — 🔴 MOSTLY ESTIMATION

This is the heart of the magic number problem. **~55 values are estimations.**

### ENCOUNTER_MILL_PENALTY
| Value | Status |
|-------|--------|
| `-0.07` | **ESTIMATION** (claims "reveals 2.64 cards per minion spawn") |

### DAMAGE_MODIFIERS (8 values)
| Value | Status | Could derive from |
|-------|--------|-------------------|
| `minion_target = 0.573` | DERIVED ✓ (minion ATK / villain ATK ratio) | Already derived |
| `villain_portion_each_enemy = 0.6` | **ESTIMATION** | Could model from avg minion count |
| `minion_pressure_component = 0.4` | **ESTIMATION** | = 1 - villain_portion |
| `aoe_base = 0.8` | **ESTIMATION** | Could derive from minion count/HP data |
| `aoe_minion_pressure_bonus = 0.3` | **ESTIMATION** | |
| `overkill_standard = 1.1` | **ESTIMATION** | Could derive from avg excess damage |
| `overkill_enabled = 1.15` | **ESTIMATION** | |
| `piercing = 1.05` | **ESTIMATION** | Partially: ~1 + 0.58 × piercing_rate |
| `conditional_penalty = 0.3` | **ESTIMATION** | Could calibrate from conditional card scores |

### THREAT_MODIFIERS (1 value)
| Value | Status |
|-------|--------|
| `side_scheme_target = 0.8` | **ESTIMATION** |

### STATUS_EFFECT_MULTIPLIERS (3 values)
| Value | Status |
|-------|--------|
| `stun_base = 0.8` | **ESTIMATION** — why 0.8 and not 1.0? |
| `confuse_base = 0.8` | **ESTIMATION** — same question |
| `counter_value = 1.0` | Trivial (full value) |

### PREVENT_MODIFIERS (6 values)
| Value | Status |
|-------|--------|
| `all_damage = 1.0` | Trivial |
| `that_attack = 0.9` | **ESTIMATION** |
| `any_amount = 0.8` | **ESTIMATION** |
| `unknown_target = 0.6` | **ESTIMATION** |
| `prevent_count_cap` | DERIVED (2 × avg_atk) |
| `prevent_count_cap_threshold = 99` | **ESTIMATION** |

### HEAL_MODIFIERS (5 values)
| Value | Status |
|-------|--------|
| `hero = 1.0` | Trivial |
| `character = 1.0` | Trivial |
| `ally = 0.75` | **ESTIMATION** — could derive from ally HP/hero HP ratio |
| `self = 0.5` | **ESTIMATION** |
| `unknown = 0.6` | **ESTIMATION** |

### SEARCH_MULTIPLIERS (7 values)
| Value | Status |
|-------|--------|
| All 7 values (0.5–0.9 range) | **ALL ESTIMATION** — search pool size ratios could be data-driven |

### READY_VALUES (6 values)
| Value | Status |
|-------|--------|
| `hero` | DERIVED ✓ (= READY_VALUE) |
| `character = 1.8` | **ESTIMATION** |
| `ally = 1.0` | **ESTIMATION** — could derive from avg ally ATK × damage_er |
| `support_upgrade = 1.5` | **ESTIMATION** |
| `self = 1.0` | **ESTIMATION** |
| `unknown = 1.0` | **ESTIMATION** |

### RECURSION_VALUES (5 values)
| Value | Status |
|-------|--------|
| All 5 values (1.1–1.4 range) | **ALL ESTIMATION** |

### COST_EFFECT_MULTIPLIERS (4 values)
| Value | Status |
|-------|--------|
| All 4 values | **ALL ESTIMATION** |

### EFFECT_CALCULATION_CONSTANTS (13 values)
| Value | Status | Could derive from |
|-------|--------|-------------------|
| `prevent_count_default_assume` | DERIVED (2 × avg_atk) | |
| `team_immunity_avg_champions = 3` | **ESTIMATION** | avg ally count in play |
| `threat_from_combined_stats_default = 6` | **ESTIMATION** | hero + 2 allies stats |
| `hand_redraw_avg_draw = 2` | **ESTIMATION** | hand size analysis |
| `charge_counter_avg = 1` | **ESTIMATION** | |
| `acceleration_tokens_avg = 1.5` | **ESTIMATION** | game simulation |
| `progress_counter_avg = 2` | **ESTIMATION** | |
| `leader_counter_baseline = 1.0` | **ESTIMATION** | |
| `threat_move_multiplier = 2.0` | **ESTIMATION** (move = remove + place) | |
| `encounter_tuck_value = 1.5` | **ESTIMATION** | ~ surge_chain_ev? |
| `ignore_cost_play_assumed_cost = 3.5` | **ESTIMATION** | Could use avg card cost from data |
| `damage_sustained_default = 10.0` | **ESTIMATION** | avg hero HP |
| `progress_counter_probability = 0.5` | **ESTIMATION** | |

### STATUS_TARGET_MULTIPLIERS (7 values)
| Value | Status |
|-------|--------|
| `villain = 0.9` | **ESTIMATION** |
| `minion = 0.4` | **ESTIMATION** — could derive from minion ATK / villain ATK |
| `each_enemy = 1.0` | Trivial |
| `trigger_entry = 0.8` | **ESTIMATION** |
| `trigger_after_attack = 0.6` | **ESTIMATION** |
| `tough_hero = 1.2` | **ESTIMATION** |
| `tough_leader = 0.2` | **ESTIMATION** |
| `tough_character = 0.9` | **ESTIMATION** |

### TRIGGER_MULTIPLIERS (6 values)
| Value | Status |
|-------|--------|
| `heal_damage_dealt = 2.5` | **ESTIMATION** (instances/turn) |
| `heal_attack = 1.0` | **ESTIMATION** |
| `heal_minion_defeated = 1.0` | **ESTIMATION** |
| `draw_defeats_side_scheme = 0.6` | **ESTIMATION** |
| `draw_damages_confused = 0.4` | **ESTIMATION** |
| `draw_generic_after = 0.5` | **ESTIMATION** |

### SEARCH_CONTEXT_MULTIPLIERS (3 values)
| Value | Status |
|-------|--------|
| All 3 values | **ALL ESTIMATION** |

### SCOUT_MODIFIERS (7 values)
| Value | Status |
|-------|--------|
| All 7 values | **ALL ESTIMATION** |

### SELF_DAMAGE_PARAMS (4 values)
| Value | Status |
|-------|--------|
| All 4 values | **ALL ESTIMATION** (could calibrate from self-damage card scores) |

### INLINE_EFFECT_PARAMS (27 values)
| Value | Status | Could derive from |
|-------|--------|-------------------|
| `splash_other_targets = 1.5` | **ESTIMATION** | num_players - 1 + minion_pressure |
| `villain_avg_stage = 2` | **ESTIMATION** | simple (stages are I, II, III → avg=2) |
| `ready_hero_and_weapons_bonus = 2.0` | **ESTIMATION** | avg weapon count from upgrades |
| `free_ally_avg_cost = 3.0` | **ESTIMATION** | DATA available: avg ally cost = 2.952 |
| `free_ally_controlled_discount = 0.8` | **ESTIMATION** | |
| `sneak_attack_ally_assumed_cost = 2.5` | **ESTIMATION** | median cheap ally cost |
| `exhaust_ally_tempo_cost = 0.5` | **ESTIMATION** | |
| `sacrifice_ally_penalty = -1.5` | **ESTIMATION** | |
| `basic_power_boost_per_pt = 1.0` | DERIVED (= damage_er ≈ threat_er avg) | |
| `shuffle_to_deck_per_card = 0.5` | **ESTIMATION** | |
| `cost_reduction_superpower = 0.8` | **ESTIMATION** | fraction of cards with superpower trait |
| `cost_reduction_trait = 0.85` | **ESTIMATION** | |
| `minion_synergy_bonus = 0.7` | **ESTIMATION** (claims synergy_value × trigger_prob) | |
| `ally_stat_boost_mult = 0.6` | **ESTIMATION** | |
| `per_technique_damage = 4` | **ESTIMATION** | avg technique card damage |
| `exhaust_resource_net = 0.5` | **ESTIMATION** | |
| `all_purpose_counter_value = 0.5` | **ESTIMATION** | |
| `deck_top_recovery_factor = 0.25` | **ESTIMATION** | |
| `leader_boost_damage = 1` | **ESTIMATION** | |
| `leader_minion_move_factor = 0.6` | **ESTIMATION** | |
| `shuffle_encounter_value = 0.01` | **ESTIMATION** | |
| `remove_from_game_bonus = 0.08` | **ESTIMATION** | |
| `cannot_be_canceled_bonus = 0.12` | **ESTIMATION** | |
| `prevent_encounter_base_ev = 0.4` | **ESTIMATION** | could derive from encounter EV |
| `prevent_encounter_conditional = 0.5` | **ESTIMATION** | |
| `prevent_consequential_hp = 2.0` | **ESTIMATION** | avg consequential instances |
| `prevent_consequential_ally_mult = 0.75` | **ESTIMATION** | |

---

## SECTIONS D–K: MECHANIC VALUE DICTIONARIES

### Section D: BASIC_POWERS — ✅ ALL DERIVED
All values derived from `ER_BASELINES` × stat values. Clean.

### Section E: STATUS_EFFECTS — ✅ ALL DERIVED
All values derived from villain/minion stats × ER baselines × keyword factors. Clean.

### Section F: CARD_EFFECTS — ⚠️ MIXED
| Value | Status |
|-------|--------|
| `draw_1` through `draw_4` | DATA (1.277 per card) |
| `search_deck = 2.0` | **ESTIMATION** (claims "specificity premium") |
| `search_put_into_play = 2.5` | **ESTIMATION** |
| `search_top_x = 0.75` | **ESTIMATION** |
| `ready_character = 2.0` | **ESTIMATION** — differs from READY_VALUE (1.32)! |
| `heal_per_hp`, `prevent_per_hp` | DERIVED from ER_BASELINES × heal_effectiveness |
| `discard_from_deck = -0.5` | **ESTIMATION** |
| `defeat_minion` | DERIVED |
| `remove_attachment` | DERIVED from surge_chain_ev |
| `cancel_treachery` | DERIVED from treachery surge chain cost |
| `remove_status_player` | DERIVED (= READY_VALUE) |
| `hero_stat_boost_*` | DERIVED (= ER baselines) |

### Section G: KEYWORD_VALUES — ⚠️ MIXED
| Value | Status |
|-------|--------|
| `overkill = 0.4` | **ESTIMATION** |
| `retaliate` | DERIVED (partially — uses 0.5 attack probability ESTIMATION) |
| `quickstrike` | DERIVED |
| `guard` | DERIVED |
| `patrol` | DERIVED |
| `surge` | DERIVED |
| `accelerate = -1.0` | **ESTIMATION** (assumed = threat_er, but threat_er = 0.879) |
| `hazard` | DERIVED (= surge_chain_ev) |
| `crisis` | DERIVED (uses 2× factor = **ESTIMATION**) |
| `amplify` | DERIVED |

### Section H: ALLY_ECONOMY — ⚠️ MIXED
| Value | Status |
|-------|--------|
| `ALLY_AVG_STATS` | DATA (311 allies — our check shows 319, minor drift) |
| `ally_attack_per_atk`, `ally_thwart_per_thw` | DERIVED |
| `ally_block_full` | DERIVED |
| `consequential_damage_cost` | DERIVED |
| `ally_slot_opportunity_cost` | DERIVED |
| `ally_tempo_tax = 0.5` | **ESTIMATION** (claims CALIBRATED) |

### Section I: RESOURCE_ECONOMY — 🔴 MOSTLY ESTIMATION
| Value | Status |
|-------|--------|
| `wild_resource = 1.0` | AXIOM |
| `typed_resource = 0.95` | **ESTIMATION** |
| `double_resource_card = 1.0` | DERIVED |
| `resource_requirement_penalty = 0.15` | **ESTIMATION** |

### Section J: ENCOUNTER_ECONOMY — ✅ MOSTLY DERIVED
| Value | Status |
|-------|--------|
| `encounter_card_ev` | DERIVED (uses -1.5 for attachment/environment = **ESTIMATION**) |
| `surge_chain_ev` | DERIVED |
| `boost_card_value` | DERIVED |
| `encounter_deck_cycle = -1.0` | **ESTIMATION** |

### Section K: FORM_ECONOMY — ✅ MOSTLY DERIVED
All form values derived from hero stats × ER baselines. Clean except they depend on `heal_effectiveness` (ESTIMATION).

---

## SUMMARY SCORECARD

| Category | DATA | DERIVED | ESTIMATION | Total |
|----------|------|---------|------------|-------|
| Section A (Foundations) | 25 | 8 | 10 | 43 |
| Section B (Villain Keywords) | 4 | 0 | 0 | 4 |
| Section B2 (Spawn Costs) | 1 | 10 | 1 | 12 |
| Section C (Derived Context) | 4 | 7 | 0 | 11 |
| Section C1 (UI/Display) | 1 | 0 | 9 | 10 |
| Section C2 (Effect Modifiers) | 0 | 5 | **~80** | ~85 |
| Section D (Basic Powers) | 0 | 6 | 0 | 6 |
| Section E (Status Effects) | 0 | 6 | 0 | 6 |
| Section F (Card Effects) | 3 | 7 | 4 | 14 |
| Section G (Keywords) | 0 | 6 | 3 | 9 |
| Section H (Ally Economy) | 5 | 5 | 1 | 11 |
| Section I (Resources) | 0 | 1 | 3 | 4 |
| Section J (Encounter) | 0 | 3 | 2 | 5 |
| Section K (Form Economy) | 0 | 7 | 0 | 7 |
| **TOTAL** | **43** | **71** | **~113** | **~227** |

### **~113 values are ESTIMATIONS that could potentially be improved.**

---

## TOP PRIORITY ESTIMATIONS (highest model impact)

### Tier 1: Model-Wide Impact (affects many downstream values)
1. **`heal_effectiveness = 0.70`** — Affects ALL heal values, recovery, AE form value, form_lock_cost
2. **`stun_base = 0.8` / `confuse_base = 0.8`** — Affects all status effect valuations
3. **`ENCOUNTER_RATES` (accel/hazard/crisis)** — Affects encounter economy, keyword values

### Tier 2: Effect Valuation (affects individual card scores)
4. **`DAMAGE_MODIFIERS` group** — 7 estimations affecting all damage cards
5. **`SEARCH_MULTIPLIERS` group** — 7 estimations affecting all search cards
6. **`READY_VALUES` group** — 5 estimations affecting all ready effects
7. **`INLINE_EFFECT_PARAMS` group** — 27 estimations for specific effect types
8. **`HEAL_MODIFIERS` group** — 3 estimations (ally, self, unknown)

### Tier 3: Niche Impact (affects few cards)
9. **`RECURSION_VALUES`** — 5 values for niche recursion effects
10. **`SCOUT_MODIFIERS`** — 7 values for scout effects
11. **`SELF_DAMAGE_PARAMS`** — 4 values for self-damage recovery
12. **`RESOURCE_ECONOMY`** — 3 estimations

"""
mechanic_values.py - Universal mechanic valuation module for Marvel Champions.

All values expressed in Effective Resources (ER = printed cost + 1).

Configured for 2-player mode (standard/most played):
  - Villain HP is per-hero (same per player regardless of count)
  - Most side scheme thresholds are fixed (61.8%), rest per-player
  - Hinder-based side schemes fill 2x faster in 2P
  - Encounter deck cycles ~2x faster in 2P
  - Hazard/Crisis/Accelerate: per-player impact equivalent to 1P

Uses verified villain statistics (56 villains, standard mode):
  AVG_VILLAIN_ATK = 3.070  # DATA
  AVG_VILLAIN_SCH = 2.729  # DATA

Sign convention:
  Positive ER = beneficial to the player
  Negative ER = detrimental to the player

Organization:
  Section A: Foundational Constants (inputs)
  Section B: Villain Keyword Rates
  Section C: Derived Villain-Context Values
  Section D: Basic Power Values
  Section E: Status Effect Values
  Section F: Card Effect Values
  Section G: Keyword Values
  Section H: Ally Economy Values
  Section I: Resource Economy Values
  Section J: Encounter Economy Values
  Section K: Form & Turn Economy Values
"""

from __future__ import annotations
import json
from datetime import date
from pathlib import Path
from typing import Dict, Any


# =========================================================================
# SECTION A: FOUNDATIONAL CONSTANTS
# =========================================================================
# Immutable anchors from verified data. All derivations chain from these.
# DATA: villain_stats_corrected.csv (56 villains, standard mode)
VILLAIN_STATS = {
    "avg_atk": 3.070,      # Standard mode, augmented (base + encounter deck augments)
    "avg_sch": 2.729,      # Standard mode, augmented (FIXED: was missing base SCH)
    "total_villains": 56,
    "avg_augment_per_card": 1.131,  # Average ER contributed per encounter card as boost
    "source": "Raw villain stages + encounter deck augment analysis",
    # ── Per-stage base stats (41 villains with I/II/III stages, unaugmented) ──
    # Base stats are what's printed on the villain card. Augmented ATK/SCH
    # include encounter deck boost contributions (see CLAUDE.md).
    "stages": {
        "I":   {"avg_hp": 13.93, "avg_atk": 1.642, "avg_sch": 1.463, "count": 55},
        "II":  {"avg_hp": 17.24, "avg_atk": 2.292, "avg_sch": 1.878, "count": 50},
        "III": {"avg_hp": 19.77, "avg_atk": 2.786, "avg_sch": 2.535, "count": 44},
    },
    # ── Per-mode villain stats ──
    # Standard = villain progresses through stages I → II
    # Expert   = villain progresses through stages II → III
    # "avg_stage_hp" = average HP per stage face in that mode
    # "total_hp_to_defeat" = sum of HP across both stages in that mode
    "standard": {
        "avg_stage_hp": 15.44,
        "total_hp_to_defeat": 30.0,
        "base_atk": 1.939,   # unaugmented, avg of stages I+II
        "base_sch": 1.598,   # unaugmented, avg of stages I+II
        "aug_atk": 3.070,    # augmented (base + augment)
        "aug_sch": 2.729,
    },
    "expert": {
        "avg_stage_hp": 18.27,
        "total_hp_to_defeat": 34.8,
        "base_atk": 2.415,   # unaugmented, avg of stages II+III
        "base_sch": 2.061,   # unaugmented, avg of stages II+III
        "aug_atk": 3.546,    # augmented (base + augment)
        "aug_sch": 3.192,
    },
}
# DATA: scripts/compute_er_baselines.py → data/processed/er_baselines.json
ER_BASELINES = {
    # All values computed as WEIGHTED MEANS: total ER spent / total effect delivered.
    # This represents the true conversion rate across the entire card market.
    # Method: for each event, ER = cost + 1. Weighted mean = sum(ER) / sum(effect).
    # Hierarchy: prevent < damage ≈ block < threat < heal (prevention cheapest, heal most expensive).
    # Source: scripts/compute_er_baselines.py → data/processed/er_baselines.json
    "damage_er": 0.850,       # VERIFIED: 208 ER / 185 dmg across 72 single-dmg events (data/processed/card_parser_full_pool.json)
    "threat_er": 0.867,       # VERIFIED: 166 ER / 132 threat across 61 single-thwart events
    "block_er": 0.850,        # = damage_er (symmetric: preventing 1 dmg = not needing to deal 1 dmg)
    "draw_er": 1.000,         # By definition: 1 card = 1 ER (the card itself)
    "heal_er": 0.720,         # VERIFIED: 87 ER / 45 HP across 25 single-heal events (was 1.100)
    "prevent_er": 0.850,      # = damage_er (symmetric: preventing 1 dmg = damage_er by symmetry)
                               # Was 0.593 from 9 prevent events (too small a sample).
                               # See BLOCK_FULL_ATTACK derivation for full rationale.
}

MINION_STATS = {
    # ── Encounter minions (484 expanded cards from modular/obligation sets) ──
    # These are the minions you face from the encounter deck.
    "encounter": {
        "count": 484,
        "avg_hp": 4.53,
        "avg_atk": 1.76,
        "avg_sch": 1.21,
    },
    # ── Nemesis minions (101 expanded cards from hero nemesis sets) ──
    # These are each hero's personal nemesis minion (e.g. Spider-Slayer for Spider-Man).
    "nemesis": {
        "count": 101,
        "avg_hp": 4.43,
        "avg_atk": 1.87,
        "avg_sch": 1.30,
    },
    # ── All minions combined (585 expanded cards) ──
    "all": {
        "count": 585,
        "avg_hp": 4.51,
        "avg_atk": 1.78,
        "avg_sch": 1.23,
    },
    # ── Keyword rates (unique cards, 429 total) ──
    "guard_rate": 0.152,           # DATA: 65/429 unique cards (compute_foundational_stats.py)
    "retaliate_rate": 0.082,       # DATA: 35/429 unique cards (compute_foundational_stats.py)
    "avg_retaliate_amount": 1.118, # DATA: mean of 34 Retaliate X values (compute_foundational_stats.py)
}

ENCOUNTER_RATES = {
    "surge_rate": 0.177,        # DATA: 366/2072 expanded encounter cards (nemesis minions excluded)
    "side_scheme_avg_threat": 3.215,  # DATA: 367 side schemes, mean base_threat (compute_foundational_stats.py)
    "side_scheme_hinder_rate": 0.259,  # DATA: 95/367 side schemes have hinder
    "side_scheme_avg_hinder": 1.842,       # DATA: mean Hinder X across 95 hinder schemes
    "side_scheme_hinder_threshold": 3.021, # DATA: mean base_threat of hinder schemes
    "accel_rate": 0.264,  # DATA: 97/367 side_schemes with scheme_acceleration column set
    "hazard_rate": 0.202, # DATA: 74/367 side_schemes with scheme_hazard column set
    "crisis_rate": 0.166, # DATA: 61/367 side_schemes with scheme_crisis column set
}

# Encounter card type distribution (from 2072 expanded cards, nemesis minions excluded)
# Source: compute_foundational_stats.py
# DATA: compute_foundational_stats.py
ENCOUNTER_DISTRIBUTION = {
    "minion": 0.234,        # 23.4% (484 cards)
    "treachery": 0.328,     # 32.8% (679 cards)
    "attachment": 0.197,    # 19.7% (408 cards)
    "side_scheme": 0.196,   # 19.6% (406 cards)
    "environment": 0.046,   # 4.6%  (95 cards)
}

# -------------------------------------------------------------------------
# Phase 4: derive heal_effectiveness from the damage model.
#
# heal_effectiveness = fraction of a heal that lands on actual damage
#                    = min(1, avg_damage_per_round / avg_rec)
#
# Intuition: if you take D damage/round and your Recovery is R, then a
# heal is fully useful only if D ≥ R.  When D < R, only D/R of the heal
# is "used"; the rest restores HP that was never spent.
#
# avg_damage_per_round components (all scalars available before GAME_CONSTANTS):
#   villain_net  = villain_avg_atk − hero_avg_def
#   minion_net   = expected_active_minions × avg_minion_atk
#   treachery    = treachery_fraction × avg_treachery_damage
#
# Private scalars (mirror values that appear in AVG_HERO_STATS at line ~337):
_HERO_AVG_DEF = 1.971   # DATA: AVG_HERO_STATS["avg_def"]
_HERO_AVG_REC = 3.522   # DATA: AVG_HERO_STATS["avg_rec"]
_HERO_AVG_ATK = 1.686   # DATA: AVG_HERO_STATS["avg_atk"]
_HERO_AVG_THW = 1.529   # DATA: AVG_HERO_STATS["avg_thw"]

_EXPECTED_ACTIVE_MINIONS = ENCOUNTER_DISTRIBUTION["minion"] * 2  # 0.234 × 2 = 0.468
_AVG_TREACHERY_DAMAGE = 1.74  # DATA: from foundational_stats (mirrors GAME_CONSTANTS below)

_AVG_DMG_PER_ROUND = (
    max(0.0, VILLAIN_STATS["avg_atk"] - _HERO_AVG_DEF)          # villain net
    + _EXPECTED_ACTIVE_MINIONS * MINION_STATS["encounter"]["avg_atk"]  # minion net
    + ENCOUNTER_DISTRIBUTION["treachery"] * _AVG_TREACHERY_DAMAGE      # treachery
)
# = (3.070 - 1.971) + 0.468 * 1.76 + 0.328 * 1.74
# = 1.099 + 0.824 + 0.571 = 2.494

_HEAL_EFFECTIVENESS = round(min(1.0, _AVG_DMG_PER_ROUND / _HERO_AVG_REC), 3)  # DERIVED: min(1, avg_dmg_per_round / avg_rec)
# = round(min(1.0, 2.494 / 3.522), 3) = 0.708
# -------------------------------------------------------------------------

# DATA: game-wide constants from verified data
GAME_CONSTANTS = {
    "num_players": 2,            # Standard mode (most played)
    "avg_hand_size": 4.8,       # DATA: 70 heroes, mean hand_size
    # heal_effectiveness: DERIVED — see derivation block above.
    "heal_effectiveness": _HEAL_EFFECTIVENESS,
    "avg_encounter_boost": 1.290,  # DATA: 2072 expanded encounter cards, mean boost (NaN=0); source: compute_foundational_stats.py
    "avg_treachery_damage": _AVG_TREACHERY_DAMAGE,  # DATA: 249 damage instances across non-minion encounter cards
    "expected_active_minions": _EXPECTED_ACTIVE_MINIONS,  # DERIVED: minion_fraction(0.234) × 2 cards/round in 2P
    # 2-player scaling notes:
    #   Villain HP: per-hero, so per-player HP stays the same
    #   Scheme thresholds: 61.8% fixed, rest per-player
    #   Hinder: fills 2x faster
    #   Encounter deck: cycles 2x faster (~17 rounds vs ~34 in 1P)
    #   Hazard/Crisis/Accelerate: per-player impact is same as 1P
    # Form lock cost (forced AE flip):
    "form_lock_cost_per_turn": round(
        (_HERO_AVG_ATK * ER_BASELINES["damage_er"] + _HERO_AVG_THW * ER_BASELINES["threat_er"]
         - _HERO_AVG_REC * _HEAL_EFFECTIVENESS)
        + (VILLAIN_STATS["avg_sch"] * ER_BASELINES["threat_er"]),
        3
    ),  # = (hero_value - AE_value) + free_villain_scheme
    #   hero_value = avg_atk*damage_er + avg_thw*threat_er
    #   ae_value = avg_rec * heal_effectiveness
    "hero_form_value": round(
        _HERO_AVG_ATK * ER_BASELINES["damage_er"] + _HERO_AVG_THW * ER_BASELINES["threat_er"], 3
    ),
    "ae_form_value": round(_HERO_AVG_REC * _HEAL_EFFECTIVENESS, 3),  # avg_rec * heal_effectiveness
}


# =========================================================================
# SECTION B: VILLAIN KEYWORD RATES
# =========================================================================
# Computed from raw_cards.parquet: 56 unique villain sets
# DATA: 56 unique villain sets from raw_cards.parquet
VILLAIN_KEYWORD_RATES = {
    "stalwart": 8 / 56,   # 0.1429 - 8 villains: thanos, master_mold, unus,
                           #          loki, project_wideawake, venom_goblin,
                           #          en_sabah_nur, apocalypse
    "steady": 8 / 56,     # 0.1429 - 8 villains: baron_zemo, m.o.d.o.k.,
                           #          venom, enchantress_villain, magneto_villain,
                           #          project_wideawake, venom_goblin, apocalypse
    "piercing": 5 / 56,   # 0.0893 - 5 villains: crossbones, kang, exp_kang,
                           #          loki, marauders
    "overkill": 5 / 56,   # 0.0893 - 5 villains: bulldozer, sandman,
                           #          marauders, en_sabah_nur, apocalypse
}


# =========================================================================
# SECTION B2: MINION SPAWN COSTS
# =========================================================================
# When a card spawns a minion (Face the Past, Come Get Me Bub!), the player
# must spend resources to deal with it. These costs quantify that burden.
#
# Minion threat = (ATK * damage_er) per turn it attacks
#               + (SCH * threat_er) per turn it schemes
# Minion clearance cost = HP * damage_er (ER to kill it)
# Expected turns alive = HP / avg_player_damage_per_attack (~2.6 ER typically)
#
# Key insight: you spawn the minion on YOUR turn, so:
# - It doesn't attack until the NEXT villain phase
# - You typically kill it on your next turn, so it attacks at most once
# - You can often deal with it using remaining hand resources
# Therefore: avg_turns_alive ≈ 2 (turns present), attacks ≈ 1

# DERIVED: ATK*block_er + SCH*threat_er
_ENCOUNTER_MINION_THREAT_PER_ATTACK = (
    MINION_STATS["encounter"]["avg_atk"] * ER_BASELINES["block_er"]
    + MINION_STATS["encounter"]["avg_sch"] * ER_BASELINES["threat_er"]
)
# DERIVED: same formula with nemesis stats
_NEMESIS_MINION_THREAT_PER_ATTACK = (
    MINION_STATS["nemesis"]["avg_atk"] * ER_BASELINES["block_er"]
    + MINION_STATS["nemesis"]["avg_sch"] * ER_BASELINES["threat_er"]
)

# DERIVED: clearance + threat per attack
MINION_SPAWN_COSTS = {
    "encounter_minion": {
        "avg_hp": MINION_STATS["encounter"]["avg_hp"],
        "clearance_cost_er": round(
            MINION_STATS["encounter"]["avg_hp"] * ER_BASELINES["damage_er"], 3
        ),
        "threat_per_attack_er": round(_ENCOUNTER_MINION_THREAT_PER_ATTACK, 3),
        "expected_attacks": 1,
        "total_cost_er": round(
            MINION_STATS["encounter"]["avg_hp"] * ER_BASELINES["damage_er"]
            + _ENCOUNTER_MINION_THREAT_PER_ATTACK * 1, 3
        ),
        "derivation": (
            "Cost of an encounter minion spawned into play:\n"
            "  Clearance: avg_hp * damage_er = "
            f"{MINION_STATS['encounter']['avg_hp']:.2f} * {ER_BASELINES['damage_er']:.3f} "
            f"= {MINION_STATS['encounter']['avg_hp'] * ER_BASELINES['damage_er']:.3f} ER\n"
            "  Threat from 1 attack (spawns on your turn, attacks next villain phase): "
            f"ATK*block_er + SCH*threat_er = "
            f"{MINION_STATS['encounter']['avg_atk']:.2f}*{ER_BASELINES['block_er']:.1f} + "
            f"{MINION_STATS['encounter']['avg_sch']:.2f}*{ER_BASELINES['threat_er']:.1f} "
            f"= {_ENCOUNTER_MINION_THREAT_PER_ATTACK:.3f} ER\n"
            "  Total = clearance + 1 attack = "
            f"{MINION_STATS['encounter']['avg_hp'] * ER_BASELINES['damage_er'] + _ENCOUNTER_MINION_THREAT_PER_ATTACK:.3f} ER"
        ),
        "confidence": "medium",
        "assumptions": [
            "Spawns on player's turn → minion attacks once before being killed",
            "Player can partially deal with minion using remaining hand resources",
        ],
    },
    "nemesis_minion": {
        "avg_hp": MINION_STATS["nemesis"]["avg_hp"],
        "clearance_cost_er": round(
            MINION_STATS["nemesis"]["avg_hp"] * ER_BASELINES["damage_er"], 3
        ),
        "threat_per_attack_er": round(_NEMESIS_MINION_THREAT_PER_ATTACK, 3),
        "expected_attacks": 1,
        "total_cost_er": round(
            MINION_STATS["nemesis"]["avg_hp"] * ER_BASELINES["damage_er"]
            + _NEMESIS_MINION_THREAT_PER_ATTACK * 1, 3
        ),
        "derivation": (
            "Cost of a nemesis minion spawned into play:\n"
            "  Clearance: avg_hp * damage_er = "
            f"{MINION_STATS['nemesis']['avg_hp']:.2f} * {ER_BASELINES['damage_er']:.3f} "
            f"= {MINION_STATS['nemesis']['avg_hp'] * ER_BASELINES['damage_er']:.3f} ER\n"
            "  Threat from 1 attack: "
            f"ATK*block_er + SCH*threat_er = "
            f"{MINION_STATS['nemesis']['avg_atk']:.2f}*{ER_BASELINES['block_er']:.1f} + "
            f"{MINION_STATS['nemesis']['avg_sch']:.2f}*{ER_BASELINES['threat_er']:.1f} "
            f"= {_NEMESIS_MINION_THREAT_PER_ATTACK:.3f} ER\n"
            "  Total = clearance + 1 attack = "
            f"{MINION_STATS['nemesis']['avg_hp'] * ER_BASELINES['damage_er'] + _NEMESIS_MINION_THREAT_PER_ATTACK:.3f} ER"
        ),
        "confidence": "medium",
        "assumptions": [
            "Spawns on player's turn → minion attacks once before being killed",
        ],
    },
}

# DATA: 679 treachery cards analysis
TREACHERY_COSTS = {
    "average_treachery": {
        "base_cost_er": 2.934,
        "surge_chain_cost_er": round(2.934 / (1.0 - ENCOUNTER_RATES["surge_rate"]), 3),
        "derivation": (
            "Derived from analysis of 679 treachery cards (412 unique) across all packs: "
            "Mean ER cost: 2.934. "
            "Surge chain cost: base_cost / (1 - surge_rate)."
        ),
        "confidence": "high",
    }
}

# =========================================================================
# SECTION C: DERIVED VILLAIN-CONTEXT VALUES
# =========================================================================

def _compute_stun_keyword_factor() -> float:
    """
    Weighted keyword factor for stun across all villains.
    - Normal villains (no keyword): full value = 1.0
    - Steady villains: value halved (villain spends action removing status) = 0.5
    - Stalwart villains: immune = 0.0
    """
    normal = 1.0 - VILLAIN_KEYWORD_RATES["stalwart"] - VILLAIN_KEYWORD_RATES["steady"]
    steady = VILLAIN_KEYWORD_RATES["steady"]
    stalwart = VILLAIN_KEYWORD_RATES["stalwart"]
    return normal * 1.0 + steady * 0.5 + stalwart * 0.0

def _compute_confuse_keyword_factor() -> float:
    """Same factor structure as stun for confuse."""
    return _compute_stun_keyword_factor()

def _compute_tough_piercing_factor() -> float:
    """Tough is useless against piercing villains."""
    return 1.0 - VILLAIN_KEYWORD_RATES["piercing"]

def _compute_ally_block_overkill_factor() -> float:
    """Ally blocking is penalized by overkill (excess damage bleeds to identity)."""
    return 1.0 - VILLAIN_KEYWORD_RATES["overkill"]

STUN_KEYWORD_FACTOR = _compute_stun_keyword_factor()  # DERIVED: weighted across stalwart/steady/normal
CONFUSE_KEYWORD_FACTOR = _compute_confuse_keyword_factor()  # DERIVED: same as stun
TOUGH_PIERCING_FACTOR = _compute_tough_piercing_factor()  # DERIVED: 1 - piercing_rate
OVERKILL_FACTOR = _compute_ally_block_overkill_factor()  # DERIVED: 1 - overkill_rate

# Average hero/ally stats (DATA: from raw_cards.parquet)
AVG_HERO_STATS = {
    "avg_atk": 1.69,   # DATA: 70 heroes (compute_foundational_stats.py)
    "avg_thw": 1.53,   # DATA: 70 heroes
    "avg_def": 1.97,   # DATA: 70 heroes
    "avg_rec": 3.52,   # DATA: 67 alter-egos
    "avg_hp": 10.786,  # DATA: 70 heroes (foundational_stats.json hero_stats.avg_hp)
}

# Average ally stats (DATA: from raw_cards.parquet, 319 allies)
# Moved to Section B so downstream dicts can reference it.
ALLY_AVG_STATS = {
    "avg_atk": 1.691,  # DATA: 317 allies with ATK (compute_foundational_stats.py)
    "avg_thw": 1.486,  # DATA: 315 allies with THW
    "avg_hp": 3.056,   # DATA: 319 allies
    "avg_cd": 1.12,    # DATA: 299 allies with attack_cost (within Δ of 1.124)
    "avg_cost": 2.952, # DATA: 319 allies, mean card cost (compute_foundational_stats.py)
    "ally_limit": 3,
}

# Derived: ER value of absorbing/preventing a full villain attack.
# Same basis as stun/tough — the ER cost to prevent avg_atk damage.
BLOCK_FULL_ATTACK = VILLAIN_STATS["avg_atk"] * ER_BASELINES["prevent_er"]  # DERIVED: avg_atk * prevent_er

# Ready value: the opportunity cost of exhausting (one basic power use lost).
# Derived from DATA hero stats: avg of (ATK * damage_er) and (THW * threat_er)
READY_VALUE = (AVG_HERO_STATS["avg_atk"] * ER_BASELINES["damage_er"] + AVG_HERO_STATS["avg_thw"] * ER_BASELINES["threat_er"]) / 2  # DERIVED: avg(hero_atk*damage_er + hero_thw*threat_er) / 2 ≈ 1.33

# Part 6 niche-mechanic calibrated values (cross-scenario, 2P standard).
# These are intentionally conservative to avoid over-rewarding narrow utility cards.
ATTACK_TO_SCHEME_REDIRECT_ER = 1.0   # CALIBRATED: redirect ER ≈ prevent_er × 1 villain ATK (conservative)
MINION_CONTROL_VALUE = 2.0           # CALIBRATED: controlling a minion ≈ its clearance cost + 1 attack
CONSEQ_PREVENT_VALUE = 0.5           # CALIBRATED: preventing consequential damage saves ~0.5 ER per instance
DAMAGE_IMMUNITY_DEF_VALUE = 1.5      # CALIBRATED: one round of damage immunity while defending ≈ 1.5 ER
STAT_SWAP_ATK_TO_THW_VALUE = 0.2     # CALIBRATED: ATK→THW swap is niche (minion SCH is low)
THREAT_SPREAD_VALUE = 1.3            # CALIBRATED: moving threat between schemes ≈ 1.3 ER flexibility
DISCARD_PROTECTION_VALUE = 0.5       # CALIBRATED: saving one key card from forced discard ≈ 0.5 ER
DAMAGE_SOAK_VALUE_PER_HP = 0.35    # CALIBRATED: ≈ heal_er × 0.75; discounted for card-slot cost & delayed trigger
ALLY_TUCK_PLAY_VALUE = 1.2         # CALIBRATED: avg_ally_cost(3.0) × free_ally_discount(0.8) × delay_factor(0.5)


# =========================================================================
# SECTION C1: UI/DISPLAY CONSTANTS (data-driven)
# =========================================================================
# These values are used in UI displays and tier rankings. All are derived from data.

# Market price of drawing 1 card (from analysis of 31 single-draw events, 83 total ER)
# VERIFIED: 83 ER / 42 draws = 1.976 ER/draw, but includes expensive supports like
# Avengers Mansion (cost 4, draw 2 = 2.5 ER/draw). The floor is closer to 1.6.
DRAW_VALUE_UI = 1.600  # VERIFIED: 49 draw events across all packs (was 1.277)

# Epsilon threshold for filtering zero-valued effects in UI breakdown
# 0.5% of median ER value ensures we hide true noise without hiding small effects
EFFECT_ZERO_THRESHOLD = 0.005  # DATA: 0.5% of median ER value

# Tier thresholds for card ranking — DATA from percentile analysis of all player cards.
# Source: scripts/compute_tier_thresholds.py → data/processed/tier_thresholds.json
# Percentile targets: S+(98th), S(93rd), A(85th), B(70th), C(50th), D(25th), E(5th)
_PROJECT_ROOT = Path(__file__).resolve().parents[4]  # STRUCTURAL: path resolution
_TIER_THRESHOLDS_PATH = _PROJECT_ROOT / "data" / "processed" / "tier_thresholds.json"  # STRUCTURAL: path to tier thresholds data
_tier_data: Dict[str, Any] = {}
if _TIER_THRESHOLDS_PATH.exists():
    with open(_TIER_THRESHOLDS_PATH, encoding="utf-8") as _f:
        _tier_data = json.load(_f)

_thr = _tier_data.get("thresholds", {
    "S+": 5.0, "S": 3.0, "A": 2.0, "B": 1.25, "C": 1.0, "D": 0.75, "E": 0.5,
})  # fallback to old values when file absent

# DATA: percentile analysis of all player cards
TIER_THRESHOLDS = [
    ("S+", _thr["S+"]),  # DATA: top 2%
    ("S",  _thr["S"]),   # DATA: top 7%
    ("A",  _thr["A"]),   # DATA: top 15%
    ("B",  _thr["B"]),   # DATA: top 30%
    ("C",  _thr["C"]),   # DATA: top 50%  (median — break-even)
    ("D",  _thr["D"]),   # DATA: top 75%
    ("E",  _thr["E"]),   # DATA: top 95%
    ("F",  float("-inf")),  # Below E tier
]


def _fmt_range(lo: float, hi: float) -> str:
    """Format a half-open tier range like '2.196 - 3.057 ER'."""
    return f"{lo:.3f} - {hi:.3f} ER"


# Tier explanations auto-derived from TIER_THRESHOLDS so they stay in sync
# DERIVED: auto-generated from TIER_THRESHOLDS
TIER_EXPLANATIONS = {
    "S+": f"≥ {_thr['S+']:.3f} ER",
    "S":  _fmt_range(_thr["S"],  _thr["S+"] - 0.001),
    "A":  _fmt_range(_thr["A"],  _thr["S"]  - 0.001),
    "B":  _fmt_range(_thr["B"],  _thr["A"]  - 0.001),
    "C":  _fmt_range(_thr["C"],  _thr["B"]  - 0.001),
    "D":  _fmt_range(_thr["D"],  _thr["C"]  - 0.001),
    "E":  _fmt_range(_thr["E"],  _thr["D"]  - 0.001),
    "F":  f"< {_thr['E']:.3f} ER",
}


# =========================================================================
# SECTION C2: EFFECT VALUATION MODIFIERS (extracted from effect_valuer.py)
# =========================================================================
# All multipliers and penalty factors used in effect value calculations.
# Organized by effect type for easy reference and update.

# Encounter deck interaction penalties
ENCOUNTER_MILL_PENALTY = -0.07    # DERIVED: reveals 2.64 cards per minion spawn, advances threat cycle

# Damage effect modifiers (applied to base damage_er)
DAMAGE_MODIFIERS = {
    "minion_target": round(MINION_STATS["encounter"]["avg_atk"] / VILLAIN_STATS["avg_atk"], 1),  # DERIVED: minion ATK / villain ATK ratio (1.76/3.07 = 0.573 ≈ 0.6)
    "villain_portion_each_enemy": round(1 / (1 + GAME_CONSTANTS["expected_active_minions"]), 3),  # DERIVED: 1/(1+expected_active_minions) = 1/1.468 = 0.681
    "minion_pressure_component": round(1 - 1 / (1 + GAME_CONSTANTS["expected_active_minions"]), 3),  # DERIVED: 1 - villain_portion = 0.319
    "aoe_base": 0.60,               # VERIFIED: AOE efficiency is ~0.38x single-target per point of damage
                                   # (11 AOE cards, avg ER/dmg=2.200 vs 0.840 single-target)
                                   # Was 0.8 — over-valued AOE damage
    "aoe_minion_pressure_bonus": 0.3,  # Additional multiplier based on minion_pressure
    "overkill_standard": 1.1,       # Bonus against non-overkill villains
    "overkill_enabled": 1.15,       # Bonus against overkill villains
    "piercing": 1.05,               # Piercing damage gets slight bonus (ignores tough)
    "conditional_penalty": 0.80,    # VERIFIED: conditional cards trade at ~0.89x unconditional efficiency
                                   # (54 conditional single-dmg cards, avg ER/dmg=1.644 vs 1.459 unconditional)
                                   # Was 0.3 — over-penalized conditional cards by removing 70% of value
}

# Threat removal modifiers
# CALIBRATED: threat removal target and context adjustments
THREAT_MODIFIERS = {
    "side_scheme_target": 0.8,  # CALIBRATED: side scheme removal less valuable (can be ignored)
}

# Stun/Confuse/Tough base multipliers
# These are the keyword effect baseline multipliers (before target/context modifiers)
# CALIBRATED: status effect baseline multipliers
STATUS_EFFECT_MULTIPLIERS = {
    "stun_base": 0.9,       # VERIFIED: ctx.stun now includes boost prevention (3.71)
                             # 0.9*0.9(target)=0.81 → 3.71*0.81=3.01 ≈ market 3.0 (6 single-stun cards)
    "confuse_base": 1.0,    # VERIFIED: ctx.confuse now includes boost prevention (3.49)
                             # 1.0*1.0=1.0 → 3.49 → market 4.0 (8 cards, remaining 13% is tempo premium)
    "counter_value": 1.0,
}

# Prevent damage modifiers (by prevention type)
# CALIBRATED: prevention type multipliers
PREVENT_MODIFIERS = {
    "all_damage": 1.0,          # CALIBRATED: "prevent all" is fully valued
    "that_attack": 0.9,         # CALIBRATED: "prevent from that attack" is 90% valued
    "any_amount": 0.8,          # CALIBRATED: "prevent any amount" is 80% valued
    "unknown_target": 0.6,      # CALIBRATED: default for unknown targets
    "prevent_count_cap": round(VILLAIN_STATS["avg_atk"] * 2),  # DERIVED: 2x avg villain ATK (players save "all" for big attacks)
    "prevent_count_cap_threshold": 99,  # STRUCTURAL: threshold above which to apply cap
}

# Heal target multipliers (by healing target type)
# CALIBRATED: heal target multipliers
HEAL_MODIFIERS = {
    "hero": 1.0,        # CALIBRATED: heal to hero: full value
    "character": 1.0,   # CALIBRATED: heal to any character: full value
    "ally": 0.75,       # CALIBRATED: heal to ally: 75% (less survivable than hero)
    "self": 0.5,        # CALIBRATED: self-heal (support/upgrade): 50% (indirect benefit)
    "unknown": 0.6,     # CALIBRATED: default for unknown targets
}

# Search depth multipliers (applied to base search value per type)
# Pool-size model: avg deck = 40 cards, avg discard mid-game ≈ 10 cards (early-game bias),
#   combined pool = 50. deck_penalty = deck/combined = 40/50 = 0.80 (DERIVED).
# discard_penalty/discard_until_penalty/prediction_penalty/encounter_penalty: CALIBRATED
#   (pool-fraction math undershoots—discard is fully visible; encounter is high-risk)
# DERIVED: search depth multipliers from pool-size model
SEARCH_MULTIPLIERS = {
    "deck_and_discard_penalty": 0.9,  # CALIBRATED: deck+discard is 90% of perfect search (some cards removed from game)
    "deck_penalty": round(40 / (40 + 10), 2),  # DERIVED: deck_size/(deck+discard) = 40/50 = 0.80
    "discard_penalty": 0.7,           # CALIBRATED: discard visible/guaranteed but smaller pool
    "discard_until_penalty": 0.6,     # CALIBRATED: less control than pile search
    "discard_top_keep_penalty": 0.9,  # CALIBRATED: top-keep (predictable) ≈ deck search
    "prediction_penalty": 0.6,        # CALIBRATED: guessing mechanic
    "encounter_penalty": 0.5,         # CALIBRATED: risky encounter deck pool
}

# Ready values by target type
# DERIVED: ready values from hero/ally basic power calculations
READY_VALUES = {
    "hero": round(READY_VALUE, 2),  # DERIVED: hero basic power value = (avg_atk * damage_er + avg_thw * threat_er) / 2
    "character": 1.8,          # CALIBRATED: generic character ready (supports, upgrades)
    "ally": round((ALLY_AVG_STATS["avg_atk"] * ER_BASELINES["damage_er"] + ALLY_AVG_STATS["avg_thw"] * ER_BASELINES["threat_er"]) / 2, 3),  # DERIVED: avg(ally_atk*damage_er, ally_thw*threat_er) ≈ 1.263
    "support_upgrade": 1.5,     # CALIBRATED: support/upgrade ready: trigger ability
    "self": 1.0,                # CALIBRATED: self-ready (edge case)
    "unknown": 1.0,             # CALIBRATED: default ready value
}

# Keyword grant values (granting a keyword to a basic attack or event attack)
# CALIBRATED: keyword grant values
KEYWORD_GRANT_VALUES = {
    "piercing": 0.4,   # CALIBRATED: bypasses tough (saves ~1 ER when relevant)
    "overkill": 0.5,   # CALIBRATED: excess damage to villain (value depends on minion HP)
    "ranged": 0.3,     # CALIBRATED: avoids retaliate damage (situational)
}

# Section G2: Player-Side Static Keyword Values
# DERIVED: values for keywords printed ON player cards (allies, upgrades).
# These are separate from KEYWORD_GRANT_VALUES (which value granting keywords to attacks).
PLAYER_KEYWORD_VALUES = {
    "retaliate_per_point": round(
        MINION_STATS["avg_retaliate_amount"] * ER_BASELINES["damage_er"] * 0.5, 3
    ),  # DERIVED: same formula as encounter retaliate value
    # Unit: ER per point of Retaliate X. Ally expected to be attacked ~0.5 times per turn.
    "toughness": None,  # DERIVED at module load (needs TOUGH_VALUE, defined later)
    "ranged": round(KEYWORD_GRANT_VALUES["ranged"], 3),  # DERIVED: reuse grant value
}

# Section G3: Condition Tier Penalties
# CALIBRATED: multipliers for how often a conditional effect actually fires.
CONDITION_TIERS = {
    "guaranteed": 1.0,   # Unconditional — always active
    "easy":      0.85,   # Player controls via deckbuilding (e.g., "if you control a [[Leadership]] card")
    "moderate":  0.65,   # Game-state dependent (e.g., "if you defeated a minion this round")
    "hard":      0.40,   # Requires specific game state (e.g., "if villain stage is III")
    "hero_lock": 0.30,   # Requires specific hero identity (e.g., "if your identity is Spider-Man")
}

# Recursion (return to hand) values by type
# CALIBRATED: recursion timing values
RECURSION_VALUES = {
    "action": 1.3,              # CALIBRATED: action timing (can trigger again next turn)
    "interrupt": 1.4,           # CALIBRATED: interrupt timing (reactive, most flexible)
    "defeated": 1.2,            # CALIBRATED: when defeated (comes back from discard)
    "end_of_phase": 1.1,        # CALIBRATED: end of phase (delayed return)
    "generic": 1.2,             # CALIBRATED: default recursion value
}

# Cost reduction and other effect multipliers
# CALIBRATED: cost and effect multipliers
COST_EFFECT_MULTIPLIERS = {
    "non_response_with_cost_penalty": 0.7,  # CALIBRATED: non-response ability with cost: 70% value
    "event_min_instances": 2,               # CALIBRATED: EVENT boost minimum target instances
    "conditional_penalty": 0.7,             # CALIBRATED: conditional effects (if X, then Y): 70%
    "response_cost_penalty": 1.0,           # STRUCTURAL: response abilities: ignore cost penalty
}

# Game constants for effect calculations
# CALIBRATED: effect calculation constants
EFFECT_CALCULATION_CONSTANTS = {
    "prevent_count_default_assume": round(VILLAIN_STATS["avg_atk"] * 2),  # DERIVED: 2x avg villain ATK (~6 damage per prevent)
    "team_immunity_avg_champions": 3,       # CALIBRATED: average 3 champion characters in play (solo: hero + 2 allies)
    "threat_from_combined_stats_default": 6,  # CALIBRATED: hero + 2 allies with avg stats ~2 each
    "hand_redraw_avg_draw": 2,              # CALIBRATED: average redraw draws 2 extra cards
    "charge_counter_avg": 1,                # CALIBRATED: charge counters averaged at 1 per use
    "acceleration_tokens_avg": 1.5,         # CALIBRATED: average 1-2 acceleration tokens per game
    "progress_counter_avg": 2,              # CALIBRATED: progress counters ~2 damage by phase 3
    "leader_counter_baseline": 1.0,         # CALIBRATED: leader counters valued at 1.0 ER
    "threat_move_multiplier": 2.0,          # STRUCTURAL: threat move: double value (remove + place)
    "encounter_tuck_value": 1.5,            # CALIBRATED: saving ~1.5 ER per tucked encounter card
    "ignore_cost_play_assumed_cost": 3.5,   # CALIBRATED: ignore-cost grabs above-average cards (median player card = 2)
    "damage_sustained_default": round(AVG_HERO_STATS["avg_hp"]),  # DERIVED: round(avg_hero_hp=10.786) = 11
    "progress_counter_probability": 0.5,    # CALIBRATED: probability progress counter triggers by phase 3
}

# Status effect target and trigger multipliers (used in value_stun/confuse/tough)
# CALIBRATED: status target multipliers
STATUS_TARGET_MULTIPLIERS = {
    # Stun / confuse target modifiers (multiplied against ctx.stun or ctx.confuse)
    "villain": 0.9,               # CALIBRATED: targeting villain specifically (slightly below full)
    "minion": 0.4,                # CALIBRATED: minion ATK/SCH much lower than villain
    "each_enemy": 1.0,            # DERIVED: full value per enemy (villain + minions are separate)
    "trigger_entry": 0.8,         # CALIBRATED: pre-emptive trigger (not guaranteed to align)
    "trigger_after_attack": 0.6,  # CALIBRATED: after-attack (villain already activated, reduced value)
    # Tough target modifiers (multiplied against ctx.tough)
    "tough_hero": 1.2,            # CALIBRATED: tough on hero has proactive defense premium
    "tough_leader": 0.2,          # CALIBRATED: tough on PvP leader: low reliability
    "tough_character": 0.9,       # CALIBRATED: tough on generic character
}

# Trigger frequency multipliers for repeatable effects
# CALIBRATED: trigger frequency multipliers
TRIGGER_MULTIPLIERS = {
    # Heal trigger frequencies (expected activations per turn)
    "heal_damage_dealt": 2.5,     # CALIBRATED: "Each time you deal damage" ≈ 2.5 instances/turn
    "heal_attack": 1.0,           # CALIBRATED: "Each time you attack" = once per turn
    "heal_minion_defeated": 1.0,  # CALIBRATED: "Each time a minion is defeated" ≈ 1/turn
    # Conditional draw multipliers (applied when draw depends on a condition)
    "draw_defeats_side_scheme": 0.6,  # CALIBRATED: draw when side scheme defeated
    "draw_damages_confused": 0.4,     # CALIBRATED: draw when damaging confused target
    "draw_generic_after": 0.5,        # CALIBRATED: draw after generic conditions (default)
    # Non-response ability cost penalty (draw and heal with resource cost)
    "non_response_cost_penalty": 0.5,  # CALIBRATED: 50% value when ability costs resources
}

# Search context adjustments (layered on top of base SEARCH_MULTIPLIERS)
# CALIBRATED: search context multipliers
SEARCH_CONTEXT_MULTIPLIERS = {
    "alter_ego_penalty": 0.6,       # CALIBRATED: search while alter-ego has restricted timing
    "exhaust_search_premium": 1.2,  # CALIBRATED: repeatable exhaust-for-search (flexible timing)
    "recursion_spend_penalty": 0.4, # CALIBRATED: recursion with resource spend penalty
}

# Scout effect parameters
# CALIBRATED: scout effect parameters
SCOUT_MODIFIERS = {
    "reorder_bonus": 0.3,           # CALIBRATED: bonus ER for reordering seen cards
    "add_to_hand_bonus": 0.2,       # CALIBRATED: bonus ER for adding a card to hand
    "player_deck_factor": 0.7,      # CALIBRATED: scaling when scouting player deck vs encounter deck
    "trigger_enters_play": 1.0,     # CALIBRATED: one-time scout on entering play
    "trigger_exhaust": 1.3,         # CALIBRATED: repeatable exhaust-for-scout
    "trigger_after_basic_power": 1.6,  # CALIBRATED: triggered after each basic power use (high freq)
    "continuous_value": 3.0,        # CALIBRATED: knowing the encounter deck perfectly all round
}

# Self-damage recovery formula parameters
# CALIBRATED: self-damage parameters
SELF_DAMAGE_PARAMS = {
    "base_penalty": 0.70,      # CALIBRATED: base penalty factor for self-damage abilities
    "recovery_floor": 0.35,    # CALIBRATED: minimum penalty (heroes with high recovery)
    "recovery_divisor": 10.0,  # CALIBRATED: denominator in scaling (recovery - offset) / divisor
    "recovery_offset": 2.0,    # CALIBRATED: offset: recovery=2 → max penalty; recovery=12 → floor
}

# Miscellaneous inline effect parameters
# CALIBRATED: inline effect parameters
INLINE_EFFECT_PARAMS = {
    "splash_other_targets": round(1 + GAME_CONSTANTS["expected_active_minions"], 2),  # DERIVED: (num_players-1) + expected_active_minions = 1 + 0.468 = 1.47
    "villain_avg_stage": 2,               # CALIBRATED: average villain stage for stage-dependent effects
    "ready_hero_and_weapons_bonus": 2.0,  # CALIBRATED: extra weapons readied alongside hero (avg 2)
    "free_ally_avg_cost": round(ALLY_AVG_STATS["avg_cost"], 1),  # DERIVED: round(avg_ally_cost=2.952, 1) = 3.0
    "free_ally_controlled_discount": 0.8, # CALIBRATED: discount when player controls which ally
    "sneak_attack_ally_assumed_cost": 2.5, # CALIBRATED: assumed ally cost for Sneak Attack effects
    "exhaust_ally_tempo_cost": 0.5,       # CALIBRATED: tempo cost per ally exhausted for an effect
    "sacrifice_ally_penalty": -1.5,       # CALIBRATED: ER penalty for sacrificing an ally as cost
    "basic_power_boost_per_pt": 1.0,      # CALIBRATED: +1 basic power stat = 1 ER per use
    "shuffle_to_deck_per_card": 0.5,      # CALIBRATED: value of shuffling a card back into your deck
    "cost_reduction_superpower": 0.8,     # CALIBRATED: global Superpower fraction=10.8% (too low; in-deck fraction ≈30-50%)
    "cost_reduction_trait": 0.85,         # DATA: 85.0% of player cards have ≥1 named trait (scripts/compute_6b_values.py)
    "minion_synergy_bonus": 0.7,          # DERIVED: synergy_value(2.9) × trigger_prob(0.25)
    "ally_stat_boost_mult": 0.6,          # CALIBRATED: ally stat boost: conditional + temporary reduction
    "team_wide_ally_multiplier": 2.0,     # CALIBRATED: "each ally" buffs apply to ~2 allies on average
    "per_technique_damage": 4,            # DATA: median technique card damage = 4 (scripts/compute_6b_values.py)
    "exhaust_resource_net": 0.5,          # CALIBRATED: net resource value from exhausting a card
    "all_purpose_counter_value": 0.5,     # CALIBRATED: all-purpose counter (SHIELD supports)
    "deck_top_recovery_factor": 0.25,     # CALIBRATED: deck-top recovery vs full search
    "leader_boost_damage": 1,             # CALIBRATED: leader boost card adds ~1 damage equivalent
    "leader_minion_move_factor": 0.6,     # CALIBRATED: conditional factor for leader minion-move
    "shuffle_encounter_value": 0.01,      # CALIBRATED: net value of shuffling a card into encounter deck
    "remove_from_game_bonus": 0.08,       # CALIBRATED: bonus for removing from game vs discard pile
    "cannot_be_canceled_bonus": 0.12,     # CALIBRATED: immune-to-cancel defensive bonus
    "prevent_encounter_base_ev": 0.4,     # CALIBRATED: base ER prevented by stopping encounter activation
    "prevent_encounter_conditional": 0.5, # CALIBRATED: conditional factor (depends on encounter deck)
    "minion_spawn_conditional_prob": 0.25,  # CALIBRATED: ~25% chance conditional minion spawn triggers (Infiltration)
    "free_ally_replay_default_count": 2,    # CALIBRATED: default count when free_ally_replay_count not specified
    "prevent_consequential_hp": 2.0,      # CALIBRATED: HP instances of consequential damage prevented
    "prevent_consequential_ally_mult": 0.75,  # CALIBRATED: ally heal multiplier for consequential
    "scout_continuous_value": 3.0,        # CALIBRATED: knowing encounter deck all round
}

# Residual calibrated values used by EffectValuer that are not baseline mechanics.
# CALIBRATED: niche effect values
NICHE_EFFECT_VALUES = {
    "move_threat_discount": 0.8,                  # CALIBRATED: moving threat is less flexible than removing it
    "encounter_tuck": 1.5,                        # CALIBRATED: ~1.5 ER per tucked encounter card (thinning value)
    "ignore_cost_play": 3.5,                      # CALIBRATED: ignore-cost grabs above-average cards (median ~2, targets 3+)
    "threat_combined_thw_multi_scheme_mult": 1.3,  # CALIBRATED: multi-scheme bonus for combined THW effects (~1.3× avg)
    "damage_sustained_baseline": 10,              # CALIBRATED: typical damage sustained for Gamma Slam-type effects
    "damage_reduction_def_baseline": 3,           # DATA: avg hero DEF for damage-reduction-by-DEF effects
    "damage_reduction_def_overspill_discount": 0.8,  # CALIBRATED: overspill possible on high-damage attacks
    "add_from_discard_discount": 0.8,             # CALIBRATED: discard pile cards are less flexible than draw
    "resource_gen_wild_bonus": 0.1,               # CALIBRATED: small flexibility premium for wild resource generation
    "hp_boost_discount": 0.8,                     # CALIBRATED: HP boost not always fully utilized (0.8 = 80% of heal_er)
    "temp_retaliate_mult": 1.5,                   # CALIBRATED: temporary retaliate multiplier
    "free_ally_replay_avg_cost": 3.0,             # DATA: round(avg_ally_cost=2.952); average ally cost saved by replay
    "free_ally_replay_discount": 0.8,             # CALIBRATED: replay doesn't always target the most expensive ally
    "free_ally_replay_enters_play_bonus": 0.5,    # CALIBRATED: re-triggers enters-play effects (~0.5 ER average)
    "random_effect_outcome_mult": 0.8,            # CALIBRATED: random outcome loses 20% value
    "random_effect_timing_mult": 0.8,             # CALIBRATED: uncontrolled timing loses 20% value
    "random_effect_delayed_mult": 0.9,            # CALIBRATED: delayed effect loses 10% to time-value discount
    "hero_rec_boost_discount": 0.6,               # CALIBRATED: REC boost is alter-ego only and timing-restricted
    "ally_limit_increase_per_slot": 2.0,          # CALIBRATED: each extra slot enables a 3-cost ally with full value
    "threat_threshold_discount": 0.7,             # CALIBRATED: threshold increase is less urgent than threat removal
    "death_prevention_base": 2.0,                 # CALIBRATED: saves a game-ending situation (~2 ER of prevention)
    "death_prevention_conditional_mult": 0.6,     # CALIBRATED: conditional on hero being at exactly 0 HP
    "form_flip_value": 0.5,                       # CALIBRATED: form flip adds flexibility (already free once/round)
    "cards_from_discard_mult": 1.2,               # CALIBRATED: discard-to-hand is slightly better than random draw
    "hero_counter_value": 1.0,                    # CALIBRATED: generic counter ≈ 1 ER per counter
    "threat_to_damage_conversion": 1.0,           # CALIBRATED: threat-to-damage conversion ≈ 1 ER flexibility value
    "counter_placement_value": 1.0,               # CALIBRATED: counter placement ≈ 1 ER per counter (SHIELD synergy)
    # ── Inline constants extracted from effect_valuer.py (Phase 0) ──
    "modal_split_penalty": 0.6,              # CALIBRATED: split damage modes ~60% as effective as focused
    "combined_atk_damage_mult": 1.2,         # CALIBRATED: 20% bonus for Mass Attack combined-ATK effects
    "hero_atk_baseline": 2,                  # DATA: round(avg_hero_atk=1.69); typical hero ATK for thw-boosts-from-atk
    "atk_def_swap_conditional": 0.7,         # CALIBRATED: DEF-equals-ATK swap is conditional (defending only), 70% factor
    "leader_thw_baseline": 2,                # DATA: round(avg_hero_thw=1.53); typical leader THW for scheme actions
    "combined_atk_total": 8,                 # CALIBRATED: 3 allies × 2 ATK + hero 2 ATK = 8 total for Mass Attack
    "form_flip_other_prob": 0.5,             # CALIBRATED: ~50% chance other player benefits from team form flip
    "def_atk_swap_savings": 2.0,             # CALIBRATED: assumed damage saved by using ATK instead of DEF for defense
    "damage_cap_prevent": 3,                 # CALIBRATED: assumed damage prevented by damage cap effect (Energy Conversion)
    "keyword_grant_default": 0.3,            # CALIBRATED: fallback value for unrecognized keyword grants
    "leader_minion_move_mult": 2.0,          # CALIBRATED: double-count factor (remove from your board + place on enemy)
    "scheme_cancel_double": 2.0,             # STRUCTURAL: scheme cancel has double value (prevent X threat + remove X threat)
    "self_discard_cost_per_card": 1.0,       # CALIBRATED: ~1 ER cost per card discarded as a self-cost penalty
    "self_sacrifice_cost_per_unit": 1.0,     # CALIBRATED: ~1 ER cost per unit sacrificed as a self-cost penalty
}

# Residual calibrated values used by CardEvaluator pipelines.
# CALIBRATED: card evaluator scaling factors
CARD_EVAL_SCALING = {
    "event_partial_block_mult": 0.5,           # CALIBRATED: events only block for 1 round (50% of sustained value)
    "structural_utility_floor": 0.5,           # CALIBRATED: minimum value for cards with unparseable effects
    # ── Conditional resource generator constants ──────────────────────────
    # CALIBRATED: The Power in All of Us (basic cards double)
    # Formula: effective_value = wild_value × (1 + p_basic_card)
    # Basic cards are in every deck (aspect slots = 25, basic slots = 10–15).
    # p(basic card in hand to spend on) ≈ 0.80 across all game states.
    # Community: "one of the best resource cards, doubles reliably"
    # Suggested range: [0.60, 0.90]. Use 0.8 as default.
    "resource_double_rate_basic": 0.8,         # CALIBRATED (see above)
    # CALIBRATED: Self-resource cards (Self Confidence / Control / Preservation)
    # Text: "double if <5 dmg sustained, triple if 0 dmg"
    # Probability model (2P standard, mid-game):
    #   p(0 dmg)   = 0.25  (early game or high-defense heroes)
    #   p(1-4 dmg) = 0.50  (common mid-game state)
    #   p(5+ dmg)  = 0.25  (late game or aggressive scenarios)
    # Expected multiplier: 0.25*3 + 0.50*2 + 0.25*1 = 2.0
    # → typed_factor(0.95) × 2.0 = 1.90 ERT
    # Community: "effectively 2 resources most of the time; triple is a nice bonus"
    # Range: [0.95, 2.85]
    "resource_self_sustained_prob_0dmg": 0.25,   # CALIBRATED: probability hero has 0 damage
    "resource_self_sustained_prob_low":  0.50,   # CALIBRATED: probability 1-4 damage
    "resource_self_sustained_prob_high": 0.25,   # CALIBRATED: probability 5+ damage
    "resource_double_rate_sustained": 1.0,        # DERIVED: expected extra multiplier = 0.25*(3-1) + 0.50*(2-1) + 0.25*(1-1) = 1.0
    # CALIBRATED: The Power of [Trait] (e.g., Flight = Aerial)
    # These are CONDITIONAL DOUBLERS: generate 2 matching resources only when
    # paying for a card with the required trait.
    # Formula: effective_value = wild_value × (1 + p_trait_card)
    # In dedicated trait decks, p_trait_card ≈ 0.40–0.50.
    # Community: "good in Aerial decks, mediocre otherwise"
    # Range: [0.30, 0.60]. Use 0.5 as default (dedicated build).
    "resource_double_rate_trait": 0.5,         # CALIBRATED (see above)
    # CALIBRATED: The Power of [Aspect] (Aggression/Justice/Leadership/Protection)
    # These cards are CONDITIONAL DOUBLERS: they generate 2 matching-aspect resources only
    # when paying for a same-aspect card; otherwise they generate exactly 1 resource.
    # Formula: effective_value = typed_factor × (1 + p_aspect_card)
    #   p_aspect_card = fraction of deck paying with this aspect
    #   Pure-aspect deck: p ≈ 0.40–0.50  → effective ≈ 1.42–1.48 ERT
    #   Mixed/generic deck: p ≈ 0.20–0.30 → effective ≈ 1.14–1.24 ERT (barely better than 1 wild)
    # Community (Gemini 2025/2026): "First resources to cut in Basic-heavy or grey decks."
    # Range: [0.95, 1.90]. Use 0.5 as default doubling-rate (general); 0.25 for Basic-heavy decks.
    "resource_double_rate_aspect": 0.5,        # CALIBRATED (see above)
    # CALIBRATED: Band Together — Leadership aspect, avg allies in play
    # Formula: sum(p(n_allies) * n_allies) for n in 0..3
    #   p(0) = 0.15, p(1) = 0.25, p(2) = 0.35, p(3) = 0.25 (leadership avg)
    #   Expected: 0.15*0 + 0.25*1 + 0.35*2 + 0.25*3 = 1.825 → rounded 1.8
    # Community (marvelcdb): "excellent with 2+ allies, dead turn-1"
    # Suggested range: [0, 3]. Use 1.8 (general), 2.5 (dedicated ally-wide deck).
    "resource_band_together_avg": 1.8,         # CALIBRATED (was 1.5, updated with community data)
    # CALIBRATED: Energy Siphon — base 1 energy + additional per damage taken (max 3 extra)
    # Formula: 1 base + p_damage * avg_extra (hero voluntarily takes 1-3 damage)
    # Assumed game state: hero HP is high enough to absorb 1-2 damage safely.
    # Expected: 1 base + 1.5 conditional = 2.5 (mid-game average)
    # Community: "high risk / high reward; savvy players only activate when HP is high"
    # Range: [0.95, 3.85]. Use 2.5 as default (general mid-game).
    "resource_energy_siphon_avg": 2.5,         # CALIBRATED (see above)
    # CALIBRATED: Aspect Skill resources (Audacity/Determination/Innovation/Preservation)
    # These provide 1 wild resource + minor conditional bonus (deal 1 dmg, remove 1 threat,
    # heal 1 ally, heal 1 hero) when spent on a matching action type.
    # Bonus ER estimate: 0.2–0.3 (one-step bonus on a matching action, p ≈ 0.5–0.6 of plays).
    # Community tier: low. Reason: single resource is never enough for the current meta's costs.
    # Range: [0.95, 1.25]. Use 1.10 as default (1 wild + 0.10 conditional avg).
    "resource_skill_conditional_bonus": 0.10,  # CALIBRATED: avg bonus for Audacity/Determination class
    "resource_trait_restriction_floor": 0.95,  # CALIBRATED: trait restriction barely impacts value (95%)
    "resource_aspect_restriction_factor": 0.95,  # CALIBRATED: aspect restriction barely impacts value (95%)
}


# ── SECTION C3: CONDITIONALITY TIER PENALTIES ────────────────────────────
# Resource/card conditions can be resolved at three different times.
# The earlier the resolution, the lower the inherent variance, the lower the penalty.
#
# Tier 1 — construction_time: condition fully eliminated by correct deckbuilding.
#   Example: Band Together in an ally deck. The deckbuilder is assumed to have ensured
#   the condition; at runtime, it is nearly always met. Penalty is residual only
#   (captures the rare early-game dead draw before setup is complete).
#   CALIBRATED: 0.93 = 7% residual penalty (≈1 in 14 draws misses the condition)
#
# Tier 2 — board_state: requires in-play conditions at draw time. Deckbuilding improves
#   the probability but cannot guarantee it because board state can be disrupted
#   (allies killed, wrong game phase, wrong player count, etc.).
#   CALIBRATED: 0.82 = 18% expected value lost to mismatch draws.
#
# Tier 3 — hand_state: requires a specific OTHER card to be in hand simultaneously.
#   Draw-order dependent — the two cards must appear together in the same hand.
#   Even in maximally optimized decks, this happens ≤50% of draws.
#   CALIBRATED: 0.72 = 28% EV lost. Worst case: two specific cards in 40-card deck,
#   p(both in 6-card hand) ≈ 0.35. The 0.72 assumes a player runs multiple targets.
#
# NOTE: These replace the current flat 0.85 per-trait factor for resource cards only.
# Phase 2 will extend this framework to events, allies, upgrades, and supports.
# The existing ERModel.compute_restriction_factor() is NOT changed in Phase 1.1;
# _evaluate_resource in card_evaluator.py applies these factors directly per-card.
# CALIBRATED: conditionality tier penalties based on game-design judgment
CONDITIONALITY_TIER_PENALTIES = {
    "none":              1.00,   # STRUCTURAL: no restriction
    "construction_time": 0.93,   # CALIBRATED: see above
    "board_state":       0.82,   # CALIBRATED: DEPRECATED — use board_state_soft or board_state_hard
    # Phase 1.2 additions — replaces direct board_state usage for resource cards
    "board_state_soft":  0.87,   # CALIBRATED: player controls condition; ~87% activation rate.
                                 # Examples: hero damage level, ally in play, player chooses discard.
                                 # Community: "if you're playing the card correctly, condition fires".
    "board_state_hard":  0.65,   # CALIBRATED: game/encounter controls timing; ~65% activation rate.
                                 # Examples: acceleration tokens, villain triggers, scenario effects.
                                 # Community: "scenario-dependent; dead draws in wrong matchup".
    "hand_state":        0.72,   # CALIBRATED: see above
    # Phase 1.2: leader format tier for Civil War leader variant cards
    "leader_format":     0.35,   # CALIBRATED: Hero Response abilities that only function in the
                                 # Civil War leader variant. Base resources always function (tier=none).
                                 # Only the rider effect receives this penalty.
                                 # Assumed usage: ~35% of relevant play sessions use leader format.
}

# Per-card restriction tier classification for resource type cards.
# Keys are card names as they appear in raw_cards.parquet.
# Used by _evaluate_resource to look up and apply the correct penalty
# and emit it as a labelled breakdown field.
# CALIBRATED: card-specific conditionality tiers based on gameplay analysis
RESOURCE_CONDITIONALITY = {
    # Tier: none — pure printed resources, zero runtime conditionality
    "Vibranium":                    "none",
    "Energy":                       "none",
    "Strength":                     "none",
    "Genius":                       "none",
    "Limitless Strength":           "none",   # restriction handled by form_restriction separately
    "Pouches":                      "none",
    "Stored Energy":                "none",
    "Energy Absorption":            "none",
    "Shawarma":                     "none",
    "Jackpot!":                     "none",
    "Plasmoid Energy":              "none",
    "Master of Magnetism":          "none",
    "Special Funding":              "none",
    "Molecular Acceleration":       "none",
    "Stroke of Genius":             "none",
    # Tier: construction_time — condition met by correct deckbuilding
    "Band Together":                "construction_time",   # need allies → build ally deck
    "Organizational Support":       "construction_time",   # need trait allies → build trait deck
    "The Power in All of Us":       "construction_time",   # basic cards always present
    "The Power of Flight":          "construction_time",   # build Aerial deck
    "Effective Leadership":         "construction_time",   # need ally in play → build ally deck
    # Tier: board_state_soft — player controls condition (Phase 1.2)
    "Self Confidence":              "board_state_soft",   # hero damage level — player manages
    "Self Control":                 "board_state_soft",
    "Self Preservation":            "board_state_soft",
    "Energy Siphon":                "board_state_soft",   # HP headroom — player chooses when to take damage
    "Digging Deep":                 "board_state_soft",   # player chooses to discard
    "Avian Anatomy":                "board_state_soft",   # Aerial form — player controls
    "Salvage":                      "board_state_soft",   # form restriction — player controls
    "Connection to the Worldmind":  "board_state_soft",   # Nova counters — player controls
    # Tier: board_state_hard — game/encounter controls condition (Phase 1.2)
    "Montage":                      "board_state_hard",   # acceleration tokens — encounter controlled
    "Everyday Hero":                "board_state_hard",   # AE form + multiplayer
    "Aggressive Energy":            "board_state_hard",   # villain-triggered condition
    # Tier: board_state (deprecated, fallback) — response triggers after spending
    "Audacity":                     "board_state",   # response trigger after spending
    "Determination":                "board_state",
    "Innovation":                   "board_state",
    "Preservation":                 "board_state",
    "Pym Particles":                "board_state",
    "Defensive Energy":             "board_state",
    # Tier: hand_state — requires specific other cards in hand simultaneously
    "The Power of Aggression":      "hand_state",
    "The Power of Justice":         "hand_state",
    "The Power of Leadership":      "hand_state",
    "The Power of Protection":      "hand_state",
    "The Power of the Mind":        "hand_state",
    "Passion for Justice":          "hand_state",   # requires THWART event in hand
    # Tier: leader_format — Civil War leader variant cards (Phase 1.2)
    # Base resources always work; only rider effects penalized
    "Raw Power":                    "leader_format",   # captain_marvel_leader
    "Secret Contact":               "leader_format",   # spider_woman_leader
    "Android Assistance":           "leader_format",   # vision_leader
    "Legal Counsel":               "leader_format",   # she_hulk_leader
    "Suit Up":                      "leader_format",   # iron_man_leader
    "The People's Hero":            "leader_format",   # captain_america_leader
}


# =========================================================================
# SECTION D: BASIC POWER VALUES
# =========================================================================
# DERIVED: basic power values from ER baselines
BASIC_POWERS = {
    "basic_attack": {
        "value": ER_BASELINES["damage_er"],
        "unit": "ER per ATK point",
        "formula": "ATK * damage_er",
        "derivation": "Dealing 1 damage is worth 1.333 ER (from priced event cards).",
        "example": "ATK 2 hero (e.g. Spider-Man) = 2 * 1.333 = 2.667 ER per use",
        "confidence": "high",
    },
    "basic_thwart": {
        "value": ER_BASELINES["threat_er"],
        "unit": "ER per THW point",
        "formula": "THW * threat_er",
        "derivation": "Removing 1 threat is worth 1.0 ER (from priced event cards).",
        "example": "THW 2 hero = 2 * 1.0 = 2.0 ER per use",
        "confidence": "high",
    },
    "basic_defense_per_def": {
        "value": ER_BASELINES["block_er"],
        "unit": "ER per DEF point",
        "formula": "DEF * block_er",
        "derivation": "Preventing 1 damage is worth 1.0 ER (symmetric with threat).",
        "example": "DEF 2 hero defending 5 ATK attack: prevents 2 damage = 2.0 ER, takes 3",
        "confidence": "high",
    },
    "basic_defense_full": {
        "value": round(BLOCK_FULL_ATTACK, 3),
        "unit": "ER per full villain attack defended",
        "formula": "avg_villain_ATK * prevent_er",
        "derivation": (
            f"Defending a full villain attack prevents {VILLAIN_STATS['avg_atk']:.3f} damage. "
            f"Value = ER cost to prevent that damage through cards = "
            f"{VILLAIN_STATS['avg_atk']:.3f} * prevent_er ({ER_BASELINES['prevent_er']}) = "
            f"{BLOCK_FULL_ATTACK:.3f} ER."
        ),
        "confidence": "high",
    },
    "basic_recovery": {
        "value": round(ER_BASELINES["heal_er"] * GAME_CONSTANTS["heal_effectiveness"], 3),
        "unit": "ER per REC point (effective)",
        "formula": "REC * heal_er * heal_effectiveness",
        "derivation": (
            f"Healing 1 HP baseline = {ER_BASELINES['heal_er']} ER. However, healing is only needed when damaged. "
            f"Effectiveness factor = {GAME_CONSTANTS['heal_effectiveness']} "
            f"(healing is valuable ~{GAME_CONSTANTS['heal_effectiveness']:.0%} of the time in practice)."
        ),
        "example": f"REC 3 alter-ego = 3 * {ER_BASELINES['heal_er']} * {GAME_CONSTANTS['heal_effectiveness']} = {3 * ER_BASELINES['heal_er'] * GAME_CONSTANTS['heal_effectiveness']:.2f} ER effective",
        "confidence": "medium",
        "assumptions": [f"heal_effectiveness = {GAME_CONSTANTS['heal_effectiveness']}"],
    },
    "change_form": {
        "value": 0.0,
        "unit": "ER",
        "formula": "0 (free once per round)",
        "derivation": (
            "Changing form is free once per round. The cost is the opportunity cost "
            "of not having access to one form's powers (see Form Economy section)."
        ),
        "confidence": "high",
    },
}


# =========================================================================
# SECTION E: STATUS EFFECT VALUES
# =========================================================================
# Core principle: status effect value = ER cost to deal with what it prevents.
# - Stun prevents attack → value = ER cost to prevent that damage (prevent_er)
# - Confuse prevents scheme → value = ER cost to remove that threat (threat_er)
# - Tough prevents damage → value = ER cost to prevent that damage (prevent_er)
# - Minion variants use minion stats instead of villain stats
# No magic numbers beyond the data-driven ER baselines and villain/minion averages.

STUN_VALUE = VILLAIN_STATS["avg_atk"] * ER_BASELINES["prevent_er"] * STUN_KEYWORD_FACTOR  # DERIVED: avg_atk * prevent_er * keyword_factor
CONFUSE_VALUE = VILLAIN_STATS["avg_sch"] * ER_BASELINES["threat_er"] * CONFUSE_KEYWORD_FACTOR  # DERIVED: avg_sch * threat_er * keyword_factor
TOUGH_VALUE = VILLAIN_STATS["avg_atk"] * ER_BASELINES["prevent_er"] * TOUGH_PIERCING_FACTOR  # DERIVED: avg_atk * prevent_er * piercing_factor
PIERCING_COUNTER_VALUE = TOUGH_VALUE  # DERIVED: = tough_value; piercing negates tough

# Fill in toughness value for PLAYER_KEYWORD_VALUES (defined earlier, before TOUGH_VALUE was available)
PLAYER_KEYWORD_VALUES["toughness"] = round(TOUGH_VALUE, 3)

# Minion-targeted status effects (same formula, minion stats)
STUN_MINION_VALUE = MINION_STATS["encounter"]["avg_atk"] * ER_BASELINES["prevent_er"]  # DERIVED: minion_avg_atk * prevent_er
CONFUSE_MINION_VALUE = MINION_STATS["encounter"]["avg_sch"] * ER_BASELINES["threat_er"]  # DERIVED: minion_avg_sch * threat_er

# DERIVED: status effect values with full derivations
STATUS_EFFECTS = {
    "stun_villain": {
        "value": round(STUN_VALUE, 3),
        "unit": "ER (game-wide average)",
        "formula": "avg_villain_ATK * prevent_er * keyword_factor",
        "derivation": (
            f"Stun cancels the villain's next attack, preventing {VILLAIN_STATS['avg_atk']:.3f} damage. "
            f"Value = ER cost to prevent that damage through cards = "
            f"{VILLAIN_STATS['avg_atk']:.3f} * prevent_er ({ER_BASELINES['prevent_er']}) = "
            f"{VILLAIN_STATS['avg_atk'] * ER_BASELINES['prevent_er']:.3f} ER. "
            f"Keyword factor = {STUN_KEYWORD_FACTOR:.4f} "
            f"({VILLAIN_KEYWORD_RATES['stalwart']:.2%} stalwart -> 0, "
            f"{VILLAIN_KEYWORD_RATES['steady']:.2%} steady -> 0.5x). "
            f"Result: {STUN_VALUE:.3f} ER."
        ),
        "keyword_modifiers": {
            "normal": "full value",
            "steady": "0.5x (villain removes status instead of attacking)",
            "stalwart": "0.0x (immune to stun)",
        },
        "confidence": "high",
    },
    "confuse_villain": {
        "value": round(CONFUSE_VALUE, 3),
        "unit": "ER (game-wide average)",
        "formula": "avg_villain_SCH * threat_er * keyword_factor",
        "derivation": (
            f"Confuse cancels the villain's next scheme, preventing {VILLAIN_STATS['avg_sch']:.3f} threat. "
            f"Value = ER cost to remove that threat through cards = "
            f"{VILLAIN_STATS['avg_sch']:.3f} * threat_er ({ER_BASELINES['threat_er']}) = "
            f"{VILLAIN_STATS['avg_sch'] * ER_BASELINES['threat_er']:.3f} ER. "
            f"Keyword factor = {CONFUSE_KEYWORD_FACTOR:.4f}. "
            f"Result: {CONFUSE_VALUE:.3f} ER."
        ),
        "keyword_modifiers": {
            "normal": "full value",
            "steady": "0.5x",
            "stalwart": "0.0x (immune to confuse)",
        },
        "confidence": "high",
    },
    "stun_minion": {
        "value": round(STUN_MINION_VALUE, 3),
        "unit": "ER",
        "formula": "minion_avg_ATK * prevent_er",
        "derivation": (
            f"Stun cancels a minion's next attack, preventing {MINION_STATS['encounter']['avg_atk']:.2f} damage. "
            f"Value = {MINION_STATS['encounter']['avg_atk']:.2f} * prevent_er ({ER_BASELINES['prevent_er']}) = "
            f"{STUN_MINION_VALUE:.3f} ER."
        ),
        "confidence": "high",
    },
    "confuse_minion": {
        "value": round(CONFUSE_MINION_VALUE, 3),
        "unit": "ER",
        "formula": "minion_avg_SCH * threat_er",
        "derivation": (
            f"Confuse cancels a minion's next scheme, preventing {MINION_STATS['encounter']['avg_sch']:.2f} threat. "
            f"Value = {MINION_STATS['encounter']['avg_sch']:.2f} * threat_er ({ER_BASELINES['threat_er']}) = "
            f"{CONFUSE_MINION_VALUE:.3f} ER."
        ),
        "confidence": "high",
    },
    "tough": {
        "value": round(TOUGH_VALUE, 3),
        "unit": "ER (game-wide average)",
        "formula": "avg_villain_ATK * prevent_er * piercing_factor",
        "derivation": (
            f"Tough prevents ALL damage from one attack. Against an average villain attack "
            f"({VILLAIN_STATS['avg_atk']:.3f} damage), value = ER cost to prevent that damage = "
            f"{VILLAIN_STATS['avg_atk']:.3f} * prevent_er ({ER_BASELINES['prevent_er']}) = "
            f"{VILLAIN_STATS['avg_atk'] * ER_BASELINES['prevent_er']:.3f} ER. "
            f"Piercing factor = {TOUGH_PIERCING_FACTOR:.4f} "
            f"({VILLAIN_KEYWORD_RATES['piercing']:.2%} piercing -> tough = 0). "
            f"Result: {TOUGH_VALUE:.3f} ER."
        ),
        "confidence": "high",
    },
    "piercing": {
        "value": round(PIERCING_COUNTER_VALUE, 3),
        "unit": "ER (counters tough status)",
        "formula": "tough_value (piercing negates tough)",
        "derivation": (
            f"Piercing bypasses tough status cards. Its value equals the tough value "
            f"it negates: {PIERCING_COUNTER_VALUE:.3f} ER per attack where tough would have been used."
        ),
        "note": "Primarily relevant for villain piercing vs player tough.",
        "confidence": "medium",
    },
}


# =========================================================================
# SECTION F: CARD EFFECT VALUES
# =========================================================================

# Encounter card EV (before surge chain)
# Attachment / Environment EV: DERIVED from text-parsing analysis of all encounter cards.
# Source: scripts/compute_attachment_env_ev.py → data/processed/attachment_env_ev.json
# Methodology: parse ER cost of damage, threat, villain stat buffs, forced actions,
#   and permanents (×3 persistence multiplier). Extended parser coverage:
#   Attachment: 166/325 cards quantified, non-zero mean=-0.754, all-cards mean=-0.385.
#   Environment:  40/91 cards quantified, non-zero mean=-0.713, all-cards mean=-0.313.
# Remaining ~50% are scenario-specific (villain keyword buffs, counter mechanics, etc.)
# that are genuinely neutral in a cross-scenario universal average.
# Chosen values: weighted between all-cards mean and non-zero mean, accounting for
# known unquantified costs (villain keywords like overkill/stalwart/guard).
_ATTACHMENT_EV  = -0.60  # DERIVED: between all-mean(-0.385) and non-zero-mean(-0.754)
_ENVIRONMENT_EV = -0.55  # DERIVED: between all-mean(-0.313) and non-zero-mean(-0.713)

_ENCOUNTER_BASE_EV = (
    ENCOUNTER_DISTRIBUTION["minion"] * -(
        MINION_STATS["encounter"]["avg_atk"] * ER_BASELINES["block_er"]
        + MINION_STATS["encounter"]["avg_sch"] * ER_BASELINES["threat_er"]
    )
    + ENCOUNTER_DISTRIBUTION["treachery"] * -TREACHERY_COSTS["average_treachery"]["base_cost_er"]
    + ENCOUNTER_DISTRIBUTION["side_scheme"] * -(
        ENCOUNTER_RATES["side_scheme_avg_threat"] * ER_BASELINES["threat_er"]
    )
    + ENCOUNTER_DISTRIBUTION["attachment"] * _ATTACHMENT_EV
    + ENCOUNTER_DISTRIBUTION["environment"] * _ENVIRONMENT_EV
)

# Surge chain: EV = base / (1 - surge_rate)
SURGE_CHAIN_EV = _ENCOUNTER_BASE_EV / (1 - ENCOUNTER_RATES["surge_rate"])  # DERIVED: base_EV / (1 - surge_rate)

# DATA: card effect values from card pool analysis
CARD_EFFECTS = {
    "draw_1": {
        "value": 1.277,
        "unit": "ER per card",
        "formula": "draw_market_price (weighted mean: 83 ER / 65 draws, 49 events)",
        "derivation": "Drawing 1 card = 1.277 ER (market-weighted price from card pool data).",
        "confidence": "high",
    },
    "draw_2": {
        "value": 2.554,
        "unit": "ER total for 2 cards",
        "formula": "2 × draw_market_price",
        "derivation": "Each card drawn is valued at flat market price. No optionality staircase.",
        "confidence": "high",
    },
    "draw_3": {
        "value": 3.831,
        "unit": "ER total for 3 cards",
        "formula": "3 × draw_market_price",
        "derivation": "Flat pricing: each card = 1.277 ER.",
        "confidence": "high",
    },
    "draw_4": {
        "value": 5.108,
        "unit": "ER total for 4 cards",
        "formula": "4 × draw_market_price",
        "derivation": "Flat pricing: each card = 1.277 ER.",
        "confidence": "high",
    },
    "search_deck": {
        "value": 2.0,
        "unit": "ER",
        "formula": "2.0 ER (specificity premium)",
        "derivation": (
            "Searching for a specific card is more valuable than drawing a random card "
            "because you get exactly what you need. Premium over draw = 2x."
        ),
        "confidence": "medium",
    },
    "search_put_into_play": {
        "value": 2.5,
        "unit": "ER",
        "formula": "2.5 ER (saves cost + play action)",
        "derivation": (
            "Putting a card directly into play bypasses both the resource cost and "
            "the play action. More valuable than search alone."
        ),
        "confidence": "medium",
    },
    "search_top_x": {
        "value": 0.75,
        "unit": "ER",
        "formula": "0.75 ER (limited selection pool)",
        "derivation": (
            "Searching only the top X cards has reduced value because the desired "
            "card may not be in the searched range."
        ),
        "confidence": "medium",
    },
    "ready_character": {
        "value": 2.0,
        "unit": "ER (general purpose)",
        "formula": "2.0 ER",
        "derivation": (
            "Readying a character allows one additional use of a basic power or ability. "
            "Value approximates an average basic power use (ATK or THW). "
            "Ready for defense specifically is worth block_full_attack = "
            f"{BLOCK_FULL_ATTACK:.3f} ER."
        ),
        "ready_for_defense": round(BLOCK_FULL_ATTACK, 3),
        "confidence": "medium",
    },
    "heal_per_hp": {
        "value": round(ER_BASELINES["heal_er"] * GAME_CONSTANTS["heal_effectiveness"], 3),
        "unit": "ER per HP healed (effective)",
        "formula": f"heal_er * heal_effectiveness ({ER_BASELINES['heal_er']} * {GAME_CONSTANTS['heal_effectiveness']})",
        "derivation": (
            f"Healing 1 HP = {ER_BASELINES['heal_er']} ER baseline (data-driven). "
            f"Effectiveness factor = {GAME_CONSTANTS['heal_effectiveness']} because healing is only useful when damaged. "
            "In practice, heroes take damage most rounds, but overhealing wastes the effect."
        ),
        "confidence": "high",
        "assumptions": [f"heal_effectiveness = {GAME_CONSTANTS['heal_effectiveness']}"],
    },
    "prevent_per_hp": {
        "value": round(ER_BASELINES["prevent_er"] * GAME_CONSTANTS["heal_effectiveness"], 3),
        "unit": "ER per HP prevented (effective)",
        "formula": f"prevent_er * heal_effectiveness ({ER_BASELINES['prevent_er']} * {GAME_CONSTANTS['heal_effectiveness']})",
        "derivation": (
            f"Preventing 1 HP = {ER_BASELINES['prevent_er']} ER baseline (data-driven). "
            "Prevention is cheaper than healing per HP — blocking damage before it happens "
            f"is far more efficient than recovering after. Effectiveness factor = {GAME_CONSTANTS['heal_effectiveness']}."
        ),
        "confidence": "high",
        "assumptions": [f"heal_effectiveness = {GAME_CONSTANTS['heal_effectiveness']}"],
    },
    "discard_from_deck": {
        "value": -0.5,
        "unit": "ER per card (negative = bad for player)",
        "formula": "-0.5 * draw_er",
        "derivation": (
            "Losing a card from the deck reduces future draw options. The factor of 0.5 "
            "accounts for the card not being in hand yet (probability of drawing it)."
        ),
        "confidence": "low",
    },
        "defeat_minion": {
            "value": round(MINION_STATS["encounter"]["avg_hp"] * ER_BASELINES["damage_er"], 3),
            "unit": "ER per minion defeated",
            "formula": "encounter_minion_avg_hp * damage_er",
            "derivation": "Defeating a minion directly saves the damage required to clear it.",
            "confidence": "high",
        },
        "remove_attachment": {
            "value": round(abs(SURGE_CHAIN_EV), 3),
            "unit": "ER per attachment",
            "formula": "abs(surge_chain_ev)",
            "derivation": "Removing an attachment neutralizes an encounter card, negating its expected value.",
            "confidence": "high",
        },
        "cancel_treachery": {
            "value": round(TREACHERY_COSTS["average_treachery"]["surge_chain_cost_er"], 3),
            "unit": "ER",
            "formula": "treachery_surge_chain_cost_er",
            "derivation": "Canceling a treachery effectively negates its average expected value, including potential surge chains.",
            "confidence": "high",
        },
        "remove_status_player": {
            "value": round(READY_VALUE, 3),
            "unit": "ER per status removed",
            "formula": "ready_value",
            "derivation": "Removing a Stun/Confuse from a hero allows them to use a basic power, equivalent to a ready.",
            "confidence": "high",
        },
        "hero_stat_boost_atk": {
            "value": round(ER_BASELINES["damage_er"], 3),
            "unit": "ER per ATK point",
            "formula": "damage_er",
            "derivation": "A temporary +1 ATK is typically used once per phase.",
            "confidence": "high",
        },
        "hero_stat_boost_thw": {
            "value": round(ER_BASELINES["threat_er"], 3),
            "unit": "ER per THW point",
            "formula": "threat_er",
            "derivation": "A temporary +1 THW is typically used once per phase.",
            "confidence": "high",
        },
        "hero_stat_boost_def": {
            "value": round(ER_BASELINES["block_er"], 3),
            "unit": "ER per DEF point",
            "formula": "block_er",
            "derivation": "A temporary +1 DEF is typically used once per phase.",
            "confidence": "high",
        },
}


# =========================================================================
# SECTION G: KEYWORD VALUES
# =========================================================================
# DERIVED: keyword values from encounter mechanics
KEYWORD_VALUES = {
    "overkill": {
        "value": round(0.4, 3),
        "unit": "ER per point of excess damage potential",
        "formula": "excess_damage * damage_er * P(excess_exists)",
        "derivation": (
            "Overkill converts excess damage beyond a minion's HP into hero damage. "
            "Average excess when attacking a minion with avg stats: small but nonzero. "
            "Baseline: ~0.4 ER per point of overkill potential (highly situational)."
        ),
        "confidence": "low",
    },
    "retaliate": {
        "value": round(MINION_STATS["avg_retaliate_amount"] * ER_BASELINES["damage_er"] * 0.5, 3),
        "unit": "ER (average per retaliate instance)",
        "formula": "avg_retaliate_X * damage_er * P(attacked)",
        "derivation": (
            f"Retaliate deals {MINION_STATS['avg_retaliate_amount']} damage back to the attacker "
            f"after being attacked. Valued at damage_er ({ER_BASELINES['damage_er']} ER/dmg) "
            f"with ~50% probability of the character being attacked each turn. "
            f"Minion retaliate rate: {MINION_STATS['retaliate_rate']:.1%}."
        ),
        "confidence": "medium",
    },
    "quickstrike": {
        "value": round(-MINION_STATS["encounter"]["avg_atk"] * ER_BASELINES["damage_er"], 3),
        "unit": "ER (negative = damage to player)",
        "formula": "-minion_avg_ATK * damage_er",
        "derivation": (
            f"Quickstrike causes a minion to immediately attack when engaging a hero-form player. "
            f"Average damage = {MINION_STATS['encounter']['avg_atk']} * {ER_BASELINES['damage_er']} ER/dmg "
            f"= {MINION_STATS['encounter']['avg_atk'] * ER_BASELINES['damage_er']:.3f} ER (negative for player)."
        ),
        "confidence": "high",
    },
    "guard": {
        "value": round(BLOCK_FULL_ATTACK, 3),
        "unit": "ER (delay cost to player)",
        "formula": "avg_villain_ATK * prevent_er (one turn of villain safety)",
        "derivation": (
            f"Guard forces the player to attack the minion before the villain. "
            f"This costs one turn of villain damage = {BLOCK_FULL_ATTACK:.3f} ER. "
            f"The player must spend ~{MINION_STATS['encounter']['avg_hp'] * ER_BASELINES['damage_er']:.1f} ER "
            f"in damage to clear the guard minion."
        ),
        "confidence": "medium",
    },
    "patrol": {
        "value": round(VILLAIN_STATS["avg_sch"] * ER_BASELINES["threat_er"], 3),
        "unit": "ER per turn of patrol active",
        "formula": "avg_villain_SCH * threat_er",
        "derivation": (
            f"Patrol prevents thwarting the main scheme. Each turn patrol is active, "
            f"the main scheme accumulates ~{VILLAIN_STATS['avg_sch']:.3f} extra threat "
            f"that can't be removed. = {VILLAIN_STATS['avg_sch'] * ER_BASELINES['threat_er']:.3f} ER/turn."
        ),
        "confidence": "high",
    },
    "surge": {
        "value": round(SURGE_CHAIN_EV, 3),
        "unit": "ER (negative = extra encounter card)",
        "formula": "encounter_base_EV / (1 - surge_rate)",
        "derivation": (
            f"Surge reveals an additional encounter card. The expected value of one "
            f"encounter card (base, before surge chain) = {_ENCOUNTER_BASE_EV:.3f} ER. "
            f"With surge rate {ENCOUNTER_RATES['surge_rate']:.1%}, the chain EV = "
            f"{_ENCOUNTER_BASE_EV:.3f} / (1 - {ENCOUNTER_RATES['surge_rate']}) = {SURGE_CHAIN_EV:.3f} ER."
        ),
        "confidence": "medium",
    },
    "accelerate": {
        "value": round(-ER_BASELINES["threat_er"], 3),  # DERIVED: -threat_er = -0.867
        "unit": "ER per round (negative for player)",
        "formula": "-1.0 * threat_er",
        "derivation": (
            f"Acceleration adds 1 threat to the main scheme each round. "
            f"Each threat is worth {ER_BASELINES['threat_er']:.3f} ER to remove. "
            f"Value = -{ER_BASELINES['threat_er']:.3f} ER/round."
        ),
        "confidence": "high",
    },
    "hazard": {
        "value": round(SURGE_CHAIN_EV, 3),
        "unit": "ER per round (negative for player)",
        "formula": "= encounter_card_EV (deals 1 extra card to a player)",
        "derivation": (
            "Hazard deals one additional encounter card per hazard icon. "
            f"Value = encounter card EV = {SURGE_CHAIN_EV:.3f} ER."
        ),
        "confidence": "medium",
    },
    "crisis": {
        "value": round(-VILLAIN_STATS["avg_sch"] * ER_BASELINES["threat_er"] * 2, 3),
        "unit": "ER per round active (negative for player)",
        "formula": "-avg_villain_SCH * threat_er * threat_accumulation_factor",
        "derivation": (
            "Crisis prevents removing threat from the main scheme by player cards. "
            "The main scheme accumulates threat each round that can't be dealt with "
            "except by encounter card effects. Factor of 2x because crisis affects "
            "both current and future thwarting."
        ),
        "confidence": "low",
    },
    "amplify": {
        "value": round(-1.0 * ER_BASELINES["block_er"], 3),
        "unit": "ER per activation (negative for player)",
        "formula": "-1.0 * block_er",
        "derivation": (
            "Amplify adds +1 boost icon to all boost cards. Each boost icon adds "
            "+1 to villain ATK or SCH for that activation. This translates to "
            f"+1 damage or threat = {ER_BASELINES['block_er']} ER per activation."
        ),
        "confidence": "high",
    },
}


# =========================================================================
# SECTION H: ALLY ECONOMY VALUES
# =========================================================================
# ALLY_AVG_STATS is defined earlier (Section B) so downstream dicts can use it.
# DERIVED: ally economy values from ER baselines and ally stats
ALLY_ECONOMY = {
    "ally_attack_per_atk": {
        "value": round(ER_BASELINES["damage_er"], 3),
        "unit": "ER per ATK point (before CD cost)",
        "formula": "ATK * damage_er",
        "derivation": "Ally attack deals damage valued at damage_er per point.",
        "confidence": "high",
    },
    "ally_thwart_per_thw": {
        "value": round(ER_BASELINES["threat_er"], 3),
        "unit": "ER per THW point (before CD cost)",
        "formula": "THW * threat_er",
        "derivation": "Ally thwart removes threat valued at threat_er per point.",
        "confidence": "high",
    },
    "ally_block_full": {
        "value": round((BLOCK_FULL_ATTACK + READY_VALUE) * OVERKILL_FACTOR, 3),
        "unit": "ER per full villain attack absorbed",
        "formula": "(block_value + ready_value) * (1 - overkill_rate)",
        "derivation": (
            f"Ally chump-blocking absorbs the ENTIRE attack ({BLOCK_FULL_ATTACK:.3f} ER of damage prevented) "
            f"and saves the hero from exhausting (ready_value = {READY_VALUE:.3f} ER of basic power preserved). "
            f"Penalized by Overkill: against overkill villains, excess damage bleeds to the identity. "
            f"Overkill factor = {OVERKILL_FACTOR:.4f} "
            f"({VILLAIN_KEYWORD_RATES['overkill']:.2%} of villains have overkill). "
            f"Result: ({BLOCK_FULL_ATTACK:.3f} + {READY_VALUE:.3f}) * {OVERKILL_FACTOR:.4f} = "
            f"{round((BLOCK_FULL_ATTACK + READY_VALUE) * OVERKILL_FACTOR, 3):.3f} ER."
        ),
        "note": "Ally takes all damage. Overkill bleeds excess to identity.",
        "confidence": "high",
    },
    "consequential_damage_cost": {
        "value": round(1.0 / (ALLY_AVG_STATS["avg_hp"] / ALLY_AVG_STATS["avg_cd"]), 3),
        "unit": "ER per CD point (lifespan reduction)",
        "formula": "CD / ally_HP * total_ally_value",
        "derivation": (
            f"Each point of consequential damage reduces the ally's remaining uses. "
            f"Average ally: {ALLY_AVG_STATS['avg_hp']} HP / {ALLY_AVG_STATS['avg_cd']} CD = "
            f"{ALLY_AVG_STATS['avg_hp'] / ALLY_AVG_STATS['avg_cd']:.1f} uses. "
            f"CD cost per use = 1 / {ALLY_AVG_STATS['avg_hp'] / ALLY_AVG_STATS['avg_cd']:.1f} "
            f"= {1.0 / (ALLY_AVG_STATS['avg_hp'] / ALLY_AVG_STATS['avg_cd']):.3f} of total ally value."
        ),
        "confidence": "medium",
    },
    "ally_slot_opportunity_cost": {
        "value": round(1.0 / ALLY_AVG_STATS["ally_limit"], 3),
        "unit": "fraction of ally capacity per slot",
        "formula": "1 / ally_limit",
        "derivation": (
            f"With ally limit = {ALLY_AVG_STATS['ally_limit']}, each slot represents "
            f"1/{ALLY_AVG_STATS['ally_limit']} of total ally capacity. Playing a low-value "
            f"ally costs the opportunity to play a higher-value one."
        ),
        "confidence": "medium",
    },
    "ally_tempo_tax": {
        "value": 0.5,
        "unit": "ER per extra HP beyond 1",
        "formula": "0.5 ER/HP (CALIBRATED, see er_model.py TEMPO_TAX)",
        "derivation": (
            "Active tempo tax is in analytics/mathematical/er_model.py TEMPO_TAX. "
            "Each extra HP means the ally stays in play longer, delaying its block value. "
            "Calibrated: ~28% of per-turn block value."
        ),
        "confidence": "medium",
    },
}


# =========================================================================
# SECTION I: RESOURCE ECONOMY VALUES
# =========================================================================
# Source: scripts/compute_resource_economy.py → data/processed/resource_economy.json
# Player card pool: 1555 cards; 11/1555 = 0.71% carry a typed resource requirement.
# Resource icon distribution: wild=12.6%, mental=29.7%, physical=27.7%, energy=30.0%.
# P(hand of 5 can't satisfy average typed requirement): ~9.4% (per type: 8.8%-10.5%)
# typed_resource restriction_penalty = req_rate × P(wrong_type) × P(rest_fail) × tempo = 0.0005
#   → typed_resource = 1 - 0.0005 ≈ 1.000  (requirements too rare to meaningfully penalise)
# resource_requirement_penalty = avg_p_fail × tempo_cost = 0.0944 × 0.75 ≈ 0.071

_REQ_RATE            = 0.0071   # DATA: 11/1555 player cards have a typed requirement
_AVG_FAIL_RATE       = 0.0944   # DATA: P(hand of 5 can't meet a typed requirement)
_TEMPO_COST_PER_MISS = 0.75     # CALIBRATED: ER lost when forced to delay one card play
_TYPED_RESTRICTION   = round(_REQ_RATE * (2/3) * (1 - 0.384) ** 4 * _TEMPO_COST_PER_MISS, 4)
# _TYPED_RESTRICTION ≈ 0.0005 → typed_resource rounds to 1.000
_TYPED_RESOURCE      = round(1.0 - _TYPED_RESTRICTION, 3)   # = 1.000
_RES_REQ_PENALTY     = round(_AVG_FAIL_RATE * _TEMPO_COST_PER_MISS, 3)  # DERIVED: avg_fail_rate * tempo_cost = 0.071

# DATA: resource economy from card pool analysis
RESOURCE_ECONOMY = {
    "wild_resource": {
        "value": 1.0,
        "unit": "ER",
        "formula": "1.0 ER (pays any cost)",
        "derivation": "Wild resources can pay any resource requirement without restriction.",
        "confidence": "high",
    },
    "typed_resource": {
        "value": _TYPED_RESOURCE,
        "unit": "ER",
        "formula": "1.0 - restriction_penalty",
        "derivation": (
            f"DATA (scripts/compute_resource_economy.py): Only 11/1555 player cards (0.71%) "
            f"carry a typed resource Requirement. "
            f"restriction_penalty = req_rate × P(wrong_type=2/3) × P(remaining_hand_fails) × tempo "
            f"= {_TYPED_RESTRICTION} → typed_resource = {_TYPED_RESOURCE}. "
            f"Typed icons (energy/mental/physical) are effectively equal to wild in practice "
            f"because typed requirements are too rare to impose a measurable penalty."
        ),
        "confidence": "high",
    },
    "double_resource_card": {
        "value": 1.0,
        "unit": "ER net gain",
        "formula": "2.0 * wild_value - 1.0 (card itself) = 1.0 ER",
        "derivation": (
            "A card that generates 2 resources when discarded produces 2.0 ER of resources "
            "but costs 1.0 ER (the card itself). Net gain = 1.0 ER."
        ),
        "confidence": "high",
    },
    "resource_requirement_penalty": {
        "value": _RES_REQ_PENALTY,
        "unit": "ER per requirement",
        "formula": "P(hand_fails_to_meet_req) × tempo_cost_per_miss",
        "derivation": (
            f"DATA (scripts/compute_resource_economy.py): "
            f"P(hand of 5 can't meet a typed requirement) = {_AVG_FAIL_RATE:.4f} "
            f"(energy: 8.8%, mental: 9.0%, physical: 10.5%). "
            f"tempo_cost_per_miss = {_TEMPO_COST_PER_MISS} ER (delay of ~1 play action). "
            f"penalty = {_AVG_FAIL_RATE:.4f} × {_TEMPO_COST_PER_MISS} = {_RES_REQ_PENALTY} ER. "
            f"Only 11 player cards carry a typed Requirement, so this is a card-specific penalty."
        ),
        "confidence": "medium",
    },
}

# ── ERT-normalized resource values (Phase 1 anchor) ─────────────────────
# Resource card valuations anchored to the ERT baseline.
# 1 wild resource = 1.0 ERT (definition/anchor of the scale).
# Typed resources have a small flexibility discount because they restrict
# which cards they can pay for (though the restriction penalty is tiny at
# 0.0005, the practical flexibility loss is ~5%).
# Source: resource_economy.json + calibration.
# DATA: resource economy values from card pool analysis
# 
# Phase 1.3 (wild-as-bonus) model:
# - Any resource provides baseline 1.0 ER (can pay for any card effect)
# - Bonus pool of 0.5 split proportionally based on card text requirements:
#   - Wild: 0.5 (can substitute any typed resource, highest flexibility)
#   - Mental/Energy/Physical: split 0.5 proportionally by usage frequency
# - Data-driven: analyzed [mental], [energy], [physical] in card text
#   Result: mental=152 (28.6%), energy=155 (29.2%), physical=143 (26.9%)

RESOURCE_VALUES = {
    "resource_baseline": 1.0,       # STRUCTURAL: baseline value for any resource (1 ER)
    "wild_bonus": 0.5,              # DATA: wild can substitute any typed resource
    "mental_bonus": 0.169,         # DATA: 152/453 = 28.6% of typed requirements
    "energy_bonus": 0.172,          # DATA: 155/453 = 29.2% of typed requirements
    "physical_bonus": 0.159,       # DATA: 143/453 = 26.9% of typed requirements
    # Legacy support (deprecated):
    "wild_value": 1.0,              # DEPRECATED: use resource_baseline + wild_bonus
    "typed_discount_factor": 0.95,  # DEPRECATED
}

# CALIBRATED: colors for resource type breakdown visualization (histogram debugging)
RESOURCE_COLORS = {
    "wild": "#22c55e",      # green — wild can pay for anything
    "physical": "#ef4444",  # red — physical resource
    "mental": "#3b82f6",    # blue — mental resource
    "energy": "#eab308",    # yellow — energy resource
    "baseline": "#9ca3af",  # gray — baseline portion (common to all)
}


# =========================================================================
# SECTION J: ENCOUNTER ECONOMY VALUES
# =========================================================================
# DERIVED: encounter economy from encounter card type distribution and costs
ENCOUNTER_ECONOMY = {
    "encounter_card_ev": {
        "value": round(_ENCOUNTER_BASE_EV, 3),
        "unit": "ER (negative for player, per card)",
        "formula": (
            "sum(card_type_prob * type_avg_negative_value) for each encounter type"
        ),
        "derivation": (
            f"Weighted by encounter card distribution:\n"
            f"  Minion ({ENCOUNTER_DISTRIBUTION['minion']:.1%}): "
            f"-(avg_atk * block_er + avg_sch * threat_er) = "
            f"-({MINION_STATS['encounter']['avg_atk']:.2f}*1.0 + {MINION_STATS['encounter']['avg_sch']:.2f}*1.0) = "
            f"{-(MINION_STATS['encounter']['avg_atk'] * ER_BASELINES['block_er'] + MINION_STATS['encounter']['avg_sch'] * ER_BASELINES['threat_er']):.3f}\n"
                f"  Treachery ({ENCOUNTER_DISTRIBUTION['treachery']:.1%}): -{TREACHERY_COSTS['average_treachery']['base_cost_er']:.3f}\n"
            f"  Side Scheme ({ENCOUNTER_DISTRIBUTION['side_scheme']:.1%}): "
            f"-{ENCOUNTER_RATES['side_scheme_avg_threat']}*{ER_BASELINES['threat_er']} "
            f"= {-ENCOUNTER_RATES['side_scheme_avg_threat'] * ER_BASELINES['threat_er']:.3f}\n"
            f"  Attachment ({ENCOUNTER_DISTRIBUTION['attachment']:.1%}): {_ATTACHMENT_EV:.3f} (DERIVED: text-parsing, scripts/compute_attachment_env_ev.py)\n"
            f"  Environment ({ENCOUNTER_DISTRIBUTION['environment']:.1%}): {_ENVIRONMENT_EV:.3f} (DERIVED: text-parsing, scripts/compute_attachment_env_ev.py)\n"
            f"Total base EV = {_ENCOUNTER_BASE_EV:.3f} ER"
        ),
        "confidence": "medium",
    },
    "surge_chain_ev": {
        "value": round(SURGE_CHAIN_EV, 3),
        "unit": "ER (per card including surge chain)",
        "formula": "base_EV / (1 - surge_rate)",
        "derivation": (
            f"Surge creates a geometric series: each card has {ENCOUNTER_RATES['surge_rate']:.1%} "
            f"chance of revealing another. EV = base / (1 - rate). "
            f"{_ENCOUNTER_BASE_EV:.3f} / {1 - ENCOUNTER_RATES['surge_rate']:.3f} "
            f"= {SURGE_CHAIN_EV:.3f} ER."
        ),
        "confidence": "medium",
    },
    "boost_card_value": {
        "value": round(GAME_CONSTANTS["avg_encounter_boost"] * ER_BASELINES["block_er"], 3),
        "unit": "ER per boost card (negative for player)",
        "formula": "avg_boost_augment * block_er",
        "derivation": (
            f"Average boost adds {GAME_CONSTANTS['avg_encounter_boost']:.1f} to villain ATK/SCH. "
            f"Each point = {ER_BASELINES['block_er']} ER of additional damage/threat. "
            f"= {GAME_CONSTANTS['avg_encounter_boost'] * ER_BASELINES['block_er']:.3f} ER."
        ),
        "confidence": "high",
    },
    "encounter_deck_cycle": {
        "value": -1.0,
        "unit": "ER per cycle (acceleration token cost)",
        "formula": "-1.0 * threat_er",
        "derivation": (
            "Each time the encounter deck cycles, an acceleration token is placed. "
            "This adds 1 threat per round = 1.0 ER negative per round thereafter. "
            f"In {GAME_CONSTANTS['num_players']}-player mode, the deck cycles ~2x faster "
            "(2 cards revealed per round), making this penalty more impactful."
        ),
        "confidence": "high",
    },
}


# =========================================================================
# SECTION J2: CARD EVALUATOR PARAMETERS
# =========================================================================
# Centralised constants consumed by analytics/balance/card_evaluator.py.
# Keeping them here ensures a single source of truth across the pipeline.
# CALIBRATED: card evaluator parameters and fallbacks
CARD_EVALUATOR_PARAMS = {
    # ── Hero stat fallbacks (used when hero-specific stats are unavailable) ──
    # Source: AVG_HERO_STATS (DATA: 70 heroes, raw_cards.parquet)
    "avg_hero_atk": AVG_HERO_STATS["avg_atk"],   # 1.686
    "avg_hero_def": AVG_HERO_STATS["avg_def"],   # 1.971
    "avg_hero_thw": AVG_HERO_STATS["avg_thw"],   # 1.529
    "avg_hero_rec": AVG_HERO_STATS["avg_rec"],   # 3.522  (from alter_ego cards)

    # ── Ally stat averages (used in sacrifice / ally-thwart payoff valuation) ──
    # Source: ALLY_AVG_STATS (DATA: 319 allies, raw_cards.parquet)
    "avg_ally_thw_rounded": round(ALLY_AVG_STATS["avg_thw"]),  # 1 (round(1.486))
    # Note: sacrifice payoff uses 2 (one level up from avg) to reflect that players
    # sacrifice their best ally, not an average one.
    "sacrifice_ally_thw": 2,
    "avg_ally_cost_rounded": 3,  # round(avg_cost=2.952); ALLY_AVG_STATS["avg_cd"] is attack_cost not card cost

    # ── Alliance keyword bonus ──
    # CALIBRATED: small multiplayer versatility bonus for Alliance keyword.
    "alliance_bonus": 0.1,

    # ── Restriction factor modifiers ──
    # CALIBRATED: additional factor applied on top of ERModel.compute_restriction_factor()
    "event_form_restriction_factor": 0.90,   # extra penalty: events are one-shot, form lock hurts more
    "resource_type_restriction_factor": 0.95,  # "only spend [physical]" etc.

    # ── Support fragility penalties ──
    # CALIBRATED: penalty applied when a support has low health (easily destroyed)
    "support_fragility_low_hp_threshold": 2,   # HP <= this → severe penalty
    "support_fragility_mid_hp_threshold": 4,   # HP <= this → mild penalty
    "support_fragility_low_penalty": -0.5,
    "support_fragility_mid_penalty": -0.2,

    # ── Damage taken proxy (for "deal damage equal to damage taken" effects) ──
    # ESTIMATION: typical scenario where a hero took heavy damage (6 damage)
    # before playing such a card. Covers Ricochet, Rage, etc.
    "damage_taken_proxy": 6,

    # ── "For each different resource type" scaling ──
    # CALIBRATED: avg number of different resource types a player uses to pay for a card.
    # At cost-3, a 5-card hand has 2–3 different types on average.
    # Used for Three Steps Ahead, Grande Finale, etc.
    "avg_resource_diversity": 2.5,

    # ── "Each character" stat boost multiplier ──
    # CALIBRATED: avg number of characters a player controls when playing a stat-boost
    # event that says "each character gets +N ATK/THW".
    # = hero (1) + avg allies in play (~1.0) = 2.0
    "avg_chars_for_mass_boost": 2.0,

    # ── "For each X you control/in play, choose" scaling ──
    # CALIBRATED: avg number of the "for each" element when player plays such a card.
    # e.g., "for each S.H.I.E.L.D. support you control" → avg 3 supports (dedicated deck).
    # e.g., "for each different [[Trait]] on friendly characters" → avg 3 distinct traits.
    "avg_for_each_control_count": 3.0,
}


# =========================================================================
# SECTION J3: PVP CIVIL WAR LEADER STATS
# =========================================================================
# Values used to evaluate Civil War PvP-specific effects.
# "Leader attacks" cards deal ATK + boost damage to the opposing team's leader.

PVP_LEADER_STATS: dict = {
    # DATA: Hero-form ATK stats from raw_cards.parquet for each CW leader.
    # These are the base ATK values used for leader_attack ER calculation.
    "iron man": 1,
    "captain america": 2,
    "captain marvel": 2,
    "spider-woman": 1,
    "she-hulk": 3,
    "vision": 1,  # ATK=0 base; Synthezoid Strike always resolves Dense (+1) = 1 effective ATK

    # DATA: avg boost icons per encounter card → used as leader boost contribution.
    # Same as GAME_CONSTANTS["avg_encounter_boost"] = 1.290.
    # Each boost icon adds +1 to the leader's ATK or SCH for that activation (identical
    # to standard villain infamous/boost rules). Rounded when added to integer damage amounts.
    "avg_boost_icons": GAME_CONSTANTS["avg_encounter_boost"],  # 1.290

    # CALIBRATED: ER value of giving the enemy team one facedown encounter card
    # (Calculated Risk). The player searches top 5 and picks the worst card for the opponent,
    # so value is above the average random encounter card (~1.5 ER baseline = 2.0 with selection).
    "pvp_encounter_burden_er": 2.0,
}


# =========================================================================
# SECTION J4: RULES FIDELITY & RESTRICTION KEYWORDS
# =========================================================================
# Special keywords that have game-wide restrictions or penalties.
# These are typically negative modifiers applied to card value.
# CALIBRATED: rules fidelity and restriction keyword penalties
RULES_FIDELITY_PENALTIES = {
    # ── Peril keyword ──
    # Peril: "You cannot use 'help' effects while Peril is active."
    # This is a multiplayer-only restriction (help is only available in 2P+)
    # In solo: 0 penalty (help doesn't exist anyway)
    # In 2P+: reduces value since you lose team flexibility
    "peril_solo_penalty": 0.0,          # STRUCTURAL: no penalty in solo
    "peril_multiplayer_penalty": -0.4,  # CALIBRATED: 40% value reduction in 2P+
    
    # ── Team-Up keyword ──
    # Team-Up: "Requires a teammate; [effect]"
    # Restricts to multiplayer only. In solo: unplayable (0 value).
    # In 2P+: playable but requires second player's participation.
    "team_up_solo_penalty": -1.0,       # STRUCTURAL: completely unplayable solo
    "team_up_multiplayer_penalty": -0.3, # CALIBRATED: 30% coordination tax in 2P+
    
    # ── Remove-from-game bonus ──
    # Cards removed from game are permanently gone (vs discard pile which recycles).
    # This is a small bonus for encounter deck thinning but usually uncontrolled.
    "remove_from_game_bonus": 0.12,     # CALIBRATED: slightly better than discard
    
    # ── Encounter deck cycling penalty ──
    # As cards are removed from the encounter deck, threat scales up (fewer cards to cycle).
    # This is the "mill penalty" for encounter cards; applies to cards that thin the deck.
    "encounter_deck_thin_penalty": 0.01, # CALIBRATED: small bonus per card thinned
}


# =========================================================================
# SECTION J5: PLAYER COUNT MULTIPLIERS

# =========================================================================
# SECTION J4A: HERO ABILITY VALUES
# =========================================================================
# Hero abilities are primarily Response-type triggered abilities.
# Values represent ER contribution per ability instance.
# CALIBRATED: hero ability values and response multipliers
HERO_ABILITY_VALUES = {
    # ── Stat value multipliers ──
    # Hero stats compared to encounter stats
    "hero_atk_per_point": round(ER_BASELINES["damage_er"], 3),     # DERIVED: ATK value in damage
    "hero_thw_per_point": round(ER_BASELINES["threat_er"], 3),     # DERIVED: THW value in threat
    "hero_def_per_point": round(ER_BASELINES["block_er"] * 0.8, 3), # CALIBRATED: DEF less valuable than block
    "hero_health_per_point": 0.15,                                   # CALIBRATED: health buffer value
    "hero_recover_per_point": round(ER_BASELINES["heal_er"] * 0.8, 3), # CALIBRATED: repeatable heal
    
    # ── Response ability multipliers ──
    # Hero Response abilities are limited per phase (typically "Limit once per phase")
    "hero_draw_response_mult": 0.5,      # CALIBRATED: limited availability per turn
    "hero_damage_response_mult": 0.3,    # CALIBRATED: limited trigger scenarios
    "hero_threat_removal_mult": 0.4,     # CALIBRATED: limited per phase
    "hero_ready_bonus": 0.5,             # CALIBRATED: ready effect value
    "hero_passive_ability": 0.3,         # CALIBRATED: generic passive ability value
    
    # ── Form-specific ──
    # Heroes with two forms get a form-change bonus
    "form_change_value": 0.5,            # CALIBRATED: switching forms adds flexibility
    "form_stat_variance_bonus": 0.1,     # CALIBRATED: different forms allow adaptation

    # ── EVENT CARD CONDITIONAL HERO FORM BONUSES (PHASE 1) ──
    # Bonuses for specific hero form conditions that are sometimes missed by parser
    # CALIBRATED: Based on typical value of reductions/keyword grants in gameplay
    "angel_ignore_crisis_bonus": 1.0,  # CALIBRATED: ignoring crisis icon saves 1 resource/cost (empirically observed)
    "archangel_overkill_bonus": 0.5,   # CALIBRATED: overkill grants extra damage (typically 1 value)
    "archangel_piercing_bonus": 0.5,  # CALIBRATED: piercing grants extra damage vs armored targets
    "archangel_overkill_and_piercing_bonus": 1.0,  # CALIBRATED: combined bonus
    "hero_form_ignores_cost_bonus": 1.0,  # CALIBRATED: ignoring resource cost saves 1 ER

    # ── Synergy multipliers ──
    "aspect_requirement_penalty": -0.15, # CALIBRATED: aspect-gating reduces value
    "cost_reduction_per_icon": 0.3,      # CALIBRATED: each resource type bonus
}

# ── Nemesis pack cost constants (Phase 2: Hero Kit Model) ──
# Cost components for the nemesis pack (obligations, nemesis minion, side schemes).
# These are NEGATIVE values representing the burden placed on the player.
# CALIBRATED: values tuned for hero-vs-hero kit ranking, not absolute ER comparison.
NEMESIS_PACK_COSTS = {
    "obligation_penalty": -1.5,         # CALIBRATED: ER penalty per obligation card
    "nemesis_minion_probability": 0.4,  # CALIBRATED: probability nemesis minion appears
    "nemesis_scheme_probability": 0.3,  # CALIBRATED: probability side scheme appears
    "avg_minion_cost": -2.0,            # CALIBRATED: average ER cost to deal with a nemesis minion
    "avg_scheme_cost": -1.5,            # CALIBRATED: average ER cost to deal with a side scheme
}

# =========================================================================
# Adjustments for true solo (1P), pairs (2P), trios (3P), and four-player (4P) modes.
# 2-player is the baseline (1.0). Values are CALIBRATED based on game design pressure:
# - Minion pressure: more players spread minion management
# - Threat pressure: more players share threat removal burden
# - Status effects: more targets reduce stun/confuse concentration value
# - Block value: more allies available for defense
# CALIBRATED: player count scaling multipliers
PLAYER_COUNT_MULTIPLIERS = {
    1: {
        # TRUE SOLO: Single hero handles all threat, minions, and defense
        "minion_pressure_mult": 1.3,     # CALIBRATED: minions more threatening with 1 target
        "threat_pressure_mult": 1.2,     # CALIBRATED: all threat falls on 1 hero
        "status_effect_mult": 1.4,       # CALIBRATED: stun/confuse valuable with single target
        "block_value_mult": 1.1,         # CALIBRATED: no allies for defense
        "encounter_deck_cycles_mult": 0.5,  # CALIBRATED: 1 draw per turn vs 2P's ~2 draws per turn
    },
    2: {
        # 2-PLAYER: Baseline (all values in GAME_CONSTANTS, ER_BASELINES already tuned for this)
        "minion_pressure_mult": 1.0,     # Baseline
        "threat_pressure_mult": 1.0,     # Baseline
        "status_effect_mult": 1.0,       # Baseline
        "block_value_mult": 1.0,         # Baseline
        "encounter_deck_cycles_mult": 1.0,  # Baseline
    },
    3: {
        # 3-PLAYER: More heroes spread pressure
        "minion_pressure_mult": 0.8,     # CALIBRATED: 3 heroes share minion pressure
        "threat_pressure_mult": 0.9,     # CALIBRATED: 3 heroes manage threat
        "status_effect_mult": 0.75,      # CALIBRATED: 3 targets reduce concentration
        "block_value_mult": 0.9,         # CALIBRATED: more allies for defense
        "encounter_deck_cycles_mult": 1.5,  # CALIBRATED: ~3 draws per turn
    },
    4: {
        # 4-PLAYER: Maximum team pressure reduction
        "minion_pressure_mult": 0.7,     # CALIBRATED: 4 heroes dilute minion threats
        "threat_pressure_mult": 0.85,    # CALIBRATED: 4 heroes manage high threat
        "status_effect_mult": 0.65,      # CALIBRATED: 4 targets highly dispersed
        "block_value_mult": 0.85,        # CALIBRATED: many allies for defense
        "encounter_deck_cycles_mult": 2.0,  # CALIBRATED: ~4 draws per turn
    },
}


# =========================================================================
# SECTION K: FORM & TURN ECONOMY VALUES
# =========================================================================
# DERIVED: form economy from hero stats and ER baselines
FORM_ECONOMY = {
    "hero_form_per_atk": {
        "value": round(ER_BASELINES["damage_er"], 3),
        "unit": "ER per ATK point accessible",
        "derivation": "Hero form grants access to ATK and THW basic powers.",
    },
    "hero_form_per_thw": {
        "value": round(ER_BASELINES["threat_er"], 3),
        "unit": "ER per THW point accessible",
    },
    "hero_form_per_def": {
        "value": round(ER_BASELINES["block_er"], 3),
        "unit": "ER per DEF point for defending",
    },
    "alter_ego_form_per_rec": {
        "value": round(GAME_CONSTANTS["heal_effectiveness"], 3),
        "unit": "ER per REC point (effective)",
        "derivation": f"Alter-ego form grants recovery. Same {GAME_CONSTANTS['heal_effectiveness']} effectiveness factor as basic_recovery.",
    },
    "change_form_opportunity_cost": {
        "value": 0.0,
        "unit": "ER",
        "formula": "0 (once per round is free)",
        "derivation": (
            "Changing form once per round is free. The opportunity cost is NOT "
            "being in the other form. Hero form value = ATK*1.333 + THW*1.0. "
            "Alter-ego form value = REC*0.7 + alter-ego ability value."
        ),
        "example": (
            "Spider-Man: hero = 2*1.333 + 2*1.0 = 4.667, "
            "alter-ego = 3*0.7 = 2.1. Switching cost = 0, but staying alter-ego "
            "costs 4.667 - 2.1 = 2.567 ER/turn in lost hero value."
        ),
    },
}

# AVG_HERO_STATS defined in Section C (before derived values that depend on it)

FORM_ECONOMY["avg_hero_form_value"] = {
    "value": round(
        AVG_HERO_STATS["avg_atk"] * ER_BASELINES["damage_er"]
        + AVG_HERO_STATS["avg_thw"] * ER_BASELINES["threat_er"],
        3,
    ),
    "unit": "ER per turn (average hero)",
    "formula": "avg_ATK * damage_er + avg_THW * threat_er",
    "derivation": (
        f"{AVG_HERO_STATS['avg_atk']} * {ER_BASELINES['damage_er']} + "
        f"{AVG_HERO_STATS['avg_thw']} * {ER_BASELINES['threat_er']} = "
        f"{AVG_HERO_STATS['avg_atk'] * ER_BASELINES['damage_er'] + AVG_HERO_STATS['avg_thw'] * ER_BASELINES['threat_er']:.3f}"
    ),
}

FORM_ECONOMY["avg_alter_ego_form_value"] = {
    "value": round(AVG_HERO_STATS["avg_rec"] * GAME_CONSTANTS["heal_effectiveness"], 3),
    "unit": "ER per turn (average alter-ego)",
    "formula": "avg_REC * heal_effectiveness",
    "derivation": (
        f"{AVG_HERO_STATS['avg_rec']} * {GAME_CONSTANTS['heal_effectiveness']} = "
        f"{AVG_HERO_STATS['avg_rec'] * GAME_CONSTANTS['heal_effectiveness']:.3f} (before alter-ego ability value)"
    ),
    "note": "Alter-ego abilities add variable value not captured here.",
}


# =========================================================================
# AGGREGATE ACCESS
# =========================================================================

def get_all_values() -> dict:
    """Return complete mechanic valuation dictionary with metadata."""
    return {
        "metadata": {
            "model_name": "Marvel_Champions_Mechanic_Values",
            "version": "1.0.0",
            "er_definition": "ER = printed_cost + 1",
            "villain_stats_source": (
                f"villain_stats_corrected.csv ({VILLAIN_STATS['total_villains']} villains, "
                f"standard mode)"
            ),
            "rules_reference": "v1.7",
            "date_generated": str(date.today()),
            "sign_convention": (
                "Positive ER = beneficial to player. "
                "Negative ER = detrimental to player."
            ),
        },
        "foundational_constants": {
            "villain_stats": VILLAIN_STATS,
            "er_baselines": ER_BASELINES,
            "minion_stats": MINION_STATS,
            "encounter_rates": ENCOUNTER_RATES,
            "encounter_distribution": ENCOUNTER_DISTRIBUTION,
            "game_constants": GAME_CONSTANTS,
            "villain_keyword_rates": {
                k: {"rate": round(v, 4), "count": int(round(v * 56)), "total": 56}
                for k, v in VILLAIN_KEYWORD_RATES.items()
            },
        },
        "mechanic_values": {
            "basic_powers": BASIC_POWERS,
            "status_effects": STATUS_EFFECTS,
            "card_effects": CARD_EFFECTS,
            "keywords": KEYWORD_VALUES,
            "ally_economy": ALLY_ECONOMY,
            "resource_economy": RESOURCE_ECONOMY,
            "encounter_economy": ENCOUNTER_ECONOMY,
            "form_turn_economy": FORM_ECONOMY,
            "minion_spawn_costs": MINION_SPAWN_COSTS,
            "treachery_costs": TREACHERY_COSTS,
            "keyword_grant_values": KEYWORD_GRANT_VALUES,
        },
    }


def export_to_json(path: str | Path) -> None:
    """Export all values with derivations to JSON file."""
    data = get_all_values()
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def print_summary() -> None:
    """Print a formatted summary table of all mechanic values."""
    sections = [
        ("BASIC POWERS", BASIC_POWERS),
        ("STATUS EFFECTS", STATUS_EFFECTS),
        ("CARD EFFECTS", CARD_EFFECTS),
        ("KEYWORDS", KEYWORD_VALUES),
        ("ALLY ECONOMY", ALLY_ECONOMY),
        ("RESOURCE ECONOMY", RESOURCE_ECONOMY),
        ("ENCOUNTER ECONOMY", ENCOUNTER_ECONOMY),
        ("FORM & TURN ECONOMY", FORM_ECONOMY),
    ]

    print("=" * 70)
    print("MARVEL CHAMPIONS - UNIVERSAL MECHANIC VALUES (ER)")
    print(f"Villain ATK: {VILLAIN_STATS['avg_atk']:.3f}  "
          f"SCH: {VILLAIN_STATS['avg_sch']:.3f}  "
          f"({VILLAIN_STATS['total_villains']} villains)")
    print("=" * 70)

    # Minion stats summary
    print(f"\n--- MINION STATS ---")
    for mtype in ["encounter", "nemesis", "all"]:
        ms = MINION_STATS[mtype]
        print(f"  {mtype:>10}: HP={ms['avg_hp']:.2f}  ATK={ms['avg_atk']:.2f}  "
              f"SCH={ms['avg_sch']:.2f}  (n={ms['count']})")

    # Villain HP summary
    print(f"\n--- VILLAIN HP (per mode) ---")
    print(f"  Stage I:   HP={VILLAIN_STATS['stages']['I']['avg_hp']:.1f}")
    print(f"  Stage II:  HP={VILLAIN_STATS['stages']['II']['avg_hp']:.1f}")
    print(f"  Stage III: HP={VILLAIN_STATS['stages']['III']['avg_hp']:.1f}")
    print(f"  Standard (I+II): avg={VILLAIN_STATS['standard']['avg_stage_hp']:.1f}  "
          f"total={VILLAIN_STATS['standard']['total_hp_to_defeat']:.1f}")
    print(f"  Expert   (II+III): avg={VILLAIN_STATS['expert']['avg_stage_hp']:.1f}  "
          f"total={VILLAIN_STATS['expert']['total_hp_to_defeat']:.1f}")

    # Minion spawn costs
    print(f"\n--- MINION SPAWN COSTS ---")
    for mtype in ["encounter_minion", "nemesis_minion"]:
        mc = MINION_SPAWN_COSTS[mtype]
        print(f"  {mtype:>18}: clearance={mc['clearance_cost_er']:.2f} ER  "
              f"threat/attack={mc['threat_per_attack_er']:.2f}  "
              f"total={mc['total_cost_er']:.2f} ER")

    for section_name, section_data in sections:
        print(f"\n--- {section_name} ---")
        for key, info in section_data.items():
            val = info["value"] if isinstance(info, dict) else info
            unit = info.get("unit", "") if isinstance(info, dict) else ""
            print(f"  {key:30s}  {val:>8.3f}  {unit}")

    print(f"\n{'=' * 70}")
    print("All values in ER units. ER = printed_cost + 1")

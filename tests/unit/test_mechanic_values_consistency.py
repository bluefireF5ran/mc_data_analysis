"""
test_mechanic_values_consistency.py

Phase 10.1 — Consistency tests for analytics/core/mechanic_values.py.

Three categories:
  1. DERIVED invariants: computed values must equal their stated formulas.
  2. DATA freshness: DATA-tagged values must match foundational_stats.json (±1%).
  3. Structural invariants: distributions sum to 1, rates in [0,1], etc.

Run with: python -m pytest tests/test_mechanic_values_consistency.py -v
"""
import json
import math
from pathlib import Path
import pytest

import mcda.analytics.core.mechanic_values as mv

FIXTURES_PATH = Path("data/processed/foundational_stats.json")
TOL = 1e-6   # exact formula match tolerance
DATA_TOL = 0.01  # ±1% tolerance for DATA values vs pipeline


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def approx(expected, abs_tol=TOL):
    return pytest.approx(expected, abs=abs_tol)


def load_foundational() -> dict:
    if not FIXTURES_PATH.exists():
        pytest.skip("foundational_stats.json not found — run scripts/compute/compute_foundational_stats.py first")
    with open(FIXTURES_PATH) as f:
        return json.load(f)


ER_BASELINES_PATH = Path("data/processed/er_baselines.json")


def load_er_baselines() -> dict:
    if not ER_BASELINES_PATH.exists():
        pytest.skip("er_baselines.json not found — run scripts/compute/compute_er_baselines.py first")
    with open(ER_BASELINES_PATH) as f:
        return json.load(f)


# ===========================================================================
# 1. DERIVED INVARIANTS
# ===========================================================================

class TestDerivedInvariants:

    def test_stun_keyword_factor(self):
        """STUN_KEYWORD_FACTOR = normal*1.0 + steady*0.5 + stalwart*0.0"""
        kw = mv.VILLAIN_KEYWORD_RATES
        normal = 1.0 - kw["stalwart"] - kw["steady"]
        expected = normal * 1.0 + kw["steady"] * 0.5 + kw["stalwart"] * 0.0
        assert mv.STUN_KEYWORD_FACTOR == approx(expected)

    def test_confuse_keyword_factor_equals_stun(self):
        """CONFUSE_KEYWORD_FACTOR uses same keyword structure as STUN."""
        assert mv.CONFUSE_KEYWORD_FACTOR == approx(mv.STUN_KEYWORD_FACTOR)

    def test_tough_piercing_factor(self):
        """TOUGH_PIERCING_FACTOR = 1 - piercing_rate"""
        expected = 1.0 - mv.VILLAIN_KEYWORD_RATES["piercing"]
        assert mv.TOUGH_PIERCING_FACTOR == approx(expected)

    def test_overkill_factor(self):
        """OVERKILL_FACTOR = 1 - overkill_rate"""
        expected = 1.0 - mv.VILLAIN_KEYWORD_RATES["overkill"]
        assert mv.OVERKILL_FACTOR == approx(expected)

    def test_block_full_attack(self):
        """BLOCK_FULL_ATTACK = avg_atk * prevent_er"""
        expected = mv.VILLAIN_STATS["avg_atk"] * mv.ER_BASELINES["prevent_er"]
        assert mv.BLOCK_FULL_ATTACK == approx(expected)

    def test_ready_value(self):
        """READY_VALUE = (avg_atk*damage_er + avg_thw*threat_er) / 2"""
        expected = (
            mv.AVG_HERO_STATS["avg_atk"] * mv.ER_BASELINES["damage_er"]
            + mv.AVG_HERO_STATS["avg_thw"] * mv.ER_BASELINES["threat_er"]
        ) / 2
        assert mv.READY_VALUE == approx(expected, abs_tol=1e-4)

    def test_stun_value(self):
        """STUN_VALUE = avg_atk * prevent_er * STUN_KEYWORD_FACTOR"""
        expected = (
            mv.VILLAIN_STATS["avg_atk"]
            * mv.ER_BASELINES["prevent_er"]
            * mv.STUN_KEYWORD_FACTOR
        )
        assert mv.STUN_VALUE == approx(expected)

    def test_confuse_value(self):
        """CONFUSE_VALUE = avg_sch * threat_er * CONFUSE_KEYWORD_FACTOR"""
        expected = (
            mv.VILLAIN_STATS["avg_sch"]
            * mv.ER_BASELINES["threat_er"]
            * mv.CONFUSE_KEYWORD_FACTOR
        )
        assert mv.CONFUSE_VALUE == approx(expected)

    def test_tough_value(self):
        """TOUGH_VALUE = avg_atk * prevent_er * TOUGH_PIERCING_FACTOR"""
        expected = (
            mv.VILLAIN_STATS["avg_atk"]
            * mv.ER_BASELINES["prevent_er"]
            * mv.TOUGH_PIERCING_FACTOR
        )
        assert mv.TOUGH_VALUE == approx(expected)

    def test_encounter_minion_clearance_cost(self):
        """clearance_cost_er = avg_hp * damage_er"""
        enc = mv.MINION_SPAWN_COSTS["encounter_minion"]
        expected = mv.MINION_STATS["encounter"]["avg_hp"] * mv.ER_BASELINES["damage_er"]
        assert enc["clearance_cost_er"] == approx(round(expected, 3))

    def test_encounter_minion_total_cost(self):
        """total_cost_er = clearance_cost_er + threat_per_attack_er * expected_attacks"""
        enc = mv.MINION_SPAWN_COSTS["encounter_minion"]
        expected = enc["clearance_cost_er"] + enc["threat_per_attack_er"] * enc["expected_attacks"]
        assert enc["total_cost_er"] == approx(round(expected, 3))

    def test_nemesis_minion_clearance_cost(self):
        """nemesis clearance_cost_er = avg_hp * damage_er"""
        nem = mv.MINION_SPAWN_COSTS["nemesis_minion"]
        expected = mv.MINION_STATS["nemesis"]["avg_hp"] * mv.ER_BASELINES["damage_er"]
        assert nem["clearance_cost_er"] == approx(round(expected, 3))

    def test_treachery_surge_chain_cost(self):
        """surge_chain_cost_er = base_cost_er / (1 - surge_rate)"""
        t = mv.TREACHERY_COSTS["average_treachery"]
        expected = t["base_cost_er"] / (1.0 - mv.ENCOUNTER_RATES["surge_rate"])
        assert t["surge_chain_cost_er"] == approx(round(expected, 3))

    def test_expected_active_minions(self):
        """expected_active_minions = minion_fraction * 2 (two enc cards per round in 2P)"""
        expected = mv.ENCOUNTER_DISTRIBUTION["minion"] * 2
        assert mv.GAME_CONSTANTS["expected_active_minions"] == approx(expected, abs_tol=0.005)

    def test_villain_keyword_rates_sum(self):
        """stalwart + steady rates must not exceed 1.0 (disjoint categories)."""
        kw = mv.VILLAIN_KEYWORD_RATES
        assert kw["stalwart"] + kw["steady"] <= 1.0

    def test_villain_keyword_rates_range(self):
        """All villain keyword rates must be in [0, 1]."""
        for key, val in mv.VILLAIN_KEYWORD_RATES.items():
            assert 0.0 <= val <= 1.0, f"VILLAIN_KEYWORD_RATES[{key!r}] = {val} out of range"

    def test_ally_death_rate(self):
        """ALLY_ECONOMY death_rate = 1 / (avg_hp / avg_cd)"""
        death_rate_entry = mv.ALLY_ECONOMY.get("ally_death_rate")
        if death_rate_entry is None:
            pytest.skip("ally_death_rate not present in ALLY_ECONOMY")
        expected = round(1.0 / (mv.ALLY_AVG_STATS["avg_hp"] / mv.ALLY_AVG_STATS["avg_cd"]), 3)
        assert death_rate_entry["value"] == approx(expected)


# ===========================================================================
# 2. DATA FRESHNESS vs foundational_stats.json
# ===========================================================================

class TestDataFreshness:

    @pytest.fixture(scope="class")
    def stats(self):
        return load_foundational()

    def test_surge_rate(self, stats):
        computed = stats["encounter_rates"]["surge_rate"]
        assert mv.ENCOUNTER_RATES["surge_rate"] == pytest.approx(computed, rel=DATA_TOL), \
            f"surge_rate stale: mechanic_values={mv.ENCOUNTER_RATES['surge_rate']} vs computed={computed}"

    def test_side_scheme_avg_threat(self, stats):
        computed = stats["encounter_rates"]["side_scheme_avg_threat"]
        assert mv.ENCOUNTER_RATES["side_scheme_avg_threat"] == pytest.approx(computed, rel=DATA_TOL)

    def test_side_scheme_hinder_rate(self, stats):
        computed = stats["encounter_rates"]["side_scheme_hinder_rate"]
        assert mv.ENCOUNTER_RATES["side_scheme_hinder_rate"] == pytest.approx(computed, rel=DATA_TOL)

    def test_avg_encounter_boost(self, stats):
        computed = stats["encounter_rates"]["avg_encounter_boost"]
        assert mv.GAME_CONSTANTS["avg_encounter_boost"] == pytest.approx(computed, rel=DATA_TOL)

    def test_hero_avg_atk(self, stats):
        computed = stats["hero_stats"]["avg_atk"]
        assert mv.AVG_HERO_STATS["avg_atk"] == pytest.approx(computed, rel=DATA_TOL)

    def test_hero_avg_thw(self, stats):
        computed = stats["hero_stats"]["avg_thw"]
        assert mv.AVG_HERO_STATS["avg_thw"] == pytest.approx(computed, rel=DATA_TOL)

    def test_hero_avg_def(self, stats):
        computed = stats["hero_stats"]["avg_def"]
        assert mv.AVG_HERO_STATS["avg_def"] == pytest.approx(computed, rel=DATA_TOL)

    def test_alter_ego_avg_rec(self, stats):
        computed = stats["alter_ego_stats"]["avg_rec"]
        assert mv.AVG_HERO_STATS["avg_rec"] == pytest.approx(computed, rel=DATA_TOL)

    def test_ally_avg_hp(self, stats):
        computed = stats["ally_stats"]["avg_hp"]
        assert mv.ALLY_AVG_STATS["avg_hp"] == pytest.approx(computed, rel=DATA_TOL)

    def test_ally_avg_atk(self, stats):
        computed = stats["ally_stats"]["avg_atk"]
        assert mv.ALLY_AVG_STATS["avg_atk"] == pytest.approx(computed, rel=DATA_TOL)

    def test_ally_avg_thw(self, stats):
        computed = stats["ally_stats"]["avg_thw"]
        assert mv.ALLY_AVG_STATS["avg_thw"] == pytest.approx(computed, rel=DATA_TOL)

    def test_encounter_distribution_minion(self, stats):
        computed = stats["encounter_distribution"]["minion"]["fraction"]
        assert mv.ENCOUNTER_DISTRIBUTION["minion"] == pytest.approx(computed, rel=DATA_TOL)

    def test_encounter_distribution_treachery(self, stats):
        computed = stats["encounter_distribution"]["treachery"]["fraction"]
        assert mv.ENCOUNTER_DISTRIBUTION["treachery"] == pytest.approx(computed, rel=DATA_TOL)

    def test_villain_stalwart_rate(self, stats):
        computed = stats["villain_keyword_rates"]["stalwart"]["rate"]
        assert mv.VILLAIN_KEYWORD_RATES["stalwart"] == pytest.approx(computed, rel=DATA_TOL)

    def test_villain_steady_rate(self, stats):
        computed = stats["villain_keyword_rates"]["steady"]["rate"]
        assert mv.VILLAIN_KEYWORD_RATES["steady"] == pytest.approx(computed, rel=DATA_TOL)

    def test_minion_encounter_count(self, stats):
        computed = stats["minion_stats"]["encounter"]["expanded_count"]
        assert mv.MINION_STATS["encounter"]["count"] == computed

    def test_minion_nemesis_count(self, stats):
        computed = stats["minion_stats"]["nemesis"]["expanded_count"]
        assert mv.MINION_STATS["nemesis"]["count"] == computed


# ===========================================================================
# 2b. ER BASELINES FRESHNESS
# ===========================================================================

class TestERBaselinesFreshness:
    """Verify ER_BASELINES values in mechanic_values.py match er_baselines.json (±1%)."""

    @pytest.fixture(scope="class")
    def baselines(self):
        return load_er_baselines()

    def test_damage_er(self, baselines):
        computed = baselines["damage_er"]["value"]
        assert mv.ER_BASELINES["damage_er"] == pytest.approx(computed, rel=DATA_TOL), \
            f"damage_er stale: mv={mv.ER_BASELINES['damage_er']:.3f} vs computed={computed:.3f}"

    def test_threat_er(self, baselines):
        computed = baselines["threat_er"]["value"]
        assert mv.ER_BASELINES["threat_er"] == pytest.approx(computed, rel=DATA_TOL)

    def test_heal_er(self, baselines):
        computed = baselines["heal_er"]["value"]
        assert mv.ER_BASELINES["heal_er"] == pytest.approx(computed, rel=DATA_TOL)

    def test_block_er_equals_damage_er(self, baselines):
        """block_er must always equal damage_er (symmetric)."""
        assert mv.ER_BASELINES["block_er"] == mv.ER_BASELINES["damage_er"]

    def test_draw_er_is_one(self, baselines):
        """draw_er == 1.0 by definition."""
        assert mv.ER_BASELINES["draw_er"] == pytest.approx(1.0, abs=1e-9)

    def test_prevent_er_sample_size(self, baselines):
        """prevent_er is based on a small sample; flag if it drops below 5 events."""
        count = baselines["prevent_er"]["count"]
        assert count >= 5, f"prevent_er sample too small: {count} events"


# ===========================================================================
# 3. STRUCTURAL INVARIANTS
# ===========================================================================

class TestStructuralInvariants:

    def test_encounter_distribution_sums_to_one(self):
        """ENCOUNTER_DISTRIBUTION fractions must sum to approximately 1.0."""
        total = sum(mv.ENCOUNTER_DISTRIBUTION.values())
        assert total == pytest.approx(1.0, abs=0.02), \
            f"ENCOUNTER_DISTRIBUTION sums to {total:.4f}, expected ~1.0"

    def test_encounter_rates_in_range(self):
        """All ENCOUNTER_RATES values must be in [0, 1]."""
        rate_keys = ["surge_rate", "side_scheme_hinder_rate", "accel_rate",
                     "hazard_rate", "crisis_rate"]
        for k in rate_keys:
            v = mv.ENCOUNTER_RATES[k]
            assert 0.0 <= v <= 1.0, f"ENCOUNTER_RATES[{k!r}] = {v} out of [0,1]"

    def test_er_baselines_positive(self):
        """All ER_BASELINES values must be positive."""
        for k, v in mv.ER_BASELINES.items():
            assert v > 0.0, f"ER_BASELINES[{k!r}] = {v} is not positive"

    def test_block_er_equals_damage_er(self):
        """block_er and damage_er are equal (blocking = negating damage)."""
        assert mv.ER_BASELINES["block_er"] == mv.ER_BASELINES["damage_er"]

    def test_minion_stats_counts_positive(self):
        """Minion expanded counts must be positive."""
        assert mv.MINION_STATS["encounter"]["count"] > 0
        assert mv.MINION_STATS["nemesis"]["count"] > 0
        assert mv.MINION_STATS["all"]["count"] > 0

    def test_minion_all_count_is_encounter_plus_nemesis(self):
        """all count = encounter count + nemesis count"""
        expected = mv.MINION_STATS["encounter"]["count"] + mv.MINION_STATS["nemesis"]["count"]
        assert mv.MINION_STATS["all"]["count"] == expected

    def test_ally_avg_stats_positive(self):
        """All ALLY_AVG_STATS values must be positive."""
        for k, v in mv.ALLY_AVG_STATS.items():
            if k != "ally_limit":
                assert v > 0.0, f"ALLY_AVG_STATS[{k!r}] = {v}"

    def test_game_constants_heal_effectiveness_range(self):
        """heal_effectiveness must be in (0, 1]."""
        he = mv.GAME_CONSTANTS["heal_effectiveness"]
        assert 0.0 < he <= 1.0, f"heal_effectiveness = {he}"

    def test_villain_total_count(self):
        """total_villains must be 56."""
        assert mv.VILLAIN_STATS["total_villains"] == 56

    def test_stun_value_positive(self):
        """STUN_VALUE must be positive (average villain ATK > 0)."""
        assert mv.STUN_VALUE > 0.0

    def test_confuse_value_positive(self):
        """CONFUSE_VALUE must be positive (average villain SCH > 0)."""
        assert mv.CONFUSE_VALUE > 0.0

    def test_tough_value_positive(self):
        """TOUGH_VALUE must be positive."""
        assert mv.TOUGH_VALUE > 0.0

    def test_tough_le_block(self):
        """TOUGH_VALUE <= BLOCK_FULL_ATTACK (piercing reduces tough value)."""
        assert mv.TOUGH_VALUE <= mv.BLOCK_FULL_ATTACK

    def test_stun_le_block(self):
        """STUN_VALUE <= BLOCK_FULL_ATTACK (keyword penalties can only reduce)."""
        assert mv.STUN_VALUE <= mv.BLOCK_FULL_ATTACK

    def test_minion_spawn_costs_positive(self):
        """Minion spawn costs must be positive."""
        assert mv.MINION_SPAWN_COSTS["encounter_minion"]["total_cost_er"] > 0.0
        assert mv.MINION_SPAWN_COSTS["nemesis_minion"]["total_cost_er"] > 0.0

    def test_ready_value_positive(self):
        """READY_VALUE must be positive."""
        assert mv.READY_VALUE > 0.0

    def test_no_nan_in_er_baselines(self):
        """No NaN values in ER_BASELINES."""
        for k, v in mv.ER_BASELINES.items():
            assert not math.isnan(v), f"ER_BASELINES[{k!r}] is NaN"


# ===========================================================================
# 4. TIER THRESHOLD FRESHNESS
# ===========================================================================

TIER_THRESHOLDS_PATH = Path("data/processed/tier_thresholds.json")
TIER_ORDER = ["S+", "S", "A", "B", "C", "D", "E"]


def load_tier_thresholds() -> dict:
    if not TIER_THRESHOLDS_PATH.exists():
        pytest.skip("tier_thresholds.json not found — run scripts/compute/compute_tier_thresholds.py first")
    with open(TIER_THRESHOLDS_PATH) as f:
        return json.load(f)


class TestTierThresholdsFreshness:
    """Verify TIER_THRESHOLDS in mechanic_values.py match tier_thresholds.json (±1%)."""

    @pytest.fixture(scope="class")
    def tier_data(self):
        return load_tier_thresholds()

    def test_thresholds_loaded_from_file(self, tier_data):
        """TIER_THRESHOLDS must have been loaded from tier_thresholds.json, not the hardcoded fallback."""
        file_thr = tier_data["thresholds"]
        mv_thr = {t: th for t, th in mv.TIER_THRESHOLDS if th != float("-inf")}
        for tier in TIER_ORDER:
            assert mv_thr[tier] == pytest.approx(file_thr[tier], rel=0.01), \
                f"TIER_THRESHOLDS[{tier!r}] = {mv_thr[tier]:.3f} vs file={file_thr[tier]:.3f}"

    def test_tier_order_descending(self, tier_data):
        """Tier thresholds must be strictly descending (S+ > S > A > ...)."""
        thresholds = [th for _, th in mv.TIER_THRESHOLDS if th != float("-inf")]
        for i in range(len(thresholds) - 1):
            assert thresholds[i] > thresholds[i + 1], \
                f"Tier {mv.TIER_THRESHOLDS[i][0]} threshold not > {mv.TIER_THRESHOLDS[i+1][0]}"

    def test_f_tier_is_neg_inf(self, tier_data):
        """F tier must be float('-inf')."""
        f_thresh = next(th for t, th in mv.TIER_THRESHOLDS if t == "F")
        assert f_thresh == float("-inf")

    def test_median_card_is_c_tier(self, tier_data):
        """C threshold ≈ distribution median — should be ≤ mean."""
        c_thresh = next(th for t, th in mv.TIER_THRESHOLDS if t == "C")
        mean = tier_data["score_mean"]
        assert c_thresh <= mean * 1.10, \
            f"C threshold {c_thresh:.3f} is unexpectedly far above mean {mean:.3f}"

    def test_num_tiers(self, tier_data):
        """TIER_THRESHOLDS must define exactly 8 tiers (S+, S, A, B, C, D, E, F)."""
        assert len(mv.TIER_THRESHOLDS) == 8

    def test_tier_explanations_keys_match(self, tier_data):
        """TIER_EXPLANATIONS must have exactly the same keys as TIER_THRESHOLDS."""
        tier_names = {t for t, _ in mv.TIER_THRESHOLDS}
        assert set(mv.TIER_EXPLANATIONS.keys()) == tier_names

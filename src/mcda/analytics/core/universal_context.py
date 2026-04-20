"""
universal_context.py - Game-wide average contextual values for card evaluation.

Builds a ContextualValues object from mechanic_values.py constants instead of
per-villain data. Used by the Card Tiering Engine for universal card ratings.
"""
from mcda.analytics.core.villain_context import ContextualValues
from mcda.analytics.core import mechanic_values as mv


def build_universal_context() -> ContextualValues:
    """
    Create game-wide average contextual values from mechanic_values.py.

    These represent the "average villain" matchup — the expected value of each
    mechanic across all 56 villains, weighted by keyword rates.
    """
    expected_minions = mv.GAME_CONSTANTS["expected_active_minions"]
    surge_rate = mv.ENCOUNTER_RATES["surge_rate"]
    minion_atk = mv.MINION_STATS["encounter"]["avg_atk"]
    minion_sch = mv.MINION_STATS["encounter"]["avg_sch"]
    villain_sch = mv.VILLAIN_STATS["avg_sch"]

    return ContextualValues(
        # Core status values (game-wide averages with keyword rates baked in)
        # stun/tough = avg_atk * prevent_er * keyword_factor
        # confuse = avg_sch * threat_er * keyword_factor
        block=mv.BLOCK_FULL_ATTACK,
        stun=mv.STUN_VALUE,
        confuse=mv.CONFUSE_VALUE,
        tough=mv.TOUGH_VALUE,

        # ER baselines
        damage_er=mv.ER_BASELINES["damage_er"],       # 1.333
        threat_er=mv.ER_BASELINES["threat_er"],       # 1.0
        heal_er=mv.ER_BASELINES["heal_er"],           # 1.0

        # Pressure metrics (game-wide averages)
        minion_pressure=expected_minions * minion_atk,              # ~0.92
        surge_factor=1.0 / (1.0 - surge_rate),                     # ~1.17
        threat_pressure=villain_sch + expected_minions * minion_sch,  # ~1.78
        
        # Hero metrics (from AVG_HERO_STATS: average stats from all 67 heroes)
        hero_recovery=mv.AVG_HERO_STATS["avg_rec"],  # 3.52 HP
        hero_atk=mv.AVG_HERO_STATS["avg_atk"],       # 1.69
        hero_thw=mv.AVG_HERO_STATS["avg_thw"],       # 1.53
        hero_def=mv.AVG_HERO_STATS["avg_def"],       # 1.97
        
        # Hero boosted stats (expected stats after ability boosts)
        # For universal context: defaults to base stats (no specific hero)
        hero_atk_boosted=mv.AVG_HERO_STATS["avg_atk"],    # 1.69
        hero_thw_boosted=mv.AVG_HERO_STATS["avg_thw"],    # 1.53
        hero_def_boosted=mv.AVG_HERO_STATS["avg_def"],    # 1.97

        # No specific villain keywords (we're using averages)
        villain_stalwart=False,
        villain_steady=False,
        villain_piercing=False,
        villain_overkill=False,
    )

"""
Tests for PoolEffectBridge — structured effect evaluation from card_parser_full_pool.json.
"""
import pytest
import json

from mcda.analytics.balance.pool_effect_evaluator import PoolEffectBridge
from mcda.analytics.balance.text_parser import ParsedEffects


# ---------------------------------------------------------------------------
# Fixture: load pool once
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def bridge():
    b = PoolEffectBridge()
    b.load()
    return b


# ---------------------------------------------------------------------------
# Basic bridge functionality
# ---------------------------------------------------------------------------
class TestPoolEffectBridge:
    def test_loads_pool(self, bridge):
        assert bridge._loaded
        assert len(bridge._pool) > 1400
        assert len(bridge._by_name) > 1300

    def test_find_known_card(self, bridge):
        nick = bridge.find_card("Nick Fury")
        assert nick is not None
        assert nick["type"] == "ally"
        assert nick["cost"] == 4

    def test_find_unknown_card(self, bridge):
        assert bridge.find_card("Nonexistent Card Name 9999") is None

    def test_try_parse_known(self, bridge):
        parsed = bridge.try_parse_from_pool("Heroic Strike")
        assert parsed is not None
        assert isinstance(parsed, ParsedEffects)
        assert parsed.has_effects
        assert len(parsed.damage_amounts) > 0

    def test_try_parse_unknown(self, bridge):
        assert bridge.try_parse_from_pool("Fake Card") is None


# ---------------------------------------------------------------------------
# Effect type mapping tests
# ---------------------------------------------------------------------------
class TestEffectMappings:
    """Verify each effect type maps to correct ParsedEffects fields."""

    def test_damage_single(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "damage", "value": 6, "target": "villain", "trigger": "hero_action",
             "condition": None, "aoe": False}
        ])
        assert parsed.damage_amounts == [6]
        assert parsed.damage_target == "villain"
        assert not parsed.damage_is_aoe

    def test_damage_aoe(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "damage", "value": 3, "target": "each_enemy", "trigger": "hero_action",
             "condition": None, "aoe": True}
        ])
        assert parsed.damage_amounts == [3]
        assert parsed.damage_target == "each_enemy"
        assert parsed.damage_is_aoe

    def test_threat_removal(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "thwart", "value": 3, "target": "scheme", "trigger": "hero_action",
             "condition": None, "aoe": False}
        ])
        assert parsed.threat_amounts == [3]
        assert parsed.threat_target == "scheme"

    def test_stun_confuse_tough(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "stun", "value": 1, "target": "villain", "trigger": "hero_action",
             "condition": None, "aoe": False},
            {"type": "confuse", "value": 1, "target": "villain", "trigger": "hero_action",
             "condition": None, "aoe": False},
            {"type": "tough", "value": 1, "target": "hero", "trigger": "hero_action",
             "condition": None, "aoe": False},
        ])
        assert parsed.stun_count == 1
        assert parsed.stun_target == "villain"
        assert parsed.confuse_count == 1
        assert parsed.tough_count == 1
        assert parsed.tough_target == "hero"

    def test_heal(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "heal", "value": 3, "target": "hero", "trigger": "hero_action",
             "condition": None, "aoe": False}
        ])
        assert parsed.heal_amounts == [3]

    def test_draw(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "draw", "value": 2, "target": "player", "trigger": "hero_action",
             "condition": None, "aoe": False}
        ])
        assert parsed.draw_count == 2

    def test_ready(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "ready", "value": 1, "target": "hero", "trigger": "hero_action",
             "condition": None, "aoe": False}
        ])
        assert parsed.ready_target == "hero"
        assert parsed.ready_count == 1

    def test_search(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "search", "value": 1, "target": "player", "trigger": "action",
             "condition": None, "aoe": False}
        ])
        assert parsed.search_type == "player"

    def test_scout(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "scout", "value": 3, "target": "encounter_deck", "trigger": "action",
             "condition": None, "aoe": False}
        ])
        assert parsed.scout_cards_seen == 3

    def test_cancel_treachery(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "cancel", "value": 1, "target": "encounter_card", "trigger": "interrupt",
             "condition": None, "aoe": False}
        ])
        assert parsed.cancel_treachery

    def test_cancel_attack(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "cancel", "value": 1, "target": "villain", "trigger": "interrupt",
             "condition": None, "aoe": False}
        ])
        assert parsed.cancel_attack

    def test_self_damage(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "self_damage", "value": 2, "target": "self", "trigger": "hero_action",
             "condition": None, "aoe": False}
        ])
        assert parsed.self_damage_cost == 2

    def test_block_prevent(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "block", "value": 3, "target": "self", "trigger": "interrupt",
             "condition": None, "aoe": False}
        ])
        assert parsed.prevent_count == 3
        assert parsed.prevent_target == "all damage"

    def test_overkill_piercing_keywords(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "overkill", "value": 1, "target": "self", "trigger": "hero_action",
             "condition": None, "aoe": False},
            {"type": "piercing", "value": 1, "target": "self", "trigger": "hero_action",
             "condition": None, "aoe": False},
            {"type": "ranged", "value": 1, "target": "self", "trigger": "hero_action",
             "condition": None, "aoe": False},
        ])
        assert parsed.damage_is_overkill
        assert parsed.damage_is_piercing
        assert parsed.damage_has_ranged
        assert "overkill" in parsed.keyword_grants
        assert "piercing" in parsed.keyword_grants
        assert "ranged" in parsed.keyword_grants

    def test_retaliate(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "retaliate", "value": 2, "target": "self", "trigger": "constant",
             "condition": None, "aoe": False}
        ])
        assert parsed.temp_retaliate == 2

    def test_stat_boost_hero_generic(self, bridge):
        """Generic hero stat boost without stat hint defaults to ATK."""
        parsed = bridge.effects_to_parsed([
            {"type": "stat_boost", "value": 1, "target": "hero", "trigger": "constant",
             "condition": None, "aoe": False}
        ])
        assert parsed.hero_atk_boost == 1

    def test_stat_boost_hero_atk(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "stat_boost", "value": 2, "target": "hero_atk", "trigger": "constant",
             "condition": None, "aoe": False}
        ])
        assert parsed.hero_atk_boost == 2

    def test_stat_boost_ally_thw(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "stat_boost", "value": 1, "target": "ally_thw", "trigger": "constant",
             "condition": None, "aoe": False}
        ])
        assert parsed.ally_thw_boost == 1

    def test_hp_boost(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "hp_boost", "value": 3, "target": "self", "trigger": "constant",
             "condition": None, "aoe": False}
        ])
        assert parsed.hp_boost == 3

    def test_cost_reduction(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "cost_reduction", "value": 2, "target": "self", "trigger": "action",
             "condition": None, "aoe": False}
        ])
        assert parsed.cost_reduction == 2

    def test_ally_limit_boost(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "ally_limit_boost", "value": 1, "target": "self", "trigger": "constant",
             "condition": None, "aoe": False}
        ])
        assert parsed.ally_limit_increase == 1

    def test_hand_size_boost(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "hand_size_boost", "value": 1, "target": "self", "trigger": "constant",
             "condition": None, "aoe": False}
        ])
        assert parsed.hand_size_increase == 1

    def test_move_threat(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "move_threat", "value": 2, "target": "scheme", "trigger": "action",
             "condition": None, "aoe": False}
        ])
        assert parsed.move_threat_amount == 2

    def test_minion_spawn(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "minion_spawn", "value": 1, "target": "minion", "trigger": "enters_play",
             "condition": None, "aoe": False}
        ])
        assert parsed.minion_spawn_type == "encounter_minion"

    def test_resource_gen(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "resource", "value": 1, "target": "self", "trigger": "action",
             "condition": None, "aoe": False}
        ])
        assert parsed.resource_gen_amount == 1

    def test_recursion_interrupt(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "recursion", "value": 1, "target": "ally", "trigger": "interrupt",
             "condition": None, "aoe": False}
        ])
        assert parsed.recursion_type == "interrupt"

    def test_recursion_action(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "recursion", "value": 1, "target": "hand", "trigger": "action",
             "condition": None, "aoe": False}
        ])
        assert parsed.recursion_type == "action"

    def test_remove_from_game(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "remove_from_game", "value": 1, "target": "self", "trigger": "forced_response",
             "condition": None, "aoe": False}
        ])
        assert parsed.remove_from_game_when_revealed

    def test_discard_player_cost(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "discard", "value": 3, "target": "player", "trigger": "hero_action",
             "condition": None, "aoe": False}
        ])
        assert parsed.self_discard_cost == 3

    def test_discard_encounter(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "discard", "value": 1, "target": "encounter_card", "trigger": "interrupt",
             "condition": None, "aoe": False}
        ])
        # Encounter discard = has_effects but no self_discard_cost
        assert parsed.self_discard_cost == 0
        assert parsed.has_effects

    def test_discard_ally_sacrifice(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "discard", "value": 1, "target": "ally", "trigger": "constant",
             "condition": None, "aoe": False}
        ])
        assert parsed.self_sacrifice_cost == 1

    def test_discard_minion_defeat(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "discard", "value": 1, "target": "minion", "trigger": "hero_action",
             "condition": None, "aoe": False}
        ])
        assert parsed.defeat_minion == 1

    def test_play_from_outside_ally(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "play_from_outside", "value": 1, "target": "ally", "trigger": "action",
             "condition": None, "aoe": False}
        ])
        assert parsed.free_ally_from_discard
        assert parsed.free_ally_count == 1

    def test_play_from_outside_discard_pile(self, bridge):
        parsed = bridge.effects_to_parsed([
            {"type": "play_from_outside", "value": 1, "target": "discard_pile", "trigger": "action",
             "condition": None, "aoe": False}
        ])
        assert parsed.search_type == "deck_and_discard"
        assert parsed.search_put_into_play

    def test_condition_factor_modal(self, bridge):
        """Modal conditions = full value (player chooses best option)."""
        factor = bridge._compute_condition_factor("modal: choose one")
        assert factor == 1.0

    def test_condition_factor_form_based(self, bridge):
        """Form-dependent conditions reduce value."""
        factor = bridge._compute_condition_factor("if you are Angel")
        assert factor == 0.75

    def test_condition_factor_generic_if(self, bridge):
        """Generic 'if' patterns get default penalty."""
        factor = bridge._compute_condition_factor("if something")
        assert factor == 0.70

    def test_condition_factor_none(self, bridge):
        """No condition = full value."""
        assert bridge._compute_condition_factor(None) == 1.0
        assert bridge._compute_condition_factor("") == 1.0

    def test_trigger_factor_hierarchy(self, bridge):
        """hero_action > action > alter_ego_action > forced_response."""
        assert bridge._compute_trigger_factor("hero_action") == 1.0
        assert bridge._compute_trigger_factor("action") == 0.95
        assert bridge._compute_trigger_factor("alter_ego_action") == 0.85
        assert bridge._compute_trigger_factor("forced_response") == 0.75
        assert bridge._compute_trigger_factor("constant") == 1.0

    def test_empty_effects(self, bridge):
        """Empty effects list should return empty ParsedEffects."""
        parsed = bridge.effects_to_parsed([])
        assert not parsed.has_effects
        assert parsed.damage_amounts == []


# ---------------------------------------------------------------------------
# New feature tests: Modal / mutual exclusivity
# ---------------------------------------------------------------------------
class TestModalDetection:
    def test_modal_choose_one_picks_best_branch(self, bridge):
        """Nick Fury style: choose one with shared prefix → only best branch valued."""
        effects = [
            {"type": "thwart", "value": 2, "target": "scheme",
             "trigger": "forced_response", "condition": "after enters play; choose one: remove 2 threat", "aoe": False},
            {"type": "draw", "value": 3, "target": "player",
             "trigger": "forced_response", "condition": "after enters play; choose one: draw 3 cards", "aoe": False},
            {"type": "damage", "value": 4, "target": "villain",
             "trigger": "forced_response", "condition": "after enters play; choose one: deal 4 damage", "aoe": False},
        ]
        parsed = bridge.effects_to_parsed(effects)
        # Only the best branch should be kept (draw 3 > damage 4 with new ER weights)
        # 4 dmg * 0.850 = 3.40 vs 3 draw * 1.600 = 4.80 vs 2 threat * 0.867 = 1.734
        assert parsed.damage_amounts == []
        assert parsed.threat_amounts == []
        assert parsed.draw_count == 3  # Draw 3 wins (4.80 > 3.40)

    def test_form_based_mutual_exclusivity(self, bridge):
        """Adaptive Plumage: Angel vs Archangel → only one form's effects."""
        effects = [
            {"type": "thwart", "value": 3, "target": "scheme",
             "trigger": "hero_action", "condition": "if you are Angel", "aoe": False},
            {"type": "confuse", "value": 1, "target": "villain",
             "trigger": "hero_action", "condition": "if you are Angel", "aoe": False},
            {"type": "damage", "value": 4, "target": "villain",
             "trigger": "hero_action", "condition": "if you are Archangel", "aoe": False},
            {"type": "stun", "value": 1, "target": "villain",
             "trigger": "hero_action", "condition": "if you are Archangel", "aoe": False},
        ]
        parsed = bridge.effects_to_parsed(effects)
        # Angel: 3 thwart + 1 confuse ≈ 3*0.867 + 0.8*ctx.confuse ≈ 3.5
        # Archangel: 4 damage + 1 stun ≈ 4*0.732 + 0.9*ctx.stun ≈ 4.7
        # Archangel wins (higher ER)
        assert parsed.damage_amounts == [4]
        assert parsed.stun_count == 1
        assert parsed.threat_amounts == []  # Angel branch excluded
        assert parsed.confuse_count == 0   # Angel branch excluded

    def test_same_condition_not_exclusive(self, bridge):
        """Effects with same condition are NOT mutually exclusive."""
        effects = [
            {"type": "thwart", "value": 2, "target": "scheme",
             "trigger": "hero_action", "condition": "if you are Angel", "aoe": False},
            {"type": "confuse", "value": 1, "target": "villain",
             "trigger": "hero_action", "condition": "if you are Angel", "aoe": False},
        ]
        parsed = bridge.effects_to_parsed(effects)
        assert parsed.threat_amounts == [2]
        assert parsed.confuse_count == 1


# ---------------------------------------------------------------------------
# New feature tests: Splash damage
# ---------------------------------------------------------------------------
class TestSplashDamage:
    def test_splash_detected_villain_plus_aoe(self, bridge):
        """Giant Stomp: 8 to villain + 1 to each enemy → splash."""
        effects = [
            {"type": "damage", "value": 8, "target": "villain",
             "trigger": "hero_action", "condition": None, "aoe": False},
            {"type": "damage", "value": 1, "target": "each_enemy",
             "trigger": "hero_action", "condition": None, "aoe": True},
        ]
        parsed = bridge.effects_to_parsed(effects)
        assert parsed.damage_is_splash
        assert parsed.damage_amounts == [8, 1]
        assert parsed.damage_target == "enemy"

    def test_splash_not_detected_for_minion_only(self, bridge):
        """Only-AOE to minions should NOT be splash."""
        effects = [
            {"type": "damage", "value": 3, "target": "each_minion",
             "trigger": "hero_action", "condition": None, "aoe": True},
        ]
        parsed = bridge.effects_to_parsed(effects)
        assert not parsed.damage_is_splash
        assert parsed.damage_amounts == [3]
        assert parsed.damage_target == "each_minion"


# ---------------------------------------------------------------------------
# Condition test: verify flag propagation
# ---------------------------------------------------------------------------
class TestConditionFlags:
    def test_conditional_damage_sets_flag(self, bridge):
        """Damage with a real condition should set damage_is_conditional."""
        effects = [
            {"type": "damage", "value": 6, "target": "villain",
             "trigger": "hero_action", "condition": "if you are Archangel",
             "aoe": False},
        ]
        parsed = bridge.effects_to_parsed(effects)
        assert parsed.damage_is_conditional
        assert parsed.damage_amounts == [6]  # Value kept raw, valuer handles penalty

    def test_unconditional_damage_no_flag(self, bridge):
        """Damage without condition should NOT set conditional flag."""
        effects = [
            {"type": "damage", "value": 6, "target": "villain",
             "trigger": "hero_action", "condition": None, "aoe": False},
        ]
        parsed = bridge.effects_to_parsed(effects)
        assert not parsed.damage_is_conditional
        assert parsed.damage_amounts == [6]

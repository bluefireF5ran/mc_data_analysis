"""Tests for model improvements: keyword valuations, condition tiers, enters-play detection."""
import pytest
from mcda.analytics.mathematical.er_model import ERModel
from mcda.analytics.core.mechanic_values import PLAYER_KEYWORD_VALUES, CONDITION_TIERS
from mcda.analytics.balance.text_parser import CardTextParser


class TestEREfficiency:
    """Verify basic ER efficiency computation."""

    def test_zero_cost_efficiency(self):
        efficiency = ERModel.compute_efficiency(raw_score=4.0, cost=0)
        assert efficiency == 4.0  # 4 / (0+1) = 4

    def test_costed_cards(self):
        for cost in [1, 2, 3, 4, 5]:
            efficiency = ERModel.compute_efficiency(raw_score=5.0, cost=cost)
            expected = round(5.0 / (cost + 1), 3)
            assert efficiency == expected, f"cost={cost}"


class TestPlayerKeywordValuations:
    """Verify player-side static keyword detection and valuation."""

    def test_retaliate_detected(self):
        parser = CardTextParser()
        parsed = parser.parse("Retaliate 2.")
        assert parsed.has_retaliate == 2

    def test_toughness_detected(self):
        parser = CardTextParser()
        parsed = parser.parse("Toughness.")
        assert parsed.has_toughness is True

    def test_ranged_detected(self):
        parser = CardTextParser()
        parsed = parser.parse("Ranged.")
        assert parsed.has_ranged is True

    def test_ranged_not_false_positive_on_grant(self):
        parser = CardTextParser()
        parsed = parser.parse("This attack gains ranged.")
        assert parsed.has_ranged is False  # "gains ranged" is a keyword_grant

    def test_player_keyword_values_exist(self):
        assert "retaliate_per_point" in PLAYER_KEYWORD_VALUES
        assert "toughness" in PLAYER_KEYWORD_VALUES
        assert "ranged" in PLAYER_KEYWORD_VALUES
        assert PLAYER_KEYWORD_VALUES["toughness"] is not None
        assert PLAYER_KEYWORD_VALUES["retaliate_per_point"] > 0
        assert PLAYER_KEYWORD_VALUES["ranged"] > 0


class TestConditionTiers:
    """Verify condition tier classification and values."""

    def test_guaranteed_no_penalty(self):
        assert CONDITION_TIERS["guaranteed"] == 1.0

    def test_easy_condition(self):
        parser = CardTextParser()
        parsed = parser.parse("If you control a [[Leadership]] card, deal 2 damage.")
        assert parsed.condition_tier == "easy"

    def test_moderate_condition(self):
        parser = CardTextParser()
        parsed = parser.parse("If you defeated a minion this round, draw 1 card.")
        assert parsed.condition_tier == "moderate"

    def test_hard_condition(self):
        parser = CardTextParser()
        parsed = parser.parse("If the villain stage is III, deal 5 damage.")
        assert parsed.condition_tier == "hard"

    def test_hero_lock_condition(self):
        parser = CardTextParser()
        parsed = parser.parse("If your identity is Spider-Man, ready your hero.")
        assert parsed.condition_tier == "hero_lock"

    def test_guaranteed_unconditional(self):
        parser = CardTextParser()
        parsed = parser.parse("Deal 3 damage to an enemy.")
        assert parsed.condition_tier == "guaranteed"

    def test_tier_values_decrease(self):
        """Each tier should be lower than the previous."""
        assert CONDITION_TIERS["guaranteed"] > CONDITION_TIERS["easy"]
        assert CONDITION_TIERS["easy"] > CONDITION_TIERS["moderate"]
        assert CONDITION_TIERS["moderate"] > CONDITION_TIERS["hard"]
        assert CONDITION_TIERS["hard"] > CONDITION_TIERS["hero_lock"]


class TestEnterPlayEffect:
    """Verify enters-play effect detection."""

    def test_enters_play_detected(self):
        parser = CardTextParser()
        parsed = parser.parse("When this enters play, stun an enemy.")
        assert parsed.is_enter_play_effect is True

    def test_after_enters_play_detected(self):
        parser = CardTextParser()
        parsed = parser.parse("After this card enters play, draw 1 card.")
        assert parsed.is_enter_play_effect is True

    def test_normal_effect_not_enter_play(self):
        parser = CardTextParser()
        parsed = parser.parse("Deal 2 damage to an enemy.")
        assert parsed.is_enter_play_effect is False

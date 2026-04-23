"""
test_hero_kit.py - Tests for the Hero Kit Model (Phase 2).

Tests cover:
    - load_hero_kit returns all kit parts
    - evaluate_kit returns KitEvaluation
    - nemesis_cost is negative
    - multi-form heroes load correctly
    - star stat fallback resolves to AVG_HERO_STATS
"""

from unittest.mock import MagicMock

import pandas as pd
import pytest

from mcda.analytics.core.mechanic_values import AVG_HERO_STATS
from mcda.analytics.balance.hero_evaluator import (
    HeroKit,
    KitEvaluation,
    HeroEvaluator,
    load_hero_kit,
)


# ─── Fixtures ────────────────────────────────────────────────────────────────

@pytest.fixture
def ctx():
    from mcda.analytics.core.villain_context import ContextualValues
    return ContextualValues()


@pytest.fixture
def evaluator(ctx):
    return HeroEvaluator(ctx)


def _make_row(**overrides):
    defaults = {
        "code": "test_card",
        "name": "Test Card",
        "set_code": "ftd",
        "type_code": "hero",
        "faction_code": "hero",
        "attack": 2,
        "thwart": 1,
        "defense": 2,
        "health": 10,
        "recover": 3,
        "cost": 3,
        "text": "",
        "back_text": "",
    }
    defaults.update(overrides)
    return pd.Series(defaults)


# ─── test_load_hero_kit_returns_all_parts ────────────────────────────────────

def test_load_hero_kit_returns_all_parts():
    rows = [
        _make_row(type_code="hero", name="Spider-Man", set_code="ftd", attack=2, thwart=1, defense=2, health=10, cost=3, faction_code="hero"),
        _make_row(type_code="alter_ego", name="Peter Parker", set_code="ftd", recover=5, attack=0, thwart=0, defense=1, health=10, cost=2, faction_code="hero"),
        _make_row(type_code="support", name="Web Head", set_code="ftd", type_code_val="support", faction_code="hero"),
        _make_row(type_code="event", name="Spider-SENSE", set_code="ftd", type_code_val="event", faction_code="hero"),
        _make_row(type_code="minion", name="Spider-Slayer", set_code="ftd", type_code_val="minion"),
        _make_row(type_code="side_scheme", name="Web of Lies", set_code="ftd", type_code_val="side_scheme"),
        _make_row(type_code="obligation", name="Rent", set_code="ftd", type_code_val="obligation"),
    ]
    df = pd.DataFrame(rows)

    kit = load_hero_kit("ftd", df)

    assert kit is not None
    assert kit.hero_card is not None
    assert kit.alter_ego_card is not None
    assert len(kit.signature_cards) > 0
    assert len(kit.nemesis_cards) > 0


# ─── test_evaluate_kit_returns_kiteval ──────────────────────────────────────

def test_evaluate_kit_returns_kiteval(evaluator):
    rows = [
        _make_row(type_code="hero", name="Spider-Man", set_code="ftd", attack=2, thwart=1, defense=2, health=10, cost=3, faction_code="hero"),
        _make_row(type_code="alter_ego", name="Peter Parker", set_code="ftd", recover=5, attack=0, thwart=0, defense=1, health=10, cost=2, faction_code="hero"),
        _make_row(type_code="support", name="Web Head", set_code="ftd", type_code_val="support", faction_code="hero"),
        _make_row(type_code="minion", name="Spider-Slayer", set_code="ftd", type_code_val="minion"),
    ]
    df = pd.DataFrame(rows)

    result = evaluator.evaluate_kit("ftd", df)

    assert isinstance(result, KitEvaluation)
    assert result.kit_ert > 0


# ─── test_nemesis_cost_is_negative ──────────────────────────────────────────

def test_nemesis_cost_is_negative(evaluator):
    rows = [
        _make_row(type_code="hero", name="Spider-Man", set_code="ftd", attack=2, thwart=1, defense=2, health=10, cost=3, faction_code="hero"),
        _make_row(type_code="alter_ego", name="Peter Parker", set_code="ftd", recover=5, attack=0, thwart=0, defense=1, health=10, cost=2, faction_code="hero"),
        _make_row(type_code="obligation", name="Rent", set_code="ftd", type_code_val="obligation"),
        _make_row(type_code="minion", name="Spider-Slayer", set_code="ftd", type_code_val="minion"),
        _make_row(type_code="side_scheme", name="Web of Lies", set_code="ftd", type_code_val="side_scheme"),
    ]
    df = pd.DataFrame(rows)

    result = evaluator.evaluate_kit("ftd", df)

    assert result is not None
    assert result.nemesis_cost < 0


# ─── test_multi_form_hero_loads ─────────────────────────────────────────────

def test_multi_form_hero_loads(evaluator):
    rows = [
        _make_row(type_code="hero", name="Doctor Strange", set_code="trm", attack=2, thwart=0, defense=1, health=10, cost=3, faction_code="hero", text="Response: After you play a Leadership card, reveal the top card of the encounter deck. If it is an enemy, defeat it."),
        _make_row(type_code="alter_ego", name="Stephen Strange", set_code="trm", recover=4, attack=0, thwart=2, defense=2, health=10, cost=2, faction_code="hero", text="Response: After you play an event, draw 1 card."),
        _make_row(type_code="support", name="Cloak", set_code="trm", type_code_val="support", faction_code="hero"),
        _make_row(type_code="event", name="Eye of Agamotto", set_code="trm", type_code_val="event", faction_code="hero"),
    ]
    df = pd.DataFrame(rows)

    kit = load_hero_kit("trm", df)

    assert kit is not None
    assert len(kit.hero_forms) >= 2

    result = evaluator.evaluate_kit("trm", df)
    assert result is not None
    assert isinstance(result, KitEvaluation)
    assert result.kit_ert > 0


# ─── test_star_stat_fallback ────────────────────────────────────────────────

def test_star_stat_fallback(evaluator):
    card_dict = {
        "text": "Response: After you play a Leadership card, reveal the top card of the encounter deck. If it is an enemy, defeat it.",
    }

    resolved = evaluator._resolve_star_stat(float("nan"), card_dict, "attack")

    assert resolved == pytest.approx(AVG_HERO_STATS["avg_atk"], abs=0.01)


def test_star_stat_from_text():
    from mcda.analytics.core.villain_context import ContextualValues
    evaluator = HeroEvaluator(ContextualValues())
    card_dict = {
        "text": "Action: Deal 3 damage to the active villain.",
    }
    resolved = evaluator._resolve_star_stat(float("nan"), card_dict, "attack")
    assert resolved == 3

    card_dict2 = {
        "text": "Action: Remove 4 threat from the main scheme.",
    }
    resolved2 = evaluator._resolve_star_stat(float("nan"), card_dict2, "thwart")
    assert resolved2 == 4


def test_star_stat_uses_printed_when_present():
    from mcda.analytics.core.villain_context import ContextualValues
    evaluator = HeroEvaluator(ContextualValues())
    card_dict = {
        "text": "Some text",
        "attack": 3,
    }
    resolved = evaluator._resolve_star_stat(3, card_dict, "attack")
    assert resolved == 3

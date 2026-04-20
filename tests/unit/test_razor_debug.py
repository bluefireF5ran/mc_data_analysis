"""
Debug test to see what parser is detecting for hero form bonuses.
"""
import pandas as pd
import pytest
from mcda.analytics.balance.card_evaluator import CardEvaluator
from mcda.analytics.core.universal_context import build_universal_context
from mcda.analytics.balance.text_parser import CardTextParser
from mcda.analytics.balance.effect_valuer import EffectValuer

@pytest.fixture(scope="module")
def evaluator():
    ctx = build_universal_context()
    parser = CardTextParser()
    valuer = EffectValuer(ctx)
    return CardEvaluator(valuer, parser)

@pytest.fixture(scope="module")
def events(evaluator):
    df = pd.read_parquet('data/processed/raw_cards.parquet')
    return df[df['type_code'] == 'event'].copy()

def test_razor_divide_debug(evaluator, events):
    """Debug Razor Dive hero form bonus parsing."""
    # Test Razor Dive - should detect archangel bonus
    razor_dive = events[events['name'].str.contains('Razor', case=False, na=False)].iloc[0]

    print("\n=== Razor Dive Debug ===\n")
    print(f"Card text: {razor_dive['text'][:150]}...\n")

    # Parse the card
    parser = CardTextParser()
    parsed = parser.parse(str(razor_dive['text']))

    print("Parsed effects:")
    print(f"  hero_form_bonus_type: {getattr(parsed, 'hero_form_bonus_type', 'N/A')}")
    print(f"  hero_form_bonus_is_overkill: {getattr(parsed, 'hero_form_bonus_is_overkill', 'N/A')}")
    print(f"  hero_form_bonus_is_piercing: {getattr(parsed, 'hero_form_bonus_is_piercing', 'N/A')}")

    # Evaluate the card
    card = evaluator.evaluate_card(razor_dive)
    print(f"\nCard evaluation:")
    print(f"  Effects breakdown: {card.effect_breakdown}")

    # Check if archangel bonus was detected
    assert 'hero_form_bonus' in card.effect_breakdown, "Expected bonus detected but not found"

    expected_bonus = 1.0
    actual_bonus = card.effect_breakdown.get('hero_form_bonus', 0)
    print(f"\n  Bonus value: {actual_bonus}")
    assert actual_bonus == expected_bonus, f"Bonus should be {expected_bonus} but got {actual_bonus}"
    assert actual_bonus > 0, "Bonus should be positive"
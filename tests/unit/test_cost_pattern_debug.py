"""
Debug test to check if specific cost patterns are detected.
"""
import pandas as pd
import pytest
from mcda.analytics.balance.card_evaluator import CardEvaluator
from mcda.analytics.core.universal_context import build_universal_context
from mcda.analytics.balance.text_parser import CardTextParser

@pytest.fixture(scope="module")
def parser():
    return CardTextParser()

@pytest.fixture(scope="module")
def events():
    df = pd.read_parquet('data/processed/raw_cards.parquet')
    return df[df['type_code'] == 'event'].copy()

def test_cost_pattern_detection(parser, events):
    """Test if cost patterns are correctly detected."""
    debug_names = ['Stepping Disc', 'The Hard Call', 'Gamora']

    for name in debug_names:
        card_row = events[events['name'].str.contains(name, case=False, na=False)]
        if not card_row.empty:
            row = card_row.iloc[0]
            text = str(row['text'])
            text_lower = text.lower()

            print(f"\n=== {name} ===")
            print(f"Cost: {row['cost']}")
            print(f"Patterns in text:")

            # Test specific patterns
            print(f"  'lose threat': {'found' if 'lose threat' in text_lower else 'not found'}")
            print(f"  'lose 1 threat': {'found' if 'lose 1 threat' in text_lower else 'not found'}")
            print(f"  'lose ' in text_lower: {'found' if 'lose ' in text_lower else 'not found'}")

            # Parse and check
            parsed = parser.parse(text)
            print(f"\nParsed values:")
            print(f"  hero_form_bonus_type: {getattr(parsed, 'hero_form_bonus_type', 'N/A')}")
            print(f"  self_threat_cost: {getattr(parsed, 'self_threat_cost', 0)}")
            print(f"  self_discard_cost: {getattr(parsed, 'self_discard_cost', 0)}")
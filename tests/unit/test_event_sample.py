"""
Quick diagnostic test for event card evaluation.
"""
import pandas as pd
import pytest
from mcda.analytics.balance.card_evaluator import CardEvaluator

# Create evaluator with context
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

def test_event_sample(evaluator, events):
    """Evaluate first 5 event cards to see what's happening."""
    print(f"\nTotal events: {len(events)}")

    # Test first 5 events
    for idx, row in events.head(5).iterrows():
        card = evaluator.evaluate_card(row)
        print(f"\n{row['name']}:")
        print(f"  Cost: {row['cost']}")
        print(f"  Score: {card.raw_score}")
        print(f"  Effects breakdown: {card.effect_breakdown}")

    # Check the ratios for first 5 events
    print(f"\n\nRatio analysis for first 5 events:")
    for idx, row in events.head(5).iterrows():
        card = evaluator.evaluate_card(row)
        cost = row['cost']
        score = card.raw_score
        ratio = score / (cost + 1) if cost >= 0 else float('inf')
        print(f"{row['name']}: cost={cost}, score={score}, ratio={ratio}")
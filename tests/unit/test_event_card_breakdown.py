"""
Quick diagnostic test for event card evaluation.
"""
import pandas as pd
import json
import pytest
from pathlib import Path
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
    print(f"\nType codes in dataframe: {df['type_code'].unique()}")
    events_df = df[df['type_code'] == 'event'].copy()
    print(f"Found {len(events_df)} events")
    return events_df

def test_event_card_breakdown(evaluator, events):
    """Evaluate all event cards and classify by score-to-cost ratio."""
    print(f"\nProcessing {len(events)} events...")

    GREEN = []
    YELLOW = []
    RED = []

    for idx, row in events.iterrows():
        try:
            card = evaluator.evaluate_card(row)
            cost = row['cost']
            score = card.raw_score
            ratio = score / (cost + 1) if cost >= 0 else float('inf')

            card_data = {
                'name': row['name'],
                'cost': cost,
                'score': score,
                'effects': card.effect_breakdown,
                'ratio': ratio
            }

            if ratio < 0.8:
                RED.append(card_data)
            elif ratio > 7.0:
                RED.append(card_data)
            elif ratio > 4.0:
                YELLOW.append(card_data)
            else:
                GREEN.append(card_data)

        except Exception as e:
            print(f"Error evaluating {row['name']}: {e}")

    print(f"GREEN: {len(GREEN)} events")
    print(f"YELLOW: {len(YELLOW)} events")
    print(f"RED: {len(RED)} events")

    # Save breakdown to JSON
    breakdown_path = Path("data/processed/event_card_breakdown.json")
    with open(breakdown_path, 'w') as f:
        json.dump({
            'total_events': len(events),
            'green': len(GREEN),
            'yellow': len(YELLOW),
            'red': len(RED),
            'green_cards': GREEN,
            'yellow_cards': YELLOW,
            'red_cards': RED
        }, f, indent=2)

    return {
        'total_events': len(events),
        'green': len(GREEN),
        'yellow': len(YELLOW),
        'red': len(RED),
        'green_cards': GREEN,
        'yellow_cards': YELLOW,
        'red_cards': RED
    }
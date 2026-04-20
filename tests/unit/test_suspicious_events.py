"""
Find suspicious low-score events for event card evaluation.
"""
import pandas as pd
import json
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

def test_find_suspicious_events(evaluator, events):
    """Find events with suspiciously low score-to-cost ratios."""
    suspicious_events = []

    for idx, row in events.iterrows():
        card = evaluator.evaluate_card(row)
        cost = row['cost']
        score = card.raw_score
        ratio = score / (cost + 1) if cost >= 0 else float('inf')
        num_effects = len(card.effect_breakdown)

        # Flag if ratio is very low for the cost
        if (cost == 1 and ratio < 1.0) or (cost == 2 and ratio < 1.5) or (cost == 3 and ratio < 2.5):
            suspicious_events.append({
                'name': row['name'],
                'cost': cost,
                'score': score,
                'ratio': ratio,
                'num_effects': num_effects,
                'effects': card.effect_breakdown,
                'text': row['text']
            })

# Save suspicious events to JSON
        with open('data/processed/suspicious_events_phase1.json', 'w') as f:
            json.dump({
                'total_suspicious': len(suspicious_events),
                'events': suspicious_events
            }, f, indent=2)

    print(f"\nFound {len(suspicious_events)} suspicious events")

    # Show first 10
    for i, event in enumerate(suspicious_events[:10]):
        print(f"\n{i+1}. {event['name']} (cost={event['cost']}, ratio={event['ratio']:.2f})")
        print(f"   Effects detected: {event['num_effects']}")
        print(f"   Effect breakdown: {event['effects']}")
        # Truncate text to avoid encoding issues
        text_preview = event['text'][:100].encode('ascii', 'replace').decode('ascii')
        print(f"   Text: {text_preview}...")
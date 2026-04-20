"""
Analyze multi-effect patterns in event cards.
"""
import pandas as pd
import pytest
from mcda.analytics.balance.card_evaluator import CardEvaluator
from mcda.analytics.core.universal_context import build_universal_context
from mcda.analytics.balance.text_parser import CardTextParser
from mcda.analytics.balance.effect_valuer import EffectValuer
import json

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

def test_analyze_multi_effects(evaluator, events):
    """Analyze multi-effect patterns in event cards."""
    parser = CardTextParser()
    multi_effect_patterns = []

    for idx, row in events.iterrows():
        card = evaluator.evaluate_card(row)
        num_effects = len(card.effect_breakdown)
        cost = row['cost']

        # Use heuristic: cost-1 and cost-2 cards should typically have 2+ effects detected
        if (cost == 1 or cost == 2) and num_effects == 1:
            multi_effect_patterns.append({
                'name': row['name'],
                'cost': cost,
                'num_effects': num_effects,
                'effects': card.effect_breakdown,
                'text': row['text'][:200]
            })

    print(f"\nFound {len(multi_effect_patterns)} events with only 1 effect detected (cost 1-2)")

    # Save results
    with open('data/processed/multi_effect_patterns.json', 'w') as f:
        json.dump({
            'total_patterns': len(multi_effect_patterns),
            'patterns': multi_effect_patterns[:50]  # Save top 50
        }, f, indent=2)

    # Show examples
    for i, pattern in enumerate(multi_effect_patterns[:10]):
        print(f"\n{i+1}. {pattern['name']} (cost={pattern['cost']})")
        print(f"   Effects: {pattern['effects']}")

    assert len(multi_effect_patterns) > 0, "Should find multi-effect patterns"

    print(f"\nMulti-effect patterns saved to data/processed/multi_effect_patterns.json")
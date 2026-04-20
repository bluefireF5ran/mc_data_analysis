"""
Deep dive into specific multi-effect cards to identify patterns.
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

def test_deep_dive_patterns(evaluator, events):
    """Path through specific cards to detect multi-effect patterns."""

    card_names = ['Stepping Disc', 'The Hard Call', 'Gamora', 'Concussive Blast', 'Lockjaw', 'Scarlet Witch']
    analysis = []

    # Target card analysis
    for name in card_names:
        card_row = events[events['name'].str.contains(name, case=False, na=False)]
        if not card_row.empty:
            row = card_row.iloc[0]
            card = evaluator.evaluate_card(row)

            analysis.append({
                'name': name,
                'cost': float(row['cost']),
                'raw_score': card.raw_score,
                'effects': card.effect_breakdown
            })

    # Save analysis
    with open('data/processed/deep_dive_analysis.json', 'w') as f:
        json.dump(analysis, f, indent=2)

    # Print results
    for item in analysis:
        print(f"\n{item['name']} (cost={item['cost']})")
        print(f"  Score: {item['raw_score']:.3f}")
        print(f"  Effects: {item['effects']}")

    print(f"\n\nDeep dive analysis saved to data/processed/deep_dive_analysis.json")
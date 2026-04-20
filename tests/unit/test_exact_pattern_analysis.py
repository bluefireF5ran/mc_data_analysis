"""
Analyze exact card text phrasings for multi-effect cost patterns.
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

def test_analyze_exact_patterns(evaluator, events):
    """Analyze exact text phrasings in problematic event cards."""
    parser = CardTextParser()

    # Read all 114 multi-effect patterns
    with open('data/processed/multi_effect_patterns.json') as f:
        patterns = json.load(f)

    # Group by common issue patterns
    exact_patterns = {}

    for card_name in patterns['patterns'][:50]:  # Start with first 50 for analysis
        row = events[events['name'].str.contains(card_name['name'], case=False, na=False)]
        if not row.empty:
            text = str(row.iloc[0].get('text', ''))
            text_lower = text.lower()

            # Categorize by what's present
            if 'ready' in text_lower:
                category = 'ready_effects'
            elif 'discard' in text_lower and '?' in text_lower:
                category = 'discard_cost'
            elif 'lose' in text_lower and 'threat' in text_lower:
                category = 'threat_loss'
            elif 'sacrifice' in text_lower:
                category = 'sacrifice_cost'
            else:
                category = 'unknown'

            if category not in exact_patterns:
                exact_patterns[category] = []

            exact_patterns[category].append({
                'name': card_name['name'],
                'cost': card_name['cost'],
                'text_snippet': text[:150].encode('ascii', 'replace').decode('ascii'),
                'patterns_found': [p for p in ['ready', 'lose threat', 'discard', 'sacrifice', 'threat would'] if p in text_lower]
            })

    # Save exact pattern analysis
    with open('data/processed/exact_pattern_analysis.json', 'w') as f:
        json.dump(exact_patterns, f, indent=2)

    print(f"Analyzed {len(patterns['patterns'])} problematic cards")
    print("\nPattern categories found:")
    for category, cards in sorted(exact_patterns.items(), key=lambda x: -len(x[1])):
        print(f"  {category}: {len(cards)} cards")

    # Show examples of each pattern
    print(f"\n\nDetailed pattern examples:")
    show_count = 0
    for category in sorted(exact_patterns.keys()):
        for card in exact_patterns[category][:2]:
            show_count += 1
            print(f"\n[{category}] {card['name']} (cost={card['cost']})")
            print(f"  Text: {card['text_snippet'][:120]}...")

        if show_count >= 10:
            break

    print(f"\n\nExact pattern analysis saved to data/processed/exact_pattern_analysis.json")
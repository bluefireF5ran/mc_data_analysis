"""
Comprehensive analysis of exact card text patterns for multi-effect costs.
"""
import pandas as pd
import pytest
from mcda.analytics.balance.card_evaluator import CardEvaluator
from mcda.analytics.core.universal_context import build_universal_context
from mcda.analytics.balance.text_parser import CardTextParser
from mcda.analytics.balance.effect_valuer import EffectValuer
import re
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

def test_comprehensive_pattern_analysis(evaluator, events):
    """Comprehensive analysis of exact text patterns for costs."""
    parser = CardTextParser()

    # Read multi-effect patterns
    with open('data/processed/multi_effect_patterns.json') as f:
        patterns = json.load(f)

    exact_patterns = {
        'threat_loss': [],
        'discard_cost': [],
        'discard_top_card': [],
        'sacrifice': [],
        'exhaust_and_reattack': [],
        'self_judge_effect': [],
        'other_patterns': []
    }

    for pattern_card in patterns['patterns']:
        row = events[events['name'].str.contains(pattern_card['name'], case=False, na=False)]
        if not row.empty:
            text = str(row.iloc[0].get('text', ''))
            text_lower = text.lower()

            # Check for specific patterns
            if 'lose threat' in text_lower:
                exact_patterns['threat_loss'].append({
                    'name': pattern_card['name'],
                    'text': text[:200]
                })
            elif 'discard the top card' in text_lower or 'discard top card' in text_lower:
                exact_patterns['discard_top_card'].append({
                    'name': pattern_card['name'],
                    'text': text[:200]
                })
            elif 'discard' in text_lower and '?' in text_lower:
                exact_patterns['discard_cost'].append({
                    'name': pattern_card['name'],
                    'text': text[:200]
                })
            elif 'sacrific' in text_lower:
                exact_patterns['sacrifice'].append({
                    'name': pattern_card['name'],
                    'text': text[:200]
                })
            elif 'exhaust' in text_lower and 'ready' in text_lower:
                exact_patterns['exhaust_and_reattack'].append({
                    'name': pattern_card['name'],
                    'text': text[:200]
                })
            elif 'judge' in text_lower and ('effect' in text_lower or 'effect is' in text_lower):
                exact_patterns['self_judge_effect'].append({
                    'name': pattern_card['name'],
                    'text': text[:200]
                })
            else:
                exact_patterns['other_patterns'].append({
                    'name': pattern_card['name'],
                    'text': text[:200],
                    'patterns': [p for p in ['ready', 'damage', 'threat', 'draw', 'block'] if p in text_lower]
                })

    # Save analysis
    with open('data/processed/comprehensive_pattern_analysis.json', 'w') as f:
        json.dump(exact_patterns, f, indent=2)

    print(f"Comprehensive pattern analysis saved to data/processed/comprehensive_pattern_analysis.json")
    print("\nPattern categories found:")
    for category, cards in sorted(exact_patterns.items(), key=lambda x: -len(x[1])):
        print(f"  {category}: {len(cards)} cards")

    # Show examples
    print(f"\n\nPattern examples:")

    for category in ['threat_loss', 'discard_cost', 'discard_top_card', 'sacrifice', 'exhaust_and_reattack', 'ready_effects_only']:
        cards = exact_patterns.get(category, [])
        if cards:
            print(f"\n[{category}] {len(cards)} examples:")
            for i, card in enumerate(cards[:2]):
                print(f"\n  {i+1}. {card['name']}")
                # Truncate text for display
                text_preview = card.get('text', '')[:150]
                if isinstance(text_preview, bytes):
                    text_preview = text_preview.decode('ascii', 'replace')
                print(f"     {text_preview}...")
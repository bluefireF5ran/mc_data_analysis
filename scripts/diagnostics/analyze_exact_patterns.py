"""
Comprehensive analysis of problematic event card texts.
Identify exact patterns for multi-effect bumping.
"""
import pandas as pd
import sys
sys.path.insert(0, 'src')

from mcda.analytics.balance.text_parser import CardTextParser
from mcda.analytics.core.universal_context import build_universal_context

def analyze_problematic_cards():
    """Analyze exact texts of problematic multi-effect event cards."""

    ctx = build_universal_context()
    parser = CardTextParser()

    # Load problematic cards
    df = pd.read_parquet('data/processed/raw_cards.parquet')
    events = df[df['type_code'] == 'event']

    # These are cards identified in phase 2 as having multiple effects that should be detected
    target_cards = [
        # Cards with definite multi-effects from our earlier analysis
        ("Crisis Interdiction", "<b>Hero Action</b> <i>(thwart)</i>: Remove 2 threat from a scheme. Then, if you have the [[Aerial]] trait, remove 2 threat from a different scheme."),
        ("In Harm's Way", "Unit Cost 3.\n<b>Hero Action</b> <i>(thwart)</i>: Take 2 damage. Remove 5 threat from a scheme."),
        ("Noble Sacrifice", "<b>Hero Action</b>: Discard an ally you control \u2192 heal damage from your hero equal to that ally's printed hit points and give your hero a tough status card."),
        ("Go All Out", "Requirement ([energy]). <i>(While paying for this card, spend the listed resources.)</i>\n<b>Hero Action</b> <i>(attack)</i>: Exhaust your hero \u2192 deal damage to an enemy equal to the total of your hero"),
        ("Arctic Attack", "<b>Hero Action</b> <i>(attack)</i>: Choose:\n\u2022 Deal 4 damage to an enemy and attach a set-aside copy of Frostbite to it.\n\u2022 Deal 6 damage to an enemy with Frostbite attached."),
    ]

    exact_patterns = []

    for card_name, card_text in target_cards:
        parsed = parser.parse(card_text)

        # Comprehensive pattern detection
        patterns = {
            'damage_amounts': len(parsed.damage_amounts),
            'threat_amounts': len(parsed.threat_amounts),
            'damage_targets': list(set(getattr(parsed, 'damage_targets', []))),
            'threat_target': getattr(parsed, 'threat_target', ''),
            'self_threat_cost': parsed.self_threat_cost,
            'self_discard_cost': parsed.self_discard_cost,
            'self_sacrifice_cost': parsed.self_sacrifice_cost,
            'self_exhaust_cost': parsed.self_exhaust_cost,
            'has_effects': parsed.has_effects,
        }

        exact_patterns.append({
            'name': card_name,
            'text_length': len(card_text),
            'parsed_damages': patterns['damage_amounts'],
            'parsed_threats': patterns['threat_amounts'],
            'damage_targets': patterns['damage_targets'],
            'threat_target': patterns['threat_target'],
            'self_costs': {
                'threat': patterns['self_threat_cost'],
                'discard': patterns['self_discard_cost'],
                'sacrifice': patterns['self_sacrifice_cost'],
                'exhaust': patterns['self_exhaust_cost']
            }
        })

    # Save exact pattern analysis
    import json
    with open('data/processed/exact_multi_patterns.json', 'w') as f:
        json.dump(exact_patterns, f, indent=2)

    print("=" * 80)
    print("EXACT MULTI-EFFECT CARD PATTERN ANALYSIS")
    print("=" * 80)

    for i, card in enumerate(exact_patterns, 1):
        print(f"\n{i}. {card['name']}")
        print(f"   Text length: {card['text_length']} characters")
        print(f"   Damages detected: {card['parsed_damages']}")
        print(f"   Threats detected: {card['parsed_threats']}")
        print(f"   Damage targets: {card['damage_targets']}")
        print(f"   Threat target: {card['threat_target']}")
        print(f"   Self-costs: Threat={card['self_costs']['threat']}, " +
              f"Discard={card['self_costs']['discard']}, " +
              f"Sac={card['self_costs']['sacrifice']}, " +
              f"Exh={card['self_costs']['exhaust']}")

    print(f"\n\nAnalysis saved to data/processed/exact_multi_patterns.json")

if __name__ == "__main__":
    analyze_problematic_cards()
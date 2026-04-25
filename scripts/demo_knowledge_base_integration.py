#!/usr/bin/env python3
"""
demo_knowledge_base_integration.py - Demonstration of knowledge base integration

This script demonstrates how to use the CardKnowledgeBase and pattern matcher
to enhance card text parsing and evaluation.

Usage:
    python scripts\demo_knowledge_base_integration.py
"""

import json
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from mcda.analytics.balance.card_knowledge_base import CardKnowledgeBase
from mcda.analytics.balance.card_pattern_matcher import CardPatternMatcher
from mcda.analytics.balance.enhanced_text_parser import EnhancedCardTextParser


def demo_basic_usage():
    """Demonstrate basic usage of the knowledge base."""
    print("=" * 70)
    print("DEMO 1: Basic Knowledge Base Usage")
    print("=" * 70)
    
    # Load the knowledge base
    kb = CardKnowledgeBase()
    kb.load("data/processed/card_parser_full_pool.json")
    
    print(f"\n[OK] Loaded {len(kb.cards)} cards with {len(kb.effects)} effects")
    
    # Get effect statistics
    print("\nEffect Statistics:")
    for effect_type in ['damage', 'thwart', 'heal', 'draw', 'stun', 'confuse']:
        stats = kb.get_pattern_stats(effect_type)
        if stats:
            print(f"  {effect_type}: {stats['count']} effects, "
                  f"avg value: {stats['avg_value']:.2f}")
    
    # Find similar cards
    print("\nFinding cards with 'damage to villain' effects:")
    similar = kb.find_similar_cards(effect_type='damage', target='villain', max_results=5)
    for card in similar[:3]:
        print(f"  - {card.card_name}: {card.value} damage")
    
    return kb


def demo_pattern_matching(kb):
    """Demonstrate pattern matching."""
    print("\n" + "=" * 70)
    print("DEMO 2: Pattern Matching")
    print("=" * 70)
    
    matcher = CardPatternMatcher(kb)
    
    # Test card texts
    test_cards = [
        ("Knife Leap", "event", 3,
         "Hero Action. Spend 1 resource: This attack gains overkill and piercing. "
         "This attack deals 5 additional damage."),
        ("Razor Dive", "event", 3,
         "Hero Action. Deal 6 damage to the villain. If you are Archangel, "
         "this attack gains overkill and piercing."),
        ("Bombs Away", "event", 2,
         "Hero Action. Deal 3 damage to each enemy."),
    ]
    
    for card_name, card_type, cost, text in test_cards:
        print(f"\nCard: {card_name} ({card_type}, cost: {cost})")
        print(f"Text: {text[:80]}...")
        
        match = matcher.match_card_text(text, card_name, card_type, cost)
        
        print(f"  Pattern confidence: {match.overall_confidence:.2f}")
        print(f"  Effects found: {len(match.matches)}")
        
        for m in match.matches:
            print(f"    - {m.effect_type}: {m.value} to {m.target} "
                  f"(conf: {m.confidence:.2f}, source: {m.source})")


def demo_enhanced_parser(kb):
    """Demonstrate enhanced text parser."""
    print("\n" + "=" * 70)
    print("DEMO 3: Enhanced Text Parser")
    print("=" * 70)
    
    matcher = CardPatternMatcher(kb)
    parser = EnhancedCardTextParser(matcher)
    
    # Test a simple card
    card_text = "Hero Action. Deal 4 damage to the villain."
    parsed = parser.parse(card_text, card_name="Test Card", card_type="event", cost=2)
    
    print(f"\nCard: Test Card")
    print(f"Text: {card_text}")
    print(f"Pattern confidence: {parsed.pattern_confidence:.2f}")
    print(f"Pattern matches: {len(parsed.pattern_matches)}")
    print(f"Damage amounts: {parsed.damage_amounts}")
    print(f"Damage target: {parsed.damage_target}")
    print(f"Has effects: {parsed.has_effects}")
    
    # Get effect summary
    summary = parser.get_effect_summary(parsed)
    print(f"\nEffect Summary:")
    print(json.dumps(summary, indent=2))


def demo_comparison():
    """Compare base parser vs enhanced parser."""
    print("\n" + "=" * 70)
    print("DEMO 4: Base Parser vs Enhanced Parser Comparison")
    print("=" * 70)
    
    from mcda.analytics.balance.text_parser import CardTextParser
    
    kb = CardKnowledgeBase()
    kb.load("data/processed/card_parser_full_pool.json")
    
    matcher = CardPatternMatcher(kb)
    base_parser = CardTextParser()
    enhanced_parser = EnhancedCardTextParser(matcher)
    
    test_cases = [
        "Deal 3 damage to villain",
        "Remove 2 threat from main scheme",
        "Heal 1 damage from hero",
        "Draw 2 cards",
    ]
    
    for text in test_cases:
        print(f"\nText: {text}")
        
        # Base parser
        base_parsed = base_parser.parse(text)
        print(f"  Base parser: damage={base_parsed.damage_amounts}, "
              f"threat={base_parsed.threat_amounts}")
        
        # Enhanced parser
        enhanced_parsed = enhanced_parser.parse(text)
        print(f"  Enhanced parser: damage={enhanced_parsed.damage_amounts}, "
              f"threat={enhanced_parsed.threat_amounts}")
        print(f"  Pattern confidence: {enhanced_parsed.pattern_confidence:.2f}")


def demo_effect_value_baselines(kb):
    """Demonstrate effect value baselines from knowledge base."""
    print("\n" + "=" * 70)
    print("DEMO 5: Effect Value Baselines from Knowledge Base")
    print("=" * 70)
    
    print("\nBaseline ER values from full pool data:")
    
    effect_types = ['damage', 'thwart', 'heal', 'draw']
    targets = ['villain', 'scheme', 'hero', 'player']
    
    for effect_type in effect_types:
        for target in targets:
            baseline = kb.get_effect_value_baseline(effect_type, target)
            if baseline > 0:
                print(f"  {effect_type} to {target}: {baseline:.2f}")
    
    # Show how this can improve evaluation
    print("\nExample: Evaluating 'Deal 3 damage to villain'")
    baseline_damage = kb.get_effect_value_baseline('damage', 'villain')
    print(f"  Baseline damage value: {baseline_damage:.2f} ER per damage")
    print(f"  3 damage would be worth: {3 * baseline_damage:.2f} ER")


def main():
    """Run all demonstrations."""
    print("\n" + "=" * 70)
    print("Knowledge Base Integration Demonstration")
    print("Using card_parser_full_pool.json (1,456 cards)")
    print("=" * 70)
    
    try:
        # Demo 1: Basic usage
        kb = demo_basic_usage()
        
        # Demo 2: Pattern matching
        demo_pattern_matching(kb)
        
        # Demo 3: Enhanced parser
        demo_enhanced_parser(kb)
        
        # Demo 4: Comparison
        demo_comparison()
        
        # Demo 5: Effect value baselines
        demo_effect_value_baselines(kb)
        
        print("\n" + "=" * 70)
        print("[OK] All demonstrations completed successfully!")
        print("=" * 70)
        print("\nKey Benefits of Knowledge Base Integration:")
        print("  1. Pattern matching provides confidence scores")
        print("  2. Rule-based extraction is more precise than regex")
        print("  3. Effect baselines from 1,456 cards improve evaluation")
        print("  4. Fallback to regex when patterns don't match")
        print("=" * 70)
        
    except FileNotFoundError as e:
        print(f"\n✗ Error: {e}")
        print("\nPlease ensure card_parser_full_pool.json exists in data/processed/")
        sys.exit(1)


if __name__ == "__main__":
    main()

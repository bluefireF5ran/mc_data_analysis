#!/usr/bin/env python3
"""
test_knowledge_base_integration.py - Test the knowledge base integration
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from mcda.analytics.balance.card_knowledge_base import CardKnowledgeBase
from mcda.analytics.balance.card_pattern_matcher import CardPatternMatcher
from mcda.analytics.balance.enhanced_text_parser import EnhancedCardTextParser
from mcda.analytics.balance.text_parser import CardTextParser


def test_basic_functionality():
    """Test basic knowledge base functionality."""
    print("=" * 70)
    print("TEST 1: Basic Knowledge Base Functionality")
    print("=" * 70)
    
    kb = CardKnowledgeBase()
    kb.load("data/processed/card_parser_full_pool.json")
    
    print(f"[OK] Loaded {len(kb.cards)} cards with {len(kb.effects)} effects")
    
    # Test effect statistics
    stats = kb.get_pattern_stats('damage')
    if stats:
        print(f"[OK] Damage stats: {stats['count']} effects, avg {stats['avg_value']:.2f}")
    
    # Test finding similar cards
    similar = kb.find_similar_cards(effect_type='damage', target='villain', max_results=3)
    print(f"[OK] Found {len(similar)} cards with damage to villain")
    
    return kb


def test_pattern_matching(kb):
    """Test pattern matching."""
    print("\n" + "=" * 70)
    print("TEST 2: Pattern Matching")
    print("=" * 70)
    
    matcher = CardPatternMatcher(kb)
    
    # Test with simple text
    test_cases = [
        ("Deal 3 damage to villain", "damage", 3, "villain"),
        ("Remove 2 threat from scheme", "thwart", 2, "scheme"),
        ("Heal 1 damage from hero", "heal", 1, "hero"),
        ("Draw 2 cards", "draw", 2, "player"),
    ]
    
    all_passed = True
    for text, expected_type, expected_value, expected_target in test_cases:
        match = matcher.match_pattern(text)
        
        if len(match.matches) > 0:
            m = match.matches[0]
            passed = (
                m.effect_type == expected_type and
                m.value == expected_value and
                m.target == expected_target
            )
            
            status = "[OK]" if passed else "[FAIL]"
            print(f"{status} '{text[:40]}...' -> {m.effect_type} {m.value} to {m.target}")
            
            if not passed:
                all_passed = False
        else:
            print(f"[FAIL] '{text[:40]}...' -> No matches found")
            all_passed = False
    
    return all_passed


def test_enhanced_parser(kb):
    """Test enhanced parser."""
    print("\n" + "=" * 70)
    print("TEST 3: Enhanced Parser")
    print("=" * 70)
    
    matcher = CardPatternMatcher(kb)
    enhanced_parser = EnhancedCardTextParser(matcher)
    
    test_cases = [
        ("Deal 4 damage to the villain", "Test Card 1", "event", 2),
        ("Remove 3 threat from main scheme", "Test Card 2", "event", 1),
        ("Heal 2 damage from hero", "Test Card 3", "event", 1),
    ]
    
    all_passed = True
    for text, name, card_type, cost in test_cases:
        parsed = enhanced_parser.parse(text, name, card_type, cost)
        
        has_effects = parsed.has_effects
        pattern_confidence = parsed.pattern_confidence
        
        passed = has_effects and pattern_confidence > 0.5
        status = "[OK]" if passed else "[FAIL]"
        
        print(f"{status} '{text[:40]}...' -> confidence: {pattern_confidence:.2f}, has_effects: {has_effects}")
        
        if not passed:
            all_passed = False
    
    return all_passed


def test_comparison(kb):
    """Test comparison between base and enhanced parser."""
    print("\n" + "=" * 70)
    print("TEST 4: Base vs Enhanced Parser Comparison")
    print("=" * 70)
    
    matcher = CardPatternMatcher(kb)
    base_parser = CardTextParser()
    enhanced_parser = EnhancedCardTextParser(matcher)
    
    test_cases = [
        "Deal 3 damage to villain",
        "Remove 2 threat from main scheme",
        "Heal 1 damage from hero",
        "Draw 2 cards",
    ]
    
    all_passed = True
    for text in test_cases:
        base_parsed = base_parser.parse(text)
        enhanced_parsed = enhanced_parser.parse(text)
        
        # Both should detect effects
        base_has_effects = (
            base_parsed.damage_amounts or
            base_parsed.threat_amounts or
            base_parsed.heal_amounts or
            base_parsed.draw_count > 0
        )
        
        enhanced_has_effects = enhanced_parsed.has_effects
        
        passed = base_has_effects and enhanced_has_effects
        status = "[OK]" if passed else "[FAIL]"
        
        print(f"{status} '{text[:40]}...' -> base: {base_has_effects}, enhanced: {enhanced_has_effects}")
        
        if not passed:
            all_passed = False
    
    return all_passed


def test_effect_baselines(kb):
    """Test effect value baselines."""
    print("\n" + "=" * 70)
    print("TEST 5: Effect Value Baselines")
    print("=" * 70)
    
    test_cases = [
        ('damage', 'villain'),
        ('thwart', 'scheme'),
        ('heal', 'hero'),
        ('draw', 'player'),
    ]
    
    all_passed = True
    for effect_type, target in test_cases:
        baseline = kb.get_effect_value_baseline(effect_type, target)
        passed = baseline > 0
        
        status = "[OK]" if passed else "[FAIL]"
        print(f"{status} {effect_type} to {target}: {baseline:.2f} ER")
        
        if not passed:
            all_passed = False
    
    return all_passed


def main():
    """Run all tests."""
    print("\n" + "=" * 70)
    print("Knowledge Base Integration Tests")
    print("=" * 70)
    
    try:
        # Run tests
        kb = test_basic_functionality()
        test1_passed = True
        
        test2_passed = test_pattern_matching(kb)
        test3_passed = test_enhanced_parser(kb)
        test4_passed = test_comparison(kb)
        test5_passed = test_effect_baselines(kb)
        
        # Summary
        print("\n" + "=" * 70)
        print("Test Summary")
        print("=" * 70)
        
        results = [
            ("Basic Functionality", test1_passed),
            ("Pattern Matching", test2_passed),
            ("Enhanced Parser", test3_passed),
            ("Parser Comparison", test4_passed),
            ("Effect Baselines", test5_passed),
        ]
        
        for test_name, passed in results:
            status = "[PASS]" if passed else "[FAIL]"
            print(f"{status} {test_name}")
        
        all_passed = all(passed for _, passed in results)
        
        print("\n" + "=" * 70)
        if all_passed:
            print("[OK] All tests passed!")
        else:
            print("[FAIL] Some tests failed")
        print("=" * 70)
        
        return 0 if all_passed else 1
        
    except FileNotFoundError as e:
        print(f"\n[ERROR] {e}")
        print("\nPlease ensure card_parser_full_pool.json exists in data/processed/")
        return 1


if __name__ == "__main__":
    sys.exit(main())

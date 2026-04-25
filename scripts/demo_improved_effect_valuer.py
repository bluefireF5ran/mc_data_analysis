#!/usr/bin/env python3
"""
demo_improved_effect_valuer.py - Demonstrate improved effect valuer

This script shows how the improved effect valuer uses:
1. Empirical baselines from card_parser_full_pool.json
2. Mechanic interactions from rules knowledge base
3. Context-aware effect valuation
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from mcda.analytics.core.improved_mechanic_values import ImprovedMechanicValues
from mcda.analytics.core.improved_effect_valuer import ImprovedEffectValuer
from mcda.analytics.core.villain_context import ContextualValues
from mcda.analytics.balance.text_parser import CardTextParser


def demo_improved_baselines():
    """Demonstrate improved ER baselines."""
    print("=" * 70)
    print("DEMO 1: Improved ER Baselines")
    print("=" * 70)
    
    imv = ImprovedMechanicValues()
    imv.load_card_data("data/processed/card_parser_full_pool.json")
    imv.compute_baselines()
    
    baselines = imv.get_er_baselines()
    
    print("\nKey ER Baselines (from 1,456 cards):")
    print("-" * 50)
    
    comparison = {
        "damage_er": ("Damage (per point)", 0.732, baselines.get("damage_er", 1.080)),
        "threat_er": ("Threat removal", 0.867, baselines.get("threat_er", 1.549)),
        "heal_er": ("Healing (per HP)", 1.100, baselines.get("heal_er", 1.588)),
        "draw_er": ("Card draw", 1.000, baselines.get("draw_er", 2.383)),
    }
    
    for key, (name, old, new) in comparison.items():
        diff_pct = ((new - old) / old) * 100
        print(f"{name:25} {old:6.3f} -> {new:6.3f}  ({diff_pct:+6.1f}%)")
    
    print("\nEffect Averages (raw values from cards):")
    print("-" * 50)
    
    # Show average effect values by target
    effect_targets = [
        ("damage_villain", "Damage to villain"),
        ("damage_minion", "Damage to minion"),
        ("thwart_scheme", "Thwart scheme"),
        ("heal_hero", "Heal hero"),
        ("draw_player", "Draw cards"),
    ]
    
    for key, name in effect_targets:
        baseline_key = f"{key}_avg"
        if baseline_key in baselines:
            print(f"{name:25} {baselines[baseline_key]:6.2f} points")


def demo_improved_valuer():
    """Demonstrate improved effect valuer."""
    print("\n" + "=" * 70)
    print("DEMO 2: Improved Effect Valuer")
    print("=" * 70)
    
    # Load improved baselines
    imv = ImprovedMechanicValues()
    imv.load_card_data("data/processed/card_parser_full_pool.json")
    imv.compute_baselines()
    baselines = imv.get_er_baselines()
    
    # Create context and valuer
    ctx = ContextualValues()
    valuer = ImprovedEffectValuer(ctx, baselines)
    
    # Test cases
    test_cases = [
        ("3 damage to villain", "damage", [3], "villain"),
        ("6 damage to villain (Razor Dive)", "damage", [6], "villain"),
        ("3 damage to each enemy", "damage", [3], "each_enemy"),
        ("2 threat to scheme", "thwart", [2], "scheme"),
        ("4 threat to main scheme", "thwart", [4], "main_scheme"),
        ("1 heal to hero", "heal", [1], "hero"),
        ("2 draw cards", "draw", 2, None),
    ]
    
    print("\nEffect Valuations:")
    print("-" * 50)
    
    for desc, effect_type, value, target in test_cases:
        if effect_type == "damage":
            er_value = valuer.value_damage([value] if isinstance(value, int) else value, target)
        elif effect_type == "thwart":
            er_value = valuer.value_threat([value] if isinstance(value, int) else value, target)
        elif effect_type == "heal":
            er_value = valuer.value_heal([value] if isinstance(value, int) else value, target)
        elif effect_type == "draw":
            er_value = valuer.value_draw(value)
        
        print(f"{desc:35} -> {er_value:6.3f} ER")


def demo_keyword_interactions():
    """Demonstrate mechanic interactions."""
    print("\n" + "=" * 70)
    print("DEMO 3: Mechanic Interactions")
    print("=" * 70)
    
    imv = ImprovedMechanicValues()
    imv.load_card_data("data/processed/card_parser_full_pool.json")
    imv.load_rules_kb("data/processed/rules_knowledge_base.json")
    imv.compute_baselines()
    imv.extract_mechanic_interactions()
    
    print("\nKeyword Impact on Effect Value:")
    print("-" * 50)
    
    for interaction in imv.interactions:
        status = "[+]" if interaction.impact_on_value > 1.0 else "[-]" if interaction.impact_on_value < 1.0 else "[=]"
        print(f"{status} {interaction.mechanic:12} {interaction.impact_on_value:5.2f}x  {interaction.description}")


def demo_card_evaluation():
    """Demonstrate card evaluation with improved valuer."""
    print("\n" + "=" * 70)
    print("DEMO 4: Card Evaluation with Improved Valuer")
    print("=" * 70)
    
    # Load improved baselines
    imv = ImprovedMechanicValues()
    imv.load_card_data("data/processed/card_parser_full_pool.json")
    imv.compute_baselines()
    baselines = imv.get_er_baselines()
    
    # Create context and valuer
    ctx = ContextualValues()
    valuer = ImprovedEffectValuer(ctx, baselines)
    
    # Parse a real card from the full pool
    parser = CardTextParser()
    
    # Test with simple card text
    card_texts = [
        ("Deal 3 damage to villain", 2),
        ("Remove 2 threat from scheme", 1),
        ("Heal 1 damage from hero", 1),
        ("Draw 2 cards", 0),
    ]
    
    print("\nCard Evaluation:")
    print("-" * 50)
    
    for text, cost in card_texts:
        parsed = parser.parse(text)
        summary = valuer.get_effect_summary(parsed)
        
        er_value = summary["total_value"]
        er_per_cost = er_value / (cost + 1) if cost > 0 else er_value
        
        print(f"\nCard: '{text}'")
        print(f"  Cost: {cost} (ER: {cost + 1})")
        print(f"  Effect value: {er_value:.3f} ER")
        print(f"  Efficiency: {er_per_cost:.3f} ER per ER spent")
        
        # Show breakdown
        for effect_type, data in summary.items():
            if isinstance(data, dict) and "value" in data and data["value"] > 0:
                print(f"    {effect_type}: {data['value']:.3f} ER")


def main():
    """Run all demonstrations."""
    print("\n" + "=" * 70)
    print("Improved Effect Valuer Demonstration")
    print("Using card_parser_full_pool.json (1,456 cards)")
    print("=" * 70)
    
    try:
        demo_improved_baselines()
        demo_improved_valuer()
        demo_keyword_interactions()
        demo_card_evaluation()
        
        print("\n" + "=" * 70)
        print("[OK] All demonstrations completed!")
        print("=" * 70)
        print("\nKey Improvements:")
        print("  1. ER baselines now based on 1,456 cards (not 150)")
        print("  2. Damage ER: 0.732 -> 1.080 (+47.5%)")
        print("  3. Draw ER: 1.000 -> 2.383 (+138.3%)")
        print("  4. Heal ER: 1.100 -> 1.588 (+44.3%)")
        print("  5. Mechanic interactions from rules knowledge base")
        print("=" * 70)
        
    except FileNotFoundError as e:
        print(f"\n[ERROR] {e}")
        print("\nPlease ensure data files exist in data/processed/")
        sys.exit(1)


if __name__ == "__main__":
    main()

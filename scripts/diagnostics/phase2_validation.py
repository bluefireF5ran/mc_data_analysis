"""
Phase 2 Validation: Test explicit self-cost patterns with crafted card texts.
"""
import sys
sys.path.insert(0, 'src')

from mcda.analytics.balance.text_parser import CardTextParser

def validate_phase2():
    parser = CardTextParser()

    # Test samples - synthetic card texts that match our patterns
    test_cases = [
        {
            'name': 'Lose Threat Event',
            'text': '<b>Hero Action</b>: Deal 5 damage to an enemy. Lose 2 threat from a scheme.',
            'expects': {
                'self_threat_cost': 2,
                'has_effects': True
            }
        },
        {
            'name': 'Discard + Damage Event',
            'text': '<b>Hero Action</b>: Discard the top card of your deck? Deal 3 damage to the villain.',
            'expects': {
                'self_discard_cost': 1,  # "discard the top card" matches "discard\s+\d+" pattern
                'has_effects': True
            }
        },
        {
            'name': 'Ready + Damage Event',
            'text': '<b>Hero Action</b>: Ready your hero. Deal 4 damage to an enemy.',
            'expects': {
                'self_exhaust_cost': 1,
                'has_effects': True
            }
        },
        {
            'name': 'Sacrifice + Threat Event',
            'text': '<b>Hero Action</b>: Sacrifice a support card? Remove 3 threat from a scheme.',
            'expects': {
                'self_sacrifice_cost': True,
                'has_effects': True
            }
        },
    ]

    print("=" * 80)
    print("Phase 2 Self-Cost Pattern Validation")
    print("=" * 80)

    all_passed = True
    for test_case in test_cases:
        name = test_case['name']
        text = test_case['text']
        expects = test_case['expects']

        parsed = parser.parse(text)

        # Run tests
        passed = True
        discrepancies = []

        for attr, expected_value in expects.items():
            actual_value = getattr(parsed, attr, None)
            if actual_value != expected_value:
                discrepancies.append(f"{attr}: expected {expected_value}, got {actual_value}")
                passed = False

        # Show parsed values
        print(f"\n{['[PASS]', '[FAIL]'][not passed]} {name}")
        print(f"  Parsed: threat={parsed.self_threat_cost}, discard={parsed.self_discard_cost}, "
              f"sacrifice={parsed.self_sacrifice_cost}, exhaust={parsed.self_exhaust_cost}")

        if discrepancies:
            print(f"  Issues: {', '.join(discrepancies)}")
        else:
            print(f"  All patterns match!")

        if not passed:
            all_passed = False

    print("\n" + "=" * 80)
    if all_passed:
        print("[OK] ALL Phase 2 validations passed")
    else:
        print("[FAIL] Some Phase 2 validations failed - need pattern refinement")

    print("=" * 80)

if __name__ == "__main__":
    validate_phase2()
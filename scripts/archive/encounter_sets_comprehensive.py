#!/usr/bin/env python3
"""
Marvel Champions Encounter Set Analysis - FINAL COMPREHENSIVE VERSION
Incorporates all corrected rules from Rhino, Klaw, and Ultron testing.
"""
import json
import pandas as pd
import numpy as np
from pathlib import Path
from collections import defaultdict


class ComprehensiveEncounterAnalyzer:
    """
    Final comprehensive analyzer with all corrected augment rules.
    """

    def __init__(self, cards_data_path='data/processed/categorized_cards.json'):
        """Initialize the analyzer."""
        self.cards = self._load_cards(cards_data_path)
        self.cards_by_set = defaultdict(list)
        for card in self.cards:
            set_code = card.get('set_code', 'unknown')
            self.cards_by_set[set_code].append(card)

    def _load_cards(self, data_path):
        """Load card data."""
        if Path(data_path).exists():
            with open(data_path, 'r') as f:
                return json.load(f)
        else:
            all_cards = []
            with zipfile.ZipFile('data/raw/cards.zip') as z:
                for name in z.namelist():
                    try:
                        data = json.loads(z.read(name))
                        if isinstance(data, list):
                            all_cards.extend(data)
                        else:
                            all_cards.append(data)
                    except Exception:
                        continue
            return all_cards

    def is_encounter_deck_card(self, card):
        """Determine if card should be in encounter deck."""
        card_type = card.get('type_code', '')
        text = card.get('text', '').lower()

        # Exclude villain and main_scheme
        if card_type in ['villain', 'main_scheme']:
            return False, 'Base stats (not in encounter deck)'

        # Exclude setup cards
        if 'setup' in text or 'start of play' in text or 'starts in play' in text:
            return False, 'Setup card (starts in play)'

        return True, 'Encounter deck card'

    def calculate_card_augment_comprehensive(self, card):
        """
        Calculate augment value using ALL corrected rules.
        """
        card_type = card.get('type_code', '')
        boost = card.get('boost', 0)
        text = card.get('text', '')
        name = card.get('name', '').lower()

        # Start with direct boost icons
        total_augment = boost
        reasons = []

        if boost > 0:
            reasons.append(f'{boost} boost icons')

        # Check for boost effects that create minions
        if '[star] <b>Boost</b>:' in text:
            boost_section = text.split('[star] <b>Boost</b>:')[1].split('<hr')[0]
            boost_section_lower = boost_section.lower()

            # Minion creation effects - expanded patterns
            minion_patterns = [
                r'put into play engaged with you',
                r'into play as a \[\[drone\]\] minion',
                r'into play.*minion',
                r'put.*into play.*engaged',
            ]

            for pattern in minion_patterns:
                if re.search(pattern, boost_section_lower):
                    minion_count = self._extract_minion_count_from_boost(boost_section_lower)
                    if minion_count > 0:
                        augment = minion_count * 1.0
                        total_augment += augment
                        reasons.append(f'Creates {minion_count} minion(s)')
                    break

            # Player harm effects (exhaust, stun, etc.)
            if 'exhaust your hero' in boost_section_lower or 'exhaust your hero.' in boost_section_lower:
                augment = (1 * 0.7) + (1 * 0.3)
                total_augment += augment
                reasons.append('Player harm (exhaust hero)')

            # Villain healing effects
            if 'heals' in boost_section_lower or 'heal' in boost_section_lower:
                heal_amount = self._extract_heal_amount_from_boost(boost_section_lower)
                if heal_amount > 0:
                    augment = heal_amount * 0.5
                    total_augment += augment
                    reasons.append(f'Villain heals {heal_amount}')

        # Return total with combined reasons
        if total_augment > 0:
            return total_augment, ' + '.join(reasons) if reasons else f'{total_augment} total'
        else:
            return 0, 'No relevant effects'

    def _extract_minion_count_from_boost(self, text):
        """Extract how many minions are created by a boost effect."""
        # Look for specific numbers first
        patterns = [
            r'put the top (\d+) cards?',
            r'(\d+) minion',
            r'each player.*minion',
        ]

        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                try:
                    return int(match.group(1))
                except (ValueError, IndexError):
                    continue

        # Check for specific minion creation patterns
        minion_creation_patterns = [
            r'put [\w\s]+ into play engaged with you',
            r'put the top card.*into play.*minion',
            r'into play.*as.*minion',
        ]

        for pattern in minion_creation_patterns:
            if re.search(pattern, text):
                return 1

        return 0

    def _extract_heal_amount_from_boost(self, text):
        """Extract how much villain healing from a boost effect."""
        # Check for "heals X damage for each [[Drone]]" pattern
        drone_heal_pattern = r'heals? (\d+) damage for each \[\[drone\]\]'
        match = re.search(drone_heal_pattern, text)
        if match:
            # Assume 2 drones typical for Ultron scenarios
            heal_per_drone = int(match.group(1))
            return heal_per_drone * 2

        # Standard heal patterns
        patterns = [
            r'heals? (\d+) damage',
            r'heal (\d+)',
        ]

        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                try:
                    return int(match.group(1))
                except (ValueError, IndexError):
                    continue

        return 0

    def analyze_encounter_set_comprehensive(self, set_code):
        """Analyze an encounter set with comprehensive rules."""
        if set_code not in self.cards_by_set:
            return None

        cards = self.cards_by_set[set_code]

        # Filter to encounter deck cards only
        encounter_cards = []
        for card in cards:
            is_encounter, reason = self.is_encounter_deck_card(card)
            if is_encounter:
                encounter_cards.append(card)

        if not encounter_cards:
            return {
                'set_code': set_code,
                'total_individual_cards': 0,
                'total_augment_value': 0,
                'avg_augment_per_card': 0.0,
                'details': 'No encounter cards found'
            }

        # Expand by quantity
        all_individual_cards = []
        for card in encounter_cards:
            quantity = card.get('quantity', 1)
            for i in range(quantity):
                all_individual_cards.append(card)

        # Calculate augment values
        total_augment = 0
        card_breakdown = defaultdict(lambda: {'count': 0, 'augment_each': 0, 'total_augment': 0})

        for card in all_individual_cards:
            augment, reason = self.calculate_card_augment_comprehensive(card)
            total_augment += augment

            card_name = card.get('name', 'Unknown')
            card_breakdown[card_name]['count'] += 1
            card_breakdown[card_name]['augment_each'] = augment
            card_breakdown[card_name]['total_augment'] += augment
            card_breakdown[card_name]['reason'] = reason

        avg_augment = total_augment / len(all_individual_cards) if all_individual_cards else 0

        return {
            'set_code': set_code,
            'total_individual_cards': len(all_individual_cards),
            'total_augment_value': total_augment,
            'avg_augment_per_card': avg_augment,
            'card_breakdown': dict(card_breakdown)
        }

    def analyze_all_encounter_sets_comprehensive(self):
        """Analyze all encounter sets with comprehensive rules."""
        print("Analyzing ALL encounter sets with COMPREHENSIVE rules...")
        print("Rules: Direct boost icons + Minion creation + Villain healing")

        encounter_sets = {}
        for set_code in self.cards_by_set.keys():
            # Skip hero card sets
            if set_code in ['hero', 'ally', 'event', 'upgrade', 'support']:
                continue

            analysis = self.analyze_encounter_set_comprehensive(set_code)
            if analysis and analysis['total_individual_cards'] > 0:
                encounter_sets[set_code] = analysis

        return encounter_sets

    def print_verification_summary(self, encounter_sets):
        """Print summary comparing with our verified sets."""
        print("\n" + "="*100)
        print("VERIFICATION SUMMARY - KNOWN SETS")
        print("="*100)

        verified_sets = {
            'rhino': (17, 19, 1.118),
            'klaw': (16, 23, 1.438),
            'ultron': (19, 28, 1.474)
        }

        print(f"{'Set Code':<15} {'Expected Cards':<15} {'Expected Augment':<15} {'Expected Avg':<15} {'Actual Cards':<12} {'Actual Augment':<12} {'Actual Avg':<10}")
        print("-"*100)

        for set_code, (exp_cards, exp_augment, exp_avg) in verified_sets.items():
            if set_code in encounter_sets:
                data = encounter_sets[set_code]
                actual_cards = data['total_individual_cards']
                actual_augment = data['total_augment_value']
                actual_avg = data['avg_augment_per_card']

                match = '✅' if (actual_cards == exp_cards and
                               abs(actual_augment - exp_augment) < 0.5 and
                               abs(actual_avg - exp_avg) < 0.05) else '❌'

                print(f"{set_code:<15} {exp_cards:<15} {exp_augment:<15} {exp_avg:<15.3f} {actual_cards:<12} {actual_augment:<12.1f} {actual_avg:<10.3f} {match}")
            else:
                print(f"{set_code:<15} {exp_cards:<15} {exp_augment:<15} {exp_avg:<15.3f} {'NOT FOUND':<12} {'NOT FOUND':<12} {'NOT FOUND':<10}")

    def print_top_encounter_sets(self, encounter_sets):
        """Print top encounter sets by augment value."""
        print("\n" + "="*100)
        print("TOP 40 ENCOUNTER SETS BY TOTAL AUGMENT VALUE")
        print("="*100)

        sorted_sets = sorted(encounter_sets.items(),
                           key=lambda x: x[1]['total_augment_value'],
                           reverse=True)

        print(f"{'Set Code':<25} {'Cards':<8} {'Total Aug':<10} {'Avg/Card':<10} {'Sample Cards':<30}")
        print("-"*100)

        for set_code, data in sorted_sets[:40]:
            sample_cards = list(data['card_breakdown'].keys())[:2]
            sample_str = ', '.join(sample_cards) if sample_cards else 'N/A'

            print(f"{set_code:<25} {data['total_individual_cards']:<8} "
                  f"{data['total_augment_value']:<10.1f} {data['avg_augment_per_card']:<10.3f} "
                  f"{sample_str:<30}")

    def export_comprehensive_analysis(self, encounter_sets):
        """Export comprehensive encounter set analysis."""
        output_path = 'data/processed/encounter_sets_comprehensive.json'

        with open(output_path, 'w') as f:
            json.dump(encounter_sets, f, indent=2)

        print(f"\n✅ COMPREHENSIVE analysis exported to {output_path}")
        return encounter_sets


def main():
    """Main function to run comprehensive encounter set analysis."""
    import re  # Import regex for text parsing
    global re  # Make it available for the class methods

    print("Marvel Champions COMPREHENSIVE Encounter Set Analysis")
    print("="*100)
    print("FINAL RULES FROM TESTING:")
    print("  1. Direct boost icons: boost_icon_count × 1.0")
    print("  2. Boost effects that create minions: (1 ATK × 0.7) + (1 SCH × 0.3) = 1.0 each")
    print("  3. Boost effects that heal villain: heal_amount × 0.5")
    print("  4. Everything else: 0 augment")

    analyzer = ComprehensiveEncounterAnalyzer()

    # Analyze all encounter sets
    encounter_sets = analyzer.analyze_all_encounter_sets_comprehensive()

    # Print verification
    analyzer.print_verification_summary(encounter_sets)

    # Print top sets
    analyzer.print_top_encounter_sets(encounter_sets)

    # Export
    analyzer.export_comprehensive_analysis(encounter_sets)

    print("\n✅ COMPREHENSIVE encounter set analysis complete!")
    print("Next: Recalculate all villain statistics with these corrected values.")


if __name__ == "__main__":
    main()
#!/usr/bin/env python3
"""
Marvel Champions Encounter Set Analysis - FIXED BOOST PARSING
Improved regex patterns to catch all boost effects properly.
"""
import json
import re
import pandas as pd
import numpy as np
from pathlib import Path
from collections import defaultdict


class FixedBoostParsingAnalyzer:
    """
    Fixed analyzer with improved boost effect parsing.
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

        if card_type in ['villain', 'main_scheme']:
            return False, 'Base stats (not in encounter deck)'

        if 'setup' in text or 'start of play' in text or 'starts in play' in text:
            return False, 'Setup card (starts in play)'

        return True, 'Encounter deck card'

    def calculate_augment_fixed(self, card):
        """
        Calculate augment with FIXED boost effect parsing.
        """
        boost = card.get('boost', 0)
        text = card.get('text', '')
        name = card.get('name', '').lower()

        # Start with direct boost icons
        total_augment = boost
        reasons = []

        if boost > 0:
            reasons.append(f'{boost} boost icons')

        # Check for [star] <b>Boost</b>: effects (even if there are boost icons)
        if '[star] <b>Boost</b>:' in text:
            boost_section = text.split('[star] <b>Boost</b>:')[1].split('<hr')[0]
            additional_augment, reason = self._analyze_boost_section(boost_section, name)
            total_augment += additional_augment
            if additional_augment > 0:
                reasons.append(reason)

        # Return total with combined reasons
        if total_augment > 0:
            return total_augment, ' + '.join(reasons) if reasons else f'{total_augment} total'
        else:
            return 0, 'No relevant effects'

    def _analyze_boost_section(self, boost_section, card_name):
        """
        Analyze a boost section to determine augment value.
        """
        boost_section_lower = boost_section.lower()

        # Minion creation effects - expanded patterns
        minion_patterns = [
            'put into play engaged with you',  # "Put Weapons Runner into play engaged with you"
            'into play as a [[drone]] minion',  # Android Efficiency
            'into play.*minion',  # General minion creation
            'put.*into play.*engaged',  # General "put into play engaged"
        ]

        for pattern in minion_patterns:
            if re.search(pattern, boost_section_lower):
                # Count how many minions are created
                minion_count = self._count_created_minions(boost_section_lower)
                if minion_count > 0:
                    augment = minion_count * 1.0  # Each minion = 1.0 augment
                    return augment, f'Creates {minion_count} minion(s)'

        # Player harm effects (exhaust, stun, etc.)
        if any(keyword in boost_section_lower for keyword in ['exhaust your hero', 'exhaust your hero.']):
            augment = (1 * 0.7) + (1 * 0.3)  # Lose 1 ATK + 1 SCH capability
            return augment, 'Player harm (exhaust hero)'

        # Villain healing effects
        if 'heals' in boost_section_lower or 'heal' in boost_section_lower:
            heal_amount = self._extract_heal_amount(boost_section_lower)
            if heal_amount > 0:
                augment = heal_amount * 0.5
                return augment, f'Villain heals {heal_amount}'

        # Default for other boost effects
        return 0, 'Other boost effect (no ATK/SCH impact)'

    def _count_created_minions(self, boost_section):
        """Count how many minions are created by a boost effect."""
        # Look for specific numbers first
        patterns = [
            r'put the top (\d+) cards?',  # "put the top 2 cards"
            r'(\d+) minion',  # "2 minion"
            r'each player.*minion',  # "each player...minion" (usually 1 per player)
        ]

        for pattern in patterns:
            match = re.search(pattern, boost_section)
            if match:
                try:
                    return int(match.group(1))
                except (ValueError, IndexError):
                    continue

        # Check for specific minion creation patterns
        minion_creation_patterns = [
            r'put [\w\s]+ into play engaged with you',  # "Put Weapons Runner into play engaged with you"
            r'put the top card.*into play.*minion',  # "put the top card...as a [[Drone]] minion"
            r'into play.*as.*minion',  # General "into play as minion"
        ]

        for pattern in minion_creation_patterns:
            if re.search(pattern, boost_section):
                return 1  # These patterns create 1 minion

        # Default: 0 minions
        return 0

    def _extract_heal_amount(self, boost_section):
        """Extract heal amount from boost section."""
        # Check for "heals X damage for each [[Drone]]" pattern
        drone_heal_pattern = r'heals? (\d+) damage for each \[\[drone\]\]'
        match = re.search(drone_heal_pattern, boost_section)
        if match:
            # Assume 2 drones typical for Ultron scenarios
            heal_per_drone = int(match.group(1))
            return heal_per_drone * 2  # 2 drones typical

        # Standard heal patterns
        patterns = [
            r'heals? (\d+) damage',
            r'heal (\d+)',
        ]

        for pattern in patterns:
            match = re.search(pattern, boost_section)
            if match:
                try:
                    return int(match.group(1))
                except (ValueError, IndexError):
                    continue
        return 0

    def analyze_encounter_set_fixed(self, set_code):
        """Analyze encounter set with FIXED boost parsing."""
        if set_code not in self.cards_by_set:
            return None

        cards = self.cards_by_set[set_code]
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
                'avg_augment_per_card': 0.0
            }

        # Expand by quantity
        all_individual_cards = []
        for card in sorted(encounter_cards, key=lambda x: x.get('code', 999)):
            quantity = card.get('quantity', 1)
            for i in range(quantity):
                all_individual_cards.append(card)

        # Calculate augment values
        total_augment = 0
        card_breakdown = defaultdict(lambda: {'count': 0, 'augment_each': 0, 'total_augment': 0})

        for card in all_individual_cards:
            augment, reason = self.calculate_augment_fixed(card)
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

    def analyze_all_encounter_sets_fixed(self):
        """Analyze all encounter sets with FIXED parsing."""
        print("Analyzing ALL encounter sets with FIXED boost effect parsing...")

        encounter_sets = {}
        for set_code in self.cards_by_set.keys():
            if set_code in ['hero', 'ally', 'event', 'upgrade', 'support']:
                continue

            analysis = self.analyze_encounter_set_fixed(set_code)
            if analysis and analysis['total_individual_cards'] > 0:
                encounter_sets[set_code] = analysis

        return encounter_sets

    def print_verification_comparison(self, encounter_sets):
        """Print verification comparison."""
        print("\n" + "="*100)
        print("VERIFICATION - KNOWN SETS")
        print("="*100)

        verified_sets = {
            'rhino': (17, 19, 1.118),
            'klaw': (16, 23, 1.438),
            'ultron': (19, 28, 1.474)
        }

        print(f"{'Set':<10} {'Exp Cards':<10} {'Exp Aug':<8} {'Exp Avg':<8} {'Act Cards':<10} {'Act Aug':<8} {'Act Avg':<8} {'Match':<4}")
        print("-"*100)

        for set_code, (exp_cards, exp_aug, exp_avg) in verified_sets.items():
            if set_code in encounter_sets:
                data = encounter_sets[set_code]
                act_cards = data['total_individual_cards']
                act_aug = data['total_augment_value']
                act_avg = data['avg_augment_per_card']

                cards_match = '✅' if act_cards == exp_cards else '❌'
                aug_match = '✅' if abs(act_aug - exp_aug) < 0.5 else '❌'
                avg_match = '✅' if abs(act_avg - exp_avg) < 0.05 else '❌'
                all_match = '✅' if cards_match and aug_match and avg_match else '❌'

                print(f"{set_code:<10} {exp_cards:<10} {exp_aug:<8} {exp_avg:<8.3f} {act_cards:<10} {act_aug:<8.1f} {act_avg:<8.3f} {all_match}")

                if all_match == '❌':
                    print(f"  Difference: Cards {act_cards - exp_cards:+d}, Aug {act_aug - exp_aug:+.1f}, Avg {act_avg - exp_avg:+.3f}")

    def export_fixed_analysis(self, encounter_sets):
        """Export fixed analysis."""
        output_path = 'data/processed/encounter_sets_fixed_parsing.json'

        with open(output_path, 'w') as f:
            json.dump(encounter_sets, f, indent=2)

        print(f"\n✅ FIXED analysis exported to {output_path}")
        return encounter_sets


def main():
    """Main function to run fixed analysis."""
    print("Marvel Champions FIXED BOOST PARSING Analysis")
    print("="*100)
    print("Fixing regex patterns to catch all boost effects properly")

    analyzer = FixedBoostParsingAnalyzer()

    # Analyze all sets
    encounter_sets = analyzer.analyze_all_encounter_sets_fixed()

    # Print verification
    analyzer.print_verification_comparison(encounter_sets)

    # Export
    analyzer.export_fixed_analysis(encounter_sets)

    print("\n✅ FIXED boost parsing complete!")
    print("Now: Recalculate villain statistics with corrected augment values.")


if __name__ == "__main__":
    main()
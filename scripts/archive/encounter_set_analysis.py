#!/usr/bin/env python3
"""
Marvel Champions Encounter Set Analysis System
Analyzes encounter sets for augment values to improve villain statistics.
"""
import json
import zipfile
import pandas as pd
import numpy as np
from pathlib import Path
from collections import defaultdict
import re


class EncounterSetAnalyzer:
    """
    Analyze encounter sets for augment values (cards that boost villain ATK/SCH).
    """

    def __init__(self, cards_data_path='data/processed/categorized_cards.json'):
        """Initialize the analyzer with card data."""
        self.cards = self._load_cards(cards_data_path)

        # Group cards by set_code
        self.cards_by_set = defaultdict(list)
        for card in self.cards:
            set_code = card.get('set_code', 'unknown')
            self.cards_by_set[set_code].append(card)

    def _load_cards(self, data_path):
        """Load card data from JSON file."""
        if Path(data_path).exists():
            with open(data_path, 'r') as f:
                return json.load(f)
        else:
            return self._load_from_zip('data/raw/cards.zip')

    def _load_from_zip(self, zip_path):
        """Load cards directly from zip file."""
        all_cards = []
        with zipfile.ZipFile(zip_path) as z:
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

    def is_augment_card(self, card):
        """
        Determine if a card is an augment card (boosts villain stats).
        Augment cards are encounter cards that can increase villain ATK/SCH.
        """
        text = card.get('text', '').lower()
        card_type = card.get('type_code', '')
        dorso = card.get('dorso_category', '')

        # Must be encounter card
        if dorso != 'ORANGE':
            return False

        # Exclude villain and main_scheme cards (base stats, not augments)
        if card_type in ['villain', 'main_scheme']:
            return False

        # Exclude setup cards and cards that start in play
        if 'setup' in text or 'start of play' in text or 'starts in play' in text:
            return False

        # Check for augment keywords
        augment_keywords = [
            'boost',
            'acceleration',
            'when this card is revealed',
            'when revealed',
            'surge',
            'per',
            'each'
        ]

        # Minions always have potential to augment (villainous keyword)
        if card_type == 'minion':
            return True

        # Treacheries with boost effects
        if card_type == 'treachery':
            # Check for boost icons or augment effects
            if 'boost' in text or any(kw in text for kw in augment_keywords):
                return True

        # Side schemes can add threat (augment scheme phase)
        if card_type == 'side_scheme':
            return True

        return False

    def calculate_card_augment_value(self, card):
        """
        Calculate the augment value of a single card.
        Returns dict with atk_augment and sch_augment values.
        """
        text = card.get('text', '').lower()
        card_type = card.get('type_code', '')
        boost_icons = card.get('boost', 0)

        augment = {
            'atk_augment': 0.0,
            'sch_augment': 0.0,
            'boost_icons': boost_icons,
            'card_type': card_type,
            'is_villainous': 'villainous' in text
        }

        # Boost icons directly augment both ATK and SCH
        if boost_icons > 0:
            augment['atk_augment'] += boost_icons
            augment['sch_augment'] += boost_icons

        # Villainous minions get boost cards (potential +2 each on average)
        if augment['is_villainous']:
            augment['atk_augment'] += 2.0  # Average boost card value
            augment['sch_augment'] += 2.0

        # Treacheries with specific effects
        if card_type == 'treachery':
            # Look for specific augment patterns
            if 'deal' in text and 'damage' in text:
                # Extract damage amount if possible
                damage_match = re.search(r'deal\s+(\d+)\s+damage', text)
                if damage_match:
                    augment['atk_augment'] += int(damage_match.group(1)) * 0.3  # Reduced probability

            if 'place' in text and ('threat' in text or 'scheme' in text):
                # Extract threat amount if possible
                threat_match = re.search(r'place\s+(\d+)\s+threat', text)
                if threat_match:
                    augment['sch_augment'] += int(threat_match.group(1)) * 0.3  # Reduced probability

        # Side schemes always add to sch phase
        if card_type == 'side_scheme':
            # Side schemes with starting threat add to sch calculations
            starting_threat = card.get('starting_threat', 0) or card.get('threat', 0)
            if starting_threat > 0:
                augment['sch_augment'] += starting_threat * 0.1  # Ongoing threat contribution

        return augment

    def analyze_encounter_set(self, set_code):
        """
        Analyze a single encounter set for augment values.
        """
        if set_code not in self.cards_by_set:
            return None

        cards = self.cards_by_set[set_code]
        augment_cards = [c for c in cards if self.is_augment_card(c)]

        if not augment_cards:
            return {
                'set_code': set_code,
                'total_cards': len(cards),
                'augment_cards': 0,
                'avg_atk_augment': 0.0,
                'avg_sch_augment': 0.0,
                'total_boost_icons': 0,
                'details': 'No augment cards found'
            }

        # Calculate augment values
        total_atk_augment = 0.0
        total_sch_augment = 0.0
        total_boost_icons = 0

        for card in augment_cards:
            augment = self.calculate_card_augment_value(card)
            total_atk_augment += augment['atk_augment']
            total_sch_augment += augment['sch_augment']
            total_boost_icons += augment['boost_icons']

        # Average per card in the set
        avg_atk_augment = total_atk_augment / len(cards)
        avg_sch_augment = total_sch_augment / len(cards)

        return {
            'set_code': set_code,
            'total_cards': len(cards),
            'augment_cards': len(augment_cards),
            'avg_atk_augment': avg_atk_augment,
            'avg_sch_augment': avg_sch_augment,
            'total_boost_icons': total_boost_icons,
            'total_atk_augment': total_atk_augment,
            'total_sch_augment': total_sch_augment
        }

    def analyze_all_encounter_sets(self):
        """Analyze all encounter sets in the database."""
        print("Analyzing all encounter sets...")

        encounter_sets = {}
        for set_code in self.cards_by_set.keys():
            # Skip villain-specific sets (they contain the villain card)
            # and hero card sets
            if set_code in ['hero', 'ally', 'event', 'upgrade', 'support']:
                continue

            analysis = self.analyze_encounter_set(set_code)
            if analysis and analysis['augment_cards'] > 0:
                encounter_sets[set_code] = analysis

        return encounter_sets

    def print_encounter_set_summary(self, encounter_sets):
        """Print summary of encounter set analysis."""
        print("\n" + "="*80)
        print("ENCOUNTER SET AUGMENT ANALYSIS")
        print("="*80)

        # Sort by total augment value
        sorted_sets = sorted(encounter_sets.items(),
                           key=lambda x: x[1]['total_atk_augment'] + x[1]['total_sch_augment'],
                           reverse=True)

        print(f"\nTotal encounter sets with augments: {len(sorted_sets)}")
        print("\nTop 20 encounter sets by total augment value:")
        print(f"{'Set Code':<25} {'Cards':<6} {'Augments':<10} {'ATK+':<6} {'SCH+':<6} {'Boost+':<6}")
        print("-" * 70)

        for set_code, data in sorted_sets[:20]:
            print(f"{set_code:<25} {data['total_cards']:<6} {data['augment_cards']:<10} "
                  f"{data['avg_atk_augment']:<6.2f} {data['avg_sch_augment']:<6.2f} {data['total_boost_icons']:<6}")

    def export_encounter_set_data(self, encounter_sets):
        """Export encounter set analysis to JSON."""
        output_path = 'data/processed/encounter_set_augments.json'

        with open(output_path, 'w') as f:
            json.dump(encounter_sets, f, indent=2)

        print(f"\n✅ Encounter set data exported to {output_path}")

        return encounter_sets


def main():
    """Main function to run encounter set analysis."""
    print("Marvel Champions Encounter Set Analysis System")
    print("="*80)

    analyzer = EncounterSetAnalyzer()

    # Analyze all encounter sets
    encounter_sets = analyzer.analyze_all_encounter_sets()

    # Print summary
    analyzer.print_encounter_set_summary(encounter_sets)

    # Export data
    analyzer.export_encounter_set_data(encounter_sets)

    print("\n✅ Encounter set analysis complete!")
    print("Next: Build villain deck analyzer using encounter set data.")


if __name__ == "__main__":
    main()
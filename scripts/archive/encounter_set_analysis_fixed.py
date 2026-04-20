#!/usr/bin/env python3
"""
Marvel Champions Encounter Set Analysis System - FIXED VERSION
Properly counts individual cards with quantities for accurate augment analysis.
"""
import json
import zipfile
import pandas as pd
import numpy as np
from pathlib import Path
from collections import defaultdict


class EncounterSetAnalyzerFixed:
    """
    Fixed analyzer that properly counts individual cards with quantities.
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

    def is_encounter_card(self, card):
        """Determine if a card should be in the encounter deck."""
        card_type = card.get('type_code', '')
        text = card.get('text', '').lower()

        # Exclude villain and main_scheme cards (base stats, not encounter cards)
        if card_type in ['villain', 'main_scheme']:
            return False, 'Base stats (not in encounter deck)'

        # Exclude setup cards and cards that start in play
        if 'setup' in text or 'start of play' in text or 'starts in play' in text:
            return False, 'Setup card (starts in play)'

        # All other encounter cards go in the deck
        return True, 'Encounter deck card'

    def calculate_card_augment_value(self, card):
        """
        Calculate the augment value of a single card.
        Based on Rhino example: only boost icons count as augments.
        """
        text = card.get('text', '').lower()
        card_type = card.get('type_code', '')
        boost = card.get('boost', 0)

        # Only cards with boost icons contribute to augment
        if boost > 0:
            return boost, f'{boost} boost icons'

        # Everything else is 0 augment (including side schemes without boost)
        return 0, 'No boost icons'

    def analyze_encounter_set_fixed(self, set_code):
        """
        Analyze a single encounter set with proper quantity counting.
        """
        if set_code not in self.cards_by_set:
            return None

        cards = self.cards_by_set[set_code]

        # Filter to only encounter deck cards
        encounter_cards = []
        for card in cards:
            is_encounter, reason = self.is_encounter_card(card)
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

        # Expand by quantity to get actual card count
        all_individual_cards = []
        for card in encounter_cards:
            quantity = card.get('quantity', 1)
            for i in range(quantity):
                all_individual_cards.append(card)

        # Calculate augment values
        total_augment = 0
        card_breakdown = defaultdict(lambda: {'count': 0, 'augment_each': 0, 'total_augment': 0})

        for card in all_individual_cards:
            augment, reason = self.calculate_card_augment_value(card)
            total_augment += augment

            card_name = card.get('name', 'Unknown')
            card_breakdown[card_name]['count'] += 1
            card_breakdown[card_name]['augment_each'] = augment
            card_breakdown[card_name]['total_augment'] += augment

        # Calculate statistics
        avg_augment = total_augment / len(all_individual_cards) if all_individual_cards else 0

        return {
            'set_code': set_code,
            'total_individual_cards': len(all_individual_cards),
            'total_augment_value': total_augment,
            'avg_augment_per_card': avg_augment,
            'card_breakdown': dict(card_breakdown)
        }

    def analyze_all_encounter_sets_fixed(self):
        """Analyze all encounter sets with the fixed logic."""
        print("Analyzing all encounter sets with CORRECTED logic...")
        print("Now properly counting individual cards with quantities.")

        encounter_sets = {}
        for set_code in self.cards_by_set.keys():
            # Skip hero card sets
            if set_code in ['hero', 'ally', 'event', 'upgrade', 'support']:
                continue

            analysis = self.analyze_encounter_set_fixed(set_code)
            if analysis and analysis['total_individual_cards'] > 0:
                encounter_sets[set_code] = analysis

        return encounter_sets

    def print_encounter_set_summary_fixed(self, encounter_sets):
        """Print summary of corrected encounter set analysis."""
        print("\n" + "="*100)
        print("ENCOUNTER SET AUGMENT ANALYSIS - CORRECTED VERSION")
        print("="*100)

        # Sort by total augment value
        sorted_sets = sorted(encounter_sets.items(),
                           key=lambda x: x[1]['total_augment_value'],
                           reverse=True)

        print(f"\nTotal encounter sets analyzed: {len(encounter_sets)}")
        print("\nTop 30 encounter sets by total augment value:")
        print(f"{'Set Code':<25} {'Cards':<8} {'Total Aug':<10} {'Avg/Card':<10} {'Sample Cards':<40}")
        print("-" * 100)

        for set_code, data in sorted_sets[:30]:
            # Get sample cards from breakdown
            sample_cards = list(data['card_breakdown'].keys())[:3]
            sample_str = ', '.join(sample_cards) if sample_cards else 'N/A'

            print(f"{set_code:<25} {data['total_individual_cards']:<8} "
                  f"{data['total_augment_value']:<10} {data['avg_augment_per_card']:<10.3f} "
                  f"{sample_str:<40}")

    def export_encounter_set_data_fixed(self, encounter_sets):
        """Export corrected encounter set analysis to JSON."""
        output_path = 'data/processed/encounter_set_augments_fixed.json'

        with open(output_path, 'w') as f:
            json.dump(encounter_sets, f, indent=2)

        print(f"\n✅ CORRECTED encounter set data exported to {output_path}")

        return encounter_sets


def main():
    """Main function to run corrected encounter set analysis."""
    print("Marvel Champions Encounter Set Analysis System - CORRECTED VERSION")
    print("="*100)
    print("FIXED: Now properly counting individual cards with quantities")
    print("Based on Rhino verification: 17 cards, 19 augment, avg 1.118 per card")

    analyzer = EncounterSetAnalyzerFixed()

    # First verify Rhino set is correct
    print("\nVERIFYING RHINO SET:")
    rhino_analysis = analyzer.analyze_encounter_set_fixed('rhino')
    if rhino_analysis:
        print(f"  Total cards: {rhino_analysis['total_individual_cards']} (should be 17)")
        print(f"  Total augment: {rhino_analysis['total_augment_value']} (should be 19)")
        print(f"  Avg per card: {rhino_analysis['avg_augment_per_card']:.3f} (should be 1.118)")

        if rhino_analysis['total_individual_cards'] == 17 and rhino_analysis['total_augment_value'] == 19:
            print("  ✅ Rhino set VERIFIED CORRECT!")
        else:
            print("  ❌ Rhino set still has errors")

    # Analyze all encounter sets
    encounter_sets = analyzer.analyze_all_encounter_sets_fixed()

    # Print summary
    analyzer.print_encounter_set_summary_fixed(encounter_sets)

    # Export data
    analyzer.export_encounter_set_data_fixed(encounter_sets)

    print("\n✅ CORRECTED encounter set analysis complete!")
    print("Next: Recalculate villain statistics with corrected augment data.")


if __name__ == "__main__":
    main()
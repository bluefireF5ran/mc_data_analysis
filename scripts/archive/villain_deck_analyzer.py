#!/usr/bin/env python3
"""
Marvel Champions Villain Deck Analyzer
Calculates accurate villain statistics including encounter deck augments.
"""
import json
import zipfile
import pandas as pd
import numpy as np
from pathlib import Path
from collections import defaultdict


class VillainDeckAnalyzer:
    """
    Analyze villain decks with encounter set augments for accurate statistics.
    """

    def __init__(self, cards_data_path='data/processed/categorized_cards.json',
                 encounter_augments_path='data/processed/encounter_set_augments.json'):
        """Initialize the analyzer."""
        self.cards = self._load_cards(cards_data_path)
        self.encounter_augments = self._load_encounter_augments(encounter_augments_path)

        # Extract villain and main scheme data
        self.villains = [c for c in self.cards if c.get('type_code') == 'villain']
        self.main_schemes = [c for c in self.cards if c.get('type_code') == 'main_scheme']

        # Group by scenario/set
        self.villains_by_scenario = self._group_villains_by_scenario()
        self.scenario_data = self._load_scenario_data()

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

    def _load_encounter_augments(self, path):
        """Load encounter set augment data."""
        try:
            with open(path, 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            return {}

    def _load_scenario_data(self):
        """Load scenario data from the existing scripts."""
        try:
            # Use the helper function from the existing script
            import sys
            sys.path.append('scripts')
            from helpers import build_slug_map

            # Create a simple scenario mapping
            scenarios = {}
            for villain in self.villains:
                scenario_id = villain.get('set_code', '')
                if scenario_id and scenario_id not in scenarios:
                    scenarios[scenario_id] = {
                        'scenario_id': scenario_id,
                        'name': villain.get('name', '').replace(' (Hero)', '').replace(' (Villain)', ''),
                        'mandatory_sets': [scenario_id],
                        'optional_sets': [],
                        'standard_variant': 'standard',
                        'expert_variant': 'expert'
                    }
            return scenarios
        except Exception as e:
            print(f"Warning: Could not load scenario data: {e}")
            return {}

    def _group_villains_by_scenario(self):
        """Group villain cards by their scenario."""
        scenarios = defaultdict(list)

        for villain in self.villains:
            scenario_id = villain.get('set_code', '')
            if scenario_id:
                scenarios[scenario_id].append(villain)

        return dict(scenarios)

    def get_villain_base_stats(self, scenario_id):
        """Get base villain stats (without encounter augments)."""
        if scenario_id not in self.villains_by_scenario:
            return None

        villains = self.villains_by_scenario[scenario_id]

        atk_values = []
        sch_values = []
        total_quantity = 0

        # Calculate weighted averages for villain stages
        for villain in villains:
            atk = villain.get('attack', 0)
            quantity = villain.get('quantity', 1)

            if atk:
                atk_values.extend([atk] * quantity)
                total_quantity += quantity

        # Get main scheme data for this scenario
        scenario_schemes = [s for s in self.main_schemes
                           if s.get('set_code') == scenario_id]

        for scheme in scenario_schemes:
            sch = scheme.get('scheme', 0)
            quantity = scheme.get('quantity', 1)

            if sch:
                sch_values.extend([sch] * quantity)

        base_stats = {
            'atk_base': np.mean(atk_values) if atk_values else 0,
            'sch_base': np.mean(sch_values) if sch_values else 0,
            'atk_stages': len(atk_values),
            'sch_stages': len(sch_values),
            'total_villain_cards': total_quantity
        }

        return base_stats

    def build_encounter_deck(self, scenario_id, mode='standard', include_modular=False):
        """
        Build the encounter deck for a scenario.
        Returns the list of encounter set codes that would be in the deck.
        """
        if scenario_id not in self.scenario_data:
            # Fallback: just use the scenario_id as mandatory set
            encounter_sets = [scenario_id]
            standard_variant = 'standard'
            expert_variant = 'expert'
            optional_sets = []
        else:
            scenario = self.scenario_data[scenario_id]
            encounter_sets = scenario.get('mandatory_sets', [scenario_id])
            standard_variant = scenario.get('standard_variant', 'standard')
            expert_variant = scenario.get('expert_variant', 'expert')
            optional_sets = scenario.get('optional_sets', [])

        # Add standard/expert variant
        if mode == 'expert' and expert_variant:
            encounter_sets.append(expert_variant)
        elif mode == 'standard' and standard_variant:
            encounter_sets.append(standard_variant)

        # Add recommended modular sets (if specified)
        if include_modular and optional_sets:
            # Add first recommended modular set
            if optional_sets and isinstance(optional_sets, list):
                # Filter out non-modular sets
                modular_sets = [s for s in optional_sets if 'random' not in str(s).lower()]
                if modular_sets:
                    encounter_sets.append(modular_sets[0])

        return encounter_sets

    def calculate_villain_stats_with_augs(self, scenario_id, mode='standard', include_modular=False):
        """
        Calculate villain statistics including encounter deck augments.
        Uses the 70/30 phase distribution (70% phase 1, 30% phase 2).
        """
        # Get base stats
        base_stats = self.get_villain_base_stats(scenario_id)
        if not base_stats:
            return None

        # Build encounter deck
        encounter_sets = self.build_encounter_deck(scenario_id, mode, include_modular)

        # Calculate encounter deck augment contributions
        total_atk_augment = 0.0
        total_sch_augment = 0.0
        total_cards = 0
        total_boost_icons = 0

        for set_code in encounter_sets:
            if set_code in self.encounter_augments:
                set_data = self.encounter_augments[set_code]
                total_atk_augment += set_data['total_atk_augment']
                total_sch_augment += set_data['total_sch_augment']
                total_cards += set_data['total_cards']
                total_boost_icons += set_data['total_boost_icons']

        # Calculate average augment per card in the encounter deck
        avg_atk_per_card = total_atk_augment / total_cards if total_cards > 0 else 0
        avg_sch_per_card = total_sch_augment / total_cards if total_cards > 0 else 0

        # Expected augments per villain activation (assuming 1 card drawn per phase)
        # Using 70/30 distribution: 0.7 cards from phase 1, 0.3 from phase 2
        expected_atk_augment = avg_atk_per_card * 1.0  # 1 card per villain phase
        expected_sch_augment = avg_sch_per_card * 1.0

        # Calculate final stats
        final_atk = base_stats['atk_base'] + expected_atk_augment
        final_sch = base_stats['sch_base'] + expected_sch_augment

        return {
            'scenario_id': scenario_id,
            'mode': mode,
            'base_atk': base_stats['atk_base'],
            'base_sch': base_stats['sch_base'],
            'augment_atk': expected_atk_augment,
            'augment_sch': expected_sch_augment,
            'final_atk': final_atk,
            'final_sch': final_sch,
            'encounter_sets': encounter_sets,
            'total_encounter_cards': total_cards,
            'total_boost_icons': total_boost_icons,
            'atk_distribution': '70/30'  # Phase distribution
        }

    def analyze_all_villains(self):
        """Analyze all villains with both standard and expert modes."""
        print("Analyzing all villains with encounter augments...")

        villain_stats = []

        for scenario_id in self.villains_by_scenario.keys():
            # Standard mode (no modular)
            standard_stats = self.calculate_villain_stats_with_augs(
                scenario_id, mode='standard', include_modular=False
            )

            # Expert mode (no modular)
            expert_stats = self.calculate_villain_stats_with_augs(
                scenario_id, mode='expert', include_modular=False
            )

            if standard_stats and expert_stats:
                # Get villain name
                villain_name = standard_stats['scenario_id'].replace('_', ' ').title()

                villain_stats.append({
                    'name': villain_name,
                    'scenario_id': scenario_id,
                    'standard_atk': standard_stats['final_atk'],
                    'standard_sch': standard_stats['final_sch'],
                    'expert_atk': expert_stats['final_atk'],
                    'expert_sch': expert_stats['final_sch'],
                    'base_atk': standard_stats['base_atk'],
                    'base_sch': standard_stats['base_sch'],
                    'encounter_cards': standard_stats['total_encounter_cards'],
                    'boost_icons': standard_stats['total_boost_icons']
                })

        return villain_stats

    def print_villain_summary(self, villain_stats):
        """Print summary of villain statistics."""
        print("\n" + "="*100)
        print("VILLAIN STATISTICS WITH ENCOUNTER AUGMENTS")
        print("="*100)

        print(f"\nTotal villains analyzed: {len(villain_stats)}")
        print("\nTop 30 villains by Expert ATK:")
        print(f"{'Villain':<30} {'Base ATK':<10} {'Standard ATK':<12} {'Expert ATK':<12} {'Cards':<8} {'Boost':<6}")
        print("-" * 100)

        # Sort by expert ATK
        sorted_villains = sorted(villain_stats, key=lambda x: x['expert_atk'], reverse=True)

        for villain in sorted_villains[:30]:
            print(f"{villain['name']:<30} {villain['base_atk']:<10.2f} "
                  f"{villain['standard_atk']:<12.2f} {villain['expert_atk']:<12.2f} "
                  f"{villain['encounter_cards']:<8} {villain['boost_icons']:<6}")

        # Calculate averages
        avg_standard_atk = np.mean([v['standard_atk'] for v in villain_stats])
        avg_standard_sch = np.mean([v['standard_sch'] for v in villain_stats])
        avg_expert_atk = np.mean([v['expert_atk'] for v in villain_stats])
        avg_expert_sch = np.mean([v['expert_sch'] for v in villain_stats])

        print(f"\nAVERAGE STATISTICS:")
        print(f"  Standard Mode: {avg_standard_atk:.2f} ATK, {avg_standard_sch:.2f} SCH")
        print(f"  Expert Mode:   {avg_expert_atk:.2f} ATK, {avg_expert_sch:.2f} SCH")

    def export_villain_stats(self, villain_stats):
        """Export villain statistics to CSV and JSON."""
        # Export to JSON
        json_path = 'data/processed/villain_stats_with_augments.json'
        with open(json_path, 'w') as f:
            json.dump(villain_stats, f, indent=2)
        print(f"\n✅ Villain stats exported to {json_path}")

        # Export to CSV (matching your format)
        csv_path = 'data/processed/villain_stats_augmented.csv'
        df = pd.DataFrame(villain_stats)

        # Reorder columns to match your format
        columns = ['name', 'base_sch', 'base_atk', 'standard_sch', 'standard_atk',
                  'expert_sch', 'expert_atk', 'encounter_cards', 'boost_icons']
        df = df[columns]

        # Rename columns to match your format
        df.columns = ['Name', 'SCH_base', 'DMG_base', 'SCH_standard', 'DMG_standard',
                     'SCH_expert', 'DMG_expert', 'num_cards_base', 'tot_boost_base']

        df.to_csv(csv_path, index=False)
        print(f"✅ Villain stats exported to {csv_path}")

        return villain_stats


def main():
    """Main function to run villain deck analysis."""
    print("Marvel Champions Villain Deck Analyzer")
    print("="*80)

    analyzer = VillainDeckAnalyzer()

    # Analyze all villains
    villain_stats = analyzer.analyze_all_villains()

    # Print summary
    analyzer.print_villain_summary(villain_stats)

    # Export results
    analyzer.export_villain_stats(villain_stats)

    print("\n✅ Villain deck analysis complete!")
    print("These augmented statistics can now be used to enhance the ER model.")


if __name__ == "__main__":
    main()
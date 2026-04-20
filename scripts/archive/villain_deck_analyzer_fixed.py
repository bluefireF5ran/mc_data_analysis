#!/usr/bin/env python3
"""
Marvel Champions Villain Deck Analyzer - FIXED VERSION
Uses corrected encounter set augment data for accurate statistics.
"""
import json
import pandas as pd
import numpy as np
from pathlib import Path
from collections import defaultdict


class VillainDeckAnalyzerFixed:
    """
    Analyze villain decks using CORRECTED encounter set augment data.
    """

    def __init__(self, cards_data_path='data/processed/categorized_cards.json',
                 encounter_augments_path='data/processed/encounter_set_augments_fixed.json'):
        """Initialize the analyzer."""
        self.cards = self._load_cards(cards_data_path)
        self.encounter_augments = self._load_encounter_augments(encounter_augments_path)

        # Extract villain and main scheme data
        self.villains = [c for c in self.cards if c.get('type_code') == 'villain']
        self.main_schemes = [c for c in self.cards if c.get('type_code') == 'main_scheme']

        # Group by scenario/set
        self.villains_by_scenario = self._group_villains_by_scenario()

    def _load_cards(self, data_path):
        """Load card data."""
        if Path(data_path).exists():
            with open(data_path, 'r') as f:
                return json.load(f)
        else:
            # Fallback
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
        """Load CORRECTED encounter set augment data."""
        try:
            with open(path, 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            print(f"Warning: Could not load {path}")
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

        sch_values = []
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

    def build_encounter_deck_sets(self, scenario_id):
        """
        Build the list of encounter set codes for a scenario.
        For now, using simple logic: scenario_id + standard + expert
        """
        encounter_sets = []

        # Core villain set
        if scenario_id in self.encounter_augments:
            encounter_sets.append(scenario_id)

        # Standard variant
        if 'standard' in self.encounter_augments:
            encounter_sets.append('standard')

        # Expert variant
        if 'expert' in self.encounter_augments:
            encounter_sets.append('expert')

        return encounter_sets

    def calculate_villain_stats_with_corrected_augs(self, scenario_id, mode='standard'):
        """
        Calculate villain statistics using CORRECTED encounter deck augments.
        """
        # Get base stats
        base_stats = self.get_villain_base_stats(scenario_id)
        if not base_stats:
            return None

        # Build encounter deck sets
        encounter_sets = self.build_encounter_deck_sets(scenario_id)

        # Calculate encounter deck augment contributions using CORRECTED data
        total_cards = 0
        total_augment = 0

        for set_code in encounter_sets:
            if set_code in self.encounter_augments:
                set_data = self.encounter_augments[set_code]
                total_cards += set_data['total_individual_cards']
                total_augment += set_data['total_augment_value']

        # Calculate average augment per card in the encounter deck
        avg_augment_per_card = total_augment / total_cards if total_cards > 0 else 0

        # Expected augments per villain activation (assuming 1 card drawn per phase)
        expected_augment = avg_augment_per_card * 1.0

        # Calculate final stats
        final_atk = base_stats['atk_base'] + expected_augment
        final_sch = base_stats['sch_base'] + expected_augment

        return {
            'scenario_id': scenario_id,
            'mode': mode,
            'base_atk': base_stats['atk_base'],
            'base_sch': base_stats['sch_base'],
            'augment_atk': expected_augment,
            'augment_sch': expected_augment,
            'final_atk': final_atk,
            'final_sch': final_sch,
            'encounter_sets': encounter_sets,
            'total_encounter_cards': total_cards,
            'total_augment_value': total_augment
        }

    def analyze_all_villains_corrected(self):
        """Analyze all villains using CORRECTED augment data."""
        print("Analyzing all villains with CORRECTED encounter augment data...")

        villain_stats = []

        for scenario_id in self.villains_by_scenario.keys():
            # Standard mode
            standard_stats = self.calculate_villain_stats_with_corrected_augs(
                scenario_id, mode='standard'
            )

            # Expert mode
            expert_stats = self.calculate_villain_stats_with_corrected_augs(
                scenario_id, mode='expert'
            )

            if standard_stats and expert_stats:
                # Get villain name
                villain_name = scenario_id.replace('_', ' ').title()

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
                    'total_augment': standard_stats['total_augment_value']
                })

        return villain_stats

    def print_villain_summary_corrected(self, villain_stats):
        """Print summary of CORRECTED villain statistics."""
        print("\n" + "="*100)
        print("VILLAIN STATISTICS WITH CORRECTED ENCOUNTER AUGMENTS")
        print("="*100)

        print(f"\nTotal villains analyzed: {len(villain_stats)}")
        print("\nTop 30 villains by Expert ATK:")
        print(f"{'Villain':<30} {'Base ATK':<10} {'Standard ATK':<12} {'Expert ATK':<12} {'Cards':<8} {'Augment':<8}")
        print("-" * 100)

        # Sort by expert ATK
        sorted_villains = sorted(villain_stats, key=lambda x: x['expert_atk'], reverse=True)

        for villain in sorted_villains[:30]:
            print(f"{villain['name']:<30} {villain['base_atk']:<10.2f} "
                  f"{villain['standard_atk']:<12.2f} {villain['expert_atk']:<12.2f} "
                  f"{villain['encounter_cards']:<8} {villain['total_augment']:<8.1f}")

        # Calculate averages
        avg_standard_atk = np.mean([v['standard_atk'] for v in villain_stats])
        avg_standard_sch = np.mean([v['standard_sch'] for v in villain_stats])
        avg_expert_atk = np.mean([v['expert_atk'] for v in villain_stats])
        avg_expert_sch = np.mean([v['expert_sch'] for v in villain_stats])

        print(f"\nAVERAGE STATISTICS (CORRECTED):")
        print(f"  Standard Mode: {avg_standard_atk:.2f} ATK, {avg_standard_sch:.2f} SCH")
        print(f"  Expert Mode:   {avg_expert_atk:.2f} ATK, {avg_expert_sch:.2f} SCH")

        print(f"\nCOMPARISON WITH PREVIOUS VERSION:")
        print(f"  Previous Expert ATK: 2.93 (incorrect)")
        print(f"  CORRECTED Expert ATK: {avg_expert_atk:.2f}")
        print(f"  Difference: {avg_expert_atk - 2.93:.2f}")

    def export_villain_stats_corrected(self, villain_stats):
        """Export CORRECTED villain statistics to CSV and JSON."""
        # Export to JSON
        json_path = 'data/processed/villain_stats_corrected.json'
        with open(json_path, 'w') as f:
            json.dump(villain_stats, f, indent=2)
        print(f"\n✅ CORRECTED villain stats exported to {json_path}")

        # Export to CSV (matching your format)
        csv_path = 'data/processed/villain_stats_corrected.csv'
        df = pd.DataFrame(villain_stats)

        # Reorder columns to match your format
        columns = ['name', 'base_sch', 'base_atk', 'standard_sch', 'standard_atk',
                  'expert_sch', 'expert_atk', 'encounter_cards', 'total_augment']
        df = df[columns]

        # Rename columns to match your format
        df.columns = ['Name', 'SCH_base', 'DMG_base', 'SCH_standard', 'DMG_standard',
                     'SCH_expert', 'DMG_expert', 'num_cards_base', 'tot_augment_base']

        df.to_csv(csv_path, index=False)
        print(f"✅ CORRECTED villain stats exported to {csv_path}")

        return villain_stats


def main():
    """Main function to run CORRECTED villain deck analysis."""
    print("Marvel Champions Villain Deck Analyzer - CORRECTED VERSION")
    print("="*100)
    print("Using CORRECTED encounter set augment data (properly counting card quantities)")

    analyzer = VillainDeckAnalyzerFixed()

    # Analyze all villains
    villain_stats = analyzer.analyze_all_villains_corrected()

    # Print summary
    analyzer.print_villain_summary_corrected(villain_stats)

    # Export results
    analyzer.export_villain_stats_corrected(villain_stats)

    print("\n✅ CORRECTED villain deck analysis complete!")
    print("These CORRECTED statistics can now update the ER model.")


if __name__ == "__main__":
    main()
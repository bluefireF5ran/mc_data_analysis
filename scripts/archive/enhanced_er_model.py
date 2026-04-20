#!/usr/bin/env python3
"""
Marvel Champions Enhanced ER Model with Accurate Villain Statistics
Uses real gameplay data from encounter deck analysis for accurate valuations.
"""
import json
import pandas as pd
import numpy as np
from pathlib import Path


class EnhancedERModel:
    """
    Enhanced Effective Resources model using accurate villain statistics.
    """

    def __init__(self):
        """Initialize the enhanced model."""
        # Load the augmented villain statistics
        self.villain_stats = self._load_villain_stats()
        self.er_baseline_values = self._load_er_baseline_values()

    def _load_villain_stats(self):
        """Load augmented villain statistics."""
        csv_path = 'data/processed/villain_stats_augmented.csv'
        json_path = 'data/processed/villain_stats_with_augments.json'

        try:
            # Try CSV first (your format)
            df = pd.read_csv(csv_path)

            # Calculate averages
            return {
                'standard_atk_mean': df['DMG_standard'].mean(),
                'standard_sch_mean': df['SCH_standard'].mean(),
                'expert_atk_mean': df['DMG_expert'].mean(),
                'expert_sch_mean': df['SCH_expert'].mean(),
                'total_villains': len(df),
                'source': 'augmented_villain_analysis'
            }
        except Exception as e:
            print(f"Warning: Could not load villain stats: {e}")
            # Fallback to basic stats
            return {
                'standard_atk_mean': 2.71,
                'standard_sch_mean': 0.56,
                'expert_atk_mean': 2.93,
                'expert_sch_mean': 0.84,
                'total_villains': 56,
                'source': 'estimated_augmented_stats'
            }

    def _load_er_baseline_values(self):
        """Load the ER baseline values from event card analysis."""
        json_path = 'data/processed/effect_valuations_er_summary.json'

        try:
            with open(json_path, 'r') as f:
                return json.load(f)
        except Exception as e:
            print(f"Warning: Could not load ER baseline values: {e}")
            return {}

    def calculate_enhanced_valuations(self):
        """
        Calculate enhanced valuations using accurate villain statistics.
        """
        print("\n" + "="*80)
        print("ENHANCED ER MODEL WITH ACCURATE VILLAIN STATISTICS")
        print("="*80)

        stats = self.villain_stats

        print(f"\nVILLAIN STATISTICS (Augmented with encounter decks):")
        print(f"  Source: {stats['source']}")
        print(f"  Total Villains: {stats['total_villains']}")
        print(f"  Standard Mode: {stats['standard_atk_mean']:.2f} ATK, {stats['standard_sch_mean']:.2f} SCH")
        print(f"  Expert Mode:   {stats['expert_atk_mean']:.2f} ATK, {stats['expert_sch_mean']:.2f} SCH")

        print(f"\nENHANCED CONTEXTUAL VALUES:")

        # Calculate contextual values for Expert mode (most common for analysis)
        expert_atk = stats['expert_atk_mean']
        expert_sch = stats['expert_sch_mean']

        contextual_values = {}

        # Block value: Prevent 1 full villain attack
        if 'block' in self.er_baseline_values:
            # How many ER to prevent 1 villain attack worth of damage
            er_to_prevent_attack = (self.er_baseline_values['block'] * expert_atk)
            contextual_values['prevent_villain_attack'] = {
                'er_cost': er_to_prevent_attack,
                'description': f'Prevent 1 villain attack ({expert_atk:.1f} DMG)',
                'villain_atk': expert_atk
            }
            print(f"  Prevent 1 villain attack ({expert_atk:.1f} DMG): {er_to_prevent_attack:.2f} ER")

        # Threat removal value: Remove 1 full scheme worth of threat
        if 'threat_removal' in self.er_baseline_values:
            # For threat, we need to think differently - it's about removing accumulated threat
            # Average scheme places 2-3 threat per turn, so let's use that
            avg_scheme_threat = 2.0  # Base scheme value
            er_to_remove_threat = (self.er_baseline_values['threat_removal'] * avg_scheme_threat)
            contextual_values['remove_scheme_threat'] = {
                'er_cost': er_to_remove_threat,
                'description': f'Remove 1 full scheme ({avg_scheme_threat:.1f} THW)',
                'scheme_threat': avg_scheme_threat
            }
            print(f"  Remove 1 full scheme ({avg_scheme_threat:.1f} THW): {er_to_remove_threat:.2f} ER")

        # Damage value: Deal 1 full villain attack worth of damage
        if 'damage' in self.er_baseline_values:
            er_to_match_attack = (self.er_baseline_values['damage'] * expert_atk)
            contextual_values['match_villain_attack'] = {
                'er_cost': er_to_match_attack,
                'description': f'Deal 1 villain attack worth ({expert_atk:.1f} DMG)',
                'villain_atk': expert_atk
            }
            print(f"  Deal 1 villain attack worth ({expert_atk:.1f} DMG): {er_to_match_attack:.2f} ER")

        return contextual_values

    def print_baseline_comparison(self):
        """Compare old vs new baseline values."""
        print(f"\n" + "="*80)
        print("BASELINE VALUE COMPARISON")
        print("="*80)

        print(f"\nOLD BASELINE (Basic villain stats):")
        print(f"  Villain ATK: 2.15, SCH: 2.00")
        print(f"  Prevent 1 attack: 1.613 ER")
        print(f"  Remove 1 scheme: 2.000 ER")

        stats = self.villain_stats
        print(f"\nNEW BASELINE (Augmented villain stats):")
        print(f"  Villain ATK: {stats['expert_atk_mean']:.2f}, SCH: {stats['expert_sch_mean']:.2f}")
        print(f"  Prevent 1 attack: {(self.er_baseline_values.get('block', 1.0) * stats['expert_atk_mean']):.2f} ER")
        print(f"  Remove 1 scheme: {(self.er_baseline_values.get('threat_removal', 1.0) * 2.0):.2f} ER")

        # Calculate the percentage increase
        atk_increase = ((stats['expert_atk_mean'] - 2.15) / 2.15) * 100
        print(f"\n  ATK increase: {atk_increase:.1f}% higher with encounter deck augments")

    def print_enhanced_card_evaluation_guide(self):
        """Print enhanced card evaluation guide."""
        print(f"\n" + "="*80)
        print("ENHANCED CARD EVALUATION GUIDE (Using Accurate Villain Stats)")
        print("="*80)

        stats = self.villain_stats
        expert_atk = stats['expert_atk_mean']

        print(f"\nEFFICIENCY BENCHMARKS (Expert Mode):")
        print(f"  Villain deals {expert_atk:.1f} damage per attack")
        print(f"  Cards should be evaluated against realistic threat levels")

        print(f"\nCARD EFFICIENCY CATEGORIES:")
        print(f"  ⭐⭐⭐ Excellent: >1.5 units per ER (50% above baseline)")
        print(f"  ⭐⭐ Good: 1.2-1.5 units per ER (20-50% above baseline)")
        print(f"  ⭐ Average: 1.0-1.2 units per ER (baseline to 20% above)")
        print(f"  ⚠️ Below Average: <1.0 units per ER (below baseline)")

        print(f"\nEXAMPLE EVALUATIONS:")
        print(f"  Swinging Web Kick: 3 cost, 8 damage = 4 ER for 8 DMG")
        print(f"    Damage per ER: 8/4 = 2.0 (Excellent! 50% above 1.333 baseline)")
        print(f"    Efficiency: 2.0/1.333 = 150%")

        print(f"\n  Basic Block Event: 1 cost, 3 block = 2 ER for 3 block")
        print(f"    Block per ER: 3/2 = 1.5 (Good! 50% above 1.0 baseline)")
        print(f"    Efficiency: 1.5/1.0 = 150%")

    def export_enhanced_model(self):
        """Export enhanced model data."""
        output_path = 'data/processed/enhanced_er_model.json'

        export_data = {
            'villain_statistics': self.villain_stats,
            'er_baseline_values': self.er_baseline_values,
            'contextual_values': self.calculate_enhanced_valuations(),
            'metadata': {
                'model_type': 'enhanced_er_with_augmented_villain_stats',
                'er_formula': 'printed_cost + 1',
                'villain_stats_source': 'encounter_deck_augmented_analysis',
                'recommended_for_expert_mode': True
            }
        }

        with open(output_path, 'w') as f:
            json.dump(export_data, f, indent=2)

        print(f"\n✅ Enhanced ER model exported to {output_path}")

        return export_data


def main():
    """Main function to run enhanced ER model."""
    print("Marvel Champions Enhanced ER Model")
    print("="*80)
    print("Incorporating accurate villain statistics from encounter deck analysis")

    model = EnhancedERModel()

    # Calculate enhanced valuations
    model.calculate_enhanced_valuations()

    # Print comparison
    model.print_baseline_comparison()

    # Print evaluation guide
    model.print_enhanced_card_evaluation_guide()

    # Export enhanced model
    model.export_enhanced_model()

    print(f"\n✅ Enhanced ER model complete!")
    print("Card evaluations should now use these more accurate villain statistics.")


if __name__ == "__main__":
    main()
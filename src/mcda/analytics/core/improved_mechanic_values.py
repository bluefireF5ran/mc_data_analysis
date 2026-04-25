"""
improved_mechanic_values.py - Enhanced mechanic valuation using rules + card data

This module improves upon mechanic_values.py by:
1. Using card_parser_full_pool.json (1,456 cards) for empirical baselines
2. Incorporating rules knowledge base for mechanic interactions
3. Providing more precise effect valuations based on actual card data

Usage:
    from mcda.analytics.core.improved_mechanic_values import ImprovedMechanicValues
    
    imv = ImprovedMechanicValues()
    imv.load_card_data("data/processed/card_parser_full_pool.json")
    imv.load_rules_kb("data/processed/rules_knowledge_base.json")
    
    # Get improved ER baselines
    baselines = imv.get_er_baselines()
"""

import json
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from collections import defaultdict, Counter
import math


@dataclass
class EffectBaseline:
    """Empirical baseline for an effect type."""
    effect_type: str
    target: str
    count: int
    avg_value: float
    median_value: float
    value_range: Tuple[int, int]
    er_per_unit: float  # ER cost per unit of effect
    confidence: float  # 0.0 to 1.0, based on sample size


@dataclass
class MechanicInteraction:
    """Mechanic interaction from rules knowledge base."""
    mechanic: str
    description: str
    impact_on_value: float  # Multiplier (e.g., 1.0 = no change, 1.2 = 20% more valuable)
    source: str  # Rule reference


class ImprovedMechanicValues:
    """
    Enhanced mechanic valuation using rules + card data.
    
    This module computes improved ER baselines and effect values by:
    1. Analyzing 1,456 cards from card_parser_full_pool.json
    2. Incorporating rules knowledge for mechanic interactions
    3. Providing confidence scores for each baseline
    """

    def __init__(self):
        self.card_data: List[Dict] = []
        self.rules_kb: Dict = {}
        self.baselines: Dict[str, EffectBaseline] = {}
        self.interactions: List[MechanicInteraction] = []
        
        # Current baselines from mechanic_values.py (for comparison)
        self.current_baselines = {
            "damage_er": 0.732,
            "threat_er": 0.867,
            "block_er": 0.732,
            "draw_er": 1.000,
            "heal_er": 1.100,
            "prevent_er": 0.593,
        }

    def load_card_data(self, path: str) -> None:
        """Load card data from card_parser_full_pool.json."""
        with open(path, 'r', encoding='utf-8') as f:
            self.card_data = json.load(f)
        
        print(f"[OK] Loaded {len(self.card_data)} cards")

    def load_rules_kb(self, path: str) -> None:
        """Load rules knowledge base."""
        with open(path, 'r', encoding='utf-8') as f:
            self.rules_kb = json.load(f)
        
        print(f"[OK] Loaded rules KB with {len(self.rules_kb.get('glossary', []))} entries")

    def compute_baselines(self) -> None:
        """Compute empirical baselines from card data."""
        # Extract all effects
        all_effects = []
        for card in self.card_data:
            card_type = card.get('type', '')
            cost = card.get('cost', 0)
            for effect in card.get('effects', []):
                all_effects.append({
                    'effect_type': effect.get('type', ''),
                    'value': effect.get('value', 0),
                    'target': effect.get('target', ''),
                    'card_type': card_type,
                    'cost': cost,
                    'card_name': card.get('name', ''),
                })
        
        # Group effects by type and target
        effect_groups = defaultdict(list)
        for effect in all_effects:
            key = (effect['effect_type'], effect['target'])
            effect_groups[key].append(effect)
        
        # Compute baselines for each group
        for (effect_type, target), effects in effect_groups.items():
            values = [e['value'] for e in effects]
            costs = [e['cost'] for e in effects if e['cost'] > 0]
            
            if not values:
                continue
            
            avg_value = sum(values) / len(values)
            median_value = sorted(values)[len(values) // 2]
            value_range = (min(values), max(values))
            
            # Compute ER per unit (if we have cost data)
            # ER = cost + 1 (standard Marvel Champions calculation)
            if costs:
                avg_cost = sum(costs) / len(costs)
                er_per_unit = (avg_cost + 1) / avg_value if avg_value > 0 else 0
            else:
                # Default to current baselines if no cost data
                er_per_unit = self.current_baselines.get(
                    f"{effect_type}_er", 1.0
                )
            
            # Confidence based on sample size
            confidence = min(1.0, math.log10(len(values) + 1) / 2)
            
            baseline = EffectBaseline(
                effect_type=effect_type,
                target=target,
                count=len(values),
                avg_value=avg_value,
                median_value=median_value,
                value_range=value_range,
                er_per_unit=er_per_unit,
                confidence=confidence
            )
            
            key = f"{effect_type}_{target}"
            self.baselines[key] = baseline
        
        print(f"[OK] Computed {len(self.baselines)} effect baselines")

    def extract_mechanic_interactions(self) -> None:
        """Extract mechanic interactions from rules knowledge base."""
        glossary = self.rules_kb.get('glossary', [])
        
        # Define key mechanics to extract
        key_mechanics = [
            ('OVERKILL', 'Overkill damage spills to villain'),
            ('PIERCING', 'Piercing ignores tough status'),
            ('RETALIATE', 'Retaliate deals damage back'),
            ('GUARD', 'Guard prevents villain attacks'),
            ('PATROL', 'Patrol prevents thwarting'),
            ('STALWART', 'Stalwart prevents stun/confuse'),
            ('STEADY', 'Steady requires 2 status cards'),
            ('SURGE', 'Surge reveals additional encounter cards'),
        ]
        
        for mechanic_name, description in key_mechanics:
            # Find matching glossary entry
            for entry in glossary:
                if mechanic_name in entry.get('term', '').upper():
                    # Estimate impact on value (simplified)
                    impact = 1.0  # Default no change
                    
                    if 'OVERKILL' in mechanic_name:
                        impact = 1.2  # Overkill is valuable
                    elif 'PIERCING' in mechanic_name:
                        impact = 1.1  # Piercing is situationally valuable
                    elif 'RETALIATE' in mechanic_name:
                        impact = 1.15  # Retaliate is valuable
                    elif 'STALWART' in mechanic_name:
                        impact = 0.9  # Stalwart reduces status value
                    elif 'STEADY' in mechanic_name:
                        impact = 0.85  # Steady reduces status value
                    
                    interaction = MechanicInteraction(
                        mechanic=mechanic_name,
                        description=description,
                        impact_on_value=impact,
                        source=entry.get('id', '')
                    )
                    self.interactions.append(interaction)
                    break
        
        print(f"[OK] Extracted {len(self.interactions)} mechanic interactions")

    def get_er_baselines(self) -> Dict[str, float]:
        """Get improved ER baselines."""
        baselines = {}
        
        # Key effect types to baseline
        effect_targets = [
            ('damage', 'villain'),
            ('damage', 'minion'),
            ('thwart', 'scheme'),
            ('heal', 'hero'),
            ('draw', 'player'),
        ]
        
        for effect_type, target in effect_targets:
            key = f"{effect_type}_{target}"
            if key in self.baselines:
                baseline = self.baselines[key]
                baselines[f"{effect_type}_er"] = baseline.er_per_unit
                baselines[f"{effect_type}_{target}_avg"] = baseline.avg_value
        
        return baselines

    def get_effect_value_baseline(self, effect_type: str, target: str = None) -> float:
        """Get baseline value for an effect type."""
        if target:
            key = f"{effect_type}_{target}"
        else:
            # Find first matching baseline
            for k, v in self.baselines.items():
                if k.startswith(f"{effect_type}_"):
                    return v.avg_value
            return 0.0
        
        if key in self.baselines:
            return self.baselines[key].avg_value
        return 0.0

    def compare_with_current(self) -> Dict:
        """Compare new baselines with current baselines."""
        new_baselines = self.get_er_baselines()
        
        comparison = {}
        for key, current_value in self.current_baselines.items():
            new_value = new_baselines.get(key, current_value)
            
            if current_value > 0:
                diff_pct = ((new_value - current_value) / current_value) * 100
            else:
                diff_pct = 0
            
            comparison[key] = {
                'current': current_value,
                'new': new_value,
                'diff_pct': diff_pct,
                'improved': abs(new_value - current_value) > 0.01
            }
        
        return comparison

    def export_baselines(self, output_path: str) -> None:
        """Export baselines to JSON."""
        baselines_data = {
            'baselines': {
                k: {
                    'effect_type': v.effect_type,
                    'target': v.target,
                    'count': v.count,
                    'avg_value': v.avg_value,
                    'median_value': v.median_value,
                    'value_range': v.value_range,
                    'er_per_unit': v.er_per_unit,
                    'confidence': v.confidence,
                }
                for k, v in self.baselines.items()
            },
            'interactions': [
                {
                    'mechanic': i.mechanic,
                    'description': i.description,
                    'impact_on_value': i.impact_on_value,
                    'source': i.source,
                }
                for i in self.interactions
            ],
            'comparison': self.compare_with_current(),
        }
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(baselines_data, f, indent=2, ensure_ascii=False)
        
        print(f"[OK] Exported baselines to {output_path}")

    def print_summary(self) -> None:
        """Print summary of baselines."""
        print("\n" + "=" * 70)
        print("IMPROVED ER BASELINES SUMMARY")
        print("=" * 70)
        
        print("\nEffect Baselines (from 1,456 cards):")
        for key, baseline in sorted(self.baselines.items()):
            if baseline.count >= 10:  # Only show with sufficient sample
                print(f"  {key}:")
                print(f"    Count: {baseline.count}")
                print(f"    Avg value: {baseline.avg_value:.2f}")
                print(f"    ER per unit: {baseline.er_per_unit:.3f}")
                print(f"    Confidence: {baseline.confidence:.2f}")
        
        print("\n" + "=" * 70)
        print("COMPARISON WITH CURRENT BASELINES")
        print("=" * 70)
        
        comparison = self.compare_with_current()
        for key, data in comparison.items():
            if data['improved']:
                status = "[+]" if data['new'] > data['current'] else "[-]"
                print(f"  {status} {key}:")
                print(f"    Current: {data['current']:.3f}")
                print(f"    New:     {data['new']:.3f}")
                print(f"    Change:  {data['diff_pct']:+.1f}%")
        
        print("\n" + "=" * 70)
        print("MECHANIC INTERACTIONS")
        print("=" * 70)
        
        for interaction in self.interactions:
            print(f"  {interaction.mechanic}:")
            print(f"    Impact: {interaction.impact_on_value:.2f}x")
            print(f"    {interaction.description}")


def main():
    """Demonstrate improved mechanic values."""
    imv = ImprovedMechanicValues()
    
    # Load data
    imv.load_card_data("data/processed/card_parser_full_pool.json")
    imv.load_rules_kb("data/processed/rules_knowledge_base.json")
    
    # Compute baselines
    imv.compute_baselines()
    imv.extract_mechanic_interactions()
    
    # Print summary
    imv.print_summary()
    
    # Export for use in evaluation pipeline
    imv.export_baselines("data/processed/improved_mechanic_baselines.json")
    
    print("\n[OK] Improved mechanic values computed successfully!")


if __name__ == "__main__":
    main()

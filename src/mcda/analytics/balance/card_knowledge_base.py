"""
card_knowledge_base.py - Knowledge base from card_parser_full_pool.json

This module loads the pre-parsed card data (1,456 cards) and creates a
searchable knowledge base of effect patterns, triggers, targets, and conditions.

Usage:
    kb = CardKnowledgeBase()
    kb.load("data/processed/card_parser_full_pool.json")
    
    # Query patterns for a specific effect type
    patterns = kb.get_patterns_by_effect_type("damage")
    
    # Find cards with similar effects
    similar = kb.find_similar_cards(card_name="Psylocke")
"""

import json
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Set, Tuple
from collections import defaultdict, Counter
import re


@dataclass
class EffectPattern:
    """Represents a pattern of effects extracted from cards."""
    effect_type: str
    value: int
    target: str
    trigger: str
    condition: Optional[str] = None
    aoe: bool = False
    card_count: int = 0  # How many cards have this pattern
    card_examples: List[str] = field(default_factory=list)  # Card names


@dataclass
class CardEffect:
    """Represents a single effect from a card."""
    card_name: str
    card_type: str
    cost: int
    effect_type: str
    value: int
    target: str
    trigger: str
    condition: Optional[str] = None
    aoe: bool = False


class CardKnowledgeBase:
    """
    Knowledge base from card_parser_full_pool.json
    
    Provides:
    1. Pattern extraction and indexing
    2. Similarity matching for new card text
    3. Effect statistics and baselines
    4. Rule-based effect extraction suggestions
    """

    def __init__(self):
        self.cards: List[Dict] = []
        self.effects: List[CardEffect] = []
        self.patterns: Dict[str, List[EffectPattern]] = defaultdict(list)
        self.effect_stats: Dict[str, Dict] = {}
        self.card_index: Dict[str, Dict] = {}  # card_name -> card_data

    def load(self, path: str) -> None:
        """Load the full pool data from JSON file."""
        with open(path, 'r', encoding='utf-8') as f:
            self.cards = json.load(f)
        
        # Extract all effects
        for card in self.cards:
            card_name = card.get('name', '')
            card_type = card.get('type', '')
            cost = card.get('cost', 0)
            
            self.card_index[card_name] = card
            
            for effect in card.get('effects', []):
                effect_obj = CardEffect(
                    card_name=card_name,
                    card_type=card_type,
                    cost=cost,
                    effect_type=effect.get('type', ''),
                    value=effect.get('value', 0),
                    target=effect.get('target', ''),
                    trigger=effect.get('trigger', ''),
                    condition=effect.get('condition'),
                    aoe=effect.get('aoe', False)
                )
                self.effects.append(effect_obj)
        
        self._build_patterns()
        self._compute_statistics()
        
        print(f"Loaded {len(self.cards)} cards with {len(self.effects)} effects")

    def _build_patterns(self) -> None:
        """Build effect patterns by grouping similar effects."""
        effect_groups = defaultdict(list)
        
        for effect in self.effects:
            key = (effect.effect_type, effect.target, effect.trigger, effect.aoe)
            effect_groups[key].append(effect)
        
        for key, effects in effect_groups.items():
            effect_type, target, trigger, aoe = key
            
            # Group by condition
            condition_groups = defaultdict(list)
            for effect in effects:
                cond_key = effect.condition if effect.condition else "none"
                condition_groups[cond_key].append(effect)
            
            for cond_key, cond_effects in condition_groups.items():
                values = [e.value for e in cond_effects]
                pattern = EffectPattern(
                    effect_type=effect_type,
                    value=values[0] if len(set(values)) == 1 else -1,  # -1 means variable
                    target=target,
                    trigger=trigger,
                    condition=None if cond_key == "none" else cond_key,
                    aoe=aoe,
                    card_count=len(cond_effects),
                    card_examples=[e.card_name for e in cond_effects[:5]]
                )
                
                # Index by effect type
                self.patterns[effect_type].append(pattern)

    def _compute_statistics(self) -> None:
        """Compute statistics for each effect type."""
        effect_types = [e.effect_type for e in self.effects]
        type_counter = Counter(effect_types)
        
        for effect_type in type_counter:
            effects = [e for e in self.effects if e.effect_type == effect_type]
            
            self.effect_stats[effect_type] = {
                'count': len(effects),
                'total_cards': len(set(e.card_name for e in effects)),
                'avg_value': sum(e.value for e in effects) / len(effects) if effects else 0,
                'value_range': (min(e.value for e in effects), max(e.value for e in effects)),
                'common_targets': Counter(e.target for e in effects).most_common(5),
                'common_triggers': Counter(e.trigger for e in effects).most_common(5),
                'common_conditions': Counter(
                    e.condition if e.condition else "none" for e in effects
                ).most_common(5),
            }

    def get_patterns_by_effect_type(self, effect_type: str) -> List[EffectPattern]:
        """Get all patterns for a specific effect type."""
        return self.patterns.get(effect_type, [])

    def get_pattern_stats(self, effect_type: str) -> Optional[Dict]:
        """Get statistics for an effect type."""
        return self.effect_stats.get(effect_type)

    def find_similar_cards(self, effect_type: str = None, target: str = None,
                          trigger: str = None, condition: str = None,
                          max_results: int = 10) -> List[CardEffect]:
        """Find cards with effects matching the specified criteria."""
        results = []
        
        for effect in self.effects:
            if effect_type and effect.effect_type != effect_type:
                continue
            if target and effect.target != target:
                continue
            if trigger and effect.trigger != trigger:
                continue
            if condition and effect.condition != condition:
                continue
            
            results.append(effect)
            
            if len(results) >= max_results:
                break
        
        return results

    def get_effect_value_baseline(self, effect_type: str, target: str = None,
                                  trigger: str = None) -> float:
        """
        Get the baseline ER value for an effect type.
        
        This uses the full pool data to determine what the typical
        value should be for a given effect type.
        """
        effects = self.effects
        if effect_type:
            effects = [e for e in effects if e.effect_type == effect_type]
        if target:
            effects = [e for e in effects if e.target == target]
        if trigger:
            effects = [e for e in effects if e.trigger == trigger]
        
        if not effects:
            return 0.0
        
        # Use median to avoid outliers
        values = sorted([e.value for e in effects])
        return values[len(values) // 2]

    def suggest_effect_extraction(self, card_text: str, card_type: str = None) -> List[Dict]:
        """
        Suggest effect extractions based on known patterns.
        
        This is a rule-based approach that matches card text against
        known patterns from the full pool data.
        """
        suggestions = []
        text_lower = card_text.lower()
        
        # Pattern-based extraction
        patterns_to_check = [
            (r'deal (\d+) damage', 'damage', 'villain'),
            (r'remove (\d+) threat', 'thwart', 'scheme'),
            (r'heal (\d+)', 'heal', 'hero'),
            (r'draw (\d+) card', 'draw', 'player'),
            (r'stun', 'stun', 'villain'),
            (r'confuse', 'confuse', 'villain'),
            (r'tough', 'tough', 'self'),
            (r'ready', 'ready', 'self'),
            (r'search', 'search', 'player'),
            (r'look at', 'scout', 'player'),
        ]
        
        for pattern, effect_type, default_target in patterns_to_check:
            match = re.search(pattern, text_lower)
            if match:
                value = int(match.group(1)) if match.groups() else 1
                
                # Find the most common target for this effect type
                stats = self.get_pattern_stats(effect_type)
                if stats and stats['common_targets']:
                    target = stats['common_targets'][0][0]
                else:
                    target = default_target
                
                suggestions.append({
                    'effect_type': effect_type,
                    'value': value,
                    'target': target,
                    'confidence': 0.7,  # Base confidence, can be improved
                    'source': 'pattern_match'
                })
        
        return suggestions

    def get_card_effects(self, card_name: str) -> List[CardEffect]:
        """Get all effects for a specific card."""
        return [e for e in self.effects if e.card_name == card_name]

    def get_card_by_name(self, card_name: str) -> Optional[Dict]:
        """Get full card data by name."""
        return self.card_index.get(card_name)

    def export_patterns(self, output_path: str) -> None:
        """Export patterns to JSON for analysis."""
        export_data = {
            'effect_types': list(self.effect_stats.keys()),
            'patterns': {
                et: [
                    {
                        'effect_type': p.effect_type,
                        'value': p.value,
                        'target': p.target,
                        'trigger': p.trigger,
                        'condition': p.condition,
                        'aoe': p.aoe,
                        'card_count': p.card_count,
                        'examples': p.card_examples
                    }
                    for p in patterns
                ]
                for et, patterns in self.patterns.items()
            },
            'statistics': self.effect_stats
        }
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, indent=2, ensure_ascii=False)
        
        print(f"Exported patterns to {output_path}")

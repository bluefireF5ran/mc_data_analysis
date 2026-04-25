"""
card_pattern_matcher.py - Rule-based pattern matcher for card effects

This module uses the CardKnowledgeBase to provide rule-based effect
extraction from card text. It matches card text against known patterns
from the full pool data and provides suggestions for effect extraction.

Usage:
    kb = CardKnowledgeBase()
    kb.load("data/processed/card_parser_full_pool.json")
    
    matcher = CardPatternMatcher(kb)
    suggestions = matcher.match_pattern(card_text="Deal 3 damage to villain")
"""

import re
import json
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Set, Tuple
from collections import defaultdict, Counter

from mcda.analytics.balance.card_knowledge_base import CardKnowledgeBase, CardEffect, EffectPattern


@dataclass
class PatternMatch:
    """Represents a pattern match result."""
    effect_type: str
    value: int
    target: str
    trigger: str
    condition: Optional[str] = None
    aoe: bool = False
    confidence: float = 0.0  # 0.0 to 1.0
    source: str = "unknown"  # pattern_match, kb_lookup, heuristic
    matched_text: str = ""  # The text that was matched


@dataclass
class CardPatternMatch:
    """Represents all pattern matches for a card."""
    card_name: str
    card_type: str
    cost: int
    matches: List[PatternMatch] = field(default_factory=list)
    overall_confidence: float = 0.0
    has_effects: bool = False


class CardPatternMatcher:
    """
    Rule-based pattern matcher for card effects
    
    Uses the CardKnowledgeBase to provide:
    1. Pattern matching from known effects
    2. Context-aware effect extraction
    3. Confidence scoring based on pattern matches
    """

    def __init__(self, knowledge_base: CardKnowledgeBase):
        self.kb = knowledge_base
        
        # Pre-compiled patterns for common effects
        self._patterns = {
            'damage': re.compile(r'deal (\d+) damage(?: to (?:villain|enemy|each enemy|each minion|minion))?'),
            'thwart': re.compile(r'remove (\d+) threat(?: from (?:main scheme|side scheme|scheme))?'),
            'heal': re.compile(r'heal (\d+) damage?'),
            'draw': re.compile(r'draw (\d+) card'),
            'stun': re.compile(r'stun(\s+villain|\s+minion|\s+enemy)?'),
            'confuse': re.compile(r'confuse(\s+villain|\s+minion|\s+enemy)?'),
            'tough': re.compile(r'apply tough|gains tough'),
            'ready': re.compile(r'ready(\s+character|\s+ally|\s+hero)?'),
            'search': re.compile(r'search(?: your deck| the encounter deck)?'),
            'scout': re.compile(r'look at the top (\d+) cards?'),
        }
        
        # Special patterns for complex effects
        self._special_patterns = {
            'overkill': re.compile(r'overkill (\d+)'),
            'piercing': re.compile(r'piercing (\d+)'),
            'ranged': re.compile(r'gains? ranged'),
            'retaliate': re.compile(r'retaliate (\d+)'),
            'cost_reduction': re.compile(r'reduce cost by (\d+)'),
            'hp_boost': re.compile(r'get (\d+) hit points|enter play with (\d+) hit points'),
        }

    def match_pattern(self, card_text: str, card_name: str = "",
                      card_type: str = "", cost: int = 0) -> CardPatternMatch:
        """
        Match card text against known patterns.
        
        Returns a CardPatternMatch with all matched effects and confidence scores.
        """
        matches = []
        text_lower = card_text.lower()
        
        # Pattern-based matching
        for effect_type, pattern in self._patterns.items():
            for match in pattern.finditer(text_lower):
                value = int(match.group(1)) if match.groups() else 1
                
                # Determine target from context
                target = self._determine_target(effect_type, match.group(0))
                
                # Determine trigger from context
                trigger = self._determine_trigger(text_lower)
                
                # Calculate confidence
                confidence = self._calculate_confidence(effect_type, match.group(0), target, trigger)
                
                # Check knowledge base for similar patterns
                kb_suggestion = self._lookup_kb(effect_type, target, trigger)
                if kb_suggestion:
                    confidence = max(confidence, kb_suggestion['confidence'])
                    target = kb_suggestion['target']
                
                matches.append(PatternMatch(
                    effect_type=effect_type,
                    value=value,
                    target=target,
                    trigger=trigger,
                    confidence=confidence,
                    source='pattern_match',
                    matched_text=match.group(0)
                ))
        
        # Special pattern matching
        for effect_type, pattern in self._special_patterns.items():
            for match in pattern.finditer(text_lower):
                value = int(match.group(1)) if match.groups() else 1
                
                matches.append(PatternMatch(
                    effect_type=effect_type,
                    value=value,
                    target=self._determine_target(effect_type, match.group(0)),
                    trigger=self._determine_trigger(text_lower),
                    confidence=0.8,
                    source='special_pattern',
                    matched_text=match.group(0)
                ))
        
        # Calculate overall confidence
        overall_confidence = sum(m.confidence for m in matches) / len(matches) if matches else 0.0
        
        return CardPatternMatch(
            card_name=card_name,
            card_type=card_type,
            cost=cost,
            matches=matches,
            overall_confidence=overall_confidence,
            has_effects=len(matches) > 0
        )

    def _determine_target(self, effect_type: str, matched_text: str) -> str:
        """Determine the target based on effect type and context."""
        # Default targets based on effect type
        default_targets = {
            'damage': 'villain',
            'thwart': 'scheme',
            'heal': 'hero',
            'draw': 'player',
            'stun': 'villain',
            'confuse': 'villain',
            'tough': 'self',
            'ready': 'self',
            'search': 'player',
            'scout': 'player',
        }
        
        # Check for explicit target in matched text
        if 'villain' in matched_text:
            return 'villain'
        elif 'minion' in matched_text or 'enemy' in matched_text:
            return 'minion'
        elif 'hero' in matched_text:
            return 'hero'
        elif 'ally' in matched_text:
            return 'ally'
        
        return default_targets.get(effect_type, 'self')

    def _determine_trigger(self, text: str) -> str:
        """Determine the trigger type based on context."""
        if 'when' in text or 'after' in text or 'response' in text:
            return 'response'
        elif 'interrupt' in text or 'before' in text:
            return 'interrupt'
        elif 'action' in text or 'play' in text:
            return 'action'
        elif 'constant' in text or 'while' in text:
            return 'constant'
        
        return 'action'  # Default to action

    def _calculate_confidence(self, effect_type: str, matched_text: str,
                             target: str, trigger: str) -> float:
        """Calculate confidence score for a pattern match."""
        confidence = 0.5  # Base confidence
        
        # Increase confidence for clear patterns
        if effect_type in ['damage', 'thwart', 'heal', 'draw']:
            confidence += 0.2  # Common effects
        
        # Increase confidence for explicit targets
        if 'villain' in matched_text or 'minion' in matched_text:
            confidence += 0.1
        
        # Increase confidence for explicit triggers
        if 'when' in matched_text or 'after' in matched_text:
            confidence += 0.1
        
        # Decrease confidence for ambiguous patterns
        if 'up to' in matched_text or 'may' in matched_text:
            confidence -= 0.1  # Conditional effects
        
        return min(confidence, 1.0)

    def _lookup_kb(self, effect_type: str, target: str, trigger: str) -> Optional[Dict]:
        """Look up similar patterns in the knowledge base."""
        kb_effects = self.kb.find_similar_cards(
            effect_type=effect_type,
            target=target,
            trigger=trigger,
            max_results=5
        )
        
        if not kb_effects:
            return None
        
        # Calculate average confidence based on how many matches found
        confidence = min(0.5 + (len(kb_effects) * 0.1), 1.0)
        
        return {
            'confidence': confidence,
            'target': kb_effects[0].target if kb_effects else target,
            'matches': len(kb_effects)
        }

    def match_card_text(self, card_text: str, card_name: str = "",
                       card_type: str = "", cost: int = 0) -> CardPatternMatch:
        """
        Match card text against all known patterns.
        
        This is the main entry point for pattern matching.
        """
        return self.match_pattern(card_text, card_name, card_type, cost)

    def get_effect_suggestions(self, card_text: str, card_type: str = None) -> List[Dict]:
        """
        Get effect suggestions based on card text.
        
        This provides a list of suggested effects with confidence scores.
        """
        match = self.match_pattern(card_text, card_type=card_type)
        
        suggestions = []
        for m in match.matches:
            suggestions.append({
                'effect_type': m.effect_type,
                'value': m.value,
                'target': m.target,
                'trigger': m.trigger,
                'confidence': m.confidence,
                'source': m.source,
                'matched_text': m.matched_text
            })
        
        return suggestions

    def export_matches(self, matches: List[CardPatternMatch], output_path: str) -> None:
        """Export pattern matches to JSON for analysis."""
        export_data = []
        for match in matches:
            export_data.append({
                'card_name': match.card_name,
                'card_type': match.card_type,
                'cost': match.cost,
                'overall_confidence': match.overall_confidence,
                'has_effects': match.has_effects,
                'matches': [
                    {
                        'effect_type': m.effect_type,
                        'value': m.value,
                        'target': m.target,
                        'trigger': m.trigger,
                        'confidence': m.confidence,
                        'source': m.source,
                        'matched_text': m.matched_text
                    }
                    for m in match.matches
                ]
            })
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, indent=2, ensure_ascii=False)
        
        print(f"Exported matches to {output_path}")

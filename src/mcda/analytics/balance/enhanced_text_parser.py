"""
enhanced_text_parser.py - Enhanced card text parser with knowledge base integration

This module extends the CardTextParser with pattern matching and knowledge base
integration for more precise effect extraction.

Usage:
    from mcda.analytics.balance.card_knowledge_base import CardKnowledgeBase
    from mcda.analytics.balance.card_pattern_matcher import CardPatternMatcher
    from mcda.analytics.balance.enhanced_text_parser import EnhancedCardTextParser
    
    kb = CardKnowledgeBase()
    kb.load("data/processed/card_parser_full_pool.json")
    
    matcher = CardPatternMatcher(kb)
    parser = EnhancedCardTextParser(matcher)
    
    parsed = parser.parse(card_text)
"""

from typing import List, Optional, Dict
from dataclasses import dataclass

from mcda.analytics.balance.text_parser import CardTextParser, ParsedEffects
from mcda.analytics.balance.card_pattern_matcher import CardPatternMatcher, PatternMatch


@dataclass
class EnhancedParsedEffects(ParsedEffects):
    """Extended parsed effects with pattern matching metadata."""
    pattern_matches: List[PatternMatch] = None
    pattern_confidence: float = 0.0
    knowledge_base_suggestions: List[Dict] = None
    
    def __post_init__(self):
        if self.pattern_matches is None:
            self.pattern_matches = []
        if self.knowledge_base_suggestions is None:
            self.knowledge_base_suggestions = []


class EnhancedCardTextParser(CardTextParser):
    """
    Enhanced card text parser with knowledge base integration.
    
    This parser extends the base CardTextParser with:
    1. Pattern matching from the knowledge base
    2. Confidence scoring for effect extraction
    3. Fallback to regex when pattern matching fails
    """

    def __init__(self, pattern_matcher: Optional[CardPatternMatcher] = None):
        super().__init__()
        self.pattern_matcher = pattern_matcher

    def parse(self, text: str, card_name: str = "", card_type: str = "",
              cost: int = 0) -> EnhancedParsedEffects:
        """
        Parse card text with pattern matching enhancement.
        
        Strategy:
        1. First, try pattern matching from the knowledge base
        2. Then, apply regex-based parsing as fallback
        3. Merge results with pattern matching taking precedence
        """
        # Create enhanced parsed effects
        parsed = EnhancedParsedEffects()
        
        if not text:
            return parsed
        
        # Step 1: Pattern matching (if matcher is available)
        if self.pattern_matcher:
            pattern_result = self.pattern_matcher.match_card_text(
                text, card_name, card_type, cost
            )
            
            parsed.pattern_matches = pattern_result.matches
            parsed.pattern_confidence = pattern_result.overall_confidence
            
            # Apply pattern matches to parsed effects
            self._apply_pattern_matches(parsed, pattern_result.matches)
        
        # Step 2: Regex-based parsing as fallback
        # Use the base parser's logic
        text_lower = text.lower().replace("\n", " ")
        
        # Detect trigger types (from base parser)
        self._parse_triggers(parsed, text_lower)
        
        # Strip HTML tags
        import re
        text_lower = re.sub(r"<[^>]+>", "", text_lower)
        text_lower = text_lower.replace("\u2022", " ").replace("\u2192", " ")
        
        # Parse costs and restrictions
        self._parse_costs(parsed, text_lower)
        self._parse_restrictions(parsed, text, text_lower)
        
        # Parse effects (only if not already set by pattern matching)
        self._parse_effects_with_fallback(parsed, text_lower)
        
        # Set has_effects flag
        parsed.has_effects = (
            parsed.pattern_matches is not None and len(parsed.pattern_matches) > 0
        ) or self._has_regex_effects(parsed)
        
        return parsed

    def _apply_pattern_matches(self, parsed: EnhancedParsedEffects,
                              matches: List[PatternMatch]) -> None:
        """Apply pattern matches to the parsed effects structure."""
        for match in matches:
            if match.effect_type == 'damage':
                parsed.damage_amounts.append(match.value)
                parsed.damage_target = match.target
                parsed.damage_is_aoe = match.aoe
            elif match.effect_type == 'thwart':
                parsed.threat_amounts.append(match.value)
                parsed.threat_target = match.target
            elif match.effect_type == 'heal':
                parsed.heal_amounts.append(match.value)
                parsed.heal_target = match.target
            elif match.effect_type == 'draw':
                parsed.draw_count = match.value
            elif match.effect_type == 'stun':
                parsed.stun_count = match.value
                parsed.stun_target = match.target
            elif match.effect_type == 'confuse':
                parsed.confuse_count = match.value
                parsed.confuse_target = match.target
            elif match.effect_type == 'tough':
                parsed.tough_count = match.value
                parsed.tough_target = match.target
            elif match.effect_type == 'ready':
                parsed.ready_count = match.value
                parsed.ready_target = match.target
            elif match.effect_type == 'search':
                parsed.search_type = 'deck'  # Default
                parsed.search_cards_seen = match.value
            elif match.effect_type == 'scout':
                parsed.scout_cards_seen = match.value
            elif match.effect_type == 'overkill':
                parsed.damage_is_overkill = True
            elif match.effect_type == 'piercing':
                parsed.damage_is_piercing = True
            elif match.effect_type == 'cost_reduction':
                parsed.cost_reduction = match.value

    def _parse_effects_with_fallback(self, parsed: EnhancedParsedEffects,
                                    text_lower: str) -> None:
        """Parse effects, using pattern matches as a guide."""
        # Check if we already have pattern matches for each effect type
        pattern_effect_types = {m.effect_type for m in parsed.pattern_matches}
        
        # Only parse effects that weren't matched by patterns
        if 'damage' not in pattern_effect_types:
            self._parse_damage(parsed, text_lower)
        if 'thwart' not in pattern_effect_types:
            self._parse_threat(parsed, text_lower)
        if 'heal' not in pattern_effect_types:
            self._parse_heal(parsed, text_lower)
        if 'draw' not in pattern_effect_types:
            self._parse_draw(parsed, text_lower)
        if 'stun' not in pattern_effect_types:
            self._parse_stun(parsed, text_lower)
        if 'confuse' not in pattern_effect_types:
            self._parse_confuse(parsed, text_lower)
        if 'tough' not in pattern_effect_types:
            self._parse_tough(parsed, text_lower)
        if 'ready' not in pattern_effect_types:
            self._parse_ready(parsed, text_lower)
        if 'search' not in pattern_effect_types:
            self._parse_search(parsed, text_lower)
        if 'scout' not in pattern_effect_types:
            self._parse_scout(parsed, text_lower)
        
        # Parse effects that patterns don't cover
        self._parse_prevent(parsed, text_lower)
        self._parse_recursion(parsed, text_lower)
        self._parse_event_boost(parsed, text_lower)
        self._parse_stat_boosts(parsed, text_lower)
        self._parse_resource_riders(parsed, text_lower)
        self._parse_leader_effects(parsed, text_lower)
        self._parse_cost_reduction(parsed, text_lower)
        self._parse_minion_spawn(parsed, text_lower)
        self._parse_side_scheme_spawn(parsed, text_lower)
        self._parse_encounter_risks(parsed, text_lower)
        self._parse_cosmic_mechanics(parsed, text_lower)
        self._parse_random_effects(parsed, text_lower)
        self._parse_defeats(parsed, text_lower)
        self._parse_cancels(parsed, text_lower)
        self._parse_removals(parsed, text_lower)
        self._parse_extra_activation(parsed, text_lower)
        self._parse_misc_effects(parsed, text_lower)

    def _has_regex_effects(self, parsed: EnhancedParsedEffects) -> bool:
        """Check if the parsed effects have any regex-based effects."""
        return (
            parsed.damage_amounts or
            parsed.threat_amounts or
            parsed.heal_amounts or
            parsed.draw_count > 0 or
            parsed.stun_count > 0 or
            parsed.confuse_count > 0 or
            parsed.tough_count > 0 or
            parsed.ready_count > 0 or
            parsed.search_type or
            parsed.scout_cards_seen > 0
        )

    def parse_with_context(self, text: str, card_name: str = "",
                          card_type: str = "", cost: int = 0,
                          context: Dict = None) -> EnhancedParsedEffects:
        """
        Parse card text with additional context.
        
        Context can include:
        - hero_stats: Hero ATK/THW/DEF values
        - form_restrictions: Hero/Alter-ego form requirements
        - trait_restrictions: Required traits
        """
        parsed = self.parse(text, card_name, card_type, cost)
        
        if context:
            # Apply context to parsed effects
            if 'hero_stats' in context:
                self._apply_hero_context(parsed, context['hero_stats'])
            
            if 'form_restrictions' in context:
                parsed.form_restriction = context['form_restrictions']
            
            if 'trait_restrictions' in context:
                parsed.trait_restrictions = context['trait_restrictions']
        
        return parsed

    def _apply_hero_context(self, parsed: EnhancedParsedEffects, hero_stats: Dict) -> None:
        """Apply hero-specific context to parsed effects."""
        # This can be extended to handle hero-specific effect modifications
        pass

    def get_effect_summary(self, parsed: EnhancedParsedEffects) -> Dict:
        """Get a summary of parsed effects with pattern matching metadata."""
        summary = {
            'card_name': parsed.pattern_matches[0].matched_text if parsed.pattern_matches else '',
            'pattern_confidence': parsed.pattern_confidence,
            'pattern_match_count': len(parsed.pattern_matches),
            'effects': {
                'damage': {
                    'amounts': parsed.damage_amounts,
                    'target': parsed.damage_target,
                    'aoe': parsed.damage_is_aoe,
                    'overkill': parsed.damage_is_overkill,
                    'piercing': parsed.damage_is_piercing,
                },
                'thwart': {
                    'amounts': parsed.threat_amounts,
                    'target': parsed.threat_target,
                },
                'heal': {
                    'amounts': parsed.heal_amounts,
                    'target': parsed.heal_target,
                },
                'draw': parsed.draw_count,
                'stun': {
                    'count': parsed.stun_count,
                    'target': parsed.stun_target,
                },
                'confuse': {
                    'count': parsed.confuse_count,
                    'target': parsed.confuse_target,
                },
                'tough': {
                    'count': parsed.tough_count,
                    'target': parsed.tough_target,
                },
                'ready': {
                    'count': parsed.ready_count,
                    'target': parsed.ready_target,
                },
            },
            'has_effects': parsed.has_effects,
        }
        return summary

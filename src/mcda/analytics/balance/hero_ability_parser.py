"""
hero_ability_parser.py - Parse hero abilities to extract stat-boosting effects.

This module analyzes hero card text to identify:
- Stat boosts (ATK, THW, DEF increases)
- Boost triggers (aspect cards, form changes, etc.)
- Boost frequency (per round, per turn, etc.)
- Expected boost values (conservative to aggressive estimates)

Used by card valuation to account for hero abilities that modify stats dynamically.
"""

import re
from dataclasses import dataclass
from typing import Optional, Tuple


@dataclass
class HeroBoostAbility:
    """Parsed hero ability that boosts stats."""
    hero_set_code: str
    ability_name: str
    atk_boost: float = 0.0
    thw_boost: float = 0.0
    def_boost: float = 0.0
    trigger_type: str = "unknown"  # aspect, form_change, card_play, etc.
    frequency: str = "per_round"    # per_round, per_turn, per_phase, etc.
    max_boost: Optional[Tuple[float, float, float]] = None  # (atk, thw, def) maximum possible


class HeroAbilityParser:
    """Parse hero card text to extract stat-boosting abilities."""
    
    # Known hero boosting abilities (set_code -> (atk_boost, thw_boost, def_boost, trigger, frequency))
    KNOWN_ABILITIES = {
        "spider_woman": HeroBoostAbility(
            hero_set_code="spider_woman",
            ability_name="Superhuman Agility",
            atk_boost=1.0,
            thw_boost=1.0,
            def_boost=1.0,
            trigger_type="aspect_card",
            frequency="per_round",
            max_boost=(2.0, 2.0, 2.0),  # Can boost 2 aspects max per round
        ),
        "drax": HeroBoostAbility(
            hero_set_code="drax",
            ability_name="Vengeance Counter",
            atk_boost=1.0,
            thw_boost=0.0,
            def_boost=0.0,
            trigger_type="vengeance_counter",
            frequency="per_game",
            max_boost=(3.0, 0.0, 0.0),  # Max 3 vengeance counters = +3 ATK
        ),
        "wonder_man": HeroBoostAbility(
            hero_set_code="wonder_man",
            ability_name="Power Recycling",
            atk_boost=1.0,
            thw_boost=0.0,
            def_boost=0.0,
            trigger_type="tucked_card",
            frequency="per_game",
            max_boost=(5.0, 0.0, 0.0),  # Can tuck multiple cards
        ),
    }
    
    @staticmethod
    def get_hero_boost(hero_set_code: str) -> Optional[HeroBoostAbility]:
        """Get parsed boost ability for a hero, if any."""
        return HeroAbilityParser.KNOWN_ABILITIES.get(hero_set_code)
    
    @staticmethod
    def calculate_expected_boost(ability: HeroBoostAbility) -> Tuple[float, float, float]:
        """
        Calculate expected (average) boost values based on trigger type and frequency.
        
        Returns:
            Tuple of (expected_atk_boost, expected_thw_boost, expected_def_boost)
        """
        if ability.trigger_type == "aspect_card":
            # Spider-Woman: Double Agent requires 2 aspects
            # Assuming ~40% of cards are aspect cards in a Spider-Woman deck
            # She can trigger once per aspect per round
            # Conservative estimate: +0.8 per stat (80% chance both aspects trigger)
            return (0.8, 0.8, 0.8)
        
        elif ability.trigger_type == "vengeance_counter":
            # Drax: Gains vengeance counters from villain attacks
            # Avg villain attacks ~3-4 times in a game
            # Drax ATK maxes at +3, but probably averages +1.5 mid-game
            return (1.5, 0.0, 0.0)
        
        elif ability.trigger_type == "tucked_card":
            # Wonder Man: Tucks cards under Ionic Physiology
            # Depends on deck composition and recycling triggers
            # Conservative: +1.0 ATK (one tucked card average)
            return (1.0, 0.0, 0.0)
        
        else:
            # Unknown trigger: assume no boost
            return (0.0, 0.0, 0.0)
    
    @staticmethod
    def get_hero_boosted_stats(
        hero_set_code: str,
        base_atk: float,
        base_thw: float,
        base_def: float,
    ) -> Tuple[float, float, float]:
        """
        Calculate expected boosted stats for a hero with ability.
        
        Returns:
            Tuple of (boosted_atk, boosted_thw, boosted_def)
        """
        ability = HeroAbilityParser.get_hero_boost(hero_set_code)
        
        if not ability:
            # No boosting ability: return base stats
            return (base_atk, base_thw, base_def)
        
        # Get expected boost values
        boost_atk, boost_thw, boost_def = HeroAbilityParser.calculate_expected_boost(ability)
        
        # Apply caps if max_boost is specified
        if ability.max_boost:
            max_atk, max_thw, max_def = ability.max_boost
            boost_atk = min(boost_atk, max_atk)
            boost_thw = min(boost_thw, max_thw)
            boost_def = min(boost_def, max_def)
        
        return (
            base_atk + boost_atk,
            base_thw + boost_thw,
            base_def + boost_def,
        )

"""
hero_evaluator.py - Evaluate hero card effectiveness.

Heroes are identity cards with:
- Base stats (ATK, THW, DEF, Health)
- Response abilities (triggered by game events)
- Form changes (double-sided heroes with different abilities)
- Hero-specific synergies (aspect boosting, counter generation, etc.)

Hero ER = printed_cost + 1 + stat_contribution + ability_value
"""

from typing import Dict, Optional
from dataclasses import dataclass
import re

from mcda.analytics.core.villain_context import ContextualValues, VillainProfile
from mcda.analytics.core.mechanic_values import ER_BASELINES, GAME_CONSTANTS, HERO_ABILITY_VALUES
from mcda.analytics.balance.text_parser import CardTextParser


@dataclass
class HeroCardData:
    """Represents a parsed hero card."""
    code: str
    name: str
    set_code: str
    
    # Stats for this form
    attack: float = 0.0
    thwart: float = 0.0
    defense: float = 0.0
    health: float = 0.0
    recover: float = 0.0
    
    # Text content
    text: str = ""
    back_text: str = ""
    form_name: Optional[str] = None
    
    # Cost (if present)
    cost: float = 0.0


class HeroEvaluator:
    """Evaluate hero cards using ER model."""
    
    def __init__(self, ctx: ContextualValues):
        """
        Initialize hero evaluator with contextual values.
        
        Args:
            ctx: ContextualValues with villain profile and player count
        """
        self.ctx = ctx
        self.parser = CardTextParser()
    
    def evaluate_hero(self, hero_data: HeroCardData) -> Dict[str, float]:
        """
        Evaluate a hero card and return ER component breakdown.
        
        Returns dict with keys:
            - cost_contribution: Base ER from cost
            - stat_contribution: Value from base stats
            - ability_value: Value from response abilities
            - total: Sum of all components
        """
        breakdown = {}
        
        # 1. Base ER from cost (printed_cost + 1)
        base_cost_er = hero_data.cost + 1.0
        breakdown["cost_contribution"] = base_cost_er
        
        # 2. Stat contribution (compare hero stats to encounter stats)
        stat_value = self._value_hero_stats(hero_data)
        breakdown["stat_contribution"] = stat_value
        
        # 3. Ability value (parse and value hero-specific abilities)
        ability_value = self._value_hero_abilities(hero_data)
        breakdown["ability_value"] = ability_value
        
        # Total ER
        total = sum(v for v in breakdown.values())
        breakdown["total"] = total
        
        return breakdown
    
    def _value_hero_stats(self, hero_data: HeroCardData) -> float:
        """
        Value a hero's base stats relative to encounter difficulty.
        
        Uses HERO_ABILITY_VALUES constants for centralized tuning.
        
        Hero stats are most valuable when:
        - ATK is high (reduces encounter threat faster)
        - THW is high (removes schemes faster)
        - DEF is high (reduces damage taken)
        - Health is high (survives longer)
        - Recover is high (heal each round)
        
        Returns:
            ER value contribution from stats
        """
        stat_value = 0.0
        
        # ATK: each point of ATK is worth roughly 1 damage per turn
        if hero_data.attack > 0:
            stat_value += hero_data.attack * HERO_ABILITY_VALUES["hero_atk_per_point"]
        
        # THW: each point of THW removes threat per turn
        if hero_data.thwart > 0:
            stat_value += hero_data.thwart * HERO_ABILITY_VALUES["hero_thw_per_point"]
        
        # DEF: each point of DEF prevents damage
        if hero_data.defense > 0:
            stat_value += hero_data.defense * HERO_ABILITY_VALUES["hero_def_per_point"]
        
        # Health: buffer against defeat
        if hero_data.health > 0:
            stat_value += hero_data.health * HERO_ABILITY_VALUES["hero_health_per_point"]
        
        # Recover: active healing per turn
        if hero_data.recover > 0:
            stat_value += hero_data.recover * HERO_ABILITY_VALUES["hero_recover_per_point"]
        
        return round(stat_value, 3)
    
    def _value_hero_abilities(self, hero_data: HeroCardData) -> float:
        """
        Value hero response abilities and special effects.
        
        Uses HERO_ABILITY_VALUES constants for centralized tuning.
        
        Common hero ability types:
        - Draw cards: Response after aspect/event play
        - Damage: Response to specific triggers
        - Threat removal: Response to form change
        - Stat boosts: Other heroes gain bonuses
        - Resource generation: Cost reduction
        
        Returns:
            ER value contribution from abilities
        """
        ability_value = 0.0
        
        # Parse hero text for common ability patterns
        text = (hero_data.text or "").lower()
        
        # 1. Draw abilities
        draw_count = len(re.findall(r'draw \d+', text))
        if draw_count > 0:
            ability_value += draw_count * ER_BASELINES["draw_er"] * HERO_ABILITY_VALUES["hero_draw_response_mult"]
        
        # 2. Damage abilities
        damage_matches = re.findall(r'deal (\d+) damage', text)
        if damage_matches:
            total_damage = sum(int(m) for m in damage_matches)
            ability_value += total_damage * ER_BASELINES["damage_er"] * HERO_ABILITY_VALUES["hero_damage_response_mult"]
        
        # 3. Threat removal
        if 'remove' in text and 'threat' in text:
            threat_count = len(re.findall(r'remove \d+ threat', text))
            if threat_count > 0:
                ability_value += threat_count * ER_BASELINES["threat_er"] * HERO_ABILITY_VALUES["hero_threat_removal_mult"]
        
        # 4. Ready effects (allow extra basic action)
        if 'ready' in text:
            ready_count = len(re.findall(r'ready', text))
            ability_value += ready_count * HERO_ABILITY_VALUES["hero_ready_bonus"]
        
        # 5. Hero passive ability value
        ability_value += HERO_ABILITY_VALUES["hero_passive_ability"]
        
        return round(ability_value, 3)
    
    def calculate_hero_er(
        self,
        hero_data: HeroCardData,
        profile: Optional[VillainProfile] = None,
    ) -> float:
        """
        Calculate total ER for a hero card.
        
        Args:
            hero_data: Parsed hero card data
            profile: Optional villain profile for context (uses self.ctx if not provided)
        
        Returns:
            Float: Total ER value for the hero
        """
        breakdown = self.evaluate_hero(hero_data)
        return breakdown.get("total", 0.0)

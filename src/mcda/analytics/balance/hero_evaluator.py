"""
hero_evaluator.py - Evaluate hero card effectiveness.

Heroes are identity cards with:
- Base stats (ATK, THW, DEF, Health)
- Response abilities (triggered by game events)
- Form changes (double-sided heroes with different abilities)
- Hero-specific synergies (aspect boosting, counter generation, etc.)

Hero ER = printed_cost + 1 + stat_contribution + ability_value
"""

from typing import Dict, Optional, List
from dataclasses import dataclass
import re
import pandas as pd

from mcda.analytics.core.villain_context import ContextualValues, VillainProfile
from mcda.analytics.core.mechanic_values import ER_BASELINES, GAME_CONSTANTS, HERO_ABILITY_VALUES, NEMESIS_PACK_COSTS, AVG_HERO_STATS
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


@dataclass
class HeroKit:
    """Represents a complete hero kit: hero form(s), alter-ego, signature cards, and nemesis pack."""
    hero_card: pd.Series
    alter_ego_card: pd.Series
    signature_cards: List[pd.Series]
    nemesis_cards: List[pd.Series]
    hero_forms: List[pd.Series] = None


def load_hero_kit(set_code: str, df: pd.DataFrame) -> Optional[HeroKit]:
    """
    Load all cards for a hero kit from a dataframe.

    Args:
        set_code: The set_code identifying the hero's nemesis pack.
        df: The full raw_cards dataframe.

    Returns:
        HeroKit if all parts found, None if data is missing.
    """
    hero_rows = df[(df["set_code"] == set_code) & (df["type_code"] == "hero")]
    ae_rows = df[(df["set_code"] == set_code) & (df["type_code"] == "alter_ego")]

    if hero_rows.empty or ae_rows.empty:
        return None

    hero_card = hero_rows.iloc[0]
    ae_card = ae_rows.iloc[0]

    hero_forms = df[
        (df["set_code"] == set_code) &
        (df["type_code"].isin(["hero", "alter_ego"]))
    ].sort_values("type_code").to_dict("records")

    signature_rows = df[
        (df["set_code"] == set_code) &
        (df["faction_code"] == "hero") &
        (~df["type_code"].isin(["hero", "alter_ego", "minion", "side_scheme", "obligation"]))
    ]
    signature_cards = signature_rows.to_dict("records") if not signature_rows.empty else []

    nemesis_rows = df[
        (df["set_code"] == set_code) &
        (df["type_code"].isin(["minion", "side_scheme", "obligation"]))
    ]
    nemesis_cards = nemesis_rows.to_dict("records") if not nemesis_rows.empty else []

    return HeroKit(
        hero_card=hero_card,
        alter_ego_card=ae_card,
        signature_cards=signature_cards,
        nemesis_cards=nemesis_cards,
        hero_forms=hero_forms,
    )


@dataclass
class KitEvaluation:
    """Evaluation results for a complete hero kit."""
    set_code: str
    hero_name: str
    kit_ert: float
    kit_efficiency: float
    kit_er: float = 1.0
    hero_atk_value: float = 0.0
    hero_thw_value: float = 0.0
    hero_def_value: float = 0.0
    hero_hp_value: float = 0.0
    hero_ability_value: float = 0.0
    ae_recovery_value: float = 0.0
    ae_ability_value: float = 0.0
    nemesis_cost: float = 0.0
    effective_atk: float = 0.0
    effective_thw: float = 0.0
    effective_def: float = 0.0
    effective_rec: float = 0.0
    effective_hp: float = 0.0
    components: Optional[Dict] = None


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

    def _resolve_star_stat(self, base_val, card_dict: dict, stat: str) -> float:
        """
        Resolve a star stat (attack or thwart) from card text when the column is null.

        Args:
            base_val: The printed stat value (may be NaN).
            card_dict: The raw dataframe row as a dict.
            stat: Either 'attack' or 'thwart'.

        Returns:
            Resolved stat value.
        """
        if base_val is not None and not pd.isna(base_val):
            return float(base_val)

        card_text = str(card_dict.get("text", ""))
        if stat == "attack":
            match = re.search(r"deal\s+(\d+)\s+damage", card_text, re.IGNORECASE)
            if match:
                return int(match.group(1))
            return AVG_HERO_STATS["avg_atk"]
        else:
            match = re.search(r"remove\s+(\d+)\s+threat", card_text, re.IGNORECASE)
            if match:
                return int(match.group(1))
            return AVG_HERO_STATS["avg_thw"]

    def _value_alter_ego_abilities(self, ae_card_dict: dict) -> float:
        """
        Value the alter-ego's recover stat and abilities.

        Args:
            ae_card_dict: The alter-ego row as a dict.

        Returns:
            Total ER value of alter-ego abilities.
        """
        value = 0.0
        text = str(ae_card_dict.get("text", "")).lower()

        recover = ae_card_dict.get("recover", 0)
        if recover and not pd.isna(recover):
            value += float(recover) * HERO_ABILITY_VALUES["hero_recover_per_point"]

        draw_matches = re.findall(r"draw\s+(\d+)", text)
        for d in draw_matches:
            value += int(d) * ER_BASELINES["draw_er"] * 0.7

        threat_matches = re.findall(r"remove\s+(\d+)\s+threat", text)
        for t in threat_matches:
            value += int(t) * ER_BASELINES["threat_er"] * 0.7

        return round(value, 3)

    def evaluate_kit(self, set_code: str, df: pd.DataFrame) -> Optional[KitEvaluation]:
        """
        Evaluate a complete hero kit and return a KitEvaluation.

        Kit ERT is a hero-vs-hero ranking tool only. Not comparable to card ERT.

        Args:
            set_code: The set_code identifying the hero's nemesis pack.
            df: The full raw_cards dataframe.

        Returns:
            KitEvaluation if kit loaded successfully, None otherwise.
        """
        kit = load_hero_kit(set_code, df)
        if kit is None:
            return None

        hero_name = str(kit.hero_card.get("name", set_code))
        hero_forms = kit.hero_forms

        form_dicts = [f if isinstance(f, dict) else f.to_dict() for f in hero_forms]

        def _safe_float(val, default=0.0):
            if val is None:
                return default
            try:
                f = float(val)
                if pd.isna(f):
                    return default
                return f
            except (ValueError, TypeError):
                return default

        if len(form_dicts) > 1:
            resolved = [self._resolve_star_stat(_safe_float(fd.get("attack")), fd, "attack") for fd in form_dicts]
            avg_atk = sum(resolved) / len(resolved)
            resolved_thw = [self._resolve_star_stat(_safe_float(fd.get("thwart")), fd, "thwart") for fd in form_dicts]
            avg_thw = sum(resolved_thw) / len(resolved_thw)
            avg_def = sum(_safe_float(fd.get("defense")) for fd in form_dicts) / len(form_dicts)
            avg_hp = sum(_safe_float(fd.get("health")) for fd in form_dicts) / len(form_dicts)
        else:
            fd = form_dicts[0]
            avg_atk = self._resolve_star_stat(_safe_float(fd.get("attack")), fd, "attack")
            avg_thw = self._resolve_star_stat(_safe_float(fd.get("thwart")), fd, "thwart")
            avg_def = _safe_float(fd.get("defense"))
            avg_hp = _safe_float(fd.get("health"))

        hero_atk_value = avg_atk * HERO_ABILITY_VALUES["hero_atk_per_point"]
        hero_thw_value = avg_thw * HERO_ABILITY_VALUES["hero_thw_per_point"]
        hero_def_value = avg_def * HERO_ABILITY_VALUES["hero_def_per_point"]
        hero_hp_value = avg_hp * HERO_ABILITY_VALUES["hero_health_per_point"]

        hero_form_dict = kit.hero_card.to_dict()
        hero_ability_value = self._value_hero_abilities_from_dict(hero_form_dict)

        ae_value = self._value_alter_ego_abilities(kit.alter_ego_card.to_dict())

        nemesis_cost = self._calculate_nemesis_cost(kit.nemesis_cards)

        kit_er = (
            hero_atk_value
            + hero_thw_value
            + hero_def_value
            + hero_hp_value
            + hero_ability_value
            + ae_value
            + nemesis_cost
        )
        kit_er = round(kit_er, 3)
        kit_efficiency = kit_er / 1.0

        effective_atk = avg_atk
        effective_thw = avg_thw
        effective_def = avg_def
        effective_rec = float(kit.alter_ego_card.get("recover", 0) or 0)
        effective_hp = avg_hp

        components = {
            "hero_atk_value": round(hero_atk_value, 3),
            "hero_thw_value": round(hero_thw_value, 3),
            "hero_def_value": round(hero_def_value, 3),
            "hero_hp_value": round(hero_hp_value, 3),
            "hero_ability_value": round(hero_ability_value, 3),
            "ae_recovery_value": round(ae_value, 3),
            "nemesis_cost": round(nemesis_cost, 3),
        }

        return KitEvaluation(
            set_code=set_code,
            hero_name=hero_name,
            kit_ert=kit_er,
            kit_efficiency=kit_efficiency,
            kit_er=kit_er,
            hero_atk_value=round(hero_atk_value, 3),
            hero_thw_value=round(hero_thw_value, 3),
            hero_def_value=round(hero_def_value, 3),
            hero_hp_value=round(hero_hp_value, 3),
            hero_ability_value=round(hero_ability_value, 3),
            ae_recovery_value=round(ae_value, 3),
            ae_ability_value=0.0,
            nemesis_cost=round(nemesis_cost, 3),
            effective_atk=round(effective_atk, 3),
            effective_thw=round(effective_thw, 3),
            effective_def=round(effective_def, 3),
            effective_rec=round(effective_rec, 3),
            effective_hp=round(effective_hp, 3),
            components=components,
        )

    def _value_hero_abilities_from_dict(self, card_dict: dict) -> float:
        """
        Value hero response abilities from a raw dict row.

        Args:
            card_dict: The raw dataframe row as a dict.

        Returns:
            ER value of hero abilities.
        """
        ability_value = 0.0
        text = str(card_dict.get("text", "")).lower()

        draw_count = len(re.findall(r'draw \d+', text))
        if draw_count > 0:
            ability_value += draw_count * ER_BASELINES["draw_er"] * HERO_ABILITY_VALUES["hero_draw_response_mult"]

        damage_matches = re.findall(r'deal (\d+) damage', text)
        if damage_matches:
            total_damage = sum(int(m) for m in damage_matches)
            ability_value += total_damage * ER_BASELINES["damage_er"] * HERO_ABILITY_VALUES["hero_damage_response_mult"]

        if 'remove' in text and 'threat' in text:
            threat_count = len(re.findall(r'remove \d+ threat', text))
            if threat_count > 0:
                ability_value += threat_count * ER_BASELINES["threat_er"] * HERO_ABILITY_VALUES["hero_threat_removal_mult"]

        if 'ready' in text:
            ready_count = len(re.findall(r'ready', text))
            ability_value += ready_count * HERO_ABILITY_VALUES["hero_ready_bonus"]

        ability_value += HERO_ABILITY_VALUES["hero_passive_ability"]

        return round(ability_value, 3)

    def _calculate_nemesis_cost(self, nemesis_cards: list) -> float:
        """
        Calculate the total nemesis pack cost (negative burden on the player).

        Args:
            nemesis_cards: List of nemesis pack card dicts.

        Returns:
            Total nemesis cost in ER (negative value).
        """
        cost = 0.0
        n_obligations = 0
        n_minions = 0
        n_schemes = 0

        for card in nemesis_cards:
            type_code = str(card.get("type_code", ""))
            if type_code == "obligation":
                n_obligations += 1
            elif type_code == "minion":
                n_minions += 1
            elif type_code == "side_scheme":
                n_schemes += 1

        cost += NEMESIS_PACK_COSTS["obligation_penalty"] * n_obligations
        cost += NEMESIS_PACK_COSTS["nemesis_minion_probability"] * NEMESIS_PACK_COSTS["avg_minion_cost"] * n_minions
        cost += NEMESIS_PACK_COSTS["nemesis_scheme_probability"] * NEMESIS_PACK_COSTS["avg_scheme_cost"] * n_schemes

        return round(cost, 3)

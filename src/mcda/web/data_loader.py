"""Cached data loading functions and card image fetching."""

import json

import requests
import streamlit as st

from mcda.analytics.balance.text_parser import CardTextParser
from mcda.analytics.core.mechanic_values import DRAW_VALUE_UI
from mcda.analytics.core.universal_context import build_universal_context
from mcda.analytics.core.improved_mechanic_values import ImprovedMechanicValues

from .config import (
    CATEGORIZED_PATH,
    DATA_PATH,
    HERO_KIT_PATH,
    IMAGE_BASE,
    MECH_PATH,
    RESOURCE_PATH,
)


@st.cache_data
def load_cards() -> list:
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data["all_cards_ranked"]


@st.cache_data
def load_mechanics() -> dict:
    try:
        with open(MECH_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            # Check if this is improved mechanics file
            if "baselines" in data:
                data["improved_baselines"] = True
                # Extract ER values for display
                er_values = {}
                for key, baseline in data["baselines"].items():
                    if baseline.get("er_per_unit"):
                        er_values[key] = baseline["er_per_unit"]
                data["er_values"] = er_values
            return data
    except (FileNotFoundError, json.JSONDecodeError):
        return {"improved_baselines": False}


@st.cache_data
def load_resource_scores() -> list:
    try:
        with open(RESOURCE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


@st.cache_data
def load_hero_kit_scores() -> list:
    try:
        with open(HERO_KIT_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


@st.cache_data
def load_card_text_lookup() -> dict:
    try:
        with open(CATEGORIZED_PATH, "r", encoding="utf-8") as f:
            cards = json.load(f)
        return {c["code"]: c for c in cards if "code" in c}
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_image(code: str) -> bytes | None:
    """Fetch card image from marvelcdb. Returns None on failure."""
    try:
        resp = requests.get(IMAGE_BASE.format(code), timeout=5)
        if resp.status_code == 200 and len(resp.content) > 1000:
            return resp.content
    except Exception:
        pass
    return None


def get_effect_breakdown_details(card_text: str | None, breakdown: dict) -> dict:
    """
    Parse card text and generate detailed effect breakdowns showing:
    - What was parsed (damage count, threat count, etc)
    - Context baseline values (using improved baselines when available)
    - Calculation details
    """
    if not card_text:
        return {}

    try:
        parser = CardTextParser()
        parsed = parser.parse(card_text)
        
        # Try to load improved baselines
        try:
            imv = ImprovedMechanicValues()
            imv.load_card_data("data/processed/card_parser_full_pool.json")
            imv.compute_baselines()
            baselines = imv.get_er_baselines()
            use_improved = True
        except:
            # Fall back to standard context
            ctx = build_universal_context()
            use_improved = False
        
        details = {}

        if parsed.damage_amounts and "damage" in breakdown:
            total_dmg = sum(parsed.damage_amounts)
            if use_improved:
                er_value = baselines.get("damage_er", 1.080)
                context_value = f"damage ER (improved): {er_value:.3f}"
            else:
                er_value = ctx.damage_er
                context_value = f"damage ER: {er_value:.3f}"
            
            details["damage"] = {
                "parsed_value": f"{total_dmg} damage",
                "context_value": context_value,
                "calculation": f"{total_dmg} × {er_value:.3f}",
                "result": breakdown["damage"],
            }

        if parsed.threat_amounts and "threat" in breakdown:
            total_threat = sum(parsed.threat_amounts)
            if use_improved:
                er_value = baselines.get("threat_er", 1.549)
                context_value = f"threat ER (improved): {er_value:.3f}"
            else:
                er_value = ctx.threat_er
                context_value = f"threat ER: {er_value:.3f}"
            
            details["threat"] = {
                "parsed_value": f"{total_threat} threat",
                "context_value": context_value,
                "calculation": f"{total_threat} × {er_value:.3f}",
                "result": breakdown["threat"],
            }

        if parsed.draw_count and "draw" in breakdown:
            if use_improved:
                er_value = baselines.get("draw_er", 2.383)
                context_value = f"draw value (improved): {er_value:.3f} ER/card"
            else:
                er_value = DRAW_VALUE_UI
                context_value = f"draw value: {er_value:.3f} ER/card"
            
            details["draw"] = {
                "parsed_value": f"{parsed.draw_count} cards drawn",
                "context_value": context_value,
                "calculation": f"{parsed.draw_count} × {er_value:.3f}",
                "result": breakdown["draw"],
            }

        if parsed.stun_count and "stun" in breakdown:
            details["stun"] = {
                "parsed_value": f"{parsed.stun_count} stuns",
                "context_value": f"stun value: {ctx.stun:.3f}",
                "calculation": f"{parsed.stun_count} × {ctx.stun:.3f}",
                "result": breakdown["stun"],
            }

        if parsed.confuse_count and "confuse" in breakdown:
            details["confuse"] = {
                "parsed_value": f"{parsed.confuse_count} confuses",
                "context_value": f"confuse value: {ctx.confuse:.3f}",
                "calculation": f"{parsed.confuse_count} × {ctx.confuse:.3f}",
                "result": breakdown["confuse"],
            }

        if parsed.tough_count and "tough" in breakdown:
            details["tough"] = {
                "parsed_value": f"{parsed.tough_count} tough",
                "context_value": f"tough value: {ctx.tough:.3f}",
                "calculation": f"{parsed.tough_count} × {ctx.tough:.3f}",
                "result": breakdown["tough"],
            }

        if parsed.prevent_count and "prevent" in breakdown:
            details["prevent"] = {
                "parsed_value": f"{parsed.prevent_count} damage prevented",
                "context_value": f"block value: {ctx.block:.3f}",
                "calculation": f"{parsed.prevent_count} × {ctx.block:.3f}",
                "result": breakdown["prevent"],
            }

        if parsed.heal_count and "heal" in breakdown:
            if use_improved:
                er_value = baselines.get("heal_er", 1.588)
                context_value = f"heal ER (improved): {er_value:.3f}"
            else:
                er_value = ctx.heal_er
                context_value = f"heal ER: {er_value:.3f}"
            
            details["heal"] = {
                "parsed_value": f"{parsed.heal_count} HP healed",
                "context_value": context_value,
                "calculation": f"{parsed.heal_count} × {er_value:.3f}",
                "result": breakdown["heal"],
            }

        return details
    except Exception:
        return {}

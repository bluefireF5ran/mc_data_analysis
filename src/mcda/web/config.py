"""Shared constants and configuration for the Streamlit app."""

from pathlib import Path

from mcda.analytics.core.mechanic_values import (
    DRAW_VALUE_UI,
    EFFECT_ZERO_THRESHOLD,
    RESOURCE_COLORS,
    TIER_EXPLANATIONS,
)

# ── Paths ──────────────────────────────────────────────────────────────────
_PROJECT_ROOT = Path(__file__).resolve().parents[3]  # src/mcda/web → project root
DATA_DIR = _PROJECT_ROOT / "data" / "processed"

# Use improved tier list with new baselines
DATA_PATH = DATA_DIR / "card_tier_list_improved.json"
# Fallback to original tier list if improved version doesn't exist
if not DATA_PATH.exists():
    DATA_PATH = DATA_DIR / "card_tier_list.json"

MECH_PATH = DATA_DIR / "improved_mechanic_baselines.json"
# Fallback to original mechanic values if improved version doesn't exist
if not MECH_PATH.exists():
    MECH_PATH = DATA_DIR / "mechanic_values.json"

RESOURCE_PATH = DATA_DIR / "resource_card_scores.json"
HERO_KIT_PATH = DATA_DIR / "hero_kit_scores.json"
CATEGORIZED_PATH = DATA_DIR / "categorized_cards.json"
FILTER_CACHE = _PROJECT_ROOT / ".streamlit" / "filter_cache.json"

IMAGE_BASE = "https://marvelcdb.com/bundles/cards/{}.jpg"

# ── Tier / faction styling ─────────────────────────────────────────────────
TIER_COLORS = {
    "S+": "#FF4500",
    "S": "#FFD700",
    "A": "#32CD32",
    "B": "#4169E1",
    "C": "#808080",
    "D": "#FF8C00",
    "E": "#FF8C00",
    "F": "#DC143C",
}

FACTION_COLORS = {
    "basic": "#A9A9A9",
    "aggression": "#DC143C",
    "justice": "#FFD700",
    "leadership": "#4169E1",
    "protection": "#32CD32",
    "hero": "#9B59B6",
    "pool": "#E91E63",
    "campaign": "#FF6F00",
    "pvp": "#FF1493",
}

FACTION_LABELS = {
    "basic": "Basic",
    "aggression": "Aggression",
    "justice": "Justice",
    "leadership": "Leadership",
    "protection": "Protection",
    "hero": "Hero-Specific",
    "pool": "Pool",
    "campaign": "Campaign",
    "pvp": "PvP-Exclusive",
}

# ── Default filter state ───────────────────────────────────────────────────
DEFAULT_FILTERS = {
    "tiers": ["S+", "S", "A"],
    "types": ["ally", "event", "upgrade", "support", "resource"],
    "factions": ["basic", "aggression", "justice", "leadership", "protection"],
    "cost_range": [0, 6],
    "sort_by": "ER Efficiency",
}

# ── Breakdown chart colors ─────────────────────────────────────────────────
BAR_EFFECT = "#636efa"
BAR_NEGATIVE = "#ef553b"
BAR_RESTRICTION = "#ab63fa"
BAR_STRUCTURAL = "#00cc96"

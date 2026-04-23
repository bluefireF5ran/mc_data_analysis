"""Filter persistence and application logic."""

import json

from mcda.analytics.core.mechanic_values import EFFECT_ZERO_THRESHOLD

from .config import DEFAULT_FILTERS, FILTER_CACHE


def load_filters() -> dict:
    try:
        with open(FILTER_CACHE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return dict(DEFAULT_FILTERS)


def save_filters(filters: dict) -> None:
    FILTER_CACHE.parent.mkdir(parents=True, exist_ok=True)
    with open(FILTER_CACHE, "w", encoding="utf-8") as f:
        json.dump(filters, f)


def is_nonzero(val):
    return isinstance(val, (int, float)) and abs(val) > EFFECT_ZERO_THRESHOLD


def apply_filters(cards, tiers, types, factions, cost_range, search):
    """Apply common filter logic to a card list."""
    return [
        c for c in cards
        if c.get("tier", c.get("grade", "")) in tiers
        and c.get("type", c.get("card_type", "")) in types
        and c.get("faction", c.get("faction_code", "")) in factions
        and cost_range[0] <= c.get("cost", 0) <= cost_range[1]
        and (not search or search in c.get("name", "").lower())
    ]

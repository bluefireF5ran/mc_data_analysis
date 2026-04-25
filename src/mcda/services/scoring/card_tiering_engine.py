"""
card_tiering_engine.py - Automated card evaluation and tiering.

Loads all player cards, evaluates each using the ER model with universal
(game-wide average) values, assigns tier ratings, and exports ranked results.

Usage:
    python scripts/card_tiering_engine.py
"""
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SRC_ROOT = ROOT / "src"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(SRC_ROOT))

import json
import pandas as pd

from mcda.analytics.core.universal_context import build_universal_context
from mcda.analytics.core.mechanic_values import TIER_THRESHOLDS
from mcda.analytics.balance.text_parser import CardTextParser
from mcda.analytics.balance.effect_valuer import EffectValuer
from mcda.analytics.balance.card_evaluator import CardEvaluator
from mcda.analytics.balance.pool_effect_evaluator import PoolEffectBridge
from mcda.analytics.mathematical.er_model import CardEvaluation

PLAYER_TYPES = ["ally", "event", "upgrade", "support", "resource", "player_side_scheme"]
PLAYER_FACTIONS = ["basic", "aggression", "justice", "leadership", "protection", "hero", "pool", "campaign"]


def assign_tier(er_efficiency: float) -> str:
    """Map ER efficiency score to tier letter."""
    for tier, threshold in TIER_THRESHOLDS:
        if er_efficiency >= threshold:
            return tier
    return "F"


def evaluation_to_dict(ev: CardEvaluation, is_campaign: bool = False,
                        is_hero_specific: bool = False, is_pvp: bool = False) -> dict:
    """Convert CardEvaluation to JSON-serializable dict with full breakdown."""
    restriction_adj = ev.effect_value_raw * (ev.restriction_factor - 1)
    return {
        "name": ev.name,
        "code": ev.code,
        "type": ev.card_type,
        "faction": "pvp" if is_pvp else ev.faction,
        "cost": ev.cost,
        "tier": assign_tier(ev.er_efficiency),
        "raw_score": round(ev.raw_score, 3),
        "er_efficiency": round(ev.er_efficiency, 3),
        "restriction_factor": round(ev.restriction_factor, 3),
        "base_stat_value": round(ev.base_stat_value, 3),
        "effect_value_raw": round(ev.effect_value_raw, 3),
        "effect_value": round(ev.effect_value, 3),
        "restriction_adjustment": round(restriction_adj, 3),
        "versatility_bonus": round(ev.versatility_bonus, 3),
        "block_value": round(ev.block_value, 3),
        "cost_penalty": round(ev.cost_penalty, 3),
        "tempo_tax": round(ev.tempo_tax, 3),
        "board_slot_cost": round(ev.board_slot_cost, 3),
        "breakdown": {k: round(v, 3) if isinstance(v, (int, float)) else v for k, v in ev.effect_breakdown.items()},
        "scaled_breakdown": {k: round(v, 3) if isinstance(v, (int, float)) else v for k, v in ev.scaled_breakdown.items()},
        "is_campaign": is_campaign,
        "is_hero_specific": is_hero_specific,
        "is_pvp": is_pvp,
    }


def load_player_cards(data_dir: Path) -> pd.DataFrame:
    """Load and filter player cards from parquet."""
    df = pd.read_parquet(data_dir / "raw_cards.parquet")
    mask = (
        df["type_code"].isin(PLAYER_TYPES)
        & df["faction_code"].isin(PLAYER_FACTIONS)
    )
    return df[mask].copy()


def row_to_card_dict(row, hero_atk_lookup: dict = None, hero_thw_lookup: dict = None,
                      hero_def_lookup: dict = None, hero_recovery_lookup: dict = None,
                      hero_atk_boosted_lookup: dict = None, hero_thw_boosted_lookup: dict = None,
                      hero_def_boosted_lookup: dict = None) -> dict:
    """Convert a DataFrame row to a dict matching CardEvaluator's expected keys."""
    result = {
        "code": str(row.get("code", "")),
        "name": str(row.get("name", "")),
        "type_code": str(row.get("type_code", "")),
        "faction_code": str(row.get("faction_code", "")),
        "cost": row.get("cost"),
        "health": row.get("health"),
        "attack": row.get("attack"),
        "thwart": row.get("thwart"),
        "attack_cost": row.get("attack_cost"),
        "thwart_cost": row.get("thwart_cost"),
        "text": str(row.get("text", "") or ""),
        "traits": str(row.get("traits", "") or ""),
        "resource_energy": row.get("resource_energy"),
        "resource_mental": row.get("resource_mental"),
        "resource_physical": row.get("resource_physical"),
        "resource_wild": row.get("resource_wild"),
    }
    set_code = str(row.get("set_code", ""))
    # Attach hero stats for hero-specific cards (ready values, etc.)
    if hero_atk_lookup and set_code in hero_atk_lookup:
        result["hero_atk"] = hero_atk_lookup[set_code]
    if hero_thw_lookup and set_code in hero_thw_lookup:
        result["hero_thw"] = hero_thw_lookup[set_code]
    if hero_def_lookup and set_code in hero_def_lookup:
        result["hero_def"] = hero_def_lookup[set_code]
    # Attach hero recovery for damage-taking cards (Maximum Effort, Yoo-Hoo, etc.)
    if hero_recovery_lookup and set_code in hero_recovery_lookup:
        result["hero_recovery"] = hero_recovery_lookup[set_code]
    # Attach boosted hero stats (after hero abilities trigger)
    if hero_atk_boosted_lookup and set_code in hero_atk_boosted_lookup:
        result["hero_atk_boosted"] = hero_atk_boosted_lookup[set_code]
    if hero_thw_boosted_lookup and set_code in hero_thw_boosted_lookup:
        result["hero_thw_boosted"] = hero_thw_boosted_lookup[set_code]
    if hero_def_boosted_lookup and set_code in hero_def_boosted_lookup:
        result["hero_def_boosted"] = hero_def_boosted_lookup[set_code]
    return result


def evaluate_all(evaluator: CardEvaluator, df: pd.DataFrame,
                 hero_atk_lookup: dict = None, hero_thw_lookup: dict = None,
                 hero_def_lookup: dict = None, hero_recovery_lookup: dict = None,
                 hero_atk_boosted_lookup: dict = None, hero_thw_boosted_lookup: dict = None,
                 hero_def_boosted_lookup: dict = None) -> list:
    """Evaluate every card and return list of (CardEvaluation, meta) tuples."""
    import re

    results = []
    for _, row in df.iterrows():
        card = row_to_card_dict(row, hero_atk_lookup, hero_thw_lookup, hero_def_lookup, hero_recovery_lookup,
                                 hero_atk_boosted_lookup, hero_thw_boosted_lookup, hero_def_boosted_lookup)
        faction = card.get("faction_code", "")
        text = str(card.get("text", "")).lower()
        set_code = str(row.get("set_code", ""))

        # Tag campaign-exclusive: faction == campaign
        is_campaign = faction == "campaign"

        # Tag PvP-exclusive: Civil War leader-specific player cards
        # These reference "your [Name] leader" and only work in competitive mode
        is_pvp = bool(
            re.search(r"(?:your|the enemy)\s+(?:\w[\w\-]*\s+)*leader", text)
            and faction == "basic"
        )
        # Tag hero-specific: hero faction cards
        is_hero_specific = faction == "hero"

        try:
            ev = evaluator.evaluate_card(card)
            results.append((ev, is_campaign, is_hero_specific, is_pvp))
        except Exception as e:
            print(f"  [WARN] {card['name']}: {e}")
    return results


def build_output(results: list, ctx=None) -> dict:
    """Build the full output structure."""
    cards = [evaluation_to_dict(ev, is_campaign=camp, is_hero_specific=hero, is_pvp=pvp)
             for ev, camp, hero, pvp in results]

    # Sort by efficiency descending
    cards.sort(key=lambda c: c["er_efficiency"], reverse=True)

    # Tier distribution
    tier_dist = {}
    for c in cards:
        tier_dist[c["tier"]] = tier_dist.get(c["tier"], 0) + 1

    # Group by type
    by_type = {}
    for c in cards:
        by_type.setdefault(c["type"], []).append(c)

    # Group by faction
    by_faction = {}
    for c in cards:
        by_faction.setdefault(c["faction"], []).append(c)

    return {
        "metadata": {
            "date": date.today().isoformat(),
            "num_cards": len(cards),
            "universal_context": {
                "block": round(ctx.block, 3) if ctx else 3.834,
                "stun": round(ctx.stun, 3) if ctx else 2.412,
                "confuse": round(ctx.confuse, 3) if ctx else 3.716,
                "tough": round(ctx.tough, 3) if ctx else 5.313,
            },
            "tier_thresholds": {t: th for t, th in TIER_THRESHOLDS if th != float("-inf")},
        },
        "tier_distribution": tier_dist,
        "cards_by_type": by_type,
        "cards_by_faction": by_faction,
        "all_cards_ranked": cards,
    }


def print_summary(cards: list):
    """Print a readable summary to console."""
    tier_dist = {}
    for c in cards:
        tier_dist[c["tier"]] = tier_dist.get(c["tier"], 0) + 1

    print("\n" + "=" * 70)
    print("CARD TIERING ENGINE - Universal Ratings")
    print("=" * 70)
    print(f"\nTotal cards evaluated: {len(cards)}")

    print("\nTier Distribution:")
    for tier in ["S+", "S", "A", "B", "C", "D", "F"]:
        count = tier_dist.get(tier, 0)
        bar = "#" * count
        print(f"  {tier}: {count:4d}  {bar}")

    # Top cards overall
    ranked = sorted(cards, key=lambda c: c["er_efficiency"], reverse=True)
    print("\nTop 15 Cards (by ER efficiency):")
    print(f"  {'Name':<35} {'Type':<8} {'Cost':>4} {'Eff':>6} {'Tier':>4}")
    print(f"  {'-'*35} {'-'*8} {'-'*4} {'-'*6} {'-'*4}")
    for c in ranked[:15]:
        print(f"  {c['name'][:35]:<35} {c['type']:<8} {c['cost']:>4} {c['er_efficiency']:>6.3f} {c['tier']:>4}")

    # Bottom 5
    print("\nBottom 5 Cards:")
    for c in ranked[-5:]:
        print(f"  {c['name'][:35]:<35} {c['type']:<8} {c['cost']:>4} {c['er_efficiency']:>6.3f} {c['tier']:>4}")

    # Per-type top cards
    print("\nTop Cards by Type:")
    by_type = {}
    for c in cards:
        by_type.setdefault(c["type"], []).append(c)

    for ctype in ["ally", "event", "upgrade", "support"]:
        type_cards = by_type.get(ctype, [])
        if not type_cards:
            continue
        type_cards.sort(key=lambda c: c["er_efficiency"], reverse=True)
        top = type_cards[0]
        print(f"  {ctype:>8}: {top['name'][:30]:<30} eff={top['er_efficiency']:.3f} ({top['tier']})")

    # Spot-check: Clear the Area
    cta = [c for c in cards if "Clear the Area" in c["name"]]
    if cta:
        c = cta[0]
        print(f"\nSpot-check: {c['name']}")
        print(f"  Cost: {c['cost']}, Efficiency: {c['er_efficiency']:.3f}, Tier: {c['tier']}")
        print(f"  Breakdown: {c['breakdown']}")


def main():
    data_dir = ROOT / "data" / "processed"
    output_path = data_dir / "card_tier_list.json"

    print("Loading player cards...")
    df = load_player_cards(data_dir)
    print(f"  Found {len(df)} player cards")

    # Build hero stat lookups from FULL parquet (hero identity cards are filtered out of df)
    all_cards = pd.read_parquet(data_dir / "raw_cards.parquet")
    hero_cards = all_cards[all_cards["type_code"] == "hero"]
    alter_ego_cards = all_cards[all_cards["type_code"] == "alter_ego"]
    
    hero_atk_lookup = {}
    hero_thw_lookup = {}
    hero_def_lookup = {}
    hero_recovery_lookup = {}
    hero_atk_boosted_lookup = {}
    hero_thw_boosted_lookup = {}
    hero_def_boosted_lookup = {}
    
    # Import hero ability parser
    from mcda.analytics.balance.hero_ability_parser import HeroAbilityParser
    
    for _, hero_row in hero_cards.iterrows():
        sc = str(hero_row.get("set_code", ""))
        atk = hero_row.get("attack")
        thw = hero_row.get("thwart")
        defense = hero_row.get("defense")
        if atk and not pd.isna(atk):
            hero_atk_lookup[sc] = int(atk)
        if thw and not pd.isna(thw):
            hero_thw_lookup[sc] = int(thw)
        if defense and not pd.isna(defense):
            hero_def_lookup[sc] = int(defense)
        
        # Calculate boosted stats based on hero abilities
        base_atk = int(atk) if atk and not pd.isna(atk) else 1
        base_thw = int(thw) if thw and not pd.isna(thw) else 1
        base_def = int(defense) if defense and not pd.isna(defense) else 1
        
        boosted_atk, boosted_thw, boosted_def = HeroAbilityParser.get_hero_boosted_stats(
            sc, base_atk, base_thw, base_def
        )
        
        if boosted_atk != base_atk:
            hero_atk_boosted_lookup[sc] = boosted_atk
        if boosted_thw != base_thw:
            hero_thw_boosted_lookup[sc] = boosted_thw
        if boosted_def != base_def:
            hero_def_boosted_lookup[sc] = boosted_def
    
    # Get recovery from alter-ego cards (where the recover field is stored)
    for _, alter_row in alter_ego_cards.iterrows():
        sc = str(alter_row.get("set_code", ""))
        rec = alter_row.get("recover")
        if rec and not pd.isna(rec):
            hero_recovery_lookup[sc] = int(rec)

    print("Building universal evaluator with pool bridge...")
    ctx = build_universal_context()
    parser = CardTextParser()
    valuer = EffectValuer(ctx)
    pool_bridge = PoolEffectBridge()
    evaluator = CardEvaluator(valuer, parser, pool_bridge=pool_bridge)

    print("Evaluating cards...")
    results = evaluate_all(evaluator, df, hero_atk_lookup, hero_thw_lookup, hero_def_lookup, hero_recovery_lookup,
                          hero_atk_boosted_lookup, hero_thw_boosted_lookup, hero_def_boosted_lookup)
    print(f"  Evaluated {len(results)} cards successfully")

    cards = [evaluation_to_dict(ev, is_campaign=camp, is_hero_specific=hero, is_pvp=pvp)
             for ev, camp, hero, pvp in results]
    output = build_output(results, ctx)

    print(f"Exporting to {output_path}...")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    print_summary(cards)
    print(f"\nDone. Results saved to {output_path}")


if __name__ == "__main__":
    main()

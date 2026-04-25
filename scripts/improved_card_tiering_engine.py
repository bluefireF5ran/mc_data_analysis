#!/usr/bin/env python3
"""
improved_card_tiering_engine.py - Card tiering with improved baselines

This script generates a tier list using:
1. Improved ER baselines from card_parser_full_pool.json (1,456 cards)
2. Mechanic interactions from rules knowledge base
3. Context-aware effect valuation

Usage:
    python scripts/improved_card_tiering_engine.py
"""

import sys
from datetime import date
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

import json
import pandas as pd

from mcda.analytics.core.improved_mechanic_values import ImprovedMechanicValues
from mcda.analytics.core.improved_effect_valuer import ImprovedEffectValuer
from mcda.analytics.core.villain_context import ContextualValues
from mcda.analytics.balance.text_parser import CardTextParser
from mcda.analytics.balance.card_evaluator import CardEvaluator
from mcda.analytics.mathematical.er_model import CardEvaluation
from mcda.analytics.core.mechanic_values import TIER_THRESHOLDS as OLD_THRESHOLDS

PLAYER_TYPES = ["ally", "event", "upgrade", "support", "resource", "player_side_scheme"]
PLAYER_FACTIONS = ["basic", "aggression", "justice", "leadership", "protection", "hero", "pool", "campaign"]


def load_improved_baselines() -> dict:
    """Load improved baselines from JSON file."""
    try:
        with open("data/processed/improved_mechanic_baselines.json", "r") as f:
            data = json.load(f)
            return data.get("baselines", {})
    except FileNotFoundError:
        print("[WARN] Improved baselines not found, using current baselines")
        return {
            "damage_er": 1.080,
            "threat_er": 1.549,
            "heal_er": 1.588,
            "draw_er": 2.383,
        }


def compute_improved_tier_thresholds(baselines: dict) -> list:
    """
    Compute tier thresholds based on improved baselines.
    
    The thresholds are scaled proportionally to the new baselines.
    """
    # Base thresholds (from old system)
    old_thresholds = {
        "S+": 4.261,
        "S": 3.058,
        "A": 2.196,
        "B": 1.464,
        "C": 0.867,
        "D": 0.286,
        "E": 0.0,
    }
    
    # Scaling factor based on improved baselines
    # Damage ER increased from 0.732 to 1.080 = 1.475x
    old_damage_er = 0.732
    new_damage_er = baselines.get("damage_er", 1.080)
    scaling_factor = new_damage_er / old_damage_er if old_damage_er > 0 else 1.0
    
    print(f"[INFO] Scaling tier thresholds by factor: {scaling_factor:.3f}")
    
    # Apply scaling to thresholds
    new_thresholds = []
    for tier, threshold in old_thresholds.items():
        if threshold != float("-inf") and threshold > 0:
            new_threshold = threshold * scaling_factor
            new_thresholds.append((tier, round(new_threshold, 3)))
        else:
            new_thresholds.append((tier, threshold))
    
    return new_thresholds


def assign_tier(er_efficiency: float, thresholds: list) -> str:
    """Map ER efficiency score to tier letter."""
    for tier, threshold in thresholds:
        if er_efficiency >= threshold:
            return tier
    return "F"


def evaluation_to_dict(ev: CardEvaluation, is_campaign: bool = False,
                       is_hero_specific: bool = False, is_pvp: bool = False,
                       thresholds: list = None) -> dict:
    """Convert CardEvaluation to JSON-serializable dict with full breakdown."""
    restriction_adj = ev.effect_value_raw * (ev.restriction_factor - 1)
    return {
        "name": ev.name,
        "code": ev.code,
        "type": ev.card_type,
        "faction": "pvp" if is_pvp else ev.faction,
        "cost": ev.cost,
        "tier": assign_tier(ev.er_efficiency, thresholds),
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


def row_to_card_dict(row) -> dict:
    """Convert a DataFrame row to a dict matching CardEvaluator's expected keys."""
    return {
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


def evaluate_all(evaluator: CardEvaluator, df: pd.DataFrame, thresholds: list) -> list:
    """Evaluate every card and return list of (CardEvaluation, meta) tuples."""
    results = []
    for _, row in df.iterrows():
        card = row_to_card_dict(row)
        faction = card.get("faction_code", "")
        
        # Tag campaign-exclusive
        is_campaign = faction == "campaign"
        is_hero_specific = faction == "hero"
        is_pvp = False
        
        try:
            ev = evaluator.evaluate_card(card)
            results.append((ev, is_campaign, is_hero_specific, is_pvp))
        except Exception as e:
            print(f"  [WARN] {card['name']}: {e}")
    return results


def build_output(results: list, thresholds: list, ctx=None) -> dict:
    """Build the full output structure."""
    cards = [evaluation_to_dict(ev, is_campaign=camp, is_hero_specific=hero, is_pvp=pvp, thresholds=thresholds)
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
            "improved_baselines": True,
            "universal_context": {
                "block": round(ctx.block, 3) if ctx else 3.834,
                "stun": round(ctx.stun, 3) if ctx else 2.412,
                "confuse": round(ctx.confuse, 3) if ctx else 3.716,
                "tough": round(ctx.tough, 3) if ctx else 5.313,
            },
            "tier_thresholds": {t: th for t, th in thresholds if th != float("-inf")},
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
    print("IMPROVED CARD TIERING ENGINE - Universal Ratings")
    print("=" * 70)
    print(f"\nTotal cards evaluated: {len(cards)}")

    print("\nTier Distribution:")
    for tier in ["S+", "S", "A", "B", "C", "D", "F"]:
        count = tier_dist.get(tier, 0)
        bar = "#" * count
        print(f"  {tier}: {count:4d}  {bar[:50]}")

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


def main():
    """Main entry point."""
    print("\n" + "=" * 70)
    print("Improved Card Tiering Engine")
    print("=" * 70)
    
    # Load improved baselines
    print("\n[1/5] Loading improved baselines...")
    baselines = load_improved_baselines()
    print(f"  Damage ER: {baselines.get('damage_er', 1.080):.3f}")
    print(f"  Threat ER: {baselines.get('threat_er', 1.549):.3f}")
    print(f"  Heal ER: {baselines.get('heal_er', 1.588):.3f}")
    print(f"  Draw ER: {baselines.get('draw_er', 2.383):.3f}")
    
    # Compute improved tier thresholds
    print("\n[2/5] Computing improved tier thresholds...")
    thresholds = compute_improved_tier_thresholds(baselines)
    for tier, threshold in thresholds:
        if threshold != float("-inf"):
            print(f"  {tier}: {threshold:.3f}")
    
    # Load player cards
    print("\n[3/5] Loading player cards...")
    data_dir = Path("data/processed")
    df = load_player_cards(data_dir)
    print(f"  Loaded {len(df)} player cards")
    
    # Create improved context and valuer
    print("\n[4/5] Creating improved evaluator...")
    ctx = ContextualValues(
        damage_er=baselines.get("damage_er", 1.080),
        threat_er=baselines.get("threat_er", 1.549),
        heal_er=baselines.get("heal_er", 1.588),
        draw=baselines.get("draw_er", 2.383),
    )
    
    # Use improved effect valuer
    valuer = ImprovedEffectValuer(ctx, baselines)
    parser = CardTextParser()
    evaluator = CardEvaluator(valuer, parser)
    
    # Evaluate all cards
    print("\n[5/5] Evaluating all cards...")
    results = evaluate_all(evaluator, df, thresholds)
    
    # Build output
    output = build_output(results, thresholds, ctx)
    
    # Print summary
    print_summary(output["all_cards_ranked"])
    
    # Save to file
    output_path = data_dir / "card_tier_list_improved.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    
    print(f"\n[OK] Tier list saved to: {output_path}")
    print(f"  Total cards: {output['metadata']['num_cards']}")
    print(f"  Date: {output['metadata']['date']}")
    print("=" * 70)


if __name__ == "__main__":
    main()

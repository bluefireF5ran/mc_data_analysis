"""
compute_6b_values.py  —  Phase 6B: derive C2 values from text-parsing data.

Computes:
  - per_technique_damage: avg damage from Technique-trait player cards
  - cost_reduction_superpower: fraction of player cards with Superpower trait
  - cost_reduction_trait: fraction of player cards with *any* named trait
  - stun_base: market ER per stun / STUN_VALUE
  - confuse_base: market ER per confuse / CONFUSE_VALUE
  - deck_penalty: deck_size / (deck_size + discard_mid_game)

Usage:
    python -m scripts.compute_6b_values
"""
import sys
import re
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd
import numpy as np

import mcda.analytics.core.mechanic_values as mv

DATA_DIR = ROOT / "data" / "processed"

PLAYER_TYPES = ["ally", "event", "upgrade", "support", "resource", "player_side_scheme"]
PLAYER_FACTIONS = ["basic", "aggression", "justice", "leadership", "protection", "hero", "pool", "campaign"]


def load_player_cards() -> pd.DataFrame:
    df = pd.read_parquet(DATA_DIR / "raw_cards.parquet")
    mask = (
        df["type_code"].isin(PLAYER_TYPES)
        & df["faction_code"].isin(PLAYER_FACTIONS)
    )
    return df[mask].copy()


def has_trait(traits_str: str, trait: str) -> bool:
    return trait.lower() in str(traits_str or "").lower()


def extract_damage_amounts(text: str) -> list[int]:
    """Return all explicit integer damage amounts from card text."""
    amounts = []
    for m in re.finditer(r'\b(\d+)\s+damage\b', text, re.IGNORECASE):
        amounts.append(int(m.group(1)))
    return amounts


# ---------------------------------------------------------------------------
# 1. per_technique_damage
# ---------------------------------------------------------------------------

def compute_technique_damage(df: pd.DataFrame) -> dict:
    tech_cards = df[df["traits"].apply(lambda t: has_trait(t, "Technique"))]
    damages = []
    for _, row in tech_cards.iterrows():
        text = str(row.get("text", "") or "")
        amounts = extract_damage_amounts(text)
        if amounts:
            # Take the max per card (technique "resolves" its biggest effect)
            damages.append(max(amounts))
    return {
        "count": len(tech_cards),
        "with_damage": len(damages),
        "all_amounts": damages,
        "mean": round(float(np.mean(damages)), 3) if damages else None,
        "median": round(float(np.median(damages)), 3) if damages else None,
    }


# ---------------------------------------------------------------------------
# 2. cost_reduction_superpower / cost_reduction_trait
# ---------------------------------------------------------------------------

def compute_cost_reduction_fracs(df: pd.DataFrame) -> dict:
    """
    cost_reduction_superpower: fraction of player cards with "Superpower" trait.
    cost_reduction_trait: fraction of player cards with *any* named trait listed.

    Interpretation: these represent the probability that a cost-reduction
    restriction (restricted to Superpower / a specific trait) is relevant when
    you draw/play a card.  A higher fraction → higher multiplier.
    """
    total = len(df)
    superpower_count = df["traits"].apply(lambda t: has_trait(t, "Superpower")).sum()

    # "has any named trait" = traits column is non-empty and contains at least one trait
    # (most cards have traits; trait-restricted discounts apply to these)
    def has_any_trait(t: str) -> bool:
        s = str(t or "").strip()
        return bool(s) and s.lower() not in ("nan", "none", "")

    any_trait_count = df["traits"].apply(has_any_trait).sum()

    # Top-5 individual traits by frequency (informational)
    all_traits = []
    for t in df["traits"].dropna():
        for piece in str(t).split("."):
            piece = piece.strip()
            if piece:
                all_traits.append(piece)
    from collections import Counter
    top_traits = Counter(all_traits).most_common(10)

    return {
        "total_player_cards": int(total),
        "superpower_count": int(superpower_count),
        "cost_reduction_superpower": round(superpower_count / total, 3) if total else None,
        "any_trait_count": int(any_trait_count),
        "cost_reduction_any_trait": round(any_trait_count / total, 3) if total else None,
        "top_traits": [(trait, count) for trait, count in top_traits],
    }


# ---------------------------------------------------------------------------
# 3. stun_base / confuse_base (market rate approach)
# ---------------------------------------------------------------------------

def _count_in_text(text: str, keyword: str) -> int:
    """Count non-overlapping occurrences of keyword as a word in text."""
    return len(re.findall(rf'\b{re.escape(keyword)}\b', text, re.IGNORECASE))


def compute_status_market_rates(df: pd.DataFrame) -> dict:
    """
    For each stun-granting event/upgrade, compute ER = cost + 1.
    Market rate per stun = sum(ER) / total_stuns_granted.
    stun_base = market_rate / STUN_VALUE.
    Similarly for confuse.
    """
    # Only events and upgrades (where stun is an active grant)
    active_types = ["event", "upgrade"]
    active_df = df[df["type_code"].isin(active_types)].copy()

    stun_er_total = 0.0
    stun_count = 0
    confuse_er_total = 0.0
    confuse_count = 0

    stun_cards = []
    confuse_cards = []

    for _, row in active_df.iterrows():
        text = str(row.get("text", "") or "")
        cost = row.get("cost")
        try:
            cost_f = float(cost) if cost is not None else None
        except (TypeError, ValueError):
            cost_f = None
        if cost_f is None or pd.isna(cost_f):
            continue

        er = cost_f + 1.0
        n_stun = _count_in_text(text, "stun")
        n_confuse = _count_in_text(text, "confuse")

        if n_stun > 0:
            stun_er_total += er
            stun_count += n_stun
            stun_cards.append((row.get("name", "?"), cost_f, n_stun, er))

        if n_confuse > 0:
            confuse_er_total += er
            confuse_count += n_confuse
            confuse_cards.append((row.get("name", "?"), cost_f, n_confuse, er))

    stun_market = stun_er_total / stun_count if stun_count else None
    confuse_market = confuse_er_total / confuse_count if confuse_count else None

    stun_value = mv.STUN_VALUE
    confuse_value = mv.CONFUSE_VALUE

    stun_base = round(stun_market / stun_value, 3) if stun_market else None
    confuse_base = round(confuse_market / confuse_value, 3) if confuse_market else None

    return {
        "STUN_VALUE": round(stun_value, 3),
        "CONFUSE_VALUE": round(confuse_value, 3),
        "stun": {
            "er_total": round(stun_er_total, 2),
            "count": stun_count,
            "card_count": len(stun_cards),
            "market_rate": round(stun_market, 3) if stun_market else None,
            "stun_base": stun_base,
            "sample_cards": [(n, c, ns) for n, c, ns, e in stun_cards[:6]],
        },
        "confuse": {
            "er_total": round(confuse_er_total, 2),
            "count": confuse_count,
            "card_count": len(confuse_cards),
            "market_rate": round(confuse_market, 3) if confuse_market else None,
            "confuse_base": confuse_base,
            "sample_cards": [(n, c, ns) for n, c, ns, e in confuse_cards[:6]],
        },
    }


# ---------------------------------------------------------------------------
# 4. SEARCH_MULTIPLIERS — pool-size derivation
# ---------------------------------------------------------------------------

def compute_search_penalties() -> dict:
    """
    Deck-penalty from pool size math.

    Standard MC deck = 40 cards (game rule).
    Discard mid-game: heroes draw ~5 cards/turn, play ~5. After ~4 turns
    the deck has been cycled ~20 cards. Many are played (staying out of the
    deck+discard pool). Safe estimate: ~10 cards in discard at mid-game.
    Encounter deck: typically 30-35 cards (modular + scenario + nemesis ≈ 30).

    deck_penalty = deck_size / (deck_size + discard_size)
    """
    avg_deck_size = 40          # game rule
    avg_discard_mid = 10        # estimate: early-to-mid game usage
    avg_encounter_deck = 30     # estimated encounter deck size

    combined = avg_deck_size + avg_discard_mid  # 50
    deck_penalty = round(avg_deck_size / combined, 3)           # 0.800
    discard_frac = round(avg_discard_mid / combined, 3)         # 0.200

    return {
        "avg_deck_size": avg_deck_size,
        "avg_discard_mid": avg_discard_mid,
        "avg_encounter_deck": avg_encounter_deck,
        "combined_pool": combined,
        "deck_penalty_derived": deck_penalty,
        "discard_fraction": discard_frac,
        "note": "discard_penalty kept CALIBRATED (visible pool = predictable find, pool math alone undershoots)",
    }


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------

def main():
    print("compute_6b_values.py — Phase 6B")
    print("Loading player cards...")
    df = load_player_cards()
    print(f"  {len(df)} player cards loaded\n")

    # --- per_technique_damage ---
    tech = compute_technique_damage(df)
    print("=== per_technique_damage ===")
    print(f"  Technique cards: {tech['count']}")
    print(f"  Cards with damage text: {tech['with_damage']}")
    print(f"  All damage amounts: {sorted(tech['all_amounts'])}")
    print(f"  Mean damage: {tech['mean']}")
    print(f"  Median damage: {tech['median']}")
    print(f"  Current value: 4  → DERIVED: {tech['median']} (median) / {tech['mean']} (mean)")

    # --- cost_reduction_superpower / cost_reduction_trait ---
    cr = compute_cost_reduction_fracs(df)
    print("\n=== cost_reduction_superpower / cost_reduction_trait ===")
    print(f"  Total player cards: {cr['total_player_cards']}")
    print(f"  Superpower count: {cr['superpower_count']}")
    print(f"  cost_reduction_superpower: {cr['cost_reduction_superpower']}  (current: 0.8)")
    print(f"  Cards with any trait: {cr['any_trait_count']}")
    print(f"  cost_reduction_any_trait: {cr['cost_reduction_any_trait']}  (current: 0.85)")
    print(f"  Top 10 traits: {cr['top_traits']}")

    # --- stun_base / confuse_base ---
    status = compute_status_market_rates(df)
    print("\n=== stun_base / confuse_base (market rate) ===")
    print(f"  STUN_VALUE (ctx): {status['STUN_VALUE']}")
    print(f"  CONFUSE_VALUE (ctx): {status['CONFUSE_VALUE']}")
    st = status["stun"]
    cf = status["confuse"]
    print(f"  Stun: {st['card_count']} cards, {st['count']} stuns, sum_ER={st['er_total']}")
    print(f"    market_rate_per_stun: {st['market_rate']}  → stun_base: {st['stun_base']}  (current: 0.8)")
    print(f"    Sample: {st['sample_cards']}")
    print(f"  Confuse: {cf['card_count']} cards, {cf['count']} confuses, sum_ER={cf['er_total']}")
    print(f"    market_rate_per_confuse: {cf['market_rate']}  → confuse_base: {cf['confuse_base']}  (current: 0.8)")
    print(f"    Sample: {cf['sample_cards']}")

    # --- SEARCH_MULTIPLIERS ---
    srch = compute_search_penalties()
    print("\n=== SEARCH_MULTIPLIERS (pool-size derivation) ===")
    print(f"  avg_deck_size: {srch['avg_deck_size']}")
    print(f"  avg_discard_mid: {srch['avg_discard_mid']}")
    print(f"  combined_pool: {srch['combined_pool']}")
    print(f"  deck_penalty DERIVED: {srch['deck_penalty_derived']}  (current: 0.90)")
    print(f"  Note: {srch['note']}")

    result = {
        "technique": tech,
        "cost_reduction": cr,
        "status_market": status,
        "search": srch,
    }

    out_path = DATA_DIR / "6b_values.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, default=str)
    print(f"\nSaved → {out_path}")


if __name__ == "__main__":
    main()

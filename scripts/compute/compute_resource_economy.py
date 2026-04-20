"""
Phase 9: Resource Economy Constants
====================================
Computes data-derived values for:
  - typed_resource: ER value of a typed (energy/mental/physical) resource icon vs. wild
  - resource_requirement_penalty: ER penalty for cards that carry a typed resource requirement

Methodology
-----------
1. Load all player cards from raw_cards.parquet
2. Count resource icons by type across the full player card pool
3. Identify cards with "Requirement ([type])" text — these need a matching resource to play
4. For each requirement type, compute P(hand of N cards contains ≥1 matching icon)
   using a pessimistic Bernoulli model (treat each hand card as independently drawn
   from the pool-wide icon distribution + wild icons count as any type).
5. resource_requirement_penalty = P(hand fails to meet req) × tempo_cost_per_miss
   where tempo_cost ≈ 0.75 ER (can't play card this turn ≈ ½-1 action lost).
6. typed_resource restriction_rate = (req_cards / total_player_cards) × P(wrong_type)
   then typed_resource = 1 - restriction_rate × P(hand_fails) ≈ 1 - ε

Outputs data/processed/resource_economy.json
"""

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

PLAYER_FACTIONS = {
    "hero", "aggression", "justice", "leadership", "protection", "pool", "basic"
}

# Hand size when paying for a card (conservative: 4 cards remaining after card drawn)
HAND_SIZE_AT_PAYMENT = 5
TEMPO_COST_PER_MISS = 0.75  # ER lost if you can't play a card this turn (≈ half an action)

# -----------------------------------------------------------------------------

def load_player_cards(root: Path) -> pd.DataFrame:
    parquet = root / "data" / "processed" / "raw_cards.parquet"
    df = pd.read_parquet(parquet)
    mask = df["faction_code"].isin(PLAYER_FACTIONS)
    return df[mask].copy()


def compute_icon_fractions(df: pd.DataFrame) -> dict:
    """Return fraction of player cards carrying each resource icon (≥1 of that type)."""
    n = len(df)
    fracs = {}
    for col in ["resource_wild", "resource_mental", "resource_physical", "resource_energy"]:
        has_icon = (df[col].fillna(0) > 0).sum()
        fracs[col.replace("resource_", "")] = has_icon / n
    return fracs


def find_requirement_cards(df: pd.DataFrame) -> pd.DataFrame:
    """Return player cards whose text contains 'Requirement' with a bracketed type."""
    pattern = re.compile(r"Requirement\s*\(([^)]+)\)", re.IGNORECASE)
    mask = df["text"].str.contains("equirement", case=False, na=False)
    req_df = df[mask].copy()

    parsed_reqs = []
    for _, row in req_df.iterrows():
        m = re.findall(r"\[(\w+)\]", str(row.get("text", "")))
        # Filter to known resource types in the requirement context
        types_needed = [t for t in m if t in ("energy", "mental", "physical", "wild")]
        if types_needed:
            parsed_reqs.append({
                "name": row["name"],
                "faction_code": row.get("faction_code", ""),
                "types": types_needed,
            })

    return pd.DataFrame(parsed_reqs) if parsed_reqs else pd.DataFrame(columns=["name", "faction_code", "types"])


def p_hand_satisfies_requirement(icon_fracs: dict, req_types: list, hand_size: int) -> float:
    """
    Probability that a hand of `hand_size` cards contains ≥1 card that can satisfy
    every resource type in req_types.  Wild counts as any typed.

    For simplicity we treat the requirement as:
      "need at least 1 resource of type T (or wild) for each unique type in req_types".
    Each hand card is independent (sampling with replacement approximation).
    """
    p_success = 1.0
    wild_frac = icon_fracs.get("wild", 0.0)
    for req_type in set(req_types):
        if req_type == "wild":
            # Any icon satisfies a wild requirement
            p_icon_satisfies = 1.0
        else:
            p_icon_satisfies = icon_fracs.get(req_type, 0.0) + wild_frac
        # P(at least 1 in hand_size) = 1 - (1 - p_icon_satisfies)^hand_size
        p_at_least_one = 1.0 - (1.0 - p_icon_satisfies) ** hand_size
        p_success *= p_at_least_one
    return p_success


def compute_typed_restriction_penalty(
    icon_fracs: dict,
    req_rate: float,          # fraction of player cards with a req
    avg_hand_size: int,
) -> float:
    """
    Expected ER lost per typed resource due to type restriction.

    Logic:
      P(any given card play needs a specific resource type) = req_rate
      P(your typed resource is the wrong type for that requirement) ≈ 2/3 (other 2 types wrong)
      P(hand still fails if this resource is wrong type) ≈ P(0 matching in remaining hand-1)

    typed_restriction_rate = req_rate × P(wrong_type) × P(remaining_hand_also_fails)
    typed_resource_value = 1 - typed_restriction_rate × penalty_if_fail
    """
    avg_type_frac = np.mean([
        icon_fracs["mental"],
        icon_fracs["physical"],
        icon_fracs["energy"],
    ])
    wild_frac = icon_fracs.get("wild", 0.0)
    p_can_satisfy = avg_type_frac + wild_frac  # P(any random card satisfies avg type req)

    p_wrong_type_for_req = 2 / 3  # if typed (not wild), prob it's wrong type for a specific req
    # P(remaining avg_hand_size-1 cards also can't satisfy)
    p_remaining_fail = (1.0 - p_can_satisfy) ** (avg_hand_size - 1)
    # typed_restriction_rate = P(card has req) × P(this resource is wrong) × P(rest also fail)
    restriction_rate = req_rate * p_wrong_type_for_req * p_remaining_fail
    # penalty in ER: restriction_rate × tempo_cost (but this is tiny, just for display)
    return round(restriction_rate * TEMPO_COST_PER_MISS, 4)


def main():
    print("=" * 60)
    print("Phase 9: Resource Economy Constants")
    print("=" * 60)

    df = load_player_cards(ROOT)
    n_total = len(df)
    print(f"\nPlayer cards loaded: {n_total}")

    # --- Icon distribution ---
    fracs = compute_icon_fractions(df)
    print("\nResource icon distribution (fraction of player cards with ≥1 icon):")
    for k, v in fracs.items():
        n_cards = (df[f"resource_{k}"].fillna(0) > 0).sum()
        print(f"  {k:12s}: {v:.4f}  ({n_cards}/{n_total} cards)")

    # --- Total icons ---
    total_wild = df["resource_wild"].fillna(0).sum()
    total_mental = df["resource_mental"].fillna(0).sum()
    total_physical = df["resource_physical"].fillna(0).sum()
    total_energy = df["resource_energy"].fillna(0).sum()
    total_all = total_wild + total_mental + total_physical + total_energy
    print(f"\nTotal resource icons: {total_all:.0f}")
    print(f"  wild={total_wild:.0f} ({total_wild/total_all*100:.1f}%)")
    print(f"  mental={total_mental:.0f} ({total_mental/total_all*100:.1f}%)")
    print(f"  physical={total_physical:.0f} ({total_physical/total_all*100:.1f}%)")
    print(f"  energy={total_energy:.0f} ({total_energy/total_all*100:.1f}%)")

    # --- Requirement cards ---
    req_df = find_requirement_cards(df)
    n_req = len(req_df)
    req_rate = n_req / n_total
    print(f"\nRequirement cards found: {n_req}/{n_total} = {req_rate:.4f} ({req_rate*100:.2f}%)")
    if not req_df.empty:
        for _, r in req_df.iterrows():
            print(f"  {r['name']} ({r['faction_code']}): needs {r['types']}")

    # --- Per-type failure rates ---
    print(f"\nP(hand of {HAND_SIZE_AT_PAYMENT} can't meet requirement) per type:")
    type_fail_rates = {}
    for req_type in ["energy", "mental", "physical"]:
        p_success = p_hand_satisfies_requirement(fracs, [req_type], HAND_SIZE_AT_PAYMENT)
        p_fail = 1.0 - p_success
        type_fail_rates[req_type] = p_fail
        print(f"  {req_type:12s}: p_fail = {p_fail:.4f}  ({p_fail*100:.2f}%)")
    avg_fail = np.mean(list(type_fail_rates.values()))
    print(f"  {'average':12s}: p_fail = {avg_fail:.4f}  ({avg_fail*100:.2f}%)")

    # --- resource_requirement_penalty ---
    resource_requirement_penalty = round(avg_fail * TEMPO_COST_PER_MISS, 3)
    print(f"\nresource_requirement_penalty = avg_fail × tempo_cost")
    print(f"  = {avg_fail:.4f} × {TEMPO_COST_PER_MISS} = {resource_requirement_penalty:.3f} ER")

    # --- typed_resource value ---
    restriction_penalty = compute_typed_restriction_penalty(
        fracs, req_rate, HAND_SIZE_AT_PAYMENT
    )
    typed_resource_value = round(1.0 - restriction_penalty, 3)
    print(f"\ntyped_resource restriction_penalty = {restriction_penalty:.4f}")
    print(f"typed_resource_value = 1 - {restriction_penalty:.4f} = {typed_resource_value:.3f}")

    # --- Build output JSON ---
    out = {
        "n_player_cards": n_total,
        "n_req_cards": n_req,
        "req_rate": round(req_rate, 5),
        "icon_fractions": {k: round(v, 4) for k, v in fracs.items()},
        "total_icons": {
            "wild": int(total_wild), "mental": int(total_mental),
            "physical": int(total_physical), "energy": int(total_energy),
            "all": int(total_all),
        },
        "hand_size_at_payment": HAND_SIZE_AT_PAYMENT,
        "tempo_cost_per_miss": TEMPO_COST_PER_MISS,
        "p_fail_by_type": {k: round(v, 5) for k, v in type_fail_rates.items()},
        "p_fail_average": round(avg_fail, 5),
        "typed_resource_value": typed_resource_value,
        "typed_resource_restriction_penalty": restriction_penalty,
        "resource_requirement_penalty": resource_requirement_penalty,
        "req_cards": req_df.to_dict(orient="records") if not req_df.empty else [],
    }

    out_path = ROOT / "data" / "processed" / "resource_economy.json"
    out_path.write_text(json.dumps(out, indent=2))
    print(f"\nSaved → {out_path}")
    print("\n=== DERIVED VALUES FOR mechanic_values.py ===")
    print(f"  typed_resource              = {typed_resource_value}   (was 0.95)")
    print(f"  resource_requirement_penalty = {resource_requirement_penalty}  (was 0.15)")


if __name__ == "__main__":
    main()

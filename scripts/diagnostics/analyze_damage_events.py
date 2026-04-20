#!/usr/bin/env python
"""
Comprehensive Damage Event Analysis for Marvel Champions
========================================================
Analyzes ALL events that deal damage to determine the true ER value of 1 damage.
Uses the Effective Resources (ER) model: ER = printed_cost + 1 (the card itself).
"""

import sys
import os
import re
import statistics
from collections import defaultdict
from pathlib import Path

import pandas as pd

from mcda.analytics.core.mechanic_values import (
    ER_BASELINES, DRAW_VALUE_UI, CARD_EFFECTS, TREACHERY_COSTS,
    MINION_SPAWN_COSTS, READY_VALUE,
    STUN_VALUE, CONFUSE_VALUE, TOUGH_VALUE,
)

# Ensure UTF-8 output on Windows
sys.stdout.reconfigure(encoding='utf-8')

# ─── Configuration ───────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_PATH = PROJECT_ROOT / "data" / "processed" / "raw_cards.parquet"

# Secondary effect deduction values sourced from mechanic_values.py (single source of truth)
SECONDARY_VALUES = {
    "draw_1": DRAW_VALUE_UI,                              # 1.277 (DATA: weighted mean)
    "threat_1": ER_BASELINES["threat_er"],                # 0.879 (DATA: weighted mean)
    "stun": STUN_VALUE,                                   # avg-villain contextual value
    "confuse": CONFUSE_VALUE,                             # avg-villain contextual value
    "tough": TOUGH_VALUE,                                 # avg-villain contextual value
    "heal_1": ER_BASELINES["heal_er"],                    # 1.148 (DATA: weighted mean)
    "search": CARD_EFFECTS["search_deck"]["value"],       # 2.0
    "ready": READY_VALUE,                                 # ~1.320 (DERIVED)
    "treachery_reveal": -TREACHERY_COSTS["average_treachery"]["base_cost_er"],
    "minion_spawn": -MINION_SPAWN_COSTS["encounter_minion"]["clearance_cost_er"],
}


# ─── Step 1: Load and filter damage events ───────────────────────────────────
def load_damage_events(path):
    """Load parquet and filter to events that deal damage."""
    df = pd.read_parquet(path)
    events = df[df["type_code"] == "event"].copy()
    # Filter: text contains "deal" and "damage" (case insensitive)
    damage_mask = events["text"].str.contains(r"deal.*damage", case=False, na=False, regex=True)
    damage_events = events[damage_mask].copy()
    # Deduplicate by name (keep first printing)
    before = len(damage_events)
    damage_events = damage_events.drop_duplicates(subset="name", keep="first")
    after = len(damage_events)
    if before != after:
        print(f"  (Removed {before - after} duplicate printings, keeping {after} unique cards)")
    damage_events["cost"] = damage_events["cost"].fillna(0).astype(int)
    damage_events["text"] = damage_events["text"].fillna("").astype(str)
    damage_events["traits"] = damage_events["traits"].fillna("").astype(str)
    return damage_events


# ─── Step 2: Extract damage data ────────────────────────────────────────────
def extract_damage_amounts(text):
    """Extract all numeric damage amounts from 'deal N damage' patterns.

    For cards with choose-one options (bullets), take the MAX damage option.
    For cards with multiple sequential damage instances (no choose), sum them all.
    """
    text_lower = text.lower()

    # Check if card has "Choose:" with bullet alternatives
    has_choices = bool(re.search(r"choose:|choose one:|either", text_lower))

    if has_choices:
        # For choice cards, find all damage amounts and take the max
        numeric_matches = re.findall(r"deal\s+(\d+)\s+damage", text, re.IGNORECASE)
        if numeric_matches:
            return [max(int(m) for m in numeric_matches)]
        # Also check "deals N damage"
        additional = re.findall(r"deals\s+(\d+)\s+(?:additional\s+)?damage", text, re.IGNORECASE)
        if additional:
            return [max(int(a) for a in additional)]
        return []

    # Non-choice cards: sum all damage instances
    numeric_matches = re.findall(r"deal\s+(\d+)\s+damage", text, re.IGNORECASE)
    amounts = [int(m) for m in numeric_matches]

    # Also check for "deals N additional damage" or "deals N damage"
    additional = re.findall(r"deals\s+(\d+)\s+(?:additional\s+)?damage", text, re.IGNORECASE)
    for a in additional:
        if int(a) not in amounts:
            amounts.append(int(a))

    return amounts


def determine_primary_target(text):
    """Determine the primary target of the damage."""
    text_lower = text.lower()

    # Check specific targets in order of specificity
    if re.search(r"deal.*damage.*each\s+enemy", text_lower) or \
       re.search(r"deal.*damage.*all\s+enemies", text_lower) or \
       re.search(r"each\s+enemy.*deal.*damage", text_lower):
        return "each_enemy"

    if re.search(r"deal.*damage.*(?:villain|minion)", text_lower) and \
       re.search(r"deal.*damage.*minion.*(?:villain|and)", text_lower):
        return "multiple"

    # "among enemies" = distributed AOE
    if "among enemies" in text_lower:
        return "each_enemy"

    if re.search(r"the\s+villain", text_lower) and not re.search(r"an?\s+enemy", text_lower):
        # Check if it specifically says "the villain"
        return "villain"

    if re.search(r"each\s+minion", text_lower) and not re.search(r"an?\s+enemy", text_lower):
        return "each_enemy"

    if re.search(r"an?\s+enemy", text_lower):
        return "enemy"

    if re.search(r"the\s+villain", text_lower):
        return "villain"

    if re.search(r"that\s+enemy", text_lower):
        return "enemy"

    if re.search(r"a\s+minion", text_lower):
        return "minion"

    return "unknown"


def detect_keywords(text):
    """Detect piercing, overkill, AOE."""
    text_lower = text.lower()
    piercing = "piercing" in text_lower
    overkill = "overkill" in text_lower
    aoe = bool(re.search(r"each\s+enemy|all\s+enemies|each\s+minion|among\s+enemies", text_lower))
    return piercing, overkill, aoe


def is_conditional_damage(text):
    """Check if damage is conditional ('if X, deal Y' or variable damage)."""
    text_lower = text.lower()
    # Check for variable damage
    if re.search(r"deal\s+X\s+damage", text, re.IGNORECASE):
        return True
    # Check for ATK/THW/DEF-based damage
    if re.search(r"equal\s+to\s+(?:your\s+)?(?:hero\'s\s+)?(?:ATK|THW|DEF)", text, re.IGNORECASE):
        return True
    # Check for "if ... deal ... damage"
    if re.search(r"if\s+.*deal\s+\d+\s+damage", text_lower):
        return True
    # Check for conditional trigger
    if re.search(r"(?:after|when|while).*deal\s+\d+\s+damage", text_lower):
        return True
    # Check for "where X is"
    if "where x is" in text_lower or "where x equals" in text_lower:
        return True
    return False


# ─── Step 3: Detect secondary effects ────────────────────────────────────────
def detect_secondary_effects(text):
    """Detect all secondary effects beyond damage."""
    text_lower = text.lower()
    effects = {}

    # Draw
    draw_match = re.findall(r"draw\s+(\d+)\s+card", text_lower)
    if draw_match:
        total_draw = sum(int(d) for d in draw_match)
        effects["draw"] = total_draw

    # Threat removal
    threat_match = re.findall(r"remove\s+(\d+)\s+threat", text_lower)
    if threat_match:
        total_threat = sum(int(t) for t in threat_match)
        effects["threat"] = total_threat

    # Stun
    if re.search(r"\bstun\b", text_lower):
        effects["stun"] = 1

    # Confuse
    if re.search(r"\bconfuse\b", text_lower):
        effects["confuse"] = 1

    # Tough
    if re.search(r"\btough\b", text_lower):
        effects["tough"] = 1

    # Heal (heal N damage)
    heal_match = re.findall(r"heal\s+(\d+)\s+damage", text_lower)
    if heal_match:
        total_heal = sum(int(h) for h in heal_match)
        effects["heal"] = total_heal
    # Also check "heal N hit point"
    heal_match2 = re.findall(r"heal\s+(\d+)\s+(?:hit\s+point?)", text_lower)
    if heal_match2 and "heal" not in effects:
        effects["heal"] = sum(int(h) for h in heal_match2)

    # Search
    if "search" in text_lower:
        effects["search"] = 1

    # Ready
    if "ready" in text_lower:
        effects["ready"] = 1

    # Minion spawn (penalty)
    if re.search(r"(?:put|place).*minion.*(?:into\s+play|in\s+play)", text_lower):
        effects["minion_spawn"] = 1
    elif re.search(r"minion.*into\s+play", text_lower):
        effects["minion_spawn"] = 1

    # Treachery reveal
    if "treachery" in text_lower and "reveal" in text_lower:
        effects["treachery_reveal"] = 1

    # Encounter mill (discard from encounter deck)
    if re.search(r"discard.*(?:encounter|top\s+card\s+of\s+(?:the\s+)?encounter)", text_lower):
        effects["encounter_mill"] = 1
    elif re.search(r"(?:top\s+card\s+of\s+(?:the\s+)?encounter\s+deck)", text_lower):
        effects["encounter_mill"] = 1

    # Conditional trigger
    has_conditional = bool(re.search(
        r"\bif\b.*(?:deal|damage|attack)|"
        r"\bafter\b.*(?:deal|damage|attack)|"
        r"\bwhen\b.*(?:deal|damage|attack)|"
        r"\bwhile\b.*(?:deal|damage|attack)",
        text_lower
    ))
    if has_conditional:
        effects["conditional"] = 1

    # Trait restriction ([[TRAIT]])
    trait_matches = re.findall(r"\[\[([^\]]+)\]\]", text)
    trait_restrictions = []
    for t in trait_matches:
        t_upper = t.upper()
        # Filter to actual game traits (not generic words)
        if t_upper in {"AERIAL", "GATOR", "PATROL", "SIZE", "HERO", "ALLY",
                        "AVENGER", "GUARDIAN", "X-MEN", "X-FORCE", "DEFENDERS",
                        "WEB-WARRIOR", "SPIDER-PERSON", "CHAMPION", "MYSTIC",
                        "RANGE", "SUPERPOWER", "TACTIC", "ATTACK", "THWART",
                        "DEFENSE", "SPELL", "TECH", "AERONAUT", "SCIENCE",
                        "MILITARY", "HONOR", "JUSTICE", "AGGRESSION",
                        "PROTECTION", "LEADERSHIP", "BASIC", "WARRIOR",
                        "DRONE", "S.H.I.E.L.D.", "INTERVENES", "MERCENARY",
                        "TRAVERSE", "MUTANT"}:
            trait_restrictions.append(t)
    if trait_restrictions:
        effects["trait_restriction"] = trait_restrictions

    # Cost reduction (aspect-specific resource requirements)
    cost_reduction = False
    if re.search(r"(?:reduce|reduces?)\s+(?:the\s+)?cost", text_lower):
        cost_reduction = True
    if re.search(r"you\s+can\s+only\s+spend\s+\[", text_lower):
        cost_reduction = True
    if re.search(r"requirement\s*\(", text_lower) and re.search(r"\[", text):
        cost_reduction = True
    if re.search(r"if.*(?:reduce|reduced).*cost", text_lower):
        cost_reduction = True
    if cost_reduction:
        effects["cost_reduction"] = 1

    # Choices ("choose one", "choose a", "either")
    if re.search(r"choose\s+(?:one|1|a|an)", text_lower) or "either" in text_lower:
        effects["choices"] = 1

    return effects


# ─── Step 4 & 5: Compute raw and adjusted ER/damage ─────────────────────────
def compute_secondary_value(effects):
    """Compute the total ER deduction for secondary effects."""
    total = 0.0
    effect_labels = []

    if "draw" in effects:
        val = effects["draw"] * SECONDARY_VALUES["draw_1"]
        total += val
        effect_labels.append(f"draw_{effects['draw']}")

    if "threat" in effects:
        val = effects["threat"] * SECONDARY_VALUES["threat_1"]
        total += val
        effect_labels.append(f"threat_{effects['threat']}")

    if "stun" in effects:
        total += SECONDARY_VALUES["stun"]
        effect_labels.append("stun")

    if "confuse" in effects:
        total += SECONDARY_VALUES["confuse"]
        effect_labels.append("confuse")

    if "tough" in effects:
        total += SECONDARY_VALUES["tough"]
        effect_labels.append("tough")

    if "heal" in effects:
        val = effects["heal"] * SECONDARY_VALUES["heal_1"]
        total += val
        effect_labels.append(f"heal_{effects['heal']}")

    if "search" in effects:
        total += SECONDARY_VALUES["search"]
        effect_labels.append("search")

    if "ready" in effects:
        total += SECONDARY_VALUES["ready"]
        effect_labels.append("ready")

    if "treachery_reveal" in effects:
        # This is a penalty: subtracting negative = adding value
        total -= SECONDARY_VALUES["treachery_reveal"]  # subtract negative = add positive
        effect_labels.append("treachery_reveal")

    if "minion_spawn" in effects:
        total -= SECONDARY_VALUES["minion_spawn"]  # subtract negative = add positive
        effect_labels.append("minion_spawn_penalty")

    if "encounter_mill" in effects:
        effect_labels.append("encounter_mill")

    if "conditional" in effects:
        effect_labels.append("conditional")

    if "trait_restriction" in effects:
        effect_labels.append(f"trait_req")

    if "cost_reduction" in effects:
        effect_labels.append("cost_reduction")

    if "choices" in effects:
        effect_labels.append("choices")

    return total, effect_labels


def classify_card(effect_labels):
    """Classify card into pure/minor/major secondary."""
    # Filter out non-value-adding labels
    value_labels = [l for l in effect_labels
                    if l not in ("conditional", "trait_req", "cost_reduction", "choices",
                                "encounter_mill")]
    if len(value_labels) == 0:
        return "pure"
    elif len(value_labels) == 1 and value_labels[0] in ("stun", "confuse", "tough", "draw_1"):
        return "minor"
    else:
        return "major"


# ─── Main Analysis ───────────────────────────────────────────────────────────
def main():
    print("=" * 120)
    print("COMPREHENSIVE DAMAGE EVENT ANALYSIS - Marvel Champions")
    print("=" * 120)

    # Load data
    print(f"\nLoading data from: {DATA_PATH}")
    df = load_damage_events(DATA_PATH)
    print(f"Found {len(df)} damage events\n")

    # Process each card
    results = []
    skipped_variable = []

    for _, row in df.iterrows():
        name = row["name"]
        code = row["code"]
        cost = int(row["cost"])
        text = str(row["text"])
        traits = str(row["traits"])
        er = cost + 1

        # Extract damage amounts
        damage_amounts = extract_damage_amounts(text)
        total_damage = sum(damage_amounts) if damage_amounts else 0

        # Determine if this is a variable-damage card
        is_variable = is_conditional_damage(text)

        # Special case: cards that "deal 0 damage" are charge/building mechanics
        # (e.g. Royal Flush: "Deal 0 damage to an enemy" x3)
        if total_damage == 0 and not is_variable:
            if re.search(r"deal\s+0\s+damage", text, re.IGNORECASE):
                is_variable = True  # treat as variable since it's a charge mechanic

        if total_damage == 0:
            # Variable damage card (X-based, ATK-based, etc.)
            skipped_variable.append({
                "name": name, "code": code, "cost": cost, "er": er,
                "text_snippet": text[:150], "is_variable": is_variable
            })
            # Still try to classify and note it
            target = determine_primary_target(text)
            piercing, overkill, aoe = detect_keywords(text)
            effects = detect_secondary_effects(text)
            sec_val, sec_labels = compute_secondary_value(effects)
            classification = classify_card(sec_labels)
            results.append({
                "name": name, "code": code, "cost": cost, "er": er,
                "total_damage": 0, "raw_er_per_dmg": None,
                "target": target, "piercing": piercing, "overkill": overkill,
                "aoe": aoe, "conditional": True,
                "secondary_effects": ", ".join(sec_labels) if sec_labels else "none",
                "secondary_value": sec_val,
                "adjusted_er_per_dmg": None,
                "classification": classification,
                "variable": True,
            })
            continue

        # Fixed damage card
        target = determine_primary_target(text)
        piercing, overkill, aoe = detect_keywords(text)
        effects = detect_secondary_effects(text)
        sec_val, sec_labels = compute_secondary_value(effects)
        classification = classify_card(sec_labels)

        raw_er_per_dmg = er / total_damage if total_damage > 0 else None

        # Adjusted ER
        adjusted_er = er - sec_val
        if adjusted_er < 0:
            adjusted_er_per_dmg = None  # damage portion unclear
        else:
            adjusted_er_per_dmg = adjusted_er / total_damage

        results.append({
            "name": name, "code": code, "cost": cost, "er": er,
            "total_damage": total_damage, "raw_er_per_dmg": raw_er_per_dmg,
            "target": target, "piercing": piercing, "overkill": overkill,
            "aoe": aoe, "conditional": is_variable,
            "secondary_effects": ", ".join(sec_labels) if sec_labels else "none",
            "secondary_value": sec_val,
            "adjusted_er_per_dmg": adjusted_er_per_dmg,
            "classification": classification,
            "variable": False,
        })

    # ─── Output: Full Table ──────────────────────────────────────────────────
    print("=" * 120)
    print("FULL TABLE: ALL DAMAGE EVENTS")
    print("=" * 120)

    header = (
        f"{'Name':<35} {'Cost':>4} {'ER':>4} {'Dmg':>4} "
        f"{'RawER/D':>8} {'AdjER/D':>8} {'Target':<12} "
        f"{'P':>1} {'O':>1} {'A':>1} {'Cnd':>3} "
        f"{'Secondary Effects':<40} {'Class':<7}"
    )
    print(header)
    print("-" * len(header))

    # Sort by classification then raw ER/damage
    results_sorted = sorted(results, key=lambda r: (
        0 if r["classification"] == "pure" else 1 if r["classification"] == "minor" else 2,
        r["raw_er_per_dmg"] if r["raw_er_per_dmg"] is not None else 999,
    ))

    fixed_count = 0
    variable_count = 0
    for r in results_sorted:
        raw_str = f"{r['raw_er_per_dmg']:.3f}" if r["raw_er_per_dmg"] is not None else "  VAR "
        adj_str = f"{r['adjusted_er_per_dmg']:.3f}" if r["adjusted_er_per_dmg"] is not None else "  N/A "
        dmg_str = str(r["total_damage"]) if r["total_damage"] > 0 else " VAR"
        p = "Y" if r["piercing"] else "-"
        o = "Y" if r["overkill"] else "-"
        a = "Y" if r["aoe"] else "-"
        cnd = "Y" if r["conditional"] else "-"

        print(
            f"{r['name']:<35} {r['cost']:>4} {r['er']:>4} {dmg_str:>4} "
            f"{raw_str:>8} {adj_str:>8} {r['target']:<12} "
            f"{p:>1} {o:>1} {a:>1} {cnd:>3} "
            f"{r['secondary_effects']:<40} {r['classification']:<7}"
        )
        if r["variable"]:
            variable_count += 1
        else:
            fixed_count += 1

    print(f"\nTotal: {len(results)} cards ({fixed_count} fixed damage, {variable_count} variable damage)")

    # ─── Summary Statistics ───────────────────────────────────────────────────
    print("\n" + "=" * 120)
    print("SUMMARY STATISTICS")
    print("=" * 120)

    def print_stats(label, cards, field_raw="raw_er_per_dmg", field_adj="adjusted_er_per_dmg"):
        raw_vals = [c[field_raw] for c in cards if c[field_raw] is not None and not c["variable"]]
        adj_vals = [c[field_adj] for c in cards if c[field_adj] is not None and not c["variable"]]

        if not raw_vals:
            print(f"\n--- {label} ---")
            print(f"  Count: {len(cards)} (no fixed-damage cards for stats)")
            return

        # Weighted average (weight by total_damage)
        weighted_raw_num = sum(c[field_raw] * c["total_damage"] for c in cards
                               if c[field_raw] is not None and not c["variable"])
        weighted_raw_den = sum(c["total_damage"] for c in cards
                               if c[field_raw] is not None and not c["variable"])
        weighted_raw = weighted_raw_num / weighted_raw_den if weighted_raw_den else 0

        print(f"\n--- {label} ---")
        print(f"  Count: {len(cards)} ({len(raw_vals)} with fixed damage)")
        print(f"  Raw ER/dmg:")
        print(f"    Weighted avg (by damage): {weighted_raw:.4f}")
        print(f"    Mean:   {statistics.mean(raw_vals):.4f}")
        print(f"    Median: {statistics.median(raw_vals):.4f}")
        if len(raw_vals) > 1:
            print(f"    Stdev:  {statistics.stdev(raw_vals):.4f}")
        print(f"    Min:    {min(raw_vals):.4f}")
        print(f"    Max:    {max(raw_vals):.4f}")

        if adj_vals:
            weighted_adj_num = sum(c[field_adj] * c["total_damage"] for c in cards
                                   if c[field_adj] is not None and not c["variable"])
            weighted_adj_den = sum(c["total_damage"] for c in cards
                                   if c[field_adj] is not None and not c["variable"])
            weighted_adj = weighted_adj_num / weighted_adj_den if weighted_adj_den else 0

            print(f"  Adjusted ER/dmg:")
            print(f"    Weighted avg (by damage): {weighted_adj:.4f}")
            print(f"    Mean:   {statistics.mean(adj_vals):.4f}")
            print(f"    Median: {statistics.median(adj_vals):.4f}")
            if len(adj_vals) > 1:
                print(f"    Stdev:  {statistics.stdev(adj_vals):.4f}")
            print(f"    Min:    {min(adj_vals):.4f}")
            print(f"    Max:    {max(adj_vals):.4f}")

    # 1. Pure damage (no secondary effects, no conditions)
    pure = [c for c in results if c["classification"] == "pure"
            and not c["conditional"] and c["secondary_effects"] == "none"]
    print_stats("1. PURE DAMAGE (no secondary, no conditions)", pure)

    # Pure including conditional
    pure_all = [c for c in results if c["classification"] == "pure"
                and c["secondary_effects"] == "none"]
    print_stats("1b. PURE DAMAGE (no secondary, incl. conditions)", pure_all)

    # 2. Damage + minor secondary
    minor = [c for c in results if c["classification"] == "minor"]
    print_stats("2. DAMAGE + MINOR SECONDARY (stun/confuse/tough/draw_1)", minor)

    # 3. Damage + major secondary
    major = [c for c in results if c["classification"] == "major"]
    print_stats("3. DAMAGE + MAJOR SECONDARY (multiple effects, search, ready)", major)

    # 4. All cards raw
    all_fixed = [c for c in results if not c["variable"]]
    print_stats("4. ALL CARDS RAW", all_fixed)

    # 5. All cards adjusted
    print_stats("5. ALL CARDS ADJUSTED", all_fixed)

    # ─── Histogram ────────────────────────────────────────────────────────────
    print("\n" + "=" * 120)
    print("HISTOGRAM: Raw ER/Damage Distribution (fixed-damage cards)")
    print("=" * 120)

    raw_all = [c["raw_er_per_dmg"] for c in results
               if c["raw_er_per_dmg"] is not None and not c["variable"]]

    buckets = [
        ("<0.40", lambda v: v < 0.40),
        ("0.40-0.50", lambda v: 0.40 <= v < 0.50),
        ("0.50-0.60", lambda v: 0.50 <= v < 0.60),
        ("0.60-0.70", lambda v: 0.60 <= v < 0.70),
        ("0.70-0.80", lambda v: 0.70 <= v < 0.80),
        ("0.80-1.00", lambda v: 0.80 <= v < 1.00),
        ("1.00-1.50", lambda v: 1.00 <= v < 1.50),
        (">1.50", lambda v: v >= 1.50),
    ]

    max_count = 0
    for label, cond in buckets:
        count = sum(1 for v in raw_all if cond(v))
        if count > max_count:
            max_count = count

    for label, cond in buckets:
        count = sum(1 for v in raw_all if cond(v))
        bar_len = int(count / max(max_count, 1) * 50) if max_count > 0 else 0
        bar = "#" * bar_len
        print(f"  {label:>10} | {bar:<50} {count:>4}")

    # ─── Histogram: Adjusted ER/Damage ────────────────────────────────────────
    print("\n" + "=" * 120)
    print("HISTOGRAM: Adjusted ER/Damage Distribution (fixed-damage cards)")
    print("=" * 120)

    adj_all = [c["adjusted_er_per_dmg"] for c in results
               if c["adjusted_er_per_dmg"] is not None and not c["variable"]]

    max_count_adj = 0
    for label, cond in buckets:
        count = sum(1 for v in adj_all if cond(v))
        if count > max_count_adj:
            max_count_adj = count

    for label, cond in buckets:
        count = sum(1 for v in adj_all if cond(v))
        bar_len = int(count / max(max_count_adj, 1) * 50) if max_count_adj > 0 else 0
        bar = "#" * bar_len
        print(f"  {label:>10} | {bar:<50} {count:>4}")

    # ─── Variable damage cards table ──────────────────────────────────────────
    print("\n" + "=" * 120)
    print("VARIABLE DAMAGE CARDS (X-based, ATK-based, etc.)")
    print("=" * 120)
    print(f"{'Name':<35} {'Cost':>4} {'ER':>4} {'Target':<12} {'Secondary Effects':<40} Text Snippet")
    print("-" * 150)
    for c in results:
        if c["variable"]:
            snippet = c.get("text_snippet", "")
            if not snippet:
                # Find from skipped_variable
                for sv in skipped_variable:
                    if sv["code"] == c["code"]:
                        snippet = sv["text_snippet"]
                        break
            print(
                f"{c['name']:<35} {c['cost']:>4} {c['er']:>4} {c['target']:<12} "
                f"{c['secondary_effects']:<40} {snippet[:80]}"
            )

    # ─── Key Insights ─────────────────────────────────────────────────────────
    print("\n" + "=" * 120)
    print("KEY INSIGHTS")
    print("=" * 120)

    if pure:
        pure_raw = [c["raw_er_per_dmg"] for c in pure if c["raw_er_per_dmg"] is not None]
        if pure_raw:
            print(f"\n  From {len(pure_raw)} pure damage cards:")
            print(f"    Mean raw ER/damage: {statistics.mean(pure_raw):.4f}")
            print(f"    Median raw ER/damage: {statistics.median(pure_raw):.4f}")
            print(f"    => Implied value of 1 damage = {statistics.median(pure_raw):.3f} ER")
            print(f"    => Implied value of 3.29 damage (avg villain attack) = "
                  f"{3.29 * statistics.median(pure_raw):.3f} ER")

    if pure_all:
        pure_all_raw = [c["raw_er_per_dmg"] for c in pure_all if c["raw_er_per_dmg"] is not None]
        if pure_all_raw:
            print(f"\n  From {len(pure_all_raw)} pure damage cards (incl. conditional):")
            print(f"    Mean raw ER/damage: {statistics.mean(pure_all_raw):.4f}")
            print(f"    Median raw ER/damage: {statistics.median(pure_all_raw):.4f}")

    if all_fixed:
        all_raw = [c["raw_er_per_dmg"] for c in all_fixed if c["raw_er_per_dmg"] is not None]
        all_adj = [c["adjusted_er_per_dmg"] for c in all_fixed if c["adjusted_er_per_dmg"] is not None]
        if all_raw:
            print(f"\n  From ALL {len(all_raw)} fixed-damage cards:")
            print(f"    Mean raw ER/damage: {statistics.mean(all_raw):.4f}")
            print(f"    Median raw ER/damage: {statistics.median(all_raw):.4f}")
        if all_adj:
            print(f"\n  From ALL {len(all_adj)} fixed-damage cards (adjusted):")
            print(f"    Mean adjusted ER/damage: {statistics.mean(all_adj):.4f}")
            print(f"    Median adjusted ER/damage: {statistics.median(all_adj):.4f}")
            print(f"    => Best estimate value of 1 damage = {statistics.median(all_adj):.3f} ER")
            print(f"    => Value of blocking 1 villain attack (3.29 dmg) = "
                  f"{3.29 * statistics.median(all_adj):.3f} ER")

    # ─── Top 20 most efficient (raw) ──────────────────────────────────────────
    print("\n" + "=" * 120)
    print("TOP 20 MOST EFFICIENT RAW ER/DAMAGE (fixed damage, excluding conditional)")
    print("=" * 120)
    non_cond_fixed = [c for c in results
                      if not c["variable"] and c["raw_er_per_dmg"] is not None and not c["conditional"]]
    non_cond_fixed.sort(key=lambda c: c["raw_er_per_dmg"])
    for i, c in enumerate(non_cond_fixed[:20], 1):
        print(f"  {i:>2}. {c['name']:<35} ER={c['er']}, Dmg={c['total_damage']}, "
              f"RawER/D={c['raw_er_per_dmg']:.3f}, "
              f"Secondary: {c['secondary_effects']}")

    # ─── Top 20 most efficient (adjusted) ─────────────────────────────────────
    print("\n" + "=" * 120)
    print("TOP 20 MOST EFFICIENT ADJUSTED ER/DAMAGE (fixed damage)")
    print("=" * 120)
    adj_fixed = [c for c in results if not c["variable"] and c["adjusted_er_per_dmg"] is not None]
    adj_fixed.sort(key=lambda c: c["adjusted_er_per_dmg"])
    for i, c in enumerate(adj_fixed[:20], 1):
        print(f"  {i:>2}. {c['name']:<35} ER={c['er']}, Dmg={c['total_damage']}, "
              f"AdjER/D={c['adjusted_er_per_dmg']:.3f}, "
              f"Secondary: {c['secondary_effects']}")

    print("\n" + "=" * 120)
    print("ANALYSIS COMPLETE")
    print("=" * 120)


if __name__ == "__main__":
    main()

#!/usr/bin/env python
"""
Comprehensive Threat Event Analysis for Marvel Champions
=========================================================
Analyzes ALL events that remove threat to determine the true ER value of 1 threat removal.
Uses the Effective Resources (ER) model: ER = printed_cost + 1 (the card itself).

Processes 100+ threat events with:
- Threat amount extraction (multi-instance, variable, conditional)
- Secondary effect detection and ER deduction
- Raw and adjusted ER/threat computation
- Classification into pure/minor/major categories
- Histogram, top-N rankings, and key insights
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
    "damage_1": ER_BASELINES["damage_er"],                # 0.766 (DATA: weighted mean)
    "draw_1": DRAW_VALUE_UI,                              # 1.277 (DATA: weighted mean)
    "stun": STUN_VALUE,                                   # avg-villain contextual value
    "confuse": CONFUSE_VALUE,                             # avg-villain contextual value
    "tough": TOUGH_VALUE,                                 # avg-villain contextual value
    "heal_1": ER_BASELINES["heal_er"],                    # 1.148 (DATA: weighted mean)
    "search": CARD_EFFECTS["search_deck"]["value"],       # 2.0
    "ready": READY_VALUE,                                 # ~1.320 (DERIVED)
    "treachery_reveal": -TREACHERY_COSTS["average_treachery"]["base_cost_er"],
    "minion_spawn": -MINION_SPAWN_COSTS["encounter_minion"]["clearance_cost_er"],
}


# ─── Step 1: Load and filter threat events ───────────────────────────────────
def load_threat_events(path):
    """Load parquet and filter to events that remove threat."""
    df = pd.read_parquet(path)
    events = df[df["type_code"] == "event"].copy()
    # Filter: text contains "remove" and "threat" (case insensitive)
    threat_mask = events["text"].str.contains(r"remove.*threat", case=False, na=False, regex=True)
    threat_events = events[threat_mask].copy()
    # Deduplicate by name (keep first printing)
    before = len(threat_events)
    threat_events = threat_events.drop_duplicates(subset="name", keep="first")
    after = len(threat_events)
    if before != after:
        print(f"  (Removed {before - after} duplicate printings, keeping {after} unique cards)")
    threat_events["cost"] = threat_events["cost"].fillna(0).astype(int)
    threat_events["text"] = threat_events["text"].fillna("").astype(str)
    threat_events["traits"] = threat_events["traits"].fillna("").astype(str)
    return threat_events


# ─── Step 2: Extract threat data ─────────────────────────────────────────────
def extract_threat_amounts(text):
    """Extract all numeric threat amounts from 'remove N threat' patterns.

    Handles:
    - "remove 3 threat"
    - "remove 3[some_tag] threat"
    - "remove a total of 3 threat"
    - "remove 3 threat ... remove 2 additional threat"
    - "remove up to 5 threat" (use the max stated)
    - "remove 3 threat from a scheme ... remove 3 threat from another scheme"

    Returns (amounts_list, is_conditional, is_variable).
    """
    text_lower = text.lower()
    is_variable = False
    is_conditional = False

    # Check for variable (X-based, stat-based) threat removal
    if re.search(r"remove\s+X\s+threat", text, re.IGNORECASE):
        is_variable = True
    if re.search(r"remove\s+threat.*equal\s+to", text_lower):
        is_variable = True
    if re.search(r"remove\s+an?\s+equal\s+amount", text_lower):
        is_variable = True
    # "remove a total of up to N threat" -- this is fixed max, NOT variable
    # (player distributes up to N across schemes, but the cap is known)
    if re.search(r"remove\s+a\s+total\s+of\s+up\s+to\s+\d+", text_lower):
        is_variable = False  # override: treat as fixed
    if re.search(r"take\s+any\s+amount", text_lower):
        is_variable = True

    # "for each" scaling makes threat variable
    if re.search(r"remove.*threat.*for\s+each", text_lower):
        is_variable = True
    if re.search(r"for\s+each.*threat", text_lower):
        is_variable = True
    # "additional threat ... for each" pattern (Bird's-Eye View, Gutsy Move, etc.)
    if re.search(r"remove\s+\d+\s+additional\s+threat.*for\s+each", text_lower):
        is_variable = True
    # "1 threat from each scheme for each [icon]" pattern (Pool Inspection)
    if re.search(r"threat\s+from\s+each\s+scheme\s+for\s+each", text_lower):
        is_variable = True
    # discard cards from deck to determine VARIABLE threat amount
    # e.g. Cosmic Awareness: "discard up to 4 cards...remove 1 additional threat for each"
    # e.g. Zone of Silence: "discard up to 4 cards...remove 1 threat for each card discarded"
    # But NOT: "discard cards until you find X...remove 3 threat" (fixed amount, deck is a condition)
    if re.search(r"discard.*(?:from|top\s+of).*deck.*remove.*threat.*for\s+each", text_lower):
        is_variable = True
    if re.search(r"discard.*(?:from|top\s+of).*deck.*\n.*remove\s+\d+\s+threat.*for\s+each", text_lower):
        is_variable = True
    if re.search(r"remove\s+\d+\s+threat.*discard.*(?:from|top\s+of).*deck.*for\s+each", text_lower):
        is_variable = True
    # "for each counter" scaling
    if re.search(r"for\s+each\s+\w+\s+counter", text_lower):
        is_variable = True
    # "1 threat from a scheme for each card discarded" (Legal Practice)
    if re.search(r"remove\s+\d+\s+threat\s+from.*for\s+each\s+card", text_lower):
        is_variable = True
    # "Choose X schemes" or similar variable targeting (Everywhere All at Once)
    if re.search(r"choose\s+X\s+schemes?", text_lower):
        is_variable = True
    # "threat from each chosen scheme" with variable scheme count
    if re.search(r"from\s+each\s+chosen\s+scheme", text_lower):
        is_variable = True

    # Check for conditional triggers
    if re.search(r"if\s+.*remove\s+\d+\s+threat", text_lower):
        is_conditional = True
    if re.search(r"after\s+you.*remove.*threat", text_lower):
        is_conditional = True
    if re.search(r"<b>.*response.*</b>", text_lower):
        is_conditional = True
    if re.search(r"<b>.*interrupt.*</b>", text_lower):
        is_conditional = True
    if re.search(r"when\s+the\s+villain\s+schemes", text_lower):
        is_conditional = True

    # Extract numeric threat amounts
    # Pattern: "remove N[optional_tag] threat" or "remove a total of up to N threat"
    amounts = []

    # Standard: "remove 3 threat", "remove 3[something] threat"
    matches = re.findall(
        r"remove\s+(?:a\s+total\s+of\s+(?:up\s+to\s+)?)?(\d+)\s*\[?[\w]*\]?\s*threat",
        text, re.IGNORECASE
    )
    if matches:
        amounts = [int(m) for m in matches]

    return amounts, is_conditional, is_variable


def determine_primary_target(text):
    """Determine the primary target of the threat removal."""
    text_lower = text.lower()

    # "each side scheme" or "each scheme"
    if re.search(r"from\s+each\s+(?:side\s+)?scheme", text_lower):
        return "each_scheme"
    if re.search(r"each\s+(?:side\s+)?scheme", text_lower) and "threat" in text_lower:
        return "each_scheme"
    if "from among schemes" in text_lower:
        return "among_schemes"

    # "the main scheme"
    if re.search(r"the\s+main\s+scheme", text_lower):
        return "main_scheme"

    # "a side scheme"
    if re.search(r"a\s+side\s+scheme", text_lower):
        return "a_scheme"

    # "a scheme" or "a different scheme"
    if re.search(r"a\s+scheme", text_lower):
        return "a_scheme"

    # "from a scheme" (generic)
    if "from a scheme" in text_lower or "from that scheme" in text_lower:
        return "a_scheme"

    return "unknown"


def is_conditional_threat(text):
    """Check if the threat removal itself is conditional or response-based."""
    text_lower = text.lower()

    # Response/Interrupt trigger
    if re.search(r"<b>.*response.*</b>", text_lower):
        return True
    if re.search(r"<b>.*interrupt.*</b>", text_lower):
        return True

    # "After you..." triggers
    if re.search(r"after\s+you", text_lower):
        return True

    # "When the villain schemes"
    if re.search(r"when\s+the\s+villain\s+schemes", text_lower):
        return True

    # Condition on clearing last threat
    if re.search(r"removes?\s+the\s+last\s+threat", text_lower):
        return True

    # Conditional boost (if X, remove Y instead)
    if re.search(r"\d+\s+threat\s+instead\s+if", text_lower):
        return True

    # "If you are [hero name]" condition that affects threat amount
    if re.search(r"if\s+you\s+are\s+\w+,.*remove", text_lower):
        return True

    return False


# ─── Step 3: Detect secondary effects ────────────────────────────────────────
def detect_secondary_effects(text):
    """Detect all secondary effects beyond threat removal."""
    text_lower = text.lower()
    effects = {}

    # Damage (deal N damage)
    dmg_match = re.findall(r"deal\s+(\d+)\s+damage", text_lower)
    if dmg_match:
        total_dmg = sum(int(d) for d in dmg_match)
        effects["damage"] = total_dmg

    # Draw (draw N card)
    draw_match = re.findall(r"draw\s+(\d+)\s+card", text_lower)
    if draw_match:
        total_draw = sum(int(d) for d in draw_match)
        effects["draw"] = total_draw

    # Stun
    if re.search(r"\bstun\b", text_lower):
        effects["stun"] = 1

    # Confuse
    if re.search(r"\bconfuse\b", text_lower):
        effects["confuse"] = 1

    # Tough
    if re.search(r"\btough\b", text_lower):
        effects["tough"] = 1

    # Heal (heal N damage, heal N hit point)
    heal_match = re.findall(r"heal\s+(\d+)\s+damage", text_lower)
    if heal_match:
        total_heal = sum(int(h) for h in heal_match)
        effects["heal"] = total_heal
    else:
        heal_match2 = re.findall(r"heal\s+(\d+)\s+(?:hit\s+point|damage)", text_lower)
        if heal_match2:
            effects["heal"] = sum(int(h) for h in heal_match2)

    # Search
    if "search" in text_lower:
        effects["search"] = 1

    # Ready
    if re.search(r"\bready\b", text_lower):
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
    elif re.search(r"top\s+card\s+of\s+(?:the\s+)?encounter\s+deck", text_lower):
        effects["encounter_mill"] = 1

    # Trait restriction ([[TRAIT]])
    trait_matches = re.findall(r"\[\[([^\]]+)\]\]", text)
    trait_restrictions = []
    known_traits = {
        "AERIAL", "GATOR", "PATROL", "SIZE", "HERO", "ALLY", "AVENGER", "GUARDIAN",
        "X-MEN", "X-FORCE", "DEFENDERS", "WEB-WARRIOR", "SPIDER-PERSON", "CHAMPION",
        "MYSTIC", "RANGE", "SUPERPOWER", "TACTIC", "ATTACK", "THWART", "DEFENSE",
        "SPELL", "TECH", "AERONAUT", "SCIENCE", "MILITARY", "HONOR", "JUSTICE",
        "AGGRESSION", "PROTECTION", "LEADERSHIP", "BASIC", "WARRIOR", "DRONE",
        "S.H.I.E.L.D.", "INTERVENES", "MERCENARY", "TRAVERSE", "MUTANT",
        "TINY", "GIANT", "PSIONIC", "INHUMANS", "SPY", "THIEF",
    }
    for t in trait_matches:
        if t.upper() in known_traits:
            trait_restrictions.append(t)
    # Also check for "Play only if" with trait wording
    if re.search(r"play\s+only\s+if.*(?:trait|form|\[\[)", text_lower):
        if not trait_restrictions:
            trait_restrictions.append("restricted")
    if trait_restrictions:
        effects["trait_restriction"] = trait_restrictions

    # Cost reduction (resource requirements, aspect-specific)
    cost_reduction = False
    if re.search(r"(?:reduce|reduces?)\s+(?:the\s+)?cost", text_lower):
        cost_reduction = True
    if re.search(r"requirement\s*\(", text_lower) and re.search(r"\[", text):
        cost_reduction = True
    if re.search(r"if\s+you\s+paid\s+for\s+this\s+card\s+(?:using|with)\s+a\s+\[", text_lower):
        cost_reduction = True
    if cost_reduction:
        effects["cost_reduction"] = 1

    # Choices ("choose one", "choose a", "either")
    if re.search(r"choose\s+(?:one|1|a|an)", text_lower) or "either" in text_lower:
        effects["choices"] = 1

    # per_player scaling
    if re.search(r"\[per_hero\]|each\s+player|per\s+player", text_lower):
        effects["per_player"] = 1

    # Form change
    if re.search(r"change\s+(?:to\s+)?(?:\w+\s+)?form|change\s+form", text_lower):
        effects["form_change"] = 1

    # Exhaust hero cost
    if re.search(r"exhaust\s+your\s+hero", text_lower):
        effects["exhaust_cost"] = 1

    # Exhaust character cost (alliance / team)
    if re.search(r"exhaust\s+an?\s+\[\[", text_lower):
        effects["exhaust_ally_cost"] = 1

    # Discard cost
    if re.search(r"discard\s+(?:an?\s+)?(?:ally|card)", text_lower):
        if re.search(r"discard\s+an?\s+ally", text_lower):
            effects["discard_ally_cost"] = 1
        elif re.search(r"discard\s+(?:up\s+to\s+\d+\s+)?cards?\s+from\s+your\s+hand", text_lower):
            effects["discard_cost"] = 1

    # Take damage cost
    if re.search(r"take\s+(?:\d+\s+)?damage", text_lower):
        effects["take_damage_cost"] = 1

    # Villain attacks you (side effect penalty)
    if re.search(r"the\s+villain\s+attacks\s+you", text_lower):
        effects["villain_attacks"] = 1

    return effects


# ─── Step 4 & 5: Compute raw and adjusted ER/threat ──────────────────────────
def compute_secondary_value(effects):
    """Compute the total ER deduction for secondary effects."""
    total = 0.0
    effect_labels = []

    if "damage" in effects:
        val = effects["damage"] * SECONDARY_VALUES["damage_1"]
        total += val
        effect_labels.append(f"damage_{effects['damage']}")

    if "draw" in effects:
        val = effects["draw"] * SECONDARY_VALUES["draw_1"]
        total += val
        effect_labels.append(f"draw_{effects['draw']}")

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
        # Penalty: subtracting negative = adding value
        total -= SECONDARY_VALUES["treachery_reveal"]
        effect_labels.append("treachery_reveal")

    if "minion_spawn" in effects:
        total -= SECONDARY_VALUES["minion_spawn"]
        effect_labels.append("minion_spawn_penalty")

    # Non-ER-value labels (informational)
    if "encounter_mill" in effects:
        effect_labels.append("encounter_mill")
    if "trait_restriction" in effects:
        effect_labels.append("trait_req")
    if "cost_reduction" in effects:
        effect_labels.append("cost_reduction")
    if "choices" in effects:
        effect_labels.append("choices")
    if "per_player" in effects:
        effect_labels.append("per_player")
    if "form_change" in effects:
        effect_labels.append("form_change")
    if "exhaust_cost" in effects:
        effect_labels.append("exhaust_cost")
    if "exhaust_ally_cost" in effects:
        effect_labels.append("exhaust_ally_cost")
    if "discard_cost" in effects:
        effect_labels.append("discard_cost")
    if "discard_ally_cost" in effects:
        effect_labels.append("discard_ally_cost")
    if "take_damage_cost" in effects:
        effect_labels.append("take_dmg_cost")
    if "villain_attacks" in effects:
        effect_labels.append("villain_attacks")

    return total, effect_labels


def classify_card(effect_labels):
    """Classify card into pure/minor/major secondary."""
    # Filter to only ER-value-adding labels
    value_labels = [l for l in effect_labels
                    if l not in ("encounter_mill", "trait_req", "cost_reduction", "choices",
                                 "per_player", "form_change", "exhaust_cost",
                                 "exhaust_ally_cost", "discard_cost", "discard_ally_cost",
                                 "take_dmg_cost", "villain_attacks")]
    if len(value_labels) == 0:
        return "pure"
    elif len(value_labels) == 1 and value_labels[0] in ("stun", "confuse", "tough", "draw_1"):
        return "minor"
    else:
        return "major"


# ─── Main Analysis ───────────────────────────────────────────────────────────
def main():
    print("=" * 130)
    print("COMPREHENSIVE THREAT EVENT ANALYSIS - Marvel Champions")
    print("=" * 130)

    # Load data
    print(f"\nLoading data from: {DATA_PATH}")
    df = load_threat_events(DATA_PATH)
    print(f"Found {len(df)} unique threat events\n")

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

        # Extract threat amounts
        amounts, is_cond, is_var = extract_threat_amounts(text)
        total_threat = sum(amounts) if amounts else 0

        # Determine if this is a variable-threat card
        # X-cost cards (cost < 0 in the data) are inherently variable
        if cost < 0:
            is_var = True

        if total_threat == 0 and not is_var:
            # Could be an edge case where regex didn't catch it
            # Check for "remove threat" without a number (stat-based)
            if re.search(r"remove\s+threat", text, re.IGNORECASE):
                is_var = True

        if total_threat == 0 or is_var:
            # Variable threat card
            skipped_variable.append({
                "name": name, "code": code, "cost": cost, "er": er,
                "text_snippet": text[:200], "is_variable": True
            })

        # Determine target
        target = determine_primary_target(text)

        # Check if conditional threat removal
        conditional = is_cond or is_conditional_threat(text)

        # Detect secondary effects
        effects = detect_secondary_effects(text)
        sec_val, sec_labels = compute_secondary_value(effects)
        classification = classify_card(sec_labels)

        if total_threat == 0 or is_var:
            # Variable card
            results.append({
                "name": name, "code": code, "cost": cost, "er": er,
                "total_threat": 0, "raw_er_per_threat": None,
                "target": target, "conditional": conditional,
                "secondary_effects": ", ".join(sec_labels) if sec_labels else "none",
                "secondary_value": sec_val,
                "adjusted_er_per_threat": None,
                "classification": classification,
                "variable": True,
                "text_snippet": text[:200],
            })
            continue

        # Fixed threat card
        raw_er_per_threat = er / total_threat if total_threat > 0 else None

        # Adjusted ER
        adjusted_er = er - sec_val
        if adjusted_er <= 0:
            adjusted_er_per_threat = 0.0  # cap at 0, mark as unclear
            unclear = True
        else:
            adjusted_er_per_threat = adjusted_er / total_threat
            unclear = False

        results.append({
            "name": name, "code": code, "cost": cost, "er": er,
            "total_threat": total_threat, "raw_er_per_threat": raw_er_per_threat,
            "target": target, "conditional": conditional,
            "secondary_effects": ", ".join(sec_labels) if sec_labels else "none",
            "secondary_value": sec_val,
            "adjusted_er_per_threat": adjusted_er_per_threat,
            "adjusted_unclear": unclear,
            "classification": classification,
            "variable": False,
            "text_snippet": text[:200],
        })

    # ─── Output: Full Table ──────────────────────────────────────────────────
    print("=" * 130)
    print("FULL TABLE: ALL THREAT EVENTS")
    print("=" * 130)

    header = (
        f"{'Name':<35} {'Cost':>4} {'ER':>4} {'Thrt':>5} "
        f"{'RawER/T':>8} {'AdjER/T':>8} {'Target':<14} "
        f"{'Cnd':>3} "
        f"{'Secondary Effects':<45} {'Class':<7}"
    )
    print(header)
    print("-" * len(header))

    # Sort by classification then raw ER/threat
    results_sorted = sorted(results, key=lambda r: (
        0 if r["classification"] == "pure" else 1 if r["classification"] == "minor" else 2,
        r["raw_er_per_threat"] if r["raw_er_per_threat"] is not None else 999,
    ))

    fixed_count = 0
    variable_count = 0
    for r in results_sorted:
        raw_str = f"{r['raw_er_per_threat']:.3f}" if r["raw_er_per_threat"] is not None else "  VAR "
        if r.get("adjusted_unclear"):
            adj_str = "  N/A "
        elif r["adjusted_er_per_threat"] is not None:
            adj_str = f"{r['adjusted_er_per_threat']:.3f}"
        else:
            adj_str = "  VAR "
        thrt_str = str(r["total_threat"]) if r["total_threat"] > 0 else " VAR"
        cnd = "Y" if r["conditional"] else "-"

        print(
            f"{r['name']:<35} {r['cost']:>4} {r['er']:>4} {thrt_str:>5} "
            f"{raw_str:>8} {adj_str:>8} {r['target']:<14} "
            f"{cnd:>3} "
            f"{r['secondary_effects']:<45} {r['classification']:<7}"
        )
        if r["variable"]:
            variable_count += 1
        else:
            fixed_count += 1

    print(f"\nTotal: {len(results)} cards ({fixed_count} fixed threat, {variable_count} variable threat)")

    # ─── Summary Statistics ───────────────────────────────────────────────────
    print("\n" + "=" * 130)
    print("SUMMARY STATISTICS")
    print("=" * 130)

    def print_stats(label, cards, field_raw="raw_er_per_threat", field_adj="adjusted_er_per_threat"):
        raw_vals = [c[field_raw] for c in cards if c[field_raw] is not None and not c["variable"]]
        adj_vals = [c[field_adj] for c in cards
                    if c[field_adj] is not None and not c["variable"] and not c.get("adjusted_unclear")]

        if not raw_vals:
            print(f"\n--- {label} ---")
            print(f"  Count: {len(cards)} (no fixed-threat cards for stats)")
            return

        # Weighted average (weight by total_threat)
        weighted_raw_num = sum(c[field_raw] * c["total_threat"] for c in cards
                               if c[field_raw] is not None and not c["variable"])
        weighted_raw_den = sum(c["total_threat"] for c in cards
                               if c[field_raw] is not None and not c["variable"])
        weighted_raw = weighted_raw_num / weighted_raw_den if weighted_raw_den else 0

        print(f"\n--- {label} ---")
        print(f"  Count: {len(cards)} ({len(raw_vals)} with fixed threat)")
        print(f"  Raw ER/threat:")
        print(f"    Weighted avg (by threat): {weighted_raw:.4f}")
        print(f"    Mean:   {statistics.mean(raw_vals):.4f}")
        print(f"    Median: {statistics.median(raw_vals):.4f}")
        if len(raw_vals) > 1:
            print(f"    Stdev:  {statistics.stdev(raw_vals):.4f}")
        print(f"    Min:    {min(raw_vals):.4f}")
        print(f"    Max:    {max(raw_vals):.4f}")

        if adj_vals:
            weighted_adj_num = sum(c[field_adj] * c["total_threat"] for c in cards
                                   if c[field_adj] is not None and not c["variable"]
                                   and not c.get("adjusted_unclear"))
            weighted_adj_den = sum(c["total_threat"] for c in cards
                                   if c[field_adj] is not None and not c["variable"]
                                   and not c.get("adjusted_unclear"))
            weighted_adj = weighted_adj_num / weighted_adj_den if weighted_adj_den else 0

            print(f"  Adjusted ER/threat:")
            print(f"    Weighted avg (by threat): {weighted_adj:.4f}")
            print(f"    Mean:   {statistics.mean(adj_vals):.4f}")
            print(f"    Median: {statistics.median(adj_vals):.4f}")
            if len(adj_vals) > 1:
                print(f"    Stdev:  {statistics.stdev(adj_vals):.4f}")
            print(f"    Min:    {min(adj_vals):.4f}")
            print(f"    Max:    {max(adj_vals):.4f}")

    # 1. Pure threat (no secondary effects, no conditions)
    pure = [c for c in results if c["classification"] == "pure"
            and not c["conditional"] and c["secondary_effects"] == "none"]
    print_stats("1. PURE THREAT (no secondary, no conditions)", pure)

    # Pure including conditional
    pure_all = [c for c in results if c["classification"] == "pure"
                and c["secondary_effects"] == "none"]
    print_stats("1b. PURE THREAT (no secondary, incl. conditions)", pure_all)

    # 2. Threat + minor secondary
    minor = [c for c in results if c["classification"] == "minor"]
    print_stats("2. THREAT + MINOR SECONDARY (stun/confuse/tough/draw_1)", minor)

    # 3. Threat + major secondary
    major = [c for c in results if c["classification"] == "major"]
    print_stats("3. THREAT + MAJOR SECONDARY (multiple effects, search, ready, damage)", major)

    # 4. All cards raw
    all_fixed = [c for c in results if not c["variable"]]
    print_stats("4. ALL CARDS RAW", all_fixed)

    # 5. All cards adjusted
    print_stats("5. ALL CARDS ADJUSTED", all_fixed)

    # ─── Histogram: Raw ER/Threat ─────────────────────────────────────────────
    print("\n" + "=" * 130)
    print("HISTOGRAM: Raw ER/Threat Distribution (fixed-threat cards)")
    print("=" * 130)

    raw_all = [c["raw_er_per_threat"] for c in results
               if c["raw_er_per_threat"] is not None and not c["variable"]]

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

    # ─── Histogram: Adjusted ER/Threat ────────────────────────────────────────
    print("\n" + "=" * 130)
    print("HISTOGRAM: Adjusted ER/Threat Distribution (fixed-threat cards)")
    print("=" * 130)

    adj_all = [c["adjusted_er_per_threat"] for c in results
               if c["adjusted_er_per_threat"] is not None and not c["variable"]
               and not c.get("adjusted_unclear")]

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

    # ─── Top 20 most efficient (raw) ──────────────────────────────────────────
    print("\n" + "=" * 130)
    print("TOP 20 MOST EFFICIENT RAW ER/THREAT (fixed threat, excluding conditional)")
    print("=" * 130)
    non_cond_fixed = [c for c in results
                      if not c["variable"] and c["raw_er_per_threat"] is not None
                      and not c["conditional"]]
    non_cond_fixed.sort(key=lambda c: c["raw_er_per_threat"])
    for i, c in enumerate(non_cond_fixed[:20], 1):
        print(f"  {i:>2}. {c['name']:<35} ER={c['er']}, Threat={c['total_threat']}, "
              f"RawER/T={c['raw_er_per_threat']:.3f}, "
              f"Secondary: {c['secondary_effects']}")

    # ─── Top 20 most efficient (adjusted) ─────────────────────────────────────
    print("\n" + "=" * 130)
    print("TOP 20 MOST EFFICIENT ADJUSTED ER/THREAT (fixed threat)")
    print("=" * 130)
    adj_fixed = [c for c in results
                 if not c["variable"] and c["adjusted_er_per_threat"] is not None
                 and not c.get("adjusted_unclear")]
    adj_fixed.sort(key=lambda c: c["adjusted_er_per_threat"])
    for i, c in enumerate(adj_fixed[:20], 1):
        print(f"  {i:>2}. {c['name']:<35} ER={c['er']}, Threat={c['total_threat']}, "
              f"AdjER/T={c['adjusted_er_per_threat']:.3f}, "
              f"Secondary: {c['secondary_effects']}")

    # ─── Variable/conditional threat cards separately ─────────────────────────
    print("\n" + "=" * 130)
    print("VARIABLE/CONDITIONAL THREAT CARDS (X-based, stat-based, scaling)")
    print("=" * 130)
    print(f"{'Name':<35} {'Cost':>4} {'ER':>4} {'Target':<14} {'Cond':>4} {'Secondary Effects':<45} Text Snippet")
    print("-" * 170)
    var_cards = [c for c in results if c["variable"]]
    for c in sorted(var_cards, key=lambda x: x["cost"]):
        snippet = c.get("text_snippet", "")[:90]
        cnd = "Y" if c["conditional"] else "-"
        print(
            f"{c['name']:<35} {c['cost']:>4} {c['er']:>4} {c['target']:<14} {cnd:>4} "
            f"{c['secondary_effects']:<45} {snippet}"
        )

    # ─── Conditional fixed-threat cards ───────────────────────────────────────
    print("\n" + "=" * 130)
    print("CONDITIONAL FIXED-THREAT CARDS (response/interrupt/trigger-based)")
    print("=" * 130)
    cond_fixed = [c for c in results
                  if not c["variable"] and c["conditional"]
                  and c["raw_er_per_threat"] is not None]
    for c in sorted(cond_fixed, key=lambda x: x["raw_er_per_threat"]):
        raw_str = f"{c['raw_er_per_threat']:.3f}"
        adj_str = f"{c['adjusted_er_per_threat']:.3f}" if c["adjusted_er_per_threat"] is not None and not c.get("adjusted_unclear") else "N/A"
        print(f"  {c['name']:<35} ER={c['er']}, Threat={c['total_threat']}, "
              f"RawER/T={raw_str}, AdjER/T={adj_str}, "
              f"Secondary: {c['secondary_effects']}")

    # ─── Key Insights ─────────────────────────────────────────────────────────
    print("\n" + "=" * 130)
    print("KEY INSIGHTS")
    print("=" * 130)

    if pure:
        pure_raw = [c["raw_er_per_threat"] for c in pure if c["raw_er_per_threat"] is not None]
        pure_fixed = [c for c in pure if not c["variable"]]
        if pure_raw:
            wt_pure = sum(c['er'] for c in pure_fixed) / sum(c['total_threat'] for c in pure_fixed) if pure_fixed else 0
            print(f"\n  From {len(pure_raw)} pure threat cards (no secondary, no conditions):")
            print(f"    Weighted avg raw ER/threat: {wt_pure:.4f}")
            print(f"    Mean raw ER/threat:         {statistics.mean(pure_raw):.4f}")
            print(f"    Median raw ER/threat:       {statistics.median(pure_raw):.4f}")
            print(f"    => Implied value of 1 threat removal = {statistics.median(pure_raw):.3f} ER")
            print(f"    => In ER terms: 1 ER buys {1 / statistics.median(pure_raw):.3f} threat removal")

    if pure_all:
        pure_all_raw = [c["raw_er_per_threat"] for c in pure_all if c["raw_er_per_threat"] is not None]
        if pure_all_raw:
            print(f"\n  From {len(pure_all_raw)} pure threat cards (incl. conditional):")
            print(f"    Mean raw ER/threat:   {statistics.mean(pure_all_raw):.4f}")
            print(f"    Median raw ER/threat: {statistics.median(pure_all_raw):.4f}")
            print(f"    => Implied value of 1 threat removal = {1 / statistics.median(pure_all_raw):.3f} ER")

    if minor:
        minor_raw = [c["raw_er_per_threat"] for c in minor if c["raw_er_per_threat"] is not None]
        minor_adj = [c["adjusted_er_per_threat"] for c in minor
                     if c["adjusted_er_per_threat"] is not None and not c.get("adjusted_unclear")]
        if minor_raw:
            print(f"\n  From {len(minor_raw)} minor secondary threat cards:")
            print(f"    Mean raw ER/threat:     {statistics.mean(minor_raw):.4f}")
            print(f"    Median raw ER/threat:   {statistics.median(minor_raw):.4f}")
        if minor_adj:
            print(f"    Mean adj ER/threat:     {statistics.mean(minor_adj):.4f}")
            print(f"    Median adj ER/threat:   {statistics.median(minor_adj):.4f}")

    if major:
        major_raw = [c["raw_er_per_threat"] for c in major if c["raw_er_per_threat"] is not None]
        major_adj = [c["adjusted_er_per_threat"] for c in major
                     if c["adjusted_er_per_threat"] is not None and not c.get("adjusted_unclear")]
        if major_raw:
            print(f"\n  From {len(major_raw)} major secondary threat cards:")
            print(f"    Mean raw ER/threat:     {statistics.mean(major_raw):.4f}")
            print(f"    Median raw ER/threat:   {statistics.median(major_raw):.4f}")
        if major_adj:
            print(f"    Mean adj ER/threat:     {statistics.mean(major_adj):.4f}")
            print(f"    Median adj ER/threat:   {statistics.median(major_adj):.4f}")

    if all_fixed:
        all_raw = [c["raw_er_per_threat"] for c in all_fixed if c["raw_er_per_threat"] is not None]
        all_adj = [c["adjusted_er_per_threat"] for c in all_fixed
                   if c["adjusted_er_per_threat"] is not None and not c.get("adjusted_unclear")]
        if all_raw:
            wt_all = sum(c['er'] for c in all_fixed) / sum(c['total_threat'] for c in all_fixed)
            print(f"\n  From ALL {len(all_raw)} fixed-threat cards:")
            print(f"    Mean raw ER/threat:     {statistics.mean(all_raw):.4f}")
            print(f"    Median raw ER/threat:   {statistics.median(all_raw):.4f}")
            print(f"    Weighted avg raw ER/T:  {wt_all:.4f}")
        if all_adj:
            print(f"\n  From ALL {len(all_adj)} fixed-threat cards (adjusted):")
            print(f"    Mean adj ER/threat:     {statistics.mean(all_adj):.4f}")
            print(f"    Median adj ER/threat:   {statistics.median(all_adj):.4f}")
            print(f"    => Best estimate: 1 threat removal = {statistics.median(all_adj):.3f} ER")
            print(f"    => In other words, 1 ER buys {1 / statistics.median(all_adj):.3f} threat removal")
            print(f"    => Value of removing 1 full scheme (2.0 THW) = "
                  f"{2.0 * statistics.median(all_adj):.3f} ER")

    # Comparison with existing model
    print(f"\n  REFERENCE: Current CLAUDE.md model says 1 Threat Removal = 1.000 ER")
    print(f"  REFERENCE: Damage analysis found 1 Damage = 0.667 ER (so threat ~ 1.5x damage value)")

    # Count summary
    print(f"\n  CARD COUNTS:")
    print(f"    Total threat events analyzed:     {len(results)}")
    print(f"    Fixed-threat cards:               {fixed_count}")
    print(f"    Variable/scaling threat cards:    {variable_count}")
    print(f"    Pure (no secondary, no cond):     {len(pure)}")
    print(f"    Pure (incl. conditions):          {len(pure_all)}")
    print(f"    Minor secondary:                  {len(minor)}")
    print(f"    Major secondary:                  {len(major)}")

    print("\n" + "=" * 130)
    print("ANALYSIS COMPLETE")
    print("=" * 130)


if __name__ == "__main__":
    main()

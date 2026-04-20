#!/usr/bin/env python
"""
Comprehensive HP Preservation Event Analysis for Marvel Champions
=================================================================
Analyzes ALL events that heal OR prevent damage OR grant tough status cards.
Treats them as a unified "HP preservation" category.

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
    MINION_SPAWN_COSTS, READY_VALUE, VILLAIN_STATS,
    STUN_VALUE, CONFUSE_VALUE, TOUGH_VALUE,
)

# Ensure UTF-8 output on Windows
sys.stdout.reconfigure(encoding='utf-8')

# --- Configuration -----------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_PATH = PROJECT_ROOT / "data" / "processed" / "raw_cards.parquet"

# Average villain ATK sourced from mechanic_values.py (single source of truth)
AVG_VILLAIN_ATK = VILLAIN_STATS["avg_atk"]  # 3.070 (DATA: 56 villains, standard mode)

# Secondary effect deduction values sourced from mechanic_values.py
SECONDARY_VALUES = {
    "deal_damage_1": ER_BASELINES["damage_er"],           # 0.766 (DATA: weighted mean)
    "threat_1": ER_BASELINES["threat_er"],                # 0.879 (DATA: weighted mean)
    "draw_1": DRAW_VALUE_UI,                              # 1.277 (DATA: weighted mean)
    "stun": STUN_VALUE,                                   # avg-villain contextual value
    "confuse": CONFUSE_VALUE,                             # avg-villain contextual value
    "tough": TOUGH_VALUE,                                 # avg-villain contextual value
    "heal_1": ER_BASELINES["heal_er"],                    # 1.148 (as secondary effect)
    "search": CARD_EFFECTS["search_deck"]["value"],       # 2.0
    "ready": READY_VALUE,                                 # ~1.320 (DERIVED)
    "treachery_reveal": -TREACHERY_COSTS["average_treachery"]["base_cost_er"],
    "minion_spawn": -MINION_SPAWN_COSTS["encounter_minion"]["clearance_cost_er"],
}


# === Step 1: Load and filter HP preservation events ==========================

def load_hp_preservation_events(path):
    """Load parquet and filter to events that heal, prevent damage, or grant tough."""
    df = pd.read_parquet(path)
    events = df[df["type_code"] == "event"].copy()

    # Broad filter first
    broad_pattern = r'(?i)(heal|prevent|reduce\s+\d+\s+damage|take\s+no\s+damage|ignore.*damage|cancel.*damage|\btough\b)'
    broad_matches = events[events["text"].str.contains(broad_pattern, na=False, regex=True)].copy()

    # Now apply precise filter to remove false positives
    def is_hp_preservation(text):
        text_lower = text.lower()

        # Healing
        if 'heal' in text_lower:
            return True

        # Direct damage prevention
        if re.search(r'prevent.*damage', text_lower):
            return True
        if re.search(r'prevent\s+up\s+to\s+\d+', text_lower):
            return True
        if re.search(r'prevent\s+all', text_lower):
            return True

        # Reduce damage
        if re.search(r'reduce\s+\d+\s+damage', text_lower):
            return True

        # Take no damage (DEF-boost cards)
        if re.search(r'take\s+no\s+damage', text_lower):
            return True

        # Ignore damage specifically (not just ignore boost icons)
        if re.search(r'ignore\s+.*damage', text_lower):
            return True

        # Tough status card granting
        if re.search(r'(?:give|gain|get)\s+(?:\w+\s+)*(?:a\s+)?tough\s+status', text_lower):
            return True

        return False

    hp_events = broad_matches[broad_matches["text"].apply(is_hp_preservation)].copy()

    # Deduplicate by name (keep first printing)
    before = len(hp_events)
    hp_events = hp_events.drop_duplicates(subset="name", keep="first")
    after = len(hp_events)
    if before != after:
        print(f"  (Removed {before - after} duplicate printings, keeping {after} unique cards)")

    hp_events["cost"] = hp_events["cost"].fillna(0).astype(int)
    hp_events["text"] = hp_events["text"].fillna("").astype(str)
    hp_events["traits"] = hp_events["traits"].fillna("").astype(str)
    hp_events["faction_code"] = hp_events["faction_code"].fillna("basic").astype(str)

    return hp_events


# === Step 2: Classify and extract HP preservation data ========================

def classify_card(text):
    """Classify card as heal, prevent, tough, or combinations."""
    text_lower = text.lower()

    has_heal = 'heal' in text_lower

    has_prevent = bool(re.search(r'prevent.*damage|prevent\s+up\s+to\s+\d+', text_lower))
    has_prevent_all = bool(re.search(r'prevent\s+all', text_lower))
    has_reduce = bool(re.search(r'reduce\s+\d+\s+damage', text_lower))
    has_take_no = bool(re.search(r'take\s+no\s+damage', text_lower))
    has_ignore_damage = bool(re.search(r'ignore\s+.*damage', text_lower))

    has_tough = bool(re.search(r'(?:give|gain|get)\s+(?:\w+\s+)*(?:a\s+)?tough\s+status', text_lower))

    categories = []
    if has_heal:
        categories.append("heal")
    if has_prevent or has_prevent_all or has_reduce or has_take_no or has_ignore_damage:
        categories.append("prevent")
    if has_tough:
        categories.append("tough")

    return "+".join(categories) if categories else "unknown"


def extract_hp_preserved(text, category):
    """Extract total HP preserved from card text.

    For heal: sum all "heal N damage" amounts.
    For prevent: sum all "prevent N damage" amounts (or AVG_VILLAIN_ATK for "prevent all").
    For tough: count tough status cards granted * AVG_VILLAIN_ATK.
    """
    text_lower = text.lower()
    total_hp = 0.0
    is_variable = False
    details = {}

    # --- Heal amounts ---
    if "heal" in category:
        # Standard pattern: "heal N damage"
        heal_matches = re.findall(r'heal\s+(\d+)\s+damage', text_lower)
        # Alternative pattern: "heal a total of N damage" or "heal ... total of N damage"
        total_of_matches = re.findall(r'heal\s+(?:a\s+)?total\s+of\s+(\d+)\s+damage', text_lower)

        # Check for repeating/variable heal first (e.g., "each time", "for each")
        if re.search(r'each\s+time.*heal|heal.*each\s+time', text_lower):
            is_variable = True
            if heal_matches:
                details["heal"] = f"{heal_matches[0]}x(per_trigger)"
                total_hp += int(heal_matches[0])  # base amount only
            else:
                details["heal"] = "variable"
        elif re.search(r'heal\s+(\d+)\s+damage\s+from\s+both', text_lower):
            # "heal N damage from both characters" = N * 2
            both_match = re.search(r'heal\s+(\d+)\s+damage\s+from\s+both', text_lower)
            if both_match:
                heal_amount = int(both_match.group(1)) * 2
                details["heal"] = f"{both_match.group(1)}x2(both)"
                total_hp += heal_amount
        elif re.search(r'heal\s+(\d+)\s+damage\s+from\s+each\s+of\s+them', text_lower):
            # "heal N damage from each of them" (refers to 2 named characters = N*2)
            each_match = re.search(r'heal\s+(\d+)\s+damage\s+from\s+each\s+of\s+them', text_lower)
            if each_match:
                heal_amount = int(each_match.group(1)) * 2
                details["heal"] = f"{each_match.group(1)}x2(each)"
                total_hp += heal_amount
        elif total_of_matches:
            heal_amount = sum(int(h) for h in total_of_matches)
            # If also has standard matches, combine (avoid double counting if same text)
            standard_only = [int(h) for h in heal_matches if not any(h in t for t in total_of_matches)]
            heal_amount += sum(standard_only)
            details["heal"] = heal_amount
            total_hp += heal_amount
        elif heal_matches:
            heal_amount = sum(int(h) for h in heal_matches)
            details["heal"] = heal_amount
            total_hp += heal_amount
        else:
            # Variable heal (e.g., "heal damage equal to your REC", "heal ... for each")
            if re.search(r'heal\s+damage\s+.*(?:equal|equal to)', text_lower):
                is_variable = True
                details["heal"] = "variable"
            elif re.search(r'heal\s+1\s+damage\s+from\s+each', text_lower):
                details["heal"] = "variable(per_character)"
                is_variable = True
            elif re.search(r'heal\s+damage', text_lower):
                # "heal damage from your hero equal to..."
                is_variable = True
                details["heal"] = "variable"

    # --- Prevent amounts ---
    if "prevent" in category:
        # Check for "prevent all" first
        if re.search(r'prevent\s+all\s+(?:of\s+)?(?:that\s+)?damage', text_lower):
            details["prevent"] = f"all(={AVG_VILLAIN_ATK:.2f})"
            total_hp += AVG_VILLAIN_ATK
        else:
            prevent_matches = re.findall(r'prevent\s+(?:up\s+to\s+)?(\d+)', text_lower)
            if prevent_matches:
                prevent_amount = sum(int(p) for p in prevent_matches)
                details["prevent"] = prevent_amount
                total_hp += prevent_amount
            else:
                # Variable prevention (e.g., Parry = 2x ATK, Barely a Scratch per token)
                if re.search(r'prevent\s+X', text_lower) or re.search(r'where\s+X\s+is', text_lower):
                    is_variable = True
                    details["prevent"] = "variable"
                elif re.search(r'for\s+each', text_lower) and 'prevent' in text_lower:
                    is_variable = True
                    details["prevent"] = "variable(per_token)"
                elif re.search(r'take\s+no\s+damage', text_lower):
                    # DEF-boost cards: "if you take no damage"
                    # These are conditional -- +2 DEF may or may not prevent all damage
                    # Mark as variable since outcome depends on villain ATK
                    is_variable = True
                    details["prevent"] = "variable(DEF_boost)"

    # --- Tough amounts ---
    if "tough" in category:
        # Count tough status cards granted
        tough_matches = re.findall(r'(?:give|gain|get)\s+(?:\w+\s+)*(?:a\s+)?tough\s+status', text_lower)

        # Also check "up to X ... tough status card"
        tough_up_to = re.search(r'(?:up\s+to\s+)(\d+).*tough\s+status', text_lower)
        tough_each = re.search(r'each\s+of\s+those\s+characters.*tough', text_lower)

        # Check for "discard a tough status card" net cost (e.g., Bulletproof Protector)
        # If the card requires discarding a tough to gain tough, net = gain - 1
        discards_tough = bool(re.search(r'discard\s+(?:a\s+)?tough\s+status\s+card', text_lower))

        if tough_up_to:
            # e.g., Muster Courage: up to 3 characters tough
            count = int(tough_up_to.group(1))
            tough_hp = count * AVG_VILLAIN_ATK
            details["tough"] = f"{count}x{AVG_VILLAIN_ATK:.2f}"
            total_hp += tough_hp
            is_variable = True  # depends on villain stage
        elif tough_matches:
            count = len(tough_matches)
            # Check for specific counts like "2 tough status cards"
            explicit_count = re.search(r'(\d+)\s+tough\s+status', text_lower)
            if explicit_count:
                count = int(explicit_count.group(1))
            # Net out discarded tough cards
            net_count = max(count - (1 if discards_tough else 0), 0)
            tough_hp = net_count * AVG_VILLAIN_ATK
            details["tough"] = f"{net_count}x{AVG_VILLAIN_ATK:.2f} (net, cost 1 tough)"
            total_hp += tough_hp
        else:
            details["tough"] = f"1x{AVG_VILLAIN_ATK:.2f}"
            total_hp += AVG_VILLAIN_ATK

    return total_hp, is_variable, details


def determine_target(text):
    """Determine the target of HP preservation."""
    text_lower = text.lower()

    # Multiple heroes
    if re.search(r'each\s+(?:identity|hero|friendly\s+character|player)', text_lower):
        return "each_hero"
    if re.search(r'all\s+(?:friendly\s+)?characters', text_lower):
        return "each_hero"
    if re.search(r'up\s+to\s+\d+\s+(?:friendly\s+)?characters', text_lower):
        return "any_character"

    # Any character
    if re.search(r'(?:any|a)\s+character', text_lower):
        return "any_character"
    if re.search(r'an\s+(?:identity|ally)', text_lower):
        return "any_character"
    if re.search(r'a\s+friendly\s+character', text_lower):
        return "any_character"

    # Ally specific
    if re.search(r'an?\s+ally', text_lower) and not re.search(r'your\s+hero', text_lower):
        return "ally"
    if re.search(r'that\s+ally', text_lower):
        return "ally"

    # Self/hero
    if re.search(r'your\s+(?:hero|identity|alter-ego)', text_lower):
        return "hero"
    if re.search(r'yourself', text_lower):
        return "hero"

    # Named character
    if re.search(r'give\s+\w+\s+(?:a\s+)?tough', text_lower):
        return "hero"

    return "hero"  # default for protection events


# === Step 3: Detect secondary effects ========================================

def detect_secondary_effects(text, primary_category):
    """Detect all secondary effects beyond HP preservation."""
    text_lower = text.lower()
    effects = {}

    # Damage dealt
    dmg_matches = re.findall(r'deal\s+(\d+)\s+damage', text_lower)
    if dmg_matches:
        # Check if it's a choice (don't double-count)
        if re.search(r'choose\s+(?:one|1|a|an)', text_lower):
            effects["deal_damage"] = max(int(d) for d in dmg_matches)
        else:
            effects["deal_damage"] = sum(int(d) for d in dmg_matches)

    # Threat removal
    threat_match = re.findall(r'remove\s+(\d+)\s+threat', text_lower)
    if threat_match:
        effects["threat"] = sum(int(t) for t in threat_match)

    # Draw
    draw_match = re.findall(r'draw\s+(\d+)\s+card', text_lower)
    if draw_match:
        effects["draw"] = sum(int(d) for d in draw_match)

    # Stun
    if re.search(r'\bstun\b', text_lower) and 'stunning' not in text_lower:
        effects["stun"] = 1

    # Confuse
    if re.search(r'\bconfuse\b', text_lower):
        effects["confuse"] = 1

    # Tough (as secondary -- only when primary is heal or prevent)
    if "tough" not in primary_category:
        if re.search(r'(?:give|gain|get)\s+(?:\w+\s+)*(?:a\s+)?tough\s+status', text_lower):
            effects["tough"] = 1

    # Heal (as secondary -- only when primary is prevent or tough)
    if "heal" not in primary_category:
        heal_match = re.findall(r'heal\s+(\d+)\s+damage', text_lower)
        if heal_match:
            effects["heal"] = sum(int(h) for h in heal_match)

    # Search
    if re.search(r'search\s+(?:your\s+)?deck', text_lower):
        effects["search"] = 1

    # Ready
    if re.search(r'\bready\b', text_lower):
        # Don't count "already" or "ready for action" (the card name)
        if not re.search(r'already|ready\s+for\s+action', text_lower):
            effects["ready"] = 1

    # Minion spawn (penalty)
    if re.search(r'(?:put|place).*minion.*(?:into\s+play|in\s+play)', text_lower):
        effects["minion_spawn"] = 1
    elif re.search(r'minion.*into\s+play', text_lower):
        effects["minion_spawn"] = 1

    # Treachery reveal
    if 'treachery' in text_lower and 'reveal' in text_lower:
        effects["treachery_reveal"] = 1

    # Encounter mill
    if re.search(r'discard.*(?:encounter|top\s+card\s+of\s+(?:the\s+)?encounter)', text_lower):
        effects["encounter_mill"] = 1
    elif re.search(r'(?:top\s+card\s+of\s+(?:the\s+)?encounter\s+deck)', text_lower):
        effects["encounter_mill"] = 1

    # Conditional trigger
    has_conditional = bool(re.search(
        r'\bif\b.*(?:heal|prevent|damage|tough|attack)|'
        r'\bafter\b.*(?:heal|prevent|damage|attack|defeat)|'
        r'\bwhen\b.*(?:heal|prevent|damage|attack|defend)|'
        r'\bwhile\b',
        text_lower
    ))
    if has_conditional:
        effects["conditional"] = 1

    # DEF boost (special for DEF-based prevent cards)
    if re.search(r'\+\d+\s+DEF', text_lower):
        effects["def_boost"] = 1

    # Trait restriction
    trait_matches = re.findall(r'\[\[([^\]]+)\]\]', text)
    trait_restrictions = []
    for t in trait_matches:
        t_upper = t.upper()
        if t_upper in {"AERIAL", "AVENGER", "GUARDIAN", "X-MEN", "X-FORCE",
                        "WEB-WARRIOR", "MYSTIC", "SUPERPOWER", "TECH",
                        "SCIENCE", "MILITARY", "MUTANT", "ASGARD",
                        "ANDROID", "POSSE", "TRAINING", "AERONAUT",
                        "PSI-KATANA", "PSI-KNIFE", "INVOCATION",
                        "GATOR", "PATROL", "CHAMPION", "DEFENDERS",
                        "SPIDER-PERSON", "S.H.I.E.L.D.", "MERCENARY",
                        "WARRIOR", "RANGE", "GIFT", "DRONE",
                        "AERONAUT", "SIDEKICK", "GROWTH",
                        "TOUCHED", "AVENGER"}:
            trait_restrictions.append(t)
    if trait_restrictions:
        effects["trait_restriction"] = list(set(trait_restrictions))

    # Aspect/faction restriction in text
    if re.search(r'play\s+only\s+if\s+your\s+identity\s+has\s+the', text_lower):
        effects["identity_restriction"] = 1
    if re.search(r'alliance', text_lower):
        effects["alliance"] = 1
    if re.search(r'team-up', text_lower):
        effects["team_up"] = 1

    # Cost reduction
    if re.search(r'requirement\s*\(', text_lower) and re.search(r'\[', text):
        effects["cost_reduction"] = 1

    # Choices
    if re.search(r'choose\s+(?:one|1|a|that\s+many)', text_lower):
        effects["choices"] = 1

    # Per-player scaling
    if re.search(r'per\s+player', text_lower):
        effects["per_player"] = 1

    return effects


# === Step 4 & 5: Compute raw and adjusted ER/hp ==============================

def compute_secondary_value(effects, primary_category):
    """Compute the total ER deduction for secondary effects."""
    total = 0.0
    effect_labels = []

    # Damage dealt
    if "deal_damage" in effects:
        val = effects["deal_damage"] * SECONDARY_VALUES["deal_damage_1"]
        total += val
        effect_labels.append(f"deal_{effects['deal_damage']}dmg")

    # Threat removal
    if "threat" in effects:
        val = effects["threat"] * SECONDARY_VALUES["threat_1"]
        total += val
        effect_labels.append(f"threat_{effects['threat']}")

    # Draw
    if "draw" in effects:
        val = effects["draw"] * SECONDARY_VALUES["draw_1"]
        total += val
        effect_labels.append(f"draw_{effects['draw']}")

    # Stun
    if "stun" in effects:
        total += SECONDARY_VALUES["stun"]
        effect_labels.append("stun")

    # Confuse
    if "confuse" in effects:
        total += SECONDARY_VALUES["confuse"]
        effect_labels.append("confuse")

    # Tough (as secondary)
    if "tough" in effects:
        total += SECONDARY_VALUES["tough"]
        effect_labels.append("tough")

    # Heal (as secondary)
    if "heal" in effects:
        val = effects["heal"] * SECONDARY_VALUES["heal_1"]
        total += val
        effect_labels.append(f"heal_{effects['heal']}")

    # Search
    if "search" in effects:
        total += SECONDARY_VALUES["search"]
        effect_labels.append("search")

    # Ready
    if "ready" in effects:
        total += SECONDARY_VALUES["ready"]
        effect_labels.append("ready")

    # Treachery reveal (penalty)
    if "treachery_reveal" in effects:
        total -= SECONDARY_VALUES["treachery_reveal"]
        effect_labels.append("treachery_reveal")

    # Minion spawn (penalty)
    if "minion_spawn" in effects:
        total -= SECONDARY_VALUES["minion_spawn"]
        effect_labels.append("minion_spawn")

    # Non-value labels (for display only)
    if "encounter_mill" in effects:
        effect_labels.append("encounter_mill")
    if "conditional" in effects:
        effect_labels.append("conditional")
    if "trait_restriction" in effects:
        effect_labels.append("trait_req")
    if "identity_restriction" in effects:
        effect_labels.append("identity_req")
    if "alliance" in effects:
        effect_labels.append("alliance")
    if "team_up" in effects:
        effect_labels.append("team-up")
    if "def_boost" in effects:
        effect_labels.append("DEF+2")
    if "cost_reduction" in effects:
        effect_labels.append("cost_req")
    if "choices" in effects:
        effect_labels.append("choices")
    if "per_player" in effects:
        effect_labels.append("per_player")

    return total, effect_labels


def classify_purity(effect_labels):
    """Classify card into pure/minor/major secondary."""
    value_labels = [l for l in effect_labels
                    if l not in ("conditional", "trait_req", "identity_req",
                                 "alliance", "team-up", "DEF+2",
                                 "cost_req", "choices", "per_player",
                                 "encounter_mill")]
    if len(value_labels) == 0:
        return "pure"
    elif len(value_labels) == 1 and value_labels[0] in ("stun", "confuse", "draw_1"):
        return "minor"
    else:
        return "major"


# === Step 6: Output ===========================================================

def print_stats(label, cards, field_raw="raw_er_per_hp", field_adj="adjusted_er_per_hp"):
    """Print summary statistics for a group of cards."""
    raw_vals = [c[field_raw] for c in cards if c[field_raw] is not None and not c["is_variable"]]
    adj_vals = [c[field_adj] for c in cards if c[field_adj] is not None and not c["is_variable"]]

    if not raw_vals and not adj_vals:
        print(f"\n--- {label} ---")
        print(f"  Count: {len(cards)} (no fixed-value cards for stats)")
        return

    print(f"\n--- {label} ---")
    total_cards = len(cards)
    fixed = len(raw_vals)
    variable = total_cards - fixed
    print(f"  Count: {total_cards} ({fixed} fixed, {variable} variable)")

    if raw_vals:
        # Weighted average (weight by hp_preserved)
        wt_raw_num = sum(c[field_raw] * c["hp_preserved"] for c in cards
                         if c[field_raw] is not None and not c["is_variable"])
        wt_raw_den = sum(c["hp_preserved"] for c in cards
                         if c[field_raw] is not None and not c["is_variable"])
        wt_raw = wt_raw_num / wt_raw_den if wt_raw_den else 0

        print(f"  Raw ER/HP:")
        print(f"    Weighted avg (by HP): {wt_raw:.4f}")
        print(f"    Mean:   {statistics.mean(raw_vals):.4f}")
        print(f"    Median: {statistics.median(raw_vals):.4f}")
        if len(raw_vals) > 1:
            print(f"    Stdev:  {statistics.stdev(raw_vals):.4f}")
        min_cards = [c['name'] for c in cards if c[field_raw] == min(raw_vals) and not c['is_variable']]
        max_cards = [c['name'] for c in cards if c[field_raw] == max(raw_vals) and not c['is_variable']]
        print(f"    Min:    {min(raw_vals):.4f} ({min_cards[0] if min_cards else '?'})")
        print(f"    Max:    {max(raw_vals):.4f} ({max_cards[0] if max_cards else '?'})")

    if adj_vals:
        wt_adj_num = sum(c[field_adj] * c["hp_preserved"] for c in cards
                         if c[field_adj] is not None and not c["is_variable"])
        wt_adj_den = sum(c["hp_preserved"] for c in cards
                         if c[field_adj] is not None and not c["is_variable"])
        wt_adj = wt_adj_num / wt_adj_den if wt_adj_den else 0

        print(f"  Adjusted ER/HP:")
        print(f"    Weighted avg (by HP): {wt_adj:.4f}")
        print(f"    Mean:   {statistics.mean(adj_vals):.4f}")
        print(f"    Median: {statistics.median(adj_vals):.4f}")
        if len(adj_vals) > 1:
            print(f"    Stdev:  {statistics.stdev(adj_vals):.4f}")
        print(f"    Min:    {min(adj_vals):.4f}")
        print(f"    Max:    {max(adj_vals):.4f}")


def main():
    print("=" * 130)
    print("COMPREHENSIVE HP PRESERVATION EVENT ANALYSIS - Marvel Champions")
    print("  (Healing + Damage Prevention + Tough Status Cards)")
    print("=" * 130)

    # Load data
    print(f"\nLoading data from: {DATA_PATH}")
    df = load_hp_preservation_events(DATA_PATH)
    print(f"Found {len(df)} HP preservation events (after dedup)\n")

    # Process each card
    results = []

    for _, row in df.iterrows():
        name = row["name"]
        code = row["code"]
        cost = int(row["cost"])
        text = str(row["text"])
        faction = str(row["faction_code"])
        er = cost + 1

        # Step 2: Classify
        category = classify_card(text)

        # Step 2: Extract HP preserved
        hp_preserved, is_variable, hp_details = extract_hp_preserved(text, category)

        # Step 2: Determine target
        target = determine_target(text)

        # Step 3: Detect secondary effects
        effects = detect_secondary_effects(text, category)
        sec_val, sec_labels = compute_secondary_value(effects, category)
        purity = classify_purity(sec_labels)

        # Step 4: Raw ER/HP
        if hp_preserved > 0 and not is_variable:
            raw_er_per_hp = er / hp_preserved
        else:
            raw_er_per_hp = None

        # Step 5: Adjusted ER/HP
        if raw_er_per_hp is not None:
            adjusted_er = er - sec_val
            if adjusted_er > 0 and hp_preserved > 0:
                adjusted_er_per_hp = adjusted_er / hp_preserved
            else:
                adjusted_er_per_hp = None
        else:
            adjusted_er_per_hp = None

        is_conditional = "conditional" in sec_labels or "DEF+2" in sec_labels

        results.append({
            "name": name,
            "code": code,
            "cost": cost,
            "er": er,
            "faction": faction,
            "hp_preserved": hp_preserved,
            "hp_details": hp_details,
            "category": category,
            "target": target,
            "raw_er_per_hp": raw_er_per_hp,
            "adjusted_er_per_hp": adjusted_er_per_hp,
            "secondary_effects": ", ".join(sec_labels) if sec_labels else "none",
            "secondary_value": sec_val,
            "is_variable": is_variable,
            "is_conditional": is_conditional,
            "purity": purity,
            "text_snippet": text[:200].replace('\n', ' '),
        })

    # ===========================================================================
    # FULL TABLE
    # ===========================================================================
    print("\n" + "=" * 130)
    print("FULL TABLE: ALL HP PRESERVATION EVENTS")
    print("=" * 130)

    header = (
        f"{'Name':<32} {'Fct':>4} {'Cost':>4} {'ER':>4} {'HP':>6} "
        f"{'RawE/H':>8} {'AdjE/H':>8} {'Cat':<13} {'Tgt':<14} "
        f"{'Var':>3} {'Cnd':>3} {'Secondary Effects':<45} {'Pure':<6}"
    )
    print(header)
    print("-" * len(header))

    # Sort by category, then raw ER/HP
    cat_order = {"heal": 0, "prevent": 1, "tough": 2, "heal+prevent": 3, "heal+tough": 4, "prevent+tough": 5}
    results_sorted = sorted(results, key=lambda r: (
        cat_order.get(r["category"], 9),
        r["raw_er_per_hp"] if r["raw_er_per_hp"] is not None else 999,
    ))

    for r in results_sorted:
        raw_str = f"{r['raw_er_per_hp']:.3f}" if r["raw_er_per_hp"] is not None else "  VAR "
        adj_str = f"{r['adjusted_er_per_hp']:.3f}" if r["adjusted_er_per_hp"] is not None else "  N/A "
        hp_str = f"{r['hp_preserved']:.1f}" if not r["is_variable"] else " VAR "
        var_str = "Y" if r["is_variable"] else "-"
        cnd_str = "Y" if r["is_conditional"] else "-"

        # Truncate name and secondary effects for display
        name_disp = r['name'][:32]
        sec_disp = r['secondary_effects'][:45]

        print(
            f"{name_disp:<32} {r['faction'][:4]:>4} {r['cost']:>4} {r['er']:>4} {hp_str:>6} "
            f"{raw_str:>8} {adj_str:>8} {r['category']:<13} {r['target']:<14} "
            f"{var_str:>3} {cnd_str:>3} {sec_disp:<45} {r['purity']:<6}"
        )

    heal_count = sum(1 for r in results if "heal" in r["category"] and "prevent" not in r["category"] and "tough" not in r["category"])
    prevent_count = sum(1 for r in results if "prevent" in r["category"] and "heal" not in r["category"] and "tough" not in r["category"])
    tough_count = sum(1 for r in results if r["category"] == "tough")
    combo_count = sum(1 for r in results if "+" in r["category"])
    var_count = sum(1 for r in results if r["is_variable"])
    fix_count = len(results) - var_count

    print(f"\nTotal: {len(results)} cards ({heal_count} heal, {prevent_count} prevent, {tough_count} tough, {combo_count} combo)")
    print(f"  {fix_count} fixed value, {var_count} variable")

    # ===========================================================================
    # SUMMARY STATISTICS
    # ===========================================================================
    print("\n" + "=" * 130)
    print("SUMMARY STATISTICS")
    print("=" * 130)

    # 1. Pure heal (no secondary, no conditions)
    pure_heal = [c for c in results if c["category"] == "heal"
                 and c["purity"] == "pure" and not c["is_conditional"]
                 and c["secondary_effects"] == "none"]
    print_stats("1. PURE HEAL (no secondary, no conditions)", pure_heal)

    # 1b. Pure heal including conditional
    pure_heal_all = [c for c in results if c["category"] == "heal"
                     and c["purity"] == "pure"
                     and c["secondary_effects"] in ("none", "conditional", "identity_req",
                                                     "alliance", "team-up")]
    print_stats("1b. PURE HEAL (no secondary, incl. conditions/restrictions)", pure_heal_all)

    # 2. Pure prevent/tough (no secondary)
    pure_prevent = [c for c in results if ("prevent" in c["category"] or c["category"] == "tough")
                    and c["purity"] == "pure"
                    and c["secondary_effects"] in ("none", "conditional", "identity_req",
                                                    "alliance", "team-up", "DEF+2")]
    print_stats("2. PURE PREVENT/TOUGH (no secondary, incl. conditions)", pure_prevent)

    # 3. All heal cards
    all_heal = [c for c in results if "heal" in c["category"]]
    print_stats("3. ALL HEAL CARDS", all_heal)

    # 4. All prevent/tough cards
    all_prevent = [c for c in results if "prevent" in c["category"] or c["category"] == "tough"]
    print_stats("4. ALL PREVENT/TOUGH CARDS", all_prevent)

    # 5. All HP preservation cards combined
    print_stats("5. ALL HP PRESERVATION CARDS COMBINED", results)

    # 6. All adjusted (fixed only)
    fixed_results = [c for c in results if not c["is_variable"]]
    print_stats("6. ALL ADJUSTED (fixed value only)", fixed_results)

    # ===========================================================================
    # HISTOGRAM of raw ER/HP
    # ===========================================================================
    print("\n" + "=" * 130)
    print("HISTOGRAM: Raw ER/HP Distribution (fixed-value cards)")
    print("=" * 130)

    raw_all = [c["raw_er_per_hp"] for c in results
               if c["raw_er_per_hp"] is not None]

    buckets = [
        ("<0.20",    lambda v: v < 0.20),
        ("0.20-0.30", lambda v: 0.20 <= v < 0.30),
        ("0.30-0.40", lambda v: 0.30 <= v < 0.40),
        ("0.40-0.50", lambda v: 0.40 <= v < 0.50),
        ("0.50-0.60", lambda v: 0.50 <= v < 0.60),
        ("0.60-0.70", lambda v: 0.60 <= v < 0.70),
        ("0.70-0.80", lambda v: 0.70 <= v < 0.80),
        ("0.80-1.00", lambda v: 0.80 <= v < 1.00),
        ("1.00-1.50", lambda v: 1.00 <= v < 1.50),
        (">=1.50",    lambda v: v >= 1.50),
    ]

    max_count = max((sum(1 for v in raw_all if cond(v)) for _, cond in buckets), default=1)

    for label, cond in buckets:
        count = sum(1 for v in raw_all if cond(v))
        bar_len = int(count / max(max_count, 1) * 50)
        bar = "#" * bar_len
        print(f"  {label:>10} | {bar:<50} {count:>4}")

    # ===========================================================================
    # HISTOGRAM of adjusted ER/HP
    # ===========================================================================
    print("\n" + "=" * 130)
    print("HISTOGRAM: Adjusted ER/HP Distribution (fixed-value cards)")
    print("=" * 130)

    adj_all = [c["adjusted_er_per_hp"] for c in results
               if c["adjusted_er_per_hp"] is not None]

    max_count_adj = max((sum(1 for v in adj_all if cond(v)) for _, cond in buckets), default=1)

    for label, cond in buckets:
        count = sum(1 for v in adj_all if cond(v))
        bar_len = int(count / max(max_count_adj, 1) * 50)
        bar = "#" * bar_len
        print(f"  {label:>10} | {bar:<50} {count:>4}")

    # ===========================================================================
    # VARIABLE CARDS TABLE
    # ===========================================================================
    print("\n" + "=" * 130)
    print("VARIABLE HP PRESERVATION CARDS")
    print("=" * 130)
    print(f"{'Name':<32} {'Cost':>4} {'ER':>4} {'Cat':<13} {'Tgt':<14} {'Secondary Effects':<45} Text Snippet")
    print("-" * 160)

    var_cards = [c for c in results if c["is_variable"]]
    for c in var_cards:
        snippet = c["text_snippet"][:100]
        print(
            f"{c['name'][:32]:<32} {c['cost']:>4} {c['er']:>4} {c['category']:<13} {c['target']:<14} "
            f"{c['secondary_effects'][:45]:<45} {snippet}"
        )

    # ===========================================================================
    # TOP 20 most efficient (raw)
    # ===========================================================================
    print("\n" + "=" * 130)
    print("TOP 20 MOST EFFICIENT RAW ER/HP (fixed value)")
    print("=" * 130)
    fixed_raw = [c for c in results if c["raw_er_per_hp"] is not None]
    fixed_raw.sort(key=lambda c: c["raw_er_per_hp"])
    for i, c in enumerate(fixed_raw[:20], 1):
        print(f"  {i:>2}. {c['name']:<32} ER={c['er']}, HP={c['hp_preserved']:.1f}, "
              f"RawER/HP={c['raw_er_per_hp']:.3f}, "
              f"Cat={c['category']}, Secondary: {c['secondary_effects']}")

    # ===========================================================================
    # TOP 20 most efficient (adjusted)
    # ===========================================================================
    print("\n" + "=" * 130)
    print("TOP 20 MOST EFFICIENT ADJUSTED ER/HP (fixed value)")
    print("=" * 130)
    fixed_adj = [c for c in results if c["adjusted_er_per_hp"] is not None]
    fixed_adj.sort(key=lambda c: c["adjusted_er_per_hp"])
    for i, c in enumerate(fixed_adj[:20], 1):
        print(f"  {i:>2}. {c['name']:<32} ER={c['er']}, HP={c['hp_preserved']:.1f}, "
              f"AdjER/HP={c['adjusted_er_per_hp']:.3f}, "
              f"Cat={c['category']}, Secondary: {c['secondary_effects']}")

    # ===========================================================================
    # KEY INSIGHTS
    # ===========================================================================
    print("\n" + "=" * 130)
    print("KEY INSIGHTS")
    print("=" * 130)

    # Compare heal vs prevent vs tough efficiency
    print("\n--- HEAL vs PREVENT vs TOUGH EFFICIENCY ---")

    heal_fixed = [c for c in results if c["category"] == "heal" and c["raw_er_per_hp"] is not None]
    prevent_fixed = [c for c in results if c["category"] == "prevent" and c["raw_er_per_hp"] is not None]
    tough_fixed = [c for c in results if c["category"] == "tough" and c["raw_er_per_hp"] is not None]

    for label, cards in [("HEAL", heal_fixed), ("PREVENT", prevent_fixed), ("TOUGH", tough_fixed)]:
        if cards:
            raw_vals = [c["raw_er_per_hp"] for c in cards]
            adj_vals = [c["adjusted_er_per_hp"] for c in cards if c["adjusted_er_per_hp"] is not None]
            print(f"\n  {label} ({len(cards)} fixed-value cards):")
            print(f"    Raw ER/HP:   mean={statistics.mean(raw_vals):.4f}, median={statistics.median(raw_vals):.4f}")
            if adj_vals:
                print(f"    Adj ER/HP:   mean={statistics.mean(adj_vals):.4f}, median={statistics.median(adj_vals):.4f}")

    # Overall summary
    all_fixed = [c for c in results if c["raw_er_per_hp"] is not None]
    if all_fixed:
        all_raw = [c["raw_er_per_hp"] for c in all_fixed]
        all_adj = [c["adjusted_er_per_hp"] for c in all_fixed if c["adjusted_er_per_hp"] is not None]
        print(f"\n  ALL HP PRESERVATION ({len(all_fixed)} fixed-value cards):")
        print(f"    Raw ER/HP:   mean={statistics.mean(all_raw):.4f}, median={statistics.median(all_raw):.4f}")
        if all_adj:
            print(f"    Adj ER/HP:   mean={statistics.mean(all_adj):.4f}, median={statistics.median(all_adj):.4f}")

    # --- Form Lock Cost ---
    print("\n--- FORM LOCK COST (forced Alter-Ego) ---")

    avg_atk = 2.0     # average hero ATK
    avg_thw = 2.0     # average hero THW
    avg_rec = 3.0     # average hero REC
    avg_sch = 1.131   # average villain SCH
    damage_er = 0.667
    threat_er = 1.000

    hero_form_value = avg_atk * damage_er + avg_thw * threat_er
    ae_form_value = avg_rec * 0.7  # recover value (approximate)
    form_lock_cost = hero_form_value - ae_form_value
    free_scheme_cost = avg_sch * threat_er
    total_forced_ae = form_lock_cost + free_scheme_cost

    print(f"\n  Hero form value per turn:")
    print(f"    ATK contribution:  {avg_atk} * {damage_er} = {avg_atk * damage_er:.3f} ER")
    print(f"    THW contribution:  {avg_thw} * {threat_er} = {avg_thw * threat_er:.3f} ER")
    print(f"    Total hero value:  {hero_form_value:.3f} ER/turn")

    print(f"\n  AE form value per turn:")
    print(f"    REC contribution:  {avg_rec} * 0.7 = {ae_form_value:.3f} ER")
    print(f"    (Recover is worth ~0.7 ER per HP healed, since heal_ER = 1.0 and REC heals ~3.0 avg)")

    print(f"\n  Form lock cost per turn:")
    print(f"    Lost hero value:   {hero_form_value:.3f} - {ae_form_value:.3f} = {form_lock_cost:.3f} ER")
    print(f"    Free villain scheme: {avg_sch} SCH * {threat_er} = {free_scheme_cost:.3f} ER")
    print(f"    TOTAL forced AE cost: {total_forced_ae:.3f} ER per turn")

    print(f"\n  Implications:")
    print(f"    If a hero must flip to AE for 2 turns to heal, the total cost is:")
    print(f"    2 * {total_forced_ae:.3f} = {2 * total_forced_ae:.3f} ER lost")
    print(f"    This means healing/prevention that avoids the flip is worth up to")
    print(f"    {total_forced_ae:.3f} ER per turn of AE avoided")

    # Compare ER/HP with damage ER
    print("\n--- COMPARISON WITH DAMAGE ER ---")
    if all_adj:
        median_adj = statistics.median(all_adj)
        print(f"  Median adjusted ER/HP (preservation): {median_adj:.4f}")
        print(f"  Damage ER (1 damage):                  {damage_er:.4f}")
        print(f"  Ratio (preservation / damage):         {median_adj / damage_er:.4f}")
        if median_adj > damage_er:
            print(f"  => Preservation is MORE expensive than dealing damage ({median_adj/damage_er:.2f}x)")
        else:
            print(f"  => Preservation is CHEAPER than dealing damage ({median_adj/damage_er:.2f}x)")

    # Break-even analysis
    print("\n--- BREAK-EVEN ANALYSIS ---")
    if heal_fixed:
        heal_adj = [c["adjusted_er_per_hp"] for c in heal_fixed if c["adjusted_er_per_hp"] is not None]
        if heal_adj:
            median_heal = statistics.median(heal_adj)
            print(f"  Median adjusted ER/HP (heal): {median_heal:.4f}")
            print(f"  => 1 ER buys {1/median_heal:.2f} HP of healing")
            print(f"  => 4 ER hand buys {4/median_heal:.2f} HP of healing")

    if prevent_fixed:
        prev_adj = [c["adjusted_er_per_hp"] for c in prevent_fixed if c["adjusted_er_per_hp"] is not None]
        if prev_adj:
            median_prev = statistics.median(prev_adj)
            print(f"  Median adjusted ER/HP (prevent): {median_prev:.4f}")
            print(f"  => 1 ER buys {1/median_prev:.2f} HP of prevention")
            print(f"  => Preventing 1 full villain attack ({AVG_VILLAIN_ATK:.2f} dmg) costs {AVG_VILLAIN_ATK * median_prev:.3f} ER")

    if tough_fixed:
        tough_adj = [c["adjusted_er_per_hp"] for c in tough_fixed if c["adjusted_er_per_hp"] is not None]
        if tough_adj:
            median_tough = statistics.median(tough_adj)
            print(f"  Median adjusted ER/HP (tough): {median_tough:.4f}")
            print(f"  => 1 tough card = {AVG_VILLAIN_ATK:.2f} HP prevented, costs {AVG_VILLAIN_ATK * median_tough:.3f} ER")

    print("\n" + "=" * 130)
    print("ANALYSIS COMPLETE")
    print("=" * 130)


if __name__ == "__main__":
    main()

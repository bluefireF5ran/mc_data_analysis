"""
Compute comprehensive per-villain expected ATK and SCH using all hidden augment layers.

Deck composition per mode:
  Standard: villain_set + standard + recommended_modulars
  Expert:   villain_set + standard + expert + recommended_modulars

Special cases:
  - Wrecking Crew: 4 sub-villains (standalone decks, no standard/expert)
  - Scenarios without villain cards (registration, resistance, etc.): skipped

Augment layers per card:
  - Base (boost icons)
  - Cascade (boost-card generation)
  - Scaling (variable per-hero/per-minion effects)
  - Boost effects (tough, stun, damage, exhaust, etc.)

Formula:
  Expected ATK = base_ATK + avg_augment_per_card
  Expected SCH = base_SCH + avg_augment_per_card
  (villain EITHER attacks OR schemes; boost adds to whichever action)

Outputs: data/processed/villain_stats_comprehensive.csv
"""
import re
import json
import pandas as pd
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data" / "processed"

# ── Load data ──
cards = pd.read_parquet(DATA / "raw_cards.parquet")
scenario = pd.read_parquet(DATA / "scenario.parquet")

with open(DATA / "encounter_sets_comprehensive.json", encoding="utf-8") as f:
    encounter_data = json.load(f)

BOOST_GEN_PATTERN = r"additional boost card|extra boost card|another boost card|more boost card"


# ════════════════════════════════════════════════════════════════════
# Hidden augment detection (cascade + scaling + boost effects)
# ════════════════════════════════════════════════════════════════════

def compute_set_hidden_augments(cards_df):
    """Pre-compute per-card hidden augment values for all encounter sets."""
    enc = cards_df[cards_df["type_code"].isin(["treachery", "minion", "environment"])].copy()

    set_meta = {}
    for set_code, sd in encounter_data.items():
        tc = sd.get("total_individual_cards", 1)
        ta = sd.get("total_augment_value", 0)
        set_meta[set_code] = {"total_cards": tc, "total_aug": ta, "avg_aug": ta / tc if tc > 0 else 0}

    # Cascade
    cascade_cards = {}
    for _, row in enc.iterrows():
        text = str(row.get("text", ""))
        if not re.search(BOOST_GEN_PATTERN, text, re.IGNORECASE):
            continue
        set_code, name = str(row.get("set_code", "")), str(row.get("name", ""))
        matches = re.findall(r"(\d+)\s+(?:additional|more)\s+boost card", text, re.IGNORECASE)
        cascade_cards.setdefault(set_code, {})[name] = int(matches[0]) if matches else 1

    # Scaling
    scaling_cards = {}
    for _, row in enc.iterrows():
        text = str(row.get("text", ""))
        set_code, name = str(row.get("set_code", "")), str(row.get("name", ""))
        if not set_code or not name:
            continue
        boost_line = None
        for line in text.split("\n"):
            if "boost" in line.lower() and re.search(r"for each|each hero|each player|each other|per \w+", line, re.IGNORECASE):
                boost_line = line.strip()
                break
        if not boost_line:
            continue
        if re.search(r"each hero|each player|each other hero", boost_line, re.IGNORECASE):
            rate, ev = 0.5, 1
        elif re.search(r"for each \[\[(\w+)\]\] minion", boost_line, re.IGNORECASE):
            rate, ev = 0.5, 1.5
        elif re.search(r"for each (?:side )?scheme", boost_line, re.IGNORECASE):
            rate, ev = 0.5, 1.5
        elif re.search(r"for each \w+ counter", boost_line, re.IGNORECASE):
            rate, ev = 0.3, 2
        else:
            rate, ev = 0.5, 1
        scaling_cards.setdefault(set_code, {})[name] = {"rate": rate, "default_ev": ev}

    # Boost effects
    boost_fx = {}
    for _, row in enc.iterrows():
        text = str(row.get("text", ""))
        set_code, name = str(row.get("set_code", "")), str(row.get("name", ""))
        if not set_code or not name:
            continue
        bt = None
        for line in text.split("\n"):
            if re.search(r"\[star\].*?\<b\>Boost\</b\>|\<b\>Boost\</b\>", line, re.IGNORECASE):
                bt = line.strip()
                break
        if not bt:
            continue
        bt_l = bt.lower()
        t = 0.0
        is_cascade = bool(re.search(r"additional boost card|more boost card|another boost card", bt_l))
        is_scaling = bool(re.search(r"for each|each hero|each player|each other|per \w+", bt_l))

        if re.search(r"give\s+.*(villain|enemy|activating enemy|him|her|it|kang|magneto|thanos|ronan|apocalypse|collector).*tough", bt_l):
            t += 1.0
        if re.search(r"you are stunned", bt_l): t += 0.5
        if re.search(r"you are confused", bt_l): t += 0.5
        if re.search(r"stun\s+(?:the|your|a)\s+", bt_l): t += 0.5
        if re.search(r"confuse\s+(?:your|the)\s+", bt_l): t += 0.5
        if not is_scaling:
            for m in re.findall(r"(?:take|deal)\s+(\d+)\s+(?:indirect )?damage", bt_l): t += int(m) * 0.3
        for m in re.findall(r"already (?:stunned|confused).*?(\d+)\s+damage", bt_l): t += int(m) * 0.09
        if re.search(r"damage equal to the number of printed resources", bt_l): t += 0.3
        disc = re.findall(r"discard\s+(\d+)\s+card", bt_l)
        if disc: t += int(disc[0]) * 0.5
        elif "discard a card" in bt_l: t += 0.5
        if re.search(r"discard.*random.*(?:from your hand|hand)", bt_l): t += 0.3
        if re.search(r"discard (?:an |a )?upgrade", bt_l): t += 0.5
        if re.search(r"discard (?:an |a )?ally", bt_l): t += 0.8
        if re.search(r"discard (?:an |a |the lowest-cost )?support", bt_l): t += 0.5
        deck_disc = re.findall(r"discard the top (\d+) cards? of your deck", bt_l)
        if deck_disc: t += int(deck_disc[0]) * 0.08
        if re.search(r"exhaust\s+(your\s+)?(hero|identity)", bt_l): t += 1.0
        elif re.search(r"exhaust\s+each\s+ally", bt_l): t += 0.5
        elif re.search(r"exhaust\s+each\s+(upgrade|character)", bt_l): t += 0.5
        elif re.search(r"exhaust\s+a\s+character", bt_l): t += 0.5
        sb = len(re.findall(r"\[boost\]", bt))
        if sb > 0 and re.search(r"this card (gets|gains)", bt_l): t += sb * 0.5
        if not is_scaling:
            for m in re.findall(r"heals?\s+(\d+)\s+damage", bt_l): t += int(m) * 0.5
        if re.search(r"put\s+(?:this\s+card|.*?minion).*into play", bt_l) or re.search(r"into play.*engaged", bt_l): t += 1.0
        for m in re.findall(r"place\s+(\d+)\s+threat", bt_l): t += int(m) * 0.3
        if "counter on" in bt_l: t += 0.2
        for m in re.findall(r"\+(\d+)\s+atk", bt_l): t += int(m) * 0.5
        for m in re.findall(r"\+(\d+)\s+sch", bt_l): t += int(m) * 0.3
        if re.search(r"activates?\s+(?:against )?you\s+.*after this activation", bt_l) or \
           re.search(r"after this activation.*activates", bt_l) or \
           re.search(r"attack.*after this activation", bt_l): t += 1.5
        if re.search(r"deal\s+(?:this card|.*?card)?.*?(?:to yourself|as a facedown)", bt_l) or \
           re.search(r"deal\s+(?:yourself|you)\s+\d*\s*facedown encounter card", bt_l): t += 0.5
        if re.search(r"choose to either spend", bt_l) or re.search(r"either spend", bt_l): t += 0.5
        if re.search(r"discard the lowest-cost support", bt_l): t += 0.5
        kw = sum(1 for k in ("overkill", "piercing", "ranged") if k in bt_l)
        if kw > 0 and re.search(r"attack gains|gains overkill|gains piercing|this attack", bt_l): t += kw * 0.2
        if re.search(r"infinity stone", bt_l): t += 0.5
        if re.search(r"attach.*(?:to|stone).*ronan|attach.*to\s+\w+", bt_l): t += 0.5
        if re.search(r"resolve.*when revealed|resolve.*special", bt_l): t += 0.5
        if re.search(r"add the other villain", bt_l): t += 1.5
        if re.search(r"change \w+ to \[\[", bt_l): t += 0.5
        if re.search(r"move the active counter", bt_l): t += 0.3
        if re.search(r"if this (?:activation|attack) is undefended|if undefended", bt_l): t *= 0.5

        if t > 0:
            boost_fx.setdefault(set_code, {})[name] = round(t, 2)

    # Assemble per-card
    per_card = {}
    for set_code, sd in encounter_data.items():
        breakdown = sd.get("card_breakdown", {})
        avg_aug = set_meta.get(set_code, {"avg_aug": 0})["avg_aug"]
        gen = cascade_cards.get(set_code, {})
        scl = scaling_cards.get(set_code, {})
        fx = boost_fx.get(set_code, {})
        per_card[set_code] = {}
        for card_name, info in breakdown.items():
            ba = info.get("augment_each", 0)
            cascade = gen.get(card_name, 0) * avg_aug
            scaling = (scl[card_name]["rate"] * scl[card_name]["default_ev"]) if card_name in scl else 0
            effect = fx.get(card_name, 0)
            per_card[set_code][card_name] = {
                "base": ba,
                "cascade": round(cascade, 3),
                "scaling": round(scaling, 3),
                "effect": round(effect, 3),
                "effective": round(ba + cascade + scaling + effect, 3),
            }
    return per_card, set_meta


# ════════════════════════════════════════════════════════════════════
# Deck building
# ════════════════════════════════════════════════════════════════════

def slugify(s):
    if s is None:
        return ""
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def build_slug_map(cards_df):
    return {slugify(c): c for c in cards_df.set_code.unique() if c}


def stage_sort_key(stage):
    """Sort key for villain stages in natural order."""
    if stage is None:
        return (9, 99, 0)
    s = str(stage).strip()
    romans = {"I": 1, "II": 2, "III": 3}
    if s in romans:
        return (0, romans[s], 0)
    m = re.match(r"([A-Z])(\d*)", s)
    if m:
        letter = ord(m.group(1)) - ord("A")
        num = int(m.group(2)) if m.group(2) else 0
        return (1, letter, num)
    try:
        return (0, int(s), 0)
    except ValueError:
        return (9, 99, 0)


def get_villain_base_stats(cards_df, set_code):
    """Get mode-specific base ATK and SCH using stage weighting.

    Standard: first two stages (70% first, 30% second)
    Expert:   last two stages  (70% second-to-last, 30% last)
      - 3 stages (I/II/III): std=I*0.7+II*0.3, exp=II*0.7+III*0.3
      - 2 stages: std=1st*0.7+2nd*0.3, exp=2nd*1.0
      - 1 stage (multi-villain): same avg for both modes

    For villains with NaN ATK on A-face (dual-form like Green Goblin),
    falls back to B-face ATK values.

    Returns: (std_atk, std_sch, exp_atk, exp_sch) or (None,None,None,None)
    """
    v_a = cards_df[
        (cards_df.set_code == set_code) &
        (cards_df.type_code == "villain") &
        (~cards_df.code.str.endswith("b"))
    ].copy()
    if len(v_a) == 0:
        return None, None, None, None

    # Check if A-face has NaN attack — need B-face fallback
    needs_b_atk = v_a["attack"].isna().all()
    needs_b_sch = v_a["scheme"].isna().all()

    if needs_b_atk or needs_b_sch:
        v_b = cards_df[
            (cards_df.set_code == set_code) &
            (cards_df.type_code == "villain") &
            (cards_df.code.str.endswith("b"))
        ].copy()
        # Merge B-face stats into A-face by stage
        for _, br in v_b.iterrows():
            stage = br["stage"]
            mask = v_a["stage"] == stage
            if needs_b_atk and not pd.isna(br.get("attack")):
                v_a.loc[mask, "attack"] = br["attack"]
            if needs_b_sch and not pd.isna(br.get("scheme")):
                v_a.loc[mask, "scheme"] = br["scheme"]

    # Average stats per stage (handles multi-villain at same stage)
    v_a["scheme"] = v_a["scheme"].fillna(0)
    stages = v_a.groupby("stage").agg({"attack": "mean", "scheme": "mean"}).reset_index()
    stages["_sort"] = stages["stage"].apply(stage_sort_key)
    stages = stages.sort_values("_sort").reset_index(drop=True)

    # Drop stages with NaN attack (setup cards)
    stages = stages.dropna(subset=["attack"]).reset_index(drop=True)

    n = len(stages)
    if n == 0:
        return None, None, None, None

    if n == 1:
        atk = stages.iloc[0]["attack"]
        sch = stages.iloc[0]["scheme"]
        return atk, sch, atk, sch

    elif n == 2:
        a0, a1 = stages.iloc[0], stages.iloc[1]
        std_atk = a0["attack"] * 0.7 + a1["attack"] * 0.3
        std_sch = a0["scheme"] * 0.7 + a1["scheme"] * 0.3
        exp_atk = a1["attack"]
        exp_sch = a1["scheme"]
        return std_atk, std_sch, exp_atk, exp_sch

    else:  # 3+ stages
        s0, s1, sm2, sm1 = stages.iloc[0], stages.iloc[1], stages.iloc[-2], stages.iloc[-1]
        std_atk = s0["attack"] * 0.7 + s1["attack"] * 0.3
        std_sch = s0["scheme"] * 0.7 + s1["scheme"] * 0.3
        exp_atk = sm2["attack"] * 0.7 + sm1["attack"] * 0.3
        exp_sch = sm2["scheme"] * 0.7 + sm1["scheme"] * 0.3
        return std_atk, std_sch, exp_atk, exp_sch


def build_deck(cards_df, scen, slug_map, mode="standard"):
    """Build encounter deck. Returns DataFrame or None.

    mode: 'standard' (villain + standard + modulars)
          'expert'   (villain + standard + expert + modulars)
    """
    start_envs = {slugify(e) for e in getattr(scen, "starting_envs", [])}

    def to_code(name):
        return slug_map.get(slugify(name), name)

    sets = {to_code(s) for s in scen.mandatory_sets}
    sets.add(scen.scenario_id)

    # Add recommended modulars (optional_sets)
    for opt in scen.optional_sets:
        sets.add(to_code(opt))

    # Expert adds expert module on top
    if mode == "expert":
        sets.add(to_code(scen.expert_variant))

    # Filter to only valid set_codes that exist in cards
    valid_sets = {s for s in sets if s in cards_df.set_code.values}

    deck = cards_df[
        (cards_df.faction_code == "encounter") &
        (cards_df.set_code.isin(valid_sets)) &
        (~cards_df.type_code.isin(["villain", "main_scheme", "ally"])) &
        (~cards_df.code.str.endswith("b")) &
        (~(
            (cards_df.type_code == "environment") &
            (cards_df.name.apply(slugify).isin(start_envs))
        ))
    ].copy()
    deck = deck.loc[deck.index.repeat(deck["quantity"].fillna(1).astype(int))]
    return deck.reset_index(drop=True) if len(deck) > 0 else None


def build_wrecking_crew_decks(cards_df):
    """Build 4 separate decks for Wrecking Crew sub-villains."""
    results = []
    for sub in ("wrecker", "thunderball", "piledriver", "bulldozer"):
        std_atk, std_sch, exp_atk, exp_sch = get_villain_base_stats(cards_df, sub)
        if std_atk is None:
            continue

        deck = cards_df[
            (cards_df.set_code == sub) &
            (~cards_df.type_code.isin(["villain", "main_scheme"])) &
            (~cards_df.code.str.endswith("b"))
        ].copy()
        deck = deck.loc[deck.index.repeat(deck["quantity"].fillna(1).astype(int))]
        deck = deck.reset_index(drop=True)
        if len(deck) == 0:
            continue

        results.append({
            "name": sub.replace("_", " ").title(),
            "scenario_id": sub,
            "set_code": sub,
            "std_atk": std_atk, "std_sch": std_sch,
            "exp_atk": exp_atk, "exp_sch": exp_sch,
            "deck": deck,
            "deck_size": len(deck),
        })
    return results


# ════════════════════════════════════════════════════════════════════
# Augment computation for a deck
# ════════════════════════════════════════════════════════════════════

def compute_deck_augment(deck, set_comprehensive):
    """Compute avg augment per card for a deck using comprehensive set data."""
    deck_size = len(deck)
    if deck_size == 0:
        return 0, 0

    total_comp = 0.0
    total_base = 0.0

    for s in deck["set_code"].unique():
        sc = set_comprehensive.get(s)
        n_in_deck = len(deck[deck["set_code"] == s])

        if sc is None:
            # Set not in encounter_data — count boost icons directly
            aug = deck[deck["set_code"] == s]["boost"].fillna(0).sum()
            total_comp += aug
            total_base += aug
        else:
            frac = n_in_deck / sc["n_cards"] if sc["n_cards"] > 0 else 0
            total_comp += sc["total_comprehensive"] * frac
            total_base += encounter_data.get(s, {}).get("total_augment_value", 0) * frac

    return total_comp / deck_size, total_base / deck_size


# ════════════════════════════════════════════════════════════════════
# Main
# ════════════════════════════════════════════════════════════════════

print("Computing per-card hidden augment values...")
per_card, set_meta = compute_set_hidden_augments(cards)
print(f"  {len(per_card)} encounter sets")

# Per-set comprehensive augment
set_comprehensive = {}
for set_code, sd in encounter_data.items():
    breakdown = sd.get("card_breakdown", {})
    n = sd.get("total_individual_cards", 0)
    tc = sum(
        per_card.get(set_code, {}).get(cn, {}).get("effective", info.get("augment_each", 0)) * info.get("count", 1)
        for cn, info in breakdown.items()
    )
    set_comprehensive[set_code] = {
        "total_comprehensive": round(tc, 2),
        "n_cards": n,
        "avg_comprehensive": round(tc / n, 4) if n > 0 else 0,
    }

slug_map = build_slug_map(cards)
results = []

# ── Regular scenarios ──
seen_ids = set()
for _, scen in scenario.iterrows():
    # Skip multi-deck (handled separately)
    if getattr(scen, "multi_deck", False):
        continue

    scenario_id = scen.scenario_id
    villain_name = scen.get("name", scenario_id)

    # Skip duplicates (some scenario_ids appear multiple times, e.g. registration)
    if scenario_id in seen_ids:
        continue
    seen_ids.add(scenario_id)

    std_atk, std_sch, exp_atk, exp_sch = get_villain_base_stats(cards, scenario_id)
    if std_atk is None:
        continue  # no villain cards (registration, resistance, etc.)

    row = {
        "Name": villain_name,
        "scenario_id": scenario_id,
        "base_ATK_std": round(std_atk, 3),
        "base_SCH_std": round(std_sch, 3),
        "base_ATK_exp": round(exp_atk, 3),
        "base_SCH_exp": round(exp_sch, 3),
    }

    for mode, mode_base_atk, mode_base_sch in [
        ("standard", std_atk, std_sch),
        ("expert", exp_atk, exp_sch),
    ]:
        deck = build_deck(cards, scen, slug_map, mode=mode)
        if deck is None or len(deck) == 0:
            row[f"{mode}_deck_size"] = 0
            row[f"{mode}_avg_aug"] = 0
            row[f"{mode}_exp_ATK"] = round(mode_base_atk, 3)
            row[f"{mode}_exp_SCH"] = round(mode_base_sch, 3)
            continue

        aug_comp, aug_base = compute_deck_augment(deck, set_comprehensive)

        row[f"{mode}_deck_size"] = len(deck)
        row[f"{mode}_avg_aug_base"] = round(aug_base, 4)
        row[f"{mode}_avg_aug"] = round(aug_comp, 4)
        row[f"{mode}_hidden_aug"] = round(aug_comp - aug_base, 4)
        row[f"{mode}_exp_ATK"] = round(mode_base_atk + aug_comp, 3)
        row[f"{mode}_exp_SCH"] = round(mode_base_sch + aug_comp, 3)

    results.append(row)

# ── Wrecking Crew sub-villains ──
wc_entries = build_wrecking_crew_decks(cards)
for entry in wc_entries:
    aug_comp, aug_base = compute_deck_augment(entry["deck"], set_comprehensive)
    # Wrecking Crew: standalone decks, no standard/expert modules
    # But base stats differ by mode (stage weighting)
    results.append({
        "Name": entry["name"],
        "scenario_id": entry["scenario_id"],
        "base_ATK_std": round(entry["std_atk"], 3),
        "base_SCH_std": round(entry["std_sch"], 3),
        "base_ATK_exp": round(entry["exp_atk"], 3),
        "base_SCH_exp": round(entry["exp_sch"], 3),
        "standard_deck_size": entry["deck_size"],
        "standard_avg_aug_base": round(aug_base, 4),
        "standard_avg_aug": round(aug_comp, 4),
        "standard_hidden_aug": round(aug_comp - aug_base, 4),
        "standard_exp_ATK": round(entry["std_atk"] + aug_comp, 3),
        "standard_exp_SCH": round(entry["std_sch"] + aug_comp, 3),
        "expert_deck_size": entry["deck_size"],
        "expert_avg_aug_base": round(aug_base, 4),
        "expert_avg_aug": round(aug_comp, 4),
        "expert_hidden_aug": round(aug_comp - aug_base, 4),
        "expert_exp_ATK": round(entry["exp_atk"] + aug_comp, 3),
        "expert_exp_SCH": round(entry["exp_sch"] + aug_comp, 3),
    })

df = pd.DataFrame(results)

# ── Summary ──
n_std = df["standard_deck_size"].notna().sum()
n_exp = df["expert_deck_size"].notna().sum()

print(f"\n{'='*72}")
print(f"COMPREHENSIVE VILLAIN STATS — {len(df)} villains")
print(f"{'='*75}")
print(f"  Standard (villain + standard + modulars): {n_std} villains")
print(f"  Expert   (villain + standard + expert + modulars): {n_exp} villains")
print(f"  Wrecking Crew sub-villains: {len(wc_entries)} (same deck both modes)")

for mode in ("standard", "expert"):
    col_atk = f"{mode}_exp_ATK"
    col_sch = f"{mode}_exp_SCH"
    col_aug = f"{mode}_avg_aug"
    col_hidden = f"{mode}_hidden_aug"
    col_deck = f"{mode}_deck_size"
    col_base_atk = f"base_ATK_{'std' if mode == 'standard' else 'exp'}"
    col_base_sch = f"base_SCH_{'std' if mode == 'standard' else 'exp'}"
    valid = df[df[col_atk].notna()]

    print(f"\n-- {mode.upper()} MODE --")
    print(f"  Avg Expected ATK:   {valid[col_atk].mean():.3f}  (range {valid[col_atk].min():.3f} - {valid[col_atk].max():.3f})")
    print(f"  Avg Expected SCH:   {valid[col_sch].mean():.3f}  (range {valid[col_sch].min():.3f} - {valid[col_sch].max():.3f})")
    print(f"  Avg base ATK:       {valid[col_base_atk].mean():.3f}")
    print(f"  Avg base SCH:       {valid[col_base_sch].mean():.3f}")
    print(f"  Avg augment/card:   {valid[col_aug].mean():.4f}")
    print(f"  Avg hidden aug/card:{valid[col_hidden].mean():.4f}")
    print(f"  Avg deck size:      {valid[col_deck].mean():.1f}")

    print(f"\n  Top 5 by ATK:")
    for _, r in valid.nlargest(5, col_atk).iterrows():
        print(f"    {r['Name']:32s} ATK={r[col_atk]:.3f}  SCH={r[col_sch]:.3f}  aug={r[col_aug]:.3f}  deck={int(r[col_deck])}")

    print(f"  Top 5 by SCH:")
    for _, r in valid.nlargest(5, col_sch).iterrows():
        print(f"    {r['Name']:32s} SCH={r[col_sch]:.3f}  ATK={r[col_atk]:.3f}  aug={r[col_aug]:.3f}  deck={int(r[col_deck])}")

# ── Comparison ──
print(f"\n-- COMPARISON --")
print(f"  Old model (DMG_expert=3.290, SCH_expert=1.130)")
print(f"  New Standard ATK: {df['standard_exp_ATK'].mean():.3f}  SCH: {df['standard_exp_SCH'].mean():.3f}")
print(f"  New Expert   ATK: {df['expert_exp_ATK'].mean():.3f}  SCH: {df['expert_exp_SCH'].mean():.3f}")
print(f"  Base ATK  (std avg): {df['base_ATK_std'].mean():.3f}  (exp avg): {df['base_ATK_exp'].mean():.3f}")
print(f"  Base SCH  (std avg): {df['base_SCH_std'].mean():.3f}  (exp avg): {df['base_SCH_exp'].mean():.3f}")

# ── Save ──
out = DATA / "villain_stats_comprehensive.csv"
df.to_csv(out, index=False)
print(f"\nSaved to {out}")
print(f"Columns ({len(df.columns)}): {list(df.columns)}")

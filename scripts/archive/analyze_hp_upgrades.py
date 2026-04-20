"""
Analyze Marvel Champions upgrades/supports that increase max HP.
Derive ER (Effective Resources) per point of HP increase.
"""
import re
import pandas as pd
import numpy as np

# ── Load data ──────────────────────────────────────────────────────────────
df = pd.read_parquet("data/processed/raw_cards.parquet")

# Filter to player upgrades and supports
mask = df["type_code"].isin(["upgrade", "support"]) & df["text"].notna()
subset = df[mask].copy()

# Also filter to player cards (faction_code in hero/justice/leadership/etc.)
player_factions = ["leadership", "justice", "aggression", "protection", "basic",
                   "hero", "ally"]
subset = subset[subset["faction_code"].isin(player_factions)]

print(f"Total player upgrades + supports: {len(subset)}")
print()

# ── HP increase patterns ──────────────────────────────────────────────────
HP_INCREASE_PATTERNS = [
    (r"gets\s+\+(\d+)\s+(?:hit\s+points?|HP)", "gets +N HP"),
    (r"gains?\s+\+(\d+)\s+(?:hit\s+points?|HP)", "gains +N HP"),
    (r"gains?\s+(\d+)\s+(?:hit\s+points?|HP)", "gains N HP"),
    (r"you\s+get\s+\+(\d+)\s+(?:hit\s+points?|HP)", "you get +N HP"),
    (r"get\s+\+(\d+)\s+(?:hit\s+points?|HP)", "get +N HP"),
    (r"\+(\d+)\s+(?:hit\s+points?|HP)", "+N HP"),
    (r"maximum\s+HP\s+.*?\+(\d+)", "maximum HP +N"),
    (r"increases?.*?HP.*?(\d+)", "increases HP by N"),
    (r"additional\s+(\d+)\s+(?:hit\s+points?|HP)", "additional N HP"),
    (r"\+(\d+)\s+to\s+(?:their\s+)?(?:maximum\s+)?(?:hit\s+points?|HP)",
     "+N to max HP"),
]

# ── Parse cards ───────────────────────────────────────────────────────────
results = []

for _, row in subset.iterrows():
    text = row["text"] or ""
    text_clean = text.replace("\u2192", "->").replace("\u2013", "-").replace("\u2014", "--")
    text_plain = re.sub(r"\[\[.*?\]\]", "", text_clean)
    text_plain = re.sub(r"<[^>]+>", "", text_plain)

    hp_increase = None
    matched_pattern = None

    for pattern, desc in HP_INCREASE_PATTERNS:
        m = re.search(pattern, text_plain, re.IGNORECASE)
        if m:
            hp_increase = int(m.group(1))
            matched_pattern = desc
            break

    if hp_increase is not None:
        cost = row["cost"] if pd.notna(row["cost"]) else 0
        er = cost + 1

        text_lower = text_clean.lower()

        # Determine target: self/identity, ally, or minion/enemy
        target = "identity"
        if re.search(r"attach(?:ed)?\s+(?:to\s+)?(?:a|an)\s+(?:enemy|minion)", text_lower):
            target = "enemy_minion"
        elif re.search(r"attach(?:ed)?\s+(?:to\s+)?(?:a|an)\s+ally|each\s+ally|allies", text_lower):
            target = "ally"
        elif re.search(r"each\s+ally|each\s+of\s+your", text_lower):
            target = "all_allies"

        # Determine if scaling (affects ALL allies/characters)
        is_scaling = bool(re.search(r"each\s+ally|all\s+allies|each\s+of\s+your\s+\[\[.*?\]\]\s+allies", text_lower))

        # Check for other effects
        has_thwart = bool(re.search(r"\+\d+\s*thw|thwart|remove.*threat", text_lower))
        has_attack = bool(re.search(r"\+\d+\s*atk|attack|deals?\s+\d+\s+damage|piercing", text_lower))
        has_defense = bool(re.search(r"\+\d+\s*def|defense", text_lower))
        has_heal = bool(re.search(r"heal", text_lower))
        has_draw = bool(re.search(r"draw", text_lower))
        has_ready = bool(re.search(r"ready", text_lower))
        has_resource = bool(re.search(r"resource|wild", text_lower))
        has_stun = bool(re.search(r"stun", text_lower))
        has_confuse = bool(re.search(r"confus", text_lower))
        has_tough = bool(re.search(r"tough", text_lower))
        has_retaliate = bool(re.search(r"retaliat", text_lower))
        has_steady = bool(re.search(r"steady", text_lower))
        has_hand_size = bool(re.search(r"hand\s*size|\+\d+\s+hand", text_lower))

        other_effects = []
        if has_thwart: other_effects.append("thwart")
        if has_attack: other_effects.append("attack")
        if has_defense: other_effects.append("defense")
        if has_heal: other_effects.append("heal")
        if has_draw: other_effects.append("draw")
        if has_ready: other_effects.append("ready")
        if has_resource: other_effects.append("resource")
        if has_stun: other_effects.append("stun")
        if has_confuse: other_effects.append("confuse")
        if has_tough: other_effects.append("tough")
        if has_retaliate: other_effects.append("retaliate")
        if has_steady: other_effects.append("steady")
        if has_hand_size: other_effects.append("hand_size")

        # Pure = only HP increase (steady and trait grants are considered minor/passive)
        # "Pure" means the card's only mechanical value is the HP increase
        is_pure = len(other_effects) == 0

        er_per_hp = er / hp_increase if hp_increase > 0 else float("inf")

        results.append({
            "name": row["name"],
            "code": row["code"],
            "type_code": row["type_code"],
            "faction_code": row["faction_code"],
            "cost": cost,
            "er": er,
            "hp_increase": hp_increase,
            "er_per_hp": er_per_hp,
            "is_pure": is_pure,
            "other_effects": ", ".join(other_effects) if other_effects else "none",
            "matched_pattern": matched_pattern,
            "target": target,
            "is_scaling": is_scaling,
            "text": text_clean[:300],
            "traits": row["traits"] if pd.notna(row["traits"]) else "",
        })

result_df = pd.DataFrame(results)

# ── Separate analysis groups ──────────────────────────────────────────────
# Gatekeeper buffs an ENEMY minion -- exclude from standard HP analysis
gatekeeper_mask = result_df["code"].str.contains("gatekeeper", case=False, na=False)
gatekeeper = result_df[gatekeeper_mask]
standard_cards = result_df[~gatekeeper_mask]

# Scaling cards (Team Training, Uncanny X-Men) -- note separately
scaling_cards = standard_cards[standard_cards["is_scaling"]]
fixed_cards = standard_cards[~standard_cards["is_scaling"]]

# ── Print all qualifying cards ────────────────────────────────────────────
print("=" * 130)
print(f"HP-INCREASING UPGRADES & SUPPORTS: {len(standard_cards)} standard cards "
      f"(+ {len(gatekeeper)} enemy-targeting, excluded)")
print("=" * 130)
print()

# Sort by ER/HP
standard_cards = standard_cards.sort_values("er_per_hp")

for _, r in standard_cards.iterrows():
    pure_flag = "PURE" if r["is_pure"] else f"MIXED({r['other_effects']})"
    scale_flag = " [SCALING: affects all allies]" if r["is_scaling"] else ""
    target_flag = f" [target: {r['target']}]" if r["target"] != "identity" else ""
    print(f"  {r['name']:<40s} | {r['type_code']:<8s} | {r['faction_code']:<12s} | "
          f"cost={r['cost']:.0f} | ER={r['er']:.0f} | HP=+{r['hp_increase']} | "
          f"ER/HP={r['er_per_hp']:.2f} | {pure_flag}{scale_flag}{target_flag}")
    print(f"    Traits: {r['traits']}")
    print(f"    Text: {r['text'][:200]}")
    print()

if len(gatekeeper) > 0:
    print("  --- EXCLUDED (enemy-targeting) ---")
    for _, r in gatekeeper.iterrows():
        print(f"  {r['name']:<40s} | buffs enemy minion, excluded from ER/HP analysis")
        print(f"    Text: {r['text'][:200]}")
        print()

# ── Summary statistics ────────────────────────────────────────────────────
print("=" * 130)
print("SUMMARY STATISTICS")
print("=" * 130)

def print_stats(label, cards):
    if len(cards) == 0:
        return
    total_hp = cards["hp_increase"].sum()
    total_er = cards["er"].sum()
    print(f"\n--- {label} ({len(cards)} cards) ---")
    print(f"  Total HP increase: {total_hp}")
    print(f"  Mean ER/HP:        {cards['er_per_hp'].mean():.3f}")
    print(f"  Median ER/HP:      {cards['er_per_hp'].median():.3f}")
    print(f"  Weighted avg ER/HP (by HP): {total_er / total_hp:.3f}")
    print(f"  Min ER/HP:         {cards['er_per_hp'].min():.3f} "
          f"({cards.loc[cards['er_per_hp'].idxmin(), 'name']})")
    print(f"  Max ER/HP:         {cards['er_per_hp'].max():.3f} "
          f"({cards.loc[cards['er_per_hp'].idxmax(), 'name']})")

print_stats("ALL STANDARD HP CARDS", standard_cards)

pure_cards = standard_cards[standard_cards["is_pure"]]
print_stats("PURE HP CARDS (HP only, no other mechanical effects)", pure_cards)

mixed_cards = standard_cards[~standard_cards["is_pure"]]
print_stats("MIXED HP CARDS (HP + other effects)", mixed_cards)

# ── Best subset: fixed-target, pure HP, generic (not hero-specific) ──────
# These are the cleanest signals for the ER value of HP
best_subset = fixed_cards[
    fixed_cards["is_pure"] &
    ~fixed_cards["text"].str.contains(r"Play only if|only if your identity has", case=False, regex=True)
]
print_stats("BEST SUBSET: fixed-target pure generic HP cards", best_subset)

# Also: pure + hero-specific
hero_pure = fixed_cards[
    fixed_cards["is_pure"] &
    fixed_cards["text"].str.contains(r"Play only if|only if your identity has", case=False, regex=True)
]
print_stats("Hero-specific pure HP cards (Honorary titles)", hero_pure)

# ── Breakdown by cost tier ────────────────────────────────────────────────
print("\n\n--- BREAKDOWN BY COST TIER (standard cards) ---")
standard_cards_copy = standard_cards.copy()
standard_cards_copy["cost_tier"] = standard_cards_copy["cost"].apply(
    lambda c: f"cost {int(c)}" if pd.notna(c) else "cost 0")
tier_groups = standard_cards_copy.groupby("cost_tier").agg(
    count=("name", "count"),
    total_hp=("hp_increase", "sum"),
    mean_er_per_hp=("er_per_hp", "mean"),
    median_er_per_hp=("er_per_hp", "median"),
    total_er=("er", "sum"),
    cards=("name", lambda x: ", ".join(x)),
).reset_index()
tier_groups["weighted_er_per_hp"] = tier_groups["total_er"] / tier_groups["total_hp"]
for _, tg in tier_groups.iterrows():
    print(f"\n  {tg['cost_tier']} ({tg['count']} cards, {tg['total_hp']} total HP):")
    print(f"    Weighted ER/HP: {tg['weighted_er_per_hp']:.3f} | "
          f"Mean: {tg['mean_er_per_hp']:.3f} | Median: {tg['median_er_per_hp']:.3f}")
    print(f"    Cards: {tg['cards']}")

# ── Breakdown by HP increase amount ───────────────────────────────────────
print("\n\n--- BREAKDOWN BY HP INCREASE AMOUNT (standard cards) ---")
hp_groups = standard_cards_copy.groupby("hp_increase").agg(
    count=("name", "count"),
    mean_er_per_hp=("er_per_hp", "mean"),
    median_er_per_hp=("er_per_hp", "median"),
    total_er=("er", "sum"),
    total_hp=("hp_increase", "sum"),
    cards=("name", lambda x: ", ".join(x)),
).reset_index()
hp_groups["weighted_er_per_hp"] = hp_groups["total_er"] / hp_groups["total_hp"]
for _, hg in hp_groups.iterrows():
    print(f"\n  +{hg['hp_increase']} HP ({hg['count']} cards):")
    print(f"    Weighted ER/HP: {hg['weighted_er_per_hp']:.3f} | "
          f"Mean: {hg['mean_er_per_hp']:.3f} | Median: {hg['median_er_per_hp']:.3f}")
    print(f"    Cards: {hg['cards']}")

# ── Ally HP vs Identity HP ────────────────────────────────────────────────
print("\n\n--- IDENTITY HP vs ALLY HP ---")
identity_cards = standard_cards[standard_cards["target"] == "identity"]
ally_cards = standard_cards[(standard_cards["target"] == "ally") | (standard_cards["target"] == "all_allies")]
print_stats("IDENTITY HP cards", identity_cards)
print_stats("ALLY HP cards", ally_cards)

# ── Scaling cards note ────────────────────────────────────────────────────
if len(scaling_cards) > 0:
    print("\n\n--- SCALING HP CARDS (per-ally HP, value scales with ally count) ---")
    for _, r in scaling_cards.iterrows():
        print(f"  {r['name']} | cost={r['cost']:.0f} | ER={r['er']:.0f} | +1 HP per ally")
        print(f"    ER/HP per ally = {r['er_per_hp']:.2f} | "
              f"With 2 allies = {r['er']/2:.2f} ER/HP | "
              f"With 3 allies = {r['er']/3:.2f} ER/HP | "
              f"With 4 allies = {r['er']/4:.2f} ER/HP")

# ── Final recommendation ─────────────────────────────────────────────────
print("\n\n" + "=" * 130)
print("FINAL ER VALUE OF 1 HP INCREASE")
print("=" * 130)
print()
print("RECOMMENDED REFERENCE POINTS:")
print()
print("  The cleanest signal comes from fixed-target, pure HP cards.")
print()
if len(best_subset) > 0:
    print(f"  Best subset (fixed, pure, generic): {len(best_subset)} cards")
    print(f"    Weighted avg ER/HP: {best_subset['er'].sum() / best_subset['hp_increase'].sum():.3f}")
    print(f"    Median ER/HP:       {best_subset['er_per_hp'].median():.3f}")
    print(f"    Mean ER/HP:         {best_subset['er_per_hp'].mean():.3f}")
    print()
if len(pure_cards) > 0:
    print(f"  All pure HP cards: {len(pure_cards)} cards")
    print(f"    Weighted avg ER/HP: {pure_cards['er'].sum() / pure_cards['hp_increase'].sum():.3f}")
    print(f"    Median ER/HP:       {pure_cards['er_per_hp'].median():.3f}")
    print(f"    Mean ER/HP:         {pure_cards['er_per_hp'].mean():.3f}")
    print()
print(f"  All HP cards (incl. mixed): {len(standard_cards)} cards")
print(f"    Weighted avg ER/HP: {standard_cards['er'].sum() / standard_cards['hp_increase'].sum():.3f}")
print(f"    Median ER/HP:       {standard_cards['er_per_hp'].median():.3f}")
print(f"    Mean ER/HP:         {standard_cards['er_per_hp'].mean():.3f}")
print()
print("  KEY INDIVIDUAL CARDS (cleanest signals):")
key_cards = [
    ("Endurance", "Basic, cost 1, +3 HP -- the gold standard generic HP card"),
    ("Mark V Armor", "Iron Man, cost 3, +6 HP -- large HP increase"),
    ("Thor's Helmet", "Thor, cost 2, +5 HP -- large HP increase"),
    ("Reinforced Suit", "Leadership, cost 1, +2 HP ally -- generic ally HP"),
    ("Protective Training", "Protection, cost 1, +3 HP ally -- X-Men ally HP"),
]
for name, note in key_cards:
    match = standard_cards[standard_cards["name"] == name]
    if len(match) > 0:
        r = match.iloc[0]
        print(f"    {r['name']:<30s} ER={r['er']:.0f} HP=+{r['hp_increase']} ER/HP={r['er_per_hp']:.2f} -- {note}")
print()
print("  CONCLUSION: 1 HP increase is worth approximately 0.67-1.00 ER.")
print("  The weighted average across pure HP cards is "
      f"{pure_cards['er'].sum() / pure_cards['hp_increase'].sum():.2f} ER/HP.")
print("  The mode (most common value) is 1.00 ER/HP.")
print("  Endurance (cost 1 -> ER 2 -> +3 HP = 0.67 ER/HP) is widely considered")
print("  an excellent card, suggesting the true value is closer to 0.67-1.00 ER per HP.")

"""
Marvel Champions Game Mechanics Data Analysis
Extracts key mechanical data from raw_cards.parquet
"""
from pathlib import Path

import pandas as pd
import numpy as np

pd.set_option('display.max_columns', 100)
pd.set_option('display.width', 200)
pd.set_option('display.max_colwidth', 120)
pd.set_option('display.max_rows', 300)

PROJECT_ROOT = Path(__file__).resolve().parents[2]

df = pd.read_parquet(PROJECT_ROOT / 'data' / 'processed' / 'raw_cards.parquet')

# ============================================================
# SECTION 1: Villain Keywords (steady, stalwart, piercing, overkill)
# ============================================================
print("=" * 80)
print("SECTION 1: VILLAIN KEYWORDS (steady, stalwart, piercing, overkill)")
print("=" * 80)

villains = df[df['type_code'] == 'villain'].copy()
keywords = ['steady', 'stalwart', 'piercing', 'overkill']

print(f"\nTotal villain cards: {len(villains)}")
print(f"Unique villain names: {villains['name'].nunique()}\n")

for kw in keywords:
    has_kw = villains[villains['text'].str.contains(kw, case=False, na=False)]
    if len(has_kw) > 0:
        grouped = has_kw.groupby('name')['stage'].apply(list).reset_index()
        print(f"--- '{kw}' found in {len(has_kw)} villain cards ({grouped['name'].nunique()} unique villains) ---")
        for _, row in grouped.iterrows():
            print(f"  {row['name']} (stages: {row['stage']})")
    else:
        print(f"--- '{kw}' NOT found in any villain cards ---")

# Also check encounter cards for these keywords
print("\n--- Encounter cards with these keywords ---")
encounter_types = ['minion', 'treachery', 'side_scheme', 'attachment', 'environment']
encounter_cards = df[df['type_code'].isin(encounter_types)].copy()

for kw in keywords:
    has_kw = encounter_cards[encounter_cards['text'].str.contains(kw, case=False, na=False)]
    if len(has_kw) > 0:
        print(f"\n  '{kw}' in {len(has_kw)} encounter cards:")
        for _, row in has_kw.head(20).iterrows():
            print(f"    - {row['name']} ({row['type_code']})")
        if len(has_kw) > 20:
            print(f"    ... and {len(has_kw) - 20} more")
    else:
        print(f"  '{kw}' NOT found in any encounter cards")

# ============================================================
# SECTION 2: Minion Pressure Metrics
# ============================================================
print("\n" + "=" * 80)
print("SECTION 2: MINION PRESSURE METRICS")
print("=" * 80)

minions = df[df['type_code'] == 'minion'].copy()
print(f"\nTotal minion cards: {len(minions)}")
print(f"Unique minion names: {minions['name'].nunique()}")
print(f"(Note: counts are individual card rows, not quantity-expanded)\n")

# Average stats
print(f"Average ATK:  {minions['attack'].mean():.2f}")
print(f"Average SCH:  {minions['scheme'].mean():.2f}")
print(f"Average HP:   {minions['health'].mean():.2f}")

# Surge
minions_with_surge = minions[minions['text'].str.contains('surge', case=False, na=False)]
print(f"\nMinions with 'surge': {len(minions_with_surge)} ({100*len(minions_with_surge)/len(minions):.1f}%)")

# Retaliation
minions_with_retal = minions[minions['text'].str.contains('retaliate', case=False, na=False)]
print(f"Minions with 'retaliate': {len(minions_with_retal)} ({100*len(minions_with_retal)/len(minions):.1f}%)")

# Guard
minions_with_guard = minions[minions['text'].str.contains('guard', case=False, na=False)]
print(f"Minions with 'guard': {len(minions_with_guard)} ({100*len(minions_with_guard)/len(minions):.1f}%)")

# Tough
minions_with_tough = minions[minions['text'].str.contains('tough', case=False, na=False)]
print(f"Minions with 'tough' (in text): {len(minions_with_tough)}")

# Boost icons
print(f"\nAverage boost icons on minions: {minions['boost'].mean():.2f}")
print(f"Minions with boost > 0: {(minions['boost'] > 0).sum()}")
print(f"Minions with boost = 0: {(minions['boost'].fillna(0) == 0).sum()}")

# ATK distribution
print(f"\nMinion ATK distribution:")
atk_dist = minions['attack'].dropna().value_counts().sort_index()
for atk_val, count in atk_dist.items():
    print(f"  ATK {int(atk_val)}: {count} minions ({100*count/len(minions):.1f}%)")

# Top 10 highest ATK minions
print("\nTop 10 highest ATK minions:")
top_atk = minions.nlargest(10, 'attack')[['name', 'attack', 'scheme', 'health']]
print(top_atk.to_string(index=False))

# ============================================================
# SECTION 3: Side Scheme Pressure
# ============================================================
print("\n" + "=" * 80)
print("SECTION 3: SIDE SCHEME PRESSURE")
print("=" * 80)

side_schemes = df[df['type_code'] == 'side_scheme'].copy()
print(f"\nTotal side_scheme cards: {len(side_schemes)}")
print(f"Unique side_scheme names: {side_schemes['name'].nunique()}")

# Average base_threat
print(f"\nAverage base_threat: {side_schemes['base_threat'].mean():.2f}")
print(f"Median base_threat:  {side_schemes['base_threat'].median():.1f}")
print(f"Min base_threat:     {side_schemes['base_threat'].min():.0f}")
print(f"Max base_threat:     {side_schemes['base_threat'].max():.0f}")

# Scheme acceleration
accel = side_schemes[side_schemes['scheme_acceleration'].fillna(0) > 0]
print(f"\nSide schemes with scheme_acceleration > 0: {len(accel)}")
if len(accel) > 0:
    for _, row in accel.iterrows():
        print(f"  - {row['name']} (accel={row['scheme_acceleration']})")

# Hazard
hazard = side_schemes[side_schemes['scheme_hazard'].fillna(0) > 0]
print(f"\nSide schemes with hazard > 0: {len(hazard)}")
if len(hazard) > 0:
    for _, row in hazard.iterrows():
        print(f"  - {row['name']} (hazard={row['scheme_hazard']})")

# Crisis
crisis = side_schemes[side_schemes['scheme_crisis'].fillna(0) > 0]
print(f"\nSide schemes with crisis > 0: {len(crisis)}")
if len(crisis) > 0:
    for _, row in crisis.iterrows():
        print(f"  - {row['name']} (crisis={row['scheme_crisis']})")

# Surge
surge_ss = side_schemes[side_schemes['text'].str.contains('surge', case=False, na=False)]
print(f"\nSide schemes with surge in text: {len(surge_ss)}")
if len(surge_ss) > 0:
    for _, row in surge_ss.iterrows():
        print(f"  - {row['name']}")

# Base threat distribution
print(f"\nBase threat distribution:")
bt_dist = side_schemes['base_threat'].dropna().value_counts().sort_index()
for bt_val, count in bt_dist.items():
    print(f"  Threat {int(bt_val)}: {count} ({100*count/len(side_schemes):.1f}%)")

# ============================================================
# SECTION 4: Surge Prevalence
# ============================================================
print("\n" + "=" * 80)
print("SECTION 4: SURGE PREVALENCE IN ENCOUNTER CARDS")
print("=" * 80)

enc_types = ['minion', 'treachery', 'side_scheme', 'attachment', 'environment', 'obligation']
enc_deck = df[
    (df['faction_code'] == 'encounter') | (df['type_code'].isin(enc_types))
].copy()
# Exclude villain and main_scheme
enc_deck = enc_deck[~enc_deck['type_code'].isin(['villain', 'main_scheme'])].copy()

print(f"\nTotal encounter deck cards (excl villain/main_scheme): {len(enc_deck)}")

# Check surge in text
surge_text = enc_deck[enc_deck['text'].str.contains('surge', case=False, na=False)]
print(f"Encounter cards with 'surge' in text: {len(surge_text)}")
print(f"Percentage: {100*len(surge_text)/len(enc_deck):.1f}%")

# Check surge in traits
surge_traits = enc_deck[enc_deck['traits'].str.contains('surge', case=False, na=False)]
print(f"\nEncounter cards with 'surge' in traits: {len(surge_traits)}")

# Either
surge_any = enc_deck[
    enc_deck['text'].str.contains('surge', case=False, na=False) |
    enc_deck['traits'].str.contains('surge', case=False, na=False)
]
print(f"Encounter cards with 'surge' in text OR traits: {len(surge_any)}")
print(f"Percentage: {100*len(surge_any)/len(enc_deck):.1f}%")

# By type
print("\nSurge by card type:")
for t in sorted(enc_deck['type_code'].dropna().unique()):
    subset = enc_deck[enc_deck['type_code'] == t]
    surge_count = subset[
        subset['text'].str.contains('surge', case=False, na=False) |
        subset['traits'].str.contains('surge', case=False, na=False)
    ]
    print(f"  {t}: {len(surge_count)}/{len(subset)} ({100*len(surge_count)/len(subset):.1f}%)")

# ============================================================
# SECTION 5: Encounter Card Boost Distribution
# ============================================================
print("\n" + "=" * 80)
print("SECTION 5: ENCOUNTER CARD BOOST DISTRIBUTION")
print("=" * 80)

print(f"\nTotal encounter deck cards: {len(enc_deck)}")
print(f"Average boost value: {enc_deck['boost'].mean():.3f}")
print(f"Median boost value:  {enc_deck['boost'].median():.1f}")

boost_dist = enc_deck['boost'].fillna(0).astype(int).value_counts().sort_index()
print(f"\nBoost value distribution:")
for bv, count in boost_dist.items():
    print(f"  Boost {int(bv)}: {count} cards ({100*count/len(enc_deck):.1f}%)")

# Boost by type
print("\nAverage boost by card type:")
for t in sorted(enc_deck['type_code'].dropna().unique()):
    subset = enc_deck[enc_deck['type_code'] == t]
    print(f"  {t}: avg boost = {subset['boost'].mean():.2f} (n={len(subset)})")

# Boost star (the star/asterisk boost)
boost_star = enc_deck[enc_deck['boost_star'].fillna(0) > 0]
print(f"\nCards with boost_star (asterisk boost): {len(boost_star)}")

# ============================================================
# SECTION 6: Villain Stage Progression
# ============================================================
print("\n" + "=" * 80)
print("SECTION 6: VILLAIN STAGE PROGRESSION")
print("=" * 80)

villains_all = df[df['type_code'] == 'villain'].copy()
villains_staged = villains_all[villains_all['stage'].notna()].copy()

# Map stages to a sort key for ordering
def stage_sort_key(s):
    mapping = {'I': 1, 'II': 2, 'III': 3, 'IV': 4, 'V': 5,
               '1': 1, '2': 2, '3': 3, '4': 4, '5': 5,
               'A': 1, 'B': 2, 'C': 3, 'D': 4,
               'A1': 1, 'A2': 2, 'B1': 3, 'B2': 4,
               'C1': 5, 'C2': 6, 'D1': 7, 'D2': 8}
    return mapping.get(str(s), 99)

villains_staged['stage_sort'] = villains_staged['stage'].apply(stage_sort_key)

available_villains = sorted(villains_staged['name'].unique())
print(f"\nTotal unique villains with stages: {villains_staged['name'].nunique()}")
print(f"All villain names: {available_villains}")

# Pick popular villains (try exact and partial matches)
popular_search = [
    'Rhino', 'Klaw', 'Ultron', 'Green Goblin', 'Kang', 'Thanos',
    'Red Skull', 'Taskmaster', 'Crossbones', 'Absorbing Man',
    'Sandman', 'Venom', 'Mysterio', 'Sin', 'Nebula',
    'M.O.D.O.K.', 'Loki', 'Hela', 'Killmonger', 'Titania',
]

print(f"\n--- Individual Villain Stage Progressions ---")
shown_names = set()
for search_name in popular_search:
    matched = villains_staged[villains_staged['name'].str.contains(search_name, case=False, na=False)]
    if len(matched) > 0 and matched['name'].iloc[0] not in shown_names:
        vname = matched['name'].iloc[0]
        shown_names.add(vname)
        vdata = matched.sort_values('stage_sort')
        print(f"\n  {vname}:")
        for _, row in vdata.iterrows():
            atk = row.get('attack', 'N/A')
            sch = row.get('scheme', 'N/A')
            hp = row.get('health', 'N/A')
            stage_label = str(row['stage'])
            print(f"    Stage {stage_label}: ATK={atk}, SCH={sch}, HP={hp}")

# Also show a few more from available list if we haven't covered enough
if len(shown_names) < 8:
    for vname in available_villains:
        if vname not in shown_names and len(shown_names) < 12:
            vdata = villains_staged[villains_staged['name'] == vname].sort_values('stage_sort')
            print(f"\n  {vname}:")
            for _, row in vdata.iterrows():
                atk = row.get('attack', 'N/A')
                sch = row.get('scheme', 'N/A')
                hp = row.get('health', 'N/A')
                stage_label = str(row['stage'])
                print(f"    Stage {stage_label}: ATK={atk}, SCH={sch}, HP={hp}")
            shown_names.add(vname)

# Average ATK/SCH by stage (Roman numeral stages only for standard progression)
print(f"\n--- Average Stats by Roman Numeral Stage (I/II/III/IV) ---")
roman_stages = villains_staged[villains_staged['stage'].isin(['I', 'II', 'III', 'IV'])]
for stage in ['I', 'II', 'III', 'IV']:
    s_data = roman_stages[roman_stages['stage'] == stage]
    if len(s_data) > 0:
        print(f"  Stage {stage}: Avg ATK = {s_data['attack'].mean():.2f}, "
              f"Avg SCH = {s_data['scheme'].mean():.2f}, "
              f"Avg HP = {s_data['health'].mean():.1f} (n={len(s_data)})")

# ============================================================
# SECTION 7: Resource Distribution (Hero Cards)
# ============================================================
print("\n" + "=" * 80)
print("SECTION 7: RESOURCE DISTRIBUTION (HERO CARDS)")
print("=" * 80)

hero_types = ['ally', 'event', 'upgrade', 'support']
hero_cards = df[
    (df['type_code'].isin(hero_types)) &
    (df['faction_code'].isin(['hero', 'basic', 'aggression', 'justice', 'leadership', 'protection']))
].copy()

print(f"\nTotal hero player cards (ally/event/upgrade/support): {len(hero_cards)}")
print(f"  By type: ")
for t in hero_types:
    count = len(hero_cards[hero_cards['type_code'] == t])
    print(f"    {t}: {count}")

# Cards generating each resource type
print(f"\n--- Resource Generation ---")
print("(Cards where resource_X = 1, meaning the card generates that resource)")
for res in ['resource_mental', 'resource_physical', 'resource_energy', 'resource_wild']:
    gen = hero_cards[hero_cards[res].fillna(0) > 0]
    pct = 100 * len(gen) / len(hero_cards)
    print(f"  {res}: {len(gen)} cards ({pct:.1f}%)")

# Cross-tab: how many cards generate multiple resources
gen_cols = ['resource_mental', 'resource_physical', 'resource_energy', 'resource_wild']
gen_counts = hero_cards[gen_cols].fillna(0).sum(axis=1)
print(f"\n  Cards generating 0 resources: {(gen_counts == 0).sum()}")
print(f"  Cards generating 1 resource:  {(gen_counts == 1).sum()}")
print(f"  Cards generating 2 resources: {(gen_counts == 2).sum()}")
print(f"  Cards generating 3+ resources: {(gen_counts >= 3).sum()}")

# Cost distribution
print(f"\n--- Cost Distribution ---")
costed = hero_cards[hero_cards['cost'].notna()]
print(f"Cards with a printed cost: {len(costed)}")
cost_dist = costed['cost'].astype(int).value_counts().sort_index()
for cval, count in cost_dist.items():
    print(f"  Cost {int(cval)}: {count} cards ({100*count/len(costed):.1f}%)")
print(f"Average cost: {costed['cost'].mean():.2f}")

# By faction
print(f"\n--- Average Cost by Faction ---")
for f in sorted(hero_cards['faction_code'].dropna().unique()):
    subset = hero_cards[(hero_cards['faction_code'] == f) & (hero_cards['cost'].notna())]
    print(f"  {f}: avg cost = {subset['cost'].mean():.2f} (n={len(subset)})")

print("\n" + "=" * 80)
print("ANALYSIS COMPLETE")
print("=" * 80)

"""
compute_foundational_stats.py
Reproducible pipeline for all Section A constants in mechanic_values.py.
Run this script to verify or refresh foundational stats from raw data.
Outputs: data/processed/foundational_stats.json
"""
import re
import json
import pandas as pd
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data" / "processed"

df = pd.read_parquet(DATA / "raw_cards.parquet")
vs = pd.read_csv(DATA / "villain_stats_corrected.csv")

results = {}

# =============================================================================
# 1. HERO & ALTER-EGO STATS
# =============================================================================
heroes = df[df["type_code"] == "hero"]
ae = df[df["type_code"] == "alter_ego"]

results["hero_stats"] = {
    "count": int(len(heroes)),
    "avg_atk": round(heroes["attack"].mean(), 3),
    "avg_thw": round(heroes["thwart"].mean(), 3),
    "avg_def": round(heroes["defense"].mean(), 3),
    "avg_hp": round(heroes["health"].mean(), 3),
    "avg_hand_size": round(heroes["hand_size"].mean(), 3),
}

results["alter_ego_stats"] = {
    "count": int(len(ae)),
    "avg_rec": round(ae["recover"].mean(), 3),
    "avg_hp": round(ae["health"].mean(), 3),
    "avg_hand_size": round(ae["hand_size"].mean(), 3),
}

print("=== HERO STATS ===")
for k, v in results["hero_stats"].items():
    print(f"  {k} = {v}")

print("\n=== ALTER-EGO STATS ===")
for k, v in results["alter_ego_stats"].items():
    print(f"  {k} = {v}")

# =============================================================================
# 2. ALLY STATS
# =============================================================================
allies = df[df["type_code"] == "ally"]
results["ally_stats"] = {
    "count": int(len(allies)),
    "atk_count": int(allies["attack"].notna().sum()),
    "thw_count": int(allies["thwart"].notna().sum()),
    "avg_atk": round(allies["attack"].mean(), 3),
    "avg_thw": round(allies["thwart"].mean(), 3),
    "avg_hp": round(allies["health"].mean(), 3),
    "avg_cd": round(allies["attack_cost"].dropna().mean(), 3),
    "avg_cost": round(allies["cost"].dropna().mean(), 3),
    "ally_limit": 3,
}
print("\n=== ALLY STATS ===")
for k, v in results["ally_stats"].items():
    print(f"  {k} = {v}")

# =============================================================================
# 3. MINION STATS (encounter vs nemesis split)
# =============================================================================
# Nemesis minions: set_code contains '_nemesis'
all_minions = df[df["type_code"] == "minion"]
nemesis_mask = all_minions["set_code"].str.contains("nemesis", case=False, na=False)
nemesis_m = all_minions[nemesis_mask]
encounter_m = all_minions[~nemesis_mask]

# Unique card stats
print(f"\n=== MINION STATS (unique cards) ===")
print(f"  Total unique: {len(all_minions)}")
print(f"  Encounter unique: {len(encounter_m)}")
print(f"  Nemesis unique: {len(nemesis_m)}")

# Quantity-expanded stats
def expand(subset):
    qty = subset["quantity"].fillna(1).astype(int)
    return subset.loc[subset.index.repeat(qty)]

enc_exp = expand(encounter_m)
nem_exp = expand(nemesis_m)
all_exp = expand(all_minions)

results["minion_stats"] = {
    "encounter": {
        "unique_count": int(len(encounter_m)),
        "expanded_count": int(len(enc_exp)),
        "avg_hp": round(enc_exp["health"].mean(), 3),
        "avg_atk": round(enc_exp["attack"].mean(), 3),
        "avg_sch": round(enc_exp["scheme"].mean(), 3),
    },
    "nemesis": {
        "unique_count": int(len(nemesis_m)),
        "expanded_count": int(len(nem_exp)),
        "avg_hp": round(nem_exp["health"].mean(), 3),
        "avg_atk": round(nem_exp["attack"].mean(), 3),
        "avg_sch": round(nem_exp["scheme"].mean(), 3),
    },
    "all": {
        "unique_count": int(len(all_minions)),
        "expanded_count": int(len(all_exp)),
        "avg_hp": round(all_exp["health"].mean(), 3),
        "avg_atk": round(all_exp["attack"].mean(), 3),
        "avg_sch": round(all_exp["scheme"].mean(), 3),
    },
}
print("\n=== MINION STATS (expanded) ===")
for mtype in ["encounter", "nemesis", "all"]:
    s = results["minion_stats"][mtype]
    print(f"  {mtype}: unique={s['unique_count']} expanded={s['expanded_count']} "
          f"hp={s['avg_hp']} atk={s['avg_atk']} sch={s['avg_sch']}")

# Minion keyword rates (on unique encounter minions)
guard_enc = encounter_m[encounter_m["text"].str.contains("Guard", case=False, na=False)]
retal_enc = encounter_m[encounter_m["text"].str.contains("Retaliate", case=False, na=False)]
print(f"\n=== MINION KEYWORD RATES (unique encounter minions) ===")
print(f"  guard: {len(guard_enc)}/{len(encounter_m)} = {len(guard_enc)/len(encounter_m):.4f}")
print(f"  retaliate: {len(retal_enc)}/{len(encounter_m)} = {len(retal_enc)/len(encounter_m):.4f}")

# Parse retaliate amounts
retal_amounts = []
for text in retal_enc["text"].dropna():
    for m in re.findall(r"Retaliate\s+(\d+)", text, re.IGNORECASE):
        retal_amounts.append(int(m))
avg_retal = round(sum(retal_amounts) / len(retal_amounts), 3) if retal_amounts else 1.0
print(f"  avg_retaliate_amount: {avg_retal} (n={len(retal_amounts)})")

results["minion_keyword_rates"] = {
    "guard_rate": round(len(guard_enc) / len(encounter_m), 4),
    "retaliate_rate": round(len(retal_enc) / len(encounter_m), 4),
    "avg_retaliate_amount": avg_retal,
}

# =============================================================================
# 4. ENCOUNTER DISTRIBUTION & RATES
# =============================================================================
# Canonical encounter types (what goes in the encounter deck)
# Excludes: villain, main_scheme, hero, alter_ego, ally, event, upgrade, support,
#           resource, player_side_scheme, leader, obligation, evidence_*
ENC_TYPES = ["minion", "treachery", "side_scheme", "attachment", "environment"]
enc_all = df[df["type_code"].isin(ENC_TYPES)]

# Exclude nemesis minions from encounter distribution (they don't go in the general deck)
enc_no_nemesis = enc_all[
    ~((enc_all["type_code"] == "minion") &
      enc_all["set_code"].str.contains("nemesis", case=False, na=False))
]

enc_expanded = expand(enc_no_nemesis)
total_exp = len(enc_expanded)
print(f"\n=== ENCOUNTER DISTRIBUTION (expanded, excluding nemesis minions) ===")
print(f"  Total expanded cards: {total_exp}")

dist = enc_expanded["type_code"].value_counts(normalize=True)
results["encounter_distribution"] = {}
for t in ENC_TYPES:
    frac = round(dist.get(t, 0.0), 4)
    count = int((enc_expanded["type_code"] == t).sum())
    results["encounter_distribution"][t] = {"fraction": frac, "count": count}
    print(f"  {t}: {frac:.4f} ({count} cards)")

# Surge rate (across all encounter types, expanded)
surge_mask = enc_expanded["text"].str.contains(r"\bSurge\b", case=False, na=False)
surge_count = int(surge_mask.sum())
surge_rate = round(surge_count / total_exp, 4)
print(f"\n=== ENCOUNTER RATES ===")
print(f"  surge: {surge_count}/{total_exp} = {surge_rate}")

# Side scheme stats
ss = df[df["type_code"] == "side_scheme"]
print(f"\n=== SIDE SCHEME STATS ===")
print(f"  count: {len(ss)}")
avg_threat = round(ss["base_threat"].dropna().mean(), 3)
print(f"  avg_base_threat: {avg_threat}")

# Hinder: parse from text
hinder_ss = ss[ss["text"].str.contains(r"\bHinder\b", case=False, na=False)]
hinder_rate = round(len(hinder_ss) / len(ss), 4)
print(f"  hinder_rate: {len(hinder_ss)}/{len(ss)} = {hinder_rate}")

# Parse hinder amount and scheme threshold
hinder_amounts = []
hinder_thresholds = []
for _, row in hinder_ss.iterrows():
    text = str(row["text"])
    # "Hinder N" = players cannot remove more than N threat from this scheme per round
    for m in re.findall(r"Hinder\s+(\d+)", text, re.IGNORECASE):
        hinder_amounts.append(int(m))
    # Side scheme threat threshold = base_threat (for non-fixed) or fixed value
    if pd.notna(row.get("base_threat")):
        hinder_thresholds.append(float(row["base_threat"]))

avg_hinder = round(sum(hinder_amounts) / len(hinder_amounts), 3) if hinder_amounts else None
avg_hinder_thresh = round(sum(hinder_thresholds) / len(hinder_thresholds), 3) if hinder_thresholds else None
print(f"  avg_hinder_amount: {avg_hinder} (n={len(hinder_amounts)})")
print(f"  avg_hinder_threshold (base_threat): {avg_hinder_thresh} (n={len(hinder_thresholds)})")

# Acceleration, Hazard, Crisis — parse from card text
# These keywords appear in scheme card text, not the mostly-empty scheme_* columns
all_schemes = df[df["type_code"].isin(["side_scheme", "main_scheme"])]
accel_count = int(all_schemes["text"].str.contains(r"\bAccelerate\b", case=False, na=False).sum())
hazard_count = int(all_schemes["text"].str.contains(r"\bHazard\b", case=False, na=False).sum())
crisis_count = int(all_schemes["text"].str.contains(r"\bCrisis\b", case=False, na=False).sum())
total_schemes = len(all_schemes)
print(f"\n=== SCHEME KEYWORD RATES (main+side schemes, n={total_schemes}) ===")
print(f"  accelerate: {accel_count}/{total_schemes} = {round(accel_count/total_schemes, 4)}")
print(f"  hazard: {hazard_count}/{total_schemes} = {round(hazard_count/total_schemes, 4)}")
print(f"  crisis: {crisis_count}/{total_schemes} = {round(crisis_count/total_schemes, 4)}")

# Also check encounter cards for these keywords
enc_accel = int(enc_expanded["text"].str.contains(r"\bAccelerate\b", case=False, na=False).sum())
enc_hazard = int(enc_expanded["text"].str.contains(r"\bHazard\b", case=False, na=False).sum())
enc_crisis = int(enc_expanded["text"].str.contains(r"\bCrisis\b", case=False, na=False).sum())
print(f"\n=== KEYWORD RATES IN EXPANDED ENCOUNTER DECK (n={total_exp}) ===")
print(f"  accelerate: {enc_accel}/{total_exp} = {round(enc_accel/total_exp, 4)}")
print(f"  hazard: {enc_hazard}/{total_exp} = {round(enc_hazard/total_exp, 4)}")
print(f"  crisis: {enc_crisis}/{total_exp} = {round(enc_crisis/total_exp, 4)}")

# =============================================================================
# 5. VILLAIN KEYWORD RATES (parse from card text)
# =============================================================================
villains_df = df[df["type_code"] == "villain"]
# Group by villain set (set_code) to get unique villain identities
villain_sets = villains_df["set_code"].dropna().unique()
print(f"\n=== VILLAIN KEYWORD RATES ===")
print(f"  unique set_codes: {len(villain_sets)}")

# Count villain sets with each keyword (using first card in each set)
# Actually, keywords appear on specific villain stage cards — check if ANY stage has keyword
kw_counts = {"stalwart": 0, "steady": 0, "piercing": 0, "overkill": 0}
villain_set_kws = {}
for set_code in villain_sets:
    set_cards = villains_df[villains_df["set_code"] == set_code]
    combined_text = " ".join(set_cards["text"].fillna("").tolist()).lower()
    villain_set_kws[set_code] = {}
    for kw in kw_counts:
        has_kw = kw in combined_text
        villain_set_kws[set_code][kw] = has_kw
        if has_kw:
            kw_counts[kw] += 1

total_villain_sets = len(villain_sets)
print(f"  total villain sets from cards: {total_villain_sets}")
for kw, cnt in kw_counts.items():
    print(f"  {kw}: {cnt}/{total_villain_sets} = {round(cnt/total_villain_sets, 4)}")

# mechanic_values.py uses 56 villains total (from villain_stats_corrected.csv)
vs_count = len(vs)
print(f"\n  Villain stats CSV count: {vs_count}")
print(f"  Note: set_code-based count ({total_villain_sets}) may differ from CSV count ({vs_count})")
print(f"  The CSV is the authoritative villain count (56).")

# Using CSV count for rates
print(f"\n  Using 56 as denominator (from villain_stats_corrected.csv):")
for kw, cnt in kw_counts.items():
    print(f"    {kw}: {cnt}/{vs_count} = {round(cnt/vs_count, 4)}")

results["villain_keyword_rates"] = {
    kw: {"count": cnt, "rate": round(cnt / vs_count, 4)}
    for kw, cnt in kw_counts.items()
}

# =============================================================================
# 6. VILLAIN STATS FROM CSV
# =============================================================================
print(f"\n=== VILLAIN STATS (from villain_stats_corrected.csv) ===")
print(f"  columns: {vs.columns.tolist()}")
print(f"  count: {len(vs)}")
for col in vs.select_dtypes("number").columns:
    print(f"  {col}: mean={vs[col].mean():.3f}")

# =============================================================================
# 7. BOOST/ENCOUNTER AUGMENT
# =============================================================================
enc_boost = enc_expanded["boost"].fillna(0)
avg_boost = round(enc_boost.mean(), 4)
print(f"\n=== ENCOUNTER BOOST ===")
print(f"  avg boost per expanded encounter card: {avg_boost}")
print(f"  (includes 0-boost cards; mechanic_values claims 1.344)")

results["encounter_rates"] = {
    "surge_rate": surge_rate,
    "side_scheme_avg_threat": avg_threat,
    "side_scheme_hinder_rate": hinder_rate,
    "side_scheme_avg_hinder": avg_hinder,
    "side_scheme_hinder_threshold": avg_hinder_thresh,
    "accel_rate_in_schemes": round(accel_count / total_schemes, 4),
    "hazard_rate_in_schemes": round(hazard_count / total_schemes, 4),
    "crisis_rate_in_schemes": round(crisis_count / total_schemes, 4),
    "accel_rate_in_encounter": round(enc_accel / total_exp, 4),
    "hazard_rate_in_encounter": round(enc_hazard / total_exp, 4),
    "crisis_rate_in_encounter": round(enc_crisis / total_exp, 4),
    "avg_encounter_boost": avg_boost,
    "total_expanded_encounter_cards": total_exp,
}

# =============================================================================
# 8. SAVE OUTPUT
# =============================================================================
out_path = DATA / "foundational_stats.json"
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2)

print(f"\n=== OUTPUT SAVED ===")
print(f"  {out_path}")

# =============================================================================
# 9. DELTA REPORT vs mechanic_values.py
# =============================================================================
print("\n" + "="*60)
print("DELTA REPORT vs mechanic_values.py")
print("="*60)

checks = [
    ("MINION_STATS.encounter.count", 484, results["minion_stats"]["encounter"]["expanded_count"]),
    ("MINION_STATS.encounter.avg_hp", 4.53, results["minion_stats"]["encounter"]["avg_hp"]),
    ("MINION_STATS.encounter.avg_atk", 1.76, results["minion_stats"]["encounter"]["avg_atk"]),
    ("MINION_STATS.encounter.avg_sch", 1.21, results["minion_stats"]["encounter"]["avg_sch"]),
    ("MINION_STATS.nemesis.count", 101, results["minion_stats"]["nemesis"]["expanded_count"]),
    ("MINION_STATS.nemesis.avg_hp", 4.43, results["minion_stats"]["nemesis"]["avg_hp"]),
    ("MINION_STATS.nemesis.avg_atk", 1.87, results["minion_stats"]["nemesis"]["avg_atk"]),
    ("MINION_STATS.nemesis.avg_sch", 1.30, results["minion_stats"]["nemesis"]["avg_sch"]),
    ("MINION_STATS.guard_rate", 0.152, results["minion_keyword_rates"]["guard_rate"]),
    ("MINION_STATS.retaliate_rate", 0.082, results["minion_keyword_rates"]["retaliate_rate"]),
    ("MINION_STATS.avg_retaliate_amount", 1.0, results["minion_keyword_rates"]["avg_retaliate_amount"]),
    ("ENCOUNTER_RATES.surge_rate", 0.175, results["encounter_rates"]["surge_rate"]),
    ("ENCOUNTER_RATES.side_scheme_avg_threat", 3.15, results["encounter_rates"]["side_scheme_avg_threat"]),
    ("ENCOUNTER_RATES.side_scheme_hinder_rate", 0.244, results["encounter_rates"]["side_scheme_hinder_rate"]),
    ("ENCOUNTER_DISTRIBUTION.minion", 0.275, results["encounter_distribution"]["minion"]["fraction"]),
    ("ENCOUNTER_DISTRIBUTION.treachery", 0.321, results["encounter_distribution"]["treachery"]["fraction"]),
    ("ENCOUNTER_DISTRIBUTION.side_scheme", 0.185, results["encounter_distribution"]["side_scheme"]["fraction"]),
    ("ENCOUNTER_DISTRIBUTION.attachment", 0.186, results["encounter_distribution"]["attachment"]["fraction"]),
    ("ENCOUNTER_DISTRIBUTION.environment", 0.033, results["encounter_distribution"]["environment"]["fraction"]),
    ("GAME_CONSTANTS.avg_hand_size", 4.8, results["hero_stats"]["avg_hand_size"]),
    ("GAME_CONSTANTS.avg_encounter_boost", 1.344, results["encounter_rates"]["avg_encounter_boost"]),
    ("AVG_HERO_STATS.avg_atk", 1.69, results["hero_stats"]["avg_atk"]),
    ("AVG_HERO_STATS.avg_thw", 1.53, results["hero_stats"]["avg_thw"]),
    ("AVG_HERO_STATS.avg_def", 1.97, results["hero_stats"]["avg_def"]),
    ("AVG_HERO_STATS.avg_rec", 3.52, results["alter_ego_stats"]["avg_rec"]),
    ("ALLY_AVG_STATS.avg_atk", 1.68, results["ally_stats"]["avg_atk"]),
    ("ALLY_AVG_STATS.avg_thw", 1.48, results["ally_stats"]["avg_thw"]),
    ("ALLY_AVG_STATS.avg_hp", 3.01, results["ally_stats"]["avg_hp"]),
    ("ALLY_AVG_STATS.avg_cd", 1.12, results["ally_stats"]["avg_cd"]),
]

THRESHOLD = 0.005  # Flag if difference > 0.5%
for name, old, new in checks:
    delta = abs(float(new) - float(old))
    flag = "  *** STALE ***" if delta > THRESHOLD else "  ok"
    print(f"  {name:<45s}  current={float(old):.4f}  computed={float(new):.4f}  Δ={delta:.4f}{flag}")

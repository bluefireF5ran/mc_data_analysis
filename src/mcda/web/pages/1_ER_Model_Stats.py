"""
ER Model Statistics - Organized by game flow from the Rules Reference v1.7.

Core axiom: 1 ER = 1 Card in hand. Everything derives from that.

Game round structure (RR v1.7, "Round Overview" p.4):
  1. Player Phase begins
  2. Each player takes a turn
  3. Player Phase ends (discard/draw/ready)
  4. Villain Phase begins
  5. Place threat on main scheme
  6. Villain and minions activate
  7. Deal encounter cards
  8. Reveal and resolve encounter cards
  9. Pass first player token
 10. End round
"""
import json
from pathlib import Path

import streamlit as st
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[4]
DATA_DIR = PROJECT_ROOT / "data" / "processed"
MECH_PATH = DATA_DIR / "mechanic_values.json"
HERO_PATH = DATA_DIR / "hero_analysis.json"


@st.cache_data
def load_mechanics() -> dict:
    with open(MECH_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


@st.cache_data
def load_hero_analysis() -> dict:
    with open(HERO_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


mech = load_mechanics()
hero_data = load_hero_analysis()
found = mech["foundational_constants"]
vals = mech["mechanic_values"]

st.set_page_config(page_title="ER Model Stats", layout="wide")
st.title("ER Model - Game Flow Statistics")
st.caption("1 ER = 1 Card in hand. Organized by game phase per Rules Reference v1.7.")

# ── Helpers ────────────────────────────────────────────────────────────────
def section(icon, title, rule_ref="", description=""):
    st.markdown(f"## {icon} {title}")
    if rule_ref:
        st.caption(f"RR v1.7: {rule_ref}")
    if description:
        st.info(description)


def metric_row(pairs):
    cols = st.columns(len(pairs))
    for col, (label, value, help_text) in zip(cols, pairs):
        col.metric(label, value, help=help_text)


def value_table(data: dict, show_confidence=True):
    rows = []
    for name, info in data.items():
        if not isinstance(info, dict) or "value" not in info:
            continue
        row = {"Name": name.replace("_", " ").title(), "Value (ER)": info["value"]}
        if "unit" in info:
            row["Unit"] = info["unit"]
        if show_confidence and "confidence" in info:
            row["Conf."] = info["confidence"]
        rows.append(row)
    if rows:
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)


def derivation_expanders(data: dict):
    for name, info in data.items():
        if not isinstance(info, dict) or "derivation" not in info:
            continue
        with st.expander(f"{name.replace('_', ' ').title()}"):
            st.markdown(info["derivation"].replace("\n", "  \n"))
            if "formula" in info:
                st.code(info["formula"])


# ══════════════════════════════════════════════════════════════════════════
# 0. FOUNDATION - The Economic Axiom
# ══════════════════════════════════════════════════════════════════════════
section("", "0. Foundation: The Economic Axiom",
        rule_ref="'Cost' p.13, 'Resource' p.36, 'Hand Size' p.21",
        description="1 ER = 1 Card in hand. Playing a card costs ER = (printed cost) + 1 (the card itself).")

st.markdown("**Hand Economics** (from 65 hero identities)")
hs = hero_data["hand_size_by_form"]
fts = hero_data["form_time_split"]
metric_row([
    ("Hero Form HS", f"{hs['hero_avg']:.2f}", "Hand size while in hero form"),
    ("Alter-Ego Form HS", f"{hs['alter_ego_avg']:.2f}", "Hand size while in alter-ego form"),
    ("Effective HS", f"{hero_data['effective_hand_size']:.2f}", f"~{fts['avg_hero_fraction']:.0%} hero / ~{fts['avg_ae_fraction']:.0%} AE"),
])

with st.expander("Hand Size Distribution by Form"):
    st.markdown(f"""
    **Hero Form** (you spend ~{fts['avg_hero_fraction']:.0%} of rounds here)
    | HS | Heroes | Examples |
    |----|--------|----------|
    | 5 | {hs['hero_distribution']['5']} | Most heroes (Spider-Man, Captain America, etc.) |
    | 4 | {hs['hero_distribution']['4']} | Colossus, Drax, She-Hulk, Hercules, Ironheart... |
    | 3 | {hs['hero_distribution']['3']} | SP//dr |
    | 1 | {hs['hero_distribution']['1']} | Iron Man (scales with Tech upgrades) |

    **Alter-Ego Form** (you spend ~{fts['avg_ae_fraction']:.0%} of rounds here)
    | HS | Heroes | Examples |
    |----|--------|----------|
    | 6 | {hs['ae_distribution']['6']} | Most heroes |
    | 5 | {hs['ae_distribution']['5']} | Hulk, Vision, Thor, Hulkling |
    | 4 | {hs['ae_distribution']['4']} | Peni Parker (SP//dr) |
    """)

# Hero/Alter-Ego breakdown
heroes_list = hero_data["heroes"]
n = hero_data["total_identities"]
avg_atk = sum(h["hero_atk"] for h in heroes_list) / n
avg_thw = sum(h["hero_thw"] for h in heroes_list) / n
avg_def = sum(h["hero_def"] for h in heroes_list) / n
avg_rec = sum(h["ae_rec"] for h in heroes_list) / n
avg_hp = sum(h["health"] for h in heroes_list) / n

st.markdown("**Hero Form** (avg across 65 identities)")
metric_row([
    ("ATK", f"{avg_atk:.2f}", "Basic attack power"),
    ("THW", f"{avg_thw:.2f}", "Basic thwart power"),
    ("DEF", f"{avg_def:.2f}", "Basic defense"),
    ("HP", f"{avg_hp:.1f}", "Hit points"),
])

st.markdown("**Alter-Ego Form**")
metric_row([
    ("REC", f"{avg_rec:.2f}", "Recovery value"),
])

st.markdown("**ER Baselines** - What 1 unit of each game resource is worth in ER")
er_bl = found["er_baselines"]
er_rows = [
    {"Resource": "1 Damage dealt", "ER": er_bl["damage_er"], "Source": f"Data-driven: 197 events, median 0.667"},
    {"Resource": "1 Threat removed", "ER": er_bl["threat_er"], "Source": f"Data-driven: 116 events, median 1.000"},
    {"Resource": "1 Damage prevented (block)", "ER": er_bl["block_er"], "Source": "Symmetric with threat"},
    {"Resource": "1 HP healed", "ER": er_bl["heal_er"], "Source": f"Data-driven: 28 heal events, median 1.000"},
    {"Resource": "1 HP prevented", "ER": er_bl["prevent_er"], "Source": f"Data-driven: 25 prevent events, median 0.609"},
    {"Resource": "1 Card drawn", "ER": er_bl["draw_er"], "Source": "1 card = 1 ER by definition"},
]
st.dataframe(pd.DataFrame(er_rows), width="stretch", hide_index=True)

st.markdown("**Key Ratios** (from data analysis)")
ratio_rows = [
    {"Ratio": "Threat / Damage", "Value": f"{er_bl['threat_er']/er_bl['damage_er']:.2f}x",
     "Meaning": "Removing threat costs 50% more ER than dealing damage"},
    {"Ratio": "Heal / Prevention", "Value": f"{er_bl['heal_er']/er_bl['prevent_er']:.2f}x",
     "Meaning": "Healing is 64% more expensive than preventing the same HP"},
    {"Ratio": "Prevention / Damage", "Value": f"{er_bl['prevent_er']/er_bl['damage_er']:.2f}x",
     "Meaning": "Prevention is cheaper than dealing damage (0.91x)"},
]
st.dataframe(pd.DataFrame(ratio_rows), width="stretch", hide_index=True)

# ══════════════════════════════════════════════════════════════════════════
# 1. SETUP
# ══════════════════════════════════════════════════════════════════════════
st.divider()
section("", "1. Setup",
        rule_ref="'Setup' p.49, 'Deck Customization' p.48",
        description="Deck construction constraints and starting game state. Configured for 2-player mode (standard).")

gc = found["game_constants"]
st.markdown(f"**Game Mode**: {gc['num_players']}-Player (standard/most played)")
st.caption("Villain HP is per-hero (same per player). Scheme thresholds: 61.8% fixed, rest per-player. "
           "Encounter deck cycles ~2x faster than 1P. Hinder side schemes fill ~2x faster.")

st.markdown("**Villain Statistics** (56 villains, standard mode, augmented)")
vs = found["villain_stats"]
metric_row([
    ("Avg ATK (augmented)", f"{vs['avg_atk']:.3f}", "Base + encounter deck augment"),
    ("Avg SCH (augmented)", f"{vs['avg_sch']:.3f}", "Base + encounter deck augment"),
    ("Standard HP", f"{vs['standard']['total_hp_to_defeat']:.1f}", "Across 2 stages"),
    ("Expert HP", f"{vs['expert']['total_hp_to_defeat']:.1f}", "Across 2 stages"),
])

with st.expander("Villain Stage Breakdown (unaugmented base stats)"):
    stage_rows = []
    for stage, s in vs["stages"].items():
        stage_rows.append({"Stage": stage, "Avg HP": f"{s['avg_hp']:.1f}",
                           "Avg ATK": f"{s['avg_atk']:.2f}", "Avg SCH": f"{s['avg_sch']:.2f}",
                           "Count": s["count"]})
    st.dataframe(pd.DataFrame(stage_rows), width="stretch", hide_index=True)

st.markdown("**Encounter Card Distribution** (what's in the deck you face)")
dist = found["encounter_distribution"]
dist_rows = [{"Type": k.title(), "Share": f"{v:.1%}"} for k, v in dist.items()]
st.dataframe(pd.DataFrame(dist_rows), width="stretch", hide_index=True)

st.markdown("**Villain Keyword Rates** (affects which cards work against which villains)")
kw_rows = []
for kw, info in found["villain_keyword_rates"].items():
    kw_rows.append({"Keyword": kw.title(), "Rate": f"{info['rate']:.1%}",
                     "Count": f"{info['count']}/{info['total']}"})
st.dataframe(pd.DataFrame(kw_rows), width="stretch", hide_index=True)

# ══════════════════════════════════════════════════════════════════════════
# 2. PLAYER PHASE - Player Turn
# ══════════════════════════════════════════════════════════════════════════
st.divider()
section("", "2. Player Phase: Player Turn",
        rule_ref="'Player Turn' p.34, 'Player Phase' p.33",
        description="During their turn, a player may: change form, play cards, use basic powers, "
                    "trigger action abilities, use ally abilities. Each option (except change form) "
                    "may be performed as many times as able.")

# 2a. Playing Cards
st.markdown("### Playing Cards")
st.caption("RR 'Cost' p.13: A card's resource cost must be paid to play it. Cost arrow (->) = pay cost -> resolve effect.")

st.markdown("**Cost Penalties by Card Type** (resource opportunity cost)")
penalty_rows = [
    {"Cost": 0, "Ally": 0, "Event": 0, "Upgrade": 0, "Support": 0},
    {"Cost": 1, "Ally": -0.4, "Event": -0.3, "Upgrade": -0.2, "Support": -0.3},
    {"Cost": 2, "Ally": -0.9, "Event": -0.7, "Upgrade": -0.5, "Support": -0.6},
    {"Cost": 3, "Ally": -1.5, "Event": -1.3, "Upgrade": -0.9, "Support": -1.0},
    {"Cost": 4, "Ally": -2.5, "Event": -2.2, "Upgrade": -1.4, "Support": -1.6},
    {"Cost": 5, "Ally": -3.8, "Event": -3.5, "Upgrade": -2.0, "Support": -2.3},
]
st.dataframe(pd.DataFrame(penalty_rows), width="stretch", hide_index=True)
st.caption("Events: steepest (one-shot, full cost per use). Upgrades: gentlest (amortized over ~8 turns).")

st.markdown("**Expected Lifetime & Tempo Costs**")
lifetime_rows = [
    {"Type": "Ally", "Lifetime": "2.0 turns", "Tempo/turn": "-0.50 ER", "Board Slot": "0.00 ER",
     "Why": "Targeted by villain, chump-blocked early"},
    {"Type": "Event", "Lifetime": "1.0 turn", "Tempo/turn": "0.00 ER", "Board Slot": "0.00 ER",
     "Why": "One-shot, immediate effect"},
    {"Type": "Upgrade", "Lifetime": "8.0 turns", "Tempo/turn": "-0.12 ER", "Board Slot": "-0.10 ER",
     "Why": "Permanent, ~80% survive full game"},
    {"Type": "Support", "Lifetime": "6.0 turns", "Tempo/turn": "-0.20 ER", "Board Slot": "-0.30 ER",
     "Why": "Permanent but fragile, ~60% survive"},
]
st.dataframe(pd.DataFrame(lifetime_rows), width="stretch", hide_index=True)

# 2b. Basic Powers
st.markdown("### Basic Powers")
st.caption("RR 'Basic Power' p.10: Five basic powers - ATK, THW, DEF, REC, Change Form.")
bp = vals.get("basic_powers", {})
value_table(bp)
derivation_expanders(bp)

# 2c. Card Effect Values (things cards can DO during your turn)
st.markdown("### Card Effect Values")
st.caption("Per-effect pricing for things cards do during the player phase.")
ce = vals.get("card_effects", {})
value_table(ce)
derivation_expanders(ce)

# 2d. Status Effects (things you can apply to enemies)
st.markdown("### Status Effects You Apply")
st.caption("Stun, Confuse, Tough - valued by what they prevent the villain from doing.")
se = vals.get("status_effects", {})
value_table(se)
derivation_expanders(se)

# 2e. Ally Economy
st.markdown("### Ally Economy")
st.caption("RR 'Ally' p.7, 'Ally Limit' p.7, 'Attacks Against Allies' p.10.")
ae = vals.get("ally_economy", {})
value_table(ae)
derivation_expanders(ae)

# ══════════════════════════════════════════════════════════════════════════
# 3. END OF PLAYER PHASE
# ══════════════════════════════════════════════════════════════════════════
st.divider()
section("", "3. End of Player Phase",
        rule_ref="'End of Player Phase' p.17",
        description="1. Discard down to hand size. 2. Draw up to hand size. "
                    "3. Ready all cards. 4. End phase-lasting effects.")

st.markdown("**Draw Value Curve** (accelerating optionality)")
draw_rows = [
    {"Cards Drawn": 1, "Total ER": 1.0, "Marginal": "1.0 (baseline)"},
    {"Cards Drawn": 2, "Total ER": 2.5, "Marginal": "+1.5 (choice of 2)"},
    {"Cards Drawn": 3, "Total ER": 4.5, "Marginal": "+2.0 (choice of 3)"},
    {"Cards Drawn": 4, "Total ER": 7.5, "Marginal": "+3.0 (choice of 4)"},
]
st.dataframe(pd.DataFrame(draw_rows), width="stretch", hide_index=True)
st.caption("Each additional card is worth more because it increases optionality - "
           "you can choose the best card for the current situation.")

# ══════════════════════════════════════════════════════════════════════════
# 4. VILLAIN PHASE
# ══════════════════════════════════════════════════════════════════════════
st.divider()
section("", "4. Villain Phase",
        rule_ref="'Villain Phase' p.45",
        description="The villain phase has 6 steps: Place Threat, Enemies Activate, "
                    "Deal Encounter Cards, Reveal Encounter Cards, Pass First Player, End Phase.")

# Step 1: Place Threat
st.markdown("### Step 1: Place Threat")
st.caption("RR: Place threat indicated by main scheme's acceleration field. "
           "Additional threat for each acceleration icon/token.")
enc = found["encounter_rates"]
metric_row([
    ("Side Scheme Avg Threat", f"{enc['side_scheme_avg_threat']:.2f}", "From 348 side schemes (61.8% fixed thresholds)"),
    ("Hinder Rate", f"{enc.get('side_scheme_hinder_rate', 0):.1%}", "Side schemes with per-hero hinder"),
    ("Acceleration Rate", f"{enc['accel_rate']:.1%}", "Side schemes with acceleration"),
    ("Crisis Rate", f"{enc['crisis_rate']:.1%}", "Blocks thwarting main scheme"),
])

# Step 2: Enemies Activate
st.markdown("### Step 2: Enemies Activate")
st.caption("RR 'Activation' p.6: Villain activates once per player. Minions activate against engaged player. "
           "Hero form = villain attacks. Alter-ego form = villain schemes.")
st.markdown("**Villain Activation Pressure**")
metric_row([
    ("Villain ATK", f"{vs['avg_atk']:.3f}", "Avg damage per attack (augmented)"),
    ("Villain SCH", f"{vs['avg_sch']:.3f}", "Avg threat per scheme (augmented)"),
    ("Block Value", f"{vals['basic_powers']['basic_defense_full']['value']:.3f}", "Defending full attack"),
    ("Form Lock Cost", f"{gc['form_lock_cost_per_turn']:.3f}", "ER lost per turn forced in AE"),
])

st.markdown("**Minion Pressure**")
ms = found["minion_stats"]
minion_rows = []
for mtype in ["encounter", "nemesis"]:
    m = ms[mtype]
    minion_rows.append({"Type": mtype.title(), "Count": m["count"],
                         "HP": f"{m['avg_hp']:.2f}", "ATK": f"{m['avg_atk']:.2f}",
                         "SCH": f"{m['avg_sch']:.2f}"})
st.dataframe(pd.DataFrame(minion_rows), width="stretch", hide_index=True)
st.caption(f"Guard: {ms['guard_rate']:.1%} | Retaliate: {ms['retaliate_rate']:.1%} | "
           f"Expected active minions: {found['game_constants']['expected_active_minions']}")

# Minion spawn costs
st.markdown("**Minion Spawn Costs** (when a card spawns a minion against you)")
for mtype in ["encounter_minion", "nemesis_minion"]:
    if mtype in vals.get("minion_spawn_costs", {}):
        info = vals["minion_spawn_costs"][mtype]
        st.markdown(f"**{mtype.replace('_', ' ').title()}**: "
                    f"Clearance {info['clearance_cost_er']:.2f} + Threat/attack {info['threat_per_attack_er']:.2f} "
                    f"= **{info['total_cost_er']:.2f} ER total**")

# Boost
st.markdown("### Boost Cards")
st.caption("RR 'Boost' p.10: Each villain activation gets 1 boost card. "
           "Boost icons add to ATK/SCH for that activation.")
metric_row([
    ("Avg Boost Icons", f"{gc['avg_encounter_boost']:.1f}", "Per boost card"),
    ("Boost ER Value", f"{gc['avg_encounter_boost'] * 1.0:.1f}", "Additional damage/threat per activation"),
])

# Step 3: Deal Encounter Cards
st.markdown("### Step 3: Deal Encounter Cards")
st.caption("RR: Deal 1 encounter card per player + 1 per hazard icon.")
metric_row([
    ("Surge Rate", f"{enc['surge_rate']:.1%}", "Cards that chain into another"),
    ("Surge Factor", f"{1/(1-enc['surge_rate']):.3f}", "1/(1-surge_rate) multiplier"),
])

# Step 4: Reveal Encounter Cards
st.markdown("### Step 4: Reveal Encounter Cards")
st.caption("RR 'Reveal' p.37: Reveal each card one at a time. Resolve by type: "
           "Attachment enters play, Environment enters play, Minion engages player, "
           "Side Scheme enters play, Treachery resolves its text.")

# Encounter economy
ee = vals.get("encounter_economy", {})
value_table(ee)

# Encounter keyword values
st.markdown("**Encounter Keyword Values**")
kw = vals.get("keywords", {})
value_table(kw)
derivation_expanders(kw)

# Treachery risk
st.markdown("### Treachery Risk (from data analysis)")
st.caption("Analysis of 679 treachery cards (412 unique) across all packs.")
metric_row([
    ("Mean ER Cost", "2.934", "Average cost of a random treachery"),
    ("Median ER Cost", "2.642", "Median cost"),
    ("Std Deviation", "2.693", "High variance - treacheries range widely"),
    ("Benign Rate", "15.9%", "Treacheries with ~0 ER cost"),
])

with st.expander("Treachery Effect Breakdown"):
    st.markdown("""
    | Effect | Frequency | Details |
    |--------|-----------|---------|
    | Surge | 31.7% | Chains into another encounter card |
    | Damage to hero | 22.1% | Avg 1.65 dmg when present |
    | Discard cards | 11.5% | Player discards from hand |
    | Tough on villain | 10.2% | Villain gets tough status |
    | Villain activates | 8.1% | Extra attack/scheme |
    | Minion spawn | 8.5% | Puts minion into play |
    | Stun hero | 6.8% | Hero is stunned |
    | Exhaust hero | 5.3% | Hero is exhausted |
    | Confuse hero | 5.2% | Hero is confused |
    """)

# ══════════════════════════════════════════════════════════════════════════
# 5. FORM & RESOURCE ECONOMY (cross-cutting)
# ══════════════════════════════════════════════════════════════════════════
st.divider()
section("", "5. Form & Resource Economy (Cross-Cutting)",
        rule_ref="'Form, Change Form' p.20, 'Resource' p.36",
        description="Form choice determines which basic powers are available. "
                    "Resources pay for card costs.")

fe = vals.get("form_turn_economy", {})
value_table(fe)
derivation_expanders(fe)

re = vals.get("resource_economy", {})
st.markdown("**Resource Economy**")
value_table(re)

# ══════════════════════════════════════════════════════════════════════════
# 6. UNIVERSAL CONTEXT SUMMARY
# ══════════════════════════════════════════════════════════════════════════
st.divider()
section("", "6. Universal Context (Pre-computed for Tier Engine)",
        description="All derived contextual values used by the Card Tiering Engine, in one place.")

ctx_rows = [
    {"Value": "Damage (1 dmg dealt)", "ER": f"{er_bl['damage_er']:.3f}",
     "Formula": "Data-driven from 197 events"},
    {"Value": "Threat (1 removed)", "ER": f"{er_bl['threat_er']:.3f}",
     "Formula": "Data-driven from 116 events"},
    {"Value": "Heal (1 HP)", "ER": f"{er_bl['heal_er']:.3f}",
     "Formula": "Data-driven from 28 heal events"},
    {"Value": "Prevent (1 HP)", "ER": f"{er_bl['prevent_er']:.3f}",
     "Formula": "Data-driven from 25 prevent events"},
    {"Value": "Block (full villain attack)", "ER": f"{vals['basic_powers']['basic_defense_full']['value']:.3f}",
     "Formula": "avg_ATK * prevent_er"},
    {"Value": "Stun", "ER": f"{vals['status_effects']['stun']['value']:.3f}",
     "Formula": "avg_ATK * block_er * keyword_factor"},
    {"Value": "Confuse", "ER": f"{vals['status_effects']['confuse']['value']:.3f}",
     "Formula": "(avg_SCH + 1.5) * threat_er * keyword_factor"},
    {"Value": "Tough", "ER": f"{vals['status_effects']['tough']['value']:.3f}",
     "Formula": "(block + ready) * (1 - piercing_rate)"},
    {"Value": "Form Lock (forced AE/turn)", "ER": f"{gc['form_lock_cost_per_turn']:.3f}",
     "Formula": "(hero_val - ae_val) + free_villain_scheme"},
    {"Value": "Surge Factor", "ER": f"{1/(1-enc['surge_rate']):.3f}",
     "Formula": "1 / (1 - surge_rate)"},
    {"Value": "Treachery Reveal Penalty", "ER": "-2.930",
     "Formula": "Mean ER cost of 679 treachery cards"},
    {"Value": "Encounter Mill Penalty", "ER": "-0.500",
     "Formula": "Deck acceleration cost"},
]
st.dataframe(pd.DataFrame(ctx_rows), width="stretch", hide_index=True)

# Footer
st.divider()
st.caption(f"Model: {mech['metadata']['version']} | Date: {mech['metadata']['date_generated']} | "
           f"ER = printed_cost + 1 | Source: {mech['metadata']['villain_stats_source']}")

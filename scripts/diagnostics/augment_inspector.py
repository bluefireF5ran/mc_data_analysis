"""
Encounter Set Augment Inspector - Streamlit app.

Browse encounter set augment data organized by product,
with cards sorted by card number (position).

Usage:
    streamlit run scripts/augment_inspector.py
"""
import json
import streamlit as st
import pandas as pd
from pathlib import Path
from typing import Dict, List, Tuple

# ── Page config ──
st.set_page_config(
    page_title="MC Encounter Augment Inspector",
    page_icon="🃏",
    layout="wide",
)

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "processed" / "encounter_sets_comprehensive.json"
CARDS_PATH = Path(__file__).resolve().parent.parent / "data" / "processed" / "raw_cards.parquet"

# ── Boost-card cascade detection ──
# Pattern: cards whose boost effect gives the villain additional boost cards.
# These cascade: the extra card drawn has its own boost icons + possible effects.
# Expected cascade augment = n_additional_cards * set_avg_augment_per_card.
BOOST_GEN_PATTERN = r"additional boost card|extra boost card|another boost card|more boost card"


# ── Product catalog: ordered by release ──
# Format: (pack_code, display_name, [(encounter_order, set_code, display_name), ...])
# encounter_order is the ENO within the product (1-1-1, 1-1-2, etc.)

PRODUCTS: List[Dict] = [
    {"pack": "core", "name": "Core Set", "sets": [
        (1, "spider_man", "Spider-Man"),
        (2, "spider_man_nemesis", "Spider-Man Nemesis"),
        (3, "captain_marvel", "Captain Marvel"),
        (4, "captain_marvel_nemesis", "Captain Marvel Nemesis"),
        (5, "she_hulk", "She-Hulk"),
        (6, "she_hulk_nemesis", "She-Hulk Nemesis"),
        (7, "iron_man", "Iron Man"),
        (8, "iron_man_nemesis", "Iron Man Nemesis"),
        (9, "black_panther", "Black Panther"),
        (10, "black_panther_nemesis", "Black Panther Nemesis"),
        (11, "rhino", "Rhino"),
        (12, "klaw", "Klaw"),
        (13, "ultron", "Ultron"),
        (14, "standard", "Standard"),
        (15, "expert", "Expert"),
        (16, "bomb_scare", "Bomb Scare"),
        (17, "masters_of_evil", "Masters of Evil"),
        (18, "under_attack", "Under Attack"),
        (19, "legions_of_hydra", "Legions of Hydra"),
        (20, "the_doomsday_chair", "The Doomsday Chair"),
    ]},
    {"pack": "gob", "name": "The Green Goblin", "sets": [
        (1, "risky_business", "Green Goblin (Risky Business)"),
        (2, "mutagen_formula", "Mutagen Formula"),
        (3, "goblin_gear", "Goblin Gear"),
        (4, "bomb_scare", "Bomb Scare"),
    ]},
    {"pack": "twc", "name": "The Wrecking Crew", "sets": [
        (1, "wrecker", "Wrecker"),
        (2, "thunderball", "Thunderball"),
        (3, "piledriver", "Piledriver"),
        (4, "bulldozer", "Bulldozer"),
    ]},
    {"pack": "cap", "name": "Captain America", "sets": [
        (1, "crossbones", "Crossbones"),
        (2, "absorbing_man", "Absorbing Man"),
        (3, "taskmaster", "Taskmaster"),
        (4, "captain_america_nemesis", "Captain America Nemesis"),
        (5, "under_attack", "Under Attack"),
        (6, "legions_of_hydra", "Legions of Hydra"),
    ]},
    {"pack": "msm", "name": "Ms. Marvel", "sets": [
        (1, "magog", "Magog"),
        (2, "thunderbolts", "Thunderbolts"),
        (3, "ms_marvel_nemesis", "Ms. Marvel Nemesis"),
        (4, "bomb_scare", "Bomb Scare"),
        (5, "masters_of_evil", "Masters of Evil"),
    ]},
    {"pack": "thor", "name": "Thor", "sets": [
        (1, "nebula", "Nebula"),
        (2, "ronan", "Ronan"),
        (3, "thor_nemesis", "Thor Nemesis"),
        (4, "legions_of_hydra", "Legions of Hydra"),
        (5, "masters_of_evil", "Masters of Evil"),
    ]},
    {"pack": "bkw", "name": "Black Widow", "sets": [
        (1, "black_widow_villain", "Black Widow Villain"),
        (2, "batroc", "Batroc"),
        (3, "black_widow_nemesis", "Black Widow Nemesis"),
        (4, "batrocs_brigade", "Batroc's Brigade"),
        (5, "hard_sound", "Hard Sound"),
    ]},
    {"pack": "drs", "name": "Doctor Strange", "sets": [
        (1, "personal_nightmare", "Personal Nightmare"),
        (2, "doctor_strange_nemesis", "Doctor Strange Nemesis"),
    ]},
    {"pack": "hlk", "name": "Hulk", "sets": [
        (1, "absorbing_man", "Absorbing Man"),
        (2, "zzzax", "Zzzax"),
        (3, "hulk_nemesis", "Hulk Nemesis"),
    ]},
    {"pack": "trors", "name": "The Rise of Red Skull", "sets": [
        (1, "crossbones", "Crossbones"),
        (2, "taskmaster", "Taskmaster"),
        (3, "red_skull", "Red Skull"),
        (4, "zola", "Zola"),
    ]},
    {"pack": "toafk", "name": "The Once and Future Kang", "sets": [
        (1, "kang", "Kang"),
    ]},
    {"pack": "ant", "name": "Ant-Man", "sets": [
        (1, "ant_nemesis", "Ant-Man Nemesis"),
    ]},
    {"pack": "wsp", "name": "Wasp", "sets": [
        (1, "wsp_nemesis", "Wasp Nemesis"),
    ]},
    {"pack": "qsv", "name": "Quicksilver", "sets": [
        (1, "qsv_nemesis", "Quicksilver Nemesis"),
    ]},
    {"pack": "scw", "name": "Scarlet Witch", "sets": [
        (1, "scw_nemesis", "Scarlet Witch Nemesis"),
    ]},
    {"pack": "gmw", "name": "The Galaxy's Most Wanted", "sets": [
        (1, "infiltrate_the_museum", "Infiltrate The Museum"),
        (2, "escape_the_museum", "Escape The Museum"),
        (3, "tower_defense", "Tower Defense"),
        (4, "mansion_attack", "Mansion Attack"),
    ]},
    {"pack": "stld", "name": "Star-Lord", "sets": [
        (1, "stld_nemesis", "Star-Lord Nemesis"),
    ]},
    {"pack": "gam", "name": "Gamora", "sets": [
        (1, "gam_nemesis", "Gamora Nemesis"),
    ]},
    {"pack": "drax", "name": "Drax", "sets": [
        (1, "drax_nemesis", "Drax Nemesis"),
    ]},
    {"pack": "vnm", "name": "Venom", "sets": [
        (1, "venom_goblin", "Venom Goblin"),
        (2, "sinister_six", "Sinister Six"),
    ]},
    {"pack": "mts", "name": "The Mad Titan's Shadow", "sets": [
        (1, "thanos", "Thanos"),
        (2, "hela", "Hela"),
        (3, "loki", "Loki"),
    ]},
    {"pack": "nebu", "name": "Nebula", "sets": [
        (1, "nebu_nemesis", "Nebula Nemesis"),
    ]},
    {"pack": "warm", "name": "War Machine", "sets": [
        (1, "warm_nemesis", "War Machine Nemesis"),
    ]},
    {"pack": "hood", "name": "The Hood", "sets": [
        (1, "the_hood", "The Hood"),
        (2, "brotherhood_of_badoon", "Brotherhood of Badoon"),
        (3, "wrecking_crew_modular", "Wrecking Crew"),
    ]},
    {"pack": "valk", "name": "Valkyrie", "sets": [
        (1, "valk_nemesis", "Valkyrie Nemesis"),
    ]},
    {"pack": "vision", "name": "Vision", "sets": [
        (1, "vision_nemesis", "Vision Nemesis"),
    ]},
    {"pack": "sm", "name": "Sinister Motives", "sets": [
        (1, "mysterio", "Mysterio"),
        (2, "sandman", "Sandman"),
        (3, "venom", "Venom"),
        (4, "sinister_six", "Sinister Six"),
    ]},
    {"pack": "nova", "name": "Nova", "sets": [
        (1, "nova_nemesis", "Nova Nemesis"),
    ]},
    {"pack": "ironheart", "name": "Ironheart", "sets": [
        (1, "ironheart_nemesis", "Ironheart Nemesis"),
    ]},
    {"pack": "spiderham", "name": "Spider-Ham", "sets": [
        (1, "spiderham_nemesis", "Spider-Ham Nemesis"),
    ]},
    {"pack": "spdr", "name": "SP//dr", "sets": [
        (1, "spdr_nemesis", "SP//dr Nemesis"),
    ]},
    {"pack": "mut_gen", "name": "Mutant Genesis", "sets": [
        (1, "sabretooth", "Sabretooth"),
        (2, "project_wideawake", "Project Wideawake"),
        (3, "master_mold", "Master Mold"),
        (4, "mansion_attack", "Mansion Attack"),
    ]},
    {"pack": "cyclops", "name": "Cyclops", "sets": [
        (1, "cyclops_nemesis", "Cyclops Nemesis"),
    ]},
    {"pack": "phoenix", "name": "Phoenix", "sets": [
        (1, "phoenix_nemesis", "Phoenix Nemesis"),
    ]},
    {"pack": "wolv", "name": "Wolverine", "sets": [
        (1, "wolverine_nemesis", "Wolverine Nemesis"),
    ]},
    {"pack": "storm", "name": "Storm", "sets": [
        (1, "storm_nemesis", "Storm Nemesis"),
    ]},
    {"pack": "gambit", "name": "Gambit", "sets": [
        (1, "gambit_nemesis", "Gambit Nemesis"),
    ]},
    {"pack": "rogue", "name": "Rogue", "sets": [
        (1, "rogue_nemesis", "Rogue Nemesis"),
    ]},
    {"pack": "mojo", "name": "Mojo Mania", "sets": [
        (1, "mojo", "Mojo"),
        (2, "spiral", "Spiral"),
        (3, "enchantress_villain", "Enchantress"),
    ]},
    {"pack": "next_evol", "name": "NeXt Evolution", "sets": [
        (1, "mister_sinister", "Mister Sinister"),
        (2, "stryfe", "Stryfe"),
        (3, "apocalypse", "Apocalypse"),
    ]},
    {"pack": "psylocke", "name": "Psylocke", "sets": [
        (1, "psylocke_nemesis", "Psylocke Nemesis"),
    ]},
    {"pack": "angel", "name": "Angel", "sets": [
        (1, "angel_nemesis", "Angel Nemesis"),
    ]},
    {"pack": "x23", "name": "X-23", "sets": [
        (1, "x23_nemesis", "X-23 Nemesis"),
    ]},
    {"pack": "deadpool", "name": "Deadpool", "sets": [
        (1, "deadpool_nemesis", "Deadpool Nemesis"),
    ]},
    {"pack": "aoa", "name": "Age of Apocalypse", "sets": [
        (1, "dark_beast", "Dark Beast"),
        (2, "en_sabah_nur", "En Sabah Nur"),
        (3, "four_horsemen", "Four Horsemen"),
        (4, "apocalypse", "Apocalypse"),
    ]},
    {"pack": "iceman", "name": "Iceman", "sets": [
        (1, "iceman_nemesis", "Iceman Nemesis"),
    ]},
    {"pack": "jubilee", "name": "Jubilee", "sets": [
        (1, "jubilee_nemesis", "Jubilee Nemesis"),
    ]},
    {"pack": "ncrawler", "name": "Nightcrawler", "sets": [
        (1, "nightcrawler_nemesis", "Nightcrawler Nemesis"),
    ]},
    {"pack": "magneto", "name": "Magneto", "sets": [
        (1, "magneto_nemesis", "Magneto Nemesis"),
    ]},
    {"pack": "aos", "name": "Agents of S.H.I.E.L.D.", "sets": [
        (1, "m.o.d.o.k.", "M.O.D.O.K."),
        (2, "batroc", "Batroc"),
        (3, "baron_zemo", "Baron Zemo"),
        (4, "black_widow_villain", "Black Widow"),
        (5, "a.i.m._abduction", "A.I.M. Abduction"),
        (6, "a.i.m._science", "A.I.M. Science"),
        (7, "gravitational_pull", "Gravitational Pull"),
    ]},
    {"pack": "bp", "name": "Black Panther", "sets": [
        (1, "black_panther_nemesis", "Black Panther Nemesis"),
    ]},
    {"pack": "silk", "name": "Silk", "sets": [
        (1, "silk_nemesis", "Silk Nemesis"),
    ]},
    {"pack": "falcon", "name": "Falcon", "sets": [
        (1, "falcon_nemesis", "Falcon Nemesis"),
    ]},
    {"pack": "winter", "name": "Winter Soldier", "sets": [
        (1, "winter_soldier_nemesis", "Winter Soldier Nemesis"),
    ]},
    {"pack": "tt", "name": "Trickster Takeover", "sets": [
        (1, "enchantress_villain", "Enchantress"),
        (2, "god_of_lies", "God of Lies"),
    ]},
    {"pack": "cw", "name": "Civil War", "sets": [
        (1, "crossbones", "Crossbones"),
        (2, "mansion_attack", "Mansion Attack"),
    ]},
    {"pack": "synthezoid", "name": "Synthezoid Smackdown", "sets": [
        (1, "ultron", "Ultron"),
    ]},
    {"pack": "wonder_man", "name": "Wonder Man", "sets": [
        (1, "wonder_man_nemesis", "Wonder Man Nemesis"),
    ]},
    {"pack": "hercules", "name": "Hercules", "sets": [
        (1, "hercules_nemesis", "Hercules Nemesis"),
    ]},
    {"pack": "ron", "name": "Ronan Modular Set", "sets": [
        (1, "ronan", "Ronan"),
    ]},
]

# Build lookup: set_code -> (product_name, encounter_order, display_name)
SET_LOOKUP: Dict[str, Tuple[str, int, str]] = {}
for product in PRODUCTS:
    for eno, set_code, display_name in product["sets"]:
        SET_LOOKUP[set_code] = (product["name"], eno, display_name)


@st.cache_data
def load_data(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


@st.cache_data
def load_card_positions(path: str) -> Dict[str, Dict[str, int]]:
    """Load card position within each set for card-number ordering."""
    df = pd.read_parquet(path)
    # Map: set_code -> {card_name -> min(position)}
    result = {}
    for set_code in df["set_code"].dropna().unique():
        set_cards = df[df["set_code"] == set_code][["name", "position"]].dropna(subset=["position"])
        result[set_code] = dict(zip(set_cards["name"], set_cards["position"]))
    return result


@st.cache_data
def load_boost_gen_cards(path: str) -> Dict[str, Dict[str, int]]:
    """
    Detect cards that generate additional boost cards.

    Returns: {set_code: {card_name: n_additional_boost_cards}}
    Uses regex on card text to find "additional boost card" effects.
    """
    import re
    df = pd.read_parquet(path)
    mask = df["text"].str.contains(BOOST_GEN_PATTERN, case=False, na=False)

    result: Dict[str, Dict[str, int]] = {}
    for _, row in df[mask].iterrows():
        set_code = str(row.get("set_code", ""))
        name = str(row.get("name", ""))
        if not set_code or not name:
            continue
        # Count how many additional boost cards (usually 1)
        text = str(row.get("text", ""))
        matches = re.findall(r"(\d+)\s+(?:additional|more)\s+boost card", text, re.IGNORECASE)
        n = int(matches[0]) if matches else 1

        result.setdefault(set_code, {})[name] = n

    return result


@st.cache_data
def load_scaling_cards(path: str) -> Dict[str, Dict[str, dict]]:
    """
    Detect cards with scaling boost effects whose augment depends on game state.

    Returns: {set_code: {card_name: {
        category: str,        # player_count | per_trait_minion | per_scheme | per_counter | other
        variable: str,        # what scales (n_players, n_Drone_minions, etc.)
        rate: float,          # augment per unit of variable
        default_ev: float,    # default expected value for the variable
        boost_line: str,      # the boost text for display
    }}}
    """
    import re
    df = pd.read_parquet(path)
    enc = df[df["type_code"].isin(["treachery", "minion", "environment"])]

    result: Dict[str, Dict[str, dict]] = {}

    for _, row in enc.iterrows():
        text = str(row.get("text", ""))
        set_code = str(row.get("set_code", ""))
        name = str(row.get("name", ""))
        if not set_code or not name:
            continue

        # Find boost lines with scaling
        lines = text.split("\n")
        boost_line = None
        for line in lines:
            if "boost" in line.lower():
                if re.search(
                    r"for each|each hero|each player|each other|per \w+",
                    line, re.IGNORECASE
                ):
                    boost_line = line.strip()
                    break

        if not boost_line:
            continue

        # Classify
        if re.search(r"each hero|each player|each other hero", boost_line, re.IGNORECASE):
            category = "player_count"
            variable = "n_players"
            rate = 0.5  # ~0.5 augment per hero hit (damage/exhaust)
            default_ev = 1  # default to 1-player
        elif re.search(r"for each \[\[(\w+)\]\] minion", boost_line, re.IGNORECASE):
            trait = re.search(r"for each \[\[(\w+)\]\] minion", boost_line, re.IGNORECASE).group(1)
            category = "per_trait_minion"
            variable = f"n_{trait}_minions"
            rate = 0.5  # 0.5 augment per minion-trait heal/effect
            default_ev = 1.5  # conservative: ~1.5 expected minions of that trait
        elif re.search(r"for each (?:side )?scheme", boost_line, re.IGNORECASE):
            category = "per_scheme"
            variable = "n_schemes"
            rate = 0.5
            default_ev = 1.5  # ~1-2 side schemes typical
        elif re.search(r"for each \w+ counter", boost_line, re.IGNORECASE):
            category = "per_counter"
            variable = "n_counters"
            rate = 0.3
            default_ev = 2  # ~2 counters on main scheme
        else:
            category = "other_scaling"
            variable = "variable"
            rate = 0.5
            default_ev = 1

        result.setdefault(set_code, {})[name] = {
            "category": category,
            "variable": variable,
            "rate": rate,
            "default_ev": default_ev,
            "boost_line": boost_line[:200],
        }

    return result


@st.cache_data
def load_boost_effects(path: str) -> Dict[str, Dict[str, dict]]:
    """
    Detect and estimate augment from boost EFFECTS (not boost icons).

    Boost effects are the text after "Boost:" — they deal damage, stun,
    give tough, exhaust characters, etc. These are separate from boost
    ICONS (the numeric boost field) which are already counted.

    Valuation based on game-mechanic cost to the player:
    - Tough on villain: prevents 2 dmg = player needs 1 extra attack = 1.0
    - Stun player: lose basic ATK, costs 1 action to clear = 0.5
    - Confuse player: lose basic THW = 0.5
    - Direct damage: guaranteed HP loss = 0.3 per dmg
    - Discard: lose card choice = 0.5 per card
    - Exhaust hero: lose hero action = 1.0
    - Exhaust allies/upgrades: disable abilities = 0.5
    - Self-boost icons: conditional extra boost = 0.5 per icon
    - Villain heal: reversed progress = 0.5 per dmg healed
    - Minion creation: future minion ATK = 1.0
    - Place threat: accelerates scheme = 0.3 per threat
    - Place counter: scheme acceleration = 0.2
    - Villain +ATK: temporary pressure = 0.5 per +1
    - Villain +SCH: temporary scheme pressure = 0.3 per +1
    """
    import re
    df = pd.read_parquet(path)
    enc = df[df["type_code"].isin(["treachery", "minion", "environment"])]

    result: Dict[str, Dict[str, dict]] = {}

    for _, row in enc.iterrows():
        text = str(row.get("text", ""))
        set_code = str(row.get("set_code", ""))
        name = str(row.get("name", ""))
        if not set_code or not name:
            continue

        # Find boost line
        bt = None
        for line in text.split("\n"):
            if re.search(
                r"\[star\].*?\<b\>Boost\</b\>|\<b\>Boost\</b\>",
                line, re.IGNORECASE
            ):
                bt = line.strip()
                break

        if not bt:
            continue

        bt_lower = bt.lower()
        total = 0.0
        effects = []

        # Skip cards already handled by cascade/scaling detectors
        is_cascade = bool(re.search(r"additional boost card|more boost card|another boost card", bt_lower))
        is_scaling = bool(re.search(
            r"for each|each hero|each player|each other|per \w+", bt_lower
        ))

        # ── Tough on villain (generic + named villain) ──
        if re.search(r"give\s+.*(villain|enemy|activating enemy|him|her|it|kang|magneto|thanos|ronan|apocalypse|collector).*tough", bt_lower):
            total += 1.0
            effects.append("tough")

        # ── Status on player ──
        if re.search(r"you are stunned", bt_lower):
            total += 0.5
            effects.append("stun")
        if re.search(r"you are confused", bt_lower):
            total += 0.5
            effects.append("confuse")
        # "Stun the character you control" / "Stun your leader"
        if re.search(r"stun\s+(?:the|your|a)\s+", bt_lower):
            total += 0.5
            effects.append("stun")
        # "confuse your identity"
        if re.search(r"confuse\s+(?:your|the)\s+", bt_lower):
            total += 0.5
            effects.append("confuse")

        # ── Direct damage (skip if scaling per-hero — handled separately) ──
        if not is_scaling:
            for m in re.findall(r"(?:take|deal)\s+(\d+)\s+(?:indirect )?damage", bt_lower):
                total += int(m) * 0.3
                effects.append(f"dmg_{m}")

        # ── Escalation damage if already status'd ──
        for m in re.findall(r"already (?:stunned|confused).*?(\d+)\s+damage", bt_lower):
            total += int(m) * 0.3 * 0.3
            effects.append(f"esc_{m}")

        # ── Variable damage from random discard (Hack 'n' Slash pattern) ──
        if re.search(r"damage equal to the number of printed resources", bt_lower):
            total += 0.3  # avg printed resources ~1, times 0.3
            effects.append("var_dmg")

        # ── Discard from hand ──
        disc = re.findall(r"discard\s+(\d+)\s+card", bt_lower)
        if disc:
            total += int(disc[0]) * 0.5
            effects.append(f"disc_{disc[0]}")
        elif "discard a card" in bt_lower:
            total += 0.5
            effects.append("disc_1")
        # Random discard from hand
        if re.search(r"discard.*random.*(?:from your hand|hand)", bt_lower):
            total += 0.3  # extra for randomness (can't choose)
            effects.append("random_disc")

        # ── Discard card TYPE from play (upgrade/ally/support) ──
        # "Discard an upgrade/ally/support you control"
        if re.search(r"discard (?:an |a )?upgrade", bt_lower):
            total += 0.5
            effects.append("discard_upgrade")
        if re.search(r"discard (?:an |a )?ally", bt_lower):
            total += 0.8
            effects.append("discard_ally")
        if re.search(r"discard (?:an |a |the lowest-cost )?support", bt_lower):
            total += 0.5
            effects.append("discard_support")

        # ── Discard from deck (milling) ──
        deck_disc = re.findall(r"discard the top (\d+) cards? of your deck", bt_lower)
        if deck_disc:
            total += int(deck_disc[0]) * 0.08  # ~0.08 per card (very minor)
            effects.append(f"deck_mill_{deck_disc[0]}")

        # ── Exhaust ──
        if re.search(r"exhaust\s+(your\s+)?(hero|identity)", bt_lower):
            total += 1.0
            effects.append("exhaust_hero")
        elif re.search(r"exhaust\s+each\s+ally", bt_lower):
            total += 0.5
            effects.append("exhaust_allies")
        elif re.search(r"exhaust\s+each\s+(upgrade|character)", bt_lower):
            total += 0.5
            effects.append("exhaust_multi")
        elif re.search(r"exhaust\s+a\s+character", bt_lower):
            total += 0.5
            effects.append("exhaust_1")

        # ── Self-boost icons (conditional) ──
        self_boosts = len(re.findall(r"\[boost\]", bt))
        if self_boosts > 0 and re.search(r"this card (gets|gains)", bt_lower):
            total += self_boosts * 0.5
            effects.append(f"self_boost_{self_boosts}")

        # ── Villain heal (skip per-minion scaling — handled separately) ──
        if not is_scaling:
            for m in re.findall(r"heals?\s+(\d+)\s+damage", bt_lower):
                total += int(m) * 0.5
                effects.append(f"heal_{m}")

        # ── Minion creation ──
        if re.search(r"put\s+(?:this\s+card|.*?minion).*into play", bt_lower) or \
           re.search(r"into play.*engaged", bt_lower):
            total += 1.0
            effects.append("minion")

        # ── Place threat ──
        for m in re.findall(r"place\s+(\d+)\s+threat", bt_lower):
            total += int(m) * 0.3
            effects.append(f"threat_{m}")

        # ── Place counter ──
        if "counter on" in bt_lower:
            total += 0.2
            effects.append("counter")

        # ── Villain stat boost ──
        for m in re.findall(r"\+(\d+)\s+atk", bt_lower):
            total += int(m) * 0.5
            effects.append(f"atk_{m}")
        for m in re.findall(r"\+(\d+)\s+sch", bt_lower):
            total += int(m) * 0.3
            effects.append(f"sch_{m}")

        # ── Villain activates again (full activation without boost) ──
        if re.search(r"activates?\s+(?:against )?you\s+.*after this activation", bt_lower) or \
           re.search(r"after this activation.*activates", bt_lower) or \
           re.search(r"attack.*after this activation", bt_lower):
            total += 1.5
            effects.append("villain_reactivate")

        # ── Deal facedown encounter card (delayed surge) ──
        if re.search(r"deal\s+(?:this card|.*?card)?.*?(?:to yourself|as a facedown)", bt_lower) or \
           re.search(r"deal\s+(?:yourself|you)\s+\d*\s*facedown encounter card", bt_lower):
            total += 0.5
            effects.append("facedown_enc")

        # ── Spend resources or penalty ──
        if re.search(r"choose to either spend", bt_lower) or \
           re.search(r"either spend", bt_lower):
            total += 0.5
            effects.append("resource_tax")

        # ── Discard lowest-cost support ──
        if re.search(r"discard the lowest-cost support", bt_lower):
            total += 0.5
            effects.append("discard_support")

        # ── Attack gains keywords (overkill/piercing/ranged) ──
        kw_count = 0
        if "overkill" in bt_lower:
            kw_count += 1
        if "piercing" in bt_lower:
            kw_count += 1
        if "ranged" in bt_lower:
            kw_count += 1
        if kw_count > 0 and re.search(r"attack gains|gains overkill|gains piercing|this attack", bt_lower):
            total += kw_count * 0.2  # 0.2 per keyword
            effects.append(f"keywords_{kw_count}")

        # ── Infinity stone deck ──
        if re.search(r"infinity stone", bt_lower):
            total += 0.5
            effects.append("inf_stone")

        # ── Attach to villain ──
        if re.search(r"attach.*(?:to|stone).*ronan|attach.*to\s+\w+", bt_lower):
            total += 0.5
            effects.append("attach_villain")

        # ── Resolve When Revealed / Special as boost ──
        if re.search(r"resolve.*when revealed|resolve.*special", bt_lower):
            total += 0.5
            effects.append("resolve_wr")

        # ── Add other villain's stats (Tower Defense) ──
        if re.search(r"add the other villain", bt_lower):
            total += 1.5
            effects.append("add_other_stats")

        # ── Form change / scenario mechanic ──
        if re.search(r"change \w+ to \[\[", bt_lower):
            total += 0.5
            effects.append("form_change")
        if re.search(r"move the active counter", bt_lower):
            total += 0.3
            effects.append("move_counter")

        # ── Conditional undefended (reduced value) ──
        if re.search(r"if this (?:activation|attack) is undefended|if undefended", bt_lower):
            total *= 0.5  # halve: only triggers on undefended attacks
            if effects:
                effects[-1] = effects[-1] + "_if_undef"

        if total > 0:
            result.setdefault(set_code, {})[name] = {
                "effect_augment": round(total, 2),
                "effects": effects,
                "is_cascade": is_cascade,
                "is_scaling": is_scaling,
            }

    return result


def save_data(data: dict, path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def build_cards_df(data: dict, selected_set: str, card_positions: Dict,
                   boost_gen: Dict[str, Dict[str, int]],
                   scaling: Dict[str, Dict[str, dict]],
                   boost_fx: Dict[str, Dict[str, dict]]) -> pd.DataFrame:
    """Build a DataFrame of cards for the selected encounter set, sorted by card number.

    Includes three hidden augment layers:
    - Cascade: boost-card generation (draws another card)
    - Scaling: variable effects (per-hero, per-minion)
    - Boost Effect: tough, stun, damage, exhaust, etc. from boost text
    """
    set_data = data.get(selected_set, {})
    breakdown = set_data.get("card_breakdown", {})
    if not breakdown:
        return pd.DataFrame()

    positions = card_positions.get(selected_set, {})
    total_cards = set_data.get("total_individual_cards", 1)
    total_aug = set_data.get("total_augment_value", 0)
    set_avg = total_aug / total_cards if total_cards > 0 else 0

    # Pre-compute per-card hidden values
    gen_cards = boost_gen.get(selected_set, {})
    scale_cards = scaling.get(selected_set, {})
    fx_cards = boost_fx.get(selected_set, {})

    rows = []
    for card_name, info in breakdown.items():
        own_aug = info.get("augment_each", 0)
        count = info.get("count", 1)

        # Cascade: boost-card generation
        n_gen = gen_cards.get(card_name, 0)
        cascade = n_gen * set_avg if n_gen > 0 else 0

        # Scaling: variable effects
        scale_info = scale_cards.get(card_name)
        scaling_aug = scale_info["rate"] * scale_info["default_ev"] if scale_info else 0

        # Boost effect: tough, stun, damage, etc.
        fx_info = fx_cards.get(card_name)
        fx_aug = fx_info["effect_augment"] if fx_info else 0
        fx_labels = " + ".join(fx_info["effects"]) if fx_info else ""

        effective = own_aug + cascade + scaling_aug + fx_aug

        rows.append({
            "Card": card_name,
            "#": positions.get(card_name, 999),
            "Count": count,
            "Augment Each": own_aug,
            "Cascade": round(cascade, 2),
            "Scaling": round(scaling_aug, 2),
            "Effect": round(fx_aug, 2),
            "Effective": round(effective, 2),
            "Total Augment": info.get("total_augment", 0),
            "Total Effective": round(effective * count, 2),
            "Effect Tags": fx_labels,
            "Reason": info.get("reason", ""),
        })

    df = pd.DataFrame(rows).sort_values("#")
    return df


def build_suspect_df(data: dict, boost_gen: Dict[str, Dict[str, int]],
                     boost_fx: Dict[str, Dict[str, dict]]) -> pd.DataFrame:
    """Find cards that might have incorrect augment values."""
    rows = []
    for set_code, set_data in data.items():
        breakdown = set_data.get("card_breakdown", {})
        product_info = SET_LOOKUP.get(set_code)
        product_name = product_info[0] if product_info else set_code
        gen_cards = boost_gen.get(set_code, {})
        fx_cards = boost_fx.get(set_code, {})

        for card_name, info in breakdown.items():
            reason = info.get("reason", "").lower()
            aug = info.get("augment_each", 0)
            flags = []

            if "boost icon" in reason and aug == 0:
                flags.append("Boost icons but augment=0")
            if "no relevant" in reason:
                card_lower = card_name.lower()
                if "minion" in card_lower or "drone" in card_lower or "guard" in card_lower:
                    flags.append("Possible minion unchecked")
            if aug >= 3:
                flags.append("High augment (review)")
            if card_name in gen_cards:
                flags.append(f"Boost cascade (+{gen_cards[card_name]} card)")
            if card_name in fx_cards and aug == 0:
                fx_info = fx_cards[card_name]
                tags = " + ".join(fx_info["effects"])
                flags.append(f"Boost effect +{fx_info['effect_augment']} ({tags})")

            if flags:
                rows.append({
                    "Product": product_name,
                    "Set": set_code,
                    "Card": card_name,
                    "Augment": aug,
                    "Reason": info.get("reason", ""),
                    "Flags": " | ".join(flags),
                })
    return pd.DataFrame(rows)


# ── Load data ──
if not DATA_PATH.exists():
    st.error(f"Data file not found: {DATA_PATH}")
    st.stop()

data = load_data(str(DATA_PATH))
card_positions = load_card_positions(str(CARDS_PATH))
boost_gen_cards = load_boost_gen_cards(str(CARDS_PATH))
scaling_cards = load_scaling_cards(str(CARDS_PATH))
boost_effects = load_boost_effects(str(CARDS_PATH))

# ── Sidebar ──
st.sidebar.title("MC Augment Inspector")
st.sidebar.caption(f"{len(data)} encounter sets loaded")

view = st.sidebar.radio(
    "View",
    ["Browse by Set", "Boost Cascade", "Scaling Effects", "Suspect Cards", "All Cards Search"],
    index=0,
)

# ── Main content ──

if view == "Browse by Set":
    st.title("Encounter Set Browser")

    # Build product selector
    product_names = [p["name"] for p in PRODUCTS]
    selected_product = st.selectbox("Select Product", product_names)

    # Get the selected product's sets
    product = next(p for p in PRODUCTS if p["name"] == selected_product)

    # Show encounter sets within this product as tabs or radio
    st.subheader(f"{selected_product}")

    # Create a list of sets that exist in data
    available_sets = []
    for eno, set_code, display_name in product["sets"]:
        if set_code in data:
            available_sets.append((eno, set_code, display_name))

    if not available_sets:
        st.warning("No encounter data found for this product.")
    else:
        set_labels = [f"{eno:02d} - {display_name}" for eno, _, display_name in available_sets]
        selected_idx = st.radio(
            "Select Encounter Set",
            range(len(set_labels)),
            format_func=lambda i: set_labels[i],
            horizontal=True if len(set_labels) <= 6 else False,
        )

        _, selected_set, selected_display = available_sets[selected_idx]
        set_data = data[selected_set]

        # Detect hidden augment types in this set
        gen_in_set = boost_gen_cards.get(selected_set, {})
        scale_in_set = scaling_cards.get(selected_set, {})
        fx_in_set = boost_effects.get(selected_set, {})
        has_hidden = bool(gen_in_set or scale_in_set or fx_in_set)

        # Summary metrics
        col1, col2, col3, col4, col5 = st.columns(5)
        col1.metric("Total Cards", set_data.get("total_individual_cards", 0))
        col2.metric("Total Augment", set_data.get("total_augment_value", 0))
        col3.metric("Avg/Card", f"{set_data.get('avg_augment_per_card', 0):.3f}")
        breakdown = set_data.get("card_breakdown", {})
        col4.metric("Unique Cards", len(breakdown))

        # Compute hidden augment totals (cascade + scaling + effects)
        hidden_total = 0
        for name, n in gen_in_set.items():
            if name in breakdown:
                hidden_total += n * set_data.get("avg_augment_per_card", 0) * breakdown[name].get("count", 1)
        for name, sinfo in scale_in_set.items():
            if name in breakdown:
                hidden_total += sinfo["rate"] * sinfo["default_ev"] * breakdown[name].get("count", 1)
        for name, finfo in fx_in_set.items():
            if name in breakdown:
                hidden_total += finfo["effect_augment"] * breakdown[name].get("count", 1)
        col5.metric("Hidden Augment", f"+{hidden_total:.1f}" if hidden_total > 0 else "0")

        show_zero = st.checkbox("Show cards with augment=0", value=True)
        show_hidden = st.checkbox("Show hidden augment columns", value=has_hidden)

        # Cards table sorted by card number
        df = build_cards_df(data, selected_set, card_positions, boost_gen_cards, scaling_cards, boost_effects)

        if df.empty:
            st.warning("No card data for this set.")
        else:
            if not show_zero:
                df = df[df["Effective"] > 0]

            # Color coding by effective augment value
            def augment_color(val):
                if val == 0:
                    return "background-color: #2d2d2d; color: #888"
                elif val >= 3:
                    return "background-color: #4a1a1a; color: #ff8888"
                elif val >= 2:
                    return "background-color: #4a3a1a; color: #ffcc88"
                else:
                    return "background-color: #1a3a1a; color: #88ff88"

            def hidden_color(val):
                if val > 0:
                    return "background-color: #1a2a4a; color: #88bbff"
                return ""

            # Select columns to show
            display_cols = ["#", "Card", "Count", "Augment Each"]
            if show_hidden:
                display_cols += ["Cascade", "Scaling", "Effect", "Effective", "Total Effective"]
            else:
                display_cols += ["Total Augment"]
            display_cols += ["Reason"]

            display_df = df[display_cols]
            styled = display_df.style.map(augment_color, subset=["Augment Each"])
            if show_hidden:
                styled = (styled
                          .map(hidden_color, subset=["Cascade"])
                          .map(hidden_color, subset=["Scaling"]))

            if show_hidden:
                styled = (styled
                          .map(hidden_color, subset=["Cascade"])
                          .map(hidden_color, subset=["Scaling"])
                          .map(hidden_color, subset=["Effect"]))

            st.dataframe(styled, width="stretch", hide_index=True,
                         column_config={
                             "#": st.column_config.NumberColumn(format="%d"),
                             "Cascade": st.column_config.NumberColumn(format="%.2f"),
                             "Scaling": st.column_config.NumberColumn(format="%.2f"),
                             "Effect": st.column_config.NumberColumn(format="%.2f"),
                             "Effective": st.column_config.NumberColumn(format="%.2f"),
                             "Total Effective": st.column_config.NumberColumn(format="%.2f"),
                         })

        # ── Edit section ──
        st.divider()
        st.subheader("Edit Card Augment")

        edit_col1, edit_col2 = st.columns(2)

        with edit_col1:
            card_names = list(breakdown.keys())
            # Sort by card position
            positions = card_positions.get(selected_set, {})
            card_names_sorted = sorted(card_names, key=lambda n: positions.get(n, 999))
            selected_card = st.selectbox("Select card", card_names_sorted)

        if selected_card and selected_card in breakdown:
            card_info = breakdown[selected_card]

            with edit_col2:
                new_aug = st.number_input(
                    "Augment Each",
                    min_value=0.0,
                    max_value=10.0,
                    value=float(card_info.get("augment_each", 0)),
                    step=0.5,
                )
                new_reason = st.text_input("Reason", value=card_info.get("reason", ""))

            col_save, col_cancel = st.columns(2)
            with col_save:
                if st.button("Save Changes", type="primary", width="stretch"):
                    count = card_info.get("count", 1)
                    data[selected_set]["card_breakdown"][selected_card]["augment_each"] = new_aug
                    data[selected_set]["card_breakdown"][selected_card]["total_augment"] = new_aug * count
                    data[selected_set]["card_breakdown"][selected_card]["reason"] = new_reason

                    total_aug = sum(
                        c.get("total_augment", 0)
                        for c in data[selected_set]["card_breakdown"].values()
                    )
                    data[selected_set]["total_augment_value"] = total_aug
                    total_cards = data[selected_set].get("total_individual_cards", 1)
                    data[selected_set]["avg_augment_per_card"] = (
                        total_aug / total_cards if total_cards > 0 else 0
                    )

                    save_data(data, str(DATA_PATH))
                    st.cache_data.clear()
                    st.success(f"Updated {selected_card}")
                    st.rerun()

            with col_cancel:
                if st.button("Reset", width="stretch"):
                    st.rerun()

elif view == "Boost Cascade":
    st.title("Boost Cascade Cards")
    st.caption(
        "Cards whose boost effect generates additional boost cards. "
        "The cascade value estimates the expected augment from the extra card(s) drawn, "
        "using each set's own avg augment/card."
    )

    cascade_rows = []
    for set_code, gen_cards in sorted(boost_gen_cards.items()):
        set_data = data.get(set_code, {})
        breakdown = set_data.get("card_breakdown", {})
        total_cards = set_data.get("total_individual_cards", 1)
        total_aug = set_data.get("total_augment_value", 0)
        set_avg = total_aug / total_cards if total_cards > 0 else 0
        product_info = SET_LOOKUP.get(set_code)
        product_name = product_info[0] if product_info else set_code
        positions = card_positions.get(set_code, {})

        for card_name, n_gen in gen_cards.items():
            info = breakdown.get(card_name, {})
            own_aug = info.get("augment_each", 0)
            count = info.get("count", 1)
            cascade = n_gen * set_avg
            effective = own_aug + cascade

            cascade_rows.append({
                "Product": product_name,
                "Set": set_code,
                "#": positions.get(card_name, 999),
                "Card": card_name,
                "Own Aug": own_aug,
                "N Boost": n_gen,
                "Set Avg": round(set_avg, 3),
                "Cascade": round(cascade, 2),
                "Effective": round(effective, 2),
                "Count": count,
                "Total Cascade": round(cascade * count, 2),
                "Reason": info.get("reason", ""),
            })

    if not cascade_rows:
        st.info("No boost cascade cards found.")
    else:
        cascade_df = pd.DataFrame(cascade_rows).sort_values(["Product", "Set", "#"])

        # Summary stats
        total_cascade_cards = len(cascade_df)
        total_cascade_aug = cascade_df["Total Cascade"].sum()
        st.metric("Total cascade augment across all sets", f"{total_cascade_aug:.1f}")
        st.caption(f"{total_cascade_cards} unique cards with boost cascade effects")

        def cascade_highlight(val):
            if val >= 2:
                return "background-color: #4a1a1a; color: #ff8888"
            elif val >= 1:
                return "background-color: #4a3a1a; color: #ffcc88"
            elif val > 0:
                return "background-color: #1a2a4a; color: #88bbff"
            return ""

        styled = cascade_df.style.map(cascade_highlight, subset=["Cascade"])
        st.dataframe(styled, width="stretch", hide_index=True,
                     column_config={
                         "#": st.column_config.NumberColumn(format="%d"),
                         "Own Aug": st.column_config.NumberColumn(format="%.1f"),
                         "Set Avg": st.column_config.NumberColumn(format="%.3f"),
                         "Cascade": st.column_config.NumberColumn(format="%.2f"),
                         "Effective": st.column_config.NumberColumn(format="%.2f"),
                         "Total Cascade": st.column_config.NumberColumn(format="%.2f"),
                     })

        # Add a button to apply cascade values to the data
        st.divider()
        st.subheader("Apply Cascade to Augment Data")
        st.caption(
            "This will add the cascade augment to each card's augment_each and "
            "update the set totals. The reason will be updated to include cascade info."
        )
        if st.button("Apply All Cascade Values", type="primary"):
            changes = 0
            for set_code, gen_cards in boost_gen_cards.items():
                if set_code not in data:
                    continue
                set_data = data[set_code]
                breakdown = set_data.get("card_breakdown", {})
                total_cards = set_data.get("total_individual_cards", 1)
                # Use current total (before cascade) for avg calculation
                total_aug = set_data.get("total_augment_value", 0)
                set_avg = total_aug / total_cards if total_cards > 0 else 0

                for card_name, n_gen in gen_cards.items():
                    if card_name not in breakdown:
                        continue
                    info = breakdown[card_name]
                    cascade = round(n_gen * set_avg, 2)
                    old_aug = info.get("augment_each", 0)
                    new_aug = round(old_aug + cascade, 2)
                    count = info.get("count", 1)

                    info["augment_each"] = new_aug
                    info["total_augment"] = round(new_aug * count, 2)
                    old_reason = info.get("reason", "")
                    if "cascade" not in old_reason.lower():
                        info["reason"] = f"{old_reason} + Cascade ({n_gen} boost card, +{cascade:.2f})"
                    changes += 1

                # Recompute set totals
                new_total = sum(
                    c.get("total_augment", 0)
                    for c in breakdown.values()
                )
                set_data["total_augment_value"] = round(new_total, 2)
                set_data["avg_augment_per_card"] = round(
                    new_total / total_cards, 3
                ) if total_cards > 0 else 0

            save_data(data, str(DATA_PATH))
            st.cache_data.clear()
            st.success(f"Applied cascade to {changes} cards across {len(boost_gen_cards)} sets")
            st.rerun()

elif view == "Scaling Effects":
    st.title("Scaling Boost Effects")
    st.caption(
        "Cards whose boost effect value depends on game state (player count, "
        "minions in play, schemes in play, etc.). The augment shown is an "
        "**expected value (EV)** estimate using default assumptions."
    )

    # Category filter
    cat_options = ["All", "player_count", "per_trait_minion", "per_scheme",
                   "per_counter", "other_scaling"]
    selected_cat = st.selectbox("Filter by category", cat_options,
                                format_func=lambda x: {
                                    "All": "All",
                                    "player_count": "Per Hero/Player",
                                    "per_trait_minion": "Per Trait Minion",
                                    "per_scheme": "Per Scheme",
                                    "per_counter": "Per Counter",
                                    "other_scaling": "Other Scaling",
                                }.get(x, x))

    rows = []
    for set_code, cards in sorted(scaling_cards.items()):
        set_data = data.get(set_code, {})
        breakdown = set_data.get("card_breakdown", {})
        product_info = SET_LOOKUP.get(set_code)
        product_name = product_info[0] if product_info else set_code
        positions = card_positions.get(set_code, {})

        for card_name, info in cards.items():
            if selected_cat != "All" and info["category"] != selected_cat:
                continue

            card_bd = breakdown.get(card_name, {})
            own_aug = card_bd.get("augment_each", 0)
            count = card_bd.get("count", 1)
            rate = info["rate"]
            ev_count = info["default_ev"]
            scaling_aug = round(rate * ev_count, 2)
            effective = round(own_aug + scaling_aug, 2)

            rows.append({
                "Product": product_name,
                "Set": set_code,
                "#": positions.get(card_name, 999),
                "Card": card_name,
                "Category": info["category"],
                "Variable": info["variable"],
                "Own Aug": own_aug,
                "Rate": rate,
                "EV Count": ev_count,
                "Scaling Aug": scaling_aug,
                "Effective": effective,
                "Count": count,
                "Reason": card_bd.get("reason", ""),
            })

    if not rows:
        st.info("No scaling effects found for this filter.")
    else:
        sdf = pd.DataFrame(rows).sort_values(["Category", "Product", "#"])

        # Summary by category
        st.subheader("Summary by Category")
        cat_summary = sdf.groupby("Category").agg(
            Cards=("Card", "count"),
            Total_Scaling=("Scaling Aug", "sum"),
        ).reset_index()
        cat_summary["Category"] = cat_summary["Category"].map({
            "player_count": "Per Hero/Player",
            "per_trait_minion": "Per Trait Minion",
            "per_scheme": "Per Scheme",
            "per_counter": "Per Counter",
            "other_scaling": "Other Scaling",
        })
        st.dataframe(cat_summary, width="stretch", hide_index=True)

        st.divider()

        # EV explanation
        st.caption(
            "**Rate** = augment per unit of scaling variable. "
            "**EV Count** = default expected value for that variable "
            "(e.g., 1 player, ~1.5 expected trait minions). "
            "**Scaling Aug** = Rate * EV Count."
        )

        # Adjust EV per card
        st.subheader("Adjust Expected Values")
        st.caption("Change the expected count for each scaling variable.")

        # Group unique variables for adjustment
        ev_adjustments = {}
        for _, r in sdf.iterrows():
            var = r["Variable"]
            if var not in ev_adjustments:
                ev_adjustments[var] = r["EV Count"]

        cols = st.columns(min(len(ev_adjustments), 4))
        for i, (var, default_ev) in enumerate(ev_adjustments.items()):
            with cols[i % len(cols)]:
                new_ev = st.number_input(
                    f"EV: {var}", min_value=0.0, max_value=10.0,
                    value=float(default_ev), step=0.5, key=f"ev_{var}"
                )
                ev_adjustments[var] = new_ev

        # Recompute with adjusted EVs
        for r in rows:
            r["EV Count"] = ev_adjustments.get(r["Variable"], r["EV Count"])
            r["Scaling Aug"] = round(r["Rate"] * r["EV Count"], 2)
            r["Effective"] = round(r["Own Aug"] + r["Scaling Aug"], 2)

        sdf = pd.DataFrame(rows).sort_values(["Category", "Product", "#"])

        def scaling_color(val):
            if val >= 1.5:
                return "background-color: #4a1a1a; color: #ff8888"
            elif val >= 0.5:
                return "background-color: #4a3a1a; color: #ffcc88"
            elif val > 0:
                return "background-color: #1a2a4a; color: #88bbff"
            return ""

        styled = sdf.style.map(scaling_color, subset=["Scaling Aug"])
        st.dataframe(styled, width="stretch", hide_index=True,
                     column_config={
                         "#": st.column_config.NumberColumn(format="%d"),
                         "Own Aug": st.column_config.NumberColumn(format="%.1f"),
                         "Rate": st.column_config.NumberColumn(format="%.2f"),
                         "EV Count": st.column_config.NumberColumn(format="%.1f"),
                         "Scaling Aug": st.column_config.NumberColumn(format="%.2f"),
                         "Effective": st.column_config.NumberColumn(format="%.2f"),
                     })

elif view == "Suspect Cards":
    st.title("Suspect Cards")
    st.caption("Cards that might have incorrect or missing augment values")

    df = build_suspect_df(data, boost_gen_cards, boost_effects)
    if df.empty:
        st.success("No suspect cards found!")
    else:
        st.dataframe(df, width="stretch", hide_index=True,
                     column_config={
                         "Product": st.column_config.TextColumn(width="medium"),
                         "Set": st.column_config.TextColumn(width="small"),
                         "Card": st.column_config.TextColumn(width="medium"),
                         "Augment": st.column_config.NumberColumn(width="small"),
                         "Reason": st.column_config.TextColumn(width="large"),
                         "Flags": st.column_config.TextColumn(width="large"),
                     })
        st.caption(f"{len(df)} potential issues found")

elif view == "All Cards Search":
    st.title("Search All Cards")

    search_col1, search_col2 = st.columns(2)
    with search_col1:
        search_term = st.text_input("Search card name", "")
    with search_col2:
        min_aug_filter = st.slider("Min augment each", 0, 5, 0)

    reason_filter = st.multiselect(
        "Filter by reason",
        ["No relevant effects", "1 boost icons", "2 boost icons",
         "3 boost icons", "4 boost icons", "Creates 1 minion(s)",
         "Player harm (exhaust hero)", "Villain heals 2", "Villain heals 3",
         "1 boost icons + Villain heals 2"],
    )

    rows = []
    for product in PRODUCTS:
        for eno, set_code, display_name in product["sets"]:
            set_data = data.get(set_code, {})
            breakdown = set_data.get("card_breakdown", {})
            positions = card_positions.get(set_code, {})

            for card_name, info in breakdown.items():
                rows.append({
                    "Product": product["name"],
                    "ENO": f"{eno:02d}",
                    "Set": display_name,
                    "Card": card_name,
                    "#": positions.get(card_name, 999),
                    "Augment": info.get("augment_each", 0),
                    "Total": info.get("total_augment", 0),
                    "Reason": info.get("reason", ""),
                })

    df = pd.DataFrame(rows).sort_values(["Product", "ENO", "#"])

    if search_term:
        df = df[df["Card"].str.lower().str.contains(search_term.lower())]
    if min_aug_filter > 0:
        df = df[df["Augment"] >= min_aug_filter]
    if reason_filter:
        df = df[df["Reason"].isin(reason_filter)]

    st.dataframe(df, width="stretch", hide_index=True,
                 column_config={
                     "Product": st.column_config.TextColumn(width="medium"),
                     "ENO": st.column_config.TextColumn(width="small"),
                     "#": st.column_config.NumberColumn(format="%d", width="small"),
                     "Augment": st.column_config.NumberColumn(width="small"),
                 })
    st.caption(f"Showing {len(df)} of {len(rows)} card entries")

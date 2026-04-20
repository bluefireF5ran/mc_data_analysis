"""
Marvel Champions Card Tier Viewer
Streamlit app for browsing evaluated cards with images from marvelcdb.
"""
import sys
import json
from pathlib import Path

import requests
import streamlit as st

# Add project root to path for imports
project_root = Path(__file__).resolve().parent
src_root = project_root / "src"
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(src_root))

from mcda.analytics.balance.text_parser import CardTextParser
from mcda.analytics.core.universal_context import build_universal_context
from mcda.analytics.core.mechanic_values import DRAW_VALUE_UI, EFFECT_ZERO_THRESHOLD, TIER_EXPLANATIONS

# ── Config ────────────────────────────────────────────────────────────────
DATA_PATH = Path(__file__).parent / "data" / "processed" / "card_tier_list.json"
MECH_PATH = Path(__file__).parent / "data" / "processed" / "mechanic_values.json"
IMAGE_BASE = "https://marvelcdb.com/bundles/cards/{}.jpg"
FILTER_CACHE = Path(__file__).parent / ".streamlit" / "filter_cache.json"

TIER_COLORS = {
    "S+": "#FF4500",
    "S": "#FFD700",
    "A": "#32CD32",
    "B": "#4169E1",
    "C": "#808080",
    "D": "#FF8C00",
    "E": "#FF8C00",
    "F": "#DC143C",
}

FACTION_COLORS = {
    "basic": "#A9A9A9",
    "aggression": "#DC143C",
    "justice": "#FFD700",
    "leadership": "#4169E1",
    "protection": "#32CD32",
    "hero": "#9B59B6",
    "pool": "#E91E63",
    "campaign": "#FF6F00",
    "pvp": "#FF1493",
}

FACTION_LABELS = {
    "basic": "Basic",
    "aggression": "Aggression",
    "justice": "Justice",
    "leadership": "Leadership",
    "protection": "Protection",
    "hero": "Hero-Specific",
    "pool": "Pool",
    "campaign": "Campaign",
    "pvp": "PvP-Exclusive",
}


# ── Data loading ──────────────────────────────────────────────────────────
@st.cache_data
def load_cards() -> list:
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data["all_cards_ranked"]


@st.cache_data
def load_mechanics() -> dict:
    with open(MECH_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

@st.cache_data
def load_card_text_lookup() -> dict:
    """Load card text data indexed by code for quick lookup."""
    cat_path = Path(__file__).parent / "data" / "processed" / "categorized_cards.json"
    try:
        with open(cat_path, "r", encoding="utf-8") as f:
            cards = json.load(f)
        return {c["code"]: c for c in cards if "code" in c}
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

@st.cache_data(ttl=3600, show_spinner=False)
def fetch_image(code: str) -> bytes | None:
    """Fetch card image from marvelcdb. Returns None on failure."""
    try:
        resp = requests.get(IMAGE_BASE.format(code), timeout=5)
        if resp.status_code == 200 and len(resp.content) > 1000:
            return resp.content
    except Exception:
        pass
    return None


def get_effect_breakdown_details(card_text: str | None, breakdown: dict) -> dict:
    """
    Parse card text and generate detailed effect breakdowns showing:
    - What was parsed (damage count, threat count, etc)
    - Context baseline values
    - Calculation details
    """
    if not card_text:
        return {}
    
    try:
        parser = CardTextParser()
        parsed = parser.parse(card_text)
        ctx = build_universal_context()
        
        details = {}
        
        # Damage effects
        if parsed.damage_amounts and "damage" in breakdown:
            total_dmg = sum(parsed.damage_amounts)
            details["damage"] = {
                "parsed_value": f"{total_dmg} damage",
                "context_value": f"damage ER: {ctx.damage_er:.3f}",
                "calculation": f"{total_dmg} × {ctx.damage_er:.3f}",
                "result": breakdown["damage"]
            }
        
        # Threat effects
        if parsed.threat_amounts and "threat" in breakdown:
            total_threat = sum(parsed.threat_amounts)
            details["threat"] = {
                "parsed_value": f"{total_threat} threat",
                "context_value": f"threat ER: {ctx.threat_er:.3f}",
                "calculation": f"{total_threat} × {ctx.threat_er:.3f}",
                "result": breakdown["threat"]
            }
        
        # Draw effects
        if parsed.draw_count and "draw" in breakdown:
            details["draw"] = {
                "parsed_value": f"{parsed.draw_count} cards drawn",
                "context_value": f"draw value: {DRAW_VALUE_UI:.3f} ER/card",
                "calculation": f"{parsed.draw_count} × {DRAW_VALUE_UI:.3f}",
                "result": breakdown["draw"]
            }
        
        # Stun effects
        if parsed.stun_count and "stun" in breakdown:
            details["stun"] = {
                "parsed_value": f"{parsed.stun_count} stuns",
                "context_value": f"stun value: {ctx.stun:.3f}",
                "calculation": f"{parsed.stun_count} × {ctx.stun:.3f}",
                "result": breakdown["stun"]
            }
        
        # Confuse effects
        if parsed.confuse_count and "confuse" in breakdown:
            details["confuse"] = {
                "parsed_value": f"{parsed.confuse_count} confuses",
                "context_value": f"confuse value: {ctx.confuse:.3f}",
                "calculation": f"{parsed.confuse_count} × {ctx.confuse:.3f}",
                "result": breakdown["confuse"]
            }
        
        # Tough effects
        if parsed.tough_count and "tough" in breakdown:
            details["tough"] = {
                "parsed_value": f"{parsed.tough_count} tough",
                "context_value": f"tough value: {ctx.tough:.3f}",
                "calculation": f"{parsed.tough_count} × {ctx.tough:.3f}",
                "result": breakdown["tough"]
            }
        
        # Prevent/Block effects
        if parsed.prevent_count and "prevent" in breakdown:
            details["prevent"] = {
                "parsed_value": f"{parsed.prevent_count} damage prevented",
                "context_value": f"block value: {ctx.block:.3f}",
                "calculation": f"{parsed.prevent_count} × {ctx.block:.3f}",
                "result": breakdown["prevent"]
            }
        
        # Heal effects
        if parsed.heal_count and "heal" in breakdown:
            details["heal"] = {
                "parsed_value": f"{parsed.heal_count} HP healed",
                "context_value": f"heal ER: {ctx.heal_er:.3f}",
                "calculation": f"{parsed.heal_count} × {ctx.heal_er:.3f}",
                "result": breakdown["heal"]
            }
        
        return details
    except Exception:
        return {}


# ── Filter persistence ────────────────────────────────────────────────────
DEFAULT_FILTERS = {
    "tiers": ["S+", "S", "A"],
    "types": ["ally", "event", "upgrade", "support", "resource"],
    "factions": ["basic", "aggression", "justice", "leadership", "protection"],
    "cost_range": [0, 6],
    "sort_by": "ER Efficiency",
}


def load_filters() -> dict:
    try:
        with open(FILTER_CACHE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return dict(DEFAULT_FILTERS)


def save_filters(filters: dict) -> None:
    FILTER_CACHE.parent.mkdir(parents=True, exist_ok=True)
    with open(FILTER_CACHE, "w", encoding="utf-8") as f:
        json.dump(filters, f)


# ── Page setup ────────────────────────────────────────────────────────────
st.set_page_config(page_title="MC Card Tiers", layout="wide")
st.title("Marvel Champions - Card Tier List")

all_cards = load_cards()
mech_data = load_mechanics()

# ── Sidebar filters ──────────────────────────────────────────────────────
cached = load_filters()

with st.sidebar:
    st.header("Filters")

    search = st.text_input("Search card name", "").strip().lower()

    tiers = st.multiselect(
        "Tier",
        options=["S+", "S", "A", "B", "C", "D", "E", "F"],
        default=cached.get("tiers", DEFAULT_FILTERS["tiers"]),
    )

    types = st.multiselect(
        "Card type",
        options=["ally", "event", "upgrade", "support", "resource", "player_side_scheme"],
        default=cached.get("types", DEFAULT_FILTERS["types"]),
    )

    factions = st.multiselect(
        "Faction",
        options=["basic", "aggression", "justice", "leadership", "protection", "hero", "pool", "campaign", "pvp"],
        default=cached.get("factions", DEFAULT_FILTERS["factions"]),
    )

    cost_default = tuple(cached.get("cost_range", DEFAULT_FILTERS["cost_range"]))
    cost_range = st.slider("Cost", -1, 6, cost_default)

    sort_options = ["ER Efficiency", "Raw Score", "Cost", "Name"]
    sort_default = cached.get("sort_by", DEFAULT_FILTERS["sort_by"])
    sort_index = sort_options.index(sort_default) if sort_default in sort_options else 0
    sort_by = st.selectbox(
        "Sort by",
        sort_options,
        index=sort_index,
    )

    # Persist current filter state
    save_filters({
        "tiers": tiers,
        "types": types,
        "factions": factions,
        "cost_range": list(cost_range),
        "sort_by": sort_by,
    })

    st.divider()

    # ── Model reference stats ─────────────────────────────────────────────
    with st.expander("Model Reference Stats"):
        st.markdown("**Villain Stats (Standard mode, augmented)**")
        vs = mech_data["foundational_constants"]["villain_stats"]
        augment_per_card = vs.get("avg_augment_per_card", 1.131)
        st.caption(f"ATK: {vs['avg_atk']:.3f} · SCH: {vs['avg_sch']:.3f} · "
                   f"Augment: {augment_per_card:.3f}/card")
        st.caption(f"Standard: ATK {vs['standard']['base_atk']:.2f}+{augment_per_card:.2f}={vs['standard']['aug_atk']:.2f} · "
                   f"SCH {vs['standard']['base_sch']:.2f}+{augment_per_card:.2f}={vs['standard']['aug_sch']:.2f} · "
                   f"HP: {vs['standard']['total_hp_to_defeat']:.0f}")
        st.caption(f"Expert:   ATK {vs['expert']['base_atk']:.2f}+{augment_per_card:.2f}={vs['expert']['aug_atk']:.2f} · "
                   f"SCH {vs['expert']['base_sch']:.2f}+{augment_per_card:.2f}={vs['expert']['aug_sch']:.2f} · "
                   f"HP: {vs['expert']['total_hp_to_defeat']:.0f}")

        st.markdown("**Minion Stats**")
        ms = mech_data["foundational_constants"]["minion_stats"]
        for mtype in ["encounter", "nemesis"]:
            m = ms[mtype]
            st.caption(f"{mtype.title()}: HP={m['avg_hp']:.2f} ATK={m['avg_atk']:.2f} SCH={m['avg_sch']:.2f}")

        st.markdown("**Minion Spawn Costs**")
        sc = mech_data["mechanic_values"].get("minion_spawn_costs", {})
        for mtype in ["encounter_minion", "nemesis_minion"]:
            if mtype in sc:
                s = sc[mtype]
                st.caption(f"{mtype.replace('_', ' ').title()}: "
                           f"clearance {s['clearance_cost_er']:.1f} + "
                           f"1 attack {s['threat_per_attack_er']:.1f} = "
                           f"**{s['total_cost_er']:.1f} ER**")

    st.divider()
    st.caption("Data from Card Tiering Engine (game-wide averages)")

# ── Filter cards ──────────────────────────────────────────────────────────
filtered = [
    c for c in all_cards
    if c["tier"] in tiers
    and c["type"] in types
    and c["faction"] in factions
    and cost_range[0] <= c["cost"] <= cost_range[1]
    and (not search or search in c["name"].lower())
]

# ── Sort ──────────────────────────────────────────────────────────────────
sort_key = {
    "ER Efficiency": "er_efficiency",
    "Raw Score": "raw_score",
    "Cost": "cost",
    "Name": "name",
}[sort_by]
reverse = sort_by != "Name"
filtered.sort(key=lambda c: c[sort_key], reverse=reverse)

# ── Summary stats ─────────────────────────────────────────────────────────
col1, col2, col3 = st.columns(3)
col1.metric("Cards shown", f"{len(filtered)} / {len(all_cards)}")
if filtered:
    col2.metric("Avg efficiency", f"{sum(c['er_efficiency'] for c in filtered) / len(filtered):.2f}")
    tier_counts = {}
    for c in filtered:
        tier_counts[c["tier"]] = tier_counts.get(c["tier"], 0) + 1
    summary = "  ".join(f"**{t}**: {tier_counts.get(t, 0)}" for t in ["S+", "S", "A", "B", "C", "D", "F"])
    col3.markdown(summary)

st.divider()

# ── Card grid ─────────────────────────────────────────────────────────────
COLS = 4

for i in range(0, len(filtered), COLS):
    row_cards = filtered[i : i + COLS]
    columns = st.columns(COLS, gap="small")

    for j, card in enumerate(row_cards):
        with columns[j]:
            # Tier badge
            tier = card["tier"]
            color = TIER_COLORS.get(tier, "#888")
            st.markdown(
                f'<p style="margin:0; font-size:1.4em; font-weight:bold; '
                f'color:{color}; text-align:center;">'
                f'Tier {tier}</p>',
                unsafe_allow_html=True,
            )

            # Card image
            img_data = fetch_image(card["code"])
            if img_data:
                st.image(img_data, width="stretch")
            else:
                st.markdown(
                    f'<div style="height:250px; display:flex; align-items:center; '
                    f'justify-content:center; background:#2a2a2a; border-radius:8px; '
                    f'text-align:center; color:#aaa; padding:10px;">'
                    f'{card["name"]}</div>',
                    unsafe_allow_html=True,
                )

            # Card info
            faction_color = FACTION_COLORS.get(card["faction"], "#888")
            faction_label = FACTION_LABELS.get(card["faction"], card["faction"].title())
            tags = []
            if card.get("is_campaign"):
                tags.append('<span style="color:#FF6F00">Campaign</span>')
            if card.get("is_hero_specific"):
                tags.append('<span style="color:#9B59B6">Hero</span>')
            if card.get("is_pvp"):
                tags.append('<span style="color:#E91E63">PvP</span>')
            tag_str = f' [{" · ".join(tags)}]' if tags else ''
            st.markdown(
                f'**{card["name"]}**{tag_str}<br>'
                f'<span style="color:{faction_color}">{faction_label}</span> '
                f'{card["type"].title()} · Cost {card["cost"]}<br>'
                f'Eff: **{card["er_efficiency"]:.2f}** · Score: {card["raw_score"]:.1f}',
                unsafe_allow_html=True,
            )

            # Expandable breakdown
            with st.expander("Breakdown"):
                # Filter to non-zero values only
                def is_nonzero(val):
                    return isinstance(val, (int, float)) and abs(val) > EFFECT_ZERO_THRESHOLD
                
                # ── 1. Parsed Effects (what the parser detected) ──
                st.subheader("1. Detected Effects")
                raw_bd = card.get("breakdown", {})
                if raw_bd:
                    nonzero_effects = {k: v for k, v in raw_bd.items() if is_nonzero(v)}
                    if nonzero_effects:
                        # Chart of detected effects
                        st.bar_chart(
                            data={
                                "Effect": list(nonzero_effects.keys()),
                                "Value": list(nonzero_effects.values()),
                            },
                            x="Effect",
                            y="Value",
                            height=250,
                        )
                        
                        # Detailed effect breakdown
                        card_text_lookup = load_card_text_lookup()
                        card_text = card_text_lookup.get(card["code"], {}).get("text", None)
                        effect_details = get_effect_breakdown_details(card_text, nonzero_effects)
                        
                        st.markdown("**Effect Breakdown with Details:**")
                        total_raw = 0
                        for effect_name in sorted(nonzero_effects.keys()):
                            value = nonzero_effects[effect_name]
                            total_raw += value
                            
                            # Show basic effect
                            st.caption(f"• **{effect_name}**: {value:+.3f} ER")
                            
                            # Show details if available
                            if effect_name in effect_details:
                                detail = effect_details[effect_name]
                                detail_html = f"""
                                <div style="margin-left: 20px; padding: 6px 8px; background: #f5f5f5; border-left: 2px solid #999; font-size: 0.9em; color: #333;">
                                <span style="color: #666;">Parsed: {detail['parsed_value']}</span><br>
                                <span style="color: #666;">Context: {detail['context_value']}</span><br>
                                <span style="color: #555;"><code>{detail['calculation']} = {detail['result']:.3f}</code></span>
                                </div>
                                """
                                st.markdown(detail_html, unsafe_allow_html=True)
                        
                        st.caption(f"**Subtotal (raw effects)**: {total_raw:.3f} ER")
                    else:
                        st.info("No meaningful card effects detected")
                else:
                    st.info("No effects parsed from card text")

                # ── 2. Effect Value Pipeline ──
                st.subheader("2. Effect Value Calculation")
                raw = card.get("effect_value_raw", 0)
                res_factor = card["restriction_factor"]
                res_adj = card.get("restriction_adjustment", 0)
                vers = card.get("versatility_bonus", 0)
                final_eff = card["effect_value"]
                
                pipeline_html = f"""
                <div style="font-family: monospace; background: #f0f0f0; padding: 12px; border-radius: 8px; font-size: 0.9em; color: #1a1a1a;">
                <b style="color: #1a1a1a;">Raw Effect Value</b><br>
                {raw:.3f} ER
                <br><br>
                """
                
                if abs(res_factor - 1.0) > 0.005 or abs(res_adj) > 0.005:
                    pipeline_html += f"""
                <b style="color: #1a1a1a;">Restriction Adjustment</b><br>
                × {res_factor:.3f} (factor)<br>
                {res_adj:+.3f} (adjustment)<br>
                Subtotal: {raw * res_factor + res_adj:.3f} ER
                <br><br>
                """
                
                if abs(vers) > 0.005:
                    pipeline_html += f"""
                <b style="color: #1a1a1a;">Versatility Bonus</b><br>
                +{vers:.3f} ER (can be used in multiple contexts)
                <br><br>
                """
                
                pipeline_html += f"""
                <b style="color: #1a1a1a;">Final Effect Value</b><br>
                <span style="color: #2E7D32; font-weight: bold;">{final_eff:.3f} ER</span>
                </div>
                """
                st.markdown(pipeline_html, unsafe_allow_html=True)

                # ── 3. Total Card Score ──
                st.subheader("3. Total Card Score")
                components = [
                    ("base_stat_value", "Base Stats", "Damage/Threat from card stats (ATK/THW/DEF)"),
                    ("effect_value", "Effects", "Value from active card effects"),
                    ("block_value", "Block Value", "Value from preventing incoming damage"),
                    ("cost_penalty", "Cost Penalty", "Negative value from card cost"),
                    ("tempo_tax", "Tempo Tax", "Negative value from activation cost/setup"),
                    ("board_slot_cost", "Board Slot Cost", "Negative value from occupying deck space"),
                ]
                
                score_breakdown = []
                for key, label, description in components:
                    val = card.get(key, 0)
                    if is_nonzero(val):
                        score_breakdown.append((label, val, description))
                
                if score_breakdown:
                    # Display each component with explanation
                    for label, val, description in score_breakdown:
                        sign = "+" if val > 0 else ""
                        color = "#2E7D32" if val > 0 else "#C62828"
                        st.markdown(
                            f"""
                            <div style="margin: 8px 0; padding: 8px; background: #f9f9f9; border-left: 3px solid {color}; border-radius: 4px; color: #1a1a1a;">
                            <b style="color: #1a1a1a;">{label}</b>: <span style="color: {color}; font-weight: bold;">{sign}{val:.3f}</span> ER<br>
                            <span style="font-size: 0.85em; color: #555;">{description}</span>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )
                    
                    # Final sum
                    computed_sum = sum(v for _, v, _ in score_breakdown)
                    st.markdown(
                        f"""
                        <div style="margin-top: 12px; padding: 12px; background: #e3f2fd; border-radius: 8px; text-align: center; color: #1a1a1a;">
                        <b style="color: #1a1a1a;">Raw Card Score</b> = <span style="font-size: 1.1em; color: #1565c0; font-weight: bold;">{card['raw_score']:.3f} ER</span>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                    
                    # Tier explanation
                    tier = card["tier"]
                    tier_color = TIER_COLORS.get(tier, "#888")
                    st.markdown(
                        f"<div style='text-align: center; margin-top: 8px; color: #1a1a1a;'>"
                        f"<span style='color: {tier_color}; font-weight: bold; font-size: 1.1em;'>Tier {tier}</span> "
                        f"<span style='color: #555;'>({TIER_EXPLANATIONS.get(tier, 'Unknown')})</span>"
                        f"</div>",
                        unsafe_allow_html=True,
                    )
                else:
                    st.info("Card has no meaningful value components")

"""
Marvel Champions Card Tier Viewer
Streamlit app for browsing evaluated cards with images from marvelcdb.

Tabs:
  1. Card Tier List — 4-column grid with tier badges
  2. Card Detail — full-width ERT pipeline view for a selected card
  3. Export for Audit — filtered JSON download + Gemini prompt
"""
import sys
import json
from pathlib import Path

import requests
import streamlit as st
import plotly.graph_objects as go

# Add project root to path for imports
project_root = Path(__file__).resolve().parent
src_root = project_root / "src"
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(src_root))

from mcda.analytics.balance.text_parser import CardTextParser
from mcda.analytics.core.universal_context import build_universal_context
from mcda.analytics.core.mechanic_values import DRAW_VALUE_UI, EFFECT_ZERO_THRESHOLD, TIER_EXPLANATIONS, RESOURCE_COLORS

# ── Config ────────────────────────────────────────────────────────────────
DATA_PATH = Path(__file__).parent / "data" / "processed" / "card_tier_list.json"
MECH_PATH = Path(__file__).parent / "data" / "processed" / "mechanic_values.json"
RESOURCE_PATH = Path(__file__).parent / "data" / "processed" / "resource_card_scores.json"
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
def load_resource_scores() -> list:
    try:
        with open(RESOURCE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


@st.cache_data
def load_hero_kit_scores() -> list:
    """Load hero kit scores from the compute output file."""
    HERO_KIT_PATH = Path(__file__).parent / "data" / "processed" / "hero_kit_scores.json"
    try:
        with open(HERO_KIT_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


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


def is_nonzero(val):
    return isinstance(val, (int, float)) and abs(val) > EFFECT_ZERO_THRESHOLD


def apply_filters(cards, tiers, types, factions, cost_range, search):
    """Apply common filter logic to a card list."""
    return [
        c for c in cards
        if c.get("tier", c.get("grade", "")) in tiers
        and c.get("type", c.get("card_type", "")) in types
        and c.get("faction", c.get("faction_code", "")) in factions
        and cost_range[0] <= c.get("cost", 0) <= cost_range[1]
        and (not search or search in c.get("name", "").lower())
    ]


# ── Page setup ────────────────────────────────────────────────────────────
st.set_page_config(page_title="MC Card Tiers", layout="wide")
st.title("Marvel Champions - Card Tier List")

all_cards = load_cards()
mech_data = load_mechanics()
resource_scores = load_resource_scores()
card_text_lookup = load_card_text_lookup()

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
filtered = apply_filters(all_cards, tiers, types, factions, cost_range, search)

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

# ── Tab selector (session-state driven for programmatic switching) ──────
_TAB_OPTIONS = ["Card Tier List", "Card Detail", "Hero Kit Rankings", "Export for Audit"]

# Initialize active tab from query params or default
if "active_tab" not in st.session_state:
    qp_tab = st.query_params.get("tab", "")
    st.session_state.active_tab = qp_tab if qp_tab in _TAB_OPTIONS else "Card Tier List"

# When query param changes (e.g. user edits URL), sync to session state
_qp_tab = st.query_params.get("tab", "")
if _qp_tab in _TAB_OPTIONS and _qp_tab != st.session_state.active_tab:
    st.session_state.active_tab = _qp_tab

active_tab = st.radio(
    "View",
    options=_TAB_OPTIONS,
    index=_TAB_OPTIONS.index(st.session_state.active_tab),
    horizontal=True,
    label_visibility="collapsed",
)

# Sync session state if user clicks a different tab
if active_tab != st.session_state.active_tab:
    st.session_state.active_tab = active_tab
    st.query_params["tab"] = active_tab


# ══════════════════════════════════════════════════════════════════════════
# TAB 1: Card Tier List (existing grid, no inline expanders)
# ══════════════════════════════════════════════════════════════════════════
if active_tab == "Card Tier List":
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

                # Button to view full breakdown in Card Detail tab
                if st.button("Detail", key=f"detail_{card['code']}"):
                    st.session_state.active_tab = "Card Detail"
                    st.session_state.detail_card = card["name"]
                    st.query_params["card"] = card["name"]
                    st.query_params["tab"] = "Card Detail"


# ══════════════════════════════════════════════════════════════════════════
# TAB 2: Card Detail — full-width ERT pipeline view
# ══════════════════════════════════════════════════════════════════════════
elif active_tab == "Card Detail":
    # Merge all cards + resource scores for selection
    all_names = sorted(set(c["name"] for c in all_cards))
    # Pre-select from session state or query param (set by "Detail" button in grid)
    query_card = (
        st.session_state.get("detail_card", "")
        or st.query_params.get("card", "")
    )
    default_index = 0
    if query_card and query_card in all_names:
        default_index = all_names.index(query_card)
    selected_name = st.selectbox("Select a card", all_names, index=default_index)

    if selected_name:
        # Find the card in all_cards
        card = next((c for c in all_cards if c["name"] == selected_name), None)
        # Also check resource scores
        res_card = next((r for r in resource_scores if r["name"] == selected_name), None)

        if card:
            col_img, col_info = st.columns([1, 2])

            with col_img:
                img_data = fetch_image(card["code"])
                if img_data:
                    st.image(img_data, width=300)
                else:
                    st.markdown(f"*No image for {selected_name}*")

            with col_info:
                faction_color = FACTION_COLORS.get(card["faction"], "#888")
                faction_label = FACTION_LABELS.get(card["faction"], card["faction"].title())
                tier = card["tier"]
                tier_color = TIER_COLORS.get(tier, "#888")
                st.markdown(
                    f"## {selected_name}\n"
                    f"<span style='color:{faction_color}; font-weight:bold;'>{faction_label}</span> · "
                    f"{card['type'].title()} · Cost {card['cost']}\n\n"
                    f"<span style='color:{tier_color}; font-size:1.3em; font-weight:bold;'>"
                    f"Tier {tier}</span> ({TIER_EXPLANATIONS.get(tier, '')})",
                    unsafe_allow_html=True,
                )

                # Card text
                card_text_data = card_text_lookup.get(card["code"], {})
                card_text = card_text_data.get("text", "")
                if card_text:
                    import re as _re
                    clean = _re.sub(r"<[^>]+>", "", str(card_text))
                    clean = clean.replace("\n", "  \n")
                    st.markdown(f"> {clean}")

                st.markdown(f"**Efficiency**: {card['er_efficiency']:.3f} ERT/ER  |  "
                            f"**Raw Score**: {card['raw_score']:.3f}")

            st.divider()

            # ERT Pipeline Table
            st.subheader("ERT Pipeline")
            bd = card.get("breakdown", {})
            if bd:
                pipeline_steps = []
                for key, val in bd.items():
                    if isinstance(val, (int, float)) and abs(val) > EFFECT_ZERO_THRESHOLD:
                        sign = "+" if val > 0 else ""
                        pipeline_steps.append({
                            "Step": key,
                            "Value": f"{sign}{val:.3f}",
                            "Type": "resource" if "resource" in key else
                                    "restriction" if "restriction" in key or "form" in key else
                                    "effect",
                        })
                if pipeline_steps:
                    st.dataframe(
                        pipeline_steps,
                        width='stretch',
                        hide_index=True,
                    )

                # Breakdown bar chart (colored by effect category)
                nonzero_bd = {k: v for k, v in bd.items()
                              if isinstance(v, (int, float)) and abs(v) > EFFECT_ZERO_THRESHOLD}
                if nonzero_bd:
                    st.subheader("Breakdown Chart")
                    # Assign colors per breakdown key
                    _DEFAULT_BAR = "#636efa"
                    _NEGATIVE_BAR = "#ef553b"
                    _EFFECT_BAR = "#636efa"
                    _RESTRICTION_BAR = "#ab63fa"
                    _STRUCTURAL_BAR = "#00cc96"
                    bar_colors = []
                    for key in nonzero_bd:
                        # Baseline portions → gray (1.0 per icon, common to all)
                        if key.endswith("_baseline") or "resource_icons" in key:
                            bar_colors.append(RESOURCE_COLORS.get("baseline", _DEFAULT_BAR))
                        # Bonus portions → colored by resource type
                        elif "wild" in key and "bonus" in key:
                            bar_colors.append(RESOURCE_COLORS["wild"])
                        elif ("physical" in key) and "bonus" in key:
                            bar_colors.append(RESOURCE_COLORS["physical"])
                        elif ("mental" in key) and "bonus" in key:
                            bar_colors.append(RESOURCE_COLORS["mental"])
                        elif ("energy" in key) and "bonus" in key:
                            bar_colors.append(RESOURCE_COLORS["energy"])
                        # Legacy catch-all for old single-key format
                        elif "resource_wild" in key:
                            bar_colors.append(RESOURCE_COLORS["wild"])
                        elif "resource_base_physical" in key or "resource_physical" in key:
                            bar_colors.append(RESOURCE_COLORS["physical"])
                        elif "resource_base_mental" in key or "resource_mental" in key:
                            bar_colors.append(RESOURCE_COLORS["mental"])
                        elif "resource_base_energy" in key or "resource_energy" in key:
                            bar_colors.append(RESOURCE_COLORS["energy"])
                        elif "restriction" in key or "form" in key or "penalty" in key:
                            bar_colors.append(_RESTRICTION_BAR)
                        elif "structural" in key or "guaranteed" in key:
                            bar_colors.append(_STRUCTURAL_BAR)
                        elif "tempo" in key or "board_slot" in key or "cost_penalty" in key:
                            bar_colors.append(_NEGATIVE_BAR)
                        else:
                            bar_colors.append(_EFFECT_BAR)
                    fig = go.Figure(
                        go.Bar(
                            x=list(nonzero_bd.keys()),
                            y=list(nonzero_bd.values()),
                            marker_color=bar_colors,
                            text=[f"{v:+.3f}" if v < 0 else f"{v:.3f}" for v in nonzero_bd.values()],
                            textposition="auto",
                        )
                    )
                    fig.update_layout(
                        height=350,
                        margin=dict(l=20, r=20, t=10, b=60),
                        xaxis_tickangle=-35,
                        yaxis_title="ERT",
                        showlegend=False,
                    )
                    st.plotly_chart(fig, width='stretch')

                    # Legend for resource colors
                    _has_resource = any("resource_" in k for k in nonzero_bd)
                    if _has_resource:
                        legend_html = "<small>"
                        if any(k.endswith("_baseline") for k in nonzero_bd):
                            legend_html += "&nbsp;&nbsp;⚪ Baseline (1.0/icon)"
                        for label, rtype in [("🟢 Wild", "wild"), ("🔴 Physical", "physical"),
                                             ("🔵 Mental", "mental"), ("🟡 Energy", "energy")]:
                            if any(rtype in k for k in nonzero_bd):
                                legend_html += f"&nbsp;&nbsp;**{label}**"
                        legend_html += "</small>"
                        st.markdown(legend_html, unsafe_allow_html=True)

                # Parsed effects table
                st.subheader("Parsed Effects")
                card_text_for_parse = card_text_lookup.get(card["code"], {}).get("text", None)
                effect_details = get_effect_breakdown_details(card_text_for_parse, nonzero_bd)
                if effect_details:
                    for eff_name, detail in effect_details.items():
                        st.markdown(
                            f"**{eff_name}**: {detail['parsed_value']}  \n"
                            f"  Context: {detail['context_value']}  \n"
                            f"  `{detail['calculation']} = {detail['result']:.3f}`"
                        )
                else:
                    st.info("No parsed effects detected for this card.")
            else:
                st.info("No breakdown data available for this card.")

            # Total score pipeline
            st.subheader("Score Computation")
            components = [
                ("base_stat_value", "Base Stats"),
                ("effect_value", "Effects"),
                ("block_value", "Block Value"),
                ("cost_penalty", "Cost Penalty"),
                ("tempo_tax", "Tempo Tax"),
                ("board_slot_cost", "Board Slot Cost"),
            ]
            for key, label in components:
                val = card.get(key, 0)
                if is_nonzero(val):
                    sign = "+" if val > 0 else ""
                    color = "#2E7D32" if val > 0 else "#C62828"
                    st.markdown(
                        f"<span style='color:{color}'>{sign}{val:.3f}</span> — {label}",
                        unsafe_allow_html=True,
                    )
            st.markdown(
                f"**Final: {card['raw_score']:.3f} ER  /  "
                f"ER = {card['cost'] + 1}  =  "
                f"Efficiency {card['er_efficiency']:.3f}**"
            )
        else:
            st.info(f"Card '{selected_name}' not found in tier list.")


# ══════════════════════════════════════════════════════════════════════════
# TAB 3: Hero Kit Rankings — sortable table of hero kit ERT scores
# ══════════════════════════════════════════════════════════════════════════
elif active_tab == "Hero Kit Rankings":
    st.header("Hero Kit Rankings")
    st.caption("ERT-based ranking of complete hero kits (hero + alter-ego + signature cards + nemesis)")

    hero_kits = load_hero_kit_scores()
    if not hero_kits:
        st.warning("No hero kit scores found. Run `python -m scripts.compute.compute_hero_kit_scores` first.")
    else:
        # Build sortable dataframe
        import pandas as pd

        df = pd.DataFrame(hero_kits)

        # Sort options
        sort_col, sort_dir = st.columns(2)
        with sort_col:
            sort_by = st.selectbox(
                "Sort by",
                options=["kit_ert", "kit_efficiency", "effective_atk", "effective_thw",
                         "effective_def", "effective_rec", "effective_hp"],
                index=0,
            )
        with sort_dir:
            ascending = st.toggle("Ascending", value=False)

        df_sorted = df.sort_values(by=sort_by, ascending=ascending)

        # Display with highlighting
        st.dataframe(
            df_sorted[["hero_name", "set_code", "kit_ert", "kit_efficiency",
                       "effective_atk", "effective_thw", "effective_def",
                       "effective_rec", "effective_hp"]],
            column_config={
                "hero_name": "Hero",
                "set_code": st.column_config.TextColumn("Set Code", width="small"),
                "kit_ert": st.column_config.NumberColumn("Kit ERT", format="%.2f"),
                "kit_efficiency": st.column_config.NumberColumn("Efficiency", format="%.2f"),
                "effective_atk": st.column_config.NumberColumn("ATK", format="%.1f"),
                "effective_thw": st.column_config.NumberColumn("THW", format="%.1f"),
                "effective_def": st.column_config.NumberColumn("DEF", format="%.1f"),
                "effective_rec": st.column_config.NumberColumn("REC", format="%.1f"),
                "effective_hp": st.column_config.NumberColumn("HP", format="%.0f"),
            },
            hide_index=True,
            use_container_width=True,
        )

        # Show component breakdown for selected hero
        st.divider()
        col1, col2 = st.columns([1, 2])
        with col1:
            selected_hero = st.selectbox(
                "Select hero for breakdown",
                options=df_sorted["hero_name"].tolist(),
                index=0,
            )
        with col2:
            if selected_hero:
                hero_data = next((h for h in hero_kits if h["hero_name"] == selected_hero), None)
                if hero_data and "components" in hero_data:
                    comp = hero_data["components"]
                    st.markdown("**Component Breakdown:**")
                    cols = st.columns(4)
                    with cols[0]:
                        st.metric("Hero ATK", f"{comp.get('hero_atk_value', 0):.2f}")
                        st.metric("Hero THW", f"{comp.get('hero_thw_value', 0):.2f}")
                    with cols[1]:
                        st.metric("Hero DEF", f"{comp.get('hero_def_value', 0):.2f}")
                        st.metric("Hero HP", f"{comp.get('hero_hp_value', 0):.2f}")
                    with cols[2]:
                        st.metric("Hero Ability", f"{comp.get('hero_ability_value', 0):.2f}")
                        st.metric("AE Recovery", f"{comp.get('ae_recovery_value', 0):.2f}")
                    with cols[3]:
                        st.metric("Nemesis Cost", f"{comp.get('nemesis_cost', 0):.2f}", delta_color="inverse")


# ══════════════════════════════════════════════════════════════════════════
# TAB 4: Export for Audit — filtered JSON download + Gemini prompt
# ══════════════════════════════════════════════════════════════════════════
elif active_tab == "Export for Audit":
    st.header("Export Cards for External Audit")

    # Export filters
    exp_col1, exp_col2 = st.columns(2)
    with exp_col1:
        exp_types = st.multiselect(
            "Type filter",
            options=["ally", "event", "upgrade", "support", "resource", "player_side_scheme"],
            default=["resource"],
            key="exp_types",
        )
        exp_factions = st.multiselect(
            "Faction filter",
            options=["basic", "aggression", "justice", "leadership", "protection", "hero", "pool", "campaign", "pvp"],
            default=["basic", "aggression", "justice", "leadership", "protection"],
            key="exp_factions",
        )
    with exp_col2:
        exp_tiers = st.multiselect(
            "Tier filter",
            options=["S+", "S", "A", "B", "C", "D", "E", "F"],
            default=["S+", "S", "A", "B", "C", "D"],
            key="exp_tiers",
        )
        exp_cost = st.slider("Cost range", -1, 6, (0, 6), key="exp_cost")
        exp_search = st.text_input("Name filter", "", key="exp_search").strip().lower()

    # Filter cards
    export_cards = apply_filters(
        all_cards, exp_tiers, exp_types, exp_factions, exp_cost, exp_search
    )
    st.caption(f"{len(export_cards)} cards match filters")

    if export_cards:
        # Build export data
        export_data = []
        for c in export_cards:
            ct = card_text_lookup.get(c["code"], {})
            export_data.append({
                "name": c["name"],
                "code": c["code"],
                "text": ct.get("text", ""),
                "cost": c["cost"],
                "type": c.get("type", c.get("card_type", "")),
                "faction": c.get("faction", c.get("faction_code", "")),
                "tier": c["tier"],
                "er_score": c["raw_score"],
                "er_efficiency": c["er_efficiency"],
                "breakdown": c.get("breakdown", {}),
                "notes": c.get("notes", ""),
            })

        export_json = json.dumps(export_data, indent=2, ensure_ascii=False)

        st.download_button(
            "Download JSON",
            data=export_json,
            file_name="mc_audit_export.json",
            mime="application/json",
        )

        st.divider()

        # Gemini prompt block
        st.subheader("Gemini Prompt Block")
        prompt = (
            "You are a Marvel Champions LCG expert. I will give you a list of cards with "
            "their ERT scores (Effective Resource Token — higher is better, 1.0 = baseline).\n"
            "For each card, tell me:\n"
            "1. Is the ERT score reasonable given community opinion?\n"
            "2. Are there hidden synergies or situational strengths the model might miss?\n"
            "3. Mark as OVERVALUED / FAIR / UNDERVALUED.\n\n"
            "Cards:\n"
            + export_json
        )

        st.text_area(
            "Copy this prompt for Gemini:",
            value=prompt,
            height=300,
            key="gemini_prompt",
        )

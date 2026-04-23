"""Tab 2: Card Detail — full-width ERT pipeline view."""

import re as _re

import plotly.graph_objects as go
import streamlit as st

from mcda.analytics.core.mechanic_values import (
    EFFECT_ZERO_THRESHOLD,
    RESOURCE_COLORS,
    TIER_EXPLANATIONS,
)

from ..config import (
    BAR_EFFECT,
    BAR_NEGATIVE,
    BAR_RESTRICTION,
    BAR_STRUCTURAL,
    FACTION_COLORS,
    FACTION_LABELS,
    TIER_COLORS,
)
from ..data_loader import fetch_image, get_effect_breakdown_details
from ..filters import is_nonzero


def render(all_cards: list, resource_scores: list, card_text_lookup: dict) -> None:
    all_names = sorted(set(c["name"] for c in all_cards))
    query_card = (
        st.session_state.get("detail_card", "")
        or st.query_params.get("card", "")
    )
    default_index = 0
    if query_card and query_card in all_names:
        default_index = all_names.index(query_card)
    selected_name = st.selectbox("Select a card", all_names, index=default_index)

    if not selected_name:
        return

    card = next((c for c in all_cards if c["name"] == selected_name), None)
    res_card = next((r for r in resource_scores if r["name"] == selected_name), None)

    if not card:
        st.info(f"Card '{selected_name}' not found in tier list.")
        return

    _render_header(card, selected_name)
    st.divider()
    _render_pipeline(card)
    _render_score(card)


def _render_header(card: dict, name: str) -> None:
    col_img, col_info = st.columns([1, 2])

    with col_img:
        img_data = fetch_image(card["code"])
        if img_data:
            st.image(img_data, width=300)
        else:
            st.markdown(f"*No image for {name}*")

    with col_info:
        faction_color = FACTION_COLORS.get(card["faction"], "#888")
        faction_label = FACTION_LABELS.get(card["faction"], card["faction"].title())
        tier = card["tier"]
        tier_color = TIER_COLORS.get(tier, "#888")
        st.markdown(
            f"## {name}\n"
            f"<span style='color:{faction_color}; font-weight:bold;'>{faction_label}</span> · "
            f"{card['type'].title()} · Cost {card['cost']}\n\n"
            f"<span style='color:{tier_color}; font-size:1.3em; font-weight:bold;'>"
            f"Tier {tier}</span> ({TIER_EXPLANATIONS.get(tier, '')})",
            unsafe_allow_html=True,
        )

        # Card text (passed in via card_text_lookup, but we don't have it here)
        # — handled in _render_pipeline below
        st.markdown(f"**Efficiency**: {card['er_efficiency']:.3f} ERT/ER  |  "
                    f"**Raw Score**: {card['raw_score']:.3f}")


def _render_pipeline(card: dict) -> None:
    bd = card.get("breakdown", {})
    if not bd:
        st.info("No breakdown data available for this card.")
        return

    # Pipeline table
    st.subheader("ERT Pipeline")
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
        st.dataframe(pipeline_steps, width='stretch', hide_index=True)

    # Breakdown chart
    nonzero_bd = {k: v for k, v in bd.items()
                  if isinstance(v, (int, float)) and abs(v) > EFFECT_ZERO_THRESHOLD}
    if nonzero_bd:
        _render_breakdown_chart(nonzero_bd)

    # Parsed effects
    st.subheader("Parsed Effects")
    card_text = card.get("_card_text")  # set by app.py from lookup
    effect_details = get_effect_breakdown_details(card_text, nonzero_bd)
    if effect_details:
        for eff_name, detail in effect_details.items():
            st.markdown(
                f"**{eff_name}**: {detail['parsed_value']}  \n"
                f"  Context: {detail['context_value']}  \n"
                f"  `{detail['calculation']} = {detail['result']:.3f}`"
            )
    else:
        st.info("No parsed effects detected for this card.")


def _render_breakdown_chart(nonzero_bd: dict) -> None:
    st.subheader("Breakdown Chart")
    bar_colors = []
    for key in nonzero_bd:
        if key.endswith("_baseline") or "resource_icons" in key:
            bar_colors.append(RESOURCE_COLORS.get("baseline", BAR_EFFECT))
        elif "wild" in key and "bonus" in key:
            bar_colors.append(RESOURCE_COLORS["wild"])
        elif ("physical" in key) and "bonus" in key:
            bar_colors.append(RESOURCE_COLORS["physical"])
        elif ("mental" in key) and "bonus" in key:
            bar_colors.append(RESOURCE_COLORS["mental"])
        elif ("energy" in key) and "bonus" in key:
            bar_colors.append(RESOURCE_COLORS["energy"])
        elif "resource_wild" in key:
            bar_colors.append(RESOURCE_COLORS["wild"])
        elif "resource_base_physical" in key or "resource_physical" in key:
            bar_colors.append(RESOURCE_COLORS["physical"])
        elif "resource_base_mental" in key or "resource_mental" in key:
            bar_colors.append(RESOURCE_COLORS["mental"])
        elif "resource_base_energy" in key or "resource_energy" in key:
            bar_colors.append(RESOURCE_COLORS["energy"])
        elif "restriction" in key or "form" in key or "penalty" in key:
            bar_colors.append(BAR_RESTRICTION)
        elif "structural" in key or "guaranteed" in key:
            bar_colors.append(BAR_STRUCTURAL)
        elif "tempo" in key or "board_slot" in key or "cost_penalty" in key:
            bar_colors.append(BAR_NEGATIVE)
        else:
            bar_colors.append(BAR_EFFECT)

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


def _render_score(card: dict) -> None:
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

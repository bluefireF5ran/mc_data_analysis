"""Tab 1: Card Tier List — 4-column grid with tier badges."""

import streamlit as st

from ..config import FACTION_COLORS, FACTION_LABELS, TIER_COLORS
from ..data_loader import fetch_image


def render(filtered: list) -> None:
    COLS = 4

    for i in range(0, len(filtered), COLS):
        row_cards = filtered[i : i + COLS]
        columns = st.columns(COLS, gap="small")

        for j, card in enumerate(row_cards):
            with columns[j]:
                _render_card(card)


def _render_card(card: dict) -> None:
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

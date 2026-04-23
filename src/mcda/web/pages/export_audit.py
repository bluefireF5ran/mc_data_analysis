"""Tab 4: Export for Audit — filtered JSON download + Gemini prompt."""

import json

import streamlit as st

from ..data_loader import load_card_text_lookup
from ..filters import apply_filters


def render(all_cards: list, card_text_lookup: dict) -> None:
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
            options=["basic", "aggression", "justice", "leadership", "protection",
                     "hero", "pool", "campaign", "pvp"],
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
    export_cards = apply_filters(all_cards, exp_tiers, exp_types, exp_factions, exp_cost, exp_search)
    st.caption(f"{len(export_cards)} cards match filters")

    if not export_cards:
        return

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

    st.text_area("Copy this prompt for Gemini:", value=prompt, height=300, key="gemini_prompt")

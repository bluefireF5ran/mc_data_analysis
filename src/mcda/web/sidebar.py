"""Sidebar filter UI and model reference stats."""

import streamlit as st

from .config import DEFAULT_FILTERS
from .filters import save_filters


def render_sidebar(cached: dict, mech_data: dict) -> dict:
    """Render sidebar filters and return current filter state."""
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
            options=["basic", "aggression", "justice", "leadership", "protection",
                     "hero", "pool", "campaign", "pvp"],
            default=cached.get("factions", DEFAULT_FILTERS["factions"]),
        )

        cost_default = tuple(cached.get("cost_range", DEFAULT_FILTERS["cost_range"]))
        cost_range = st.slider("Cost", -1, 6, cost_default)

        sort_options = ["ER Efficiency", "Raw Score", "Cost", "Name"]
        sort_default = cached.get("sort_by", DEFAULT_FILTERS["sort_by"])
        sort_index = sort_options.index(sort_default) if sort_default in sort_options else 0
        sort_by = st.selectbox("Sort by", sort_options, index=sort_index)

        save_filters({
            "tiers": tiers,
            "types": types,
            "factions": factions,
            "cost_range": list(cost_range),
            "sort_by": sort_by,
        })

        st.divider()

        # ── Model reference stats ─────────────────────────────────────────
        with st.expander("Model Reference Stats"):
            _render_model_reference(mech_data)

        st.divider()
        st.caption("Data from Card Tiering Engine (game-wide averages)")

    return {
        "search": search,
        "tiers": tiers,
        "types": types,
        "factions": factions,
        "cost_range": cost_range,
        "sort_by": sort_by,
    }


def _render_model_reference(mech_data: dict) -> None:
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

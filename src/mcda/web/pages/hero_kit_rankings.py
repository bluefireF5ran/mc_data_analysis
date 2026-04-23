"""Tab 3: Hero Kit Rankings — sortable table of hero kit ERT scores."""

import pandas as pd
import streamlit as st

from ..data_loader import load_hero_kit_scores


def render() -> None:
    st.header("Hero Kit Rankings")
    st.caption("ERT-based ranking of complete hero kits (hero + alter-ego + signature cards + nemesis)")

    hero_kits = load_hero_kit_scores()
    if not hero_kits:
        st.warning("No hero kit scores found. Run `python -m scripts.compute.compute_hero_kit_scores` first.")
        return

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

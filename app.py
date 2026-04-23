"""
Marvel Champions Card Tier Viewer
Streamlit app for browsing evaluated cards with images from marvelcdb.

Tabs:
  1. Card Tier List — 4-column grid with tier badges
  2. Card Detail — full-width ERT pipeline view for a selected card
  3. Hero Kit Rankings — sortable table of hero kit ERT scores
  4. Export for Audit — filtered JSON download + Gemini prompt
"""
import sys
from pathlib import Path

import streamlit as st

# Add project root + src to path
project_root = Path(__file__).resolve().parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / "src"))

from mcda.web.data_loader import load_cards, load_card_text_lookup, load_mechanics, load_resource_scores
from mcda.web.filters import apply_filters, load_filters
from mcda.web.sidebar import render_sidebar
from mcda.web.pages.card_tier_list import render as render_card_tier_list
from mcda.web.pages.card_detail import render as render_card_detail
from mcda.web.pages.hero_kit_rankings import render as render_hero_kit_rankings
from mcda.web.pages.export_audit import render as render_export_audit

# ── Page setup ────────────────────────────────────────────────────────────
st.set_page_config(page_title="MC Card Tiers", layout="wide")
st.title("Marvel Champions - Card Tier List")

# ── Data loading ──────────────────────────────────────────────────────────
all_cards = load_cards()
mech_data = load_mechanics()
resource_scores = load_resource_scores()
card_text_lookup = load_card_text_lookup()

# Attach card text to each card for the detail page
for card in all_cards:
    ct = card_text_lookup.get(card.get("code", ""), {})
    card["_card_text"] = ct.get("text", None)

# ── Sidebar ───────────────────────────────────────────────────────────────
cached = load_filters()
filters = render_sidebar(cached, mech_data)

# ── Filter + sort ─────────────────────────────────────────────────────────
filtered = apply_filters(
    all_cards, filters["tiers"], filters["types"],
    filters["factions"], filters["cost_range"], filters["search"],
)

sort_key = {
    "ER Efficiency": "er_efficiency",
    "Raw Score": "raw_score",
    "Cost": "cost",
    "Name": "name",
}[filters["sort_by"]]
reverse = filters["sort_by"] != "Name"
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

# ── Tab selector ──────────────────────────────────────────────────────────
_TAB_OPTIONS = ["Card Tier List", "Card Detail", "Hero Kit Rankings", "Export for Audit"]

if "active_tab" not in st.session_state:
    qp_tab = st.query_params.get("tab", "")
    st.session_state.active_tab = qp_tab if qp_tab in _TAB_OPTIONS else "Card Tier List"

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

if active_tab != st.session_state.active_tab:
    st.session_state.active_tab = active_tab
    st.query_params["tab"] = active_tab

# ── Tab dispatch ──────────────────────────────────────────────────────────
if active_tab == "Card Tier List":
    render_card_tier_list(filtered)
elif active_tab == "Card Detail":
    render_card_detail(all_cards, resource_scores, card_text_lookup)
elif active_tab == "Hero Kit Rankings":
    render_hero_kit_rankings()
elif active_tab == "Export for Audit":
    render_export_audit(all_cards, card_text_lookup)

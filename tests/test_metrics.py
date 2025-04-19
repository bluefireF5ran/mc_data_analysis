import pandas as pd
from scripts.helpers import build_encounter_deck, deck_size, mean_boost_icons

def test_rhino_deck_size():
    cards = pd.read_parquet("data/processed/raw_cards.parquet")
    scen  = pd.read_parquet("data/processed/scenario.parquet")
    rhino = scen[scen.scenario_id == "rhino"].iloc[0]

    deck = build_encounter_deck(cards, rhino, mode="normal")
    assert deck_size(deck) == 34            # 20 Rhino + 7 Standard + 7 Breakin'

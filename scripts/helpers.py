"""
helpers.py - utilidades para construir el mazo de Encuentro
y calcular métricas básicas (tamaño, icons ★, ATK/SCH medios, …).
"""
import pandas as pd

# ------------------------------------------------------------
# 1. Construir mazo de Encuentro completo (con copias)
# ------------------------------------------------------------
def build_encounter_deck(cards: pd.DataFrame,
                         scenario: pd.Series,
                         mode: str = "normal",
                         include_optional: bool = False) -> pd.DataFrame:
    """
    Devuelve DataFrame con TODAS las copias de cartas que integran el mazo.
    - cards ..... DataFrame completo (raw_cards.parquet)
    - scenario .. Fila de scenario.parquet
    - mode ...... 'normal' | 'expert'
    - include_optional .. añade los optional_sets
    """
    sets = set(scenario.mandatory_sets)
    sets.add(scenario.scenario_id)          # ← asegura el set principal

    # Añade experto si procede
    if mode.lower() == "expert":
        sets.add(scenario.expert_variant)

    # Opcionales (solo si se piden)
    if include_optional:
        sets.update(scenario.optional_sets)

    # scripts/helpers.py  (dentro de build_encounter_deck)
    deck = cards[
        (cards.faction_code == "encounter") &
        (cards.set_code.isin(sets)) &
        (~cards.type_code.isin(["villain", "main_scheme"]))   # ← nuevo filtro
    ].copy()


    # Repetimos cada fila por su 'quantity'
    deck = deck.loc[deck.index.repeat(deck["quantity"].fillna(1).astype(int))]
    deck.reset_index(drop=True, inplace=True)
    return deck

# ------------------------------------------------------------
# 2. Métricas del mazo
# ------------------------------------------------------------
def deck_size(deck_df: pd.DataFrame) -> int:
    """Número de cartas contando copias."""
    return len(deck_df)

def mean_boost_icons(deck_df: pd.DataFrame) -> float:
    """
    Media de iconos Boost ★ ponderada por copias.
    Algunas cartas no tienen campo 'boost' → se toma 0.
    """
    return deck_df["boost"].fillna(0).mean()

# ------------------------------------------------------------
# 3. Estadísticas del villano
# ------------------------------------------------------------
def villain_mean_stats(villain_df: pd.DataFrame) -> dict:
    """
    Cálculo de ATK y SCH medios, ponderados por la 'quantity' de cada fase.
    villain_df = todas las cartas type_code=='villain' del escenario.
    """
    w = villain_df["quantity"].fillna(1)
    atk = (villain_df["attack"] * w).sum() / w.sum()
    sch = (villain_df["scheme"] * w).sum() / w.sum()
    return {"atk_mean": atk, "sch_mean": sch}

"""
Funciones utilitarias para métricas de villano / mazo de encuentro.
"""
import pandas as pd

# ---------- Construcción del mazo de Encuentro ----------

def build_encounter_deck(cards: pd.DataFrame,
                         scenario: pd.Series,
                         mode: str = "normal",
                         include_optional: bool = False) -> pd.DataFrame:
    """
    Devuelve un DataFrame con todas *las copias* de cartas
    (respetando 'quantity') que forman el mazo.
    """
    sets = set(scenario.mandatory_sets)

    if mode == "expert":
        sets.add(scenario.expert_variant)   # añade 'expert' o 'expert ii'

    if include_optional:
        sets.update(scenario.optional_sets)

    deck = cards[
        (cards.faction_code == "encounter") &
        (cards.set_code.isin(sets))
    ].copy()

    # Expande por 'quantity' → cada copia es una fila
    deck = deck.loc[deck.index.repeat(deck["quantity"].fillna(1).astype(int))]
    deck.reset_index(drop=True, inplace=True)
    return deck

# ---------- Métricas básicas del mazo ----------

def deck_size(deck_df: pd.DataFrame) -> int:
    """Número total de cartas contando copias."""
    return len(deck_df)

def mean_boost_icons(deck_df: pd.DataFrame) -> float:
    """
    Media de iconos de aumento (★) ponderada por copias.
    El campo JSON es 'boost' (int o None).
    """
    return deck_df["boost"].fillna(0).mean()

# ---------- Estadísticas del villano ----------

def villain_mean_stats(villain_df: pd.DataFrame) -> dict:
    """
    Calcula ATK y SCH medios ponderados por la cantidad de cada carta
    de villano en el escenario.
    """
    w = villain_df["quantity"].fillna(1)
    atk = (villain_df["attack"] * w).sum() / w.sum()
    sch = (villain_df["scheme"] * w).sum() / w.sum()
    return {"atk_mean": atk, "sch_mean": sch}

"""
helpers.py – utilidades para construir el mazo de Encuentro
y calcular métricas (tamaño, Boost ★, ATK/SCH medios, …).
"""
import re, pandas as pd

# ------------------------------------------------------------
# Utilidades internas
# ------------------------------------------------------------
def _slug(s) -> str:
    """Normaliza a-z0-9; seguro si s es None."""
    if s is None:
        return ""
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def build_slug_map(cards_df: pd.DataFrame):
    """Mapa slug → set_code (ignora None)."""
    return {_slug(c): c for c in cards_df.set_code.unique() if c}

# ------------------------------------------------------------
# 1. Construir mazo completo (con copias)
# ------------------------------------------------------------
def build_encounter_deck(cards: pd.DataFrame,
                         scenario: pd.Series,
                         mode: str = "normal",
                         include_optional: bool = False) -> pd.DataFrame:
    """
    Devuelve DataFrame con *todas* las copias del mazo de Encuentro:
      · cards ........ DataFrame completo (raw_cards.parquet)
      · scenario ..... Fila de scenario.parquet (Series)
      · mode ......... 'normal' | 'expert'
      · include_optional .. añade optional_sets recomendados
    """
    start_envs = { _slug(e) for e in getattr(scenario, "starting_envs", []) }

    
    
    # WRECKING CREW PATCH
    if getattr(scenario, "multi_deck", False):
        # Sólo los 4 sub‑sets, excluyendo permanentes y villano/main_scheme
        decks = {}
        for sub in ("wrecker", "thunderball", "piledriver", "bulldozer"):
            sub_df = cards[
                (cards.set_code == sub) &
                (~cards.code.str.endswith("b")) &  # Quitar caras B
                (~cards.type_code.isin([
                    "villain", "environment", "side_scheme", "main_scheme"
                ]))
            ].copy()
            # Expandir copias
            sub_df = sub_df.loc[sub_df.index.repeat(
                sub_df["quantity"].fillna(1).astype(int)
            )].reset_index(drop=True)
            decks[sub] = sub_df
        return decks

    
    
    
    slug_map = build_slug_map(cards)

    def to_code(name: str):
        """Convierte nombre en set_code real si existe."""
        return slug_map.get(_slug(name), name)

    sets = {to_code(s) for s in scenario.mandatory_sets}
    sets.add(scenario.scenario_id)                    # siempre el core del villano

    if mode.lower() == "expert":
        sets.add(to_code(scenario.expert_variant))

    if include_optional:
        sets.update(to_code(s) for s in scenario.optional_sets)

    start_envs = { _slug(e) for e in getattr(scenario, "starting_envs", []) }
    deck = cards[
        (cards.faction_code == "encounter") &
        (cards.set_code.isin(sets)) &
        (~cards.type_code.isin(["villain", "main_scheme", "ally"])) &
        (~cards.code.str.endswith("b")) &                              # quita cara B
        (~(
            (cards.type_code == "environment") &                      # quita env inicial
            (cards.name.apply(_slug).isin(start_envs))
        ))
    ].copy()

    # Repetir fila por 'quantity' para contar copias
    deck = deck.loc[deck.index.repeat(deck["quantity"].fillna(1).astype(int))]
    deck.reset_index(drop=True, inplace=True)
    return deck


# ------------------------------------------------------------
# 2. Métricas del mazo
# ------------------------------------------------------------
def deck_size(deck) -> int:
    if isinstance(deck, dict):
        return sum(len(v) for v in deck.values())
    return len(deck)


def mean_boost_icons(deck) -> float:
    if isinstance(deck, dict):           # multi‑deck
        deck = pd.concat(deck.values(), ignore_index=True)
    return deck["boost"].fillna(0).mean()



# ------------------------------------------------------------
# 3. Estadísticas del villano
# ------------------------------------------------------------
def villain_mean_stats(villain_df: pd.DataFrame) -> dict:
    """ATK y SCH medios ponderados por la cantidad de cada fase."""
    w = villain_df["quantity"].fillna(1)
    return {
        "atk_mean": (villain_df["attack"] * w).sum() / w.sum(),
        "sch_mean": (villain_df["scheme"] * w).sum() / w.sum(),
    }

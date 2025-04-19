# helpers.py  ------------------------------

def build_encounter_deck(df_cards, scenario, mode="normal",
                         include_optional=False, players=1):
    """
    Devuelve DataFrame con las cartas que forman el mazo de Encuentro:
    - scenario  : fila de la tabla 'scenario' (pd.Series)
    - mode      : 'normal' | 'expert'
    - players   : 1..4   (por si luego necesitas vida/umbral × jugador)
    """
    sets = set(scenario.mandatory_sets)
    if mode == "expert":
        sets.add(scenario.expert_variant)     # p.ej. 'expert'
    # standard_variant SIEMPRE está en mandatory_sets
    if include_optional:
        sets.update(scenario.optional_sets)

    deck = df_cards[
        (df_cards.faction_code == "encounter") &
        (df_cards.set_code.isin(sets))
    ]
    return deck


def deck_size(deck_df):
    return deck_df['code'].nunique()


def mean_boost_icons(deck_df):
    return deck_df['boost_icons'].fillna(0).mean()


def villain_mean_stats(villain_df):
    """
    villain_df = todas las 'villain' cards de un escenario
                 (normal = stages I & II ; expert = II & III …).
    Devuelve dict con medias ponderadas por 'quantity' (normalmente 1 cada una)
    """
    w = villain_df.get('quantity', 1)
    atk = (villain_df['attack'] * w).sum() / w.sum()
    sch = (villain_df['scheme'] * w).sum() / w.sum()
    return {"atk_mean": atk, "sch_mean": sch}


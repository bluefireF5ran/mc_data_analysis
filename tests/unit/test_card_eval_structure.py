import pytest
from mcda.analytics.balance.card_evaluator import CardEvaluator
from mcda.analytics.core.universal_context import build_universal_context
from mcda.analytics.balance.text_parser import CardTextParser
from mcda.analytics.balance.effect_valuer import EffectValuer
from mcda.analytics.mathematical.er_model import CardEvaluation
import pandas as pd

@pytest.fixture(scope="module")
def evaluator():
    ctx = build_universal_context()
    parser = CardTextParser()
    valuer = EffectValuer(ctx)
    return CardEvaluator(valuer, parser)

def test_card_evaluation_structure(evaluator):
    """Check the structure of CardEvaluation object."""
    df = pd.read_parquet('data/processed/raw_cards.parquet')
    events = df[df['type_code'] == 'event'].head(1)

    for idx, row in events.iterrows():
        card = evaluator.evaluate_card(row)
        print(f"\nCardEvaluation object type: {type(card)}")
        print(f"\nCardEvaluation attributes:")
        for attr in dir(card):
            if not attr.startswith('_'):
                try:
                    value = getattr(card, attr)
                    if not callable(value):
                        print(f"  {attr}: {type(value).__name__} = {value}")
                except:
                    pass
# gen_regression_fixtures.py
# Run once to regenerate fixtures for test_er_model_regression.py
# Usage: python -m scripts.diagnostics.gen_regression_fixtures
import sys, json, math, pandas as pd
sys.path.insert(0, "src")
from mcda.analytics.core.universal_context import build_universal_context
from mcda.analytics.core.villain_context import ContextualValues
from mcda.analytics.balance.text_parser import CardTextParser
from mcda.analytics.balance.effect_valuer import EffectValuer
from mcda.analytics.balance.card_evaluator import CardEvaluator
from mcda.analytics.mathematical.er_model import ERModel

# Cards chosen to cover: ally, event, upgrade, support, resource — easy to reason about
TARGET_CODES = {
    # Allies (diverse costs)
    "nick_fury",   # 5-cost leadership ally
    "spider-woman_ally", # might not exist; use names
}

TARGET_NAMES = [
    # Allies
    "Nick Fury",
    "Maria Hill",
    "Hawkeye",
    "Black Cat",
    "Jessica Jones",
    # Events
    "Heroic Strike",
    "Emergency",
    "Avengers Assemble!",
    "Uppercut",
    "Swinging Web Kick",
    # Upgrades
    "Combat Training",
    "Indomitable",
    "Down Time",
    "Spider-Tracer",
    "Avengers Mansion",
    # Resources
    "Energy",
    "Strength",
    "Genius",
]

df = pd.read_parquet("data/processed/raw_cards.parquet")

ctx = build_universal_context()
parser = CardTextParser()
valuer = EffectValuer(ctx)
evaluator = CardEvaluator(valuer, parser)
er_model = ERModel()

def row_to_card(row):
    d = row.to_dict()
    d["text"] = str(d.get("text") or "")
    d["traits"] = str(d.get("traits") or "")
    return d

fixtures = {}
for name in TARGET_NAMES:
    matches = df[df["name"].str.lower() == name.lower()]
    if matches.empty:
        print(f"  NOT FOUND: {name}")
        continue
    row = matches.iloc[0]
    card = row_to_card(row)
    try:
        ev = evaluator.evaluate_card(card)
        ev = er_model.finalize(ev)
        score = round(ev.raw_score, 3)
        fixtures[name] = {
            "code": str(row.get("code", "")),
            "type_code": card["type_code"],
            "cost": int(card.get("cost") or 0) if not (isinstance(card.get("cost"), float) and math.isnan(card.get("cost"))) else 0,
            "er_score": score,
        }
        print(f"  {name:<30s} {card['type_code']:<10s} cost={fixtures[name]['cost']}  er={score}")
    except Exception as e:
        print(f"  ERROR {name}: {e}")

out = "tests/regression_fixtures.json"
with open(out, "w") as f:
    json.dump(fixtures, f, indent=2)
print(f"\nSaved {len(fixtures)} fixtures to {out}")

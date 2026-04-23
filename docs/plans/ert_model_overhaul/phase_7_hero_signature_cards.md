# Phase 7 — Hero Signature Cards: Kit-Aware Scoring

## Context

Hero signature cards are cards that belong to a specific hero's kit (faction_code = "hero", set_code = hero's set). They are mechanically diverse — events, upgrades, supports, allies, and player side schemes. The key distinction is that they are **only playable by one hero** and often have synergies with that hero's specific stats, abilities, or traits.

The current model scores signature cards using the same pipeline as generic cards, ignoring:
1. The hero's actual stats (a "deal damage equal to your ATK" event is worth more for a high-ATK hero)
2. Kit synergies (cards that become better when specific other signature cards are in play)
3. The multiplayer constraint (some signature cards are more effective with certain player counts)
4. The "unique to this hero" deckbuilding value

---

## Problem Statement

1. **Stat-dependent effects use avg hero stats** instead of the specific hero's stats. Example: "Deal X damage where X = your ATK" uses `AVG_HERO_STATS["avg_atk"] = 1.69`. But Iron Man has ATK 1, while Captain Marvel has ATK 2. These should use the hero's actual ATK.

2. **"Count equals your DEF/THW/REC" abilities**: Same issue as above. The current `_get_context_for_card()` method DOES inject hero stats into context — but only if the card dict includes `hero_atk`, `hero_thw`, etc. These fields must be populated by the compute pipeline BEFORE evaluating signature cards.

3. **Signature upgrades that "unlock" hero abilities**: Some signature upgrades modify the hero card itself (e.g., Iron Man's armor cards that add to his armor dial). These should be valued in the context of that hero's HP pool, not a generic hero.

4. **Synergy combos within the kit**: Some signature cards are weaker alone but stronger in combination. Example: a signature upgrade that costs 2 but becomes free if you played signature event X last round. The current model doesn't model intra-kit synergies.

5. **Obligation card cost**: Every hero kit includes an Obligation card that goes into the encounter deck. This is a fixed negative cost for the hero. When evaluating how good a signature card is, we should know what "tax" the hero pays in the encounter deck. (Partially handled in Phase 2 hero kit model, but not propagated to individual card scores.)

---

## Hero Signature Card Identification

```python
# Signature cards: faction_code = "hero" AND set_code matches a hero's set_code
# AND type_code is NOT "hero" or "alter_ego" (those are the hero itself)
hero_set_codes = df[df["type_code"] == "hero"]["set_code"].unique()
signature_cards = df[
    (df["faction_code"] == "hero") & 
    (df["set_code"].isin(hero_set_codes)) &
    (~df["type_code"].isin(["hero", "alter_ego"]))
]
```

---

## Hero Stat Injection Pipeline

For each signature card to be correctly evaluated, the compute pipeline must:

1. Load the hero card for the same `set_code`
2. Extract hero stats: `attack`, `thwart`, `defense`, `health`, `hand_size`, and the linked alter ego's `recover`
3. Inject these into the card dict as `hero_atk`, `hero_thw`, `hero_def`, `hero_hp`, `hero_recovery`
4. For boosted stats (from other signature cards), compute `hero_atk_boosted`, etc.

```python
def inject_hero_stats(sig_card: dict, hero_card: dict, ae_card: dict) -> dict:
    """Inject hero stats into a signature card dict for context-aware evaluation."""
    enriched = sig_card.copy()
    enriched["hero_atk"] = float(hero_card.get("attack", 0) or 0)
    enriched["hero_thw"] = float(hero_card.get("thwart", 0) or 0)
    enriched["hero_def"] = float(hero_card.get("defense", 0) or 0)
    enriched["hero_hp"] = float(hero_card.get("health", 0) or 0)
    enriched["hero_recovery"] = float(ae_card.get("recover", 0) or 0)
    return enriched
```

---

## Acceptance Criteria

- [ ] `compute_signature_card_scores.py` script exists and enriches each signature card with hero stats before evaluation.
- [ ] Stat-dependent damage ("deal X = your ATK") uses the hero's actual ATK.
- [ ] Stat-dependent thwart ("remove X threat = your THW") uses the hero's actual THW.
- [ ] Star stats (from hero card `attack_star = True`) are resolved using Phase 2's `_resolve_star_stat()`.
- [ ] All signature cards are tagged with their `hero_name` and `hero_set_code` in the output.
- [ ] Output: `data/processed/signature_card_scores.json`.
- [ ] A diagnostic report shows the top 5 heroes by average signature card ERT and the 5 weakest.
- [ ] Tests: 108 passed, 3 skipped.

---

## Step-by-Step Implementation Plan

### Step 7.1 — Examine how many signature cards have stat-dependent effects

```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -c "
import pandas as pd
df = pd.read_parquet('data/processed/raw_cards.parquet')
hero_sets = df[df['type_code'] == 'hero']['set_code'].unique()
sigs = df[(df['faction_code'] == 'hero') & df['set_code'].isin(hero_sets) & ~df['type_code'].isin(['hero','alter_ego'])]
# Cards with stat-dependent effects
import re
stat_patterns = re.compile(r'equal to your (ATK|THW|DEF|REC|RECOVER)', re.IGNORECASE)
stat_dep = sigs[sigs['text'].str.contains(stat_patterns, na=False)]
print(f'Total signature cards: {len(sigs)}')
print(f'Stat-dependent: {len(stat_dep)}')
print()
for _, r in stat_dep.head(20).iterrows():
    m = stat_patterns.search(str(r['text']))
    print(f'  [{r[\"type_code\"]:10s}] {r[\"name\"]:30s} ({r[\"set_code\"]}): ...{m.group(0) if m else \"\"}')
"
```

### Step 7.2 — Build the hero stat injection pipeline

Create `scripts/compute/compute_signature_card_scores.py`:

```python
"""
compute_signature_card_scores.py - Score all hero signature cards with kit context.

Enriches each signature card with its hero's actual stats before evaluation.
Uses CardEvaluator with hero-specific ContextualValues.

Output: data/processed/signature_card_scores.json
"""
import json
import pandas as pd
from pathlib import Path

from mcda.analytics.balance.card_evaluator import CardEvaluator
from mcda.analytics.balance.hero_evaluator import HeroEvaluator, load_hero_kit
from mcda.analytics.balance.text_parser import CardTextParser
from mcda.analytics.balance.effect_valuer import EffectValuer
from mcda.analytics.core.villain_context import ContextualValues, build_universal_context

ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = ROOT / "data" / "processed"


def inject_hero_stats(sig_card: dict, hero_card: dict, ae_card: dict) -> dict:
    """Inject hero stats into a signature card dict."""
    enriched = sig_card.copy()
    enriched["hero_atk"] = float(hero_card.get("attack") or 0)
    enriched["hero_thw"] = float(hero_card.get("thwart") or 0)
    enriched["hero_def"] = float(hero_card.get("defense") or 0)
    enriched["hero_hp"] = float(hero_card.get("health") or 0)
    enriched["hero_recovery"] = float(ae_card.get("recover") or 0) if ae_card else 3.52
    return enriched


def main():
    df = pd.read_parquet(DATA_DIR / "raw_cards.parquet")
    
    # Get all hero set codes
    heroes = df[df["type_code"] == "hero"]
    hero_sets = heroes["set_code"].dropna().unique()
    
    # Build hero stat lookup
    hero_stats_by_set = {}
    for sc in hero_sets:
        hero_row = heroes[heroes["set_code"] == sc]
        ae_rows = df[(df["type_code"] == "alter_ego") & (df["set_code"] == sc)]
        if len(hero_row) == 0:
            continue
        hero_card = hero_row.iloc[0].to_dict()
        ae_card = ae_rows.iloc[0].to_dict() if len(ae_rows) > 0 else {}
        hero_stats_by_set[sc] = (hero_card, ae_card)
    
    # Get all signature cards
    sig_cards = df[
        (df["faction_code"] == "hero") & 
        (df["set_code"].isin(hero_sets)) &
        (~df["type_code"].isin(["hero", "alter_ego"]))
    ]
    
    ctx = build_universal_context()
    base_valuer = EffectValuer(ctx)
    evaluator = CardEvaluator(base_valuer)
    
    results = []
    for _, row in sig_cards.iterrows():
        card = row.to_dict()
        set_code = card.get("set_code", "")
        
        if set_code in hero_stats_by_set:
            hero_card, ae_card = hero_stats_by_set[set_code]
            hero_name = hero_card.get("name", "Unknown Hero")
            card = inject_hero_stats(card, hero_card, ae_card)
        else:
            hero_name = "Unknown Hero"
        
        ev = evaluator.evaluate_card(card)
        results.append({
            "code": ev.code,
            "name": ev.name,
            "hero_set_code": set_code,
            "hero_name": hero_name,
            "card_type": ev.card_type,
            "cost": ev.cost,
            "er": ev.er,
            "er_value": ev.er_value,
            "efficiency": ev.efficiency,
            "tier": ev.tier,
            "breakdown": ev.effect_breakdown,
        })
    
    # Sort by efficiency
    results.sort(key=lambda x: x.get("efficiency", 0), reverse=True)
    
    out = DATA_DIR / "signature_card_scores.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    
    print(f"Scored {len(results)} signature cards → {out}")
    
    # Hero kit summary: avg signature ERT per hero
    import collections
    hero_scores = collections.defaultdict(list)
    for r in results:
        hero_scores[r["hero_name"]].append(r.get("efficiency", 0))
    
    hero_avg = {h: sum(s)/len(s) for h, s in hero_scores.items()}
    top5 = sorted(hero_avg.items(), key=lambda x: x[1], reverse=True)[:5]
    bot5 = sorted(hero_avg.items(), key=lambda x: x[1])[:5]
    
    print("\nTop 5 heroes by avg signature card ERT:")
    for h, v in top5:
        print(f"  {h:30s}: {v:.3f}")
    print("\nBottom 5 heroes by avg signature card ERT:")
    for h, v in bot5:
        print(f"  {h:30s}: {v:.3f}")

if __name__ == "__main__":
    main()
```

### Step 7.3 — Verify stat injection works in `_get_context_for_card()`

The existing `_get_context_for_card()` in `card_evaluator.py` already injects hero stats from the card dict into `ContextualValues`. Verify this works correctly:

```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -c "
from mcda.analytics.balance.card_evaluator import CardEvaluator
from mcda.analytics.balance.effect_valuer import EffectValuer
from mcda.analytics.core.villain_context import build_universal_context

ctx = build_universal_context()
valuer = EffectValuer(ctx)
evaluator = CardEvaluator(valuer)

# Simulate a signature card with hero stats injected
test_card = {
    'code': 'test',
    'name': 'Test Sig Card',
    'type_code': 'event',
    'cost': 1,
    'faction_code': 'hero',
    'text': 'Deal damage equal to your ATK.',
    'hero_atk': 3.0,  # High ATK hero (like Captain Marvel)
    'hero_thw': 1.0,
    'hero_def': 1.0,
}
ev = evaluator.evaluate_card(test_card)
print(f'ATK=3 hero: {ev.er_value:.3f} ERT')

test_card2 = {**test_card, 'hero_atk': 1.0}  # Low ATK hero
ev2 = evaluator.evaluate_card(test_card2)
print(f'ATK=1 hero: {ev2.er_value:.3f} ERT')
print(f'Difference (should be ~2x): {ev.er_value / ev2.er_value:.2f}x')
"
```

If the ratio is not ~2x, debug `_get_context_for_card()` and the stat-equal-to-ATK parsing path.

### Step 7.4 — Handle multi-form heroes

Some heroes have 3 forms (Ant-Man, Doctor Strange). Their signature cards may reference a specific form:
- "Hero Action (if Giant form)" → only valuable in Giant form (50% of turns)
- "Hero Action (if Ant form)" → only valuable in Ant form (50% of turns)

Add detection:
```python
# In text_parser.py:
form_restriction: str = ""   # "hero", "alter_ego", "giant", "ant", etc.

# In card_evaluator.py, when form_restriction is set:
if parsed.form_restriction and parsed.form_restriction not in ("hero", "alter_ego"):
    # Multi-form restriction: card is only usable in specific form
    form_fraction = GAME_CONSTANTS.get("multi_form_fraction", 0.5)  # CALIBRATED
    effect_value *= form_fraction
```

### Step 7.5 — Run diagnostics

After running the compute script:

```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -c "
import json
data = json.load(open('data/processed/signature_card_scores.json'))

# Find cards that score 0 or negative
zero_cards = [d for d in data if d['er_value'] <= 0]
print(f'Zero/negative ERT signature cards: {len(zero_cards)}')
for c in zero_cards[:10]:
    print(f'  [{c[\"card_type\"]:10s}] {c[\"name\"]:30s} ({c[\"hero_name\"]}): {c[\"er_value\"]:.3f}')

# Find cards using structural_utility fallback
struct = [d for d in data if 'structural_utility' in d.get('breakdown', {})]
print(f'\nCards using structural_utility fallback: {len(struct)}')
for c in struct[:10]:
    print(f'  {c[\"name\"]:30s}: {c[\"breakdown\"].get(\"structural_utility\", 0):.2f}')
"
```

Target: < 10% zero-ERT signature cards (many unusual effects are expected).

### Step 7.6 — Run tests

```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -m pytest tests/ --tb=short -q
.venv\Scripts\python.exe -m scripts.diagnostics.gen_regression_fixtures
```

---

## Known Risks

- `build_universal_context()` must be verified to exist in `villain_context.py`. If it doesn't, use `compute_contextual_values(universal_profile, "standard", 2)` where `universal_profile` is built from `AVG_HERO_STATS`.
- The stat injection approach relies on the `_get_context_for_card()` method checking for `hero_atk`, `hero_thw`, etc. keys. Verify the exact key names used in that method match what `inject_hero_stats()` produces.
- Some heroes have no alter ego card in the database (or the alter ego doesn't have a `recover` field). Use `AVG_HERO_STATS["avg_rec"] = 3.52` as fallback.
- Multi-form heroes (3+ forms) need special handling. Ant-Man has 4 forms. Don't hardcode `0.5` — check if the card text restricts to a specific form or applies to all forms.

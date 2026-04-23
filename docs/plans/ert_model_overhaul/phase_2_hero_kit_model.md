# Phase 2 — Hero Identity Cards & Alter-Ego: Kit-Aware Scoring

## Context

Heroes (70 cards) and alter egos (67 cards) are evaluated by `hero_evaluator.py`, but the current model treats each card in isolation. Hero stat contributions are compared to averages, not to the specific kit the hero brings. This means a hero with a powerful passive ability that synergizes with their own cards (like Spider-Man's Web-Shooters or Iron Man's armor) gets the same base score as a hero with identical raw stats but no kit synergy.

This phase models heroes as a **complete identity kit**: hero card + alter ego card + all signature cards as a system.

---

## Problem Statement

1. **Heroes are scored individually**, not as kits. A hero with ATK 1 but that gains +3 ATK from signature upgrades is undervalued.
2. **Alter ego abilities are not scored**. Alter ego recovery actions, passive effects ("while in alter ego, each round draw 1"), and setup effects are ignored.
3. **Hero "deck-defining" effects are not modeled**. Some heroes grant permanent bonuses to their aspect cards (Spider-Woman's multi-aspect support). These effects are kit-level, not card-level.
4. **Printed stats vs. "effective stats"**: Heroes with `attack_star` or `thwart_star` have variable stats (printed as *). These are not the same as printed stat values and need special handling.
5. **Form-flip cost**: Flipping from hero to alter ego (or vice versa) costs your action. The current model doesn't correctly account for the opportunity cost of form changes.

---

## Hero Kit Definition

A **hero kit** consists of:
1. **Hero card** (hero form): ATK, THW, DEF, Health, hand_size, hero ability text
2. **Alter ego card** (AE form): Recovery, AE hand_size (usually 6), AE ability text
3. **Signature cards** (set_code = hero's set_code, faction_code = "hero"): all cards unique to this hero
4. **Nemesis cards**: nemesis minions + side scheme (negative value, but part of the kit cost)

---

## ERT Model for Hero Stats

```
Hero base stats contribute to ERT in these ways:

ATK  → value_attack = ATK × damage_er
       Each point of ATK deals ~0.73 ER of damage per use of Basic Attack
THW  → value_thwart = THW × threat_er
       Each point of THW removes ~0.87 ER of threat per use of Basic Thwart
DEF  → value_defense = DEF × prevent_er
       Each point of DEF prevents ~0.59 ER of damage per Basic Defense
REC  → value_recovery = REC × heal_effectiveness × heal_er
       Each point of REC heals in alter ego form
HP   → value_hp = (HP - avg_hero_hp) × damage_soak_value_per_hp
       Extra HP beyond average adds survivability

Hero form ERT per turn (if spending all actions on basic powers):
  ERT_hero = ATK × damage_er + THW × threat_er

Alter ego ERT per turn:
  ERT_ae = REC × heal_effectiveness × heal_er (recovery action)

Form lock cost:
  = opportunity cost of staying in one form too long
  = form_lock_cost_per_turn (already in GAME_CONSTANTS)
```

---

## Acceptance Criteria

- [ ] A `HeroKit` dataclass (or dict) aggregates: hero card, alter ego card, signature cards, nemesis cards.
- [ ] `HeroEvaluator.evaluate_kit(hero_set_code)` returns a `KitEvaluation` with per-component breakdown.
- [ ] Hero stats (`attack_star`, `thwart_star`) are resolved to effective values using the most common activation condition.
- [ ] Alter ego abilities (recovery, draw, setup) are parsed and valued.
- [ ] Nemesis pack negative value (spawned minions + side scheme threat) is subtracted from kit ERT.
- [ ] A compute script `scripts/compute/compute_hero_kit_scores.py` produces `data/processed/hero_kit_scores.json`.
- [ ] Each hero's kit score can be compared to a "neutral average hero" baseline (ATK=avg, THW=avg, DEF=avg, REC=avg).
- [ ] Tests: 108 passed, 3 skipped. Regression fixtures updated if hero scores change.

---

## Step-by-Step Implementation Plan

### Step 2.1 — Build a hero kit loader

In `src/mcda/analytics/balance/hero_evaluator.py`, add:

```python
@dataclass
class HeroKit:
    """All cards associated with a hero identity."""
    set_code: str
    hero_card: dict           # type_code = "hero"
    alter_ego_card: dict      # type_code = "alter_ego"
    signature_cards: list     # faction_code = "hero", set_code = this hero
    nemesis_cards: list       # nemesis minions + side scheme

def load_hero_kit(set_code: str, df: pd.DataFrame) -> HeroKit:
    """Load all cards for a hero from the card database."""
    hero_set = df[df["set_code"] == set_code]
    
    hero_card = hero_set[hero_set["type_code"] == "hero"].iloc[0].to_dict()
    ae_cards = hero_set[hero_set["type_code"] == "alter_ego"]
    alter_ego_card = ae_cards.iloc[0].to_dict() if len(ae_cards) > 0 else {}
    
    # Signature player cards (hero-faction)
    sig_cards = hero_set[
        (hero_set["faction_code"] == "hero") & 
        (~hero_set["type_code"].isin(["hero", "alter_ego"]))
    ]
    
    # Nemesis cards (obligation, nemesis minions, nemesis side scheme)
    nemesis = hero_set[
        hero_set["type_code"].isin(["minion", "side_scheme", "obligation"]) |
        (hero_set["faction_code"] == "encounter")
    ]
    
    return HeroKit(
        set_code=set_code,
        hero_card=hero_card,
        alter_ego_card=alter_ego_card,
        signature_cards=sig_cards.to_dict("records"),
        nemesis_cards=nemesis.to_dict("records"),
    )
```

### Step 2.2 — Resolve star stats (attack_star, thwart_star)

Star stats (printed as *) are variable. Resolution rules:

| Star stat | Resolution approach |
|-----------|-------------------|
| `attack_star = 1` | ATK = hero's base ATK (the star acts as a bonus) |
| Hero text says "ATK equals X" | Parse X from hero text using regex |
| No clue in text | Fall back to `AVG_HERO_STATS["avg_atk"]` |

Add to `hero_evaluator.py`:

```python
def _resolve_star_stat(self, base_val: float, card: dict, stat: str) -> float:
    """
    Resolve a starred stat to a numeric value.
    
    Rules from AGENTS.md: card text overrides base rules.
    Try to extract the actual value from card text first.
    """
    text = str(card.get("text", "") or "")
    
    if stat == "attack":
        # Look for "ATK equals X" or "this attack deals X damage"
        m = re.search(r"deal\s+(\d+)\s+damage", text, re.IGNORECASE)
        if m:
            return float(m.group(1))
        return AVG_HERO_STATS["avg_atk"]  # Fallback
    
    elif stat == "thwart":
        m = re.search(r"remove\s+(\d+)\s+threat", text, re.IGNORECASE)
        if m:
            return float(m.group(1))
        return AVG_HERO_STATS["avg_thw"]
    
    return base_val
```

### Step 2.3 — Value alter ego abilities

Common AE ability patterns:

| Pattern | ERT value | Source |
|---------|----------|--------|
| "Recover (N)" — basic recovery action gives N+REC heals | `(N + REC) × heal_er × heal_effectiveness` | Derived |
| "Draw 1 card at start of round" | `draw_er × 1.0` per round | `DRAW_VALUE_UI` |
| "Remove 1 threat from main scheme" per round | `threat_er × 1.0` per round | `ER_BASELINES["threat_er"]` |
| "Put X card into hand" (setup) | `search_put_into_play / 2` (mild tempo gain) | CALIBRATED |
| "Reduce cost of next card by 1" | `1.0 ERT` (direct cost reduction) | DERIVED |

Add `_value_alter_ego_abilities(self, ae_card: dict) -> float` to `HeroEvaluator`.

### Step 2.4 — Model nemesis pack negative value

Every hero comes with a nemesis pack: typically 1 obligation (forced reveal, negative), 1-2 nemesis minions, 1 nemesis side scheme.

Negative contribution per hero kit:

```python
NEMESIS_PACK_COST = {
    # Obligation: forced reveal in encounter deck
    # Valued as a fraction of average treachery cost (it's part of the encounter deck)
    "obligation_penalty": -1.5,   # CALIBRATED: ~50% of avg treachery cost
    
    # Nemesis minion: if revealed, spawns a strong minion
    # Use MINION_SPAWN_COSTS["nemesis_minion"]["total_cost_er"] with probability
    # (nemesis minions appear ≈1 per game on average, triggered by obligation or scheme)
    "nemesis_minion_probability": 0.4,  # CALIBRATED
    
    # Nemesis side scheme: adds extra threat when it appears
    # Valued at side_scheme_avg_threat × threat_er with probability
    "nemesis_scheme_probability": 0.3,  # CALIBRATED
}
```

Add this calculation to `evaluate_kit()`.

### Step 2.5 — Implement `KitEvaluation` dataclass

```python
@dataclass 
class KitEvaluation:
    set_code: str
    hero_name: str
    
    # Hero form contribution
    hero_atk_value: float
    hero_thw_value: float
    hero_def_value: float
    hero_hp_value: float
    hero_ability_value: float
    
    # Alter ego contribution
    ae_recovery_value: float
    ae_ability_value: float
    
    # Nemesis pack cost (negative)
    nemesis_cost: float
    
    # Total
    kit_ert: float          # Total kit ERT value
    kit_er: float           # ER denominator (= 1, hero costs nothing to play)
    kit_efficiency: float   # kit_ert / kit_er
    
    # Effective stats (resolved stars)
    effective_atk: float
    effective_thw: float
    effective_def: float
    effective_rec: float
    effective_hp: float
```

### Step 2.6 — Create compute script

```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -m scripts.compute.compute_hero_kit_scores
```

Output `data/processed/hero_kit_scores.json`:
```json
[
  {
    "set_code": "spider-man",
    "hero_name": "Spider-Man (Peter Parker)",
    "kit_ert": 12.4,
    "kit_efficiency": 12.4,
    "components": {
      "hero_atk_value": 1.24,
      "hero_thw_value": 1.73,
      "hero_def_value": 1.18,
      "hero_hp_value": 0.5,
      "hero_ability_value": 2.1,
      "ae_recovery_value": 2.8,
      "ae_ability_value": 0.4,
      "nemesis_cost": -1.8
    }
  }
]
```

### Step 2.7 — Baseline validation

The hero kit score is a **relative comparison tool**, not an absolute ER efficiency like event cards. Compare heroes against the "neutral hero baseline":

```python
NEUTRAL_HERO_BASELINE = {
    "atk": AVG_HERO_STATS["avg_atk"],     # 1.69
    "thw": AVG_HERO_STATS["avg_thw"],     # 1.53
    "def": AVG_HERO_STATS["avg_def"],     # 1.97
    "rec": AVG_HERO_STATS["avg_rec"],     # 3.52
    "hp": AVG_HERO_STATS["avg_hp"],       # 10.786
}
```

Heroes above baseline are above-average in raw stats. Heroes below baseline compensate with ability value.

### Step 2.8 — Run tests

```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -m pytest tests/ --tb=short -q
.venv\Scripts\python.exe -m scripts.diagnostics.gen_regression_fixtures
```

---

## Known Risks

- Some heroes have 3 forms (like Doctor Strange or Ant-Man). The kit loader must handle `len(hero_forms) > 1`. Sum each form's contribution weighted by expected turns spent in that form (CALIBRATED: typically 50/50 split unless one form is clearly dominant).
- Nemesis packs for older heroes (like Spider-Man core) may have different structures. Always check `hero_set` includes all expected nemesis card types before computing the cost.
- Hero text for "star stat" resolution can be complex. If the regex fails, fallback to avg without raising an error.
- The kit ERT is not directly comparable to card ERT (event, ally, etc.) because heroes don't have a cost. Use it for **hero-vs-hero comparisons** only.

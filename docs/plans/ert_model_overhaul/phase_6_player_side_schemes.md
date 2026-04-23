# Phase 6 — Player Side Schemes: Threat Cost & When-Defeated Payoff

## Context

Player side schemes (28 cards) are a unique card type in Marvel Champions. Unlike encounter side schemes (which hurt players), player side schemes are played BY the players, adding threat to the board in exchange for a powerful "When Defeated" payoff.

The current model has **no dedicated evaluator** for player side schemes. They fall through to `_evaluate_generic()` which returns minimal scores.

---

## Problem Statement

1. **No dedicated evaluator exists**: `card_evaluator.py`'s `evaluate_card()` dispatches on `type_code`. The `player_side_scheme` type is not handled and falls to `_evaluate_generic()`.

2. **Threat cost is not modeled**: Playing a player side scheme adds `base_threat` threat to the board. This is a cost — it gives the villain free progress toward winning. This cost must be subtracted.

3. **Per-player threat scaling**: Some player side schemes have `base_threat_fixed = False`, meaning threat scales with player count. At 2P, `base_threat = 3` means 3 per player = 6 total threat. The current model ignores this.

4. **When-Defeated trigger timing**: The payoff fires when all threat is removed. The time to defeat depends on the team's thwart output. This delay creates a tempo cost that isn't modeled.

5. **Resource generation**: Player side schemes often have `resource_mental`, `resource_physical`, etc. as their card cost. They can also have `cost = 0` — playing them uses 0 resources from hand. This should be modeled as the total cost being JUST the threat added to the board (no resource cost).

6. **The card attached to a player side scheme (back_link)**: Some PSS are double-sided (back_link to a "completed" state). The completed state text is additional value.

---

## Player Side Scheme ERT Framework

```
PSS ERT = when_defeated_value - threat_cost - tempo_cost + resource_gen_value

Where:
  when_defeated_value = ERT of the "When Defeated" effect (valued same as event effects)
                       × number_of_players  (if "each player" trigger)
  
  threat_cost = base_threat × threat_per_turn_cost × expected_rounds_in_play
              = base_threat × threat_er  (direct threat added to board = ER to remove it)
              = base_threat × THREAT_COST_PER_UNIT

  tempo_cost = expected_turns_to_defeat × opportunity_cost_per_turn
             = (base_threat / team_thwart_per_turn) × form_lock_cost_per_turn
             
  resource_gen_value = resources on card × resource value
                     (paying for PSS with typed resources = that resource value)

  ER (cost) = sum of printed resources on card + 1
           OR = 0 + 1 = 1 if cost = 0
```

### Threat Cost Per Unit

```
Playing a PSS adds base_threat to the main scheme (or a side scheme).
The villain ALSO schemes this threat each villain phase.

ERT cost of 1 threat added = VILLIAN schemes that threat + player has to remove it

threat_cost_per_unit = threat_er  (ER value of removing 1 threat = ER cost of it being there)
                     = ER_BASELINES["threat_er"]  # 0.867
```

### Tempo Cost (Time to Defeat)

```
team_thwart_per_turn = avg_hero_thw × 1  (single player)
                     = 1.53 thwart per turn (from AVG_HERO_STATS)
                     + team contribution (at 2P: × 2 × utilization_rate)

expected_rounds_to_defeat = base_threat / team_thwart_per_turn_combined
                          + base_threat / ADDITIONAL_ACCELERATION_IF_FIXED

tempo_cost_per_round = GAME_CONSTANTS["form_lock_cost_per_turn"]
                     × (1 - utilization_during_thwart)  # Discount: player IS thwarting

tempo_cost = expected_rounds_to_defeat × tempo_cost_per_round
```

---

## Acceptance Criteria

- [ ] `_evaluate_player_side_scheme()` method added to `CardEvaluator`.
- [ ] Threat cost is subtracted from when-defeated value.
- [ ] `base_threat_fixed` correctly distinguishes scaling vs fixed threat.
- [ ] All 28 player side schemes are scored and saved to `data/processed/pss_scores.json`.
- [ ] Tests: 108 passed, 3 skipped.

---

## Step-by-Step Implementation Plan

### Step 6.1 — Examine the 28 player side schemes

```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -c "
import pandas as pd
df = pd.read_parquet('data/processed/raw_cards.parquet')
pss = df[df['type_code'] == 'player_side_scheme'][
    ['code','name','cost','base_threat','base_threat_fixed','faction_code','text']
]
print(pss.to_string())
"
```

Look for patterns:
- What are the most common "When Defeated" effects? (heal, draw, search, damage, remove threat)
- How many have `base_threat_fixed = True` (flat) vs scaling?
- What is the range of `base_threat`?

### Step 6.2 — Add PSS constants to `mechanic_values.py`

```python
PLAYER_SIDE_SCHEME_PARAMS = {
    # CALIBRATED: how many turns it takes a 2P team to clear a PSS
    # Team thwart = 2 × avg_hero_thw × 0.5 (utilization) = 2 × 1.53 × 0.5 ≈ 1.53/turn combined
    # For base_threat = 3: ~2 turns to clear
    "team_thwart_per_turn_2p": round(2 * AVG_HERO_STATS["avg_thw"] * 0.5, 2),  # DERIVED
    "threat_cost_per_unit": ER_BASELINES["threat_er"],  # DERIVED: same as 1 threat on board
    "tempo_cost_per_round": round(GAME_CONSTANTS["form_lock_cost_per_turn"] * 0.5, 3),  # CALIBRATED
    # When-defeated player count multiplier for "each player" effects
    "each_player_mult_2p": 1.5,  # CALIBRATED (see Phase 3 rationale)
}
```

### Step 6.3 — Implement `_evaluate_player_side_scheme()`

```python
def _evaluate_player_side_scheme(self, card: dict) -> CardEvaluation:
    """
    Player side schemes add threat to the board in exchange for when-defeated payoff.
    
    Cost model:
      - Playing the card: resource cost (printed resources on card or cost field)
      - Threat cost: base_threat × threat_er (threat added to board must be removed)
      - Tempo cost: time to defeat × opportunity cost per round
    
    Value model:
      - When Defeated effect: valued same as one-shot event effect
      - Resource generation (card itself has resource icons): subtracted from cost
    """
    text = str(card.get("text", "") or "")
    parsed = self.parser.parse(text)
    valuer = self._get_valuer_for_card(card)
    
    # 1. When-Defeated effect value (parse text)
    breakdown = valuer.value_effects(parsed, "player_side_scheme")
    when_defeated_value = sum(breakdown.values())
    
    # Scale for "each player" effects
    if parsed.draw_each_player or re.search(r"each player", text, re.IGNORECASE):
        when_defeated_value *= PLAYER_SIDE_SCHEME_PARAMS["each_player_mult_2p"]
    
    # 2. Resource cost (from printed resources or cost field)
    cost = max(0, int(_safe_float(card.get("cost", 0))))
    wild = _safe_float(card.get("resource_wild", 0))
    mental = _safe_float(card.get("resource_mental", 0))
    physical = _safe_float(card.get("resource_physical", 0))
    energy = _safe_float(card.get("resource_energy", 0))
    resource_gen_value = wild * 1.0 + (mental + physical + energy) * RESOURCE_VALUES["typed_discount_factor"]
    er = cost + 1  # ER = cost + 1
    
    # 3. Threat cost (base_threat added to board)
    base_threat = _safe_float(card.get("base_threat", 0))
    is_fixed = bool(card.get("base_threat_fixed", False))
    
    if not is_fixed:
        # Threat scales with player count (per player)
        total_threat = base_threat * GAME_CONSTANTS["num_players"]
    else:
        total_threat = base_threat
    
    threat_cost = total_threat * PLAYER_SIDE_SCHEME_PARAMS["threat_cost_per_unit"]
    
    # 4. Tempo cost (rounds to clear × opportunity cost per round)
    team_thwart = PLAYER_SIDE_SCHEME_PARAMS["team_thwart_per_turn_2p"]
    rounds_to_defeat = total_threat / max(team_thwart, 0.1)
    tempo_cost = rounds_to_defeat * PLAYER_SIDE_SCHEME_PARAMS["tempo_cost_per_round"]
    
    # 5. Total ERT
    total_value = when_defeated_value + resource_gen_value - threat_cost - tempo_cost
    
    ev = CardEvaluation(
        code=card.get("code", ""),
        name=card.get("name", ""),
        card_type="player_side_scheme",
        cost=cost,
        faction=card.get("faction_code", ""),
        effect_value=when_defeated_value,
        base_stat_value=resource_gen_value,
        cost_penalty=-threat_cost - tempo_cost,  # Combined costs
        lifetime_factor=1.0,
        effect_breakdown=breakdown,
    )
    
    ev.er = er
    ev.er_value = total_value
    ev.efficiency = total_value / er if er > 0 else 0.0
    return ev
```

### Step 6.4 — Add dispatch in `evaluate_card()`

In `CardEvaluator.evaluate_card()`:
```python
elif card_type == "player_side_scheme":
    return self._evaluate_player_side_scheme(card)
```

### Step 6.5 — Test specific PSS cards

| Card | Base Threat | When Defeated | Expected ERT |
|------|------------|---------------|-------------|
| Render Medical Aid (0 cost, 3 threat) | 3 | Each player heals 5 from characters | Moderate |
| The Power of Protection (2 cost, 2 threat) | 2 | Put 2 tough status cards | High |
| For Justice! (0 cost, 2 threat) | 2 | Remove 3 threat from main scheme | Low-Medium |

Manually verify the formula against these cards.

### Step 6.6 — Create compute script

```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -m scripts.compute.compute_pss_scores
```

Output: `data/processed/pss_scores.json`

### Step 6.7 — Run tests

```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -m pytest tests/ --tb=short -q
```

---

## Known Risks

- 28 cards is a small set. Some cards may be outliers with very unusual effects. If a card scores extremely high or low, check manually before trusting the formula.
- The "When Defeated" text parsing depends on the existing parser. If the parser doesn't correctly handle PSS-specific text patterns, add them to `text_parser.py` in this phase.
- `back_link` cards (double-sided PSS) may have additional effects on the "completed" side. Phase 6 defers this to Phase 7 (hero signature cards often use this mechanic).
- Some PSS cards belong to hero kits (signature PSS, like Angel's "Render Medical Aid"). These are part of Phase 7's hero signature card analysis. For now, score them independently.

# Phase 3 — Event Cards: Complete Parser Coverage & Correct Cost Penalties

## Context

Events (521 cards) are one-shot cards played from hand. They are the most numerous player card type and have the widest variety of effects. The current model handles about 60% of event effects correctly. The remaining 40% either:
- Return 0 ERT (parser miss, text not recognized)
- Fall through to `structural_utility_floor` (wrong category)
- Have correct patterns but wrong multipliers (based on magic numbers)

This is the most complex phase. It is broken into sub-phases by effect category.

---

## Problem Statement

### 3A — Parser Coverage Gaps

The following event effect patterns are unhandled or mishandled (from baseline_coverage.txt from Phase 0):

| Pattern | Example Cards | Issue |
|---------|--------------|-------|
| "Cancel X" effects | Nick Fury's Heroic Intuition, Counter-Punch | cancel_treachery/attack/boost exist but not valued |
| "Defeat a minion" (direct defeat, not damage) | No Thank You, Swinging Web Kick | defeat_minion valued at 0 |
| "Remove an attachment" | Jarnbjorn, Clear the Area | remove_attachment valued at 0 |
| "Put X into play from hand" (non-ally) | Strength In Numbers, Get Ready | not modeled |
| "Each player draws N" | Avengers Assemble, Battle Fury | "each player" multiplier missing |
| "Remove status cards" | Counter-Punch, Lay Down the Law | remove_status valued at 0 |
| "Redirect an attack to X" | Desperate Defense, Tackle | redirect_attack partially valued |
| "Copy/duplicate an event" | Spiritual Meditation | no model |
| "Until end of round, X gains Y" | Strength In Numbers | temporary stat boost |
| "If villain is stunned/confused, do X" | Taking Charge | conditional on status |

### 3B — Cost Penalty Miscalibration

Current cost penalties for events:
```
"event": (A=0.177, B=1.844)
```

The power-law parameters were "fitted from card pool data" but the fitting methodology is not documented. This phase will:
1. Verify the penalties against a manually-calibrated reference set.
2. If off by more than ±10%, re-derive from the card pool.

### 3C — X-Cost Events

Events with cost=-1 (X-cost) are currently modeled at X=1. This is wrong for most X-cost events where X can be 2-5. Need to model X as the expected overpay based on card pool analysis.

---

## Acceptance Criteria

- [ ] All event effect categories have at least one test card that passes a sanity-check value assertion.
- [ ] Zero events score 0.0 ERT when they have non-empty, non-flavor text (except genuine "no effect" cards).
- [ ] Cancel effects (treachery, attack, boost) are valued using rules-grounded formulas.
- [ ] Defeat-minion effects are valued at `MINION_SPAWN_COSTS["encounter_minion"]["total_cost_er"]` (≈ 4.3 ERT).
- [ ] Remove-attachment effects are valued at a derived attachment EV from `attachment_env_ev.json`.
- [ ] "Each player draws N" uses `N × DRAW_VALUE_UI × player_count_multiplier`.
- [ ] X-cost events use `avg_x_value` derived from card pool analysis (new constant in `mechanic_values.py`).
- [ ] Cost penalty parameters are verified or re-derived and documented.
- [ ] Tests: 108 passed, 3 skipped. All regression fixtures verified.

---

## ERT Formulas for Missing Effect Categories

### Cancel Effects

```
cancel_treachery_value = avg_treachery_cost
                       = TREACHERY_COSTS["average_treachery"]["base_cost_er"]  # 2.934 ER
                       × surge_chain_factor (if the cancel also stops surges)
                       Note: from AGENTS.md — "costs still paid" after cancel.
                       The value is what the player avoids suffering.

cancel_attack_value = villain_avg_atk × prevent_er  
                    = VILLAIN_STATS["avg_atk"] × ER_BASELINES["prevent_er"]
                    = 3.070 × 0.593 ≈ 1.82 ER

cancel_boost_value  = avg_encounter_boost × damage_er
                    = GAME_CONSTANTS["avg_encounter_boost"] × ER_BASELINES["damage_er"]
                    = 1.290 × 0.732 ≈ 0.944 ER
```

### Defeat Minion (Direct)

```
defeat_minion_value = MINION_SPAWN_COSTS["encounter_minion"]["total_cost_er"]
                    = 4.29 ER (hp_clearance + 1 attack threat)
                    × is_conditional_factor (if conditioned on minion being in play)
                    Note: slightly less than spawn_cost because the minion was
                    already in play when defeated (it already attacked once).
                    Adjusted: 3.32 ER (clearance only + 1 saved future attack)
```

### Remove Attachment

```
remove_attachment_value = attachment_env_ev["avg_ev"]  # from attachment_env_ev.json
                        = expected ER cost of having an attachment in play
                        (data-driven from compute_attachment_env_ev.py)
```

Load `attachment_env_ev.json` to get the current value:
```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -c "
import json; d=json.load(open('data/processed/attachment_env_ev.json'))
print(json.dumps(d, indent=2))
"
```

### Remove Status Cards

From AGENTS.md: stunned prevents next attack (≈ stun value), confused prevents next scheme (≈ confuse value).

```
remove_status_value:
  "stunned"  → removes the stun from an enemy → this is positive (you WANT enemies stunned)
               Wait — this is removing status from ENEMY = removing your advantage.
               Value = -stun_value (negative for the player if removing player advantage)
               OR it removes status from a HERO/ALLY = heals the status = positive
               
  → CRITICAL RULE (from AGENTS.md): confused cancels NEXT scheme or thwart.
    Confused on hero = bad for player. Remove confused from hero = positive.
    Confused on villain = good for player. Remove confused from villain = negative.
    
  Parse target: "remove all confused status cards from [target]"
  - target = "you" or "a hero" → POSITIVE (removing harmful status)
  - target = "villain" or "minion" → NEGATIVE (removing your advantage)
```

### Each-Player Multiplier

```
player_count = GAME_CONSTANTS["num_players"]  # 2 (baseline)
each_player_mult = player_count / 2.0 + 0.5  # Diminishing returns beyond 2P
                 # At 2P: mult = 1.5 (not 2.0, because coordination cost)
                 # At 1P: mult = 1.0 (same as single-target)
                 # At 3P: mult = 2.0
                 # At 4P: mult = 2.5
```

This multiplier should be added to `PLAYER_COUNT_MULTIPLIERS` in `mechanic_values.py`.

### X-Cost Events

```
Analyze all events with cost = -1 in raw_cards.parquet:
- Extract "X" variable from card text patterns
- Find max X mentioned ("up to X", "X where X is...")
- Compute avg_x = median X_max across all X-cost events

Current assumption: X = 1 (wrong)
Better assumption: X = 3 (typical mid-game play)
Best approach: derive per-card from card text + cost curve

Add constant:
X_COST_DEFAULT_VALUE = 3  # CALIBRATED: typical mid-game X-cost spend
```

---

## Step-by-Step Implementation Plan

### Step 3.1 — Generate baseline coverage report

```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -m scripts.diagnostics.parser_coverage > docs/plans/ert_model_overhaul/event_coverage_before.txt
```

Examine the "zero-effect event" list to prioritize which patterns to add.

### Step 3.2 — Add cancel effect values to `mechanic_values.py`

In Section F (Card Effect Values) or a new Section F1 (Cancel Effects):

```python
CANCEL_EFFECT_VALUES = {
    # DERIVED from TREACHERY_COSTS and villain stats
    "treachery": round(TREACHERY_COSTS["average_treachery"]["base_cost_er"], 3),  # 2.934
    "attack": round(VILLAIN_STATS["avg_atk"] * ER_BASELINES["prevent_er"], 3),    # 1.820
    "boost": round(GAME_CONSTANTS["avg_encounter_boost"] * ER_BASELINES["damage_er"], 3),  # 0.944
    "surge": round(TREACHERY_COSTS["average_treachery"]["base_cost_er"] * ENCOUNTER_RATES["surge_rate"], 3),  # surge chain value
}
```

### Step 3.3 — Add defeat-minion, remove-attachment values

```python
DIRECT_DEFEAT_VALUES = {
    # DERIVED: clearance cost (hp × damage_er) + 1 saved future attack
    # Minus the 1 attack that already happened (minion was in play)
    "encounter_minion": round(
        MINION_STATS["encounter"]["avg_hp"] * ER_BASELINES["damage_er"]  # clearance
        + MINION_STATS["encounter"]["avg_atk"] * ER_BASELINES["block_er"]  # 1 saved attack
        + MINION_STATS["encounter"]["avg_sch"] * ER_BASELINES["threat_er"],  # 1 saved scheme
        3
    ),
    # Note: slightly different from spawn cost because minion already acted once
}
```

For remove_attachment, load from file at startup:
```python
# In mechanic_values.py, after loading attachment_env_ev.json:
_ATTACHMENT_ENV_EV_PATH = _PROJECT_ROOT / "data" / "processed" / "attachment_env_ev.json"
_att_ev_data: Dict[str, Any] = {}
if _ATTACHMENT_ENV_EV_PATH.exists():
    with open(_ATTACHMENT_ENV_EV_PATH, encoding="utf-8") as f:
        _att_ev_data = json.load(f)

REMOVE_ATTACHMENT_VALUE = _att_ev_data.get("avg_ev", 2.0)  # CALIBRATED fallback: 2.0
```

### Step 3.4 — Update `effect_valuer.py` `value_effects()` method

The `value_effects()` method dispatches to sub-methods. Add dispatch cases for:

```python
# In value_effects():
if parsed.cancel_treachery:
    values["cancel_treachery"] = CANCEL_EFFECT_VALUES["treachery"]

if parsed.cancel_attack:
    values["cancel_attack"] = CANCEL_EFFECT_VALUES["attack"]

if parsed.cancel_boost:
    values["cancel_boost"] = CANCEL_EFFECT_VALUES["boost"]

if parsed.defeat_minion > 0:
    values["defeat_minion"] = DIRECT_DEFEAT_VALUES["encounter_minion"] * parsed.defeat_minion

if parsed.remove_attachment > 0:
    values["remove_attachment"] = REMOVE_ATTACHMENT_VALUE * parsed.remove_attachment

if parsed.remove_status:
    for status_target in parsed.remove_status:
        target_type, status_type = status_target.split(":")  # e.g., "hero:confused"
        if target_type in ("hero", "character", "ally"):
            # Removing harmful status from player card = positive
            if status_type == "stunned":
                values[f"remove_stun_{target_type}"] = self.ctx.stun * 0.5
            elif status_type == "confused":
                values[f"remove_confuse_{target_type}"] = self.ctx.confuse * 0.5
        elif target_type in ("villain", "enemy", "minion"):
            # Removing beneficial status from enemy = negative
            values[f"remove_stun_{target_type}"] = -self.ctx.stun * 0.3
```

### Step 3.5 — Fix "each player draws N" in parser and valuer

In `text_parser.py`, add a field:

```python
draw_each_player: bool = False  # "each player draws N" vs single player
```

In the draw parsing regex section, detect "each player" prefix.

In `effect_valuer.py`:

```python
if parsed.draw_count > 0:
    draw_val = self.ctx.draw * parsed.draw_count
    if parsed.draw_each_player:
        draw_val *= PLAYER_COUNT_MULTIPLIERS["draw_each_player"]  # e.g., 1.5 at 2P
    values["draw"] = draw_val
```

### Step 3.6 — Verify cost penalty parameters

Run:
```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -c "
from mcda.analytics.mathematical.er_model import COST_PENALTIES
print('Event cost penalties:')
for cost, pen in COST_PENALTIES['event'].items():
    print(f'  cost {cost}: {pen:.3f} ER penalty')
"
```

Manual calibration check:

| Event cost | Typical card | Expected penalty |
|-----------|-------------|-----------------|
| 1 | Uppercut (deal 3) | Small: -0.18 ER |
| 2 | Haymaker (deal 5) | Medium: -0.65 ER |
| 3 | Called Shot (strong) | Larger: -1.3 ER |
| 4 | Giant Stomp | Large: -2.2 ER |

If computed penalties deviate >15% from expected, re-fit parameters using:
```powershell
.venv\Scripts\python.exe -m scripts.compute.fit_cost_penalties
```
(Create this script if needed — fits A and B by regression on the card pool efficiency distribution.)

### Step 3.7 — X-cost events

Add to `mechanic_values.py`:
```python
X_COST_EVENTS = {
    "default_x": 3,      # CALIBRATED: typical mid-game X-spend
    "min_x": 1,          # Minimum sensible X
    "max_x": 5,          # Cap for modeling (beyond 5, returns diminish sharply)
}
```

In `card_evaluator.py`, when `cost == -1`:
```python
x_value = X_COST_EVENTS["default_x"]
# Replace X in effect amounts with x_value
# e.g., "deal X damage" → parsed.damage_amounts = [x_value]
```

### Step 3.8 — Run tests and check coverage delta

```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -m scripts.diagnostics.parser_coverage > docs/plans/ert_model_overhaul/event_coverage_after.txt
```

Compare before vs. after. Target: zero-effect events < 15% (down from current ~40%).

```powershell
.venv\Scripts\python.exe -m pytest tests/ --tb=short -q
.venv\Scripts\python.exe -m scripts.diagnostics.gen_regression_fixtures
```

---

## Known Risks

- The `remove_status` field in `ParsedEffects` is `List[str]`. The format `"target:status_type"` is proposed here but may need to be parsed differently depending on what card text actually looks like. Check a sample before implementing.
- Some "cancel" events have conditional triggers ("cancel if you have Aerial trait"). These should get `parsed.is_conditional = True` and a discount applied.
- "Defeat a minion" on an event (direct defeat without damage) vs. "deal enough damage to defeat" (damage event) — ensure these don't double-count. The parser should only set `defeat_minion > 0` when there's a direct defeat effect with no damage amount.
- Test the Swinging Web Kick specifically: it deals damage AND has overkill AND might defeat minions in one shot. The damage model should cover this without needing `defeat_minion`.

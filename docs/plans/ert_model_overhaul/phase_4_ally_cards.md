# Phase 4 — Ally Cards: Stats, Blocks, Synergies & Team-Up

## Context

Allies (319 player-accessible + 20 nemesis-context) are permanent cards that stay in play until defeated. The current model correctly handles ally base stats and blocking but undervalues or misses:
- Allies with passive effects that trigger every round (not just when used)
- Allies with "enters play" effects (one-time bonus)
- Team-Up keyword interactions
- Alliance keyword (cost reduction for controller)
- Guard keyword on allies (forces villain to attack ally)
- Allies that generate resources or have "exhaust for effect" abilities
- The correct lifetime model (current EXPECTED_LIFETIME["ally"] = 2.0 may be off)

---

## Problem Statement

1. **Lifetime is CALIBRATED at 2.0 turns** but this is a single flat value. In practice, ally lifetime depends heavily on the villain's ATK (high-ATK villains kill allies faster) and whether the ally is used as a chump-blocker. The model should use a contextual lifetime.

2. **Block value is computed correctly** (`health × prevent_er`) but the decision to block vs. attack is not modeled. A 1/3/1 ally (ATK 1, HP 3, THW 1) might be used for 3 attacks before being sacrificed, OR used to block once (wasting 2 attacks). The model treats all allies as if they only block once.

3. **Enters-play effects** are valued as one-shot (correct) but they are incorrectly multiplied by lifetime in some code paths. Check `_evaluate_ally()` for any `* lifetime` scaling on `parsed` effects when the trigger is `is_response` or `is_forced_response`.

4. **Team-Up keyword** from AGENTS.md: both named characters must be in play. The deckbuilding constraint (1 of the 2 named characters must match your identity) is not modeled. Team-Up cards are undervalued because the pairing requirement is not penalized enough.

5. **Alliance keyword** from AGENTS.md: after playing, each other player may exhaust an ally to reduce cost by 1. In multiplayer this can make the ally free. The model doesn't scale this correctly with player count.

6. **Guard keyword**: allies with guard force the villain to attack them instead of the hero. The value = `prevent_er × villain_atk` (same as a block, but repeatable). Currently valued at flat block value regardless of guard.

---

## Ally Value Framework

```
Ally ERT = base_stat_value + block_value + effect_value - cost_penalty - tempo_tax

Where:
  base_stat_value = ATK × damage_er × expected_attack_uses
                  + THW × threat_er × expected_thwart_uses

  expected_attack_uses = lifetime × attack_utilization_rate
  expected_thwart_uses = lifetime × thwart_utilization_rate

  block_value = HP × prevent_er   (if used as chump block)
               OR
               guard_value = HP × prevent_er × guard_repeat_factor (if has Guard)

  effect_value = sum of all text effects, respecting trigger timing:
    - "Enters play" effects: valued once (no lifetime scaling)
    - "Response: after you [do X]" effects: valued per expected trigger count
    - "Exhaust: do Y" effects: valued per expected uses per game

  lifetime = CONTEXTUAL based on villain ATK and ally HP
```

---

## Acceptance Criteria

- [ ] `expected_ally_lifetime(ally_hp, villain_atk)` function exists and is used in `_evaluate_ally()`.
- [ ] Enters-play effects (`is_forced_response` with no ongoing trigger) are NOT lifetime-scaled.
- [ ] Team-Up cards have a `team_up_penalty` applied that reduces ERT by 20-30% (deckbuilding + play restriction).
- [ ] Alliance keyword is detected in card text and ally cost is reduced by the expected alliance discount.
- [ ] Guard keyword on ally cards correctly adds `guard_repeat_value` to the block calculation.
- [ ] All 319 ally cards are re-scored and saved to `data/processed/ally_card_scores.json`.
- [ ] Tests: 108 passed, 3 skipped. Regression fixtures updated.

---

## Step-by-Step Implementation Plan

### Step 4.1 — Implement contextual ally lifetime

Current: `EXPECTED_LIFETIME["ally"] = 2.0` (flat)

New formula:

```python
def expected_ally_lifetime(ally_hp: float, villain_atk: float, 
                           is_guarding: bool = False) -> float:
    """
    Estimate expected turns an ally stays in play.
    
    If the ally is blocking/guarding, it takes one villain attack per round.
    If it's just attacking, it's less targeted.
    
    Model: 
      - Unguarded ally: villain attacks it only if player engages it intentionally
        → Expected attacks taken before dying ≈ HP / villain_atk
        → But ally might survive multiple rounds if player protects it
      - Guarded ally: takes one villain attack per round
        → Lifetime = HP / villain_atk rounds (capped at game length)
    
    CALIBRATED caps:
      min_lifetime = 1.0 turn (always survives at least the turn it enters)
      max_lifetime = 6.0 turns (beyond 6, marginal value diminishes)
    """
    if villain_atk <= 0:
        return EXPECTED_LIFETIME["ally"]  # Fallback
    
    raw_lifetime = ally_hp / villain_atk
    
    if is_guarding:
        # Guard: ally is always the target → shorter lifetime
        return max(1.0, min(4.0, raw_lifetime))
    else:
        # Non-guard: ally survives longer, only takes damage when player chooses
        # Multiply by 1.5 to reflect player can avoid having ally take damage
        return max(1.0, min(6.0, raw_lifetime * 1.5))
```

Add this function to `card_evaluator.py` or a new `src/mcda/analytics/balance/ally_utils.py`.

Add the constants to `mechanic_values.py`:
```python
ALLY_LIFETIME_PARAMS = {
    "min_lifetime": 1.0,         # STRUCTURAL: must survive at least 1 turn
    "max_lifetime_guard": 4.0,   # CALIBRATED: guard allies die sooner
    "max_lifetime_normal": 6.0,  # CALIBRATED: non-guard allies survive longer
    "guard_protect_factor": 1.5, # CALIBRATED: player choice multiplier
    "attack_utilization_rate": 0.6,  # CALIBRATED: fraction of turns ally attacks
    "thwart_utilization_rate": 0.4,  # CALIBRATED: fraction of turns ally thwarts
}
```

### Step 4.2 — Fix enters-play effect scaling

In `_evaluate_ally()`, locate where `breakdown` is computed via `value_effects()`. Add logic:

```python
# Separate one-time effects from recurring effects
# One-time: enters-play, enters-engagement, "when played"
# Recurring: "each turn", "each phase", response triggers

one_time_effects = {}
recurring_effects = {}

for effect_name, effect_val in breakdown.items():
    if effect_name in ONE_TIME_EFFECT_KEYS:  # define this set
        one_time_effects[effect_name] = effect_val
    else:
        recurring_effects[effect_name] = effect_val

# Recurring effects scale with lifetime
recurring_value = sum(recurring_effects.values()) * lifetime

# One-time effects do NOT scale with lifetime
one_time_value = sum(one_time_effects.values())

effect_value = one_time_value + recurring_value
```

Define `ONE_TIME_EFFECT_KEYS` as effects that fire exactly once:
```python
ONE_TIME_EFFECT_KEYS = {
    "cancel_treachery",  # Response to card being revealed
    "draw",              # "When this ally enters play, draw 1"
    "search",            # "Search your deck for..."
    "ready",             # "Ready X when played" (one-time ready)
    "heal",              # "Heal X when you play this ally"
}
```

### Step 4.3 — Add Team-Up keyword detection

In `text_parser.py`, the `team_up` field already exists as `bool`. Verify the regex detects it.

In `card_evaluator.py`, after computing `restriction_factor`:

```python
if parsed.team_up:
    # Team-Up penalty: deckbuilding restriction + both characters must be in play
    # From AGENTS.md: TWO separate restrictions.
    # Deckbuilding: identity must match one named character (~50% of heroes)
    # Play: both named characters must be in play (~30% of game time they co-exist)
    # Combined availability factor: 0.5 × 0.3 = 0.15
    # But if you're BUILDING around team-up, availability is higher: ~0.4
    team_up_factor = CARD_EVAL_SCALING["team_up_availability_factor"]  # 0.4
    effect_value *= team_up_factor
    ev.effect_breakdown["team_up_restriction"] = round(effect_value * (1 - team_up_factor), 3)
```

Add to `mechanic_values.py` CARD_EVAL_SCALING:
```python
"team_up_availability_factor": 0.4,  # CALIBRATED: fraction of games where both chars in play
```

### Step 4.4 — Add Alliance keyword discount

From AGENTS.md: After playing, each OTHER player exhausts an ally to reduce cost by 1.

```python
# In mechanic_values.py:
ALLIANCE_VALUES = {
    # At 2P: 1 other player can reduce cost by 1 → avg discount = 0.5 (50% chance other has ally)
    # At 3P: 2 other players → avg discount up to 1.5 (but each needs an ally)
    # CALIBRATED: ally_exhaust_probability = 0.6 (60% chance each other player has an ally ready)
    "ally_exhaust_probability": 0.6,
    "per_player_discount": 1.0,  # STRUCTURAL: 1 cost reduction per ally exhausted
}

def compute_alliance_discount(player_count: int) -> float:
    """Expected cost reduction from Alliance keyword at given player count."""
    other_players = player_count - 1
    p = ALLIANCE_VALUES["ally_exhaust_probability"]
    # Expected reduction = other_players × p × per_player_discount
    return round(other_players * p * ALLIANCE_VALUES["per_player_discount"], 2)
```

In `_evaluate_ally()`, if `parsed.has_alliance` (add this field to `ParsedEffects`):
```python
if parsed.has_alliance:
    alliance_discount = compute_alliance_discount(GAME_CONSTANTS["num_players"])
    # Alliance reduces effective cost
    effective_cost = max(0, cost - alliance_discount)
    cost_penalty = self.er_model.apply_cost_penalty(effective_cost, "ally")
```

### Step 4.5 — Add Guard keyword repeat value

From AGENTS.md: Guard = while this minion/ally is engaged with a player, that player CANNOT attack the villain.

Wait — Guard is a minion keyword in AGENTS.md, not an ally keyword! Re-read:

```
Guard (static): While a minion with guard is engaged with a player, that player cannot attack the villain.
```

However, some allies have a Guard ability granted through card text (not the keyword itself). This is different.

Searching ally text for "guard" patterns:

```python
# In text_parser.py, add field:
has_guard: bool = False  # This ally can absorb attacks / guard the hero

# Parse: "This ally has guard" or "While [ally] is in play, you may declare it as the defender"
```

Guard ally value:
```python
if parsed.has_guard:
    # Guard means villain attacks this ally instead of hero
    # Value = villain_atk × prevent_er × expected_guard_uses
    # Guard uses = min(lifetime, avg_villain_attacks_per_game)
    guard_value = (
        self.ctx.villain_atk 
        * ER_BASELINES["prevent_er"] 
        * min(lifetime, GUARD_VALUES["avg_guard_uses"])
    )
    breakdown["guard_value"] = round(guard_value, 3)

# Add to mechanic_values.py:
GUARD_VALUES = {
    "avg_guard_uses": 3.0,  # CALIBRATED: average times guard triggers per game
}
```

### Step 4.6 — Create compute script and output

```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -m scripts.compute.compute_ally_scores
```

Output `data/processed/ally_card_scores.json` with:
- `code`, `name`, `cost`, `health`, `atk`, `thw`, `faction`
- `er`, `er_value`, `efficiency`, `tier`
- Breakdown: `base_stat_value`, `block_value`, `effect_value`, `cost_penalty`, `tempo_tax`
- `expected_lifetime` (contextual)
- `has_guard`, `has_alliance`, `has_team_up`

### Step 4.7 — Validate key allies manually

| Ally | Expected tier | Reasoning |
|------|-------------|-----------|
| Nick Fury (5 cost, draw 3) | S or A | Draw 3 + stats = strong |
| Spider-Man (2 cost, 2/2/3) | B | Solid all-around but average |
| Hawkeye (4 cost, pierce + 2 damage) | A | Piercing bonus + stats |
| 1-cost basic ally (1/1/1) | C or D | Weak stats, low cost |

### Step 4.8 — Run tests

```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -m pytest tests/ --tb=short -q
.venv\Scripts\python.exe -m scripts.diagnostics.gen_regression_fixtures
```

---

## Known Risks

- The contextual lifetime function depends on `self.ctx.villain_atk`. This is available in `ContextualValues`. Verify it is set correctly for the universal (average) context.
- Team-Up detection in `text_parser.py` may use a different field name. Check `ParsedEffects` before adding new fields.
- Alliance keyword is found in AGENTS.md under keywords. Verify the regex in `text_parser.py` detects "Alliance" keyword on ally cards. If `text_parser.py` already handles it, just add the discount calculation.
- Guard on allies vs. Guard on minions: completely different game effects. Don't conflate them. Use `has_guard_ally` as the field name to avoid collision with `MINION_STATS["guard_rate"]`.

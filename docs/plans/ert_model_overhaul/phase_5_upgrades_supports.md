# Phase 5 — Upgrades & Supports: Recurring Value, Lifetime, and Slot Costs

## Context

Upgrades (458 cards) and Supports (157 cards) are permanent cards that remain in play and provide ongoing benefits. They are the most undermodeled card types because:
1. Their value is amortized over multiple turns — the model must correctly estimate how many turns they stay in play
2. They compete for limited board slots (the "slot cost" of having a permanent is real)
3. Many have conditional triggers ("each time you attack, do X") that are not correctly counted
4. Some upgrades modify hero stats (ATK/THW/DEF) but the stat-boost multiplier ignores that hero stats are already in the kit

The current model uses flat `EXPECTED_LIFETIME["upgrade"] = 8.0` and `EXPECTED_LIFETIME["support"] = 6.0` regardless of content or context.

---

## Problem Statement

### Upgrades

1. **Flat lifetime ignores vulnerability**: upgrades on heroes vs. upgrades attached to villain/schemes have different lifetimes. Hero upgrades survive ≈ the whole game (~8 turns, correct). Ally upgrades get destroyed when the ally leaves play (~2 turns).

2. **Stat boosts are over-counted**: An upgrade that gives "+1 ATK" adds `1 × damage_er × 8 turns = 5.9 ER`. But if the hero is already modeled with their signature upgrades (from Phase 2 kit model), this double-counts.
   → Solution: upgrades are scored independently (not as part of hero kit), but the comparison should be relative to a hero WITHOUT that upgrade.

3. **Exhaust-for-effect abilities** ("Action: Exhaust → deal 3 damage") are valued per GAME rather than per turn. If you can exhaust once per turn and the game is 8 turns, you get 8 uses. But the current model doesn't uniformly apply this.

4. **"Until end of round" effects** expire before end-of-round triggers (from AGENTS.md). Some upgrades give temp boosts that only last until end of round — these should NOT be valued the same as permanent boosts.

5. **Restricted keyword**: max 2 restricted cards per player. Upgrades with Restricted compete for 2 slots. This is a deckbuilding constraint. The current model ignores this.

### Supports

1. **Supports with per-round triggers** (like Maria Hill: "each round, create a S.H.I.E.L.D. ally token") need `trigger_count = lifetime × triggers_per_round`.

2. **Supports that modify the encounter deck** (like Under Surveillance: prevent side schemes from appearing) have villain-context-dependent values.

3. **Supports with thresholds** ("once per phase", "once per round") cap their effective uses. The current model doesn't enforce these caps.

4. **The `structural_utility` fallback** is applied too liberally: any upgrade with text the parser can't read gets 0.5 ERT structural utility. This is almost always wrong for high-cost upgrades.

---

## Upgrade and Support Value Framework

```
Upgrade ERT = stat_boost_value + effect_value - cost_penalty - slot_cost
  
  stat_boost_value = (atk_bonus × damage_er + thw_bonus × threat_er) × lifetime_turns

  effect_value = sum of effects, each scaled by trigger frequency:
    - "Passive" (always active) effects: × lifetime_turns
    - "Action: Exhaust" effects: × min(lifetime_turns, 1 per turn)
    - "Response: when X happens" effects: × expected_trigger_count(X, lifetime_turns)
    - "Once per phase/round" cap: × min(lifetime_turns, cap_frequency × lifetime_turns)
    - "Until end of round" effects: × lifetime_turns but × one_round_discount

  slot_cost = BOARD_SLOT_COST["upgrade"] × lifetime_turns
            = 0.1 × 8 = 0.8 ER (for standard upgrades)
  
  Restricted upgrade: slot competition penalty applied
    → restricted_penalty = -RESTRICTED_SLOT_PENALTY  # ≈ -0.5 ER

Support ERT = recurring_effect_value - cost_penalty - slot_cost
  slot_cost = BOARD_SLOT_COST["support"] × lifetime_turns
            = 0.3 × 6 = 1.8 ER
```

---

## Trigger Frequency Model

The key to correct upgrade/support scoring is **trigger frequency estimation**:

| Trigger pattern | Expected triggers per 8-turn game | Formula |
|----------------|-----------------------------------|---------| 
| "Each round" | 8 | `lifetime_turns` |
| "Each turn" (yours) | 8 | `lifetime_turns` |
| "Each phase" (2 phases/round) | 16 | `lifetime_turns × 2` |
| "Action: Exhaust" (once/round max) | min(8, lifetime) | `min(lifetime_turns, 1/turn)` |
| "Once per round" cap | 8 | Capped at `lifetime_turns` |
| "Once per phase" cap | 16 | Capped at `lifetime_turns × 2` |
| "Response: after you attack" | 4–6 | `ATK_USES_PER_GAME ≈ 5` |
| "Response: after you thwart" | 3–5 | `THW_USES_PER_GAME ≈ 4` |
| "Response: after minion is defeated" | 2–3 | `MINION_DEFEATS_PER_GAME ≈ 2.5` |
| "Response: villain takes damage" | 8–12 | `VILLAIN_DAMAGE_EVENTS ≈ 10` |
| "Forced Response: end of round" | 8 | `lifetime_turns` |

Add these to `mechanic_values.py`:

```python
TRIGGER_FREQUENCIES = {
    # CALIBRATED: estimated trigger counts per 8-turn game
    "each_round": 8,
    "each_turn": 8,
    "each_phase": 16,
    "exhaust_action": 8,         # Once per round max
    "after_attack": 5,           # Player attacks ~5 times per game
    "after_thwart": 4,           # Player thwarts ~4 times per game
    "after_minion_defeated": 2,  # Minions defeated ~2-3 per game
    "after_villain_damaged": 10, # Villain takes damage ~10 times per game
    "after_scheme": 3,           # Side scheme appears ~3 times per game
    "end_of_round": 8,
    "enters_play": 1,            # Always exactly once
}
```

---

## Acceptance Criteria

- [ ] `compute_upgrade_lifetime(card, villain_context)` function exists and replaces the flat constant.
- [ ] Trigger frequency estimation is used for all upgrade/support effects.
- [ ] `BOARD_SLOT_COST` is applied in `_evaluate_upgrade()` and `_evaluate_support()`.
- [ ] Restricted keyword detection exists in `text_parser.py` (verify it does).
- [ ] Restricted upgrades have a `restricted_penalty` applied (≈ -0.5 ER).
- [ ] The `structural_utility_floor` fallback is only applied if: cost > 0 AND text is non-empty AND the text is NOT just flavor/reminder text.
- [ ] All 458 upgrades and 157 supports are scored and saved.
- [ ] Tests: 108 passed, 3 skipped.

---

## Step-by-Step Implementation Plan

### Step 5.1 — Add trigger frequency constants to `mechanic_values.py`

Add `TRIGGER_FREQUENCIES` dict as shown above. Ensure all values are labeled CALIBRATED.

### Step 5.2 — Create `compute_upgrade_lifetime()` function

In `card_evaluator.py`:

```python
def _compute_upgrade_lifetime(self, card: dict, parsed) -> float:
    """
    Estimate how many turns an upgrade stays in play.
    
    Factors:
    - Attachment target: hero upgrades last longer than ally upgrades
    - Temporary keyword: exactly 1 round (AGENTS.md: "must be discarded at end of round")
    - Permanent keyword: effectively infinite (cap at game length)
    - "Until end of round": 1 round
    """
    text = str(card.get("text", "") or "").lower()
    
    # Temporary keyword: from AGENTS.md
    if "temporary" in text or re.search(r"\btemporary\b", text):
        return 1.0  # STRUCTURAL: Temporary lasts exactly 1 round
    
    # Permanent keyword: from AGENTS.md
    if re.search(r"\bpermanent\b", text):
        return GAME_CONSTANTS["avg_game_length"]  # 8 turns
    
    # "Until end of round" buffs: only last 1 round
    if re.search(r"until the end of the round|until end of round", text):
        return 1.0
    
    # Ally attachment: survives as long as the ally does
    if re.search(r"attach to.*ally|on an ally", text):
        return EXPECTED_LIFETIME["ally"]  # 2.0
    
    # Default: standard upgrade lifetime
    return EXPECTED_LIFETIME["upgrade"]  # 8.0
```

Add to `mechanic_values.py`:
```python
GAME_CONSTANTS["avg_game_length"] = 8  # CALIBRATED: average turns per game in 2P standard
```

### Step 5.3 — Fix effect value computation for upgrades

Modify `_evaluate_upgrade()` to use trigger frequencies:

```python
# Current (incorrect):
breakdown = valuer.value_effects(parsed, "upgrade")
effect_value = sum(breakdown.values()) * lifetime  # Wrong: multiplies ALL effects by lifetime

# Correct:
breakdown_raw = valuer.value_effects(parsed, "upgrade")
effect_value = 0.0
for effect_name, raw_value in breakdown_raw.items():
    freq = self._get_trigger_frequency(parsed, effect_name)
    scaled_value = raw_value * freq
    breakdown[effect_name] = scaled_value
    effect_value += scaled_value
```

Implement `_get_trigger_frequency(parsed, effect_name)`:

```python
def _get_trigger_frequency(self, parsed: ParsedEffects, effect_name: str) -> float:
    """Return expected trigger count for this effect in one game."""
    from mcda.analytics.core.mechanic_values import TRIGGER_FREQUENCIES
    
    # One-time effects
    if effect_name in {"draw", "search", "cancel_treachery", "cancel_attack"}:
        if parsed.is_response or parsed.is_interrupt:
            return TRIGGER_FREQUENCIES.get("enters_play", 1.0)
    
    # Recurring based on parsed trigger type
    if parsed.is_action and parsed.requires_exhaust:
        return TRIGGER_FREQUENCIES["exhaust_action"]
    
    if "each_round" in effect_name or "end_of_round" in effect_name:
        return TRIGGER_FREQUENCIES["each_round"]
    
    if parsed.heal_is_repeatable:
        trigger = parsed.heal_trigger_type
        return TRIGGER_FREQUENCIES.get(f"after_{trigger}", TRIGGER_FREQUENCIES["after_attack"])
    
    # Default: assume it fires once per round
    return TRIGGER_FREQUENCIES["each_round"]
```

### Step 5.4 — Add Restricted keyword penalty

In `_evaluate_upgrade()`:

```python
# Check for Restricted keyword (from AGENTS.md: max 2 restricted per player)
if re.search(r"\brestricted\b", text, re.IGNORECASE):
    # Restricted competes with 2-slot cap
    # Penalty = opportunity cost of occupying a restricted slot
    cost_penalty += CARD_EVAL_SCALING["restricted_slot_penalty"]
```

Add to `mechanic_values.py` `CARD_EVAL_SCALING`:
```python
"restricted_slot_penalty": -0.5,  # CALIBRATED: opportunity cost of restricted slot
```

### Step 5.5 — Fix structural_utility_floor abuse

Current code applies `structural_utility_floor = 0.5` to ANY upgrade with non-empty text and cost > 0 that has no parsed effects.

Replace with:
```python
# Only apply structural utility if the text is NOT just flavor or keyword reminder
is_flavor_only = bool(re.match(r'^<i>.*</i>$', text.strip()))
is_keyword_only = bool(re.match(r'^\*\*(Permanent|Temporary|Restricted|Setup)\*\*', text.strip()))

if not breakdown and text.strip() and cost > 0 and not is_flavor_only and not is_keyword_only:
    # Structural utility: card does SOMETHING the parser can't model
    # Scale by cost: higher-cost cards should have higher structural utility
    structural_value = CARD_EVAL_SCALING["structural_utility_floor"] * max(1.0, cost / 2.0)
    breakdown["structural_utility"] = structural_value
```

### Step 5.6 — Support-specific additions

In `_evaluate_support()`, add:

1. **Support lifetime**: supports are more fragile than upgrades (villain effects can destroy them). Use `EXPECTED_LIFETIME["support"] = 6.0` but reduce by encounter-deck fragility factor:
   ```python
   attachment_rate = ENCOUNTER_RATES.get("attachment_rate", 0.197)
   fragility_discount = 1.0 - (attachment_rate * 0.3)  # 30% of attachments target supports
   effective_lifetime = EXPECTED_LIFETIME["support"] * fragility_discount
   ```

2. **Slot cost is higher for supports** (they compete with allies for board space). Already modeled in `BOARD_SLOT_COST["support"] = 0.3`.

3. **Per-round support effects**: same trigger frequency logic as upgrades.

### Step 5.7 — Create compute scripts

```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -m scripts.compute.compute_upgrade_scores
.venv\Scripts\python.exe -m scripts.compute.compute_support_scores
```

### Step 5.8 — Validate key cards manually

| Card | Expected tier | Reasoning |
|------|-------------|-----------|
| Quinjet (support, 2 cost, reduce ally cost by 1) | A | High-value persistent discount |
| Combat Training (upgrade, 1 cost, +1 ATK) | B/C | Stat boost, cheap |
| Armored Vest (upgrade, 2 cost, tough each round) | A | Tough per round is excellent |
| The Night Nurse (support, 3 cost, heal ally once) | C/D | One-shot via support action |
| Mean Swing (upgrade, 0 cost, +1 damage once) | D/E | Minimal, one-shot effect |

### Step 5.9 — Run tests

```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -m pytest tests/ --tb=short -q
.venv\Scripts\python.exe -m scripts.diagnostics.gen_regression_fixtures
```

---

## Known Risks

- The trigger frequency model is CALIBRATED. If regression tests fail significantly, check whether the `TRIGGER_FREQUENCIES["each_round"] = 8` constant is too high for most upgrades. Many upgrades don't fire every round — they fire when specific conditions are met.
- Some upgrades have multiple distinct abilities (e.g., "Action: [X]" AND "Response: [Y]"). The `value_effects()` method currently sums both, which is correct IF they're independent. Verify this is the case before applying separate frequencies.
- Supports that create tokens or allies each round (like Maria Hill) should use `TRIGGER_FREQUENCIES["each_round"]` but also check if there's a "limit once per round" cap, which would be the same rate.
- The `avg_game_length = 8` constant is used in multiple places. If it doesn't already exist in `GAME_CONSTANTS`, add it carefully — don't duplicate it.

# Phase 1.2 — Resource Model Calibration: Floor Guarantee, Conditionality Sub-tiers, Leader Format

## Context

Phase 1.1 introduced the conditionality tier framework and granular breakdowns.
A 49-card manual ranking (human expert) was compared against the model ranking.
The Spearman correlation is acceptable in the middle of the distribution but four
systematic errors produce large outliers at both ends.

### Ranking Comparison Evidence (key deltas)

| Card | Human rank | Model rank | Δ | Root cause |
|------|-----------|-----------|---|---|
| Passion for Justice | 42 | 10 | **−32** | double-count bug + wrong tier |
| Salvage | 8 | 35 | **+27** | floor violation |
| Self Confidence | 13 | 39 | **+26** | floor violation + board_state too harsh |
| Self Control | 20 | 40 | **+20** | floor violation + board_state too harsh |
| Self Preservation | 21 | 41 | **+20** | floor violation + board_state too harsh |
| Organizational Support | 37 | 22 | **−15** | construction_time under-penalizes this card |
| Secret Contact | 22 | 7 | **−15** | leader-format rider valued as universal |
| Android Assistance | 23 | 8 | **−15** | leader-format rider valued as universal |
| The Power of Leadership | 33 | 47 | **+14** | floor violation (hand_state eats into base) |
| Montage | 30 | 17 | **−13** | board_state treats accumulation-token condition as player-controlled |
| Connection to the Worldmind | 15 | 31 | **+16** | floor violation |
| Energy Siphon | 7 | 18 | **+11** | floor violation |
| The Power of Aggression | 34 | 45 | **+11** | floor violation (hand_state eats into base) |
| Raw Power | 10 | 1 | **−9** | leader-format rider valued as universal |
| Legal Counsel | 11 | 2 | **−9** | leader-format rider valued as universal + double-count suspect |

Insight from the comparison: **the model is more likely to underestimate good cards
than to overestimate bad ones.** The floor violation (Issues 1–2) suppresses cards
that have a guaranteed base value PLUS a conditional bonus. The leader-format inflation
(Issue 3) makes a small category of Civil War cards look universally strong.

---

## Problem 1: Penalty Applied to Entire Score (Floor Violation)

### Current logic
```python
raw_score = (guaranteed_base + conditional_bonus) × tier_penalty
```
This incorrectly discounts the **guaranteed** portion (printed resource icons) the same
way it discounts the conditional portion. A card like Self Confidence always provides
1 physical resource regardless of damage level. That 0.95 ERT is **guaranteed** and
should not be reduced by the board_state penalty.

### Correct logic
```python
guaranteed_base = printed_resources × typed_factor   # always spendable
conditional_bonus = expected_extra_above_base        # depends on condition
raw_score = guaranteed_base + (conditional_bonus × tier_penalty)
```

### Affected cards and expected score change

| Card | Current | After fix (floor only) | Formula |
|------|---------|----------------------|---------|
| Self Confidence | 1.558 | 1.777 | 0.95 + (0.95 × 0.87*) |
| Energy Siphon | 2.050 | 2.299 | 0.95 + (1.55 × 0.87*) |
| The Power of Aggression | 1.080 | 1.360 | 1.0 + (0.5 × 0.72) |
| The Power of Justice | 1.080 | 1.360 | 1.0 + (0.5 × 0.72) |
| Connection to the Worldmind | 1.867 | ~2.15 | base + (rider × tier) |
| Salvage | 1.707 | ~2.02 | 1.95 + (0.5 × 0.87*) |

*uses board_state_soft=0.87 from Problem 2 fix

---

## Problem 2: `board_state` Tier Too Coarse

The current `board_state = 0.82` conflates two fundamentally different condition types:

### board_state_soft (player controls the condition)
The player actively manages whether the condition is met: damage level, whether an ally
is in play, choosing when to discard a card. Deckbuilding reduces variance significantly.
Expected reliability: ~85–90% of activations. **Penalty: 0.87**

| Card | Why soft |
|------|---------|
| Self Confidence / Control / Preservation | Hero damage level — player manages deliberately |
| Energy Siphon | Player chooses when to take damage; only uses when HP headroom exists |
| Digging Deep | Player chooses to discard; timing is fully controlled |
| Connection to the Worldmind | Nova counters — player controls counter accumulation |
| Salvage | Form restriction (hero) — player controls form |
| Avian Anatomy | Aerial form — player controls when to use |
| Effective Leadership | Ally in play — deckbuilding removes uncertainty |

### board_state_hard (game/encounter controls the condition)
The condition depends on something the villain or encounter deck does: villain schemed
this turn, acceleration tokens are present, a trigger fired in the encounter phase.
The player has no direct control over timing. Expected reliability: ~60–70%.
**Penalty: 0.65**

| Card | Why hard |
|------|---------|
| Passion for Justice | Must play alongside a THWART event (hand_state, see Problem 4) |
| Montage | Acceleration tokens on main scheme = encounter deck controlled |
| Everyday Hero | Must be in alter-ego form at the right moment + requires multiplayer |
| Aggressive Energy | Villain-triggered condition |

### Constants to add to `CONDITIONALITY_TIER_PENALTIES`

```python
# Phase 1.1 value retained for legacy compatibility; no cards should use bare "board_state" after Phase 1.2
"board_state_soft": 0.87,   # CALIBRATED: player controls condition; ~87% expected activation rate
"board_state_hard": 0.65,   # CALIBRATED: game/encounter controls timing; ~65% expected activation rate
```

The bare `"board_state": 0.82` remains in the dict but should be flagged as deprecated for
resource cards; Phase 2 will retire it across all card types.

---

## Problem 3: Leader-Format Rider Effects Valued as Universal

Six BASIC resource cards from the Civil War expansion (`pack_code=cw`) belong to a
specific hero's "leader" set and have Hero Response abilities that only activate in the
**Civil War Leader variant** of the game. In standard play, the Hero Response text
cannot be triggered.

### Affected cards

| Card | set_code | Rider breakdown key | Rider value |
|------|---------|-------------------|------------|
| Raw Power | captain_marvel_leader | leader_counters + hero_counters | 3.464 |
| Secret Contact | spider_woman_leader | leader_counters | 1.464 |
| Android Assistance | vision_leader | leader_form_flip | 1.282 |
| Legal Counsel | she_hulk_leader | move_threat + leader_threat_move | 2.428 |
| Suit Up | iron_man_leader | tough | 0.332 |
| The People's Hero | captain_america_leader | leader_boost | 0.732 |

The base resource value (`resource_base_wild: 2.0`) on all six is correct and should
remain unpenalized. Only the **rider value** (the Hero Response effect) should receive
a leader-format penalty.

### New tier: `leader_format`

```python
# CALIBRATED: Hero Response effects in Civil War leader variant cards.
# These responses only function when the matching hero is played as a "leader" in the
# Civil War campaign. Conservatively assume ~35% of play sessions use this format.
# Applied ONLY to rider values (leader_counters, leader_form_flip, etc.),
# NOT to the base resource icons which always function.
"leader_format": 0.35,   # CALIBRATED: leader variant ~35% of relevant play contexts
```

### Implementation

In `RESOURCE_CONDITIONALITY`, reclassify these six cards as `leader_format` for their
rider component. The breakdown must emit two separate penalties:
1. `resource_base_wild: 2.0` — no penalty (tier: none)
2. `leader_rider_bonus` — multiplied by 0.35
3. `restriction_tier: "leader_format"` emitted as breakdown key

### Expected score changes

| Card | Current | After fix | Formula |
|------|---------|----------|---------|
| Raw Power | 5.464 | 3.213 | 2.0 + (3.464 × 0.35) |
| Legal Counsel | 3.631 | 2.850 | 2.0 + (2.428 × 0.35) |
| Secret Contact | 2.840 | 2.512 | 2.0 + (1.464 × 0.35) |
| Android Assistance | 2.691 | 2.449 | 2.0 + (1.282 × 0.35) |
| Suit Up | 2.332 | 2.116 | 2.0 + (0.332 × 0.35) |
| The People's Hero | 2.240 | 2.256 | 2.0 + (0.732 × 0.35) |

Note: Raw Power will still rank near the top because the base 2 wild resources are already
very strong. The rider at ×0.35 adds ~1.2 ERT. This is intentional: in leader format the
card IS excellent; outside leader format it's just a standard 2-wild resource.

---

## Problem 4: Passion for Justice — Double-Count Bug + Wrong Tier

### Double-count evidence

Current breakdown:
```python
{'resource_base_wild': 1.0, 'threat': 0.867, 'event_threat_boost': 1.734, ...}
```

The card text: **"When you spend this card to play a [THWART] event, that event removes
1 additional threat."**

This is a single effect: +1 threat removal. The model is counting it as both `threat`
(0.867) AND `event_threat_boost` (1.734 = 2× threat), producing a combined rider value
of 2.601 for what is effectively a +1 thwart bonus. The correct rider is ~0.867 (1 threat).

### Wrong tier

The card requires **a THWART event to be in hand simultaneously** when spending it.
This is `hand_state` (two cards must co-occur in the same 6-card hand), not `board_state`.
The `form_restriction: -0.54` is also suspicious and needs investigation (Passion for
Justice has no form restriction in its text).

### After fix

With double-count eliminated, correct tier, and floor fix:
```
base = 1.0 (1 wild, always guaranteed)
rider = 0.867 (1 additional threat removal)
tier = hand_state → penalty 0.72
raw = 1.0 + (0.867 × 0.72) = 1.0 + 0.624 = 1.624
```

This puts Passion for Justice around model rank ~28, closer to user's rank 42. Remaining
gap (28 vs 42) reflects the user's view that even a reliable +1 thwart bonus is
overrated compared to flexible wild resources. This residual gap is acceptable for Phase 1.2;
the `thwart_rider` base value calibration is deferred to Phase 2.

---

## Problem 5: Compact Resource Premium Not Explicit in Breakdown

Cards with 2+ printed resources in one card slot (Energy, Strength, Genius, Vibranium,
Limitless Strength, etc.) occupy one hand slot while providing 2 ER of purchasing power.
This "compactness" is implicit in the total score but not shown in the breakdown.

Add a `compact_bonus` breakdown key for any card with 2+ printed icons:

```python
# compact_bonus = (total_printed_resources - 1) × avg_typed_factor
# because 1 resource = baseline; each additional resource is a "free" bonus slot
"compact_bonus": round((total_resources - 1) * base_per_resource, 3)
```

This is a transparency-only change (score does not change; the values redistribute
across `resource_base_*` and `compact_bonus`). It makes the breakdown explain
*why* these cards score high: efficiency from concentration.

---

## Acceptance Criteria

- [ ] `_evaluate_resource` applies tier penalty ONLY to `conditional_bonus`, never to
  `guaranteed_base` (printed resource icons). New breakdown key `guaranteed_base` is
  emitted for every resource card.
- [ ] `CONDITIONALITY_TIER_PENALTIES` contains `board_state_soft: 0.87` and
  `board_state_hard: 0.65`. `board_state: 0.82` is retained but marked deprecated.
- [ ] `RESOURCE_CONDITIONALITY` updated: Self X → `board_state_soft`,
  Montage/Everyday Hero → `board_state_hard`, Passion for Justice → `hand_state`.
- [ ] `CONDITIONALITY_TIER_PENALTIES` contains `leader_format: 0.35`.
- [ ] All 6 leader-format cards have rider values penalized by `leader_format` factor,
  with `restriction_tier: "leader_format"` in breakdown.
- [ ] Passion for Justice breakdown has only ONE threat-related rider key (double-count removed),
  no `form_restriction` key (it has no form restriction), tier = `hand_state`.
- [ ] `compact_bonus` breakdown key is emitted for all cards with ≥ 2 printed resource icons.
- [ ] **Ranking alignment target**: Of 49 human-ranked cards, ≥ 35 (71%) must be within ±5
  model rank spots of the human rank after fixes. Baseline before Phase 1.2: 24/49 (49%).
  Verified by the comparison script (see Step 1.2.5).
- [ ] Tests: ≥ 108 passed, 3 skipped. All regression fixture score changes documented with reason.

---

## Step-by-Step Implementation

### Step 1.2.1 — Floor guarantee in `_evaluate_resource` (card_evaluator.py)

Refactor the score assembly:

```python
# 1. Compute the guaranteed floor (printed resource icons × type factor)
guaranteed_base = resource_base_wild + resource_base_typed  # from existing breakdown keys

# 2. Compute the conditional bonus (everything above the printed icons)
conditional_bonus = sum(v for k, v in breakdown.items()
                        if k not in ("resource_base_wild", "resource_base_typed",
                                     "form_restriction", "restriction_tier",
                                     "conditionality_penalty", "guaranteed_base",
                                     "compact_bonus"))

# 3. Apply form_restriction multiplicatively to guaranteed_base (it affects all resources)
#    Apply tier_penalty only to conditional_bonus
form_factor = 1.0 + breakdown.get("form_restriction", 0.0) / guaranteed_base if guaranteed_base else 1.0
effective_base = guaranteed_base * form_factor

tier = RESOURCE_CONDITIONALITY.get(card_name, "none")
penalty = CONDITIONALITY_TIER_PENALTIES[tier]
conditionality_delta = round((penalty - 1.0) * conditional_bonus, 3)

raw_score = effective_base + (conditional_bonus * penalty)
breakdown["guaranteed_base"] = round(effective_base, 3)
if conditionality_delta != 0.0:
    breakdown["conditionality_penalty"] = conditionality_delta
breakdown["restriction_tier"] = tier
```

Add `compact_bonus` for multi-resource cards:
```python
total_printed = (row.get("resource_wild") or 0) + (row.get("resource_physical") or 0) + \
                (row.get("resource_energy") or 0) + (row.get("resource_mental") or 0)
if total_printed >= 2:
    base_per = RESOURCE_VALUES["typed_discount_factor"]  # ~0.95 or 1.0 for wild
    # compact_bonus = number of "bonus" resources above baseline 1
    # (already captured in resource_base_* keys; this is a label for clarity)
    breakdown["compact_bonus"] = round((total_printed - 1) * base_per, 3)
```

### Step 1.2.2 — Add soft/hard board_state split (mechanic_values.py)

In `CONDITIONALITY_TIER_PENALTIES`:
```python
# Phase 1.2 additions — replaces direct board_state usage for resource cards
"board_state_soft": 0.87,   # CALIBRATED: player controls condition; ~87% activation rate.
                             # Examples: hero damage level, ally in play, player chooses discard.
                             # Community: "if you're playing the card correctly, condition fires".
"board_state_hard": 0.65,   # CALIBRATED: game/encounter controls timing; ~65% activation rate.
                             # Examples: acceleration tokens, villain triggers, scenario effects.
                             # Community: "scenario-dependent; dead draws in wrong matchup".
```

Update `RESOURCE_CONDITIONALITY` reclassifications:
```python
# Reclassified from "board_state" to "board_state_soft"
"Self Confidence":              "board_state_soft",
"Self Control":                 "board_state_soft",
"Self Preservation":            "board_state_soft",
"Energy Siphon":                "board_state_soft",
"Digging Deep":                 "board_state_soft",
"Connection to the Worldmind":  "board_state_soft",
"Avian Anatomy":                "board_state_soft",
"Salvage":                      "board_state_soft",
"Effective Leadership":         "board_state_soft",   # need ally in play = deckbuilding controlled

# Reclassified from "board_state" to "board_state_hard"
"Montage":                      "board_state_hard",
"Everyday Hero":                "board_state_hard",
"Aggressive Energy":            "board_state_hard",

# Reclassified from "board_state" to "hand_state"
"Passion for Justice":          "hand_state",
```

### Step 1.2.3 — Add `leader_format` tier and reclassify leader cards (mechanic_values.py)

In `CONDITIONALITY_TIER_PENALTIES`:
```python
"leader_format": 0.35,   # CALIBRATED: Hero Response abilities that only function in the
                          # Civil War leader variant. Base resources always function (tier=none).
                          # Only the rider effect receives this penalty.
                          # Assumed usage: ~35% of relevant play sessions use leader format.
                          # Range: [0.20, 0.50] depending on format prevalence in your group.
```

Add to `RESOURCE_CONDITIONALITY`:
```python
# Leader format cards — base resource is tier=none; ONLY rider bonus uses leader_format
# These are handled by a new code path in _evaluate_resource, not the standard tier lookup
"Raw Power":              "leader_format",   # hero response only in leader variant
"Secret Contact":         "leader_format",
"Android Assistance":     "leader_format",
"Legal Counsel":          "leader_format",
"Suit Up":                "leader_format",
"The People's Hero":      "leader_format",
```

In `_evaluate_resource`, detect `leader_format` tier and apply it ONLY to the rider value,
keeping the base resource at 1.0 penalty:
```python
if tier == "leader_format":
    rider_keys = {k for k in breakdown
                  if k not in ("resource_base_wild","resource_base_typed","form_restriction",
                               "restriction_tier","conditionality_penalty","guaranteed_base","compact_bonus")}
    rider_total = sum(breakdown[k] for k in rider_keys)
    base_total  = breakdown.get("resource_base_wild", 0.0) + breakdown.get("resource_base_typed", 0.0)
    leader_delta = round((CONDITIONALITY_TIER_PENALTIES["leader_format"] - 1.0) * rider_total, 3)
    breakdown["leader_format_penalty"] = leader_delta
    breakdown["restriction_tier"] = "leader_format"
    raw_score = base_total + rider_total * CONDITIONALITY_TIER_PENALTIES["leader_format"]
```

### Step 1.2.4 — Fix Passion for Justice double-count (effect_valuer.py or card_evaluator.py)

1. Identify which parser produces `event_threat_boost` for Passion for Justice.
2. Verify that `threat` and `event_threat_boost` are counting the **same** +1 additional
   threat removal. If confirmed: remove the smaller of the two duplicates (keep `threat: 0.867`,
   remove `event_threat_boost`).
3. Investigate `form_restriction: -0.54` on a card with no form restriction text. If spurious,
   remove it.
4. After fix, verify: Passion for Justice breakdown has only `resource_base_wild: 1.0`,
   `threat: 0.867`, `restriction_tier: "hand_state"`, `conditionality_penalty`.
5. Expected final score: `1.0 + (0.867 × 0.72) = 1.624`.

### Step 1.2.5 — Ranking alignment verification script

Create `scripts/diagnostics/verify_ranking_alignment.py`:
- Reads `data/processed/resource_card_scores.json` (model ranking)
- Reads a reference CSV (embed the 49-card human ranking as a constant in the script)
- Computes: model rank per card (deduped by name), delta, within-5 count, Spearman correlation
- Prints a summary table and pass/fail (target: ≥ 35/49 within ±5)

This script becomes the Phase 1.2 acceptance gate:
```powershell
.venv\Scripts\python.exe -m scripts.diagnostics.verify_ranking_alignment
# Expected output: "PASS: 35/49 cards within ±5 model rank spots"
```

### Step 1.2.6 — Update regression fixtures and run tests

```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -m pytest tests/ --tb=short -q
# Expected: >= 108 passed, 3 skipped
```

Score changes that require fixture updates (must include documented reason comment):
- Self Confidence / Control / Preservation: ~1.558 → ~1.777 (floor fix + soft tier)
- Energy Siphon: ~2.050 → ~2.299 (floor fix + soft tier)
- Raw Power: 5.464 → ~3.213 (leader_format penalty)
- Passion for Justice: 2.510 → ~1.624 (double-count fix + hand_state)
- Montage: ~2.050 → ~1.975 (hard tier)
- The Power of Aggression / Justice / Leadership / Protection: ~1.080 → ~1.360 (floor fix)

---

## Out of Scope for Phase 1.2 (deferred)

| Issue | Deferred to |
|-------|------------|
| `deck_recovery` base value underestimates hero-kit tutors (Salvage, Pym Particles) | Phase 2: hero kit context |
| `leader_counters` and `hero_counters` base ER values may be independently calibrated too high | Phase 2: hero effect values |
| Passion for Justice residual gap (model ~28, user 42) after fix | Phase 2: thwart rider calibration |
| Organizational Support (user=37, model=22) — construction_time may need harder penalty in low-trait decks | Phase 2: construction_time sub-tiers |
| Bare `board_state: 0.82` deprecation for non-resource card types | Phase 2: global conditionality framework |

---

## Files to Modify

| File | Change |
|------|--------|
| `src/mcda/analytics/core/mechanic_values.py` | Add `board_state_soft`, `board_state_hard`, `leader_format` to `CONDITIONALITY_TIER_PENALTIES`; update `RESOURCE_CONDITIONALITY` reclassifications |
| `src/mcda/analytics/balance/card_evaluator.py` | Refactor `_evaluate_resource`: floor guarantee, board_state_soft/hard, leader_format path, compact_bonus |
| `src/mcda/analytics/balance/effect_valuer.py` | Fix Passion for Justice double-count; investigate spurious form_restriction |
| `scripts/compute/compute_resource_er_scores.py` | Update output to reflect new breakdown keys |
| `scripts/diagnostics/verify_ranking_alignment.py` | **NEW** — ranking comparison script |
| `tests/regression/regression_fixtures.json` | Update 8 cards with score changes; add reason comment per change |

---

## Test Commands

```powershell
$env:PYTHONIOENCODING="utf-8"

# Run ranking alignment check (new acceptance gate)
.venv\Scripts\python.exe -m scripts.diagnostics.verify_ranking_alignment

# Re-score all 53 resource cards
.venv\Scripts\python.exe -m scripts.compute.compute_resource_er_scores

# Full test suite
.venv\Scripts\python.exe -m pytest tests/ --tb=short -q
# Expected: >= 108 passed, 3 skipped
```

# Phase 1.1 — Resource Card Audit: Breakdown Quality & UI Improvements

## Context

Phase 1 established the ERT baseline and scored all 53 resource cards. Post-audit review
identified several quality gaps that must be resolved before Phase 2 begins:

1. **Magic numbers in conditional resource generators** are not grounded in data or community consensus.
2. **Breakdown display is opaque**: `resource_gen: 2.09` does not tell the reviewer *why*.
3. **Wild vs. typed allocation is invisible** in the breakdown.
4. **Limitless Strength anomaly**: shows a different base value than Energy/Strength/Genius with no explanation.
5. **The app breakdown panel** is embedded under each card (noisy). A dedicated tab would enable deep inspection.
6. **No external validation export**: there is no way to ship filtered card data + breakdowns to a second evaluator (e.g., Gemini) for community-opinion contrast.

This phase resolves all six gaps. It does **not** change the ERT model logic or move to Phase 2.

---

## Problem Breakdown & Audit Evidence

### 1. Magic Numbers in Conditional Resource Generators

The following cards have their resource value hardcoded in `CARD_EVAL_SCALING`
without data-backed justification or community-opinion cross-check:

| Card | Current value | How computed | Problem |
|------|--------------|--------------|---------|
| **Band Together** | 1.5 | `resource_band_together_avg = 1.5` | Assumes avg 1.5 allies. Community says "build-around easily hits 3, dead turn-1". Correct range: 0 (no allies) to 3 (max). Need expected ally count by game stage. |
| **Energy Siphon** | 2.5 | `resource_energy_siphon_avg = 2.5` | Assumes 1.5 damage taken. Hero must take 1-3 damage intentionally. Community split: high risk / high reward. Current model (1 base + 1.5 conditional) = 2.5 seems reasonable but undocumented. |
| **Self Confidence / Control / Preservation** | 1.985 | `resource_double_rate_sustained = 1.2` applied to typed 0.95 → 0.95 × (1 + 1.2) = 2.09 → after restriction 1.985 | Text says: "double if <5 damage sustained, triple if 0 damage". The model uses a single multiplier. Needs a two-tier model: p(0 damage) × 3 + p(1-4 damage) × 2 + p(5+ damage) × 1. |
| **The Power of … (Aggression / Justice / Leadership / Protection)** | 1.425 | `resource_double_rate_aspect = 0.5` on wild 1.0 → 1.0 + 0.5 = 1.5 → × 0.95 restriction | These are **conditional doublers**: they only generate 2 resources when spent on a matching-aspect card; otherwise they generate exactly 1 resource. The `0.5` rate approximates the fraction of deck slots filled by aspect cards — correct but undocumented. Community warning: in Basic-heavy or generic decks these cards are effectively 1-resource cards and may not justify a slot. Gemini (2025 meta): "If your deck is 40% Basic cards, these are often the first resources to be cut." |
| **The Power in All of Us** | 1.800 | `resource_double_rate_basic = 0.8` on wild 1.0 → 1.8 | Same logic. Basic cards are in every deck; 0.8 rate seems right. Document it. |
| **Montage** | 2.5 | Hardcoded as `acceleration_resources: 1.5` + `resource_gen: 1.0` | Assumes 1.5 acceleration tokens on main scheme. Community: very scenario-dependent (0 in Rhino, 3+ in Kang). Needs a context-weighted average. |
| **Organizational Support** | 2.083 | `exhaust_resources: 1.5` + typed 0.95 | Assumes 3 allies/supports exhausted at average 0.5 resource each. Trait-restricted to identity trait. Community: highly variable, build-around. |
| **The Power of Flight** | 1.420 | typed 0.95 + doubling for Aerial at 0.5 rate | Correct logic but `resource_double_rate_trait = 0.5` is undocumented. |
| **Audacity / Innovation / Reflexes / Undaunted** | *not currently scored* | These aspect "Skill" resources generate 1 typed resource plus a minor conditional bonus (e.g., heal 1, remove 1 threat) when spent on a specific action type. They were not included in the Phase 1 resource card scan. Gemini community tier: low. Reason: 1 single resource icon is "rarely enough in the current meta" and the bonus is too small to justify the deck slot vs. a Wild or Double resource. **Must be added to the resource card scoring pipeline.** |
| **Limitless Strength** | 2.422 (breakdown: `resource_gen: 2.85`) | 3 physical × 0.95 = 2.85, then restriction for hero-form-only → 2.85 × 0.85 ≈ 2.42 | This is correct but breakdown shows pre-restriction value. The restriction penalty is invisible. Additionally, Hulk's hand size (4 cards in hero form) and end-of-turn forced discard mean this card is frequently drawn when there is no 3-cost target available — an opportunity-cost penalty the model does not capture at all. Gemini: "The most 'wasted' resource card in the game due to hero design constraints." |

### 2. Breakdown Opacity

Current breakdown for Self Confidence:
```
{'resource_gen': 2.09}
```

This hides:
- Base printed resource: 1 physical = 0.95 ERT
- Conditional doubling: +1.135 (at `double_rate = 1.2`)
- Total before restriction: 2.085
- Restriction factor: 0.95
- Final: 1.985

The breakdown should surface each sub-step as a separate key, e.g.:
```python
{
    "resource_base_typed":    0.950,   # 1 physical × 0.95
    "resource_doubling_bonus": 1.035,  # conditional doubling: +1.087 × restriction
    "form_restriction":       -0.100,  # hero-form or condition penalty
}
```

### 3. Wild vs. Typed Invisible

Vibranium shows `resource_gen: 2.0` — no indication that this is 2 wild × 1.0.
Energy shows `resource_gen: 1.9` — no indication this is 2 typed × 0.95.

### 4. Limitless Strength Anomaly

3 physical resources → `3 × 0.95 = 2.85` pre-restriction, then a hero-form restriction
reduces it to 2.422. The card also has "Spend this card only in hero form" which is
a significant restriction. This is handled by `compute_restriction_factor`, but:
- The restriction penalty is not shown in the breakdown.
- The breakdown shows 2.85 (pre-restriction), but the final score is 2.422.

### 5. App Breakdown Panel Location

Currently breakdown is an `st.expander` inline under every card in the 4-column grid.
This is noisy and cramped. Users want:
- A full-width **Card Detail tab** opened by clicking a card.
- The detail view shows: card image, stats, full ERT pipeline with each step explained.
- A separate **Export tab** (see below).

### 6. No External Validation Export

No way to:
1. Filter cards by type/faction/tier.
2. Export them as JSON/CSV with full breakdown and card text.
3. Use this export as a prompt for Gemini / another LLM to cross-check community opinion.

### 7. Restriction Type Conflation — Over-penalizing Deckbuilding, Under-penalizing Draw Variance

`ERModel.compute_restriction_factor` applies a flat `0.85` multiplier per trait restriction
regardless of **when** the condition is resolved. This creates two systematic errors:

- **Construction-time restrictions are over-penalized.** A skilled deckbuilder resolves the
  condition at build time — e.g., Band Together in a Leadership ally deck will *always* have 2+
  allies in play mid-game. The restriction is not runtime variance; it is a deckbuilding contract.
  Penalizing it the same as a random restriction treats a guarantee as if it were a coin flip.

- **Hand-state / draw-order restrictions are under-penalized.** Cards that require other specific
  cards to be in hand *simultaneously* at play time have inherent draw-order variance that no
  amount of deckbuilding eliminates. The Power of Aggression only doubles if you happen to draw
  it alongside an Aggression event on the same turn — a pure probability event.

**Three-tier classification** (applies to resource cards now; all card types in Phase 2+):

| Tier | Name | Definition | Penalty multiplier | Example |
|------|------|------------|-------------------|---------|
| 1 | `construction_time` | Condition eliminated by correct deckbuilding; satisfied nearly 100% of the time in the intended deck. Runtime variance is minimal. | **0.93** (near-0 penalty) | Band Together (ally deck: 90%+ turns with 2+ allies) |
| 2 | `board_state` | Requires specific in-play conditions that deckbuilding improves but cannot guarantee at draw time. Mid-game board can be disrupted. | **0.82** (moderate) | Innovation (need *damaged* allies), Everyday Hero (need alter-ego), Montage (need acceleration tokens) |
| 3 | `hand_state` | Requires a specific other card to be in hand simultaneously. Draw-order dependent; no deckbuilding fully eliminates this. | **0.72** (significant) | The Power of Aggression (need Aggression event in same hand), Determination (need specific villain trigger on same turn) |

**Resource card classification:**

| Card | Restriction tier | Current penalty | Correct tier |
|------|-----------------|----------------|-------------|
| Vibranium, Energy, Strength, Genius | None | 1.0 | 1.0 |
| Self Confidence / Control / Preservation | `board_state` (hero damage level) | ~0.95 (via 0.95 typed) | 0.82 — **under-penalized** |
| Band Together | `construction_time` (need allies — build ally deck) | 1.5 raw (approx 0.75 of ideal) | 0.93 — **over-penalized** |
| The Power of [Aspect] | `hand_state` (need aspect card drawn simultaneously) | 0.95 | 0.72 — **significantly under-penalized** |
| The Power in All of Us | `construction_time` (basic cards are always present) | 0.90 | 0.93 — approximately correct |
| The Power of Flight / Trait variants | `construction_time` (build Aerial deck) | 0.95 | 0.93 — approximately correct |
| Organizational Support | `construction_time` (build trait-theme deck) | implicit | 0.93 |
| Effective Leadership | `construction_time` (need ally in play — build ally deck) | implicit | 0.93 |
| Innovation | `board_state` (need *damaged* ally) | implicit | 0.82 |
| Everyday Hero | `board_state` × multiplayer (AE form + 2P+) | implicit | 0.72 (compound: board + hard mode requirement) |
| Determination / Audacity (villain-triggered) | `board_state` (villain/scheme must have just acted) | implicit | 0.82 |
| Digging Deep | `board_state` (must discard a card — board-action dependent) | implicit | 0.82 |
| Energy Siphon | `board_state` (willingness to take damage, HP must be sufficient) | implicit | 0.82 |
| Montage | `board_state` (acceleration tokens on main scheme) | implicit | 0.82 |
| Limitless Strength | `board_state` (hero form) + context (no 3-cost target) | 0.85 | 0.82 |

**Observed consequence**: the current model shows staple cards (Vibranium 2.000, Strength 1.900)
looking *worse* than high-variance conditionals like Energy Siphon (2.500), which inverts the
practical pick order experienced players use. The Siphon score of 2.5 assumes best-case use;
a proper `board_state` tier penalty would bring it to ~2.05, much closer to empirical value.

**Scope note**: Full application to all card types is deferred to Phase 2. Phase 1.1 implements
the classification for resource cards only, introduces the constants, and adds the tier label to
the breakdown output so the framework is ready for Phase 2 to extend.

---

## Acceptance Criteria

- [ ] All 8 conditional resource generators have their model values documented in `mechanic_values.py`
  with a `# CALIBRATED:` comment that includes: (a) the formula used, (b) the assumed game-state
  probability, (c) a community opinion summary (1 sentence max), and (d) a suggested range.
  For **The Power of [Aspect]** cards: the comment must explicitly state the conditional doubling
  rule (2 resources only when paying for matching-aspect cards) and document the effective rate
  range for pure-aspect vs. mixed decks (0.40–0.50 vs. 0.20–0.30).
- [ ] `mechanic_values.py` contains a `# NOTE: calibration open question` block in the
  `RESOURCE_VALUES` section documenting the typed=0.95 vs. typed=1.0 tension identified by
  Gemini community validation (see External Validation Evidence section).
- [ ] **Audacity / Innovation / Reflexes / Undaunted** are added to the resource card scoring
  pipeline (their card codes are identified from the parquet, their ER values are computed,
  and they appear in `compute_resource_er_scores.py` output).
- [ ] `_evaluate_resource` in `card_evaluator.py` produces a granular breakdown with separate keys for:
  `resource_base_wild`, `resource_base_typed`, `resource_doubling_bonus`, `resource_conditional_bonus`,
  `resource_restriction_penalty` (when non-zero).
- [ ] Every resource card's breakdown includes a `restriction_tier` field
  (`"none"`, `"construction_time"`, `"board_state"`, or `"hand_state"`) and a
  `conditionality_penalty` float (the multiplier applied from the three-tier table).
  Cards with tier `"none"` must show penalty 1.0 and cards with tier `"hand_state"` must show
  penalty ≤ 0.75.
- [ ] `Limitless Strength` breakdown explicitly shows the `form_restriction` key with its penalty value.
- [ ] The Streamlit app has a **"Card Detail" tab** (top-level `st.tabs`) that opens a full-width card
  view with the complete ERT pipeline explained step-by-step when a card is selected.
- [ ] The Streamlit app has an **"Export for Audit"** tab that:
  - Lets the user pick filters (type, faction, tier, cost range).
  - Generates a JSON download with: card name, code, text, cost, tier, ERT score, full breakdown,
    and a `prompt_block` field (ready-to-paste Gemini prompt asking it to rate the card).
  - Also renders a copyable plain-text prompt block for pasting directly into a chat interface.
- [ ] Tests: 108 passed, 3 skipped (no regression).
- [ ] `scripts/compute/compute_resource_er_scores.py` output still valid after breakdown changes.

---

## Community Opinion Summary (for calibration documentation)

Gathered from marvelcdb.com reviews:

**Band Together**:
- In dedicated Leadership ally-wide decks (3 allies stable), routinely generates 3 wild. Rates as
  superior to Power of Leadership in mid/late game. Dead turn 1 without allies.
- Consensus: excellent in build-around (expected value ~2.5+ allies with 2+), mediocre in generic.
- **Recommended model**: weighted average = p(0 allies) × 0 + p(1) × 1 + p(2) × 2 + p(3) × 3.
  Community suggests ~70% of turns in Leadership decks have 2+ allies → expected ~2.1.
  Current model (1.5) is conservative. Proposed: 2.0 for Leadership faction, keep 1.5 as lower bound.

**Self Confidence / Control / Preservation**:
- "Triple if no damage" is achievable in low-pressure games (protection decks, early game).
- "Double if <5 damage" is the common case mid-game.
- "1 resource" is the worst case (taken significant hits).
- Needs probability model: p(0 dmg) ≈ 0.25, p(1-4 dmg) ≈ 0.50, p(5+ dmg) ≈ 0.25.
- Expected: 0.25 × 3 + 0.50 × 2 + 0.25 × 1 = 2.0 (typed = 2.0 × 0.95 = 1.90).
- Current model gives 1.985. Close but derivation is wrong (uses 1.2× multiplier, not probability).

**Energy Siphon**:
- High risk card: voluntarily taking up to 3 damage for resources. Valued by experienced players
  who can control when they take damage (defense events, tough, shields).
- Current model (2.5 = 1 base + 1.5 conditional) is considered reasonable.
- The damage taken has opportunity cost (brings you closer to defeat), but savvy players only
  activate when HP is high. Community consensus: fair value 2.0–3.0 depending on hero HP pool.

**Montage**:
- Scenario-dependent: excellent in Kang (3 tokens), mediocre in Rhino (0 tokens typically).
- Across all villains: acceleration token average ≈ 0.8–1.2 per turn (DATA needed).
- Current model (1.5 extra) may overvalue it. Could use ENCOUNTER_DISTRIBUTION data.

**Organizational Support**:
- Strong in dedicated trait decks (Avengers, X-Men). Mediocre otherwise.
- Community: 2–3 resource trigger is common in themed decks; 0 triggers are common outside.
- The model (1.5 exhaust) is a rough estimate; should reference avg trait ally count.

---

## External Validation Evidence (Gemini, April 2026)

A structured query was submitted to Gemini asking for community consensus on worst resource cards
and the correct ER accounting model for wild vs. typed resources. Key findings:

### Worst Resource Cards — Community Tier (confirmed)

| Card | Community Verdict | Gemini Explanation |
|------|------------------|--------------------|
| **Resourceful** | Worst in category | Net ER = 0: costs 1 to play, returns 1 wild later. No resource icon in hand → can clog the hand. |
| **The Power of [Aspect]** | Conditional tier | Provides 2 resources **only if** spent on a matching-aspect card; otherwise 1 resource. First to cut in Basic-heavy decks. |
| **Audacity / Innovation / Reflexes / Undaunted** | Low tier | 1 typed resource + minor bonus. Too low impact vs. double or wild alternatives. |
| **Limitless Strength** | Wasted in context | Technically powerful (3 physical) but Hulk's hand size = 4 + forced discard = frequently unspendable. |

*Note: Resourceful is a 1-cost basic upgrade, not a Resource-type card. Its analysis is relevant for
comparison but it should not appear in the Resource card scoring pipeline.*

### ERT Model Framing — Key Tension Identified

Our current model treats **wild = 1.0 (baseline)** and **typed = 0.95 (discounted)**.
Gemini and community math treats **typed = 1.0 (baseline)** and **wild = 1.0 + V (premium)**
where V ≈ 0.10 for decks with kicker requirements.

| Approach | Double Typed | Double Wild | Differential |
|----------|-------------|-------------|------------|
| Our model (v1) | 1.90 | 2.00 | 0.05/resource |
| Community model | 2.00 | 2.20 | 0.10/resource |

**Implication**: Our model *undervalues* typed resources by 0.05 per printed icon vs. community.
Gemini verdict: *"Lowering non-wilds to 0.95 ER doesn't quite capture how the game actually plays;
the fail rate of a non-wild resource is binary — 1.0 in decks with no requirements,
0.0 in the worst case."*

**Open Decision (defer to Phase 2 calibration)**: Should `typed_discount_factor` be raised from
0.95 to 1.0 and `wild_value` raised from 1.0 to 1.05–1.10? This would be a Phase 2 task since
it affects hero kit evaluation broadly. For Phase 1.1, document this tension in `mechanic_values.py`
as a `# NOTE: calibration open question` comment without changing the value.

### The Power of [Aspect] — Conditional Doubling Mechanics Confirmed

Community confirms: these cards generate 2 resources **only when paying for a matching-aspect card**.
The current `resource_double_rate_aspect = 0.5` approximates the fraction of a deck that is
aspect-colored. This is correct directionally but must be documented explicitly:
- Pure-aspect decks (all 15 aspect slots = same color): effective rate ~0.40–0.50
- Generic/mixed decks: rate drops to 0.20–0.30 (40% basic cards is common)
- A deck that is 40% basic cards effectively gets 1.0 + 0.5 × 0.6 = 1.30 resources per card,
  not 1.5. The model should at least note this range.

---

## Step-by-Step Implementation Plan

### Step 1.1.1 — Document all conditional resource values in `mechanic_values.py`

In `CARD_EVAL_SCALING`, replace the terse comments with full provenance blocks:

```python
# CALIBRATED: Band Together — Leadership aspect, avg 2.0 allies in mid-game
# Formula: sum(p(n_allies) * n_allies) for n in 0..3
#   p(0) = 0.15, p(1) = 0.25, p(2) = 0.35, p(3) = 0.25 (leadership avg)
#   Expected: 0.15*0 + 0.25*1 + 0.35*2 + 0.25*3 = 1.825 → rounded 1.8
# Community (marvelcdb): "excellent with 2+ allies, dead turn-1"
# Suggested range: [0, 3]. Use 1.8 (general), 2.5 (dedicated ally-wide deck).
"resource_band_together_avg": 1.8,   # CALIBRATED (was 1.5, updated with community data)
```

Do the same for: `resource_energy_siphon_avg`, `resource_double_rate_sustained`,
`resource_double_rate_basic`, `resource_double_rate_aspect`, `resource_double_rate_trait`.

For **The Power of [Aspect]** cards, the `# CALIBRATED:` block must include:
```python
# CALIBRATED: The Power of [Aspect] (Aggression/Justice/Leadership/Protection)
# These cards are CONDITIONAL DOUBLERS: they generate 2 matching-aspect resources only
# when paying for a same-aspect card; otherwise they generate exactly 1 resource.
# Formula: effective_value = typed_factor × (1 + p_aspect_card)
#   p_aspect_card = fraction of deck paying with this aspect
#   Pure-aspect deck: p ≈ 0.40–0.50  → effective ≈ 1.42–1.48 ERT
#   Mixed/generic deck: p ≈ 0.20–0.30 → effective ≈ 1.14–1.24 ERT (barely better than 1 wild)
# Community (Gemini 2025/2026): "First resources to cut in Basic-heavy or grey decks."
# Range: [0.95, 1.90]. Use 0.5 as default doubling-rate (general); 0.25 for Basic-heavy decks.
"resource_double_rate_aspect": 0.5,  # CALIBRATED (see above)
```

For **Audacity / Innovation / Reflexes / Undaunted**, add new constants and score them:
```python
# CALIBRATED: Aspect Skill resources (Audacity/Innovation/Reflexes/Undaunted)
# These provide 1 typed resource + minor conditional bonus (heal 1, remove 1 threat, etc.)
# when spent on a specific action type (attack, thwart, defend).
# Bonus ER estimate: 0.2–0.3 (one-step bonus on a matching action, p ≈ 0.5–0.6 of plays).
# Community tier: low. Reason: single resource is never enough for the current meta's costs.
# Range: [0.95, 1.25]. Use 1.10 as default (1 typed + 0.15 conditional avg).
"resource_skill_conditional_bonus": 0.15,  # CALIBRATED: avg bonus for Audacity/Innovation class
```

For Self Confidence / Control / Preservation, replace the single `resource_double_rate_sustained`
with a proper probability model:
```python
# CALIBRATED: Self-resource cards (Self Confidence / Control / Preservation)
# Text: "double if <5 dmg sustained, triple if 0 dmg"
# Probability model (2P standard, mid-game):
#   p(0 dmg)   = 0.25  (early game or high-defense heroes)
#   p(1-4 dmg) = 0.50  (common mid-game state)
#   p(5+ dmg)  = 0.25  (late game or aggressive scenarios)
# Expected multiplier: 0.25*3 + 0.50*2 + 0.25*1 = 2.0
# → typed_factor(0.95) × 2.0 = 1.90 ERT
# Community: "effectively 2 resources most of the time; triple is a nice bonus"
# Range: [0.95, 2.85]
"resource_self_sustained_prob_0dmg": 0.25,   # CALIBRATED: probability hero has 0 damage
"resource_self_sustained_prob_low":  0.50,   # CALIBRATED: probability 1-4 damage
"resource_self_sustained_prob_high": 0.25,   # CALIBRATED: probability 5+ damage
```

### Step 1.1.2 — Refactor `_evaluate_resource` breakdown granularity

Change the breakdown to separate each sub-component. Rules:

- `resource_base_wild`: wild resources × 1.0
- `resource_base_typed`: typed resources × `typed_discount_factor`
- `resource_doubling_bonus`: the *additional* value from a conditional doubling effect
  (= base_value × doubling_rate, not the full doubled value)
- `resource_conditional_bonus`: for Energy Siphon / Self / Band Together — the expected
  additional value beyond the printed icon (labelled by the mechanism)
- `form_restriction`: the penalty from `compute_restriction_factor` when it applies a
  form restriction (hero-form-only, AE-only), shown as a negative value

For Limitless Strength:
```python
breakdown = {
    "resource_base_typed": 2.85,        # 3 physical × 0.95
    "form_restriction": -0.428,         # hero-form-only restriction × 2.85
}
# raw_score = sum = 2.422
```

This matches current raw_score while being transparent.

For Self Confidence:
```python
breakdown = {
    "resource_base_typed": 0.950,       # 1 physical × 0.95
    "resource_conditional_bonus": 0.950, # doubling bonus: typed × expected_extra (≈ 0.95×1.0 avg extra)
    "condition_restriction": -0.0,      # no restriction factor here
}
```

### Step 1.1.3 — Add `resource_gen` breakdown note field to compute script

In `compute_resource_er_scores.py`, add a `"notes"` field to each output record explaining
the breakdown in plain English:

```python
"notes": _explain_resource(r["breakdown"], r["name"]),
```

Where `_explain_resource` formats a human-readable string like:
```
"2 wild × 1.000 = 2.000 ERT"
"1 energy × 0.950 + hero-form restriction: ×0.850 = 0.808 ERT"
"1 wild + doubling bonus (Basic): 1.000 × 0.800 = 0.800 extra = 1.800 ERT"
```

### Step 1.1.4 — Streamlit: Add "Card Detail" tab

Add a second top-level tab in `app.py`:
- Tab 1 (existing): "Card Tier List" — the current 4-column grid, but remove the inline
  `st.expander` breakdown section.
- Tab 2: "Card Detail" — shows a full-width panel when the user selects a card by name
  or clicks a "View Detail" button in the grid.

The Card Detail view must include:
1. Card image (full size)
2. Card text
3. **ERT Pipeline Table**: each step shown as a row:
   | Step | Value | Formula |
   |------|-------|---------|
   | Base resource (wild) | +2.000 | 2 wild × 1.000 |
   | Cost (ER) | ÷ 1 | cost 0 → ER = 1 |
   | Efficiency | = 2.000 | value / ER |
4. Breakdown bar chart (full width, labelled)
5. Parsed effects table (what CardTextParser detected)

### Step 1.1.5 — Streamlit: Add "Export for Audit" tab

- Tab 3: "Export for Audit"
- Sidebar controls: same filters as Tab 1 (type, faction, tier, cost range, name search)
- Main area:
  - Show count of filtered cards
  - "Download JSON" button: exports filtered cards as:
    ```json
    [
      {
        "name": "Band Together",
        "code": "21018",
        "text": "This card generates [wild] for each ally...",
        "cost": 0,
        "type": "resource",
        "faction": "leadership",
        "tier": "B",
        "er_score": 1.800,
        "breakdown": { "resource_base_wild": 0.0, "resource_conditional_bonus": 1.8 },
        "notes": "0 base wild icons; generates 0-3 wild based on ally count",
        "prompt_block": "Rate the Marvel Champions card 'Band Together'...[full prompt]"
      }
    ]
    ```
  - "Copy prompt" text area: a pre-built Gemini prompt block:
    ```
    You are a Marvel Champions LCG expert. I will give you a list of cards with
    their ERT scores (Effective Resource Token — higher is better, 1.0 = baseline).
    For each card, tell me:
    1. Is the ERT score reasonable given community opinion?
    2. Are there hidden synergies or situational strengths the model might miss?
    3. Mark as OVERVALUED / FAIR / UNDERVALUED.

    Cards:
    [JSON block]
    ```

### Step 1.1.6 — Add CONDITIONALITY_TIERS constants and apply to resource card evaluation

In `mechanic_values.py`, add a new section (after `CARD_EVAL_SCALING`, before `VILLAIN_STATS`):

```python
# ── SECTION K2: CONDITIONALITY TIER PENALTIES ────────────────────────────────
# Resource/card conditions can be resolved at three different times.
# The earlier the resolution, the lower the inherent variance, the lower the penalty.
#
# Tier 1 — construction_time: condition fully eliminated by correct deckbuilding.
#   Example: Band Together in an ally deck. The deckbuilder is assumed to have ensured
#   the condition; at runtime, it is nearly always met. Penalty is residual only
#   (captures the rare early-game dead draw before setup is complete).
#   CALIBRATED: 0.93 = 7% residual penalty (≈1 in 14 draws misses the condition)
#
# Tier 2 — board_state: requires in-play conditions at draw time. Deckbuilding improves
#   the probability but cannot guarantee it because board state can be disrupted
#   (allies killed, wrong game phase, wrong player count, etc.).
#   CALIBRATED: 0.82 = 18% expected value lost to mismatch draws.
#
# Tier 3 — hand_state: requires a specific OTHER card to be in hand simultaneously.
#   Draw-order dependent — the two cards must appear together in the same hand.
#   Even in maximally optimized decks, this happens ≤50% of draws.
#   CALIBRATED: 0.72 = 28% EV lost. Worst case: two specific cards in 40-card deck,
#   p(both in 6-card hand) ≈ 0.35. The 0.72 assumes a player runs multiple targets.
#
# NOTE: These replace the current flat 0.85 per-trait factor for resource cards only.
# Phase 2 will extend this framework to events, allies, upgrades, and supports.
# The existing ERModel.compute_restriction_factor() is NOT changed in Phase 1.1;
# _evaluate_resource in card_evaluator.py applies these factors directly per-card.
CONDITIONALITY_TIER_PENALTIES = {
    "none":              1.00,   # STRUCTURAL: no restriction
    "construction_time": 0.93,   # CALIBRATED: see above
    "board_state":       0.82,   # CALIBRATED: see above
    "hand_state":        0.72,   # CALIBRATED: see above
}

# Per-card restriction tier classification for resource type cards.
# Keys are card names as they appear in raw_cards.parquet.
# Used by _evaluate_resource to look up and apply the correct penalty
# and emit it as a labelled breakdown field.
RESOURCE_CONDITIONALITY = {
    # Tier: none — pure printed resources, zero runtime conditionality
    "Vibranium":                    "none",
    "Energy":                       "none",
    "Strength":                     "none",
    "Genius":                       "none",
    "Limitless Strength":           "none",   # restriction handled by form_restriction separately
    "Raw Power":                    "none",   # construction_time addressed via form_restriction
    # Tier: construction_time — condition met by correct deckbuilding
    "Band Together":                "construction_time",   # need allies → build ally deck
    "Organizational Support":       "construction_time",   # need trait allies → build trait deck
    "The Power in All of Us":       "construction_time",   # basic cards always present
    "The Power of Flight":          "construction_time",   # build Aerial deck
    # Tier: board_state — in-play conditions at draw time
    "Self Confidence":              "board_state",   # hero damage level at draw time
    "Self Control":                 "board_state",
    "Self Preservation":            "board_state",
    "Energy Siphon":                "board_state",   # HP headroom required
    "Montage":                      "board_state",   # acceleration tokens on scheme
    "Everyday Hero":                "board_state",   # AE form + multiplayer
    # Tier: hand_state — requires specific other cards in hand simultaneously
    "The Power of Aggression":      "hand_state",
    "The Power of Justice":         "hand_state",
    "The Power of Leadership":      "hand_state",
    "The Power of Protection":      "hand_state",
    # Audacity/Innovation/Reflexes/Undaunted — board_state or hand_state per card text
    # (classified per-card once card codes are confirmed from parquet)
}
```

In `_evaluate_resource` in `card_evaluator.py`, after computing `raw_score`, look up the
card name in `RESOURCE_CONDITIONALITY`, apply the corresponding factor from
`CONDITIONALITY_TIER_PENALTIES`, and add two breakdown keys:
```python
tier = RESOURCE_CONDITIONALITY.get(card_name, "none")
penalty = CONDITIONALITY_TIER_PENALTIES[tier]
if penalty < 1.0:
    breakdown["conditionality_penalty"] = round(penalty - 1.0, 3)  # negative delta
breakdown["restriction_tier"] = tier  # always emitted, even if "none"
raw_score *= penalty
```

Note: this replaces the ad-hoc `resource_double_rate_aspect × 0.95` product currently used
for The Power of Aspect cards. The doubling rate stays in `CARD_EVAL_SCALING` (captures the
probability the card doubles), and the `hand_state` tier penalty is applied on top.

---

### Step 1.1.7 — Run tests and update regression fixtures if scores changed

```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -m pytest tests/ --tb=short -q
```

If any resource card regression fixture fails due to breakdown key renaming
(not score change), update fixtures:
```powershell
.venv\Scripts\python.exe -m scripts.diagnostics.gen_regression_fixtures
```

The regression test only checks `er_score` (raw_score), not breakdown keys.
Score changes are expected only for Band Together (1.5 → 1.8 base, then ×0.93 construction_time =
~1.67; note this is still higher than the old 1.5 because the base expectation is higher).
Self-sustained cards: 1.985 → 1.90 × 0.82 (board_state) ≈ 1.56.
The Power of Aspect cards: 1.425 → (1.0 + 0.5) × 0.72 (hand_state) × 0.95 ≈ 1.02.
Audacity/Innovation/Reflexes/Undaunted additions will require new fixture entries.

> **Fixture update rule**: if a score change is *caused by* the new conditionality tier model
> (not a bug), the fixture must be updated to the new value AND a comment added to the fixture
> JSON explaining the tier classification. Do NOT silently update fixtures — document why.

---

## Known Risks

- Renaming breakdown keys in `_evaluate_resource` will not break any test (tests check `er_score`,
  not breakdown keys). But `compute_resource_er_scores.py` output schema will change
  (`resource_gen` will be replaced by `resource_base_wild` + `resource_base_typed` + bonuses).
  Update that script's output format too.
- Band Together value change (1.5 → 1.8) is a score change, not just a breakdown change.
  The regression fixture for Band Together does not currently exist — add it after this phase.
- Streamlit tabs require `st.tabs([...])` which is available in Streamlit ≥ 1.12.
  Check the installed version before implementation:
  ```powershell
  .venv\Scripts\python.exe -c "import streamlit; print(streamlit.__version__)"
  ```

---

## Files to Modify

| File | Change |
|------|--------|
| `src/mcda/analytics/core/mechanic_values.py` | Expand `CARD_EVAL_SCALING` with probability-model constants; add calibration open question note to `RESOURCE_VALUES`; add `CONDITIONALITY_TIER_PENALTIES` and `RESOURCE_CONDITIONALITY` dicts |
| `src/mcda/analytics/mathematical/er_model.py` | No changes to `compute_restriction_factor` in Phase 1.1. Phase 2 will extend it with tier-awareness. |
| `src/mcda/analytics/balance/card_evaluator.py` | Refactor `_evaluate_resource` breakdown granularity; apply conditionality tier lookup; add handling for Audacity/Innovation class |
| `scripts/compute/compute_resource_er_scores.py` | Add `notes` field; update output schema; add Audacity/Innovation/Reflexes/Undaunted cards |
| `app.py` | Add Card Detail tab and Export for Audit tab |
| `tests/regression/regression_fixtures.json` | Add Band Together fixture; add Audacity/Innovation fixtures; update Energy/Strength/Genius if needed |

---

## Test Commands

```powershell
# After all changes:
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -m pytest tests/ --tb=short -q
# Expected: 108 passed, 3 skipped (or more if new fixtures added)

# Verify resource scoring still runs:
.venv\Scripts\python.exe -m scripts.compute.compute_resource_er_scores

# Verify Streamlit app loads (no crash):
.venv\Scripts\python.exe -c "import ast; ast.parse(open('app.py').read()); print('app.py syntax OK')"
```

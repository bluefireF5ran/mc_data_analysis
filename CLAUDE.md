# CLAUDE.md — Marvel Champions Research Platform

Marvel Champions LCG card evaluation and rules research platform. Combines an Effective Resources (ER) card-scoring model with an LLM-extracted rules knowledge base from the official Rules Reference (v17).

---

## The Golden Rules

1. **Card text overrides base rules.** If card text conflicts with the Rules Reference or Learn to Play book, card text takes precedence.
2. **"Cannot" is absolute.** The word "cannot" stops an effect or action from occurring. Card text can override a "cannot" rule only if the card explicitly says so.
3. **If an effect cannot be fully resolved, resolve it as fully as possible.**
4. **The Grim Rule**: If the rules do not address a situation, choose the option most unfavorable to the players.

---

## Round Structure

### Player Phase

| Step | Label | Description |
|------|-------|-------------|
| 1 | Take Turns | Each player (in player order) takes one turn. |
| 2 | Discard, Draw, Ready | After all turns, players discard down/draw up to hand size and ready all exhausted cards. |
| 3 | End Lasting Effects | Effects lasting "until the end of the [player] phase" end. |
| 4 | Resolve After Effects | "When/after the player phase ends" effects resolve. |

#### End of Player Phase (sub-steps)
1. Each player **discards down** to hand size (in player order; may discard voluntarily).
2. Each player simultaneously **draws up** to hand size.
3. Each player simultaneously **readies** all their cards; ready each exhausted encounter card.
4. "Until the end of the [player] phase" effects end.
5. "When/after the [player] phase ends" effects resolve.

### Villain Phase

| Step | Label | Description |
|------|-------|-------------|
| 1 | Place Threat | Place threat equal to main scheme's acceleration field + any acceleration icons/tokens. |
| 2 | Enemies Activate | In player order: (a) villain activates against the player; (b) each engaged minion activates against that player, in that player's chosen order. |
| 3 | Deal Encounter Cards | Deal 1 encounter card per player + 1 extra per hazard icon on a card in play (in player order). |
| 4 | Reveal Encounter Cards | First player reveals their cards one at a time; each player repeats in player order. |
| 5 | Pass First Player Token | Pass the first player token to the next clockwise player. |
| 6 | End of Villain Phase / Round | (a) "Until the end of the [villain] phase" and "until the end of the round" effects end. (b) "When/after the [villain/round] phase ends" effects resolve. |

---

## Win / Loss Conditions

### Players Win
- The **final villain stage is defeated**.
- Some scenarios have alternate win conditions.

### Players Lose
- The **final main scheme stage is completed** (villain wins).
- An **infinite acceleration loop** occurs (encounter deck and discard pile both empty simultaneously — players lose immediately).
- Some scenarios have alternate loss conditions.

### Villain Stage Transitions
- Remove defeated stage; reveal next stage; set HP dial as indicated.
- Excess damage does **not** carry over to the new stage.
- **Same-title villain**: attachments, upgrades, status cards, counters, and non-damage tokens carry over. Ongoing activation resumes.
- **Different-title villain**: nothing carries over. Ongoing activation ends without resolving.
- Revealing a villain **cannot be canceled**.

### Player Elimination
1. If eliminated player has first player token, pass it clockwise.
2. Engaged minions re-engage the next clockwise player (retaining all tokens, attachments, boost cards, status cards).
3. Non-owned permanent attachments: resolve "attach to" text or remove from game. Other permanent cards: remove from game. All other cards: owner's discard pile.
4. Remove eliminated player's play area and all game elements from the game.

---

## Status Cards

| Status | Effect | Removed When | Stacks? |
|--------|--------|-------------|---------|
| **Confused** | Cancels next scheme or thwart. | After the canceled action; remove all confused cards of that type. | No (see Steady) |
| **Stunned** | Cancels next attack. | After the canceled action; remove all stunned cards of that type. | No (see Steady) |
| **Tough** | Prevents all damage once; discard a tough card instead. | When the character would take damage. | No |

**Steady override**: A character with Steady requires **two** confused/stunned cards to be affected.  
**Stalwart interaction**: If a character with stunned/confused gains Stalwart, all stunned/confused cards are immediately removed.  
**Vulnerable interaction**: If a confused or stunned character has the vulnerable keyword, it is immediately discarded.

---

## Token Types

| Token | Tracks | Removed When |
|-------|--------|-------------|
| **Damage** | Hit points | Character is defeated (≤0 HP) |
| **Threat** | Scheme cards | Card leaves play |
| **Acceleration** | Main scheme threat | Does **not** leave play when the main scheme advances |
| **All-Purpose Counter** | Varies | Card leaves play |

---

## Damage Resolution Order

1. "When [character] would deal/be dealt any amount of damage…" abilities
2. Tough status cards
3. "When [character] would take any amount of damage…" abilities
4. "When [character] takes any amount of damage…" abilities
5. Damage is placed on the character
6. "When [character] would be defeated…" abilities
7. "When [character] is defeated…" abilities and "When Defeated" abilities
8. Character is discarded
9. "After [character] deals/is dealt/takes damage…" or "after [character] defeats/is defeated…" abilities

---

## Keywords (27 Total)

| Keyword | Type | Effect Summary |
|---------|------|----------------|
| **Alliance** | triggered | After a player plays this card and pays its cost, each other player may exhaust one of their allies. For each ally exhausted this way, the card's controller reduces its cost by 1 (retroactively generating resources). |
| **Assault** | triggered | After an enemy with assault attacks a player, place 1 threat on the main scheme. |
| **Guard** | static | While a minion with guard is engaged with a player, that player cannot attack the villain. |
| **Hinder X** | enters_play | When a card with hinder X enters play, place X additional threat on each scheme. |
| **Incite X** | triggered | After an enemy with incite X activates, place X additional threat on the main scheme. |
| **Linked (Card Title)** | static | Cannot be in any deck. Set aside during setup if any deck includes the linked card's triggering card. Does not count toward deck size. |
| **Overkill** | combat | Excess damage to an ally/minion simultaneously deals that excess to the ally controller's identity (ally) or the villain (minion). Does not trigger if the attacked character had a tough status card. |
| **Patrol** | static | While a minion with patrol is engaged with a player, that player cannot use their cards to thwart the main scheme. |
| **Peril** | triggered | While resolving a peril card, that player cannot consult others, and other players cannot play cards or trigger abilities. |
| **Permanent** | static | Cannot be defeated, leave play, or be text-blanked except by same-set abilities. Set aside before setup step 1; enter play by other card abilities. Not valid targets for effects that would remove them. |
| **Piercing** | combat | Discards tough status cards from the attacked character before dealing damage. No discard if the attack deals 0 damage. |
| **Quickstrike** | triggered | After a minion with quickstrike engages a hero-form player, that minion immediately attacks them. |
| **Ranged** | combat | An attack with ranged ignores the retaliate keyword. |
| **Requirement (Resources)** | cost_modifier | Cannot be played unless required resource types are spent. Cannot be played "ignoring its cost." |
| **Restricted** | static | Max 2 restricted cards in play per player. If ever over 2, immediately discard down to 2. |
| **Retaliate X** | triggered | After a character with retaliate X is attacked, deal X damage to the attacker. Stacks: sum all instances. Character must be in play after the attack resolves. |
| **Setup** | enters_play | Begins the game in play (placed during "Put Setup Cards Into Play" step). |
| **Stalwart** | static | Cannot be stunned or confused. Gaining stalwart removes all existing stunned/confused cards. |
| **Steady** | static | Requires 2 stunned or 2 confused cards to be affected. After a canceled action, all cards of that type are removed. |
| **Surge** | triggered | After revealed, reveal 1 additional encounter card. Finish resolving the original card and its responses before revealing the extra card. |
| **Team-Up** | static | Deckbuilding: identity must match one named character. Play: both named friendly characters (identity or ally; title or subtitle match) must be in play. |
| **Teamwork (Trait)** | triggered | After a minion with teamwork enters play and engages a player, if at least one other minion sharing the specified trait is in play, the new minion immediately activates against its player. |
| **Temporary** | static | Must be discarded from play at end of the round. |
| **Toughness** | enters_play | When a character with toughness enters play, place a tough status card on it. |
| **Tough** (status) | static | Prevents all damage once (discard 1 tough card instead). Hero with tough defending: DEF reduces damage first; if damage → 0, tough is not discarded. |
| **Victory X** | static | When this card leaves play under qualifying conditions, place it in the victory display (worth X victory points). |
| **Villainous** | triggered | When a minion with villainous activates, give it a facedown boost card. On activation resolution, flip it, apply boost icons, resolve boost ability. A "villain" reference in the boost ability still applies to the villain, not the minion. |

---

## Interaction Rulings (15)

### Damage

| Scenario | Ruling | Agent Guidance |
|----------|--------|----------------|
| **Overkill + undefended attack** | Excess damage to an ally → controller's identity. Excess to a minion → villain. | Overkill from minions → villain; from allies → controller identity. |
| **Ally defense vs identity defense** | Ally takes full attack damage. Identity reduces damage via DEF or defense ability. | Distinguish ally taking full hit vs identity using DEF/defense abilities. |
| **Tough + piercing** | Piercing discards tough before damage. If attack would deal 0 damage, tough is NOT discarded. | Piercing removes toughness first, but not if damage is 0 after reduction. |
| **Indirect damage assignment** | Cannot assign more indirect damage than would defeat the character. | Indirect damage cannot exceed defeat threshold per assignment. |

### Ability / Timing

| Scenario | Ruling | Agent Guidance |
|----------|--------|----------------|
| **Confused/stunned + labeled abilities** | Using an attack ability while stunned: ability is canceled (costs still paid), status card removed. Identity is not considered to have attacked. | Stunned/confused removes the card and cancels the ability; costs are still paid. |
| **Costs vs canceled effects** | If an ability's effects are canceled, costs are still paid. | Costs are always paid regardless of cancellation. |
| **"Each player" effect, incomplete resolution** | A player who cannot fully resolve it resolves as much as possible. The next player continues. | Players resolve sequentially; stop when unable. |
| **Delayed effect timing** | "Until the end of the round" expires just **before** "at the end of the round" abilities initiate. | Until-end effects expire first, then at-end effects fire. |
| **Peril in solo** | Peril restriction is technically active in solo but has no effect (no other players exist). | Peril applies universally but is moot in solo. |

### Targeting / Other

| Scenario | Ruling | Agent Guidance |
|----------|--------|----------------|
| **"Cannot" + golden rules** | Card text overrides "cannot" rules. But "cannot" is otherwise absolute. | Card text beats base rules, even with "cannot." |
| **Crisis icon targeting** | Ability can be initiated if at least one valid target exists, even if crisis prevents removing threat from main scheme. | Initiation is allowed if any valid target exists; crisis only blocks main scheme removal. |
| **Team-Up deckbuilding vs play** | Identity must match one named character (deckbuilding). Both named characters must be in play to play the card. | Two separate restrictions: deckbuilding identity match AND both named characters in play. |
| **Acceleration token persistence** | Acceleration tokens on the main scheme persist when it advances; they are not removed. | Acceleration tokens survive scheme advancement. |
| **Player elimination → minion re-engage** | Engaged minions move to next clockwise player, retaining all tokens and attachments. | Minions re-engage the next player clockwise with everything on them. |
| **Resource overpay** | Resources beyond the cost are lost after paying; they are not retained or transferred. | Excess resources are simply lost. |

---

## Environment Setup

```powershell
# Activate venv
.venv\Scripts\Activate.ps1

# Always set encoding before LLM passes
$env:PYTHONIOENCODING="utf-8"

# Run full test suite
.venv\Scripts\python.exe -m pytest tests/ --tb=short -q

# Run rules KB integration tests
.venv\Scripts\python.exe -m pytest tests/integration/test_rules_kb.py -v
```

**Python**: `.venv\Scripts\python.exe` — never system Python.  
**LLM config**: Copy `config/llm_settings.template.json` → `config/llm_settings.json` and fill in `api_key`. This file is gitignored.

---

## Quick Reference

| Item | Value |
|------|-------|
| **Python** | `.venv\Scripts\python.exe` (Windows venv; Python 3.14.3) |
| **Run tests** | `.venv\Scripts\python.exe -m pytest tests/ --tb=short -q` |
| **Baseline** | 186 passed, 3 skipped |
| **Run scripts** | `python -m scripts.<subpackage>.<name>` from project root |
| **Encoding** | Always set `$env:PYTHONIOENCODING="utf-8"` before LLM passes |
| **Project root** | `F:\Personal_Fran\Juegos\Mesa\Marvel_Champions\mc_research_platform\mc_data_analysis` |

---

## Architecture

```
src/mcda/
├── analytics/
│   ├── core/
│   │   ├── mechanic_values.py          ← Single source of truth for ALL ER constants
│   │   ├── villain_context.py          ← Villain-specific context + player count support
│   │   ├── improved_mechanic_values.py ← Data-driven ER baselines from card pool
│   │   ├── improved_effect_valuer.py   ← Enhanced valuer with empirical baselines
│   │   └── universal_context.py        ← Cross-scenario context
│   ├── balance/
│   │   ├── text_parser.py              ← Regex pattern matching (Peril, Team-Up, etc.)
│   │   ├── enhanced_text_parser.py     ← KB-backed parser combining regex + pattern matching
│   │   ├── effect_valuer.py            ← Card text → ER value per effect
│   │   ├── card_evaluator.py           ← Scores ally/event/upgrade/support cards
│   │   ├── card_knowledge_base.py      ← KB from 1,456 pre-parsed cards (effect patterns, stats)
│   │   ├── card_pattern_matcher.py     ← Rule-based pattern matcher with confidence scoring
│   │   ├── pool_effect_evaluator.py    ← Bridge from card_parser pool data → ParsedEffects
│   │   ├── hero_ability_parser.py      ← Hero ability text parsing
│   │   └── hero_evaluator.py           ← Hero identity card scoring (Phase D)
│   ├── mathematical/
│   │   └── er_model.py                 ← Power-law cost penalties, CardEvaluation dataclass
│   └── patterns/
│       └── output.py                   ← EvaluationRunner: all cards × all villain contexts
├── pipeline/
│   ├── card_parser/                    ← LLM-driven card text → structured Interlingua pipeline
│   └── ...                             ← Data ingestion, processing, rules, validation
├── services/                           ← Business logic
├── config/                             ← Configuration management
└── web/                                ← API endpoints (legacy)
```

**Data flow** (base pipeline): `mechanic_values.py` → `villain_context.py` → `effect_valuer.py` → `card_evaluator.py` → ER scores

**Data flow** (improved pipeline): `card_parser/` → `card_parser_full_pool.json` → `card_knowledge_base.py` → `improved_mechanic_values.py` → `improved_effect_valuer.py` → `card_evaluator.py` (with `pool_effect_evaluator.py` bridge)

---

## LLM Rules Extraction Pipeline

Passes 0–10 extract structured rules from `data/raw/rules_glossary_v17.json` into a knowledge base.

### Provider Config (`llm_settings.json`, gitignored)

```json
{
  "base_url": "https://crof.ai/v1",
  "api_key": "YOUR_API_KEY",
  "model": "kimi-k2.5",
  "max_tokens": 32768,
  "timeout": 600,
  "retries": 3
}
```

Copy from `config/llm_settings.template.json`. The template also lists available models.

### Running Individual Passes

```powershell
$env:PYTHONIOENCODING="utf-8"
python -m scripts.maintenance.pass_0_preprocessing    # normalize glossary → rules_clean.json
python -m scripts.maintenance.pass_1_round_flow       # round structure
python -m scripts.maintenance.pass_2_player_actions   # player actions
python -m scripts.maintenance.pass_3_villain_phase    # villain phase details
python -m scripts.maintenance.pass_4_card_types       # card type catalogue
python -m scripts.maintenance.pass_5_keywords         # keyword glossary (27 keywords)
python -m scripts.maintenance.pass_6_ability_timing   # ability timing windows
python -m scripts.maintenance.pass_7_status_tokens    # status cards & tokens
python -m scripts.maintenance.pass_8_win_loss         # win/loss conditions
python -m scripts.maintenance.pass_9_interactions     # interaction rulings (15 entries)
python -m scripts.maintenance.pass_10_synthesis       # merge → rules_knowledge_base.json
```

### Running All Passes at Once

```powershell
$env:PYTHONIOENCODING="utf-8"
python scripts/maintenance/run_all_passes.py
```

### Critical Constraints

- **DO NOT modify `pass_0_preprocessing.py`** — it is the canonical v2 rewrite.
- Always use `.venv\Scripts\python.exe`, never system Python.
- CLI arg is `--pass-num` (not `--pass` — reserved Python keyword).
- `run_llm_pass.py` uses `extract_json()` which strips code fences and handles leading prose.

### Pass Outputs (`data/processed/`)

| File | Size | Contents |
|------|------|----------|
| `rules_clean.json` | 260 entries | Normalized glossary (UPPER_SNAKE_CASE IDs) |
| `rules_round_flow.json` | 5 KB | 3 phases with ordered steps |
| `rules_player_actions.json` | — | Player action options |
| `rules_villain_phase.json` | — | Villain phase detail |
| `rules_card_types.json` | 12 KB | Card type catalogue |
| `rules_keywords.json` | 18 KB | 27 keywords, full schema |
| `rules_ability_timing.json` | 36 KB | 2 ability types (valid; threshold intentionally low) |
| `rules_status_tokens.json` | — | Confused, stunned, tough + 4 token types |
| `rules_win_loss.json` | — | Win/loss conditions, villain stage transitions |
| `rules_interactions.json` | 9 KB | 15 interaction rulings |
| `rules_knowledge_base.json` | 345 KB | Merged synthesis of all passes |

### Validation Tests

```powershell
.venv\Scripts\python.exe -m pytest tests/integration/test_rules_kb.py -v
```

Expected: 14 passed, 2 skipped (ability_timing skips because it has only 2 types, not 4 — intentional).

---

## ER Model

**Formula**: `ER = printed_cost + 1`

**Cost Penalties** (power-law by card type):
- `event`: steepest (one-shot, full cost per use)
- `ally`: moderate (stays ~2 turns)
- `upgrade`/`support`: gentle (amortized over many turns)

**Sign Convention**: Positive ER = beneficial to player; Negative ER = detrimental.

**Multiplayer**: `compute_contextual_values(profile, mode, player_count=2)` — 1–4P; 2P is baseline (multiplier = 1.0).

---

## mechanic_values.py Conventions

Every constant has a provenance label in comments:

- **DATA**: Computed from card/villain data; reproducible via pipeline script.
- **DERIVED**: Calculated from other DATA/DERIVED values via documented formula.
- **CALIBRATED**: Set by game-design judgment; cannot be fully derived.
- **STRUCTURAL**: Game rules (e.g., hand size = 6).

Private scalars prefixed `_` hold intermediates. Section dicts (`VILLAIN_STATS`, `ER_BASELINES`, `GAME_CONSTANTS`, etc.) are the public API.

### Key Sections Added

- **PLAYER_KEYWORD_VALUES**: Static keyword valuations for Retaliate X, Toughness, and Ranged on player cards
- **CONDITION_TIERS**: 5-tier condition penalty system (guaranteed/easy/moderate/hard/hero_lock)

---

## Compute Pipeline Scripts

| Script | Output | Computes |
|--------|--------|----------|
| `scripts/compute/compute_foundational_stats.py` | `foundational_stats.json` | Encounter rates, minion/ally/hero stats |
| `scripts/compute/compute_er_baselines.py` | `er_baselines.json` | ER baselines per mechanic |
| `scripts/compute/compute_tier_thresholds.py` | `tier_thresholds.json` | Percentile-based tier breakpoints |
| `scripts/compute/compute_6b_values.py` | `6b_values.json` | Per-technique damage, trait fractions |
| `scripts/compute/compute_attachment_env_ev.py` | `attachment_env_ev.json` | Encounter attachment EV |
| `scripts/compute/compute_resource_economy.py` | `resource_economy.json` | Typed vs wild resource value |
| `scripts/compute/compute_villain_stats_comprehensive.py` | `villain_stats_corrected.csv` | 56 villain ATK/SCH/HP |

---

## Key Data Files

| File | Description |
|------|-------------|
| `data/processed/raw_cards.parquet` | 4230 cards, 72 columns (MarvelCDB) |
| `data/processed/villain_stats_corrected.csv` | 56 villains, standard mode |
| `data/processed/rules_knowledge_base.json` | 345 KB merged rules KB |
| `data/processed/card_parser_full_pool.json` | 1,456 pre-parsed cards (structured effects for KB) |
| `data/raw/rules_glossary_v17.json` | Source glossary (260 terms) |

---

## Tests

```
tests/unit/        ← 13 test files (mechanic constants, card eval, patterns, pool bridge, model improvements)
tests/regression/  ← 21 card score regression tests (regression_fixtures.json)
tests/integration/ ← Integration + rules KB tests (test_rules_kb.py)
```

Rules:
- Never change constants without adding a validation test.
- After modifying constants, run tests, then regenerate fixtures if they fail.
- Always maintain ≥90% pass rate.

**Regenerate regression fixtures**:
```powershell
python -m scripts.diagnostics.gen_regression_fixtures
```

---

## Commit Conventions

- Use conventional commit prefixes: `feat:`, `fix:`, `refactor:`, `chore:`, `docs:`, `test:`
- Do **not** add co-author lines to commits.

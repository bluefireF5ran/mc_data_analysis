# MC Data Analysis

Marvel Champions LCG card evaluation and balance analysis platform. Scores every card via an Effective Resources (ER) model: `ER = printed_cost + 1`.

## Quick Reference

- **Python**: `.venv\Scripts\python.exe` (Windows venv; Python 3.14.3)
- **Run tests**: `.venv\Scripts\python.exe -m pytest tests/ --tb=short -q` (94 passing, 1 skipped)
- **Run scripts**: `python -m scripts.compute.<name>`, `python -m scripts.diagnostics.<name>`, or `python -m scripts.maintenance.<name>` from project root
- **Project root**: `F:\Personal_Fran\Juegos\Mesa\Marvel_Champions\mc_research_platform\mc_data_analysis`
- **Windows PowerShell**: Always use temp `.py` files for multi-line Python, never `-c` with complex code.
- **Player Count Support**: Use `player_count` parameter in `compute_contextual_values()` (1P-4P; 2P is baseline)

## Architecture

```
src/mcda/
├── analytics/
│   ├── core/
│   │   ├── mechanic_values.py       ← Single source of truth for ALL ER constants
│   │   │                              PLAYER_COUNT_MULTIPLIERS, RULES_FIDELITY_PENALTIES,
│   │   │                              HERO_ABILITY_VALUES, GAME_CONSTANTS, ER_BASELINES, etc.
│   │   ├── villain_context.py       ← Villain-specific context adjustments + player count support
│   │   └── universal_context.py    ← Universal (cross-scenario) context
│   ├── balance/
│   │   ├── text_parser.py           ← Low-level text pattern matching (Peril, Team-Up, etc.)
│   │   ├── effect_valuer.py         ← Converts parsed card text → ER value per effect
│   │   ├── card_evaluator.py        ← Scores full hero-deck cards (ally/event/upgrade/support)
│   │   ├── hero_ability_parser.py   ← Parses hero ability text
│   │   └── hero_evaluator.py        ← Scores hero identity cards (Phase D; not wired to main pipeline)
│   ├── mathematical/
│   │   └── er_model.py              ← Cost-penalty curves (power law), CardEvaluation dataclass
│   └── patterns/
│       └── output.py                ← EvaluationRunner: full pipeline across all cards × all villains
├── pipeline/                        ← Data ingestion, processing, rules, validation, versioning
├── services/                        ← Business logic not tied to analytics
├── config/                          ← Configuration management
└── web/                             ← API endpoints (legacy)
```

**Data flow**: `mechanic_values.py` → `villain_context.py` (with player_count) → `effect_valuer.py` → `card_evaluator.py` → ER scores

**Full evaluation**: `EvaluationRunner` in `analytics/patterns/output.py` scores ~1,500 hero cards across 56 villain contexts and exports JSON rankings.

**Multiplayer Context**: `compute_contextual_values(profile, mode, player_count=2)` accepts 1-4 players; applies stat multipliers via `ContextualValues.apply_player_count_multipliers()`. 2P is baseline (multiplier = 1.0).

## Key Data Files

| File | Description |
|------|-------------|
| `data/processed/raw_cards.parquet` | 4230 cards, 72 columns (from MarvelCDB) |
| `data/processed/villain_stats_corrected.csv` | 56 villains, standard mode |
| `data/processed/foundational_stats.json` | Section A constants pipeline output |
| `data/processed/er_baselines.json` | ER baseline rates per mechanic |
| `data/processed/tier_thresholds.json` | Percentile-based tier breakpoints (S+ through F) |
| `data/processed/resource_economy.json` | Resource icon distribution & requirement analysis |
| `data/processed/6b_values.json` | Text-parsing derived C2 values |
| `data/processed/attachment_env_ev.json` | Encounter attachment/environment EV analysis |

## Reproducibility Pipeline Scripts

Each `compute_*.py` script reads raw data, computes derived constants, and outputs a JSON file. Re-run to refresh after data changes.

| Script | Output | What it computes |
|--------|--------|------------------|
| `scripts/compute/compute_foundational_stats.py` | `foundational_stats.json` | Section A: encounter rates, minion stats, ally stats, hero stats |
| `scripts/compute/compute_er_baselines.py` | `er_baselines.json` | ER baselines: damage_er, threat_er, block_er, draw_er, heal_er, prevent_er |
| `scripts/compute/compute_tier_thresholds.py` | `tier_thresholds.json` | Tier breakpoints from card score distribution (percentile-based) |
| `scripts/compute/compute_6b_values.py` | `6b_values.json` | Per-technique damage, trait fractions, deck pool sizes |
| `scripts/compute/compute_attachment_env_ev.py` | `attachment_env_ev.json` | Encounter attachment & environment card EV from text parsing |
| `scripts/compute/compute_resource_economy.py` | `resource_economy.json` | Typed vs wild resource value, requirement penalty |
| `scripts/compute/compute_villain_stats_comprehensive.py` | `villain_stats_corrected.csv` | Villain ATK/SCH/HP across 56 scenarios |

## mechanic_values.py Conventions

### Value Categories

Every constant has one of these provenance labels (in comments):

- **DATA**: Computed directly from card/villain data. Has a pipeline script that can reproduce it.
- **DERIVED**: Calculated from other DATA/DERIVED values via a documented formula.
- **CALIBRATED**: Set by game-design judgment. Cannot be fully derived from data alone.
- **STRUCTURAL**: Game rules (e.g., hand size = 6). Not data-dependent.

### Code Patterns

- Private scalars (prefixed `_`) hold intermediate derivations, placed before the dict that uses them.
- Section-level dicts (`VILLAIN_STATS`, `ER_BASELINES`, `GAME_CONSTANTS`, etc.) are the public API.
- `TIER_THRESHOLDS` loads from JSON at import time with hardcoded fallback.
- All values use 2-player standard mode as the default context.

### Sign Convention

- **Positive ER** = beneficial to the player
- **Negative ER** = detrimental to the player (encounter cards, villain effects)

## Tests

```
tests/unit/
  test_mechanic_values_consistency.py  ← 62 tests: formulas match, DATA matches pipeline
  test_card_eval_structure.py          ← Card evaluator output structure
  test_comprehensive_patterns.py       ← Pattern detection coverage
  test_cost_pattern_debug.py           ← Cost penalty curve validation
  test_deep_dive_patterns.py           ← Deep pattern analysis
  test_event_card_breakdown.py         ← Event card classification
  test_event_sample.py                 ← Event card sample scoring
  test_exact_pattern_analysis.py       ← Exact regex pattern matching
  test_multi_effect_patterns.py        ← Multi-effect detection
  test_razor_debug.py                  ← Edge case debugging
  test_suspicious_events.py            ← Suspect scoring outliers
tests/regression/
  test_er_model_regression.py          ← 21 tests: reference card scores within tolerance
  regression_fixtures.json             ← Regenerate: python -m scripts.diagnostics.gen_regression_fixtures
tests/integration/
  test_metrics.py                      ← 1 integration test
```

Run all: `.venv\Scripts\python.exe -m pytest tests --tb=short -q`

### Adding Tests After Changing Constants

1. Change the constant in `mechanic_values.py`
2. Run `python -m pytest tests/ --tb=short -q`
3. If regression fixtures break, regenerate: `python -m scripts.diagnostics.gen_regression_fixtures`
4. Re-run tests to confirm green

## Common Tasks

### Score a single card
```python
from scripts.card_tiering_engine import load_player_cards, evaluate_all, row_to_card_dict
```

### Export mechanic_values.json
```bash
python -m scripts.maintenance.export_mechanic_values
```

### Run diagnostic analyses
```bash
python -m scripts.diagnostics.analyze_damage_events
python -m scripts.diagnostics.analyze_hp_preservation_events
python -m scripts.diagnostics.analyze_threat_events
python -m scripts.diagnostics.analyze_game_mechanics
```

### Process a rulebook PDF
```bash
python -m scripts.maintenance.process_rulebook_pdf data/rulebooks/core_rules.pdf --skip-database
```

### Update a foundational constant
1. Modify the relevant `compute_*.py` script or data source
2. Re-run: `python -m scripts.compute.compute_foundational_stats`
3. Update `mechanic_values.py` to match the new JSON output
4. Run tests: `python -m pytest tests/ --tb=short -q`

## Phase F: Rules Fidelity Fixes

**Objective**: Implement missing game rule edge cases and multiplayer-specific keyword restrictions.

**Completed (✓):**

1. **Peril Keyword Parsing** - `text_parser.py` now detects `has_peril` flag
   - Solo (1P): No penalty (help doesn't exist anyway)
   - Multiplayer (2P+): -40% penalty (loses "help" flexibility)

2. **Team-Up Keyword Parsing** - `text_parser.py` now detects `has_team_up` flag
   - Solo (1P): -100% penalty (unplayable)
   - Multiplayer (2P+): -30% coordination tax

3. **Rules Fidelity Constants** - New `RULES_FIDELITY_PENALTIES` dict in `mechanic_values.py`:
   - `peril_solo_penalty`: 0.0
   - `peril_multiplayer_penalty`: -0.4
   - `team_up_solo_penalty`: -1.0
   - `team_up_multiplayer_penalty`: -0.3
   - `remove_from_game_bonus`: 0.12 (upgraded from 0.08)
   - `encounter_deck_thin_penalty`: 0.01

4. **Penalty Application** - `effect_valuer.py` applies context-aware penalties:
   - Penalties computed as fraction of total positive effect value
   - Player count automatically determines which penalty applies

**Test Results**: ✓ All 94 tests passing, 1 skipped. Rules fidelity system operational end-to-end.

## Phase D: Hero Ability Scoring

**Objective**: Add ER scoring support for hero identity cards (hero forms and hero abilities).

**Completed (✓):**

1. **Hero Constants** - Added `HERO_ABILITY_VALUES` to `mechanic_values.py`
   - 14 centralized constants for hero stat and ability valuation
   - Covers ATK/THW/DEF/health/recover plus response multipliers

2. **Hero Evaluator Module** - Added `analytics/balance/hero_evaluator.py`
   - `HeroCardData` dataclass for hero card representation
   - `HeroEvaluator.evaluate_hero()` breakdown:
     - `cost_contribution`
     - `stat_contribution`
     - `ability_value`
     - `total`

3. **Hero Data Extraction** - Generated `data/processed/hero_cards_extracted.json`
   - 70 hero cards extracted from `raw_cards.parquet`
   - 65 hero sets represented (including multi-form heroes)

4. **Validation**
   - Module-level hero evaluator smoke test passed
   - Full suite still green: 94 passed, 1 skipped

**Deferred by choice (Option 2 wrap):**
- Wire `hero_evaluator.py` into `card_evaluator.py` main pipeline
- Add dedicated Phase D regression tests for hero scoring outputs

**Current Phase D status**: Foundation complete and tested; pipeline integration intentionally deferred.

## Improvement Plan Status

Current implementation status:

| Phase | Description | Status |
|-------|-------------|--------|
| 1 | Data Infrastructure (foundational stats pipeline) | Done |
| 10 | Validation Framework (94 tests) | Done |
| 3 | Encounter Parser (encounter card distribution) | Done |
| 2 | ER Baselines Pipeline | Done |
| 7 | card_evaluator.py Centralization | Done |
| 6A | Derivable C2 multipliers | Done |
| 4 | Heal Effectiveness derivation | Done |
| 5 | Tier Thresholds from distribution | Done |
| 6B | Text-parsing C2 values | Done |
| 8 | Attachment/Environment EV | Done |
| 9 | Resource Economy | Done |
| **F** | **Rules Fidelity (Peril/Team-Up keywords)** | **Done** |
| **D** | **Hero Ability Scoring** | **Foundation Done (integration pending)** |
| **E** | **Encounter Card Evaluation** | **Not started** |

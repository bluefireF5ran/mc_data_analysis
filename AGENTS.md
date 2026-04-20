# Agents.md - Marvel Champions Data Analysis Platform

## Quick Start

**Python Environment**: Use `.venv\Scripts\python.exe` (Python 3.14.3), never system Python.

```powershell
.venv\Scripts\Activate.ps1  # Activate venv first
python -m pytest tests/ --tb=short -q  # Run all tests (94 passing, 1 skipped)
```

## Architecture

**Source of Truth**: `src/mcda/` is the active source tree. Top-level bridge packages were removed after validation.

**Package Structure**:
```
src/mcda/
├── analytics/
│   ├── core/
│   │   ├── mechanic_values.py       ← ALL ER constants (DATA/DERIVED/CALIBRATED/STRUCTURAL)
│   │   ├── villain_context.py       ← Villain context + player_count support
│   │   └── universal_context.py    ← Cross-scenario context
│   ├── balance/
│   │   ├── text_parser.py           ← Regex pattern matching (Peril, Team-Up, etc.)
│   │   ├── effect_valuer.py         ← Card text → ER value per effect
│   │   ├── card_evaluator.py        ← Scores ally/event/upgrade/support cards
│   │   ├── hero_ability_parser.py   ← Hero ability text parsing
│   │   └── hero_evaluator.py        ← Hero identity card scoring (Phase D)
│   ├── mathematical/
│   │   └── er_model.py              ← Power-law cost penalties, CardEvaluation dataclass
│   └── patterns/
│       └── output.py                ← EvaluationRunner: all cards × all villain contexts
├── pipeline/                        ← Data ingestion, processing, rules, validation, versioning
├── services/                        ← Business logic
├── config/                          ← Configuration management
└── web/                             ← API endpoints (legacy)
```

**Data Flow**: `mechanic_values.py` → `villain_context.py` (with player_count) → `effect_valuer.py` → `card_evaluator.py` → ER scores

**Full Evaluation**: `EvaluationRunner` in `analytics/patterns/output.py` scores ~1,500 hero cards across 56 villain contexts.

## Key Commands

**Run Tests**:
```powershell
.venv\Scripts\python.exe -m pytest tests/ --tb=short -q
```

**Load/Extract Data**:
```powershell
python -m scripts.maintenance.load_jsons
python -m scripts.maintenance.extract_scenarios
```

**Recalculate Foundational Constants** (run after data changes):
```powershell
python -m scripts.compute.compute_foundational_stats
python -m scripts.compute.compute_er_baselines
python -m scripts.compute.compute_tier_thresholds
python -m scripts.compute.compute_6b_values
```

**Export mechanic_values.json**:
```powershell
python -m scripts.maintenance.export_mechanic_values
```

**Run Diagnostic Analyses**:
```powershell
python -m scripts.diagnostics.analyze_damage_events
python -m scripts.diagnostics.analyze_hp_preservation_events
python -m scripts.diagnostics.analyze_threat_events
python -m scripts.diagnostics.analyze_game_mechanics
```

**Process Rulebooks**:
```powershell
python -m scripts.maintenance.process_rulebook_pdf data/rulebooks/core_rules.pdf --skip-database
```

## Testing

**Test Organization**:
- `tests/unit/` - Unit tests for individual components (11 test files)
- `tests/regression/` - Card score regression tests (fixtures: `regression_fixtures.json`)
- `tests/integration/` - Integration tests

**Test Files**:
```
tests/unit/
  test_mechanic_values_consistency.py  ← 62 tests: constants match pipeline/formulas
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
tests/integration/
  test_metrics.py                      ← Integration smoke test
```

**Testing Rules**:
- Never change constants without adding a validation test
- After modifying constants, run tests, then regenerate fixtures if failed
- Always maintain >=90% test pass rate

**Regenerate regression fixtures**:
```powershell
python -m scripts.diagnostics.gen_regression_fixtures
```

**Multiplayer Context**: `compute_contextual_values(profile, mode, player_count=2)` accepts 1-4 players; 2P is baseline (multiplier = 1.0)

## Mechanic Values Architecture

**Single Source of Truth**: `src/mcda/analytics/core/mechanic_values.py` contains ALL ER constants.

**Value Categories**:
- `DATA`: Computed from card/villain data. Has a pipeline script that can reproduce it.
- `DERIVED`: Calculated from other DATA/DERIVED values via a documented formula.
- `CALIBRATED`: Set by game-design judgment. Cannot be fully derived from data alone.
- `STRUCTURAL`: Game rules (e.g., hand size = 6). Not data-dependent.

**Sign Convention**: Positive ER = beneficial to player, Negative ER = detrimental

**Code Patterns**:
- Private scalars (prefixed `_`) hold intermediate derivations
- Section-level dicts (`VILLAIN_STATS`, `ER_BASELINES`, `GAME_CONSTANTS`, etc.) are the public API
- `TIER_THRESHOLDS` loads from JSON at import time with hardcoded fallback
- All values use 2-player standard mode as default context

## ER Model

**Formula**: `ER = printed_cost + 1`

**Cost Penalties** (`er_model.py`): Power-law penalty by card type:
- `penalty(cost, type) = -A_type × cost^B_type`
- `event`: steepest curve (one-shot, full cost per use)
- `ally`: moderate (stays ~2 turns)
- `upgrade`/`support`: gentle (amortized over many turns)

**Effect Valuation** rules:
1. Effect EV identical to damage/threat/heal baseline → use `ER_BASELINES` value
2. Effect is negative (detrimental) → negate the baseline value
3. Effect has conditional probability → scale by probability fraction

**Context factors** that modify valuations:
- Hero stats (ATK, THW, DEF, HP)
- Player count (1-4P; multipliers in `PLAYER_COUNT_MULTIPLIERS`)
- Game mode (standard/expert)
- Minion count, villain phase

## Data Files

**Key Data**:
- `data/processed/raw_cards.parquet` (4230 cards, 72 columns) - Source card data
- `data/processed/villain_stats_corrected.csv` (56 villains) - Standard mode stats
- `data/processed/er_baselines.json` - ER baseline rates per mechanic
- `data/processed/tier_thresholds.json` - Percentile-based tier breakpoints (S+ through F)
- `data/processed/mechanic_values.json` - Current exported ER constant values
- `data/processed/foundational_stats.json` - Computed encounter rates, stats
- `data/processed/resource_economy.json` - Resource icon distribution analysis
- `data/processed/6b_values.json` - Text-parsing derived C2 values
- `data/processed/attachment_env_ev.json` - Encounter attachment/environment EV

**Computational Pipeline Scripts**:
| Script | Output |
|--------|--------|
| `compute_foundational_stats` | `foundational_stats.json` |
| `compute_er_baselines` | `er_baselines.json` |
| `compute_tier_thresholds` | `tier_thresholds.json` |
| `compute_6b_values` | `6b_values.json` |
| `compute_attachment_env_ev` | `attachment_env_ev.json` |
| `compute_resource_economy` | `resource_economy.json` |
| `compute_villain_stats_comprehensive` | `villain_stats_corrected.csv` |

## Error Recovery

**If tests fail after changing constants**:
1. Update relevant constant in `mechanic_values.py`
2. Run tests: `.venv\Scripts\python.exe -m pytest tests/ --tb=short -q`
3. If regression fixtures fail: `python -m scripts.diagnostics.gen_regression_fixtures`
4. Re-run tests

**If import errors occur**:
1. Verify imports use `mcda.*` not direct paths
2. Delete `__pycache__` folders (Windows: `Get-ChildItem -Recurse -Filter __pycache__ | Remove-Item -Recurse -Force`)

## Common Workflows

**Add new constant**:
1. Choose data category (DATA/DERIVED/CALIBRATED/STRUCTURAL)
2. Add to the appropriate dict in `mechanic_values.py` with category comment
3. Add validation test in `tests/unit/test_mechanic_values_consistency.py`
4. Run full test suite

**Fix pattern detection** (e.g., multi-effect events):
1. Add pattern in `text_parser.py` `_parse_xxx()` method
2. If new effect type, add to `ParsedEffects` dataclass
3. If penalty, add logic in `effect_valuer.py` `value_effects()`
4. Add test covering the new pattern

**Run single test**:
```powershell
.venv\Scripts\python.exe -m pytest tests/unit/test_mechanic_values_consistency.py::test_name -v
```

## Phase Development Process

Recent work follows a systematic improvement loop:
1. Identify problem scope (e.g., "114 event cards have multi-effect gaps")
2. Identify patterns by analyzing exact card texts
3. Implement detection/fix
4. Validate with tests
5. Document in `docs/iteration*.md`

**Current Phase Status**:
| Phase | Description | Status |
|-------|-------------|--------|
| 1-9 | Data Infrastructure through Resource Economy | Done |
| 10 | Validation Framework (94 tests) | Done |
| F | Rules Fidelity (Peril/Team-Up keywords) | Done |
| D | Hero Ability Scoring | Foundation done (pipeline integration pending) |
| E | Encounter Card Evaluation | Not started |
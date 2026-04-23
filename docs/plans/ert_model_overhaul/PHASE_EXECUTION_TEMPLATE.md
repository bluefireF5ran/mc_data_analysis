# ERT Model Overhaul — Phase Execution Template

Use this template when starting each phase in a new Claude/OpenCode session.

---

## How to Start a Phase

Paste the following prompt at the beginning of a new session, replacing `[PHASE_N]` with the phase file name:

---

```
I am working on the Marvel Champions LCG card evaluation research platform (mc_data_analysis).

Project root: F:\Personal_Fran\Juegos\Mesa\Marvel_Champions\mc_research_platform\mc_data_analysis
Python: .venv\Scripts\python.exe
Encoding: always set $env:PYTHONIOENCODING="utf-8" before running python

IMPORTANT CONTEXT FILES:
- CLAUDE.md: Project architecture, ER model, LLM pipeline docs
- AGENTS.md: Marvel Champions rules reference (Golden Rules, keywords, timing)
- docs/plans/ert_model_overhaul/README.md: Master plan index for this project
- docs/plans/ert_model_overhaul/[PHASE_N].md: The specific plan to execute now

Please read docs/plans/ert_model_overhaul/phase_0_ert_foundation.md and implement it.

Current test baseline: 108 passed, 3 skipped.
DO NOT change any test expectations unless the plan explicitly says to regenerate fixtures.

Start by reading the phase plan file, then proceed with implementation.
```

---

## Quick Commands Reference

```powershell
# Always run first in a new terminal
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\Activate.ps1

# Run tests
.venv\Scripts\python.exe -m pytest tests/ --tb=short -q

# Run tests with verbose output for a specific file
.venv\Scripts\python.exe -m pytest tests/unit/test_mechanic_values_consistency.py -v

# Regenerate regression fixtures (ONLY after intentional model changes)
.venv\Scripts\python.exe -m scripts.diagnostics.gen_regression_fixtures

# Check parser coverage
.venv\Scripts\python.exe -m scripts.diagnostics.parser_coverage

# Audit constants
.venv\Scripts\python.exe -m scripts.diagnostics.audit_constants

# Score all cards
.venv\Scripts\python.exe -m scripts.compute.compute_all_card_scores

# Run LLM passes (requires llm_settings.json)
.venv\Scripts\python.exe -m scripts.maintenance.pass_0_preprocessing
```

---

## ERT Quick Reference

| Concept | Value | Source |
|---------|-------|--------|
| 1 ERT | 1 resource unit | STRUCTURAL: definition |
| damage_er | 0.732 ER per 1 damage | DATA: ER_BASELINES |
| threat_er | 0.867 ER per 1 threat | DATA: ER_BASELINES |
| prevent_er | 0.593 ER per 1 prevent | DATA: ER_BASELINES |
| draw_er | 1.277 ER per 1 card draw | DATA: DRAW_VALUE_UI |
| heal_er | 1.100 ER per 1 HP healed | DATA: ER_BASELINES |
| avg villain ATK | 3.070 | DATA: VILLAIN_STATS |
| avg villain SCH | 2.729 | DATA: VILLAIN_STATS |
| avg hero ATK | 1.69 | DATA: AVG_HERO_STATS |
| avg hero THW | 1.53 | DATA: AVG_HERO_STATS |
| avg ally HP | 3.056 | DATA: ALLY_AVG_STATS |
| avg treachery cost | 2.934 ER | DATA: TREACHERY_COSTS |
| avg encounter boost | 1.290 | DATA: GAME_CONSTANTS |

---

## File Locations Quick Reference

| File | Purpose |
|------|---------|
| `src/mcda/analytics/core/mechanic_values.py` | All constants (single source of truth) |
| `src/mcda/analytics/core/villain_context.py` | Per-villain contextual values |
| `src/mcda/analytics/balance/text_parser.py` | Card text → ParsedEffects |
| `src/mcda/analytics/balance/effect_valuer.py` | ParsedEffects → ER values |
| `src/mcda/analytics/balance/card_evaluator.py` | Type-specific evaluation pipelines |
| `src/mcda/analytics/balance/hero_evaluator.py` | Hero identity scoring |
| `src/mcda/analytics/mathematical/er_model.py` | ER model, cost penalties, CardEvaluation |
| `data/processed/raw_cards.parquet` | 4230 cards (MarvelCDB) |
| `data/processed/villain_stats_corrected.csv` | 56 villain stats |
| `data/processed/rules_knowledge_base.json` | Rules KB (345 KB) |
| `tests/regression/regression_fixtures.json` | Regression test expected values |

---

## Provenance Label Reference

When adding constants to `mechanic_values.py`, always add a comment:

```python
"my_constant": 1.23,   # DATA: from compute_X.py script on raw_cards.parquet
"my_constant": 1.23,   # DERIVED: formula = A × B / C (see derivation above)
"my_constant": 1.23,   # CALIBRATED: game-design judgment; reasoning: ...
"my_constant": 6,      # STRUCTURAL: game rule — max hand size
```

## Section Map for `mechanic_values.py`

```
Section A: Foundational Constants (VILLAIN_STATS, ER_BASELINES, etc.)
Section B: Villain Keyword Rates (VILLAIN_KEYWORD_RATES)
Section B2: Minion Spawn Costs (MINION_SPAWN_COSTS)
Section C: Derived Villain-Context Values (functions, AVG_HERO_STATS, etc.)
Section C1: UI/Display Constants (TIER_THRESHOLDS, DRAW_VALUE_UI)
Section C2: Effect Valuation Modifiers (DAMAGE_MODIFIERS, THREAT_MODIFIERS, etc.)
Section D: Basic Power Values
Section E: Status Effect Values
Section F: Card Effect Values
Section G: Keyword Values
Section H: Ally Economy Values
Section I: Resource Economy Values
Section J: Encounter Economy Values
Section K: Form & Turn Economy Values
```

Add new constants to the appropriate section. Do NOT add a new section unless the existing ones are genuinely insufficient.

---

## Phase Auditor

After each implementation session, run the auditor to verify completion before starting the next phase.

See **[PHASE_AUDITOR_PROMPT.md](PHASE_AUDITOR_PROMPT.md)** for the full prompt (currently set to `phase_1.2_resource_calibration`).

Update the phase names in that file after each COMPLETE verdict.

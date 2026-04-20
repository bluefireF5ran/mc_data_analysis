# Repository Restructure Move Map

Date: 2026-04-19  
Scope: Concrete old-path -> new-path mapping for this exact repository, with low-risk migration order.

## Decision Log

- 2026-04-19: Batch C decision applied -> archived all dormant subsystems.
  - `api/` -> `archive/code/api/`
  - `ml/` -> `archive/code/ml/`
  - `monitoring/` -> `archive/code/monitoring/`
  - `research/` -> `archive/code/research/`
- 2026-04-19: Batch D1 started -> introduced `src/mcda` skeleton with compatibility bridges.
  - Added package skeleton for `analytics`, `pipeline`, `services`, `web`, `db`, `config`, `utils`.
  - Added bridge modules so `mcda.analytics.*` and `mcda.pipeline.*` resolve to current code.
  - Updated `app.py` to prefer `mcda.*` imports with fallback to legacy imports.
  - Validation: `mcda` analytics/pipeline import smoke test passed.
  - Note: `mcda.db.connection` import needs SQLAlchemy in interpreter environment.
- 2026-04-19: Batch D2 executed -> moved implementation trees under `src/mcda`.
  - `analytics/` -> `src/mcda/analytics/`
  - `pipeline/` -> `src/mcda/pipeline/`
  - `database/` -> `src/mcda/db/`
  - `config/` -> `src/mcda/config/`
  - `pages/` -> `src/mcda/web/pages/`
  - Recreated root `analytics`, `pipeline`, `database`, `config`, `pages` as thin compatibility packages.
  - Validation: legacy + new imports pass for analytics/pipeline/services.
  - Note: full smoke that imports `config.settings` requires `pydantic` in active interpreter.
- 2026-04-19: Batch E executed -> tests reorganized by type and pytest discovery normalized.
  - `tests/test_mechanic_values_consistency.py` -> `tests/unit/test_mechanic_values_consistency.py`
  - `tests/test_er_model_regression.py` -> `tests/regression/test_er_model_regression.py`
  - `tests/test_metrics.py` -> `tests/integration/test_metrics.py`
  - `tests/regression_fixtures.json` -> `tests/regression/regression_fixtures.json`
  - Added `pytest.ini` and `tests/conftest.py` for root/src import path normalization.
  - Validation: `pytest --collect-only` succeeded with 85 tests collected.
- 2026-04-19: Post-migration runtime validation completed.
  - Fixed src-layout path regressions in `mechanic_values.py`, `config/settings.py`, and `web/pages/1_ER_Model_Stats.py`.
  - Full suite result in working Windows venv: `84 passed, 1 skipped`.
  - Environment note: `.venv` was repaired (Linux-origin origin fixed); `.venv_win` has since been removed.
- 2026-04-19: Final bridge-removal pass completed.
  - Converted active tests, scripts, app entrypoint, and core `src/mcda` modules to `mcda.*` imports.
  - Removed root bridge packages: `analytics/`, `pipeline/`, `database/`, `config/`, `pages/`.
  - Repaired primary `.venv` and validated final state there.
  - Final result: `84 passed, 1 skipped`.

## Safety Strategy (Import-Breakage Avoidance)

1. Move documentation and artifacts first (no runtime impact).
2. Reclassify scripts second, but keep temporary wrapper entrypoints in `scripts/` during transition.
3. Decide keep vs archive for dormant subsystems before moving package paths.
4. Introduce `src/mcda` package with compatibility import bridges.
5. Move tests last and update test discovery config in one pass.

## Batch A - Root Declutter (Execute First)

### Root markdown plan/audit files -> docs/plans

- `ANALYSIS_C2_MAGIC_NUMBERS.md` -> `docs/plans/ANALYSIS_C2_MAGIC_NUMBERS.md`
- `CODEBASE_AUDIT_REPORT.md` -> `docs/plans/CODEBASE_AUDIT_REPORT.md`
- `CORRECTED_SYSTEM_SUMMARY.md` -> `docs/plans/CORRECTED_SYSTEM_SUMMARY.md`
- `IMPROVEMENT_ROADMAP.md` -> `docs/plans/IMPROVEMENT_ROADMAP.md`
- `MECHANIC_VALUES_ANALYSIS.md` -> `docs/plans/MECHANIC_VALUES_ANALYSIS.md`
- `MEMORY_ER_Model_Corrections.md` -> `docs/plans/MEMORY_ER_Model_Corrections.md`
- `NEW_IMPROVEMENT_PLAN.md` -> `docs/plans/NEW_IMPROVEMENT_PLAN.md`
- `QUICK_REFERENCE_ER.md` -> `docs/plans/QUICK_REFERENCE_ER.md`
- `ROADMAP.md` -> `docs/plans/ROADMAP.md`
- `CLAUDE.md` -> `docs/plans/CLAUDE.md` (optional if you want it versioned as historical context only)

### Root loose text/debug outputs -> archive/notes

- `minion_cards.txt` -> `archive/notes/minion_cards.txt`
- `zero_effect_cards.txt` -> `archive/notes/zero_effect_cards.txt`

### Root one-off scripts -> scripts/diagnostics or archive/scripts

- `analyze_card_schema.py` -> `scripts/diagnostics/analyze_card_schema.py`
- `verify_event_cards.py` -> `scripts/diagnostics/verify_event_cards.py`

### Root files to keep

- `README.md`
- `requirements.txt`
- `app.py`
- `alembic.ini`
- `.gitignore`
- top-level directories only (`src`, `scripts`, `tests`, `data`, `docs`, `archive`, `notebooks`)

## Batch B - Script Taxonomy

Create:

- `scripts/compute/`
- `scripts/diagnostics/`
- `scripts/maintenance/`

### Move compute scripts

- `scripts/compute_foundational_stats.py` -> `scripts/compute/compute_foundational_stats.py`
- `scripts/compute_er_baselines.py` -> `scripts/compute/compute_er_baselines.py`
- `scripts/compute_tier_thresholds.py` -> `scripts/compute/compute_tier_thresholds.py`
- `scripts/compute_6b_values.py` -> `scripts/compute/compute_6b_values.py`
- `scripts/compute_attachment_env_ev.py` -> `scripts/compute/compute_attachment_env_ev.py`
- `scripts/compute_resource_economy.py` -> `scripts/compute/compute_resource_economy.py`
- `scripts/compute_villain_stats_comprehensive.py` -> `scripts/compute/compute_villain_stats_comprehensive.py`

### Move diagnostics scripts

- `scripts/diagnose_parser.py` -> `scripts/diagnostics/diagnose_parser.py`
- `scripts/gen_regression_fixtures.py` -> `scripts/diagnostics/gen_regression_fixtures.py`
- `scripts/augment_inspector.py` -> `scripts/diagnostics/augment_inspector.py`
- `scripts/debug_pdf_extraction.py` -> `scripts/diagnostics/debug_pdf_extraction.py`
- `scripts/test_pdf_processor.py` -> `scripts/diagnostics/test_pdf_processor.py`
- `scripts/view_extracted_rules.py` -> `scripts/diagnostics/view_extracted_rules.py`

### Move maintenance/operations scripts

- `scripts/export_mechanic_values.py` -> `scripts/maintenance/export_mechanic_values.py`
- `scripts/categorize_cards.py` -> `scripts/maintenance/categorize_cards.py`
- `scripts/categorize_cards_json.py` -> `scripts/maintenance/categorize_cards_json.py`
- `scripts/extract_scenarios.py` -> `scripts/maintenance/extract_scenarios.py`
- `scripts/load_jsons.py` -> `scripts/maintenance/load_jsons.py`

### Keep in scripts root for now (service entrypoints or shared helpers)

- `scripts/card_tiering_engine.py` (later -> `src/mcda/services/scoring/card_tiering_engine.py`)
- `scripts/helpers.py` (later -> `src/mcda/utils/script_helpers.py`)

### Candidate archive scripts

- `scripts/comprehensive_damage_analysis.py` -> `archive/scripts/comprehensive_damage_analysis.py`
- `scripts/comprehensive_heal_prevention_analysis.py` -> `archive/scripts/comprehensive_heal_prevention_analysis.py`
- `scripts/comprehensive_threat_analysis.py` -> `archive/scripts/comprehensive_threat_analysis.py`
- `scripts/mechanics_analysis.py` -> `archive/scripts/mechanics_analysis.py`
- `scripts/process_rulebook.py` -> keep if rules pipeline is retained, else archive

### Compatibility policy for Batch B

For each moved script, leave a temporary shim at original path that imports and calls the new module `main()`.

Example shim pattern:

```python
from scripts.compute.compute_foundational_stats import main

if __name__ == "__main__":
    raise SystemExit(main())
```

Remove shims after downstream references (docs, CI, user habits) are updated.

## Batch C - Subsystem Isolation (Keep or Archive)

Decision gate folders:

- `api/`
- `ml/`
- `monitoring/`
- `research/`

If dormant, move whole folders to:

- `archive/code/api/`
- `archive/code/ml/`
- `archive/code/monitoring/`
- `archive/code/research/`

If retained, include in package migration under `src/mcda/` and define owners.

Recommendation from current state: archive all four unless an active near-term feature requires them.

## Batch D - Source Packaging to src/mcda

Create package root:

- `src/mcda/__init__.py`

### Domain modules

- `analytics/` -> `src/mcda/analytics/`

### Pipeline modules

- `pipeline/` -> `src/mcda/pipeline/`

### DB modules

- `database/` -> `src/mcda/db/`

### Config modules

- `config/` -> `src/mcda/config/`

### Web modules

- `pages/` -> `src/mcda/web/pages/`

### Service extraction targets

- `scripts/card_tiering_engine.py` -> `src/mcda/services/scoring/card_tiering_engine.py`
- parser diagnostics assembly code -> `src/mcda/services/diagnostics/`
- export orchestration code -> `src/mcda/services/exports/`

### Import compatibility during transition

- Add transitional import bridges in old top-level packages (`analytics`, `pipeline`, etc.) that re-export from `mcda.*`.
- Update `app.py` to import from `mcda` first, then remove bridges after a clean test cycle.

## Batch E - Tests Layout

Create:

- `tests/unit/`
- `tests/regression/`
- `tests/integration/`

Move:

- `tests/test_mechanic_values_consistency.py` -> `tests/unit/test_mechanic_values_consistency.py`
- `tests/test_er_model_regression.py` -> `tests/regression/test_er_model_regression.py`
- `tests/test_metrics.py` -> `tests/integration/test_metrics.py`
- `tests/regression_fixtures.json` -> `tests/regression/regression_fixtures.json`

Then normalize pytest discovery with a `pytest.ini` (or update existing config) to include new testpaths.

## Execution Sequence (Low Risk)

1. Create target directories (`docs/plans`, `archive/notes`, script subfolders).
2. Execute Batch A moves.
3. Execute Batch B moves with temporary shims.
4. Run tests and script smoke checks.
5. Execute Batch C keep/archive decision.
6. Execute Batch D packaging with compatibility bridges.
7. Run full tests and parser diagnostics.
8. Execute Batch E test layout changes.
9. Remove compatibility shims/bridges after stable green runs.

## Validation Checklist Per Batch

- `python -m pytest tests/ --tb=short -q`
- Core script smoke checks:
  - `python -m scripts.compute.compute_foundational_stats`
  - `python -m scripts.compute.compute_er_baselines`
  - `python -m scripts.diagnostics.gen_regression_fixtures`
- Streamlit launch sanity:
  - `streamlit run app.py`

## Final Acceptance

- Root contains only intentional runtime/metadata files and top-level directories.
- Script categories are discoverable by purpose.
- Package boundaries are explicit (`analytics`, `services`, `pipeline`, `web`, `db`, `config`).
- Test suite pass rate is same or better than baseline.
- No ER scoring regression outside deliberate calibration changes.

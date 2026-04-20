# Old To New Mapping (Incremental)

Date: 2026-04-19
Status: src migration complete and root bridge packages removed

## Active Mapping

- `analytics/*` -> `src/mcda/analytics/*` (moved)
- `pipeline/*` -> `src/mcda/pipeline/*` (moved)
- `database/*` -> `src/mcda/db/*` (moved)
- `config/*` -> `src/mcda/config/*` (moved)
- `pages/*` -> `src/mcda/web/pages/*` (moved)
- `scripts/card_tiering_engine.py` -> `src/mcda/services/scoring/card_tiering_engine.py` (moved, legacy wrapper kept)
- `scripts/helpers.py` -> `src/mcda/utils/script_helpers.py` (moved, legacy wrapper kept)

## Migration Policy

1. Bridge first, then move implementation files.
2. Keep legacy script entrypoints only where wrappers still provide value.
3. Prefer `mcda.*` imports everywhere in active code.

## Validation Snapshot

- Passed: `mcda` analytics/pipeline import smoke test.
- Passed: full test suite after bridge removal (`84 passed, 1 skipped`) in `.venv`.
- Root bridge packages (`analytics`, `pipeline`, `database`, `config`, `pages`) were removed.

## Next D3 Targets

1. Reduce remaining legacy script wrappers when no longer needed.
2. Add packaging/runtime config so `src` layout is default in local and CI runs.
3. Continue normal feature work on `mcda.*` imports only.

# Marvel Champions DB (MCDB)

Repositorio para construir una plataforma analitica y reproducible para
*Marvel Champions: The Card Game*, centrada en evaluacion de cartas mediante
un modelo de Effective Resources (ER).

> Axioma principal: `ER = printed_cost + 1`

---

## Estado actual

- Arquitectura migrada a `src/mcda/` y los puentes top-level temporales ya fueron retirados.
- Suite de tests verificada despues del refactor: `84 passed, 1 skipped`.
- Scripts reorganizados por tipo: `scripts/compute`, `scripts/diagnostics`, `scripts/maintenance`.

## Estructura principal

```text
mc_data_analysis/
	src/mcda/
		analytics/
		pipeline/
		services/
		web/
		db/
		config/
		utils/
	scripts/
		compute/
		diagnostics/
		maintenance/
	tests/
		unit/
		regression/
		integration/
	data/
	docs/
	archive/
```

## Setup rapido

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Comandos principales

Ejecutar tests:

```powershell
.\.venv\Scripts\python.exe -m pytest tests --tb=short -q
```

Generar datos base:

```powershell
python -m scripts.maintenance.load_jsons
python -m scripts.maintenance.extract_scenarios
```

Recalcular valores derivados:

```powershell
python -m scripts.compute.compute_foundational_stats
python -m scripts.compute.compute_er_baselines
python -m scripts.compute.compute_tier_thresholds
```

Generar fixtures de regresion:

```powershell
python -m scripts.diagnostics.gen_regression_fixtures
```

Analisis diagnosticos utiles:

```powershell
python -m scripts.diagnostics.analyze_damage_events
python -m scripts.diagnostics.analyze_hp_preservation_events
python -m scripts.diagnostics.analyze_threat_events
python -m scripts.diagnostics.analyze_game_mechanics
```

Procesar rulebooks:

```powershell
python -m scripts.maintenance.process_rulebook_pdf data/rulebooks/core_rules.pdf --skip-database
```

## Notas de migracion

- El codigo fuente activo vive en `src/mcda/`.
- Los imports activos deben usar `mcda.*`.
- Los entrypoints historicos en `scripts/*.py` siguen funcionando como wrappers mientras se estabiliza la migracion.

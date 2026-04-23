# Phase 0 — ERT Foundation: Eliminate Magic Numbers & Anchor the Model

## Context

The current model has accumulated magic numbers across multiple development iterations. Constants in `mechanic_values.py` Sections C2–K are a mix of DATA, DERIVED, and CALIBRATED values, but many lack provenance labels or correct derivations. The `effect_valuer.py` file still contains inline literals. Before any card type can be correctly modeled, the foundation must be clean and self-consistent.

This phase does NOT change any scores — it reorganizes and documents existing values, adds the missing derivations, and creates the audit infrastructure.

---

## Problem Statement

1. **Magic numbers scattered across files**: `effect_valuer.py` still uses inline `0.8`, `1.5`, `2.0` that should be constants from `mechanic_values.py`.
2. **Provenance gaps**: Many constants in Sections C2–K of `mechanic_values.py` are labeled CALIBRATED but have no derivation note explaining what data they came from or what formula was used.
3. **ERT definition is implicit**: There is no canonical place that defines "1 ERT = 1 resource unit of value". The model uses "ER" interchangeably with "ERT".
4. **No coverage audit**: There is no tool that tells you what percentage of card text patterns are handled by the parser vs. silently ignored.
5. **`RULES_FIDELITY_PENALTIES` is imported but never populated** (causes import errors in some paths).

---

## Acceptance Criteria

- [ ] All constants in `mechanic_values.py` have a provenance label (DATA / DERIVED / CALIBRATED / STRUCTURAL) and a one-line derivation comment.
- [ ] No inline magic numbers in `effect_valuer.py` — every numeric literal maps to a named constant in `mechanic_values.py`.
- [ ] A `scripts/diagnostics/audit_constants.py` script exists that outputs a table of all constants, their provenance, and any that are still undocumented.
- [ ] `RULES_FIDELITY_PENALTIES` is either properly populated or removed and its import cleaned up everywhere.
- [ ] A `scripts/diagnostics/parser_coverage.py` script exists that runs the parser over all 4230 cards and reports: % with zero parsed effects, % with only structural_utility fallback, top-10 unhandled text patterns.
- [ ] Tests: 108 passed, 3 skipped (no regression). All existing regression fixtures pass unchanged.

---

## Step-by-Step Implementation Plan

### Step 0.1 — Audit existing constants

Run:
```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -c "
import ast, pathlib
src = pathlib.Path('src/mcda/analytics/core/mechanic_values.py').read_text(encoding='utf-8')
# Print all numeric literals that appear outside of comments and strings
# This is a rough proxy for magic numbers
import re
lines = src.split('\n')
for i, line in enumerate(lines, 1):
    stripped = line.strip()
    if stripped.startswith('#') or not stripped:
        continue
    # Find float/int literals NOT inside strings
    nums = re.findall(r'(?<![a-zA-Z_\'\"])(\b\d+\.?\d*\b)(?![a-zA-Z_\'\"])', stripped)
    if nums:
        print(f'L{i}: {nums[:5]}  | {stripped[:80]}')
" 2>&1 | Select-Object -First 60
```

This tells you what to document.

### Step 0.2 — Create `RULES_FIDELITY_PENALTIES` or remove it

**Option A (recommended)**: populate it with rules-grounded values.

In `mechanic_values.py`, add to Section C2:
```python
# Rules-fidelity penalties: applied when a card's text effect cannot be
# fully modeled. The penalty is a fraction of the unmodeled ER value.
# CALIBRATED: conservative — we undervalue unknown effects rather than overvalue.
RULES_FIDELITY_PENALTIES = {
    "unknown_effect": -0.1,          # Applied per unrecognized effect token
    "partial_parse": -0.05,          # Applied when text is partially parsed
    "complex_conditional": -0.1,     # Applied for multi-clause conditionals
}
```

Then ensure all `from mcda.analytics.core.mechanic_values import RULES_FIDELITY_PENALTIES` imports succeed.

**Option B**: remove the import from `effect_valuer.py` and delete the constant.

### Step 0.3 — Move ALL inline numbers from `effect_valuer.py` to `mechanic_values.py`

Scan `effect_valuer.py` for every numeric literal that is not `0`, `1`, `0.0`, `1.0`, `-1`. For each one:

1. Find the closest existing constant in `mechanic_values.py` (likely Section C2).
2. If it exists: replace the inline literal with the import.
3. If it doesn't exist: add it to `mechanic_values.py` with provenance label.

Key literals to hunt for (non-exhaustive):
- `0.5` (appears in many places — is it always `HEAL_MODIFIERS["self"]`? Or `TEMPO_TAX["upgrade"]`?)
- `0.8` in stun/confuse (should be `STATUS_EFFECT_MULTIPLIERS["stun_base"]`)
- `1.2` in recursion (should be `RECURSION_VALUES["generic"]`)
- `2.0` in ally limit (should be `NICHE_EFFECT_VALUES["ally_limit_increase_per_slot"]`)

**Do NOT change values**. Only reorganize into named constants.

### Step 0.4 — Add provenance labels to undocumented constants

For every constant in Sections C2–K that has no provenance comment, add one:

Template:
```python
"some_value": 0.42,   # CALIBRATED: brief justification or reference
```

Use these provenance labels:
- `DATA`: value comes from running a compute script on raw_cards.parquet or villain_stats_corrected.csv
- `DERIVED`: value is computed from other DATA/DERIVED constants via a formula (include the formula)
- `CALIBRATED`: set by game-design judgment; cannot be fully derived from data. Include a brief reasoning.
- `STRUCTURAL`: game rule constant (hand size = 6, max restricted = 2, etc.)

### Step 0.5 — Create `scripts/diagnostics/audit_constants.py`

```python
"""
audit_constants.py - Audit all constants in mechanic_values.py for provenance.

Outputs a CSV with columns:
  constant_name, section, provenance, has_derivation_comment, value

Usage:
    python -m scripts.diagnostics.audit_constants
"""
import re
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "src/mcda/analytics/core/mechanic_values.py"

def main():
    text = SRC.read_text(encoding="utf-8")
    lines = text.split("\n")
    # Walk lines, tracking current section header (# ====...SECTION X...)
    # For each variable assignment, check if the preceding comment contains
    # DATA / DERIVED / CALIBRATED / STRUCTURAL
    results = []
    section = "UNKNOWN"
    for i, line in enumerate(lines):
        sec_match = re.match(r"#\s*=+\s*SECTION\s+(\w+[\w:]*)\s*=+", line)
        if sec_match:
            section = sec_match.group(1)
        # Simple assignment: VAR_NAME = value (top-level, no indent)
        assign = re.match(r'^([A-Z_][A-Z0-9_]*)\s*=\s*', line)
        if assign:
            name = assign.group(1)
            # Look at preceding 3 lines for provenance
            context = "\n".join(lines[max(0, i-3):i+1])
            has_prov = any(p in context for p in ["DATA", "DERIVED", "CALIBRATED", "STRUCTURAL"])
            results.append({
                "constant": name,
                "section": section,
                "has_provenance": has_prov,
                "line": i + 1,
            })
    
    missing = [r for r in results if not r["has_provenance"]]
    print(f"Total top-level constants: {len(results)}")
    print(f"Missing provenance: {len(missing)}")
    if missing:
        print("\nConstants needing provenance labels:")
        for r in missing:
            print(f"  L{r['line']}: {r['constant']} (section {r['section']})")

if __name__ == "__main__":
    main()
```

### Step 0.6 — Create `scripts/diagnostics/parser_coverage.py`

```python
"""
parser_coverage.py - Measure what fraction of card text the parser handles.

Usage:
    python -m scripts.diagnostics.parser_coverage

Output:
  - % of cards with zero parsed effects (complete parser misses)
  - % of cards using structural_utility fallback only
  - Top 20 unhandled text fragments (regex to detect them)
  - Per card-type breakdown
"""
import pandas as pd
from mcda.analytics.balance.text_parser import CardTextParser
from mcda.analytics.core.mechanic_values import ER_BASELINES

ROOT_DATA = "data/processed/raw_cards.parquet"

def has_any_effect(parsed) -> bool:
    """Return True if the parser found at least one meaningful effect."""
    return any([
        parsed.damage_amounts,
        parsed.threat_amounts,
        parsed.heal_amounts,
        parsed.draw_count > 0,
        parsed.stun_count > 0,
        parsed.confuse_count > 0,
        parsed.tough_count > 0,
        parsed.prevent_count > 0,
        parsed.search_type,
        parsed.ready_target,
        parsed.recursion_type,
        parsed.cost_reduction > 0,
        parsed.free_ally_from_discard,
        parsed.cancel_treachery,
        parsed.cancel_attack,
        parsed.defeat_minion > 0,
        parsed.remove_attachment > 0,
    ])

def main():
    df = pd.read_parquet(ROOT_DATA)
    # Focus on player cards that should have effects
    player_types = {"event", "upgrade", "support", "ally", "player_side_scheme", "resource"}
    df = df[df["type_code"].isin(player_types) & df["text"].notna()]
    
    parser = CardTextParser()
    results = []
    for _, row in df.iterrows():
        text = str(row.get("text", "") or "")
        if not text.strip():
            continue
        parsed = parser.parse(text)
        results.append({
            "code": row["code"],
            "name": row["name"],
            "type": row["type_code"],
            "has_effect": has_any_effect(parsed),
            "text_length": len(text),
            "text": text[:200],
        })
    
    total = len(results)
    no_effect = sum(1 for r in results if not r["has_effect"])
    print(f"Cards analyzed: {total}")
    print(f"Zero parsed effects: {no_effect} ({no_effect/total*100:.1f}%)")
    print()
    
    # Per type
    import collections
    by_type = collections.defaultdict(lambda: {"total": 0, "no_effect": 0})
    for r in results:
        by_type[r["type"]]["total"] += 1
        if not r["has_effect"]:
            by_type[r["type"]]["no_effect"] += 1
    
    print("Per-type coverage:")
    for t, v in sorted(by_type.items()):
        pct = v["no_effect"] / v["total"] * 100 if v["total"] > 0 else 0
        print(f"  {t:25s}: {v['no_effect']:3d}/{v['total']:3d} ({pct:.0f}%) zero-effect")
    
    # Show some zero-effect cards
    print("\nSample unhandled cards:")
    for r in [x for x in results if not x["has_effect"]][:15]:
        print(f"  [{r['type']:20s}] {r['name']:30s}: {r['text'][:100]}")

if __name__ == "__main__":
    main()
```

### Step 0.7 — Run and document baseline coverage

```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -m scripts.diagnostics.audit_constants > docs/plans/ert_model_overhaul/baseline_audit.txt
.venv\Scripts\python.exe -m scripts.diagnostics.parser_coverage > docs/plans/ert_model_overhaul/baseline_coverage.txt
```

Save these files — they are the before-state for all future phases.

### Step 0.8 — Run full test suite to confirm no regression

```powershell
$env:PYTHONIOENCODING="utf-8"
.venv\Scripts\python.exe -m pytest tests/ --tb=short -q
```

Expected: **108 passed, 3 skipped**. If any test fails, fix before proceeding to Phase 1.

---

## Known Risks

- `RULES_FIDELITY_PENALTIES` might be imported in more places than just `effect_valuer.py`. Run:
  ```powershell
  grep -r "RULES_FIDELITY_PENALTIES" src/ tests/
  ```
  before removing it.
- Moving inline numbers to constants changes nothing functionally, but a typo could silently alter scores. Regenerate regression fixtures after this phase:
  ```powershell
  .venv\Scripts\python.exe -m scripts.diagnostics.gen_regression_fixtures
  ```
  Then diff to confirm they are identical.

# Prompt: Implement LLM-Driven Rules Extraction Pipeline (Passes 1-9) + Semantic Tests

## Context

You are working on a Marvel Champions LCG rules extraction pipeline.
- **Project root**: `F:\Personal_Fran\Juegos\Mesa\Marvel_Champions\mc_research_platform\mc_data_analysis`
- **Python**: `.venv\Scripts\python.exe` (Python 3.14.3, Windows)
- **Spec document**: `docs/plans/RULES_EXTRACTION_PROMPT_PLAN.md` (v2) — this is the authoritative reference. Read it in full before coding.
- **Existing tests**: 94 passing + 1 skipped in `tests/`. Do NOT break them.

### What already works

1. **Pass 0** (`scripts/maintenance/pass_0_preprocessing.py`) — reads `data/processed/rules_glossary_v17.json` (260 terms, dict format) and outputs `data/processed/rules_clean.json` as a JSON array with `{id, term, section, raw_text, see_also}` per entry. IDs are `UPPER_SNAKE_CASE` (e.g., `ATTACK_ENEMY_ACTIVATION`, `TEAMUP`, `SETUP_KEYWORD`). This is done and correct. **Do not modify it.**

2. **Pass 10** (`scripts/maintenance/pass_10_synthesis.py`) — merges all pass outputs into `rules_knowledge_base.json`. Structurally correct but needs post-work validation additions (see Task 3).

3. **Pass scripts 1-9** (`scripts/maintenance/pass_{1..9}_*.py`) — exist but are broken Python-parsing stubs. Each one looks for hard-coded term IDs that don't match Pass 0's output and produces empty JSON. **These must be rewritten.**

4. **Pipeline runner** (`scripts/maintenance/run_rules_pipeline.py`) — dispatches to pass scripts. Keep its interface.

5. **Config** (`config/rules_pipeline.json`) — pass metadata. Keep it.

---

## Task 1: Create the LLM Pass Executor

Create `scripts/maintenance/run_llm_pass.py` — a shared module that all passes 1-9 use to call an LLM and parse the JSON response.

### Requirements

```python
# scripts/maintenance/run_llm_pass.py

import json, os, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RULES_CLEAN = ROOT / "data" / "processed" / "rules_clean.json"

def load_glossary() -> dict[str, dict]:
    """Load rules_clean.json into a dict keyed by ID."""
    entries = json.loads(RULES_CLEAN.read_text(encoding="utf-8"))
    return {e["id"]: e for e in entries}

def build_context(term_ids: list[str]) -> str:
    """Format selected glossary entries as rules context."""
    glossary = load_glossary()
    lines = []
    missing = []
    for tid in term_ids:
        entry = glossary.get(tid)
        if entry is None:
            missing.append(tid)
            continue
        lines.append(f"### {entry['term']}\n{entry['raw_text']}\n")
    if missing:
        print(f"WARNING: Term IDs not found in rules_clean.json: {missing}")
    return "\n".join(lines)

def call_llm(system_prompt: str, user_message: str) -> str:
    """Call LLM API. Supports Anthropic (preferred) or OpenAI fallback."""
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if api_key:
        return _call_anthropic(system_prompt, user_message, api_key)

    api_key = os.environ.get("OPENAI_API_KEY")
    if api_key:
        return _call_openai(system_prompt, user_message, api_key)

    raise RuntimeError(
        "No LLM API key found. Set ANTHROPIC_API_KEY or OPENAI_API_KEY.\n"
        "To do a dry run (print prompts only), use --dry-run flag."
    )

def _call_anthropic(system_prompt, user_message, api_key):
    import anthropic
    client = anthropic.Anthropic(api_key=api_key)
    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=8192,
        system=system_prompt,
        messages=[{"role": "user", "content": user_message}]
    )
    return response.content[0].text

def _call_openai(system_prompt, user_message, api_key):
    import openai
    client = openai.OpenAI(api_key=api_key)
    response = client.chat.completions.create(
        model="gpt-4o",
        max_tokens=8192,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message}
        ]
    )
    return response.choices[0].message.content

def extract_json(text: str) -> dict | list:
    """Parse JSON from LLM response, stripping code fences if present."""
    text = text.strip()
    if text.startswith("```"):
        # Remove first and last lines (```json and ```)
        lines = text.split("\n")
        text = "\n".join(lines[1:-1])
    return json.loads(text)

def run_pass(pass_num: int, system_prompt: str, term_ids: list[str],
             output_filename: str, dry_run: bool = False) -> dict | list:
    """
    Execute one LLM extraction pass.

    1. Load the requested term IDs from rules_clean.json
    2. Build the user message with those term texts
    3. Call the LLM with the system prompt from the plan
    4. Parse and save JSON output

    If dry_run=True, prints the prompt to stdout instead of calling the API.
    """
    context = build_context(term_ids)
    user_message = (
        "Use ONLY the following rules entries to produce the requested JSON output.\n"
        "Do NOT invent rules. Every field must trace to the provided text.\n"
        "Output valid JSON only — no prose before or after the JSON block.\n\n"
        f"{context}"
    )

    output_path = ROOT / "data" / "processed" / output_filename

    if dry_run:
        print(f"=== PASS {pass_num} — DRY RUN ===")
        print(f"System prompt length: {len(system_prompt)} chars")
        print(f"User message length: {len(user_message)} chars")
        print(f"Term IDs: {term_ids}")
        print(f"Would write to: {output_path}")
        return {}

    raw_response = call_llm(system_prompt, user_message)
    result = extract_json(raw_response)

    output_path.write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"Pass {pass_num} → {output_path} ({len(json.dumps(result))} bytes)")
    return result
```

Add a CLI:
```
if __name__ == "__main__":
    # Accept --pass N and --dry-run flags
    # Load system prompt and term IDs from the pass-specific script
```

---

## Task 2: Rewrite Pass Scripts 1-9

Rewrite each of `pass_1_round_flow.py` through `pass_9_interactions.py`.

Each script must:
1. Import `run_pass` from `run_llm_pass.py`
2. Define `SYSTEM_PROMPT` — copy the exact system prompt text from the corresponding section of `docs/plans/RULES_EXTRACTION_PROMPT_PLAN.md`
3. Define `TERM_IDS` — the exact list from the "Term ID List per Pass" section of the plan
4. Define a `run()` function that calls `run_pass(N, SYSTEM_PROMPT, TERM_IDS, output_filename)`
5. Have a `__main__` block that calls `run()` with optional `--dry-run`
6. **Must NOT contain any hardcoded rules content, interaction rulings, or keyword definitions** — all content comes from the LLM reading the actual rules text

### Template for each pass script:
```python
#!/usr/bin/env python3
"""Pass N: <Name> — LLM-driven extraction."""
import sys
from scripts.maintenance.run_llm_pass import run_pass

SYSTEM_PROMPT = """<copy from RULES_EXTRACTION_PROMPT_PLAN.md Pass N>"""

TERM_IDS = [<copy from plan's "Term ID List per Pass" section>]

OUTPUT_FILE = "rules_<name>.json"

def run(dry_run: bool = False):
    return run_pass(N, SYSTEM_PROMPT, TERM_IDS, OUTPUT_FILE, dry_run=dry_run)

if __name__ == "__main__":
    run(dry_run="--dry-run" in sys.argv)
```

### Special case: Pass 9 (Interactions)
Pass 9 uses ALL 260 glossary entries (not a subset). Load them as:
```python
from scripts.maintenance.run_llm_pass import load_glossary
TERM_IDS = list(load_glossary().keys())
```
This will produce a large context (~100K tokens). The system prompt for Pass 9 specifies minimum coverage categories — the LLM must produce at least 15 interaction entries.

**CRITICAL**: Delete all hardcoded interaction rulings from the current `pass_9_interactions.py`. The previous implementation had factually wrong rulings (Peril solo behavior, Piercing+Tough, ally defense). All rulings must come from the LLM reading the actual rules text.

---

## Task 3: Rewrite Semantic Pipeline Tests

Replace `scripts/maintenance/test_rules_pipeline.py` with real content validation.

### Test Requirements

```python
# test_rules_pipeline.py — content validation, not just file existence

import json, pytest
from pathlib import Path

DATA = Path("data/processed")

class TestPass0:
    def test_entry_count(self):
        """Pass 0 must produce at least 200 glossary entries."""
        data = json.loads((DATA / "rules_clean.json").read_text(encoding="utf-8"))
        assert len(data) >= 200

    def test_critical_ids_present(self):
        """All critical IDs needed by downstream passes must exist."""
        data = json.loads((DATA / "rules_clean.json").read_text(encoding="utf-8"))
        ids = {e["id"] for e in data}
        required = {
            "ROUND_OVERVIEW", "PLAYER_TURN", "VILLAIN_PHASE",
            "ATTACK_ENEMY_ACTIVATION", "SCHEME_ENEMY_ACTIVATION",
            "KEYWORDS", "ABILITY", "STATUS_CARDS", "WINNING_THE_GAME",
            "PERIL", "TOUGH", "TOUGHNESS", "PIERCING", "TEAMUP",
            "STALWART", "LABELED_ABILITY", "TIMING", "THE_GOLDEN_RULES",
        }
        missing = required - ids
        assert not missing, f"Missing critical IDs: {missing}"

    def test_entry_schema(self):
        """Every entry must have id, term, raw_text, see_also."""
        data = json.loads((DATA / "rules_clean.json").read_text(encoding="utf-8"))
        for entry in data:
            assert "id" in entry and "term" in entry and "raw_text" in entry

class TestPass1:
    def test_has_phases(self):
        """Round flow must contain at least 3 phases."""
        data = json.loads((DATA / "rules_round_flow.json").read_text(encoding="utf-8"))
        phases = data.get("phases", [])
        assert len(phases) >= 3, f"Expected >=3 phases, got {len(phases)}"

    def test_phase_has_steps(self):
        """Each phase must have ordered steps."""
        data = json.loads((DATA / "rules_round_flow.json").read_text(encoding="utf-8"))
        for phase in data.get("phases", []):
            assert "steps" in phase and len(phase["steps"]) > 0
            assert "phase_id" in phase and "display_name" in phase

class TestPass5:
    def test_keyword_count(self):
        """Must extract at least 20 keywords."""
        data = json.loads((DATA / "rules_keywords.json").read_text(encoding="utf-8"))
        assert len(data) >= 20

    def test_keyword_schema(self):
        """Each keyword has required fields."""
        data = json.loads((DATA / "rules_keywords.json").read_text(encoding="utf-8"))
        for kw in data:
            assert "keyword_id" in kw
            assert "effect" in kw and len(kw["effect"]) > 10  # Not empty
            assert "keyword_type" in kw
            assert kw["keyword_type"] != "static" or kw["keyword_id"] in {"permanent", "restricted"}
            # Most keywords should have a real type, not default "static"

    def test_peril_has_context_modifiers(self):
        """Peril must have solo vs multiplayer context modifiers."""
        data = json.loads((DATA / "rules_keywords.json").read_text(encoding="utf-8"))
        peril = [k for k in data if k.get("keyword_id") == "peril"]
        assert len(peril) == 1
        assert len(peril[0].get("context_modifiers", [])) > 0

class TestPass6:
    def test_timing_priority_has_8_levels(self):
        """Timing priority must have exactly 8 levels."""
        data = json.loads((DATA / "rules_ability_timing.json").read_text(encoding="utf-8"))
        priority = data.get("timing_priority_order", [])
        assert len(priority) == 8, f"Expected 8 priority levels, got {len(priority)}"

    def test_ability_types_present(self):
        """Must have at least 4 ability types."""
        data = json.loads((DATA / "rules_ability_timing.json").read_text(encoding="utf-8"))
        assert len(data.get("ability_types", [])) >= 4

class TestPass9:
    def test_interaction_count(self):
        """Must have at least 15 interaction entries."""
        data = json.loads((DATA / "rules_interactions.json").read_text(encoding="utf-8"))
        assert len(data) >= 15

    def test_no_wrong_peril_ruling(self):
        """Peril solo ruling must NOT say it blocks all plays in solo."""
        data = json.loads((DATA / "rules_interactions.json").read_text(encoding="utf-8"))
        for item in data:
            if "peril" in item.get("interaction_id", "").lower():
                ruling = item.get("ruling", "").lower()
                assert "blocks all" not in ruling or "solo" not in ruling, \
                    "Wrong ruling: Peril has no effect in solo (no other players exist)"

    def test_interactions_have_source_terms(self):
        """Every interaction must reference source terms."""
        data = json.loads((DATA / "rules_interactions.json").read_text(encoding="utf-8"))
        for item in data:
            assert len(item.get("source_terms", [])) > 0

class TestPass10:
    def test_kb_has_all_sections(self):
        """Knowledge base must contain all 10 sections."""
        kb = json.loads((DATA / "rules_knowledge_base.json").read_text(encoding="utf-8"))
        required = {"glossary", "round_flow", "player_actions", "villain_phase",
                     "card_types", "keywords", "ability_timing", "status_tokens",
                     "win_loss", "interactions", "indices"}
        missing = required - set(kb.keys())
        assert not missing, f"Missing KB sections: {missing}"

    def test_kb_indices_populated(self):
        """Indices must have entries."""
        kb = json.loads((DATA / "rules_knowledge_base.json").read_text(encoding="utf-8"))
        indices = kb.get("indices", {})
        assert len(indices.get("by_term", {})) >= 200
        assert len(indices.get("by_keyword", {})) >= 20

    def test_referential_integrity(self):
        """Every source_term in interactions must exist in glossary."""
        kb = json.loads((DATA / "rules_knowledge_base.json").read_text(encoding="utf-8"))
        glossary_ids = {e["id"] for e in kb.get("glossary", [])}
        for interaction in kb.get("interactions", []):
            for st in interaction.get("source_terms", []):
                assert st in glossary_ids, \
                    f"Interaction '{interaction['interaction_id']}' references '{st}' not in glossary"
```

Place this in `scripts/maintenance/test_rules_pipeline.py`, replacing the old file entirely.

Also add a **pytest-compatible version** at `tests/integration/test_rules_kb.py` so it runs with the main test suite (use `@pytest.mark.skipif` to skip if output files don't exist yet — don't break the 94-passing suite).

---

## Task 4: Update Pass 10 Synthesis Validation

In `scripts/maintenance/pass_10_synthesis.py`, add these validation checks before writing the final KB:

1. Every `source_term` value in passes 1-9 must exist as an `id` in Pass 0 output
2. `timing_priority_order` in Pass 6 output must have exactly 8 levels
3. Every `keyword_id` in Pass 5 must have a corresponding entry in the glossary
4. Report failures in a `validation_errors` array at the top level of the KB

---

## Task 5: Update config and pipeline runner

1. Update `config/rules_pipeline.json` pass 0 input to `data/processed/rules_glossary_v17.json`
2. Update `scripts/maintenance/run_rules_pipeline.py` to:
   - Run Pass 0 directly (Python, no LLM)
   - Run Passes 1-9 via the LLM executor (with `--dry-run` support)
   - Run Pass 10 directly (Python synthesis)
   - Accept `--dry-run` flag to preview all prompts without calling the API

---

## Constraints

1. **Do NOT modify** `pass_0_preprocessing.py` — it is correct and tested.
2. **Do NOT break** the existing 94 tests in `tests/`. Run them after every change.
3. **No hardcoded rules content** in any pass script. All extraction is done by the LLM.
4. **UTF-8 everywhere** — all file reads/writes must specify `encoding="utf-8"`.
5. **Windows PowerShell** — use `.venv\Scripts\python.exe`, semicolons not `&&`.
6. All pass scripts must work with `--dry-run` (no API key needed) for testing the infrastructure.
7. Read `docs/plans/RULES_EXTRACTION_PROMPT_PLAN.md` in full before starting. It contains the exact system prompts, term ID lists, and output schemas for every pass.

## Verification

After implementation, run:
```powershell
# 1. Existing tests still pass
.venv\Scripts\python.exe -m pytest tests/ --tb=short -q

# 2. Pass 0 produces 260 entries
.venv\Scripts\python.exe scripts/maintenance/pass_0_preprocessing.py

# 3. Dry run all passes (no API key needed)
.venv\Scripts\python.exe scripts/maintenance/run_rules_pipeline.py --dry-run

# 4. Infrastructure tests pass (test file schema, not content — content requires LLM run)
.venv\Scripts\python.exe -m pytest scripts/maintenance/test_rules_pipeline.py -k "TestPass0" -v
```

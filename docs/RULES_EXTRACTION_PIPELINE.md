# Marvel Champions Rules Extraction Pipeline

A comprehensive 10-pass pipeline for extracting Marvel Champions LCG rules from the official Rules Reference v1.7 into a structured knowledge base for LLM agents.

## Overview

This pipeline extracts game rules into a machine-readable format that can be loaded by AI agents to reason about:
- Legal actions and costs
- Timing windows and priority order
- Card interactions and edge cases
- Win/loss conditions
- Phase and turn structure

## Pipeline Structure

```
Pass 0: Preprocessing & Deduplication
    ↓
Pass 1: Game Structure & Round Flow
    ↓
Pass 2: Player Turn Actions
    ↓
Pass 3: Villain Phase & Enemy Activations
    ↓
Pass 4: Card Types Catalogue (15 types)
    ↓
Pass 5: Keywords Reference (28 keywords)
    ↓
Pass 6: Ability Types & Timing (8 priority levels)
    ↓
Pass 7: Status Cards & Tokens (3 status + 4 tokens)
    ↓
Pass 8: Win / Loss Conditions
    ↓
Pass 9: Rules Interactions & Edge Cases (30+ entries)
    ↓
Pass 10: Knowledge Base Synthesis
```

## Installation

No external dependencies required. Uses only Python standard library.

```bash
# Activate virtual environment
.venv\Scripts\Activate.ps1

# Verify Python version
python --version  # Should be 3.14.3
```

## Usage

### Run Full Pipeline

```bash
# Run all 10 passes
python -m scripts.maintenance.run_rules_pipeline

# Run with verbose output
python -m scripts.maintenance.run_rules_pipeline --verbose

# Run with validation
python -m scripts.maintenance.run_rules_pipeline --validate
```

### Run Individual Pass

```bash
# Run a specific pass
python -m scripts.maintenance.run_rules_pass --pass 0

# Run with verbose output
python -m scripts.maintenance.run_rules_pass --pass 5 --verbose
```

### Run Validation

```bash
# Validate the final knowledge base
python -m scripts.diagnostics.validate_knowledge_base
```

### Run Quick Test

```bash
# Quick smoke test of all passes
python -m scripts.maintenance.test_rules_pipeline
```

## Output

### Final Knowledge Base

The pipeline produces `data/processed/rules_knowledge_base.json` with:

```json
{
  "version": "1.7",
  "produced": "2026-04-20T12:00:00",
  "indices": {
    "by_term": {},
    "by_phase": {},
    "by_keyword": {},
    "by_category": {},
    "by_action": {},
    "by_status": {}
  },
  "round_flow": {},
  "player_actions": [],
  "villain_phase": {},
  "card_types": [],
  "keywords": [],
  "ability_timing": {},
  "status_tokens": {},
  "win_loss": {},
  "interactions": [],
  "glossary": []
}
```

### Individual Pass Outputs

Each pass produces its own JSON file in `data/processed/`:

- `rules_clean.json` - Cleaned glossary entries
- `rules_round_flow.json` - Turn structure
- `rules_player_actions.json` - Legal actions
- `rules_villain_phase.json` - Villain phase procedures
- `rules_card_types.json` - Card type catalog
- `rules_keywords.json` - Keyword reference
- `rules_ability_timing.json` - Ability timing rules
- `rules_status_tokens.json` - Status and token definitions
- `rules_win_loss.json` - Win/loss conditions
- `rules_interactions.json` - Edge cases and FAQs
- `rules_knowledge_base.json` - Final combined knowledge base

## Agent Usage

### Loading Context

```python
import json
from pathlib import Path

# Load knowledge base
kb_path = Path("data/processed/rules_knowledge_base.json")
with open(kb_path) as f:
    KB = json.load(f)

# Access by term
term = "TOUGH"
if term in KB["indices"]["by_term"]:
    print(f"Found: {KB['indices']['by_term'][term]}")

# Access by phase
phase = KB["round_flow"]["phases"][0]
for step in phase["steps"]:
    print(f"Step {step['step_number']}: {step['label']}")

# Access keywords
keywords = KB["keywords"]
for keyword in keywords:
    if keyword["keyword_id"] == "piercing":
        print(f"Piercing: {keyword['effect']}")

# Access interactions
interactions = KB["interactions"]
for interaction in interactions:
    if interaction["category"] == "damage":
        print(f"Damage rule: {interaction['ruling']}")
```

### Answering Game State Questions

**Legal Actions:**
```python
# Check current phase
phase_id = KB["round_flow"]["phases"][0]["phase_id"]
actions = KB["player_actions"]
valid_actions = [a for a in actions if a["action_type"] == "play_card"]
```

**Card Interactions:**
```python
# Look up card keywords
card_keywords = ["piercing", "tough"]
for keyword_id in card_keywords:
    if keyword_id in KB["keywords"]:
        print(f"{keyword_id}: {KB['keywords'][keyword_id]['effect']}")
```

**Timing Disputes:**
```python
# Get timing priority order
priority_order = KB["ability_timing"]["timing_priority_order"]
for tier in priority_order:
    print(f"Priority {tier['priority']}: {tier['types']}")
```

## Design Principles

1. **Closed-world assumption**: Every statement cites a source_term or interaction_id
2. **One concern per prompt**: Each pass targets one rule domain
3. **Structured output**: JSON schemas with fixed fields
4. **Dependency chain**: Later passes reference earlier outputs
5. **Edge-case first**: Non-obvious rulings are first-class entries

## Coverage Checklist

The final knowledge base must cover:

- [x] Full 10-step round structure
- [x] All 5 player turn action categories
- [x] Full villain phase 6-step procedure
- [x] Attack activation sub-procedure (5 steps + post-attack windows)
- [x] Scheme activation sub-procedure
- [x] Reveal procedure for all 8 encounter card types
- [x] All 15 card types with enter/leave play rules
- [x] All 28 keywords (as indexed in Rules Reference v1.7)
- [x] All 6 ability types (Constant, Action, Interrupt, Response, Resource, Special)
- [x] Forced modifier rules
- [x] 8-tier timing priority order
- [x] Initiation checklist (7 steps)
- [x] Replacement effect / cancel / "would" system
- [x] 3 status card types (Stunned, Confused, Tough)
- [x] 4 token types (Damage, Threat, Acceleration, All-Purpose Counter)
- [x] 10-step damage resolution order
- [x] All win and loss conditions (including infinite acceleration loop)
- [x] Villain stage transition rules
- [x] Player elimination 5-step procedure
- [x] Minimum 30 interaction/edge-case entries

## Validation

The pipeline includes comprehensive validation:

- Referential integrity checks (all source_terms exist)
- Schema validation (required fields present)
- Coverage checks (critical terms present)
- Priority order validation (exactly 8 levels)
- Edge-case coverage (30+ required interactions)

Run validation with:
```bash
python -m scripts.diagnostics.validate_knowledge_base
```

## Re-running After Updates

When the rules reference PDF is updated:

1. Replace the PDF in `data/rulebooks/`
2. Re-run `scripts/maintenance/run_rules_pipeline`
3. Compare `rules_knowledge_base.json` diff to identify changed rulings

## Troubleshooting

### Import Errors

```bash
# Delete cached files
Get-ChildItem -Recurse -Filter __pycache__ | Remove-Item -Recurse -Force
```

### Missing Pass Outputs

```bash
# Re-run specific pass
python -m scripts.maintenance.run_rules_pass --pass 0
```

### Validation Failures

Check the `validation_errors` field in the knowledge base for specific issues.

## Development

### Adding New Pass

1. Create `scripts/maintenance/pass_N_newpass.py`
2. Implement `run_pass(pass_num, output_dir, verbose)` function
3. Update `run_rules_pipeline.py` to call the new pass
4. Update `run_rules_pass.py` to handle the new pass number

### Modifying Pass Output Schema

Update the JSON schema in the pass script and update validation in `validate_knowledge_base.py`.

## License

This pipeline is part of the Marvel Champions Data Analysis Platform.
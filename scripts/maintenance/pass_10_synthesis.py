#!/usr/bin/env python3
"""
Pass 10: Knowledge Base Synthesis

Combines all pass outputs into a single, agent-loadable knowledge base with fast
lookup by term, phase, action, keyword, or category.

Input:
    All outputs from Passes 0-9

Output:
    data/processed/rules_knowledge_base.json
"""

import json
import sys
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List


def load_pass_outputs(output_dir: Path) -> Dict[str, Any]:
    """Load all pass outputs."""
    print("Loading pass outputs...")

    pass_outputs = {}

    pass_files = {
        "glossary": "rules_clean.json",
        "round_flow": "rules_round_flow.json",
        "player_actions": "rules_player_actions.json",
        "villain_phase": "rules_villain_phase.json",
        "card_types": "rules_card_types.json",
        "keywords": "rules_keywords.json",
        "ability_timing": "rules_ability_timing.json",
        "status_tokens": "rules_status_tokens.json",
        "win_loss": "rules_win_loss.json",
        "interactions": "rules_interactions.json"
    }

    for key, filename in pass_files.items():
        filepath = output_dir / filename
        if not filepath.exists():
            print(f"WARNING: Pass output not found: {filepath}")
            continue

        with open(filepath, 'r', encoding='utf-8') as f:
            pass_outputs[key] = json.load(f)

        print(f"  Loaded: {filename}")

    return pass_outputs


def build_indices(kb: Dict[str, Any]) -> None:
    """Build cross-reference indices for fast lookup."""
    print("Building indices...")

    kb["indices"] = {
        "by_term": {},
        "by_phase": {},
        "by_keyword": {},
        "by_category": {},
        "by_action": {},
        "by_status": {}
    }

    glossary = kb.get("glossary", [])
    for entry in glossary:
        term_id = entry.get("id", "")
        kb["indices"]["by_term"][term_id] = {
            "pass": "0",
            "entry": entry.get("term", "")
        }

    round_flow = kb.get("round_flow", {})
    phases = round_flow.get("phases", [])
    for phase in phases:
        phase_id = phase.get("phase_id", "")
        steps = phase.get("steps", [])
        kb["indices"]["by_phase"][phase_id] = [step.get("step_number", "") for step in steps]

    keywords = kb.get("keywords", [])
    for keyword in keywords:
        keyword_id = keyword.get("keyword_id", "")
        kb["indices"]["by_keyword"][keyword_id] = {
            "pass": "5",
            "entry": keyword.get("display_name", "")
        }

    interactions = kb.get("interactions", [])
    for interaction in interactions:
        category = interaction.get("category", "other")
        kb["indices"]["by_category"].setdefault(category, []).append(interaction.get("interaction_id", ""))

    player_actions = kb.get("player_actions", [])
    for action in player_actions:
        action_id = action.get("action_id", "")
        kb["indices"]["by_action"][action_id] = {
            "pass": "2",
            "entry": action.get("display_name", "")
        }

    status_tokens = kb.get("status_tokens", {})
    status_cards = status_tokens.get("status_cards", [])
    for status in status_cards:
        status_id = status.get("status_id", "")
        kb["indices"]["by_status"][status_id] = {
            "pass": "7",
            "entry": status.get("display_name", "")
        }

    print(f"  Built indices for: {len(kb['indices']['by_term'])} terms, "
          f"{len(kb['indices']['by_phase'])} phases, "
          f"{len(kb['indices']['by_keyword'])} keywords")


def validate_knowledge_base(kb: Dict[str, Any]) -> List[str]:
    """Validate knowledge base for referential integrity."""
    print("\nValidating knowledge base...")

    errors = []

    glossary = kb.get("glossary", [])
    if not glossary:
        errors.append("No glossary entries found")

    round_flow = kb.get("round_flow", {})
    if not round_flow.get("phases"):
        errors.append("No phases found in round flow")

    keywords = kb.get("keywords", [])
    keyword_ids = {k.get("keyword_id") for k in keywords if k.get("keyword_id")}
    if "keywords" in kb.get("indices", {}):
        indexed_keywords = kb["indices"]["keywords"]
        for kw_id in keyword_ids:
            if kw_id not in indexed_keywords:
                errors.append(f"Keyword {kw_id} not indexed")

    ability_timing = kb.get("ability_timing", {})
    if not ability_timing.get("ability_types"):
        errors.append("No ability types found")

    timing_priority = ability_timing.get("timing_priority_order", [])
    priority_levels = {p.get("priority") for p in timing_priority if p.get("priority")}
    if len(priority_levels) != 8:
        errors.append(f"Expected 8 priority levels, found {len(priority_levels)}")

    card_types = kb.get("card_types", [])
    type_ids = {c.get("type_id") for c in card_types if c.get("type_id")}
    if "card_types" in kb.get("indices", {}):
        indexed_types = kb["indices"]["card_types"]
        for type_id in type_ids:
            if type_id not in indexed_types:
                errors.append(f"Card type {type_id} not indexed")

    interactions = kb.get("interactions", [])
    glossary_ids = {e["id"] for e in glossary}
    for interaction in interactions:
        for st in interaction.get("source_terms", []):
            if st not in glossary_ids:
                errors.append(f"Interaction '{interaction.get('interaction_id', 'unknown')}' references '{st}' not in glossary")

    if errors:
        print("  Validation errors:")
        for error in errors:
            print(f"    - {error}")
        return errors

    print("  [OK] All validations passed")
    return []


def run_pass(pass_num: int, output_dir: Path, verbose: bool = False) -> tuple[bool, Path]:
    """Run Pass 10: Knowledge Base Synthesis."""
    print(f"\n{'='*60}")
    print(f"Pass {pass_num}: Knowledge Base Synthesis")
    print(f"{'='*60}\n")

    output_path = output_dir / "rules_knowledge_base.json"

    kb = load_pass_outputs(output_dir)
    build_indices(kb)
    errors = validate_knowledge_base(kb)

    kb["version"] = "1.7"
    kb["produced"] = datetime.now().isoformat()
    kb["validation_errors"] = errors

    print(f"\nSaving to: {output_path}")
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(kb, f, indent=2, ensure_ascii=False)

    print(f"\nSummary:")
    print(f"  Glossary entries: {len(kb.get('glossary', []))}")
    print(f"  Phases: {len(kb.get('round_flow', {}).get('phases', []))}")
    print(f"  Keywords: {len(kb.get('keywords', []))}")
    print(f"  Ability types: {len(kb.get('ability_timing', {}).get('ability_types', []))}")
    print(f"  Status cards: {len(kb.get('status_tokens', {}).get('status_cards', []))}")
    print(f"  Token types: {len(kb.get('status_tokens', {}).get('token_types', []))}")
    print(f"  Interactions: {len(kb.get('interactions', []))}")

    if errors:
        print(f"\n[WARNING] Validation errors: {len(errors)}")
    else:
        print(f"\n[OK] All validations passed")

    print(f"\n[OK] Pass {pass_num} completed successfully")
    return True, output_path


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Run Pass 10: Knowledge Base Synthesis")
    parser.add_argument("--verbose", action="store_true", help="Enable verbose output")
    parser.add_argument("--output-dir", default="data/processed", help="Output directory")

    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    success, output_file = run_pass(10, output_dir, args.verbose)

    sys.exit(0 if success else 1)
#!/usr/bin/env python3
"""
Validation Script for Rules Knowledge Base

Validates the final knowledge base for referential integrity, required fields,
and known edge-case coverage.

Usage:
    python -m scripts.diagnostics.validate_knowledge_base
"""

import json
import sys
from pathlib import Path
from typing import Dict, Any, List


def load_knowledge_base(kb_path: Path) -> Dict[str, Any]:
    """Load the knowledge base."""
    print(f"Loading knowledge base from: {kb_path}")

    with open(kb_path, 'r', encoding='utf-8') as f:
        kb = json.load(f)

    return kb


def validate_required_fields(kb: Dict[str, Any]) -> List[str]:
    """Check that all required fields are present."""
    print("Validating required fields...")

    errors = []

    required_sections = [
        "version", "produced", "indices",
        "round_flow", "player_actions", "villain_phase", "card_types",
        "keywords", "ability_timing", "status_tokens", "win_loss", "interactions", "glossary"
    ]

    for section in required_sections:
        if section not in kb:
            errors.append(f"Missing required section: {section}")

    return errors


def validate_indices(kb: Dict[str, Any]) -> List[str]:
    """Validate cross-reference indices."""
    print("Validating indices...")

    errors = []

    indices = kb.get("indices", {})
    required_indices = ["by_term", "by_phase", "by_keyword", "by_category", "by_action", "by_status"]

    for index_name in required_indices:
        if index_name not in indices:
            errors.append(f"Missing index: {index_name}")

    return errors


def validate_phase_structure(kb: Dict[str, Any]) -> List[str]:
    """Validate round flow phase structure."""
    print("Validating phase structure...")

    errors = []

    round_flow = kb.get("round_flow", {})
    phases = round_flow.get("phases", [])

    if not phases:
        errors.append("No phases found in round flow")
        return errors

    required_phase_fields = ["phase_id", "display_name", "controller", "steps"]

    for phase in phases:
        for field in required_phase_fields:
            if field not in phase:
                errors.append(f"Phase {phase.get('phase_id', 'unknown')} missing field: {field}")

    return errors


def validate_keyword_structure(kb: Dict[str, Any]) -> List[str]:
    """Validate keyword structure."""
    print("Validating keyword structure...")

    errors = []

    keywords = kb.get("keywords", [])

    if not keywords:
        errors.append("No keywords found")
        return errors

    required_keyword_fields = ["keyword_id", "display_name", "keyword_type", "effect", "source_term"]

    for keyword in keywords:
        for field in required_keyword_fields:
            if field not in keyword:
                errors.append(f"Keyword {keyword.get('keyword_id', 'unknown')} missing field: {field}")

    return errors


def validate_ability_timing_structure(kb: Dict[str, Any]) -> List[str]:
    """Validate ability timing structure."""
    print("Validating ability timing structure...")

    errors = []

    ability_timing = kb.get("ability_timing", {})

    required_ability_fields = ["ability_types", "timing_priority_order", "initiation_checklist", "ability_windows"]

    for field in required_ability_fields:
        if field not in ability_timing:
            errors.append(f"Missing ability timing field: {field}")

    # Check priority order
    priority_order = ability_timing.get("timing_priority_order", [])
    priority_levels = {p.get("priority") for p in priority_order if p.get("priority")}

    if len(priority_levels) != 4:
        errors.append(f"Expected 4 priority levels, found {len(priority_levels)}")

    return errors


def validate_status_token_structure(kb: Dict[str, Any]) -> List[str]:
    """Validate status and token structure."""
    print("Validating status token structure...")

    errors = []

    status_tokens = kb.get("status_tokens", {})

    required_status_fields = ["status_cards", "token_types", "damage_resolution_order"]

    for field in required_status_fields:
        if field not in status_tokens:
            errors.append(f"Missing status token field: {field}")

    return errors


def validate_interaction_coverage(kb: Dict[str, Any]) -> List[str]:
    """Validate interaction coverage from the plan."""
    print("Validating interaction coverage...")

    errors = []

    interactions = kb.get("interactions", [])
    interaction_ids = {i.get("interaction_id") for i in interactions if i.get("interaction_id")}

    required_interactions = [
        "undefended_attack_overkill",
        "ally_defense_vs_identity_defense",
        "tough_piercing_interaction",
        "confused_labeled_abilities",
        "costs_still_paid_on_cancel",
        "golden_rules_override",
        "crisis_icon_targeting",
        "team_up_deck_vs_in_play",
        "peril_solo_vs_multiplayer",
        "acceleration_token_persistence",
        "player_elimination_minion_reengagement",
        "resource_overpay",
        "indirect_damage_assignment",
        "each_player_effects",
        "delayed_effects_timing"
    ]

    for interaction_id in required_interactions:
        if interaction_id not in interaction_ids:
            errors.append(f"Missing required interaction: {interaction_id}")

    return errors


def validate_card_type_structure(kb: Dict[str, Any]) -> List[str]:
    """Validate card type structure."""
    print("Validating card type structure...")

    errors = []

    card_types = kb.get("card_types", [])

    if not card_types:
        errors.append("No card types found")
        return errors

    required_card_fields = ["type_id", "display_name", "category", "play_zone", "defeated_goes_to", "source_terms"]

    for card in card_types:
        for field in required_card_fields:
            if field not in card:
                errors.append(f"Card type {card.get('type_id', 'unknown')} missing field: {field}")

    return errors


def validate_win_loss_structure(kb: Dict[str, Any]) -> List[str]:
    """Validate win/loss structure."""
    print("Validating win/loss structure...")

    errors = []

    win_loss = kb.get("win_loss", {})

    required_win_loss_fields = ["win_conditions", "loss_conditions", "player_elimination_procedure"]

    for field in required_win_loss_fields:
        if field not in win_loss:
            errors.append(f"Missing win/loss field: {field}")

    return errors


def validate_glossary_coverage(kb: Dict[str, Any]) -> List[str]:
    """Validate glossary coverage."""
    print("Validating glossary coverage...")

    errors = []

    glossary = kb.get("glossary", [])

    # Check for critical terms from the plan
    critical_terms = [
        "ROUND_OVERVIEW", "PLAYER_PHASE", "VILLAIN_PHASE", "PLAYER_TURN",
        "ATTACK_ENEMY_ACTIVATION", "SCHEME_ENEMY_ACTIVATION", "REVEAL",
        "KEYWORDS", "TOUGH", "PIERCING", "TEAM_UP", "PERIL",
        "ABILITY", "ACTION", "INTERRUPT", "RESPONSE", "FORCED"
    ]

    glossary_ids = {entry.get("id", "").upper() for entry in glossary}

    for term in critical_terms:
        if term not in glossary_ids:
            errors.append(f"Missing glossary term: {term}")

    return errors


def main():
    """Main validation function."""
    print(f"\n{'='*60}")
    print("Marvel Champions Rules Knowledge Base Validation")
    print(f"{'='*60}\n")

    kb_path = Path("data/processed/rules_knowledge_base.json")

    if not kb_path.exists():
        print(f"ERROR: Knowledge base not found: {kb_path}")
        sys.exit(1)

    # Load knowledge base
    kb = load_knowledge_base(kb_path)

    # Run all validations
    all_errors = []

    all_errors.extend(validate_required_fields(kb))
    all_errors.extend(validate_indices(kb))
    all_errors.extend(validate_phase_structure(kb))
    all_errors.extend(validate_keyword_structure(kb))
    all_errors.extend(validate_ability_timing_structure(kb))
    all_errors.extend(validate_status_token_structure(kb))
    all_errors.extend(validate_interaction_coverage(kb))
    all_errors.extend(validate_card_type_structure(kb))
    all_errors.extend(validate_win_loss_structure(kb))
    all_errors.extend(validate_glossary_coverage(kb))

    # Print results
    print(f"\n{'='*60}")
    if all_errors:
        print(f"✗ Validation FAILED: {len(all_errors)} errors")
        print(f"{'='*60}\n")

        for i, error in enumerate(all_errors, 1):
            print(f"{i}. {error}")

        print(f"\n{'='*60}\n")
        sys.exit(1)
    else:
        print(f"✓ Validation PASSED")
        print(f"{'='*60}\n")

        print("Summary:")
        print(f"  Glossary entries: {len(kb.get('glossary', []))}")
        print(f"  Phases: {len(kb.get('round_flow', {}).get('phases', []))}")
        print(f"  Keywords: {len(kb.get('keywords', []))}")
        print(f"  Ability types: {len(kb.get('ability_timing', {}).get('ability_types', []))}")
        print(f"  Status cards: {len(kb.get('status_tokens', {}).get('status_cards', []))}")
        print(f"  Token types: {len(kb.get('status_tokens', {}).get('token_types', []))}")
        print(f"  Interactions: {len(kb.get('interactions', []))}")
        print(f"  Card types: {len(kb.get('card_types', []))}")
        print(f"  Win conditions: {len(kb.get('win_loss', {}).get('win_conditions', []))}")
        print(f"  Loss conditions: {len(kb.get('win_loss', {}).get('loss_conditions', []))}")

        print(f"\n{'='*60}\n")
        sys.exit(0)


if __name__ == "__main__":
    main()
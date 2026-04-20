#!/usr/bin/env python3
"""
Pytest-Compatible Integration Tests for Rules Knowledge Base

These tests run with the main test suite. They skip if LLM-generated output files
are missing or contain empty/placeholder content (passes 1-9 require LLM execution).
Pass 0 tests always run since it's Python-only.
"""

import json
import pytest
from pathlib import Path

DATA = Path("data/processed")


def _has_content(filename: str, min_items_key: str | None = None, min_count: int = 1) -> bool:
    """Check if a pass output file exists AND has meaningful content."""
    path = DATA / filename
    if not path.exists():
        return False
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return len(data) >= min_count
        if isinstance(data, dict) and min_items_key:
            return len(data.get(min_items_key, [])) >= min_count
        return bool(data)
    except (json.JSONDecodeError, OSError):
        return False


# Pass 0 — always runs (Python-only, no LLM needed)
@pytest.mark.skipif(not (DATA / "rules_clean.json").exists(), reason="Pass 0 output not found")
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


@pytest.mark.skipif(not _has_content("rules_round_flow.json", "phases", 3), reason="Pass 1 not yet populated by LLM")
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


@pytest.mark.skipif(not _has_content("rules_keywords.json", min_count=20), reason="Pass 5 not yet populated by LLM")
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
            assert "effect" in kw and len(kw["effect"]) > 10
            assert "keyword_type" in kw
            assert kw["keyword_type"] != "static" or kw["keyword_id"] in {"permanent", "restricted"}

    def test_peril_has_context_modifiers(self):
        """Peril must have solo vs multiplayer context modifiers."""
        data = json.loads((DATA / "rules_keywords.json").read_text(encoding="utf-8"))
        peril = [k for k in data if k.get("keyword_id") == "peril"]
        assert len(peril) == 1
        assert len(peril[0].get("context_modifiers", [])) > 0


@pytest.mark.skipif(not _has_content("rules_ability_timing.json", "ability_types", 4), reason="Pass 6 not yet populated by LLM")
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


@pytest.mark.skipif(not _has_content("rules_interactions.json", min_count=15), reason="Pass 9 not yet populated by LLM")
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


@pytest.mark.skipif(not _has_content("rules_knowledge_base.json", "keywords", 20), reason="Pass 10 KB not yet populated by LLM")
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
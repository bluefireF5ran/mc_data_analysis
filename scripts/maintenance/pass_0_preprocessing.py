#!/usr/bin/env python3
"""
Pass 0: Glossary Normalization (Python only, no LLM)

Converts rules_glossary_v17.json (260 terms, dict format) into the standard
schema used by all subsequent LLM-driven passes.

Source: data/processed/rules_glossary_v17.json
Output: data/processed/rules_clean.json

Each entry:
  {
    "id":       "<UPPER_SNAKE_CASE, e.g. ATTACK_ENEMY_ACTIVATION>",
    "term":     "<original display name from glossary key>",
    "section":  "GLOSSARY",
    "raw_text": "<full rules text>",
    "see_also": ["<linked term ids>"]
  }
"""

import json
import sys
import re
from pathlib import Path
from typing import Any

# Set UTF-8 encoding for stdout
if sys.stdout.encoding != 'utf-8':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

ROOT = Path(__file__).resolve().parents[2]
INPUT_PATH = ROOT / "data" / "processed" / "rules_glossary_v17.json"
OUTPUT_PATH = ROOT / "data" / "processed" / "rules_clean.json"


def display_to_id(key: str) -> str:
    """Convert glossary display name to UPPER_SNAKE_CASE id.

    Examples:
      'ROUND OVERVIEW'           → 'ROUND_OVERVIEW'
      'ATTACK (ENEMY ACTIVATION)'→ 'ATTACK_ENEMY_ACTIVATION'
      'SETUP (KEYWORD)'          → 'SETUP_KEYWORD'
      'TEAM-UP'                  → 'TEAMUP'
      'HINDER X'                 → 'HINDER_X'
    """
    # Keep only uppercase letters, digits, and spaces
    s = re.sub(r"[^A-Z0-9 ]", "", key.upper())
    # Collapse whitespace and replace with underscore
    return re.sub(r"\s+", "_", s.strip())


def extract_see_also(text: str) -> list[str]:
    """Parse 'See also: Ally, Activation, ...' trailing lines."""
    m = re.search(r"See also:(.*?)(?:\n|$)", text, re.IGNORECASE)
    if not m:
        return []
    return [t.strip() for t in m.group(1).split(",") if t.strip()]


def run() -> None:
    print("=" * 60)
    print("Pass 0: Glossary Normalization")
    print("=" * 60)
    print()

    if not INPUT_PATH.exists():
        print(f"ERROR: Input not found: {INPUT_PATH}")
        sys.exit(1)

    glossary: dict[str, Any] = json.loads(INPUT_PATH.read_text(encoding="utf-8"))
    print(f"Loaded {len(glossary)} terms from {INPUT_PATH.name}")

    output = []
    for display_name, raw_text in glossary.items():
        if not isinstance(raw_text, str):
            raw_text = str(raw_text)
        output.append({
            "id": display_to_id(display_name),
            "term": display_name,
            "section": "GLOSSARY",
            "raw_text": raw_text,
            "see_also": extract_see_also(raw_text),
        })

    OUTPUT_PATH.write_text(json.dumps(output, indent=2, ensure_ascii=False),
                            encoding="utf-8")

    ids = {e["id"] for e in output}
    print(f"\nSaving to: {OUTPUT_PATH}")
    print(f"\nSummary:")
    print(f"  Total entries: {len(output)}")
    print(f"  Sections: 1")
    print(f"    - GLOSSARY: {len(output)}")

    # Spot-check critical IDs
    critical = [
        "ROUND_OVERVIEW", "PLAYER_TURN", "VILLAIN_PHASE",
        "ATTACK_ENEMY_ACTIVATION", "KEYWORDS", "ABILITY",
        "STATUS_CARDS", "WINNING_THE_GAME",
    ]
    missing = [c for c in critical if c not in ids]
    if missing:
        print(f"\nWARNING: Expected IDs not found: {missing}")
    else:
        print(f"\n  All {len(critical)} critical term IDs present.")


if __name__ == "__main__":
    run()

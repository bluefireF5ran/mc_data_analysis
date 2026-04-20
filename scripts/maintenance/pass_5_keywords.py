#!/usr/bin/env python3
"""Pass 5: Keywords Reference — LLM-driven extraction."""
import sys
from scripts.maintenance.run_llm_pass import run_pass

SYSTEM_PROMPT = """You are a game rules formaliser. Produce a JSON array with one entry per keyword.

For each keyword:
{
  "keyword_id":       "<snake_case>",
  "display_name":     "<name, e.g. 'Peril'>",
  "keyword_type":     "static | triggered | cost_modifier | enters_play | combat",
  "trigger":          "<when does the keyword fire, or null for passive>",
  "effect":           "<exact mechanical effect; quote directly from rules>",
  "stacks":           true | false,
  "stacking_note":    "<how X values add if stacks=true, or null>",
  "context_modifiers": [
    {
      "condition": "<e.g. 'player_count == 1'>",
      "modification": "<how the effect changes>"
    }
  ],
  "reminder_text":    "<official reminder text if present>",
  "interactions":     ["<other keyword_ids or term ids this interacts with>"],
  "source_term":      "<Pass 0 id>"
}

Edge cases to capture per keyword:
- GUARD: blocks attacking the villain, not attacking other minions.
- PATROL: blocks thwarting the main scheme, not side schemes.
- PERIL: blocks ALL other-player card plays and ability triggers (not just "help").
- TEAM_UP: deck inclusion restriction AND in-play requirement are both enforced.
- STEADY: character needs TWO status cards of the same type to be affected.
- PIERCING: only discards tough if damage would be dealt (not if attack deals 0 damage).
- OVERKILL: does not apply when an ally/minion with tough absorbs excess.
- PERMANENT: CAN be caused to leave play by abilities in the same set.
- VICTORY_X: card goes to victory display, not discard, under specific defeat conditions.
"""

TERM_IDS = ["KEYWORDS", "ALLIANCE", "ASSAULT", "GUARD", "HINDER_X", "INCITE_X",
             "LINKED_CARD_TITLE", "OVERKILL", "PATROL", "PERIL", "PERMANENT", "PIERCING",
             "QUICKSTRIKE", "RANGED", "REQUIREMENT_RESOURCES", "RESTRICTED", "RETALIATE_X",
             "SETUP_KEYWORD", "STALWART", "STEADY", "SURGE", "TEAMUP", "TEAMWORK_TRAIT",
             "TEMPORARY", "TOUGHNESS", "TOUGH", "VICTORY_X", "VILLAINOUS"]

OUTPUT_FILE = "rules_keywords.json"

def run(dry_run: bool = False):
    return run_pass(5, SYSTEM_PROMPT, TERM_IDS, OUTPUT_FILE, dry_run=dry_run)

if __name__ == "__main__":
    run(dry_run="--dry-run" in sys.argv)
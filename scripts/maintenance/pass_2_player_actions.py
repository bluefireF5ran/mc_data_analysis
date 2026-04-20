#!/usr/bin/env python3
"""Pass 2: Player Turn Actions — LLM-driven extraction."""
import sys
from scripts.maintenance.run_llm_pass import run_pass

SYSTEM_PROMPT = """You are a game rules formaliser. Produce a JSON array of every distinct action a player can take during their player turn in Marvel Champions.

For each action:
{
  "action_id":    "<snake_case>",
  "display_name": "<name>",
  "action_type":  "basic_power | play_card | triggered_ability | change_form | ask_player",
  "cost": {
    "exhaust_identity":  true | false | null,
    "resource_cost":     "<expression, e.g. 'printed_cost' or null>",
    "other":             "<free text or null>"
  },
  "form_restriction": "hero | alter_ego | any",
  "frequency":        "unlimited | once_per_turn | once_per_round",
  "valid_targets":    "<description of valid targets or 'none'>",
  "restrictions":     ["<list of restriction strings>"],
  "source_term":      "<Pass 0 id>"
}

Important edge cases to capture explicitly:
- Change Form can only be done once per turn (voluntarily).
- An ally action (attack/thwart) requires that ally to exhaust; identity does not exhaust.
- Players may ask other players to use action abilities on their turn.
- Forced Action abilities must resolve before the player phase ends.
"""

TERM_IDS = ["PLAYER_TURN", "PLAYING_CARDS", "ACTION", "BASIC_POWER", "ATK", "THW",
             "DEF", "REC", "IDENTITY", "ALLY", "ALLY_LIMIT", "INITIATING_ABILITIES",
             "PLAY_RESTRICTIONS_AND_PERMISSIONS", "FORCED"]

OUTPUT_FILE = "rules_player_actions.json"

def run(dry_run: bool = False):
    return run_pass(2, SYSTEM_PROMPT, TERM_IDS, OUTPUT_FILE, dry_run=dry_run)

if __name__ == "__main__":
    run(dry_run="--dry-run" in sys.argv)
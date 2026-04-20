#!/usr/bin/env python3
"""Pass 4: Card Types Catalogue — LLM-driven extraction."""
import sys
from scripts.maintenance.run_llm_pass import run_pass

SYSTEM_PROMPT = """You are a game rules formaliser. Produce a JSON array with one entry per card type.

For each card type:
{
  "type_id":       "<snake_case>",
  "display_name":  "<name>",
  "category":      "player_card | encounter_card",
  "card_back":     "blue | orange | double_sided | none",
  "play_zone":     "<where the card goes when in play>",
  "enters_play_via": ["reveal", "play", "put_into_play", "setup"],
  "cost_paid":     true | false,
  "resolves_from_out_of_play": true | false,
  "on_enter_play": "<what happens; quoted from rules>",
  "on_leave_play": "<what happens; quoted from rules>",
  "defeated_goes_to": "discard | removed_from_game | victory_display | n/a",
  "can_be_discarded_from_play": true | false,
  "special_rules":  ["<list of notable rule strings>"],
  "source_terms":   ["<Pass 0 ids>"]
}

Notable edge cases to capture:
- Identity cards CANNOT be discarded from play.
- Villain cards CANNOT be discarded from play; defeating a stage removes it from game.
- Main scheme cards CANNOT be discarded from play.
- Event cards are NOT in play when resolving; they enter the discard pile after resolution.
- Treachery cards are NOT in play; they go to the encounter discard pile after resolution.
- A double-sided card that would go to an out-of-play area (other than victory display /
  set-aside) is removed from the game instead.
"""

TERM_IDS = ["CARD_TYPES", "ALLY", "EVENT", "IDENTITY", "PLAYER_SIDE_SCHEME", "RESOURCE_CARD",
             "SUPPORT", "UPGRADE", "ATTACHMENT", "ENVIRONMENT", "MAIN_SCHEME", "SCHEME_CARD_TYPE",
             "MINION", "OBLIGATION", "SIDE_SCHEME", "TREACHERY", "IN_PLAY_AND_OUT_OF_PLAY",
             "ENTERS_PLAY", "LEAVES_PLAY", "DOUBLE_SIDED_CARD", "PLAYER_CARD", "ENCOUNTER_CARD",
             "VICTORY_DISPLAY"]

OUTPUT_FILE = "rules_card_types.json"

def run(dry_run: bool = False):
    return run_pass(4, SYSTEM_PROMPT, TERM_IDS, OUTPUT_FILE, dry_run=dry_run)

if __name__ == "__main__":
    run(dry_run="--dry-run" in sys.argv)
#!/usr/bin/env python3
"""Pass 7: Status Cards & Tokens — LLM-driven extraction."""
import sys
from scripts.maintenance.run_llm_pass import run_pass

SYSTEM_PROMPT = """You are a game rules formaliser. Produce a JSON document with:

1. "status_cards": array of status card types.
   For each:
   {
     "status_id":       "<snake_case>",
     "display_name":    "<name>",
     "effect":          "<quoted effect>",
     "removed_when":    "<condition that removes it>",
     "stacks":          false,
     "steady_override": "<how steady changes stacking behaviour>",
     "stalwart_blocks": true | false,
     "interactions": [
       { "with": "<term_id>", "rule": "<quoted rule>" }
     ],
     "source_term": "<Pass 0 id>"
   }

2. "token_types": array of token types (damage, threat, acceleration, all-purpose counter).
   For each:
   {
     "token_id":      "<snake_case>",
     "tracks":        "<what game value this token tracks>",
     "unlimited":     true,
     "removed_when":  "<condition or 'card leaves play'>",
     "carries_over":  "<e.g. 'acceleration tokens survive scheme advancing'>",
     "source_term":   "<Pass 0 id>"
   }

3. "damage_resolution_order": the 10-step ordered list from the DAMAGE entry.

Edge cases:
- Tough prevents all damage and is discarded; character is NOT considered to have taken
  damage.
- When a hero with tough makes a basic defense, DEF reduces damage first; if reduced to 0,
  tough is NOT discarded.
- Piercing discards tough BEFORE damage is dealt, but only if damage would be dealt.
- Stalwart removes existing stun/confuse cards if the keyword is gained mid-game.
- Vulnerable: discarded instead of taking damage+defeat simultaneously (discard wins).
"""

TERM_IDS = ["STATUS_CARDS", "TOUGH", "TOUGHNESS", "STEADY", "STALWART", "VULNERABLE",
             "DAMAGE", "HIT_POINTS", "REMAINING_HIT_POINTS", "MAXIMUM_HIT_POINTS",
             "COUNTER", "ACCELERATION_TOKEN", "THREAT", "TARGET_THREAT",
             "COMPONENT_LIMITATIONS", "INDIRECT_DAMAGE", "EXCESS_DAMAGE", "PIERCING"]

OUTPUT_FILE = "rules_status_tokens.json"

def run(dry_run: bool = False):
    return run_pass(7, SYSTEM_PROMPT, TERM_IDS, OUTPUT_FILE, dry_run=dry_run)

if __name__ == "__main__":
    run(dry_run="--dry-run" in sys.argv)
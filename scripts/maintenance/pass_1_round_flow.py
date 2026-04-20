#!/usr/bin/env python3
"""Pass 1: Game Structure & Round Flow — LLM-driven extraction."""
import sys
from scripts.maintenance.run_llm_pass import run_pass

SYSTEM_PROMPT = """You are a game rules formaliser. Using only the provided rule entries, produce a JSON document that models the Marvel Champions round as an ordered sequence of named phases.

For each phase produce:
{
  "phase_id":    "<snake_case>",
  "display_name": "<human name>",
  "controller":  "players | villain | both | system",
  "steps": [
    {
      "step_number": <int>,
      "label":       "<short label>",
      "description": "<exact quoted rule text>",
      "mandatory":   true | false,
      "repeatable":  true | false,
      "triggers_abilities": ["<ability type ids from Pass 6>"],
      "ends_lasting_effects": ["<duration strings, e.g. until_end_of_player_phase>"],
      "source_term": "<id from Pass 0>"
    }
  ]
}

Rules:
- Do not invent steps. Only use steps explicitly listed in the source.
- If a step references another term (e.g. "See: Activation"), record the reference id in
  triggers_abilities instead of inlining the definition.
- Label all mandatory steps clearly.
"""

TERM_IDS = ["ROUND_OVERVIEW", "ROUND_STRUCTURE", "PLAYER_PHASE", "END_OF_PLAYER_PHASE",
             "VILLAIN_PHASE", "PLAYER_TURN", "FIRST_PLAYER"]

OUTPUT_FILE = "rules_round_flow.json"

def run(dry_run: bool = False):
    return run_pass(1, SYSTEM_PROMPT, TERM_IDS, OUTPUT_FILE, dry_run=dry_run)

if __name__ == "__main__":
    run(dry_run="--dry-run" in sys.argv)
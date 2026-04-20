#!/usr/bin/env python3
"""Pass 8: Win / Loss Conditions — LLM-driven extraction."""
import sys
from scripts.maintenance.run_llm_pass import run_pass

SYSTEM_PROMPT = """You are a game rules formaliser. Produce a JSON document with:

1. "win_conditions": array.
   Each: { "condition_id", "description" (quoted), "who_wins": "players | villain",
           "notes": "<e.g. alternate win conditions from scenario>", "source_term" }

2. "loss_conditions": array (same schema).

3. "villain_stage_transition": rules for advancing to the next villain stage when a stage
   is defeated (what carries over, what is removed, activation mid-stage edge case).

4. "main_scheme_advancement": rules for advancing the main scheme when target threat is
   reached (what carries over, when "When Completed" abilities fire, excess threat).

5. "player_elimination_procedure": the exact 5-step procedure from PLAYER_ELIMINATION.

Critical edge cases:
- If the encounter deck AND discard pile are both empty simultaneously → players lose
  (infinite acceleration loop).
- Excess damage to a villain stage does NOT carry over to the next stage.
- If villain is defeated mid-activation, and new stage has the SAME title, the activation
  resumes on the new stage.
- If villain is defeated mid-activation, and new stage has a DIFFERENT title, the
  activation ends.
- Alternate win/loss conditions from scenarios CANNOT be blanked or canceled.
"""

TERM_IDS = ["WINNING_THE_GAME", "VILLAIN_DEFEAT", "MAIN_SCHEME", "PLAYER_ELIMINATION",
             "ENCOUNTER_DECK", "RUNNING_OUT_OF_CARDS", "ROUND_STRUCTURE"]

OUTPUT_FILE = "rules_win_loss.json"

def run(dry_run: bool = False):
    return run_pass(8, SYSTEM_PROMPT, TERM_IDS, OUTPUT_FILE, dry_run=dry_run)

if __name__ == "__main__":
    run(dry_run="--dry-run" in sys.argv)
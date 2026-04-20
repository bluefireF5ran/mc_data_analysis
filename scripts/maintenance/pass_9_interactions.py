#!/usr/bin/env python3
"""Pass 9: Rules Interactions & Edge Cases — LLM-driven extraction."""
import sys
from scripts.maintenance.run_llm_pass import run_pass, load_glossary

SYSTEM_PROMPT = """You are a comprehensive rules analyst for Marvel Champions LCG. Review the full cleaned
glossary and FAQ section.

For every situation where:
  a) the correct ruling is counter-intuitive, OR
  b) two rules seem to conflict, OR
  c) a card ability overrides a base rule, OR
  d) the Golden Rules or Grim Rule must be invoked,

produce an entry:
{
  "interaction_id":  "<snake_case_descriptive_name>",
  "category":        "timing | targeting | damage | cost | keyword | ability_type |
                      win_loss | card_type | other",
  "question":        "<plain-language question that would arise during play>",
  "ruling":          "<precise answer, quoting the rule that governs it>",
  "source_terms":    ["<Pass 0 ids>"],
  "agent_guidance":  "<one sentence: how an AI agent should behave in this situation>"
}

Minimum coverage required (must include all of these categories):
- Undefended attacks and overkill combinations
- Ally defence vs. identity defence distinction
- Tough + piercing interaction
- Confused/stunned with labeled abilities (removes BOTH status cards)
- Costs still paid when effects are canceled
- "Cannot" absolutes vs. Golden Rules override
- Crisis icon + ability targeting (can still initiate if other valid targets exist)
- Team-Up deck restriction vs. in-play restriction
- Peril in solo vs. multiplayer
- Acceleration token persistence across main scheme advances
- Player elimination: minions re-engage next clockwise player
- Resource generation "overpay" (excess resources lost)
- Indirect damage assignment constraints (cannot assign more than would defeat)
- "Each player" effects when one player cannot fully resolve
- Delayed effects expire timing (before "at end of round" abilities)
"""

TERM_IDS = list(load_glossary().keys())

OUTPUT_FILE = "rules_interactions.json"

def run(dry_run: bool = False):
    return run_pass(9, SYSTEM_PROMPT, TERM_IDS, OUTPUT_FILE, dry_run=dry_run)

if __name__ == "__main__":
    run(dry_run="--dry-run" in sys.argv)
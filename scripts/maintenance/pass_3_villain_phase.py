#!/usr/bin/env python3
"""Pass 3: Villain Phase & Enemy Activations — LLM-driven extraction."""
import sys
from scripts.maintenance.run_llm_pass import run_pass

SYSTEM_PROMPT = """You are a game rules formaliser. Produce a JSON document containing:

1. "villain_phase_steps": ordered array of steps (same schema as Pass 1 steps).

2. "attack_activation_procedure": ordered sub-steps for resolving a single enemy attack,
   including:
   - boost card dealing
   - defender declaration window
   - boost card resolution loop
   - damage calculation (defended / undefended / ally-defended)
   - post-attack ability windows (in priority order)

3. "scheme_activation_procedure": ordered sub-steps for a scheme activation (analogous to
   attack but places threat instead of dealing damage).

4. "reveal_procedure": ordered sub-steps for revealing a single encounter card, handling
   each encounter card type differently (attachment, environment, minion, obligation,
   side scheme, treachery).

For each sub-step include: step_number, label, description (quoted), mandatory,
triggers_abilities, source_term.

Capture these edge cases explicitly:
- Minions WITHOUT villainous do NOT get a boost card.
- If a defending ally is defeated by a boost ability before damage is dealt, the attack
  becomes undefended.
- Surge causes another card to be revealed only AFTER the current card fully resolves.
- Hazard icons deal one extra card to ONE player (not all players).
"""

TERM_IDS = ["VILLAIN_PHASE", "ACTIVATION", "ENEMY_ACTIVATION", "ATTACK_ENEMY_ACTIVATION",
             "SCHEME_ENEMY_ACTIVATION", "ENEMY_ATTACKS", "ENEMY_SCHEMES", "ICONS", "REVEAL",
             "ENCOUNTER_DECK", "ACCELERATION_TOKEN", "SURGE", "VILLAINOUS"]

OUTPUT_FILE = "rules_villain_phase.json"

def run(dry_run: bool = False):
    return run_pass(3, SYSTEM_PROMPT, TERM_IDS, OUTPUT_FILE, dry_run=dry_run)

if __name__ == "__main__":
    run(dry_run="--dry-run" in sys.argv)
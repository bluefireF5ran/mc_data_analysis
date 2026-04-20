#!/usr/bin/env python3
"""Pass 6: Ability Types & Timing — LLM-driven extraction."""
import sys
from scripts.maintenance.run_llm_pass import run_pass

SYSTEM_PROMPT = """You are a game rules formaliser. Produce a JSON document with:

1. "ability_types": array of all ability types.
   For each:
   {
     "type_id":        "<snake_case>",
     "display_name":   "<bold trigger word or name>",
     "mandatory":      true | false,
     "who_controls":   "active_player | any_player | scenario | specific_player",
     "timing_window":  "<when it can be triggered>",
     "cancellable":    true | false,
     "source_term":    "<Pass 0 id>"
   }

2. "timing_priority_order": ordered array of ability types from highest to lowest
   priority (as listed under 'Simultaneous Timing Priority' in the Ability entry).
   Each entry: { "priority": <int>, "types": ["<type_ids>"], "note": "<quoted text>" }

3. "initiation_checklist": ordered array of steps a player follows when initiating any
   ability or playing any card (from the INITIATING_ABILITIES entry).

4. "replacement_effect_rules": key rules about replacement effects, cancels, and "would"
   (quoted from rules; not paraphrased).

5. "ability_windows": array of timing windows when abilities can fire, with examples.
   {
     "window_id":  "<snake_case>",
     "label":      "<e.g. 'After character takes damage'>",
     "valid_types": ["<ability type_ids>"],
     "example":    "<quoted example from rules>"
   }

Critical precision requirements:
- "Forced" abilities must still resolve as completely as possible even with no valid targets
  (but do NOT initiate if they have 0 valid targets).
- "Interrupt" with "would" fires before the trigger begins; without "would" fires during.
- Once all players pass on an interrupt window, no further interrupts to that instance are
  allowed.
- Costs are still paid even if effects are canceled.
"""

TERM_IDS = ["ABILITY", "ACTION", "INTERRUPT", "RESPONSE", "FORCED", "TRIGGERED_ABILITY",
             "RESOURCE_ABILITY", "SPECIAL", "LABELED_ABILITY", "INITIATING_ABILITIES",
             "SIMULTANEOUS_RESOLUTION", "TIMING", "TRIGGERING_CONDITION",
             "REPLACEMENT_EFFECT", "CANCEL", "DELAYED_EFFECT", "LASTING_EFFECTS"]

OUTPUT_FILE = "rules_ability_timing.json"

def run(dry_run: bool = False):
    return run_pass(6, SYSTEM_PROMPT, TERM_IDS, OUTPUT_FILE, dry_run=dry_run)

if __name__ == "__main__":
    run(dry_run="--dry-run" in sys.argv)
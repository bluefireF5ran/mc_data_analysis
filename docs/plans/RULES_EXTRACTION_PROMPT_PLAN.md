# Marvel Champions Rules Extraction — Prompt Plan (v2)
## Purpose
This document defines a structured, multi-stage prompt plan for extracting Marvel Champions
LCG rules from the official Rules Reference (v1.7) so that LLM agents can reason about
game state, legal actions, timing windows, and card interactions with high fidelity.

The extraction is **not** a single prompt. It is a pipeline of **10 focused prompt passes**,
each producing a well-typed JSON artefact that subsequent prompts build on.
The final output is a `rules_knowledge_base.json` that agents can load as structured context.

**Passes 1–9 are LLM calls, not Python parsers.** The Python infrastructure only handles
file I/O, term selection, and JSON validation. The actual extraction work is done by the
LLM given the rules text and the system prompt defined in each pass below.

---

## Source Materials

| File | Role | Structure |
|------|------|-----------|
| `data/rulebooks/mc_rulesreference_v17-compressed.pdf` | Canonical source | — |
| `data/extracted_rules_v17.json` | Raw PDF extraction | `{sections: [...], keywords: [...], faqs: [...], examples: [...]}` |
| `data/processed/rules_glossary_v17.json` | **Primary source for all passes** | `dict[str, str]` — 260 terms, keys are display names (e.g. `"ROUND OVERVIEW"`), values are full rule text |

### Glossary Structure
`rules_glossary_v17.json` is a flat Python dict.  Keys use the exact display name from the
rulebook (spaces, not underscores; parentheses preserved).  Example keys:
```
"ROUND OVERVIEW"
"ATTACK (ENEMY ACTIVATION)"
"SETUP (KEYWORD)"
"SETUP (TRIGGERED ABILITY)"
"TEAM-UP"
"TEAMWORK ( TRAIT )"
```
Pass 0 converts these keys into `UPPER_SNAKE_CASE` IDs that all later passes reference.

### FAQ Source
The `extracted_rules_v17.json` file contains per-set FAQ entries under keys like
`"CORE SET"`, `"GREEN GOBLIN SCENARIO PACK"`, etc. Pass 9 should include these alongside
the glossary entries.

---

## Design Principles
1. **One concern per prompt.** Each pass targets one rule domain. Overlap is explicit.
2. **Closed-world assumption.** Agents must not invent rules. Every statement must cite a
   source section or glossary term.
3. **Structured output.** Every pass emits JSON with a fixed schema. No free prose in the
   data layer (prose belongs only in `description` fields).
4. **Dependency chain.** Later passes reference artefacts produced by earlier passes.
5. **Edge-case first.** Edge cases, exceptions, and FAQs are first-class entries, not
   footnotes.

---

## Pass Overview

```
Pass 0  Preprocessing & Deduplication
Pass 1  Game Structure & Round Flow
Pass 2  Player Turn Actions
Pass 3  Villain Phase & Enemy Activations
Pass 4  Card Types Catalogue
Pass 5  Keywords Reference
Pass 6  Ability Types & Timing
Pass 7  Status Cards & Tokens
Pass 8  Win / Loss Conditions
Pass 9  Rules Interactions & Edge Cases
Pass 10 Knowledge Base Synthesis
```

---

## Pass 0 — Glossary Normalization (Python only, no LLM)
**Goal:** Convert `rules_glossary_v17.json` into a schema-consistent array that all later
passes use as their term lookup.  No LLM call required.

### Input
`data/processed/rules_glossary_v17.json` — dict with 260 entries, keys = display names.

### Implementation (Python)
```python
import json, re
from pathlib import Path

def display_to_id(key: str) -> str:
    """'ATTACK (ENEMY ACTIVATION)' → 'ATTACK_ENEMY_ACTIVATION'"""
    s = re.sub(r"[^A-Z0-9 ]", "", key.upper())
    return re.sub(r"\s+", "_", s.strip())

def extract_see_also(text: str) -> list[str]:
    """Parse 'See also: Ally, Activation, ...' lines."""
    m = re.search(r"See also:(.*?)(?:\n|$)", text, re.IGNORECASE)
    if not m:
        return []
    return [t.strip() for t in m.group(1).split(",") if t.strip()]

glossary = json.load(open("data/processed/rules_glossary_v17.json", encoding="utf-8"))
output = []
for display_name, raw_text in glossary.items():
    output.append({
        "id":       display_to_id(display_name),
        "term":     display_name,
        "section":  "GLOSSARY",
        "raw_text": raw_text,
        "see_also": extract_see_also(raw_text)
    })

Path("data/processed/rules_clean.json").write_text(
    json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8"
)
```

### ID Conversion Reference
The display-name → ID mapping used throughout all later passes:

| Glossary key | Pass 0 id |
|---|---|
| `ROUND OVERVIEW` | `ROUND_OVERVIEW` |
| `ATTACK (ENEMY ACTIVATION)` | `ATTACK_ENEMY_ACTIVATION` |
| `ATTACK (PLAYER ABILITY TYPE)` | `ATTACK_PLAYER_ABILITY_TYPE` |
| `SCHEME (ENEMY ACTIVATION)` | `SCHEME_ENEMY_ACTIVATION` |
| `SCHEME (CARD TYPE)` | `SCHEME_CARD_TYPE` |
| `SETUP (KEYWORD)` | `SETUP_KEYWORD` |
| `SETUP (TRIGGERED ABILITY)` | `SETUP_TRIGGERED_ABILITY` |
| `TEAM-UP` | `TEAMUP` |
| `TEAMWORK ( TRAIT )` | `TEAMWORK_TRAIT` |
| `HINDER X` | `HINDER_X` |
| `INCITE X` | `INCITE_X` |
| `RETALIATE X` | `RETALIATE_X` |
| `VICTORY X` | `VICTORY_X` |
| `LINKED (CARD TITLE)` | `LINKED_CARD_TITLE` |
| `REQUIREMENT (RESOURCES)` | `REQUIREMENT_RESOURCES` |
| `IN PLAY AND OUT OF PLAY` | `IN_PLAY_AND_OUT_OF_PLAY` |
| `PLAY RESTRICTIONS AND  PERMISSIONS` | `PLAY_RESTRICTIONS_AND_PERMISSIONS` |

### Output
`data/processed/rules_clean.json`

---

## Pass 1 — Game Structure & Round Flow
**Goal:** Extract the complete turn sequence as a machine-readable state machine.

### Input
Pass 0 IDs from `rules_clean.json`:
`ROUND_OVERVIEW`, `ROUND_STRUCTURE`, `PLAYER_PHASE`, `END_OF_PLAYER_PHASE`,
`VILLAIN_PHASE`, `PLAYER_TURN`, `FIRST_PLAYER`

### System Prompt
```
You are a game rules formaliser. Using only the provided rule entries, produce a JSON
document that models the Marvel Champions round as an ordered sequence of named phases.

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
```

### Output
`data/processed/rules_round_flow.json`

---

## Pass 2 — Player Turn Actions
**Goal:** Enumerate every legal action a player can take on their turn, with all costs and
restrictions.

### Input
Pass 0 IDs: `PLAYER_TURN`, `PLAYING_CARDS`, `ACTION`, `BASIC_POWER`, `ATK`, `THW`,
`DEF`, `REC`, `IDENTITY`, `ALLY`, `ALLY_LIMIT`, `INITIATING_ABILITIES`,
`PLAY_RESTRICTIONS_AND_PERMISSIONS`, `FORCED`

### System Prompt
```
You are a game rules formaliser. Produce a JSON array of every distinct action a player
can take during their player turn in Marvel Champions.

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
```

### Output
`data/processed/rules_player_actions.json`

---

## Pass 3 — Villain Phase & Enemy Activations
**Goal:** Formalise the villain phase as a step-by-step procedure, including attack and
scheme activation sub-procedures, boost card resolution, and the deal/reveal sequence.

### Input
Pass 0 IDs: `VILLAIN_PHASE`, `ACTIVATION`, `ENEMY_ACTIVATION`, `ATTACK_ENEMY_ACTIVATION`,
`SCHEME_ENEMY_ACTIVATION`, `ENEMY_ATTACKS`, `ENEMY_SCHEMES`, `ICONS`, `REVEAL`,
`ENCOUNTER_DECK`, `ACCELERATION_TOKEN`, `SURGE`, `VILLAINOUS`, `BOOST_BOOST_ICON`

> Note: Boost icon rules are in the `ICONS` entry and `ATTACK_ENEMY_ACTIVATION` entry.
> There is no standalone `BOOST_BOOST_ICON` term; use `ICONS` for icon definitions.

### System Prompt
```
You are a game rules formaliser. Produce a JSON document containing:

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
```

### Output
`data/processed/rules_villain_phase.json`

---

## Pass 4 — Card Types Catalogue
**Goal:** Produce a complete type-system reference for all 15 card types, detailing their
play rules, zones, and what happens when they enter/leave play.

### Input
Pass 0 IDs: `CARD_TYPES`, `ALLY`, `EVENT`, `IDENTITY`, `PLAYER_SIDE_SCHEME`,
`RESOURCE_CARD`, `SUPPORT`, `UPGRADE`, `ATTACHMENT`, `ENVIRONMENT`, `MAIN_SCHEME`,
`MINION`, `OBLIGATION`, `SIDE_SCHEME`, `TREACHERY`, `IN_PLAY_AND_OUT_OF_PLAY`,
`ENTERS_PLAY`, `LEAVES_PLAY`, `DOUBLE_SIDED_CARD`, `PLAYER_CARD`, `ENCOUNTER_CARD`,
`VICTORY_DISPLAY`

> Note: The glossary has `SCHEME_CARD_TYPE` (not `MAIN_SCHEME`) for the scheme card type
> entry; use both `MAIN_SCHEME` (the game element) and `SCHEME_CARD_TYPE` for card type.

### System Prompt
```
You are a game rules formaliser. Produce a JSON array with one entry per card type.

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
```

### Output
`data/processed/rules_card_types.json`

---

## Pass 5 — Keywords Reference
**Goal:** Produce a precise, query-friendly glossary of every keyword, with the exact
trigger condition, the mechanical effect, and any player-count / form / context modifiers.

### Input
Pass 0 IDs: `KEYWORDS`, `ALLIANCE`, `ASSAULT`, `GUARD`, `HINDER_X`, `INCITE_X`,
`LINKED_CARD_TITLE`, `OVERKILL`, `PATROL`, `PERIL`, `PERMANENT`, `PIERCING`,
`QUICKSTRIKE`, `RANGED`, `REQUIREMENT_RESOURCES`, `RESTRICTED`, `RETALIATE_X`,
`SETUP_KEYWORD`, `STALWART`, `STEADY`, `SURGE`, `TEAMUP`, `TEAMWORK_TRAIT`,
`TEMPORARY`, `TOUGHNESS`, `TOUGH`, `USES_X_TYPE` (use `COUNTER`), `VICTORY_X`,
`VILLAINOUS`

> Note: The glossary distinguishes `TOUGH` (the status card) from `TOUGHNESS` (the
> keyword). Both entries are needed for the Toughness keyword entry.

### System Prompt
```
You are a game rules formaliser. Produce a JSON array with one entry per keyword.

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
```

### Output
`data/processed/rules_keywords.json`

---

## Pass 6 — Ability Types & Timing
**Goal:** Formalise the full ability-type hierarchy with initiation rules, timing priority,
cancellation, and the "would" / replacement effect system.

### Input
Pass 0 IDs: `ABILITY`, `ACTION`, `INTERRUPT`, `RESPONSE`, `FORCED`, `TRIGGERED_ABILITY`,
`RESOURCE_ABILITY`, `SPECIAL`, `LABELED_ABILITY`, `INITIATING_ABILITIES`,
`SIMULTANEOUS_RESOLUTION`, `TIMING`, `TRIGGERING_CONDITION`, `REPLACEMENT_EFFECT`,
`CANCEL`, `DELAYED_EFFECT`, `LASTING_EFFECTS`

> Note: Constant ability rules are embedded within the `ABILITY` entry (not a separate
> term). The `TIMING` entry contains the 8-level simultaneous priority list.

### System Prompt
```
You are a game rules formaliser. Produce a JSON document with:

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
```

### Output
`data/processed/rules_ability_timing.json`

---

## Pass 7 — Status Cards & Tokens
**Goal:** Define every token and status card type: how they enter play, what they do, and
how they interact with damage, attacks, and abilities.

### Input
Pass 0 IDs: `STATUS_CARDS`, `TOUGH`, `TOUGHNESS`, `STEADY`, `STALWART`, `VULNERABLE`,
`DAMAGE`, `HIT_POINTS`, `REMAINING_HIT_POINTS`, `MAXIMUM_HIT_POINTS`, `COUNTER`,
`ACCELERATION_TOKEN`, `THREAT`, `TARGET_THREAT`, `COMPONENT_LIMITATIONS`,
`INDIRECT_DAMAGE`, `EXCESS_DAMAGE`, `PIERCING`

> Note: The glossary has no separate `STUN` or `CONFUSE` entries — these are covered under
> `STATUS_CARDS`. Include the full `STATUS_CARDS` entry as it covers stunned and confused.

### System Prompt
```
You are a game rules formaliser. Produce a JSON document with:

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
```

### Output
`data/processed/rules_status_tokens.json`

---

## Pass 8 — Win / Loss Conditions
**Goal:** List every win and loss condition, including alternate scenario conditions and
campaign-specific notes.

### Input
Pass 0 IDs: `WINNING_THE_GAME`, `VILLAIN_DEFEAT`, `MAIN_SCHEME`, `PLAYER_ELIMINATION`,
`ENCOUNTER_DECK`, `RUNNING_OUT_OF_CARDS`, `ROUND_STRUCTURE`

> Note: Include `RUNNING_OUT_OF_CARDS` — it contains the infinite loop / both-piles-empty
> rule. Also include FAQ entries from `extracted_rules_v17.json` under `"GENERAL QUESTIONS"`.

### System Prompt
```
You are a game rules formaliser. Produce a JSON document with:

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
```

### Output
`data/processed/rules_win_loss.json`

---

## Pass 9 — Rules Interactions & Edge Cases
**Goal:** Build an indexed list of known interaction rules, errata, FAQs, and non-obvious
rulings that commonly arise during play and agent decision-making.

### Input
All 260 entries from `rules_clean.json` (full glossary) **plus** the FAQ entries from
`extracted_rules_v17.json` under keys `"GENERAL QUESTIONS"`, `"CORE SET"`, and any
pack-specific keys relevant to the interaction.  Also include `THE_GRIM_RULE` and
`THE_GOLDEN_RULES`.

This pass is an **authoring + synthesis** task, not pure extraction. The LLM must reason
across multiple glossary entries to identify interactions. Supply the full text of each
relevant entry; do not summarise.

### System Prompt
```
You are a comprehensive rules analyst for Marvel Champions LCG. Review the full cleaned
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
```

### Output
`data/processed/rules_interactions.json`

---

## Pass 10 — Knowledge Base Synthesis
**Goal:** Combine all pass outputs into a single, agent-loadable knowledge base with fast
lookup by term, phase, action, keyword, or category.

### Input
All outputs from Passes 0–9.

### System Prompt
```
You are a knowledge base compiler. Merge the following JSON artefacts into a unified
rules knowledge base for Marvel Champions LCG v1.7.

The output format is:
{
  "version":  "1.7",
  "produced": "<ISO 8601 date>",
  "indices": {
    "by_term":     { "<term_id>": "<pass_and_entry_reference>" },
    "by_phase":    { "<phase_id>": ["<step_ids>"] },
    "by_keyword":  { "<keyword_id>": "<pass5_entry_reference>" },
    "by_category": { "<category>": ["<interaction_ids from pass9>"] }
  },
  "round_flow":       < Pass 1 output >,
  "player_actions":   < Pass 2 output >,
  "villain_phase":    < Pass 3 output >,
  "card_types":       < Pass 4 output >,
  "keywords":         < Pass 5 output >,
  "ability_timing":   < Pass 6 output >,
  "status_tokens":    < Pass 7 output >,
  "win_loss":         < Pass 8 output >,
  "interactions":     < Pass 9 output >,
  "glossary":         < Pass 0 output (cleaned terms) >
}

Validation rules to apply before emitting:
1. Every "source_term" value must exist as an "id" in the Pass 0 glossary.
2. Every "triggers_abilities" value must exist as a "type_id" in Pass 6.
3. The timing_priority_order in Pass 6 must have exactly 8 distinct priority levels.
4. Every keyword_id in Pass 5 must appear in the KEYWORDS entry of Pass 0.
5. Report any validation failures as a "validation_errors" array at the top level.
```

### Output
`data/processed/rules_knowledge_base.json`

---

## Agent Usage Guide

### Loading Context
An agent session should load the knowledge base at startup:
```python
import json
with open("data/processed/rules_knowledge_base.json") as f:
    KB = json.load(f)
```

### Answering Game State Questions
For questions about legal actions:
1. Look up current phase in `KB["round_flow"]`.
2. Check the active step's `triggers_abilities` to see what ability types are legal.
3. Cross-reference `KB["player_actions"]` for cost/restriction checks.

For questions about card interactions:
1. Look up each card's keywords in `KB["keywords"]`.
2. Look up the ability type in `KB["ability_timing"]`.
3. Check `KB["interactions"]` for known edge-case rulings.

For timing disputes:
1. Find the triggering condition in `KB["ability_timing"]["timing_priority_order"]`.
2. Forced always before non-forced. Interrupt before Response.
3. First player decides order within the same priority tier.

### Recommended System Prompt Fragment for Game-Playing Agents
```
You are playing Marvel Champions LCG. All rulings derive from the rules knowledge base
(rules_knowledge_base.json, v1.7). Golden Rule: card text overrides rulebook; rulebook
overrides Learn to Play. Grim Rule: when in doubt, choose the worst outcome for the
players. Never invent rules; always cite a source_term or interaction_id when ruling on
a disputed situation.
```

---

## LLM Execution Model

Each pass (1–9) is executed by:
1. Loading the specified Pass 0 IDs from `rules_clean.json`
2. Formatting their `raw_text` as the user message
3. Sending the pass system prompt as the LLM system message
4. Parsing the JSON response and saving it

### Python Pass Executor
```python
# scripts/maintenance/run_llm_pass.py
import json
from pathlib import Path

# Set ANTHROPIC_API_KEY or OPENAI_API_KEY in environment before running.

GLOSSARY = None  # Loaded on first call

def load_glossary() -> dict:
    global GLOSSARY
    if GLOSSARY is None:
        entries = json.loads(Path("data/processed/rules_clean.json").read_text(encoding="utf-8"))
        GLOSSARY = {e["id"]: e for e in entries}
    return GLOSSARY

def build_context(term_ids: list[str]) -> str:
    """Format selected glossary entries as rules context for the LLM."""
    glossary = load_glossary()
    lines = []
    for tid in term_ids:
        entry = glossary.get(tid)
        if entry is None:
            raise ValueError(f"Term '{tid}' not found in rules_clean.json. "
                             f"Check Pass 0 ID conversion table.")
        lines.append(f"### {entry['term']}\n{entry['raw_text']}\n")
    return "\n".join(lines)

def run_pass(pass_num: int, system_prompt: str, term_ids: list[str],
             output_path: str, llm_client=None) -> dict:
    """
    Run one extraction pass.
    llm_client: an Anthropic or OpenAI client.  If None, prints prompt to stdout.
    """
    context = build_context(term_ids)
    user_message = (
        "Use only the following rules entries to produce the requested JSON output.\n"
        "Do NOT invent rules. Every field must trace to the provided text.\n"
        "Output valid JSON only — no prose before or after the JSON block.\n\n"
        f"{context}"
    )

    if llm_client is None:
        print(f"=== PASS {pass_num} SYSTEM PROMPT ===")
        print(system_prompt)
        print(f"\n=== PASS {pass_num} USER MESSAGE (first 500 chars) ===")
        print(user_message[:500])
        return {}

    # Anthropic example:
    response = llm_client.messages.create(
        model="claude-opus-4-5",
        max_tokens=8192,
        system=system_prompt,
        messages=[{"role": "user", "content": user_message}]
    )
    text = response.content[0].text

    # Strip markdown code fences if present
    if text.strip().startswith("```"):
        text = "\n".join(text.strip().split("\n")[1:-1])

    result = json.loads(text)
    Path(output_path).write_text(json.dumps(result, indent=2, ensure_ascii=False),
                                  encoding="utf-8")
    print(f"Pass {pass_num} → {output_path}")
    return result
```

### Term ID List per Pass
These are the exact IDs to pass to `build_context()` for each pass.

**Pass 1 — Round Flow**
```python
["ROUND_OVERVIEW", "ROUND_STRUCTURE", "PLAYER_PHASE", "END_OF_PLAYER_PHASE",
 "VILLAIN_PHASE", "PLAYER_TURN", "FIRST_PLAYER"]
```

**Pass 2 — Player Actions**
```python
["PLAYER_TURN", "PLAYING_CARDS", "ACTION", "BASIC_POWER", "ATK", "THW", "DEF", "REC",
 "IDENTITY", "ALLY", "ALLY_LIMIT", "INITIATING_ABILITIES",
 "PLAY_RESTRICTIONS_AND_PERMISSIONS", "FORCED"]
```

**Pass 3 — Villain Phase**
```python
["VILLAIN_PHASE", "ACTIVATION", "ENEMY_ACTIVATION", "ATTACK_ENEMY_ACTIVATION",
 "SCHEME_ENEMY_ACTIVATION", "ENEMY_ATTACKS", "ENEMY_SCHEMES", "ICONS", "REVEAL",
 "ENCOUNTER_DECK", "ACCELERATION_TOKEN", "SURGE", "VILLAINOUS"]
```

**Pass 4 — Card Types**
```python
["CARD_TYPES", "ALLY", "EVENT", "IDENTITY", "PLAYER_SIDE_SCHEME", "RESOURCE_CARD",
 "SUPPORT", "UPGRADE", "ATTACHMENT", "ENVIRONMENT", "MAIN_SCHEME", "SCHEME_CARD_TYPE",
 "MINION", "OBLIGATION", "SIDE_SCHEME", "TREACHERY",
 "IN_PLAY_AND_OUT_OF_PLAY", "ENTERS_PLAY", "LEAVES_PLAY",
 "DOUBLE_SIDED_CARD", "PLAYER_CARD", "ENCOUNTER_CARD", "VICTORY_DISPLAY"]
```

**Pass 5 — Keywords**
```python
["KEYWORDS", "ALLIANCE", "ASSAULT", "GUARD", "HINDER_X", "INCITE_X",
 "LINKED_CARD_TITLE", "OVERKILL", "PATROL", "PERIL", "PERMANENT", "PIERCING",
 "QUICKSTRIKE", "RANGED", "REQUIREMENT_RESOURCES", "RESTRICTED", "RETALIATE_X",
 "SETUP_KEYWORD", "STALWART", "STEADY", "SURGE", "TEAMUP", "TEAMWORK_TRAIT",
 "TEMPORARY", "TOUGHNESS", "TOUGH", "VICTORY_X", "VILLAINOUS"]
```

**Pass 6 — Ability Timing**
```python
["ABILITY", "ACTION", "INTERRUPT", "RESPONSE", "FORCED", "TRIGGERED_ABILITY",
 "RESOURCE_ABILITY", "SPECIAL", "LABELED_ABILITY", "INITIATING_ABILITIES",
 "SIMULTANEOUS_RESOLUTION", "TIMING", "TRIGGERING_CONDITION",
 "REPLACEMENT_EFFECT", "CANCEL", "DELAYED_EFFECT", "LASTING_EFFECTS"]
```

**Pass 7 — Status Tokens**
```python
["STATUS_CARDS", "TOUGH", "TOUGHNESS", "STEADY", "STALWART", "VULNERABLE",
 "DAMAGE", "HIT_POINTS", "REMAINING_HIT_POINTS", "MAXIMUM_HIT_POINTS",
 "COUNTER", "ACCELERATION_TOKEN", "THREAT", "TARGET_THREAT",
 "COMPONENT_LIMITATIONS", "INDIRECT_DAMAGE", "EXCESS_DAMAGE", "PIERCING"]
```

**Pass 8 — Win/Loss**
```python
["WINNING_THE_GAME", "VILLAIN_DEFEAT", "MAIN_SCHEME", "PLAYER_ELIMINATION",
 "ENCOUNTER_DECK", "RUNNING_OUT_OF_CARDS", "ROUND_STRUCTURE"]
```

**Pass 9 — Interactions**
Use the full glossary (all 260 entries). Load as:
```python
all_ids = list(load_glossary().keys())
context = build_context(all_ids)
# Note: This will be ~100K tokens. Use a large-context model (claude-opus, gpt-4o).
# Alternatively split: run once per interaction category with a targeted subset.
```

### API Key Setup
```powershell
$env:ANTHROPIC_API_KEY = "sk-ant-..."
# OR
$env:OPENAI_API_KEY = "sk-..."
```

### Quick Test Without API (dry run)
```python
run_pass(1, PASS_1_SYSTEM_PROMPT, pass_1_term_ids, "data/processed/rules_round_flow.json",
         llm_client=None)  # prints prompt to stdout instead of calling API
```

---

## Implementation Notes

### Running the Pipeline

**Pass 0** (Python only — no API key needed):
```powershell
python -m scripts.maintenance.run_rules_pass --pass 0
```

**Passes 1–9** (require an LLM API key):
```powershell
$env:ANTHROPIC_API_KEY = "sk-ant-..."
python -m scripts.maintenance.run_llm_pass --pass 1
# ... etc.
python -m scripts.maintenance.run_llm_pass --pass 9
```

**Pass 10** (Python synthesis — no API key needed):
```powershell
python -m scripts.maintenance.run_rules_pass --pass 10
```

Or the full pipeline (runs 0 first, then 1-9 sequentially, then 10):
```powershell
python -m scripts.maintenance.run_rules_pipeline
```

### Critical Implementation Requirements

1. **Pass 0 must run before any other pass.** All passes look up IDs by the normalized
   key produced by Pass 0. If Pass 0 is skipped or wrong, every other pass returns empty.

2. **The Python scripts must NOT contain hardcoded rules rulings.** Pass 9 hardcoding a
   list of interaction rulings in Python is the most dangerous antipattern — it produces
   wrong answers that look correct. All content must come from the LLM reading the actual
   rules text.

3. **Validate JSON before saving.** Each pass output must parse as valid JSON and contain
   at least the required top-level keys before writing to disk.

4. **Test with a dry run first.** Set `llm_client=None` to print the prompt to stdout and
   verify the context contains the expected rules text before making API calls.

### Why Python Parsing Won't Work

The glossary entries have complex, paragraph-form rule text. Python regex cannot reliably
extract semantic structure like "trigger condition", "stacking behavior", or "context
modifiers" — the boundaries and vocabulary vary per entry. Only an LLM can read
"Piercing: When an attack with the piercing keyword would deal damage to a character with
a tough status card, the tough status card is discarded before damage is dealt." and
correctly extract `trigger = "attack_deals_damage"`, `effect = "discard_tough_before_damage"`.

A previous attempt to implement this pipeline with Python parsers resulted in a knowledge
base with **0 phases, 0 keywords, 0 interactions** despite "11/11 tests passing" (tests
only checked file existence).

---

## Coverage Checklist
The final knowledge base must cover at minimum:

- [x] Full 10-step round structure
- [x] All 5 player turn action categories
- [x] Full villain phase 6-step procedure
- [x] Attack activation sub-procedure (5 steps + post-attack windows)
- [x] Scheme activation sub-procedure
- [x] Reveal procedure for all 8 encounter card types
- [x] All 15 card types with enter/leave play rules
- [x] All 28 keywords (as indexed in Rules Reference v1.7)
- [x] All 6 ability types (Constant, Action, Interrupt, Response, Resource, Special)
- [x] Forced modifier rules
- [x] 8-tier timing priority order
- [x] Initiation checklist (7 steps)
- [x] Replacement effect / cancel / "would" system
- [x] 3 status card types (Stunned, Confused, Tough)
- [x] 4 token types (Damage, Threat, Acceleration, All-Purpose Counter)
- [x] 10-step damage resolution order
- [x] All win and loss conditions (including infinite acceleration loop)
- [x] Villain stage transition rules
- [x] Player elimination 5-step procedure
- [x] Minimum 30 interaction/edge-case entries

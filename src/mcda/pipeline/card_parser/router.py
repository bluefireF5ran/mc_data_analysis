"""
router.py — Multi-tier LLM routing for card text → Interlingua parsing.

Routing logic:
  Tier 1 (fast/cheap):  glm-4.7-flash or similar — handles simple cards.
  Tier 2 (capable):     kimi-k2.5 or similar — handles complex/nested effects.
  Tier 3 (fallback):    Flag is_complex_exception=True for human review.

Complexity signals that trigger tier escalation:
  - "Choose" / "Choose one" — modal effects
  - "Interrupt" / "When ... would" — timing windows
  - Nested / conditional effects
  - Multiple unrelated effects on one card
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Optional

from mcda.pipeline.card_parser.schema import (
    AtomicEffect,
    CardInterlingua,
    CardMetadata,
    CardType,
    EffectType,
    ResourceAffinity,
    Target,
    Trigger,
)

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[4]  # mc_data_analysis/
LLM_SETTINGS_PATH = ROOT / "config" / "llm_settings.json"
RULES_DIR = ROOT / "data" / "processed"

# Complexity keywords that bump a card to tier 2
_COMPLEXITY_SIGNALS = re.compile(
    r"\b(choose (one|up to|any number)|interrupt|when .+ would|"
    r"instead of|if you|for each|a number of|"
    r"either|or both|max (of |)\d|up to \d)\b",
    re.IGNORECASE,
)

# Tier 1: FREE model (unlimited requests)
_TIER1_CONFIG = {
    "model_key": "_tier1_model",
    "default_model": "glm-4.7-flash",
    "max_tokens": 4096,
}

# Tier 2: PAID model (budget-limited) — cheapest capable option
_TIER2_CONFIG = {
    "model_key": "_tier2_model",
    "default_model": "deepseek-v3.2",
    "max_tokens": 8192,
}

# Tier 2 retries before escalating (saves paid credits)
_FREE_RETRIES = 1  # retry free model once on transient failure


# ---------------------------------------------------------------------------
# LLM system prompt
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """\
You are a Marvel Champions LCG card formalizer. Given a card's raw text, produce \
a JSON object matching this exact schema:

{
  "name": "<string>",
  "card_type": "ally|event|upgrade|support|resource|hero",
  "cost": <int>,
  "resources": ["energy", "mental", "physical", "wild"],
  "traits": ["<trait strings>"],
  "effects": [
    {
      "effect_type": "<see list below>",
      "value": <int>,
      "target": "<see list below>",
      "trigger": "<see list below>",
      "condition": "<optional free-text describing when/how>",
      "is_aoe": <bool>,
      "is_conditional": <bool>,
      "is_piercing": <bool>,
      "is_overkill": <bool>,
      "notes": "<optional>"
    }
  ],
  "is_complex_exception": <bool>,
  "parse_confidence": <float 0-1>
}

Allowed effect_type values:
  damage, thwart, heal, block, stun, confuse, tough, draw, resource,
  search, ready, cost_reduction, stat_boost, hp_boost, hand_size_boost,
  ally_limit_boost, minion_spawn, side_scheme_spawn, retaliate, overkill,
  piercing, status_remove, cancel, extra_activation, discard, attach,
  play_from_outside, remove_from_game, recursion, move_threat,
  self_damage, scout, other

Allowed target values:
  villain, minion, each_enemy, hero, ally, self, scheme, main_scheme,
  side_scheme, encounter_card, encounter_deck, player, all_players,
  discard_pile, hand

Allowed trigger values:
  play, action, response, interrupt, forced_response, constant,
  enters_play, leaves_play, hero_action, alter_ego_action,
  alter_ego_response

CRITICAL PARSING RULES:

1. KEYWORD RECOGNITION — These are NOT "other", they are specific effects:
   - "Toughness" → tough, value=1, trigger=enters_play
   - "Steady" → note it in traits only (not an effect)
   - "Peril" / "Surge" → note in traits only
   - "Quickstrike" → damage with trigger=enters_play
   - "Retaliate X" → retaliate, value=X

2. TRIGGER TYPES — Match the card text carefully:
   - "<b>Action</b>: ..." → trigger=action
   - "<b>Hero Action</b> ..." → trigger=hero_action
   - "<b>Alter-Ego Action</b> ..." → trigger=alter_ego_action
   - "<b>Response</b>: After X ..." → trigger=response
   - "<b>Hero Response</b> ..." → trigger=response
   - "<b>Alter-Ego Response</b> ..." → trigger=alter_ego_response
   - "<b>Forced Response</b>: ..." → trigger=forced_response
   - "You get +N ..." / passive abilities → trigger=constant
   - "After X enters play ..." → trigger=enters_play

3. STATIC BOOSTS — Use the right effect_type:
   - "+N hit points" / "+N HP" → hp_boost, value=N
   - "+N hand size" → hand_size_boost, value=N
   - "+N ATK/THW/DEF/REC" → stat_boost, value=N, condition="ATK" or "THW" etc.
   - "increase ally limit by N" → ally_limit_boost, value=N
   - "give X a tough status card" / "X gains tough" → tough, value=1
     (NOT stat_boost — tough is a status effect, not a stat increase)

4. RESOURCE GENERATION — "Exhaust X → generate a [wild] resource":
   → resource, value=1, trigger=action, notes="generates wild"

5. SELF-HARM — "take N damage" / "deal N damage to your hero":
   → self_damage, value=N (this is NEGATIVE to the player)

6. VARIABLE DAMAGE — "Deal X damage where X is ...":
   → damage, value=0, condition="X = <variable description>", is_conditional=true

6b. VARIABLE THWART/STAT — "Remove threat equal to ..." / "gets +N for each ...":
   → Use value=0 with is_conditional=true and condition describing the variable.
   Example: "Remove threat equal to the number of growth counters" → \
thwart(0, is_conditional=true, condition="= number of growth counters")

7. CONDITIONAL BOOSTS — "Deal 4 damage (7 instead if ...)":
   → damage, value=4, is_conditional=true, condition="7 instead if ..."

8. LOOK/SCOUT — "look at the top N cards of the encounter deck":
   → scout, value=N, target=encounter_deck

9. PLAY FROM OUTSIDE HAND — "play X as if it were in your hand" / \
   "attach X from discard":
   → play_from_outside or attach

10. REMOVE FROM GAME — "remove this card from the game":
    → remove_from_game, value=1, target=self

11. DISCARD AS COST — "You may discard this card to ...":
    → The discard is a cost (notes), the effect after "to" is the main effect.

12. ALLY STATS — For ally cards, do NOT include ATK/THW/HP as effects. \
    Those are base stats. Only extract TEXT effects.

13. SCOUT + THREAT — "Look at top 3 encounter deck. For each treachery, \
    remove 1 threat":
    → Two effects: scout(3, encounter_deck) + \
      thwart(1, scheme, is_conditional=true, condition="per treachery found")

14. TRAIT RESTRICTIONS — "Play only if you have the [[X]] trait":
    → Not an effect. Put the restriction in traits or notes.

15. MULTI-EFFECT CARDS — Split each distinct effect into its own entry:
    - "Remove 1 threat. You may discard this card to confuse an enemy."
      → thwart(1) + confuse(1, is_conditional=true, condition="discard this card")

EXAMPLES:

Example 1 (Ally with Toughness):
  Input: "Name: Pandapool\\nType: ally\\nCost: 4\\nText: Toughness."
  Output:
  {"name":"Pandapool","card_type":"ally","cost":4,"resources":[],\
"traits":["Deadpool Corps"],"effects":[{"effect_type":"tough","value":1,\
"target":"self","trigger":"enters_play","condition":null,"is_aoe":false,\
"is_conditional":false,"is_piercing":false,"is_overkill":false,\
"notes":"Toughness keyword"}],"is_complex_exception":false,\
"parse_confidence":1.0}

Example 2 (Upgrade with +HP):
  Input: "Name: Thor's Helmet\\nType: upgrade\\nCost: 2\\nText: You get +5 hit points."
  Output:
  {"name":"Thor's Helmet","card_type":"upgrade","cost":2,"resources":[],\
"traits":["Asgard","Armor"],"effects":[{"effect_type":"hp_boost","value":5,\
"target":"self","trigger":"constant","condition":null,"is_aoe":false,\
"is_conditional":false,"is_piercing":false,"is_overkill":false,"notes":null}],\
"is_complex_exception":false,"parse_confidence":1.0}

Example 3 (Support with resource generation):
  Input: "Name: Quincarrier\\nType: support\\nCost: 3\\nTraits: Avenger. Vehicle\\n\
Text: Play only if your identity has the [[Avenger]] trait.\\n<b>Resource</b>: \
Exhaust Quincarrier → generate a [wild] resource."
  Output:
  {"name":"Quincarrier","card_type":"support","cost":3,"resources":[],\
"traits":["Avenger","Vehicle"],"effects":[{"effect_type":"resource","value":1,\
"target":"self","trigger":"action","condition":null,"is_aoe":false,\
"is_conditional":false,"is_piercing":false,"is_overkill":false,\
"notes":"generates wild resource"}],"is_complex_exception":false,\
"parse_confidence":1.0}

Example 4 (Event with variable damage and self-harm):
  Input: "Name: This Card is Fire\\nType: event\\nCost: 3\\n\
Text: <b>Forced Response</b>: After your turn ends, if this card is in your \
hand, take 1 damage.\\n<b>Hero Action</b> <i>(attack)</i>: Deal X damage to \
an enemy. X is the amount of damage you have sustained."
  Output:
  {"name":"This Card is Fire","card_type":"event","cost":3,"resources":[],\
"traits":["Attack"],"effects":[{"effect_type":"self_damage","value":1,\
"target":"self","trigger":"forced_response","condition":"after turn ends, in \
hand","is_aoe":false,"is_conditional":true,"is_piercing":false,\
"is_overkill":false,"notes":"penalty"},{"effect_type":"damage","value":0,\
"target":"villain","trigger":"hero_action","condition":"X = damage sustained",\
"is_aoe":false,"is_conditional":true,"is_piercing":false,"is_overkill":false,\
"notes":"variable damage"}],"is_complex_exception":false,"parse_confidence":0.9}

Example 5 (Upgrade with conditional enhanced damage):
  Input: "Name: Waylay\\nType: event\\nCost: 3\\nText: <b>Hero Response</b> \
<i>(attack)</i>: After your hero thwarts, deal 4 damage to an enemy (7 damage \
instead if that thwart removed the last threat from a scheme)."
  Output:
  {"name":"Waylay","card_type":"event","cost":3,"resources":[],\
"traits":["Attack"],"effects":[{"effect_type":"damage","value":4,\
"target":"villain","trigger":"response","condition":"after hero thwarts; 7 \
instead if last threat removed","is_aoe":false,"is_conditional":true,\
"is_piercing":false,"is_overkill":false,"notes":null}],\
"is_complex_exception":false,"parse_confidence":1.0}

Example 6 (Upgrade with spend-resources cost):
  Input: "Name: Heroic Intervention\\nType: upgrade\\nCost: 0\\nText: \
<b>Hero Action</b> <i>(thwart)</i>: Spend 3 resources of any type → remove 5 \
threat from among schemes in play. You gain a tough status card. Remove this \
card from the game and the campaign pool."
  Output:
  {"name":"Heroic Intervention","card_type":"upgrade","cost":0,"resources":[],\
"traits":["Skill"],"effects":[{"effect_type":"thwart","value":5,\
"target":"scheme","trigger":"hero_action","condition":"spend 3 resources",\
"is_aoe":false,"is_conditional":false,"is_piercing":false,"is_overkill":false,\
"notes":"cost: spend 3 resources"},{"effect_type":"tough","value":1,\
"target":"self","trigger":"hero_action","condition":null,"is_aoe":false,\
"is_conditional":false,"is_piercing":false,"is_overkill":false,"notes":null},\
{"effect_type":"remove_from_game","value":1,"target":"self",\
"trigger":"hero_action","condition":null,"is_aoe":false,"is_conditional":false,\
"is_piercing":false,"is_overkill":false,"notes":"one-time use"}],\
"is_complex_exception":false,"parse_confidence":0.9}

Example 7 (Conditional value boost in parentheses):
  Input: "Name: Waylay\\nType: event\\nCost: 3\\nTraits: Attack\\nText: \
<b>Hero Response</b> <i>(attack)</i>: After your hero thwarts, deal 4 damage \
to an enemy (7 damage instead if that thwart removed the last threat from a \
scheme)."
  Output:
  {"name":"Waylay","card_type":"event","cost":3,"resources":[],\
"traits":["Attack"],"effects":[{"effect_type":"damage","value":4,\
"target":"villain","trigger":"response","condition":"after hero thwarts; 7 \
instead if last threat removed from scheme","is_aoe":false,\
"is_conditional":true,"is_piercing":false,"is_overkill":false,"notes":null}],\
"is_complex_exception":false,"parse_confidence":1.0}

Example 8 (Modal choose with bullet points):
  Input: "Name: Plot Convenience\\nType: support\\nCost: 2\\nText: \
<b>Action</b>: Exhaust Plot Convenience → choose:\\n• Attach 1 aspect card \
from your hand facedown here (to a maximum of 3).\\n• Add 1 card attached \
facedown here to your hand.\\nAny player may trigger this ability."
  Output:
  {"name":"Plot Convenience","card_type":"support","cost":2,"resources":[],\
"traits":[],"effects":[{"effect_type":"attach","value":1,"target":"self",\
"trigger":"action","condition":"attach aspect card from hand; max 3",\
"is_aoe":false,"is_conditional":false,"is_piercing":false,"is_overkill":false,\
"notes":"modal option 1"},{"effect_type":"draw","value":1,"target":"player",\
"trigger":"action","condition":"retrieve attached card to hand",\
"is_aoe":false,"is_conditional":false,"is_piercing":false,"is_overkill":false,\
"notes":"modal option 2"}],"is_complex_exception":false,"parse_confidence":0.9}

Example 9 (Form-conditional with different effects per form):
  Input: "Name: Wasp\\nType: ally\\nCost: 3\\nTraits: Champion\\nText: \
Play only if your identity has the [[Champion]] trait. Wasp ignores threat \
on schemes with a crisis icon.\\n<b>Hero Response:</b> After Wasp enters \
play, deal 2 damage to an enemy if you are in [[Giant]] hero form or remove \
2 threat from a scheme if you are in [[Tiny]] hero form."
  Output:
  {"name":"Wasp","card_type":"ally","cost":3,"resources":[],\
"traits":["Champion"],"effects":[{"effect_type":"damage","value":2,\
"target":"villain","trigger":"enters_play","condition":"if in Giant hero \
form","is_aoe":false,"is_conditional":true,"is_piercing":false,\
"is_overkill":false,"notes":"Giant form option"},{"effect_type":"thwart",\
"value":2,"target":"scheme","trigger":"enters_play","condition":"if in Tiny \
hero form","is_aoe":false,"is_conditional":true,"is_piercing":false,\
"is_overkill":false,"notes":"Tiny form option"}],\
"is_complex_exception":false,"parse_confidence":0.9}

Example 10 (Ally with exhaust-to-attack action):
  Input: "Name: Jubilee\\nType: ally\\nCost: 2\\nText: <b>Action</b>: Exhaust \
Jubilee and spend a [energy] resource → deal 2 damage to an enemy."
  Output:
  {"name":"Jubilee","card_type":"ally","cost":2,"resources":[],\
"traits":[],"effects":[{"effect_type":"damage","value":2,"target":"villain",\
"trigger":"action","condition":"exhaust and spend energy resource",\
"is_aoe":false,"is_conditional":false,"is_piercing":false,"is_overkill":false,\
"notes":"ally exhaust action"}],"is_complex_exception":false,\
"parse_confidence":1.0}

Example 11 (Damage with enhanced value in parentheses — CRITICAL):
  Input: "Name: Waylay\\nType: event\\nCost: 3\\nTraits: Attack\\nText: \
<b>Hero Response</b> <i>(attack)</i>: After your hero thwarts, deal 4 damage \
to an enemy (7 damage instead if that thwart removed the last threat from a \
scheme)."
  Output:
  {"name":"Waylay","card_type":"event","cost":3,"resources":[],\
"traits":["Attack"],"effects":[{"effect_type":"damage","value":4,\
"target":"villain","trigger":"response","condition":"after hero thwarts; 7 \
instead if last threat removed from scheme","is_aoe":false,\
"is_conditional":true,"is_piercing":false,"is_overkill":false,"notes":null}],\
"is_complex_exception":false,"parse_confidence":1.0}

IMPORTANT — Enhanced values in parentheses like "(7 instead if X)" MUST be \
captured in the condition field with is_conditional=true. The base value goes \
in "value", the enhanced scenario goes in "condition".

Example 12 (Give tough status card — NOT stat_boost):
  Input: "Name: Patriot\\nType: ally\\nCost: 3\\nText: <b>Response</b>: \
After you engage a minion, give Patriot a tough status card."
  Output:
  {"name":"Patriot","card_type":"ally","cost":3,"resources":[],\
"traits":[],"effects":[{"effect_type":"tough","value":1,"target":"self",\
"trigger":"response","condition":"after you engage a minion",\
"is_aoe":false,"is_conditional":false,"is_piercing":false,"is_overkill":false,\
"notes":null}],"is_complex_exception":false,"parse_confidence":1.0}

Example 13 (Modal choose — "either A or B" means ONE of the two):
  Input: "Name: Project Rebirth 2.0\\nType: support\\nCost: 1\\nText: \
<b>Alter-Ego Action</b>: Exhaust Project Rebirth 2.0 → choose to either \
draw 1 card or heal 3 damage from Flash Thompson."
  Output:
  {"name":"Project Rebirth 2.0","card_type":"support","cost":1,"resources":[],\
"traits":[],"effects":[{"effect_type":"draw","value":1,"target":"player",\
"trigger":"alter_ego_action","condition":"modal: choose one — draw or heal",\
"is_aoe":false,"is_conditional":true,"is_piercing":false,"is_overkill":false,\
"notes":"modal option 1"},{"effect_type":"heal","value":3,"target":"hero",\
"trigger":"alter_ego_action","condition":"modal: choose one — draw or heal",\
"is_aoe":false,"is_conditional":true,"is_piercing":false,"is_overkill":false,\
"notes":"modal option 2"}],"is_complex_exception":false,"parse_confidence":1.0}

Example 14 (Cost reduction + ATK boost + keyword grants):
  Input: "Name: Knife Leap\\nType: event\\nCost: 3\\nText: Reduce the cost \
to play this card by 1 for each vengeance counter on Drax.\\n<b>Hero \
Interrupt</b>: When you make a basic attack, you get +5 ATK for that attack. \
That attack gains overkill and piercing."
  Output:
  {"name":"Knife Leap","card_type":"event","cost":3,"resources":[],\
"traits":[],"effects":[{"effect_type":"cost_reduction","value":1,\
"target":"self","trigger":"play","condition":"per vengeance counter on Drax",\
"is_aoe":false,"is_conditional":true,"is_piercing":false,"is_overkill":false,\
"notes":"variable cost reduction"},{"effect_type":"stat_boost","value":5,\
"target":"self","trigger":"interrupt","condition":"ATK for basic attack",\
"is_aoe":false,"is_conditional":false,"is_piercing":false,"is_overkill":false,\
"notes":null},{"effect_type":"overkill","value":1,"target":"self",\
"trigger":"interrupt","condition":null,"is_aoe":false,"is_conditional":false,\
"is_piercing":false,"is_overkill":true,"notes":"attack gains overkill"},\
{"effect_type":"piercing","value":1,"target":"self","trigger":"interrupt",\
"condition":null,"is_aoe":false,"is_conditional":false,"is_piercing":true,\
"is_overkill":false,"notes":"attack gains piercing"}],\
"is_complex_exception":false,"parse_confidence":1.0}

IMPORTANT — "give X a tough status card" is effect_type=tough, NOT stat_boost.
IMPORTANT — Modal "choose either A or B" → both effects listed with \
is_conditional=true (player picks one).
IMPORTANT — Variable cost reduction ("reduce by N for each X") → \
cost_reduction with is_conditional=true and condition describing the variable.

Additional parsing rules for uncommon mechanics:

16. MINION CONTROL — "Take control of attached minion" / "treat as ally":
    → other, value=1, notes="take control of minion", is_complex_exception=false.
    This is a unique mechanic — other is acceptable.

17. TEAM-UP / COMBINED STATS — "Deal X damage where X is total ATK of A and B":
    → damage, value=0, is_conditional=true, condition="X = total ATK of named characters"

18. TEAMWORK KEYWORD — "exhaust an ally → add its power to yours":
    → stat_boost, value=0, is_conditional=true, condition="add ally's matching \
power to hero's power", notes="Teamwork keyword"

19. COST REDUCTION TO ZERO — "reduce cost to 0":
    → cost_reduction with value = the typical ally cost (estimate 3), \
condition="reduce next ally cost to 0". NOT value=0.

20. AOE / MULTI-TARGET — "deal damage to X enemies" / "resolve against each":
    → damage with is_aoe=true.

21. VICTORY DISPLAY — "add to the victory display":
    → other, value=1, notes="victory display". Not remove_from_game.

22. SCOUT + REORDER — "look at top X cards, discard any, reorder rest":
    → scout, value=X, target=encounter_deck

23. VARIABLE DAMAGE WITH COUNTERS — "deal 2 damage per counter (max 10)":
    → damage, value=0, is_conditional=true, condition="2 per counter, max 10"

24. ALLIANCE + PER-TRAIT MODAL — "for each different trait, choose: thwart \
OR damage":
    → thwart(0, is_conditional=true) + damage(0, is_conditional=true), both with \
condition="1 per different trait"

Example 15 (Take control of minion):
  Input: "Name: Mind Control\\nType: upgrade\\nCost: 4\\nText: Attach to a \
non-[[ELITE]] minion. Take control of attached minion and treat it as a \
[[CONTROLLED]] ally with a blank text box."
  Output:
  {"name":"Mind Control","card_type":"upgrade","cost":4,"resources":[],\
"traits":[],"effects":[{"effect_type":"other","value":1,"target":"minion",\
"trigger":"constant","condition":"take control of minion, treat as ally",\
"is_aoe":false,"is_conditional":false,"is_piercing":false,"is_overkill":false,\
"notes":"minion control"}],"is_complex_exception":false,"parse_confidence":0.8}

Example 16 (Team-Up with combined ATK):
  Input: "Name: Fastball Special\\nType: event\\nCost: 1\\nText: Team-Up \
(Colossus and Wolverine). <b>Hero Action</b> <i>(attack)</i>: Deal X damage \
to an enemy, where X is the total ATK of Colossus and Wolverine. This attack \
gains overkill and piercing."
  Output:
  {"name":"Fastball Special","card_type":"event","cost":1,"resources":[],\
"traits":["Attack"],"effects":[{"effect_type":"damage","value":0,\
"target":"villain","trigger":"hero_action","condition":"X = total ATK of \
Colossus and Wolverine","is_aoe":false,"is_conditional":true,\
"is_piercing":false,"is_overkill":false,"notes":"variable damage"},\
{"effect_type":"overkill","value":1,"target":"self","trigger":"hero_action",\
"condition":null,"is_aoe":false,"is_conditional":false,"is_piercing":false,\
"is_overkill":true,"notes":"attack gains overkill"},{"effect_type":"piercing",\
"value":1,"target":"self","trigger":"hero_action","condition":null,\
"is_aoe":false,"is_conditional":false,"is_piercing":true,"is_overkill":false,\
"notes":"attack gains piercing"}],"is_complex_exception":false,\
"parse_confidence":1.0}

Example 17 (Teamwork keyword — add ally power):
  Input: "Name: Teamwork\\nType: event\\nCost: 0\\nText: <b>Hero Interrupt</b> \
When you use your basic thwart power (THW) or basic attack power (ATK), \
exhaust an ally → add that ally's matching power to your hero's power for \
this use."
  Output:
  {"name":"Teamwork","card_type":"event","cost":0,"resources":[],\
"traits":[],"effects":[{"effect_type":"stat_boost","value":0,"target":"hero",\
"trigger":"interrupt","condition":"add ally's matching ATK/THW to hero's \
power","is_aoe":false,"is_conditional":true,"is_piercing":false,\
"is_overkill":false,"notes":"variable boost from ally"}],\
"is_complex_exception":false,"parse_confidence":0.9}

Example 18 (Cost reduction to zero for next ally):
  Input: "Name: Recruitment Drive\\nType: support\\nCost: 3\\nText: \
<b>Action</b>: Discard Recruitment Drive and choose a player → reduce the \
resource cost of the next ally that player plays this phase to 0."
  Output:
  {"name":"Recruitment Drive","card_type":"support","cost":3,"resources":[],\
"traits":[],"effects":[{"effect_type":"discard","value":1,"target":"self",\
"trigger":"action","condition":null,"is_aoe":false,"is_conditional":false,\
"is_piercing":false,"is_overkill":false,"notes":"discard as cost"},\
{"effect_type":"cost_reduction","value":3,"target":"player",\
"trigger":"action","condition":"reduce next ally cost to 0","is_aoe":false,\
"is_conditional":false,"is_piercing":false,"is_overkill":false,\
"notes":"full cost reduction for next ally"}],"is_complex_exception":false,\
"parse_confidence":0.9}

Example 19 (AOE attack against multiple enemies):
  Input: "Name: Two-Gun Kid\\nType: ally\\nCost: 3\\nText: <b>Interrupt</b>: \
When Two-Gun Kid makes a basic attack, choose 2 enemies instead of 1 and \
resolve this attack against each of them."
  Output:
  {"name":"Two-Gun Kid","card_type":"ally","cost":3,"resources":[],\
"traits":[],"effects":[{"effect_type":"damage","value":0,"target":"each_enemy",\
"trigger":"interrupt","condition":"basic attack hits 2 enemies",\
"is_aoe":true,"is_conditional":true,"is_piercing":false,"is_overkill":false,\
"notes":"attacks 2 enemies with basic attack"}],\
"is_complex_exception":false,"parse_confidence":0.9}

Example 20 (Variable damage per counter with cap):
  Input: "Name: Energy Channel\\nType: upgrade\\nCost: 0\\nText: Max 1 per \
player. <b>Action</b>: Spend X [energy] resources → put X energy counters \
here. <b>Hero Action</b> <i>(attack)</i>: Discard Energy Channel → deal 2 \
damage to an enemy (to a maximum of 10) for each energy counter here."
  Output:
  {"name":"Energy Channel","card_type":"upgrade","cost":0,"resources":[],\
"traits":[],"effects":[{"effect_type":"stat_boost","value":0,"target":"self",\
"trigger":"action","condition":"spend X energy to store X counters",\
"is_aoe":false,"is_conditional":true,"is_piercing":false,"is_overkill":false,\
"notes":"store energy counters"},{"effect_type":"damage","value":0,\
"target":"villain","trigger":"hero_action","condition":"2 damage per counter, \
max 10","is_aoe":false,"is_conditional":true,"is_piercing":false,\
"is_overkill":false,"notes":"variable damage from counters"},\
{"effect_type":"discard","value":1,"target":"self","trigger":"hero_action",\
"condition":null,"is_aoe":false,"is_conditional":false,"is_piercing":false,\
"is_overkill":false,"notes":"discard to activate"}],\
"is_complex_exception":false,"parse_confidence":0.9}

Output ONLY the JSON object, no prose before or after.
"""


# ---------------------------------------------------------------------------
# Rules context (parsed rules KB for better LLM accuracy)
# ---------------------------------------------------------------------------

def _load_rules_context() -> str:
    """
    Load compact rules files (keywords, interactions, status tokens)
    to provide game-context to the LLM.

    The full knowledge_base (370KB) is too large; we use the ~34KB summary files.
    """
    parts: list[str] = []
    for filename in ("rules_keywords.json", "rules_interactions.json",
                     "rules_status_tokens.json"):
        path = RULES_DIR / filename
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            # Compact: keep keyword_id + effect for keywords, question + ruling for interactions
            if filename == "rules_keywords.json":
                lines = []
                for kw in data:
                    trigger = f" ({kw['trigger']})" if kw.get("trigger") else ""
                    lines.append(f"  {kw['keyword_id']}: {kw['effect']}{trigger}")
                parts.append("KEYWORDS:\n" + "\n".join(lines))
            elif filename == "rules_interactions.json":
                lines = []
                for ix in data:
                    lines.append(f"  {ix['interaction_id']}: {ix['ruling']}")
                parts.append("INTERACTIONS:\n" + "\n".join(lines))
            else:  # status_tokens
                lines = []
                for st in data.get("status_cards", []):
                    lines.append(f"  {st['status_id']}: {st['effect']}")
                for tk in data.get("token_types", []):
                    lines.append(f"  {tk.get('token_id', tk.get('display_name', ''))}: {tk.get('effect', tk.get('tracks', ''))}")
                parts.append("STATUS/TOKENS:\n" + "\n".join(lines))
    return "\n\n".join(parts)


# Lazy-loaded singleton — loaded once, reused across calls
_RULES_CONTEXT: Optional[str] = None


def _get_rules_context() -> str:
    global _RULES_CONTEXT
    if _RULES_CONTEXT is None:
        _RULES_CONTEXT = _load_rules_context()
    return _RULES_CONTEXT


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _load_settings() -> dict[str, Any]:
    """Load LLM settings from config/llm_settings.json."""
    if not LLM_SETTINGS_PATH.exists():
        raise FileNotFoundError(
            f"LLM settings not found: {LLM_SETTINGS_PATH}\n"
            f"Copy config/llm_settings.template.json → llm_settings.json "
            f"and add your API key."
        )
    return json.loads(LLM_SETTINGS_PATH.read_text(encoding="utf-8"))


def _assess_complexity(raw_text: str) -> bool:
    """Return True if the card text contains complexity signals."""
    return bool(_COMPLEXITY_SIGNALS.search(raw_text))


def _extract_json_from_response(text: str) -> dict[str, Any]:
    """Parse JSON from an LLM response, stripping code fences and prose."""
    text = text.strip()
    # Strip markdown code fences
    if text.startswith("```"):
        lines = text.split("\n")
        end = len(lines) - 1
        while end > 0 and not lines[end].strip().startswith("```"):
            end -= 1
        text = "\n".join(lines[1:end]).strip()
    # Skip leading prose
    if text and text[0] not in ("{", "["):
        for i, ch in enumerate(text):
            if ch in ("{", "["):
                text = text[i:]
                break
    return json.loads(text)


def _call_llm(
    settings: dict[str, Any],
    model: str,
    max_tokens: int,
    system_prompt: str,
    user_message: str,
    retries: int = 3,
) -> str:
    """Call an OpenAI-compatible LLM API."""
    import time
    import openai

    client = openai.OpenAI(
        base_url=settings["base_url"],
        api_key=settings["api_key"],
        timeout=settings.get("timeout", 300),
    )

    last_error = None
    for attempt in range(1, retries + 1):
        try:
            response = client.chat.completions.create(
                model=model,
                max_tokens=max_tokens,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
            )
            content = response.choices[0].message.content
            if not content:
                raise RuntimeError(
                    f"Empty response. finish_reason={response.choices[0].finish_reason}"
                )
            return content
        except (openai.APITimeoutError, openai.InternalServerError, RuntimeError) as e:
            last_error = e
            if attempt < retries:
                time.sleep(5 * attempt)
    raise last_error  # type: ignore[misc]


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------

class CardParserPipeline:
    """
    Multi-tier LLM pipeline for parsing Marvel Champions card text
    into structured CardInterlingua objects.

    Usage:
        pipeline = CardParserPipeline()
        card = pipeline.parse("Heroic Strike\\nType: Event\\nCost: 2\\n...")

    Or pass a card dict from raw_cards.parquet:
        card = pipeline.parse_card(card_dict)
    """

    def __init__(self, dry_run: bool = False, cache_path: Optional[str] = None):
        self.dry_run = dry_run
        self._settings: Optional[dict[str, Any]] = None
        self._cache: dict[str, CardInterlingua] = {}
        self._stats = {"tier1_ok": 0, "tier1_retry_ok": 0, "tier2_ok": 0,
                       "failed": 0, "paid_requests": 0}
        self._cache_path = Path(cache_path) if cache_path else None
        if self._cache_path and self._cache_path.exists():
            self._load_cache()

    def _get_settings(self) -> dict[str, Any]:
        if self._settings is None:
            self._settings = _load_settings()
        return self._settings

    # ------------------------------------------------------------------
    # Cache
    # ------------------------------------------------------------------

    def _cache_key(self, card_dict: dict) -> str:
        """Use card code as cache key."""
        return str(card_dict.get("code", card_dict.get("name", "")))

    def _load_cache(self) -> None:
        """Load cached results from JSON file."""
        if not self._cache_path:
            return
        try:
            data = json.loads(self._cache_path.read_text(encoding="utf-8"))
            for key, entry in data.get("results", {}).items():
                self._cache[key] = CardInterlingua.model_validate(entry)
            self._stats = data.get("stats", self._stats)
        except (json.JSONDecodeError, ValueError):
            pass  # corrupted cache — start fresh

    def save_cache(self) -> None:
        """Persist cache to disk."""
        if not self._cache_path:
            return
        data = {
            "stats": self._stats,
            "results": {
                k: json.loads(v.model_dump_json()) for k, v in self._cache.items()
            },
        }
        self._cache_path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    @property
    def stats(self) -> dict[str, int]:
        return dict(self._stats)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def parse(self, raw_text: str) -> CardInterlingua:
        """
        Parse raw card text into a CardInterlingua.

        Routing strategy:
          1. Try free model (glm-4.7-flash)
          2. Retry free model once on transient failure
          3. Escalate to paid model (deepseek-v3.2) if still failing
          4. Flag is_complex_exception if all tiers fail
        """
        if self.dry_run:
            return CardInterlingua(
                metadata=CardMetadata(
                    name="(dry-run)", card_type=CardType.EVENT, cost=0
                ),
                raw_text=raw_text,
                parse_tier=1,
                is_complex_exception=False,
            )

        # Tier 1: free model, first attempt
        result = self._try_parse(raw_text, tier=1)
        if result is not None:
            self._stats["tier1_ok"] += 1
            return result

        # Tier 1 retry: free model again (catches transient empty responses)
        if _FREE_RETRIES > 0:
            result = self._try_parse(raw_text, tier=1)
            if result is not None:
                self._stats["tier1_retry_ok"] += 1
                return result

        # Tier 2: paid model (costs credits)
        result = self._try_parse(raw_text, tier=2)
        if result is not None:
            self._stats["tier2_ok"] += 1
            self._stats["paid_requests"] += 1
            return result

        # Tier 3: flag as complex exception
        self._stats["failed"] += 1
        return CardInterlingua(
            metadata=CardMetadata(
                name="(unparseable)", card_type=CardType.EVENT, cost=0
            ),
            raw_text=raw_text,
            is_complex_exception=True,
            parse_confidence=0.0,
            parse_tier=3,
        )

    def parse_card(self, card_dict: dict) -> CardInterlingua:
        """
        Parse a card dict (from raw_cards.parquet or JSON) into CardInterlingua.

        Uses cache to avoid re-processing. Prefills known metadata fields
        from the dict before sending to the LLM.
        """
        key = self._cache_key(card_dict)
        if key in self._cache:
            return self._cache[key]

        raw_text = card_dict.get("text", "") or ""
        combined = self._format_card_for_llm(card_dict)
        result = self.parse(combined)
        result.raw_text = raw_text
        self._cache[key] = result
        return result

    def parse_batch(self, cards: list[dict]) -> list[CardInterlingua]:
        """
        Parse multiple cards with cost-optimal routing.

        Phase 1: All cards through free tier (with retry).
        Phase 2: Only failures through paid tier.
        Results are cached and persisted automatically.
        """
        results: list[CardInterlingua] = []
        total = len(cards)

        for i, card_dict in enumerate(cards):
            name = card_dict.get("name", "?")
            code = card_dict.get("code", "?")

            # Check cache first
            key = self._cache_key(card_dict)
            if key in self._cache:
                results.append(self._cache[key])
                continue

            combined = self._format_card_for_llm(card_dict)
            parsed = self.parse(combined)
            parsed.raw_text = card_dict.get("text", "") or ""
            self._cache[key] = parsed
            results.append(parsed)

            if (i + 1) % 25 == 0:
                print(f"  [{i+1}/{total}] "
                      f"tier1={self._stats['tier1_ok']+self._stats['tier1_retry_ok']} "
                      f"paid={self._stats['paid_requests']} "
                      f"fail={self._stats['failed']}")
                self.save_cache()

        self.save_cache()
        return results

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _format_card_for_llm(self, card: dict) -> str:
        """Format a card dict into a human-readable string for the LLM."""
        parts = [
            f"Name: {card.get('name', 'Unknown')}",
            f"Type: {card.get('type_code', 'unknown')}",
        ]
        if "cost" in card and card["cost"] is not None:
            parts.append(f"Cost: {card['cost']}")
        if "resource_affinity" in card:
            parts.append(f"Resources: {card['resource_affinity']}")
        if "traits" in card:
            parts.append(f"Traits: {card['traits']}")
        if "text" in card and card["text"]:
            parts.append(f"Text: {card['text']}")
        return "\n".join(parts)

    def _try_parse(
        self, raw_text: str, tier: int
    ) -> Optional[CardInterlingua]:
        """Attempt to parse with a specific LLM tier. Returns None on failure."""
        settings = self._get_settings()
        config = _TIER2_CONFIG if tier == 2 else _TIER1_CONFIG
        model = settings.get(config["model_key"], config["default_model"])

        # Include parsed rules context for better accuracy
        rules_ctx = _get_rules_context()
        user_message = (
            f"=== GAME RULES REFERENCE ===\n{rules_ctx}\n\n"
            f"=== CARD TO PARSE ===\n{raw_text}"
        )

        try:
            response = _call_llm(
                settings=settings,
                model=model,
                max_tokens=config["max_tokens"],
                system_prompt=SYSTEM_PROMPT,
                user_message=user_message,
                retries=settings.get("retries", 3),
            )
            data = _extract_json_from_response(response)
            return self._validate_response(data, tier)

        except (json.JSONDecodeError, ValueError, RuntimeError, Exception) as e:
            # Log and move to next tier
            _tier_name = "tier 2" if tier == 2 else "tier 1"
            print(f"  [{_tier_name} / {model}] Parse failed: {e}")
            return None

    def _validate_response(
        self, data: dict[str, Any], tier: int
    ) -> CardInterlingua:
        """Validate the LLM JSON response into a CardInterlingua."""
        # Extract metadata
        meta = CardMetadata(
            name=data.get("name", "Unknown"),
            card_type=CardType(data.get("card_type", "event")),
            cost=data.get("cost", 0),
            resources=[
                ResourceAffinity(r) for r in data.get("resources", [])
            ],
            traits=data.get("traits", []),
        )

        # Extract effects — coerce None to sensible defaults
        effects = []
        for eff_data in data.get("effects", []):
            raw_type = eff_data.get("effect_type", "other") or "other"
            raw_target = eff_data.get("target", "villain") or "villain"
            raw_trigger = eff_data.get("trigger", "play") or "play"
            raw_value = eff_data.get("value", 0)
            # LLMs sometimes return null for value — treat as 0
            if raw_value is None:
                raw_value = 0
            try:
                etype = EffectType(raw_type)
            except ValueError:
                etype = EffectType.OTHER
            try:
                tgt = Target(raw_target)
            except ValueError:
                tgt = Target.VILLAIN
            try:
                trg = Trigger(raw_trigger)
            except ValueError:
                trg = Trigger.PLAY
            effects.append(
                AtomicEffect(
                    effect_type=etype,
                    value=int(raw_value),
                    target=tgt,
                    trigger=trg,
                    condition=eff_data.get("condition") or None,
                    is_aoe=bool(eff_data.get("is_aoe", False)),
                    is_conditional=bool(eff_data.get("is_conditional", False)),
                    is_piercing=bool(eff_data.get("is_piercing", False)),
                    is_overkill=bool(eff_data.get("is_overkill", False)),
                    notes=eff_data.get("notes") or None,
                )
            )

        return CardInterlingua(
            metadata=meta,
            effects=effects,
            is_complex_exception=data.get("is_complex_exception", False),
            parse_confidence=data.get("parse_confidence", 0.8),
            raw_text="",
            parse_tier=tier,
        )

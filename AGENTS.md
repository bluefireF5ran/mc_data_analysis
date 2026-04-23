# AGENTS.md — Marvel Champions Rules Reference

This file provides agents with the authoritative rules knowledge extracted from the official Marvel Champions LCG Rules Reference (v17). Content is sourced from `data/processed/rules_knowledge_base.json`.

---

## The Golden Rules

1. **Card text overrides base rules.** If card text conflicts with the Rules Reference or Learn to Play book, card text takes precedence.
2. **"Cannot" is absolute.** The word "cannot" stops an effect or action from occurring. Card text can override a "cannot" rule only if the card explicitly says so.
3. **If an effect cannot be fully resolved, resolve it as fully as possible.**
4. **The Grim Rule**: If the rules do not address a situation, choose the option most unfavorable to the players.

---

## Round Structure

### Player Phase

| Step | Label | Description |
|------|-------|-------------|
| 1 | Take Turns | Each player (in player order) takes one turn. |
| 2 | Discard, Draw, Ready | After all turns, players discard down/draw up to hand size and ready all exhausted cards. |
| 3 | End Lasting Effects | Effects lasting "until the end of the [player] phase" end. |
| 4 | Resolve After Effects | "When/after the player phase ends" effects resolve. |

#### End of Player Phase (sub-steps)
1. Each player **discards down** to hand size (in player order; may discard voluntarily).
2. Each player simultaneously **draws up** to hand size.
3. Each player simultaneously **readies** all their cards; ready each exhausted encounter card.
4. "Until the end of the [player] phase" effects end.
5. "When/after the [player] phase ends" effects resolve.

### Villain Phase

| Step | Label | Description |
|------|-------|-------------|
| 1 | Place Threat | Place threat equal to main scheme's acceleration field + any acceleration icons/tokens. |
| 2 | Enemies Activate | In player order: (a) villain activates against the player; (b) each engaged minion activates against that player, in that player's chosen order. |
| 3 | Deal Encounter Cards | Deal 1 encounter card per player + 1 extra per hazard icon on a card in play (in player order). |
| 4 | Reveal Encounter Cards | First player reveals their cards one at a time; each player repeats in player order. |
| 5 | Pass First Player Token | Pass the first player token to the next clockwise player. |
| 6 | End of Villain Phase / Round | (a) "Until the end of the [villain] phase" and "until the end of the round" effects end. (b) "When/after the [villain/round] phase ends" effects resolve. |

---

## Win / Loss Conditions

### Players Win
- The **final villain stage is defeated**.
- Some scenarios have alternate win conditions.

### Players Lose
- The **final main scheme stage is completed** (villain wins).
- An **infinite acceleration loop** occurs (encounter deck and discard pile both empty simultaneously — players lose immediately).
- Some scenarios have alternate loss conditions.

### Villain Stage Transitions
- Remove defeated stage; reveal next stage; set HP dial as indicated.
- Excess damage does **not** carry over to the new stage.
- **Same-title villain**: attachments, upgrades, status cards, counters, and non-damage tokens carry over. Ongoing activation resumes.
- **Different-title villain**: nothing carries over. Ongoing activation ends without resolving.
- Revealing a villain **cannot be canceled**.

### Player Elimination
1. If eliminated player has first player token, pass it clockwise.
2. Engaged minions re-engage the next clockwise player (retaining all tokens, attachments, boost cards, status cards).
3. Non-owned permanent attachments: resolve "attach to" text or remove from game. Other permanent cards: remove from game. All other cards: owner's discard pile.
4. Remove eliminated player's play area and all game elements from the game.

---

## Status Cards

| Status | Effect | Removed When | Stacks? |
|--------|--------|-------------|---------|
| **Confused** | Cancels next scheme or thwart. | After the canceled action; remove all confused cards of that type. | No (see Steady) |
| **Stunned** | Cancels next attack. | After the canceled action; remove all stunned cards of that type. | No (see Steady) |
| **Tough** | Prevents all damage once; discard a tough card instead. | When the character would take damage. | No |

**Steady override**: A character with Steady requires **two** confused/stunned cards to be affected.  
**Stalwart interaction**: If a character with stunned/confused gains Stalwart, all stunned/confused cards are immediately removed.  
**Vulnerable interaction**: If a confused or stunned character has the vulnerable keyword, it is immediately discarded.

---

## Token Types

| Token | Tracks | Removed When |
|-------|--------|-------------|
| **Damage** | Hit points | Character is defeated (≤0 HP) |
| **Threat** | Scheme cards | Card leaves play |
| **Acceleration** | Main scheme threat | Does **not** leave play when the main scheme advances |
| **All-Purpose Counter** | Varies | Card leaves play |

---

## Damage Resolution Order

1. "When [character] would deal/be dealt any amount of damage…" abilities
2. Tough status cards
3. "When [character] would take any amount of damage…" abilities
4. "When [character] takes any amount of damage…" abilities
5. Damage is placed on the character
6. "When [character] would be defeated…" abilities
7. "When [character] is defeated…" abilities and "When Defeated" abilities
8. Character is discarded
9. "After [character] deals/is dealt/takes damage…" or "after [character] defeats/is defeated…" abilities

---

## Keywords (27 Total)

| Keyword | Type | Effect Summary |
|---------|------|----------------|
| **Alliance** | triggered | After a player plays this card and pays its cost, each other player may exhaust one of their allies. For each ally exhausted this way, the card's controller reduces its cost by 1 (retroactively generating resources). |
| **Assault** | triggered | After an enemy with assault attacks a player, place 1 threat on the main scheme. |
| **Guard** | static | While a minion with guard is engaged with a player, that player cannot attack the villain. |
| **Hinder X** | enters_play | When a card with hinder X enters play, place X additional threat on each scheme. |
| **Incite X** | triggered | After an enemy with incite X activates, place X additional threat on the main scheme. |
| **Linked (Card Title)** | static | Cannot be in any deck. Set aside during setup if any deck includes the linked card's triggering card. Does not count toward deck size. |
| **Overkill** | combat | Excess damage to an ally/minion simultaneously deals that excess to the ally controller's identity (ally) or the villain (minion). Does not trigger if the attacked character had a tough status card. |
| **Patrol** | static | While a minion with patrol is engaged with a player, that player cannot use their cards to thwart the main scheme. |
| **Peril** | triggered | While resolving a peril card, that player cannot consult others, and other players cannot play cards or trigger abilities. |
| **Permanent** | static | Cannot be defeated, leave play, or be text-blanked except by same-set abilities. Set aside before setup step 1; enter play by other card abilities. Not valid targets for effects that would remove them. |
| **Piercing** | combat | Discards tough status cards from the attacked character before dealing damage. No discard if the attack deals 0 damage. |
| **Quickstrike** | triggered | After a minion with quickstrike engages a hero-form player, that minion immediately attacks them. |
| **Ranged** | combat | An attack with ranged ignores the retaliate keyword. |
| **Requirement (Resources)** | cost_modifier | Cannot be played unless required resource types are spent. Cannot be played "ignoring its cost." |
| **Restricted** | static | Max 2 restricted cards in play per player. If ever over 2, immediately discard down to 2. |
| **Retaliate X** | triggered | After a character with retaliate X is attacked, deal X damage to the attacker. Stacks: sum all instances. Character must be in play after the attack resolves. |
| **Setup** | enters_play | Begins the game in play (placed during "Put Setup Cards Into Play" step). |
| **Stalwart** | static | Cannot be stunned or confused. Gaining stalwart removes all existing stunned/confused cards. |
| **Steady** | static | Requires 2 stunned or 2 confused cards to be affected. After a canceled action, all cards of that type are removed. |
| **Surge** | triggered | After revealed, reveal 1 additional encounter card. Finish resolving the original card and its responses before revealing the extra card. |
| **Team-Up** | static | Deckbuilding: identity must match one named character. Play: both named friendly characters (identity or ally; title or subtitle match) must be in play. |
| **Teamwork (Trait)** | triggered | After a minion with teamwork enters play and engages a player, if at least one other minion sharing the specified trait is in play, the new minion immediately activates against its player. |
| **Temporary** | static | Must be discarded from play at end of the round. |
| **Toughness** | enters_play | When a character with toughness enters play, place a tough status card on it. |
| **Tough** (status) | static | Prevents all damage once (discard 1 tough card instead). Hero with tough defending: DEF reduces damage first; if damage → 0, tough is not discarded. |
| **Victory X** | static | When this card leaves play under qualifying conditions, place it in the victory display (worth X victory points). |
| **Villainous** | triggered | When a minion with villainous activates, give it a facedown boost card. On activation resolution, flip it, apply boost icons, resolve boost ability. A "villain" reference in the boost ability still applies to the villain, not the minion. |

---

## Interaction Rulings (15)

### Damage

| Scenario | Ruling | Agent Guidance |
|----------|--------|----------------|
| **Overkill + undefended attack** | Excess damage to an ally → controller's identity. Excess to a minion → villain. | Overkill from minions → villain; from allies → controller identity. |
| **Ally defense vs identity defense** | Ally takes full attack damage. Identity reduces damage via DEF or defense ability. | Distinguish ally taking full hit vs identity using DEF/defense abilities. |
| **Tough + piercing** | Piercing discards tough before damage. If attack would deal 0 damage, tough is NOT discarded. | Piercing removes toughness first, but not if damage is 0 after reduction. |
| **Indirect damage assignment** | Cannot assign more indirect damage than would defeat the character. | Indirect damage cannot exceed defeat threshold per assignment. |

### Ability / Timing

| Scenario | Ruling | Agent Guidance |
|----------|--------|----------------|
| **Confused/stunned + labeled abilities** | Using an attack ability while stunned: ability is canceled (costs still paid), status card removed. Identity is not considered to have attacked. | Stunned/confused removes the card and cancels the ability; costs are still paid. |
| **Costs vs canceled effects** | If an ability's effects are canceled, costs are still paid. | Costs are always paid regardless of cancellation. |
| **"Each player" effect, incomplete resolution** | A player who cannot fully resolve it resolves as much as possible. The next player continues. | Players resolve sequentially; stop when unable. |
| **Delayed effect timing** | "Until the end of the round" expires just **before** "at the end of the round" abilities initiate. | Until-end effects expire first, then at-end effects fire. |
| **Peril in solo** | Peril restriction is technically active in solo but has no effect (no other players exist). | Peril applies universally but is moot in solo. |

### Targeting / Other

| Scenario | Ruling | Agent Guidance |
|----------|--------|----------------|
| **"Cannot" + golden rules** | Card text overrides "cannot" rules. But "cannot" is otherwise absolute. | Card text beats base rules, even with "cannot." |
| **Crisis icon targeting** | Ability can be initiated if at least one valid target exists, even if crisis prevents removing threat from main scheme. | Initiation is allowed if any valid target exists; crisis only blocks main scheme removal. |
| **Team-Up deckbuilding vs play** | Identity must match one named character (deckbuilding). Both named characters must be in play to play the card. | Two separate restrictions: deckbuilding identity match AND both named characters in play. |
| **Acceleration token persistence** | Acceleration tokens on the main scheme persist when it advances; they are not removed. | Acceleration tokens survive scheme advancement. |
| **Player elimination → minion re-engage** | Engaged minions move to next clockwise player, retaining all tokens and attachments. | Minions re-engage the next player clockwise with everything on them. |
| **Resource overpay** | Resources beyond the cost are lost after paying; they are not retained or transferred. | Excess resources are simply lost. |

---

## Environment Setup

```powershell
# Activate venv
.venv\Scripts\Activate.ps1

# Always set encoding before LLM passes
$env:PYTHONIOENCODING="utf-8"

# Run full test suite
.venv\Scripts\python.exe -m pytest tests/ --tb=short -q

# Run rules KB integration tests
.venv\Scripts\python.exe -m pytest tests/integration/test_rules_kb.py -v
```

**Python**: `.venv\Scripts\python.exe` — never system Python.  
**LLM config**: Copy `config/llm_settings.template.json` → `config/llm_settings.json` and fill in `api_key`. This file is gitignored.

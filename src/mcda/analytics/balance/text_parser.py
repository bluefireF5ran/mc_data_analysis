"""
text_parser.py - Centralized card text parser.

Parses marvelsdb-formatted card text into structured ParsedEffects.
Runs once per card instead of per-effect (legacy parses text 9+ times).
"""
import re
from dataclasses import dataclass, field
from typing import List, Optional, Tuple


@dataclass
class ParsedEffects:
    """Structured representation of effects extracted from card text."""
    # Damage
    damage_amounts: List[int] = field(default_factory=list)
    damage_target: str = ""           # "enemy", "minion", "villain", "each_enemy"
    damage_targets: List[str] = field(default_factory=list)  # Multi-target (villain + minions) ["villain", "each_minion"]
    damage_is_aoe: bool = False
    damage_is_overkill: bool = False
    damage_is_piercing: bool = False
    damage_has_ranged: bool = False    # "this attack gains ranged"
    damage_is_conditional: bool = False  # "If X, deal Y damage" — not guaranteed
    damage_conditional_type: str = ""   # "form_based", "requirement_based", "random", "none"
    damage_per_variable: str = ""      # "for each X discarded" — variable multiplier
    damage_variable_count: int = 0     # Max count for variable damage (e.g. "up to 5 cards")
    damage_modes: List[dict] = field(default_factory=list)  # Modal abilities: [{amount: 4, target: "split"}, {amount: 5, target: "single"}]
    damage_equals_atk: bool = False     # "Deal damage equal to your ATK" (Crushing Blow)
    damage_equals_def: bool = False     # "Deal damage equal to your DEF" (Stop Hitting Yourself)
    damage_equals_thw: bool = False     # "Deal damage equal to your THW" (Brains Over Brawn)
    damage_equals_villain_stage: int = 0  # "Deal X additional damage where X = villain's stage number" (Browbeat: max 3)
    damage_from_combined_atk: bool = False  # "X damage where X = combined ATK"
    damage_is_splash: bool = False       # Deal X to one enemy, Y to each other enemy
    threat_equals_thw: bool = False     # "Remove threat equal to your THW" (Making an Entrance)
    threat_equals_atk: bool = False     # "Remove threat equal to your ATK" (Intimidation, Smash the Problem)
    heal_equals_rec: bool = False       # "Heal damage equal to your REC" (Recuperation)
    damage_equals_damage_taken: bool = False # "Take any amount of damage ... deal an equal amount" (Maximum Effort)
    damage_equals_damage_taken_max: int = 0  # If capped: "to a maximum of 5"
    threat_equals_damage_taken: bool = False # "Take any amount of damage ... remove an equal amount" (Yoo-Hoo!")

    # Threat removal
    threat_amounts: List[int] = field(default_factory=list)
    threat_target: str = ""           # "scheme", "main_scheme", "side_scheme", "any_scheme"

    # Prevent/block effects
    prevent_count: int = 0
    prevent_target: str = ""           # "all damage", "that attack", "any amount"

    # Status effects
    stun_count: int = 0
    stun_target: str = ""             # "villain", "minion", "each_enemy"
    stun_is_counter: bool = False
    stun_counters: int = 0

    confuse_count: int = 0
    confuse_target: str = ""
    confuse_is_counter: bool = False
    confuse_counters: int = 0

    tough_count: int = 0
    tough_target: str = ""
    tough_is_keyword: bool = False

    # Healing
    heal_amounts: List[int] = field(default_factory=list)
    heal_target: str = ""             # "hero", "ally", "self", "character"
    heal_is_repeatable: bool = False  # "each time you deal damage" (Schadenfreude)
    heal_trigger_type: str = ""       # "damage_dealt", "attack", "minion_defeated", etc.
    
    # Randomness and control (Cosmic entity effects)
    effect_is_random: bool = False    # Effect outcome is random (not guaranteed)
    effect_is_delayed: bool = False   # Effect triggers unpredictably later (not immediate)
    effect_is_uncontrolled: bool = False  # Player has no control over trigger timing
    random_trigger_type: str = ""     # "encounter_reveal", "shuffle", "on_damage", etc.

    # Card draw
    draw_count: int = 0
    draw_is_accelerating: bool = True
    draw_is_conditional: bool = False
    draw_condition: str = ""          # "defeats_side_scheme", "damages_confused", etc.

    # Search
    search_type: str = ""             # "deck", "deck_and_discard", "top_x", "discard_pile",
                                       # "discard_until", "discard_top_keep", "prediction", "encounter"
    search_put_into_play: bool = False
    search_cards_seen: int = 0
    sneak_attack: bool = False        # Put ally into play but discard at end of phase

    # Scout (look at cards)
    scout_cards_seen: int = 0
    scout_reorder: bool = False
    scout_add_to_hand: bool = False
    scout_is_player_deck: bool = False
    scout_encounter_continuous: bool = False

    # Ready
    ready_target: str = ""            # "hero", "character", "ally", "support", "upgrade"
    ready_count: int = 0              # Number of targets readied (for "ready up to 3")

    # Recursion (return to hand)
    recursion_type: str = ""          # "action", "interrupt", "defeated", "end_of_phase"

    # Trigger type
    is_response: bool = False
    is_interrupt: bool = False
    is_action: bool = False
    is_forced_response: bool = False
    is_hero_action: bool = False
    is_alter_ego_action: bool = False

    # Costs/requirements
    requires_exhaust: bool = False
    exhaust_hero_cost: bool = False   # requires exhausting your hero (Smash the Problem)
    requires_discard: bool = False
    requires_spend: bool = False
    spend_cost: int = 0               # number of resources to spend (e.g. "spend 1 physical")
    exhaust_ally_cost: int = 0        # number of allies required to exhaust (Mutant Peacekeepers)
    sacrifice_ally: bool = False      # requires defeating an ally you control (Save the Day)

    # Minion spawning (negative ER deduction)
    minion_spawn_type: str = ""       # "nemesis_minion", "encounter_minion", or ""
    minion_spawn_conditional: bool = False  # Minion only spawns if milled (not guaranteed)

    # Side scheme spawning (negative ER deduction)
    side_scheme_spawn: bool = False   # Card spawns a side scheme against the player
    side_scheme_spawn_threat: int = 0 # Threat on the spawned side scheme (0 if unknown)

    # Event boost (resource cards that boost event effects)
    event_damage_boost: int = 0       # +N damage per instance (Aggressive Energy)
    event_threat_boost: int = 0       # +N threat removal (Passion for Justice)

    # Ally stat boost (Effective Leadership: +1 ATK / +1 THW)
    ally_atk_boost: int = 0           # +N ATK to ally for the phase
    ally_thw_boost: int = 0           # +N THW to ally for the phase
    basic_power_boost: int = 0        # +N to a basic power for one use (Rapid Growth)

    # Exhaust-for-resources (Organizational Support)
    exhaust_resource_count: int = 0   # N cards to exhaust for their printed resources

    # Resource card specific riders
    charge_counter_amount: int = 0     # N charge counters placed (Molecular Acceleration)
    all_purpose_counter: bool = False  # Places all-purpose counter (Special Funding)
    deck_top_recovery: bool = False    # Put card from discard on top of deck (Salvage)
    acceleration_resource: int = 0     # +N resources per acceleration token (Montage)
    hand_size_exempt: bool = False     # Doesn't count toward hand size (Worldmind)
    progress_counter: int = 0          # N progress counters placed (Stroke of Genius)

    # Cost reduction (Squared Off, Meditation, Sure Gamble, Welcome Aboard, etc.)
    cost_reduction: int = 0               # N resources reduced
    cost_reduction_target: str = ""       # "ally", "event", "card", "any" (what card types it applies to)

    # Free ally from discard (Across the Spider-Verse, Make the Call)
    # Putting an ally into play from discard without paying cost = cost savings
    free_ally_from_discard: bool = False  # Put ally into play without paying cost
    free_ally_count: int = 0             # Number of allies put into play for free
    shuffle_into_deck: int = 0           # "Choose up to N cards in discard and shuffle into deck"

    # Ignore resource cost (Chaos Magic)
    ignore_cost_play: bool = False       # Play a card ignoring its resource cost

    # Variable threat based on combined THW (Problem Solvers)
    threat_equals_combined_thw: bool = False  # "remove X threat where X = combined THW"
    threat_equals_ally_thw: bool = False      # "remove threat equal to that ally's THW"
    threat_equals_ally_cost: bool = False     # "remove threat equal to that ally's cost"
    threat_up_to: int = 0                     # "remove a total of up to N threat"
    threat_from_total_stats: bool = False     # "threat = ATK + THW + DEF"
    threat_from_counters: bool = False        # "threat from counters like growth counters"
    scheme_cancel: bool = False               # "removes threat instead of placing it"

    # Damage equals damage sustained (Gamma Slam)
    damage_equals_sustained: bool = False  # "X is the amount of damage you have sustained"
    
    # Threat and Damage taken mechanics
    threat_equals_damage_taken_max: int = 0  # Cap if explicit (e.g., "to a maximum of 5")
    damage_equals_damage_taken_max: int = 0  # Cap if explicit

    # Missing Event Patterns
    defeat_minion: int = 0
    remove_attachment: int = 0
    cancel_treachery: bool = False
    cancel_attack: bool = False
    cancel_boost: bool = False
    damage_equals_boost: bool = False
    remove_status: List[str] = field(default_factory=list)
    hero_atk_boost: int = 0
    hero_thw_boost: int = 0
    hero_def_boost: int = 0
    prevent_consequential_damage: bool = False
    redirect_attack: bool = False
    attack_to_scheme_redirect: bool = False
    minion_control: bool = False
    stat_swap: str = ""             # "atk_to_thw"
    move_threat_amount: int = 0
    move_damage_amount: int = 0
    move_damage_hero_to_enemy: bool = False
    threat_spread: bool = False
    damage_immunity_defending: bool = False
    discard_protection: bool = False
    
    # Damage reduction by stat (Stronger Together: reduce damage by your DEF)
    damage_reduction_by_def: bool = False
    damage_reduction_by_atk: bool = False
    
    # Stat boost based on another stat (Animal Instinct: THW boost equals ATK)
    hero_thw_boost_equals_atk: bool = False
    hero_atk_boost_equals_atk: bool = False
    hero_def_boost_equals_atk: bool = False
    
    # Scheme action indicator (The Futurist)
    leader_scheme_action: bool = False
    
    # Add cards from discard to hand (Tried and True)
    add_from_discard_to_hand: int = 0

    # Campaign PvP leader effects (Civil War)
    leader_counter_amount: int = 0    # N counters on leader attachment → +N ATK (Raw Power, Secret Contact)
    leader_boost_card: bool = False   # Gives leader a facedown boost card (People's Hero)
    leader_threat_move: int = 0       # Moves N threat to enemy scheme (Legal Counsel)
    leader_form_flip: bool = False    # Flips leader's form attachment (Android Assistance)
    leader_minion_move: bool = False  # Moves a minion to the enemy team (Recruited by Cap)

    # Encounter deck risks
    treachery_reveal: bool = False    # Card reveals a random treachery
    encounter_mill: bool = False      # Card discards cards from encounter deck
    encounter_tuck: bool = False      # Card tucks an encounter card under identity (removes from deck)
    encounter_cancel: bool = False    # Cancel all effects of an encounter card

    # Cosmic entity mechanics (Eternity, cosmic cards)
    shuffle_into_encounter_deck: bool = False  # Action: Shuffle this card into encounter deck
    remove_from_game_when_revealed: bool = False  # When revealed: remove this card from game
    cannot_be_canceled: bool = False  # Effect text: "cannot be canceled"
    prevent_encounter_card_count: int = 0  # Prevents N encounter card(s) from activating
    
    # Additional missing mechanics
    hand_size_increase: int = 0        # +N hand size
    threat_to_damage_conversion: bool = False  # Convert threat removal to damage (Not my Responsibility)
    prevent_threat: int = 0            # Prevent threat from being placed
    temp_retaliate: int = 0            # Temporary retaliate bonus
    play_ally_from_discard: bool = False  # Play ally from discard
    damage_cap: int = 0                # Cap on damage (rarely used)
    counters_placed: int = 0           # Counters placed on card
    free_ally_replay: bool = False     # Return ally to hand and replay for free
    free_ally_replay_count: int = 0    # Number of allies that can be replayed
    technique_resolve: bool = False    # Resolve X technique "Special" abilities
    team_immunity: bool = False        # Team effects (Immunity to certain effects)
    def_equals_atk: bool = False       # "+DEF equal to ATK"
    hero_def_boost_equals_atk: bool = False  # "+DEF equal to ATK"
    hero_atk_boost_equals_atk: bool = False  # "+ATK equal to ATK"
    hero_thw_boost_equals_atk: bool = False  # "+THW equal to ATK"
    hand_redraw: bool = False          # Hand discard and redraw mechanics

    # Resource generation via exhaust (Quincarrier, Jemma Simmons, Support Staff, Web-Shooter...)
    resource_gen_amount: int = 0       # N resources generated per exhaust (usually 1)
    resource_gen_wild: bool = False    # True if the generated resource is [wild]

    # Counter-limited uses: "Uses (N X counters)" or "Enters play with N counters"
    uses_count: int = 0                # Total finite uses (0 = unlimited/permanent)

    # HP boost (Mark V Armor "+6 hit points", Reinforced Suit "+2 hit points")
    hp_boost: int = 0                  # +N maximum hit points (permanent upgrade)

    # Extra activation (make a basic attack/thwart/recovery)
    extra_activation_type: str = ""    # "attack", "thwart", "recovery", ""

    # Keyword grants (gains piercing/overkill/ranged for an attack)
    keyword_grants: List[str] = field(default_factory=list)  # e.g. ["piercing", "overkill"]

    # Multiplayer restriction keywords
    has_peril: bool = False            # Peril: prevents "help" in multiplayer (negative)
    has_team_up: bool = False          # Team-Up: requires teammate to play or trigger (restrictive)

    # REC boost (+N REC for hero)
    hero_rec_boost: int = 0            # +N REC to identity (Down Time)

    # Enemy stat debuff (-N ATK/-N SCH on attached enemy)
    enemy_stat_debuff: int = 0         # total points of stat reduced (Frostbite)

    # Ally limit increase
    ally_limit_increase: int = 0       # increase ally limit by N (Triskelion, Knowhere)

    # Minion lockdown (attached minion cannot activate)
    minion_lockdown: bool = False      # Distraction, Wrapped in Metal, Mental Paralysis

    # Threat threshold increase (raise target value of attached scheme)
    threat_threshold_increase: int = 0  # increase target threat by N (Under Surveillance)

    # Death prevention (when hero would be defeated, set HP to 1 instead)
    death_prevention: bool = False     # Captain America's Helmet

    # Damage soak (card absorbs incoming damage up to a threshold, e.g. Ice Wall, Telekinetic Shield)
    damage_soak_hp: int = 0            # HP threshold the card absorbs before breaking

    # Ally tuck-and-play (Avengers Compound: tuck ally then play for free later)
    ally_tuck_play: bool = False       # Exhaust to tuck ally, then play tucked ally for free

    # Restrictions
    trait_restrictions: List[str] = field(default_factory=list)
    form_restriction: str = ""        # "hero", "alter_ego", ""
    form_flip: bool = False           # Form flip as part of card effect
    form_flip_other_players: bool = False  # "Each other player may change form" (Bodyslide)

    # PHASE 2: Multi-effect cost detection for event cards
    self_threat_cost: int = 0         # Lose X threat as part of this effect
    self_discard_cost: int = 0        # Discard X cards as part of this effect
    self_sacrifice_cost: int = 0      # Sacrifice X cards as part of this effect
    self_exhaust_cost: int = 0        # Exhaust X characters as part of this effect
    self_damage_cost: int = 0         # Take X damage as part of this effect

    # Hero form conditional bonuses (PHASE 1: Event card improvement)
    hero_form_bonus_type: str = ""      # "angel_ignore_crisis", "archangel_overkill_piercing", etc.
    hero_form_bonus_value: int = 0      # Base value of the bonus (e.g., 1 for ignoring cost/radius reduction)
    hero_form_bonus_is_overkill: bool = False
    hero_form_bonus_is_piercing: bool = False
    hero_form_bonus_is_ranged: bool = False
    hero_form_bonus_is_first_strike: bool = False
    hero_form_bonus_has_shield: bool = False
    hero_form_bonus_has_steadfast: bool = False
    hero_form_bonus_ignores_cost: bool = False
    hero_form_bonus_rr_effect: str = ""  # "increases overkill by 1", "ignores radius", etc.

    status_swap: bool = False         # Status effect swap mechanics
    hero_counters: int = 0            # Counters placed on hero
    cards_from_discard: int = 0       # Cards pulled from discard

    # Has any meaningful effect
    has_effects: bool = False

    # Temporary ally: discarded at end of round (Professor X, etc.)
    is_temporary_ally: bool = False

    # Static keywords printed on the card (not granted to attacks)
    has_retaliate: int = 0            # Retaliate X on this card (ally/upgrade)
    has_toughness: bool = False       # Toughness keyword on this card
    has_ranged: bool = False          # Ranged keyword on this card

    # Condition tier classification
    condition_tier: str = "guaranteed"  # "guaranteed", "easy", "moderate", "hard", "hero_lock"

    # Team-wide buff (applies to all allies, not just one)
    is_team_wide_buff: bool = False

    # Enters-play effect (one-shot, should not be lifetime-scaled)
    is_enter_play_effect: bool = False


class CardTextParser:
    """Parse marvelsdb-formatted card text into structured ParsedEffects."""

    @staticmethod
    def _classify_condition(text: str) -> str:
        """Classify how hard conditions in the card text are to meet.

        Returns one of: "guaranteed", "easy", "moderate", "hard", "hero_lock".
        """
        # Hero-lock: requires specific identity
        if re.search(r"if your identity is ", text):
            return "hero_lock"
        # Hard: specific villain game state
        if re.search(r"if .*? stage", text) or re.search(r"if there (?:are|is) \d+ acceleration", text):
            return "hard"
        # Moderate: keyword-restricted attacks (overkill/piercing/ranged requirement)
        # "when your hero makes an attack that has a keyword" — not all heroes have keyword attacks
        if re.search(r"attack that has a keyword", text):
            return "moderate"
        # Moderate: game-state dependent (~50-60% of rounds)
        if (re.search(r"if .*? defeate?s?d", text)
                or re.search(r"if .*? dealt? damage", text)
                or re.search(r"if .*? has \d+ damage", text)):
            return "moderate"
        # Easy: player controls via deckbuilding
        if re.search(r"if you control ", text) or re.search(r"if you have .*? in play", text):
            return "easy"
        return "guaranteed"

    # Pre-compiled patterns
    _RE_DAMAGE = re.compile(r"deal (\d+) damage")
    _RE_THREAT = re.compile(r"remove (\d+) (?:threat|[\w]*threat)")
    _RE_DRAW = re.compile(r"draws? (\d+) card")
    _RE_HEAL = re.compile(r"heal (\d+)")
    _RE_LOOK_TOP = re.compile(r"look at the top (x|\d+) cards?")
    _RE_LOOK_TOP_SINGULAR = re.compile(r"look at (?:the )?top card")
    _RE_TRAIT = re.compile(r"\[\[([A-Za-z\-]+)\]\]")
    _RE_COUNTERS = re.compile(r"enters play with (\d+)[^\n]*?counter")
    _RE_RESOURCE = re.compile(r"\[(physical|mental|energy|wild)\]")

    def parse(self, text: str) -> ParsedEffects:
        """Main entry: raw card text -> structured effects."""
        if not text:
            return ParsedEffects()

        parsed = ParsedEffects()
        text_lower = text.lower().replace("\n", " ")

        # Detect trigger types
        self._parse_triggers(parsed, text_lower)

        # Strip HTML tags and unicode artifacts so they don't interrupt subsequent regexes
        text_lower = re.sub(r"<[^>]+>", "", text_lower)
        text_lower = text_lower.replace("\u2022", " ").replace("\u2192", " ")

        # Detect costs
        self._parse_costs(parsed, text_lower)

        # Detect restrictions
        self._parse_restrictions(parsed, text, text_lower)

        # Parse each effect type
        self._parse_damage(parsed, text_lower)
        self._parse_threat(parsed, text_lower)
        self._parse_stun(parsed, text_lower)
        self._parse_confuse(parsed, text_lower)
        self._parse_tough(parsed, text_lower)
        self._parse_prevent(parsed, text_lower)
        self._parse_heal(parsed, text_lower)
        self._parse_draw(parsed, text_lower)
        self._parse_search(parsed, text_lower)
        self._parse_scout(parsed, text_lower)
        self._parse_ready(parsed, text_lower)
        self._parse_recursion(parsed, text_lower)
        self._parse_event_boost(parsed, text_lower)
        self._parse_stat_boosts(parsed, text_lower)
        self._parse_resource_riders(parsed, text_lower)
        self._parse_leader_effects(parsed, text_lower)
        self._parse_cost_reduction(parsed, text_lower)
        self._parse_minion_spawn(parsed, text_lower)
        self._parse_side_scheme_spawn(parsed, text_lower)
        self._parse_encounter_risks(parsed, text_lower)
        self._parse_cosmic_mechanics(parsed, text_lower)  # Must be before _parse_random_effects
        self._parse_random_effects(parsed, text_lower)
        self._parse_defeats(parsed, text_lower)
        self._parse_cancels(parsed, text_lower)
        self._parse_removals(parsed, text_lower)
        self._parse_extra_activation(parsed, text_lower)
        self._parse_misc_effects(parsed, text_lower)

        # Detect technique resolve (Lethal Intent: "resolve each of their Special")
        if re.search(r"resolve.*special", text_lower):
            parsed.technique_resolve = True
            
        # Mission Planning, Unified Strike, Cosmo: "allies/character does not take consequential damage"
        if re.search(r"allies.*?do not take consequential damage", text_lower) or \
           re.search(r"prevent all consequential damage", text_lower) or \
           re.search(r"does not take consequential damage", text_lower) or \
           "-1 consequential damage" in text_lower or "take no consequential damage" in text_lower:
            parsed.prevent_consequential_damage = True
            
        # Psychic Misdirection: "damage from that attack is dealt to the chosen enemy instead"
        if re.search(r"damage from that attack is dealt to.*?enemy instead", text_lower):
            parsed.redirect_attack = True

        # Detect form flips broadly
        if re.search(r"change (?:to .*? )?form\b", text_lower) or "change your form" in text_lower:
            parsed.form_flip = True
            # "Each other player may change to the form you are in" (Bodyslide)
            if re.search(r"each other player may change", text_lower):
                parsed.form_flip_other_players = True

        # PHASE 1: Detect hero form conditional bonuses
        # Angel: "this thwart ignores the crisis icon"
        if "angel" in text_lower and "this thwart" in text_lower and ("ignores the crisis" in text_lower or "ignores crisis" in text_lower):
            parsed.hero_form_bonus_type = "angel_ignore_crisis"
            parsed.hero_form_bonus_value = 1
            parsed.has_effects = True

        # Archangel: "this attack gains overkill and piercing"
        if "archangel" in text_lower and "this attack" in text_lower:
            # Check for overkill
            if "overkill" in text_lower:
                parsed.hero_form_bonus_is_overkill = True
                parsed.hero_form_bonus_type = "archangel_overkill_piercing"
            # Check for piercing
            if "piercing" in text_lower:
                parsed.hero_form_bonus_is_piercing = True
                if parsed.hero_form_bonus_type == "archangel_overkill_piercing":
                    parsed.hero_form_bonus_type = "archangel_overkill_and_piercing"
            # Otherwise just general archangel bonus
            if parsed.hero_form_bonus_type != "":
                parsed.has_effects = True

        # General hero form "ignores cost" bonus (various characters)
        if "angel" in text_lower and "ignores" in text_lower and ("cost" in text_lower or "radius" in text_lower or "use" in text_lower):
            parsed.hero_form_bonus_ignores_cost = True
            parsed.hero_form_bonus_value = 1
            parsed.has_effects = True

        if "replace that status card" in text_lower:
            parsed.status_swap = True

# PHASE 2: Multi-effect cost detection for event cards
        # Detect "lose X threat" or similar self-costs that are penalties
        threat_loss_match = re.search(r"lose\s+(\d+)\s+threat", text_lower)
        if threat_loss_match:
            parsed.self_threat_cost = int(threat_loss_match.group(1))
            parsed.has_effects = True

        # Detect "discard X" patterns as self-costs (events often have cost-discard constraints)
        discard_cost_match = re.search(r"discard\s+(\d+)", text_lower)
        if discard_cost_match and re.search(r"[;?!]\s*?deal|\s*?[;?!]\s*?remove", text_lower):
            parsed.self_discard_cost = int(discard_cost_match.group(1))
            parsed.has_effects = True

        # Detect sacrifice patterns as self-costs
        if "sacrifice" in text_lower and "?" in text_lower:
            parsed.self_sacrifice_cost = 1
            parsed.has_effects = True

        # Detect exhaust → ready patterns (pay exhaust for benefit)
        if re.search(r"exhaust.*?(?:\u2192|->|,|;|to ).*?ready", text_lower):
            parsed.self_exhaust_cost = 1
            parsed.has_effects = True

        # Detect "take X damage" as self-cost (Arctic Attack, etc.)
        self_dmg = re.search(r"take\s+(\d+)\s+damage.*?(?:to\s+)?(?:deal|remove)", text_lower)
        if self_dmg:
            parsed.self_damage_cost = int(self_dmg.group(1))
            parsed.has_effects = True

        # PHASE 2B: Generic split-effect detection for multi-paragraph cards
        # Look for cards with multiple effect lines separated by " takes " or " removes" patterns
        if "\n" in text and "? " in text:
            # Check if there are multiple effect declarations (affected by some variant)
            effect_counts = text_lower.count("? ") + text_lower.count("?") - text_lower.count("??")
            if effect_counts >= 1 and effect_counts <= 3:
                # Only mark split-effects if not already matched by self-cost patterns
                if (parsed.self_threat_cost == 0 and parsed.self_discard_cost == 0 and
                    parsed.self_sacrifice_cost == 0 and parsed.self_exhaust_cost == 0):
                    parsed.has_effects = True

        # PHASE 2C: Arrow notation cost patterns (cost + effect on same line)
        # Look for "→" as arrow indicating cost, and "take" "remove" following it
        arrow_patterns = re.findall(r"→\s*take\s+[\d.]+\s+damage", text_lower)
        if arrow_patterns or re.search(r"→\s*remove\s+[\d.]+\s+threat", text_lower):
            parsed.has_effects = True

        # Check for "cost → effect" pattern with multiple keywords (discard to heal, etc.)
        if "→" in text_lower and ("deal" in text_lower or "remove" in text_lower or "heal" in text_lower):
            parsed.has_effects = True

        # Detect "discard X" patterns as self-costs (events often have cost-discard constraints)
        discard_cost_match = re.search(r"discard\s+(\d+)", text_lower)
        if discard_cost_match and re.search(r"[;?!]\s*?deal|\s*?[;?!]\s*?remove", text_lower):
            parsed.self_discard_cost = int(discard_cost_match.group(1))
            parsed.has_effects = True

        # Detect sacrifice patterns as self-costs
        if "sacrifice" in text_lower and "?" in text_lower:
            parsed.self_sacrifice_cost = int(1)  # Simple 1-card sacrifice
            parsed.has_effects = True

        # Detect "exhaust → ready" patterns as self-costs (pay exhaust for benefit)
        # Must have explicit chain indicator (arrow, comma, period) between exhaust and ready
        # Excludes "ready your hero" alone (readying is benefit, not cost)
        if re.search(r"exhaust.*?(?:\u2192|->|,|;|to ).*?ready", text_lower):
            parsed.self_exhaust_cost = int(1)
            parsed.has_effects = True

        if "use your atk instead of your def" in text_lower:
            parsed.def_equals_atk = True
        # Also handle "use its ATK instead of its DEF" (The Best Defense)
        elif re.search(r"use (?:its|your) atk instead of (?:its|your) def", text_lower):
            parsed.def_equals_atk = True

        # 1. Hand Size Increases (Assess the Situation)
        hand_size_match = re.search(r"\+(\d+)\s+hand size", text_lower)
        if hand_size_match:
            parsed.hand_size_increase = int(hand_size_match.group(1))

        # 2. Threat to Damage Conversion (Great Responsibility / Not my Responsibility)
        if "threat would be placed" in text_lower and re.search(r"takes? it as damage instead", text_lower):
            parsed.threat_to_damage_conversion = True

        # 3. Damage Reduction by DEF (Stronger Together)
        if re.search(r"reduce (?:that )?damage by (?:your|their|your hero's|this|his|her) def", text_lower):
            parsed.damage_reduction_by_def = True
            # Mark it as a preventing damage effect so it's included in has_effects
            parsed.prevent_count = 1
        
        # 4. Stat Boost Based on Another Stat (Animal Instinct: "gets +X THW where X = ATK")
        if re.search(r"(?:gets?|gains?|has?)\s+\+\w+\s+thw.*?equal to.*?atk", text_lower):
            parsed.hero_thw_boost_equals_atk = True
            parsed.hero_thw_boost = 1  # Base value, valuer will use actual ATK
        elif re.search(r"gets? \+x thw.*?x is equal to.*?atk", text_lower):
            parsed.hero_thw_boost_equals_atk = True
            parsed.hero_thw_boost = 1

        # 5. Leader Scheme Action (The Futurist: "Your Iron Man leader schemes")
        if re.search(r"(?:leader|your hero) schemes\b", text_lower) or \
           re.search(r"leader thwart", text_lower):
            parsed.leader_scheme_action = True
            parsed.threat_equals_thw = True  # Scheme = remove threat equal to THW

        # 6. Add Cards from Discard to Hand (Tried and True)
        if re.search(r"add (?:up to )?(\d+) cards?.*?(?:from|in).*?discard.*?to.*?hand", text_lower):
            match = re.search(r"add (?:up to )?(\d+)", text_lower)
            if match:
                parsed.add_from_discard_to_hand = int(match.group(1))
                # This is like a draw effect for valuation purposes
                parsed.draw_count = max(parsed.draw_count, parsed.add_from_discard_to_hand)

        # 4. Dynamic Keywords (Cuts Both Ways)
        retaliate_match = re.search(r"gain(?:s)? retaliate (\d+)", text_lower)
        if retaliate_match:
            parsed.temp_retaliate = int(retaliate_match.group(1))

        # Mark if any effects found
        parsed.has_effects = bool(
            parsed.damage_amounts or parsed.threat_amounts or
            parsed.stun_count or parsed.confuse_count or parsed.tough_count or
            parsed.heal_amounts or parsed.draw_count or
            parsed.search_type or parsed.scout_cards_seen or parsed.scout_encounter_continuous or
            parsed.ready_target or parsed.recursion_type or
            parsed.cost_reduction or parsed.technique_resolve or
            parsed.encounter_tuck or parsed.ignore_cost_play or parsed.sneak_attack or
            parsed.free_ally_from_discard or parsed.encounter_cancel or
            parsed.damage_equals_sustained or parsed.damage_equals_damage_taken or
            parsed.threat_equals_damage_taken or parsed.scheme_cancel or
            parsed.damage_from_combined_atk or parsed.team_immunity or
            parsed.hand_redraw or parsed.free_ally_replay or
            parsed.cards_from_discard > 0 or parsed.status_swap or
            parsed.def_equals_atk or parsed.hero_counters > 0 or
            parsed.hand_size_increase > 0 or parsed.threat_to_damage_conversion or
            parsed.prevent_threat > 0 or parsed.temp_retaliate > 0 or
            parsed.play_ally_from_discard or parsed.damage_cap > 0 or
            parsed.counters_placed > 0 or
            parsed.defeat_minion or parsed.remove_attachment or
            parsed.cancel_treachery or parsed.cancel_attack or parsed.cancel_boost or parsed.remove_status or
            parsed.hero_atk_boost or parsed.hero_thw_boost or parsed.hero_def_boost or
            parsed.damage_equals_boost or parsed.damage_equals_atk or parsed.damage_equals_def or
            parsed.damage_equals_thw or parsed.threat_equals_thw or parsed.heal_equals_rec or
            parsed.shuffle_into_deck > 0 or
            parsed.threat_equals_atk or parsed.threat_equals_ally_thw or parsed.threat_equals_ally_cost or
            parsed.prevent_consequential_damage or parsed.redirect_attack or parsed.basic_power_boost > 0 or
            parsed.attack_to_scheme_redirect or parsed.minion_control or parsed.stat_swap or
            parsed.move_threat_amount > 0 or parsed.move_damage_hero_to_enemy or
            parsed.threat_spread or parsed.damage_immunity_defending or parsed.discard_protection or
            parsed.prevent_count > 0 or
            parsed.damage_reduction_by_def or parsed.damage_reduction_by_atk or
            parsed.hero_thw_boost_equals_atk or parsed.hero_atk_boost_equals_atk or parsed.hero_def_boost_equals_atk or
            parsed.leader_scheme_action or parsed.add_from_discard_to_hand or
            parsed.leader_counter_amount > 0 or parsed.leader_boost_card or
            parsed.leader_threat_move > 0 or parsed.leader_form_flip or
            parsed.leader_minion_move or
            parsed.shuffle_into_encounter_deck or parsed.remove_from_game_when_revealed or
            parsed.cannot_be_canceled or parsed.prevent_encounter_card_count > 0 or
            parsed.resource_gen_amount > 0 or parsed.hp_boost > 0 or
            parsed.extra_activation_type or parsed.keyword_grants or
            parsed.hero_rec_boost > 0 or parsed.enemy_stat_debuff > 0 or
            parsed.ally_limit_increase > 0 or parsed.minion_lockdown or
            parsed.threat_threshold_increase > 0 or parsed.death_prevention or
            parsed.damage_soak_hp > 0 or parsed.ally_tuck_play
        )

        # ── Static keyword detection (printed on the card itself) ──
        # Strip parenthetical expressions to avoid false positives from keyword
        # lists like "(overkill, piercing, or ranged)" in Directed Force.
        text_no_parens = re.sub(r'\([^)]*\)', '', text_lower)

        retaliate_match = re.search(r'\bretaliate (\d+)\b', text_no_parens)
        if retaliate_match:
            parsed.has_retaliate = int(retaliate_match.group(1))
            parsed.has_effects = True

        if re.search(r'\btoughness\b', text_no_parens):
            parsed.has_toughness = True
            parsed.has_effects = True

        # Ranged as static keyword (not "gains ranged" which is a keyword_grant)
        if re.search(r'\branged\b', text_no_parens) and not re.search(r'gains? ranged', text_no_parens):
            parsed.has_ranged = True
            parsed.has_effects = True

        # ── Condition tier classification ──
        parsed.condition_tier = self._classify_condition(text_lower)

        # ── Enters-play effect detection ──
        if re.search(r'(?:when|after)\b.*?\benters play\b', text_lower):
            parsed.is_enter_play_effect = True

        # ── Temporary ally detection ──
        if re.search(r'discard (?:him|her|it|this card|this ally) at the end of the round', text_lower):
            parsed.is_temporary_ally = True

        return parsed

    def _parse_triggers(self, parsed: ParsedEffects, text: str) -> None:
        if "<b>response</b>" in text or "forced response" in text:
            if "forced" in text:
                parsed.is_forced_response = True
            else:
                parsed.is_response = True
        elif "<b>interrupt</b>" in text or "<b>hero interrupt</b>" in text or "<b>forced interrupt</b>" in text:
            parsed.is_interrupt = True
        elif "<b>action</b>" in text:
            parsed.is_action = True
            if "alter-ego" in text:
                parsed.is_alter_ego_action = True
            elif "hero action" in text or "hero form" in text:
                parsed.is_hero_action = True

    def _parse_costs(self, parsed: ParsedEffects, text: str) -> None:
        parsed.requires_exhaust = "exhaust" in text
        parsed.requires_discard = bool(re.search(r"discard\b", text))
        parsed.requires_spend = bool(
            re.search(r"\b(spend|pay)\b", text)
            and not re.search(r"pay .*? cost", text)  # "pay its cost" is different
            and not re.search(r"spend this (?:card|resource)", text)  # spending the card itself is normal use
            and not re.search(r"spend \d+ .*?to repeat", text)  # optional repeat cost (Across the Spider-Verse)
            and not re.search(r"only spend \[", text)  # payment restriction, not extra cost (Crushing Blow)
        )
        # Detect number of resources to spend (e.g. "spend a [physical]" = 1)
        # Exclude optional repeat spends and payment restrictions ("only spend [physical]")
        if not re.search(r"spend \d+ .*?to repeat", text) and not re.search(r"only spend \[", text):
            spend_match = re.search(r"spend (?:a |\d+ )?\[", text)
            if spend_match:
                parsed.spend_cost = 1
            spend_num = re.search(r"spend (\d+)", text)
            if spend_num:
                parsed.spend_cost = int(spend_num.group(1))

        if re.search(r"exhaust (?:your hero|your identity|your alter-ego)", text, re.IGNORECASE):
            # "Hero Action (type): Exhaust your hero → effect" is the standard template where
            # the exhaust IS the inherent cost of the hero action, NOT an additional penalty.
            # (Text is already HTML-stripped and lowercased at this point.)
            hero_action_template = re.search(
                r"hero action\b.*?exhaust your hero",
                text, re.DOTALL
            )
            if not hero_action_template:
                parsed.exhaust_hero_cost = True

        # Counter-limited uses: "Uses (N X counters)" header (Web-Shooter, Hand Cannon, etc.)
        uses_match = re.search(r"\buses\s*\((\d+)\s+\w+\s+counters?\)", text)
        if uses_match:
            parsed.uses_count = int(uses_match.group(1))
        else:
            # "Enters play with N X counters on it/him" (Rocket Launcher, Hawkeye ally)
            enters_match = re.search(
                r"\benters\s+play\s+with\s+(\d+)\s+\w+\s+counters?\b", text
            )
            if enters_match:
                parsed.uses_count = int(enters_match.group(1))

        # Check for ally exhaust cost (Strength in Numbers, Mutant Peacekeepers)
        ally_match = re.search(r"exhaust (\d+) all(?:y|ies)", text)
        if ally_match:
            parsed.exhaust_ally_cost = int(ally_match.group(1))
        elif re.search(r"exhaust any number of.*?(?:allies|ally|x-men)", text):
            parsed.exhaust_ally_cost = 2  # Average 2 allies exhausted
        elif "exhaust wolverine and colossus" in text:
            parsed.exhaust_ally_cost = 2
            
        # Sacrifice ally cost (Save the Day)
        if re.search(r"defeat an ally.*?you control\s*\u2192", text):
            parsed.sacrifice_ally = True

        # PHASE 2: Multi-effect cost detection for event cards (self-costs)
        # Detect "lose X threat" patterns as self-costs (events sometimes lose threat as penalty)
        threat_loss_match = re.search(r"lose\s+(\d+)\s+threat", text)
        if threat_loss_match:
            parsed.self_threat_cost = int(threat_loss_match.group(1))

        # Detect "discard X" patterns in event cards when combined with effect indicators
        # Look for "discard X" or "discard the top/bottom card" when followed by effects
        discard_cost_match = re.search(r"discard(\s+\d+| the top card| the bottom card)", text, re.IGNORECASE)
        if discard_cost_match:
            # Check if there's an effect after the discard pattern
            # Pattern requires specific context indicators to distinguish cost from method
            effect_indicators = ["take.*?damage", "deal.*?damage", "remove.*?threat", "removes threat"]
            effect_pattern = "|".join(effect_indicators)
            if re.search(effect_pattern, text, re.IGNORECASE):
                # Count 1 discard for any discard cost (we could parse exact number later)
                parsed.self_discard_cost = 1

        # Detect sacrifice patterns as self-costs
        if "sacrifice" in text and "?" in text:
            # Try to parse exact count; default 1
            sacrifice_count_match = re.search(r"sacrifice\s+(\d+)", text, re.IGNORECASE)
            parsed.self_sacrifice_cost = int(sacrifice_count_match.group(1)) if sacrifice_count_match else 1

        # Detect "take X damage" patterns as self-costs (Arctic Attack, In Harm's Way)
        self_dmg_match = re.search(r"take\s+(\d+)\s+damage", text, re.IGNORECASE)
        if self_dmg_match:
            # Only count if it's followed by a benefit (deal damage, remove threat)
            benefit_pattern = r"(?:(?:take\s+\d+\s+damage).*?(?:to\s+)?(?:deal|remove|heal))"
            if re.search(benefit_pattern, text, re.IGNORECASE):
                parsed.self_damage_cost = int(self_dmg_match.group(1))

        # Detect "take X" (short form for damage taken as cost, e.g. Maximum Effort)
        # This also handles "Take any amount of damage" patterns
        if re.search(r"take\s+(?:any\s+)?(?:amount\s+of\s+)?damage", text, re.IGNORECASE):
            parsed.has_effects = True

    def _parse_restrictions(self, parsed: ParsedEffects,
                            text_orig: str, text: str) -> None:
        # Trait restrictions like [[AERIAL]], [[X-MEN]]
        # IMPORTANT: Only extract traits from play restrictions, NOT from effect conditions!
        # Play restriction: "Play only if your identity has the [[Aerial]] trait"
        # Effect condition: "If you have the [[Aerial]] trait, engage that enemy" <- NOT a restriction
        
        traits = self._RE_TRAIT.findall(text_orig)
        if traits:
            # Filter out traits that appear in "if you have" conditional clauses
            # These are effect conditions, not card restrictions
            filtered_traits = []
            for trait in traits:
                # Check if this trait appears in a conditional "if you have... trait" clause
                # These are effect-level conditions, not card restrictions
                pattern = f"if you have.*?\\[\\[{trait}\\]\\]"
                if not re.search(pattern, text_orig, re.IGNORECASE):
                    filtered_traits.append(trait)
            
            if filtered_traits:
                parsed.trait_restrictions = sorted(set(t.lower() for t in filtered_traits))

        # Form restriction
        if "hero form" in text and "alter-ego" not in text:
            parsed.form_restriction = "hero"
        elif "alter-ego" in text and "hero" not in text:
            parsed.form_restriction = "alter_ego"

        # Combat restriction: "cannot attack minions" reduces ATK value (Drax)
        if re.search(r"cannot attack minions", text):
            parsed.damage_per_variable = "no_minion_attack"  # flag for evaluator

    def _parse_damage(self, parsed: ParsedEffects, text: str) -> None:
        # PvP Civil War leader attack: "Your X leader attacks the enemy leader."
        # Deals base leader ATK + avg boost card damage to the enemy leader (villain target).
        # Stun/confuse conditional bonuses are parsed separately by _parse_stun/_parse_confuse.
        leader_atk_match = re.search(
            r"your ([\w-]+(?:\s+[\w-]+)?)\s+leader attacks the enemy leader",
            text, re.IGNORECASE
        )
        if leader_atk_match:
            from mcda.analytics.core.mechanic_values import PVP_LEADER_STATS
            leader_name = leader_atk_match.group(1).strip().lower()
            base_atk = PVP_LEADER_STATS.get(leader_name, 2)  # default 2 for unknown leaders
            avg_boost_icons = PVP_LEADER_STATS["avg_boost_icons"]
            parsed.damage_amounts = [round(base_atk + avg_boost_icons)]
            parsed.damage_target = "villain"  # enemy leader acts as the villain target
            return

        # Team-wide damage immunity: "cannot take damage until" (Go for Champions!)
        # Check first since it doesn't involve dealing damage
        if re.search(r"cannot take damage until", text):
            parsed.team_immunity = True
            return

        # Check for ATK-based damage: "Deal damage ... equal to your ATK"
        if re.search(r"deal damage.*?equal to your atk", text, re.IGNORECASE):
            parsed.damage_equals_atk = True
            # Damage amount set by card_evaluator using hero's actual ATK
        elif "equal to your def" in text:
            parsed.damage_equals_def = True
            parsed.damage_target = "enemy"
        elif re.search(r"equal to your (?:hero's )?thw", text):
            parsed.damage_equals_thw = True
            parsed.damage_target = "enemy"
        elif "take any amount of damage up to your remaining hit points" in text and "deal an equal amount" in text:
            parsed.damage_equals_damage_taken = True
            # Check for explicit cap (e.g., "to a maximum of 5")
            max_match = re.search(r"(?:to a maximum of|up to) (\d+)", text)
            if max_match:
                parsed.damage_equals_damage_taken_max = int(max_match.group(1))
                parsed.damage_amounts = [parsed.damage_equals_damage_taken_max]
            else:
                # No explicit cap - value at hero HP baseline (~10 for Deadpool)
                parsed.damage_equals_damage_taken_max = 0
                parsed.damage_amounts = [10]
            parsed.damage_target = "enemy"
            return
        # Check for sustained-damage: "X is the amount of damage you have sustained"
        elif re.search(r"damage you have sustained", text):
            parsed.damage_equals_sustained = True
        # Check for combined ATK damage (Mass Attack, Team Strike, As One!)
        elif re.search(r"(?:total|combined) (?:printed )?atk of.*?(?:allies|ally|character|colossus and wolverine)", text):
            parsed.damage_from_combined_atk = True
        elif re.search(r"damage.*?(?:equal to|for each).*?boost icon", text):
            parsed.damage_equals_boost = True
            if "1 more than" in text:
                parsed.damage_amounts.append(1)
        elif re.search(r"x is the printed cost", text):
            parsed.damage_amounts = [3]  # Baseline average for discarded supports (The Hard Call)
        elif "deal 0 damage" in text:
            # Royal Flush: "Deal 0 damage" multiple times
            instances = len(re.findall(r"deal 0 damage", text))
            if instances > 0:
                parsed.damage_amounts = [2] * instances  # Assume ~2 charge counters removed per instance
                parsed.damage_target = "enemy"
                return
        else:
            # Check for villain stage damage (Browbeat: "Deal X additional damage where X = villain's stage number (to a maximum of 3)")
            if re.search(r"(?:where|where x is).*?villain.*?stage", text, re.IGNORECASE):
                max_match = re.search(r"maximum of (\d+)", text)
                if max_match:
                    max_stage = int(max_match.group(1))
                    parsed.damage_equals_villain_stage = max_stage
                    # Also get the base damage (e.g. "Deal 2 damage")
                    base_match = re.search(r"deal (\d+) damage", text)
                    if base_match:
                        base_dmg = int(base_match.group(1))
                        parsed.damage_amounts = [base_dmg]
                    return
            
            # Check for X additional damage to a maximum of Y (Browbeat)
            x_add_match = re.search(r"deal x additional damage.*?maximum of (\d+)", text)
            if x_add_match:
                parsed.damage_amounts.append(int(x_add_match.group(1)))

            # Instead match: "deal X damage (Y damage instead if CONDITION)"
            # Base damage X is guaranteed; Y is the conditional upgrade (~50% chance).
            # Setting 'instead_conditional' prevents the generic conditional penalty
            # (0.3x) from applying, and the else-branch prevents double-counting.
            instead_match = re.search(r"deal (\d+) damage.*\((\d+) damage instead", text)
            if instead_match:
                base_dmg = int(instead_match.group(1))
                cond_dmg = int(instead_match.group(2))
                # Average the base and conditional amount (condition met ~50% of the time)
                parsed.damage_amounts = [round((base_dmg + cond_dmg) / 2.0)]
                # Mark type to prevent conditional penalty (base damage IS guaranteed)
                # and to skip the fallback regex below (avoids double-counting)
                parsed.damage_conditional_type = "instead_conditional"
                # Do NOT return early — let target detection continue below
            else:
                matches = self._RE_DAMAGE.findall(text)
                if matches:
                    parsed.damage_amounts.extend([int(m) for m in matches])
                # "deals N additional damage" — not caught by "deal N damage" regex
                # because of the word "additional" (e.g., Directed Force)
                addl_match = re.search(r"deals? (\d+) additional damage", text)
                if addl_match and not matches:
                    parsed.damage_amounts.append(int(addl_match.group(1)))

            if not parsed.damage_amounts:
                return

        # Check for variable damage (for each X discarded) - MAGIC ATTACK type
        for_each_match = re.search(r"deal (\d+) damage.*?for each ([a-z\s]+)(?:\s+discarded|\s+(?:you|your|it))", text, re.IGNORECASE)
        if for_each_match:
            base_dmg = int(for_each_match.group(1))
            variable_type = for_each_match.group(2).strip()
            parsed.damage_per_variable = variable_type
            # Extract the max count: "discard up to 5 cards" → count = 5
            # Must use "up to" pattern, not "max", to avoid "Max 1 per deck" matching
            count_match = re.search(r"up\s+to\s+(\d+)", text, re.IGNORECASE)
            if count_match:
                parsed.damage_variable_count = int(count_match.group(1))
            # Store base damage and indicate it's variable
            parsed.damage_amounts = [base_dmg]
            parsed.damage_is_conditional = False  # This is not conditional, it's variable
            parsed.damage_conditional_type = "variable_damage"  # Mark as handled to prevent conditional detection from overwriting

        # Check for ranged keyword on the attack itself (not in a keyword list)
        # Exclude parenthetical lists like "(overkill, piercing, or ranged)"
        text_no_parens_dmg = re.sub(r'\([^)]*\)', '', text.lower())
        if "ranged" in text_no_parens_dmg:
            parsed.damage_has_ranged = True

        # Check for modal abilities (Wasp Sting type - different actions)
        # Count "hero action" or "ally action" occurrences to detect multiple modes
        action_count = len(re.findall(r"(?:hero|ally) action.*?\(attack\)", text, re.IGNORECASE))
        if action_count > 1:
            # Multiple damage modes detected - extract each damage value
            # Use flexible regex to handle "deal a total of N damage" etc
            damage_modes_values = re.findall(r"deal[^0-9]*?(\d+) damage", text, re.IGNORECASE)
            if len(damage_modes_values) > 1:
                parsed.damage_modes = [{"amount": int(d), "index": i} for i, d in enumerate(damage_modes_values)]
                # Use the best case (highest damage) for default calculation
                parsed.damage_amounts = [max(int(d) for d in damage_modes_values)]
                parsed.damage_is_conditional = True
                parsed.damage_conditional_type = "form_based"

        # Check for multi-target damage (Beat 'Em Up type: villain and minions)
        if re.search(r"the villain and each minion", text, re.IGNORECASE) or \
           re.search(r"the villain and each minion engaged with (?:that|a) player", text, re.IGNORECASE):
            parsed.damage_targets = ["villain", "each_minion"]
            parsed.damage_target = "villain"  # Primary target
            parsed.damage_is_aoe = True
            # Keep damage_amounts as-is, it applies to each target
        elif re.search(r"each minion.*?deal.*?damage to an enemy", text, re.IGNORECASE):
            # Giant Stomp: "Deal 1 to each minion. Deal 8 to an enemy"
            parsed.damage_targets = ["each_minion", "single_enemy"]
        elif re.search(r"up to \d+ different enemies", text, re.IGNORECASE) and \
             re.search(r"each of them", text, re.IGNORECASE):
            # Thunderclap: "Choose up to N different enemies. Deal X damage to each of them."
            # Model as: deal X to villain + X to each of (N-1) minions.
            n_match = re.search(r"up to (\d+) different enemies", text, re.IGNORECASE)
            n_enemies = int(n_match.group(1))
            if parsed.damage_amounts:
                base_dmg = parsed.damage_amounts[0]
                parsed.damage_targets = ["villain"] + ["each_minion"] * (n_enemies - 1)
                parsed.damage_amounts = [base_dmg] * n_enemies
            parsed.damage_is_aoe = True

        # Conditional detection - REFINED to avoid false positives
        # Only mark as conditional if it's truly a condition (if/when/until)
        # NOT if it's form-restricted or play-restricted (handled separately)
        if not parsed.damage_conditional_type and "form" not in text.lower():
            if re.search(r"if you are in", text, re.IGNORECASE):
                parsed.damage_is_conditional = True
                parsed.damage_conditional_type = "form_based"
            else:
                # Remove play restriction prefix (e.g., "Play only if...")
                # These should NOT affect the damage's conditional status
                check_text = text
                play_restriction_end = check_text.lower().find("\n")
                if "play only if" in check_text[:play_restriction_end].lower() and play_restriction_end > 0:
                    check_text = check_text[play_restriction_end:]
                
                # Only mark as conditional if "if/when/until" comes AFTER the damage in the same sentence
                # This filters out play restrictions that come before the ability
                if re.search(r"deal \d+ damage [^\.]*? if (?!you are in)", check_text, re.IGNORECASE) or \
                   re.search(r"deal \d+ damage [^\.]*? when ", check_text, re.IGNORECASE) or \
                   re.search(r"deal \d+ damage [^\.]*? until ", check_text, re.IGNORECASE):
                    parsed.damage_is_conditional = True
                    parsed.damage_conditional_type = "requirement_based"

        # Target (only set if not already set by multi-target logic)
        if not parsed.damage_targets:
            if "each enemy" in text or "all enemies" in text or "each enemy character" in text:
                # "Each enemy" means villain + all minions in multiplayer context
                parsed.damage_targets = ["villain", "each_minion"]
                parsed.damage_target = "each_enemy"
                parsed.damage_is_aoe = True
            elif "each other enemy" in text:
                parsed.damage_target = "each_enemy"
                parsed.damage_is_splash = True
            elif "each minion" in text:
                parsed.damage_target = "each_minion"
                parsed.damage_is_aoe = True
            elif "the villain" in text:
                parsed.damage_target = "villain"
            elif "a minion" in text and not parsed.damage_targets:
                parsed.damage_target = "minion"
            else:
                parsed.damage_target = "enemy"

        # Modifiers
        parsed.damage_is_overkill = "overkill" in text
        parsed.damage_is_piercing = "piercing" in text

    def _parse_threat(self, parsed: ParsedEffects, text: str) -> None:
        # Normalize [per_hero] to 2P baseline: "N[per_hero]" means N per hero → N*2 at 2P.
        # Example: "Remove 3[per_hero] threat" → "Remove 6 threat" (2 heroes at 2P).
        text = re.sub(r'(\d+)\[per_hero\]', lambda m: str(int(m.group(1)) * 2), text)

        # Variable threat based on combined THW (Problem Solvers)
        # Check this first since it has no digit-based amount to match
        if re.search(r"remove.*?threat.*?(?:combined|total)\s*(?:thw|thwart)", text):
            parsed.threat_equals_combined_thw = True
            parsed.threat_amounts = [4]  # Baseline: 2 THW hero + 2 THW ally
            parsed.threat_target = "scheme"
            return
            
        # "Yoo-Hoo!" type: "take any amount of damage ... remove an equal amount of threat"
        # This has NO explicit cap, so value at hero HP baseline (~10 for Deadpool)
        if "take any amount of damage up to your remaining hit points" in text and "remove an equal amount" in text:
            parsed.threat_equals_damage_taken = True
            parsed.threat_equals_damage_taken_max = 0  # No explicit cap - use hero HP
            parsed.threat_amounts = [10]  # Value at hero HP baseline (Deadpool 10 HP)
            parsed.threat_target = "scheme"
            return
        
        # "You'll Pay for That!" type: "remove 1 threat for each damage taken (to a maximum of 5)"
        # This has an EXPLICIT cap, so use exactly that cap
        if re.search(r"remove.*?threat.*?for each.*?damage.*?(?:to a maximum of|up to)", text):
            parsed.threat_equals_damage_taken = True
            max_match = re.search(r"(?:to a maximum of|up to) (\d+)", text)
            max_val = int(max_match.group(1)) if max_match else 5
            parsed.threat_equals_damage_taken_max = max_val  # Explicit cap
            parsed.threat_amounts = [max_val]
            parsed.threat_target = "scheme"
            return

        if re.search(r"(?:equal to|where x is).*?your (?:hero's )?atk", text):
            parsed.threat_equals_atk = True
            parsed.threat_amounts = [2]  # Baseline hero ATK = 2
            parsed.threat_target = "scheme"
            return
            
        if re.search(r"equal to (?:that ally's|its) (?:printed )?(?:thw|cost)", text) or \
           re.search(r"equal to the (?:printed )?(?:thw|cost) of", text):
            if "cost" in text:
                parsed.threat_equals_ally_cost = True
            else:
                parsed.threat_equals_ally_thw = True
            parsed.threat_target = "scheme"
            if "discard" in text and "ally" in text:
                parsed.sacrifice_ally = True
            return
            
        if "equal to your thw" in text:
            parsed.threat_equals_thw = True
            parsed.threat_target = "scheme"
            return

        # Scheme cancellation (Psychic Manipulation): "removes threat instead of placing it"
        if re.search(r"removes? threat instead of placing", text):
            parsed.scheme_cancel = True
            return

        # Threat from total stats (Push Ahead): "total of your hero's THW, ATK, and DEF"
        if re.search(r"total of.*?thw.*?atk.*?def", text):
            parsed.threat_from_total_stats = True
            parsed.threat_amounts = [6]  # Baseline: THW 2 + ATK 2 + DEF 2
            parsed.threat_target = "scheme"
            return

        # Threat from counters (I am Groot): "number of growth counters"
        if re.search(r"number of.*?counters? on", text):
            parsed.threat_from_counters = True
            parsed.threat_amounts = [6]  # Baseline: mid-game counter accumulation
            parsed.threat_target = "scheme"
            return

        # "remove a total of up to N threat" (Agile Flight)
        up_to_match = re.search(r"remove.*?up to (\d+) threat", text)
        if up_to_match:
            parsed.threat_up_to = int(up_to_match.group(1))
            parsed.threat_amounts = [parsed.threat_up_to]
            parsed.threat_target = "scheme"
            return

        # Threat for exhausted allies (Mutant Peacekeepers)
        if re.search(r"remove \d+ threat.*?for each.*?exhausted", text):
            match = re.search(r"remove (\d+) threat", text)
            val = int(match.group(1)) if match else 1
            parsed.threat_amounts = [val * 2]  # Assume 2 allies
            parsed.threat_target = "scheme"
            return

        matches = self._RE_THREAT.findall(text)
        if not matches:
            # Also match "remove 2 threat from a scheme"
            alt = re.findall(r"remove (\d+) threat", text)
            if alt:
                matches = alt
        if not matches:
            # Broader: "remove ... N threat" with text in between
            broad = re.findall(r"remove.*?(\d+).*?threat", text)
            if broad:
                matches = broad
        if not matches:
            # Typo fallback: "remote" instead of "remove" in some card data
            typo = re.findall(r"remote (\d+) threat", text)
            if typo:
                matches = typo
        if not matches:
            return

        # X-cost overpay: "remove 2 threat ... (3 threat instead if you overpaid)"
        # When player pays resources (always for X-cost), use the higher value
        overpaid_match = re.search(r"(\d+) threat instead if you overpaid", text)
        if overpaid_match:
            matches = [overpaid_match.group(1)]

        parsed.threat_amounts = [int(m) for m in matches]

        # Variable multiplier: "for each card discarded" — scale by typical choice (4)
        if re.search(r"for each card discarded", text):
            if parsed.threat_amounts:
                parsed.threat_amounts = [parsed.threat_amounts[0] * 4]

        if "main scheme" in text:
            parsed.threat_target = "main_scheme"
        elif "side scheme" in text:
            parsed.threat_target = "side_scheme"
        else:
            parsed.threat_target = "scheme"

        # PvP Double Agent: "Place N threat on your leader's main scheme" = also beneficial.
        # Advancing YOUR leader's scheme is equivalent to forcing the opponent to thwart more.
        pvp_place_match = re.search(r"place (\d+) threat on your leader", text, re.IGNORECASE)
        if pvp_place_match:
            parsed.threat_amounts.append(int(pvp_place_match.group(1)))
            if not parsed.threat_target:
                parsed.threat_target = "main_scheme"

    def _parse_stun(self, parsed: ParsedEffects, text: str) -> None:
        if "stun" not in text and "stunned" not in text:
            return
        parsed.stun_count = 1

        # Target
        if "each enemy" in text or "all enemies" in text:
            parsed.stun_target = "each_enemy"
        elif "the villain" in text:
            parsed.stun_target = "villain"
        elif "a minion" in text:
            parsed.stun_target = "minion"
        else:
            parsed.stun_target = "enemy"

        # Counter-based (e.g., enters play with X counters)
        counter_match = self._RE_COUNTERS.search(text)
        if counter_match and "stun" in text:
            parsed.stun_is_counter = True
            parsed.stun_counters = int(counter_match.group(1))
            parsed.stun_count = parsed.stun_counters

    def _parse_confuse(self, parsed: ParsedEffects, text: str) -> None:
        if "confuse" not in text and "confused" not in text:
            return
        parsed.confuse_count = 1

        # Target
        if "the villain" in text:
            parsed.confuse_target = "villain"
        elif "a minion" in text:
            parsed.confuse_target = "minion"
        elif "each enemy" in text or "each enemy" in text:
            parsed.confuse_target = "each_enemy"
        else:
            parsed.confuse_target = "enemy"

        # Counter-based
        counter_match = self._RE_COUNTERS.search(text)
        if counter_match and "confuse" in text:
            parsed.confuse_is_counter = True
            parsed.confuse_counters = int(counter_match.group(1))
            parsed.confuse_count = parsed.confuse_counters

    def _parse_tough(self, parsed: ParsedEffects, text: str) -> None:
        if "tough" not in text:
            return
        parsed.tough_count = 1

        # Detect multiple targets: "give each of those characters a tough status card"
        # "those characters" refers to the 2 characters just named in the text.
        if re.search(r"give each of those characters.*?tough", text, re.IGNORECASE):
            parsed.tough_count = 2
        elif re.search(r"give each.*?characters?.*?tough status card", text, re.IGNORECASE):
            parsed.tough_count = 2

        if "toughness." in text or text.strip().startswith("toughness "):
            parsed.tough_is_keyword = True

        # Target
        if re.search(r"give (your|the) identity a tough", text):
            parsed.tough_target = "hero"
        elif re.search(r"give .*? leader .*? tough", text):
            parsed.tough_target = "leader"  # Civil War PvP: tough on your villain
        elif re.search(r"give .*? a tough", text):
            parsed.tough_target = "character"
        else:
            parsed.tough_target = "self"

    def _parse_prevent(self, parsed: ParsedEffects, text: str) -> None:
        if "prevent" not in text and "gets -" not in text and "reduce" not in text and "cannot take" not in text:
            return

        prevent_match = re.search(r"(?:prevent|reduce that amount by|reduce the amount of damage.*?by)\s+(?:up to\s+)?(x|\d+)", text, re.IGNORECASE)
        if prevent_match:
            val = prevent_match.group(1).lower()
            parsed.prevent_count = 2 if val == 'x' else int(val)
            parsed.prevent_target = "all damage"
        elif "prevent all" in text and ("damage" in text or "that attack" in text):
            # Shield Spell: "prevent all damage from this attack"
            parsed.prevent_count = 999  # Effectively all
            parsed.prevent_target = "all damage"
        elif "prevent all of that damage" in text:
            parsed.prevent_count = 999  # Effectively all
            parsed.prevent_target = "all damage"
        elif "equal to double your ATK" in text:
            parsed.prevent_count = 4  # Baseline: 2 ATK * 2
            parsed.prevent_target = "all damage"
        elif "by the number of boost icons" in text:
            parsed.prevent_count = 2
            parsed.prevent_target = "all damage"
            
        # Subdue: "gets -3 ATK"
        minus_atk = re.search(r"gets -(\d+)\s*atk", text)
        if minus_atk:
            parsed.prevent_count = int(minus_atk.group(1))
            parsed.prevent_target = "that attack"
            
        # 3. Threat Reduction/Prevention (Emergency)
        prevent_threat_match = re.search(r"reduce the amount of threat.*?by (\d+)", text)
        if prevent_threat_match:
            parsed.prevent_threat = int(prevent_threat_match.group(1))

        # "prevent that threat" after "when ... threat would be placed" (Serve and Protect).
        # Prevents the entire threat placement → model as avg villain SCH threat removed.
        if "prevent that threat" in text and "threat" in text:
            from mcda.analytics.core.mechanic_values import VILLAIN_STATS
            avg_sch = round(VILLAIN_STATS["avg_sch"])  # ~2
            parsed.prevent_threat = max(parsed.prevent_threat, avg_sch)

        # 6. Damage Cap (Energy Conversion)
        cap_match = re.search(r"cannot take more than (\d+) damage", text)
        if cap_match:
            parsed.damage_cap = int(cap_match.group(1))

    def _parse_heal(self, parsed: ParsedEffects, text: str) -> None:
        if "equal to your rec" in text or re.search(r"equal to (?:that alter-ego.s|their|your) rec(?:\s+stat)?", text):
            parsed.heal_equals_rec = True
            parsed.heal_target = "hero"
            
        # Break Time: Full team heal for stepping away from the table
        if "for every minute you were away from the game" in text:
            parsed.heal_amounts = [20]  # Assumes ~10 HP heal per hero for 2 players
            parsed.heal_target = "hero"
            return
        
        # Check for repeatable triggers like "each time you deal damage" (Schadenfreude)
        if "each time" in text:
            if "deal" in text and "damage" in text:
                parsed.heal_is_repeatable = True
                parsed.heal_trigger_type = "damage_dealt"
            elif "attack" in text:
                parsed.heal_is_repeatable = True
                parsed.heal_trigger_type = "attack"
            elif "defeated" in text or "defeat" in text:
                parsed.heal_is_repeatable = True
                parsed.heal_trigger_type = "minion_defeated"
            
        # Regenerative Longevity / Dual Heal
        multi_heal = re.search(r"(?:heal|recover) (?:up to )?(\d+).*?(?:and|\.|,)\s*(?:heal|recover)?\s*(?:up to )?(\d+)", text)
        if not multi_heal:
            # If using "remove/move", explicitly mandate "damage" so we don't accidentally match threat
            multi_heal = re.search(r"(?:remove|move) (?:up to )?(\d+) damage.*?(?:and|\.|,)\s*(?:remove|move)?\s*(?:up to )?(\d+) damage", text)
            
        if multi_heal:
            parsed.heal_amounts = [int(multi_heal.group(1)), int(multi_heal.group(2))]
            parsed.heal_target = "character"
            return

        matches = re.findall(r"(?:heal|recover) (?:up to |a total of )?(\d+)", text)
        if not matches:
            matches = re.findall(r"(?:remove|move) (?:up to )?(\d+) damage", text)
            
        if not matches:
            return
        parsed.heal_amounts = [int(m) for m in matches]

        if any(x in text for x in ["your hero", "a character", "any character",
                                    "a friendly character", "an identity"]):
            parsed.heal_target = "hero"
        elif any(x in text for x in ["an ally", "another character"]):
            parsed.heal_target = "ally"
        elif any(x in text for x in ["itself", "this character", "from himself",
                                     "from herself", "from itself"]):
            parsed.heal_target = "self"
        else:
            parsed.heal_target = "unknown"

    def _parse_draw(self, parsed: ParsedEffects, text: str) -> None:
        # Skip search effects that mention "add to hand"
        if "search your deck" in text or "add it to your hand" in text:
            if "draw" not in text:
                return

        # Hand redraw: "draw up to your (printed) hand size" (Mulligan, Split Personality)
        if re.search(r"draw.*?(?:up to )?(?:your )?(?:printed )?hand size", text):
            parsed.hand_redraw = True
            parsed.draw_count = 0  # Don't count as regular draw; valued separately
            return

        # Draw per ally exhausted (Strength in Numbers)
        if re.search(r"draw \d+ cards?.*?for each.*?exhausted", text):
            match = re.search(r"draw (\d+) card", text)
            val = int(match.group(1)) if match else 1
            parsed.draw_count = val * 2  # Assume 2 allies
            return

        # Draw per resource spent (Moon Girl: "draw 1 card for each [mental] resource")
        if re.search(r"draw \d+ cards?.*?for each.*?resource", text):
            match = re.search(r"draw (\d+) card", text)
            val = int(match.group(1)) if match else 1
            parsed.draw_count = val * 2  # Assume 2 matching resources on average
            parsed.draw_is_conditional = False  # Guaranteed on play
            return

        match = self._RE_DRAW.search(text)
        if not match:
            return

        # "choose one" draw (take best option)
        if "choose one" in text:
            if "draw 3 cards" in text:
                parsed.draw_count = 3
            elif "draw 2 cards" in text:
                parsed.draw_count = 2
            return

        parsed.draw_count = int(match.group(1))

        # Conditional draws: "after X happens, draw Y"
        # NOT conditional if triggered by the card's own entry (guaranteed on play)
        if "after" in text and not re.search(r"after you spend this card", text):
            if re.search(r"after you play \w+ from your hand", text):
                # Entry draw (Ironheart, etc.) — guaranteed when you play the card
                parsed.draw_is_conditional = False
            else:
                parsed.draw_is_conditional = True
            if "defeats a side scheme" in text or "side scheme is defeated" in text:
                parsed.draw_condition = "defeats_side_scheme"
            elif "damages a confused enemy" in text:
                parsed.draw_condition = "damages_confused"
            else:
                parsed.draw_condition = "generic_after"
            parsed.draw_is_accelerating = False

        # Non-accelerating draws
        if "each player draws 1 card" in text:
            parsed.draw_count = 2  # num_players default
            parsed.draw_is_accelerating = False

    def _parse_search(self, parsed: ParsedEffects, text: str) -> None:
        # Standard search from deck
        if "search your deck and discard pile" in text:
            if "put" in text and "into play" in text:
                parsed.search_type = "deck_and_discard"
                parsed.search_put_into_play = True
            elif "add it to your hand" in text or "add them to your hand" in text or "adds that card to their hand" in text:
                parsed.search_type = "deck_and_discard"
            else:
                parsed.search_type = "deck_and_discard"
        elif "search your deck" in text:
            if "put" in text and "into play" in text:
                parsed.search_type = "deck"
                parsed.search_put_into_play = True
            elif "add to your hand" in text or re.search(r"adds? (?:that card|it|them) to their hand", text):
                parsed.search_type = "deck"
            else:
                parsed.search_type = "deck"
        elif "search the top" in text or "searches the top" in text:
            parsed.search_type = "top_x"
            top_match = re.search(r"top (\d+|x)", text)
            if top_match:
                val = top_match.group(1)
                parsed.search_cards_seen = 3 if val == "x" else int(val)
            else:
                parsed.search_cards_seen = 3
        elif "from your discard pile" in text and "add" in text:
            parsed.search_type = "discard_pile"
            parsed.search_put_into_play = "into play" in text
        elif "search your discard pile" in text:
            parsed.search_type = "discard_pile"
            parsed.search_put_into_play = "into play" in text
            # Free ally play: put into play without paying printed cost
            if ("ally" in text and "into play" in text
                    and "pay" not in text):
                parsed.free_ally_from_discard = True
        elif "discard cards from the top of your deck until" in text:
            parsed.search_type = "discard_until"
            parsed.search_put_into_play = "into play" in text  # Summoning Spell: discard until ally → into play
        elif "discard the top" in text and "add" in text and "to your hand" in text:
            parsed.search_type = "discard_top_keep"
        elif "name a card type" in text and "discard the top card" in text:
            parsed.search_type = "prediction"
        elif "search" in text and "encounter deck" in text:
            parsed.search_type = "encounter"

        # Free ally play from hand (Joining Forces, Sneak Attack)
        if re.search(r"put.*?(?:ally|allies).*?into play from.*?(?:hand|discard)", text) or \
           re.search(r"choose an ally in your hand.*?put .*?into play", text) or \
           re.search(r"put (?:him|her|it|them) into play under your control", text):
            # Count how many allies (look for "1 ... ally and 1 ... ally" pattern)
            ally_count = len(re.findall(r"\b1\b.*?ally", text))
            if ally_count < 2:
                ally_count = 1
            parsed.free_ally_from_discard = True
            parsed.free_ally_count = ally_count
            
            if "end of the phase" in text and "discard" in text:
                parsed.sneak_attack = True

        # Ignore resource cost (Chaos Magic: "ignoring its resource cost")
        if re.search(r"ignoring (?:its |the )?(?:resource )?cost", text):
            if "play a card from your hand" in text or "play.*?from.*?hand" in text:
                parsed.ignore_cost_play = True

        # Shuffle from discard into deck (Ancestral Knowledge)
        deck_rec = re.search(r"(?:choose|shuffle|return) (?:up to )?(\d+).*?into your deck", text)
        if deck_rec:
            parsed.shuffle_into_deck = int(deck_rec.group(1))

        # Free ally replay from board (Mutant Mayhem): return ally to hand, replay for free
        if re.search(r"return.*?to.*?hand.*?play.*?ignoring", text):
            # Count allies from trait patterns: "an [[X]] ally and an [[Y]] ally"
            ally_count = len(re.findall(r"\ban\b.*?ally", text))
            if ally_count < 2:
                ally_count = 2
            parsed.free_ally_replay = True
            parsed.free_ally_replay_count = ally_count
            
        # 5. Play from Discard (Make the Call)
        if "discard pile" in text and "put that ally into play" in text:
            parsed.play_ally_from_discard = True

        # Med Lab: save ally from consequential damage and replay for free
        if re.search(r"play the ally here as if it was in your hand", text):
            parsed.free_ally_from_discard = True
            parsed.free_ally_count = 1

    def _parse_scout(self, parsed: ParsedEffects, text: str) -> None:
        # Continuous encounter deck scouting (Sector Scan)
        if re.search(r"look at the top card of the encounter deck at any time", text):
            parsed.scout_encounter_continuous = True

        # Skip shuffle effects (no useful scouting)
        if "shuffle the encounter deck" in text or "shuffle that deck" in text:
            return

        # Skip if already parsed as search
        if parsed.search_type:
            return

        match = self._RE_LOOK_TOP.search(text)
        if match:
            val = match.group(1)
            parsed.scout_cards_seen = 3 if val == 'x' else int(val)
        elif self._RE_LOOK_TOP_SINGULAR.search(text):
            parsed.scout_cards_seen = 1

        if parsed.scout_cards_seen == 0 and not parsed.scout_encounter_continuous:
            return

        parsed.scout_reorder = "put the rest back in any order" in text
        parsed.scout_add_to_hand = "add that card to your hand" in text
        parsed.scout_is_player_deck = "player deck" in text

    def _parse_ready(self, parsed: ParsedEffects, text: str) -> None:
        if "ready" not in text and "without exhausting" not in text:
            return

        # Check for count: "ready up to 3" or "ready 3"
        up_to_match = re.search(r"ready\s+(?:up to\s+)?(\d+)", text, re.IGNORECASE)
        if up_to_match:
            parsed.ready_count = int(up_to_match.group(1))
        elif "ready them" in text or "those characters" in text:
            # "Ready those characters" implies multiple
            parsed.ready_count = 2  # Minimum for plural
        else:
            parsed.ready_count = 1  # Default: ready 1 target

        if "ready your hero" in text:
            parsed.ready_target = "hero"
        elif re.search(r"ready each (?:\[\[.*?\]\]\s+)?character", text, re.IGNORECASE):
            # "Ready each [[Avenger]] character" — readies all characters in play.
            # Model as readying avg 2 characters (hero + 1 ally).
            parsed.ready_target = "character"
            if parsed.ready_count <= 1:
                parsed.ready_count = 2
        elif "ready an ally" in text:
            parsed.ready_target = "ally"
        elif re.search(r"ready (?:a |that |another )?(?:\[\[.*?\]\]\s+)?(?:[a-z-]+\s+)?character", text):
            # Handles "ready another [[avenger]] character" and "ready a character"
            parsed.ready_target = "character"
        elif "ready allies" in text or "ready [[AERIAL]]" in text or "ready AERIAL" in text:
            parsed.ready_target = "ally"  # Flying Formation
        elif "ready a support" in text or "ready an upgrade" in text:
            parsed.ready_target = "support_upgrade"
        elif "ready each" in text and "[[tech]]" in text:
            # Reload: "Ready each tech upgrade you control"
            parsed.ready_target = "support_upgrade"
        elif "without exhausting" in text and "defender" in text:
            parsed.ready_target = "hero"  # Effectively saves an exhaust
        elif "ready" in text and "each" in text and "weapon" in text:
            parsed.ready_target = "hero_and_weapons"
            parsed.ready_count = 3  # Hero + 2 weapons
        elif "ready him" in text or "ready her" in text or "ready it" in text:
            parsed.ready_target = "self"
        elif "ready" in text:
            # Generic ready - only count if "ready" appears as a verb
            if re.search(r"\bready\b", text):
                parsed.ready_target = "unknown"

    def _parse_recursion(self, parsed: ParsedEffects, text: str) -> None:
        has_return = "return" in text or "returns" in text
        has_to_hand = "to your hand" in text or "to their hand" in text

        # Play from discard pile (Lockjaw: "you may play X from your discard pile")
        if re.search(r"play \w+ from your discard pile", text):
            parsed.recursion_type = "action"
            parsed.play_ally_from_discard = True
            parsed.has_effects = True
            return

        if not has_return and not has_to_hand:
            return

        if has_return and has_to_hand:
            if "action" in text or "exhaust" in text:
                parsed.recursion_type = "action"
            elif "interrupt" in text or "defeated" in text or "when" in text:
                parsed.recursion_type = "interrupt"
            elif "end of the phase" in text or "end of the round" in text:
                parsed.recursion_type = "end_of_phase"
            else:
                parsed.recursion_type = "generic"
        elif "add" in text and ("to your hand" in text or "to their hand" in text):
            if "when defeated" in text or "excess" in text:
                parsed.recursion_type = "defeated"
            else:
                parsed.recursion_type = "generic"

    def _parse_cost_reduction(self, parsed: ParsedEffects, text: str) -> None:
        """Detect cost reduction effects (Squared Off, Meditation, Sure Gamble, etc.).

        Patterns matched:
        - "reducing its cost by N" (Squared Off)
        - "reducing its resource cost by N" (Meditation, Team-Building Exercise)
        - "reduce the resource cost of the next ... by N" (Sure Gamble, Welcome Aboard)
        - "reduce the cost of the next ... by N" (Deft Focus, Avengers Tower)
        """
        # Pattern: "reducing its (resource) cost by N"
        m = re.search(r"reducing its (?:resource )?cost by (\d+)", text)
        if m:
            parsed.cost_reduction = int(m.group(1))
            # Detect target from context
            if "ally" in text:
                parsed.cost_reduction_target = "ally"
            elif "event" in text:
                parsed.cost_reduction_target = "event"
            else:
                parsed.cost_reduction_target = "any"
            return

        # Pattern: "reduce the cost to play [this card] by N" (Martinex, Yondu)
        m = re.search(r"reduce the cost to play \w+ by (\d+)", text)
        if m:
            parsed.cost_reduction = int(m.group(1))
            parsed.cost_reduction_target = "self"
            parsed.has_effects = True
            return

        # Pattern: "reduce the (resource) cost of the next [TYPE] ... by N"
        m = re.search(
            r"reduce (?:the )?(?:resource )?cost of the next.*?by (\d+)", text
        )
        if m:
            parsed.cost_reduction = int(m.group(1))
            # Detect target type
            if "ally" in text and "or support" not in text:
                parsed.cost_reduction_target = "ally"
            elif "event" in text:
                parsed.cost_reduction_target = "event"
            elif "superpower" in text:
                parsed.cost_reduction_target = "superpower"
            elif re.search(r"\[\[", text):
                parsed.cost_reduction_target = "trait"
            else:
                parsed.cost_reduction_target = "any"
            return

        # Pattern: "reduce the cost to play ... by N" (self-cost reduction like Tooth and Claw)
        # These reduce the card's own cost, not a separate card — skip for cost_reduction
        # (handled implicitly by the card's printed cost in the evaluator)

        # Pattern: "reduce ... cost ... to 0" (Recruitment Drive: "reduce the resource cost of the next ally ... to 0")
        # Treat as cost_reduction = 3 (average ally cost, calibrated)
        if not parsed.cost_reduction:
            m = re.search(r"reduce (?:the )?(?:resource )?cost.*?to 0", text)
            if m:
                parsed.cost_reduction = 3  # CALIBRATED: avg ally cost
                parsed.cost_reduction_target = "ally" if "ally" in text else "any"

    def _parse_minion_spawn(self, parsed: ParsedEffects, text: str) -> None:
        # Pattern 1: Nemesis minion spawn (Face the Past, Shadow of the Past)
        if "nemesis minion" in text:
            if "reveal it" in text or ("put" in text and "into play" in text):
                parsed.minion_spawn_type = "nemesis_minion"
                return

        # Pattern 2: Encounter minion put into play (Come Get Me Bub!)
        if re.search(r"put (?:that |a |an |\d+ )?minion into play", text):
            parsed.minion_spawn_type = "encounter_minion"
            return

        # Pattern 2b: Conditional minion from milled cards (Infiltration)
        # "put 1 minion discarded this way into play" — only if minion was milled
        if re.search(r"put \d+ minion discarded.*?into play", text):
            parsed.minion_spawn_type = "encounter_minion"
            parsed.minion_spawn_conditional = True  # Only spawns if minion was among milled
            return

        # Pattern 3: Discard from encounter deck until minion, then into play
        if ("discard" in text and "encounter deck" in text
                and "until" in text and "minion" in text):
            if "into play" in text or "engaged with you" in text:
                parsed.minion_spawn_type = "encounter_minion"

    def _parse_event_boost(self, parsed: ParsedEffects, text: str) -> None:
        """Detect resource/upgrade cards that boost event effects.

        Patterns matched:
        - Resource: "that event deals N additional damage" (Aggressive Energy)
        - Resource: "that event removes N additional threat" (Passion for Justice)
        - Upgrade: "increase the amount of damage that event deals by N" (Embiggen!)
        - Upgrade: "increase the amount of damage that event deals by its printed cost"
          (Honed Technique)
        """
        # Fixed boost: "that event deals N additional damage" — must reference
        # boosting ANOTHER event (resource/upgrade pattern), not the card's own effect.
        # Directed Force: "that attack deals 2 additional damage" is the card's own effect.
        dmg_boost = re.search(r"that event deals? (\d+) additional damage", text)
        if dmg_boost:
            parsed.event_damage_boost = int(dmg_boost.group(1))

        # Upgrade boost: "increase the amount of damage that event deals by N"
        if not dmg_boost:
            upgrade_boost = re.search(
                r"increase the amount of damage that event deals? by (\d+)", text)
            if upgrade_boost:
                parsed.event_damage_boost = int(upgrade_boost.group(1))

        # Variable boost: "increase the amount of damage that event deals by its printed cost"
        # (Honed Technique) - average event cost is ~2, so use 2 as estimate
        if not dmg_boost and re.search(
                r"increase the amount of damage.*?by (?:its |the )?printed cost", text):
            parsed.event_damage_boost = 2  # average printed cost of attack events

        # Threat boost: "that event removes N additional threat"
        thw_boost = re.search(r"removes? (\d+) additional threat", text)
        if thw_boost:
            parsed.event_threat_boost = int(thw_boost.group(1))

    def _parse_stat_boosts(self, parsed: ParsedEffects, text: str) -> None:
        """Detect stat boosts for heroes and allies (+ATK, +THW, +DEF)."""
        atk_match = re.search(r"\+(\d+)\s*atk", text)
        thw_match = re.search(r"\+(\d+)\s*thw", text)
        def_match = re.search(r"\+(\d+)\s*def", text)

        is_ally_boost = "ally" in text and "hero" not in text and "identity" not in text

        if atk_match:
            if is_ally_boost:
                parsed.ally_atk_boost = int(atk_match.group(1))
            else:
                parsed.hero_atk_boost = int(atk_match.group(1))
            parsed.has_effects = True

        if thw_match:
            if is_ally_boost:
                parsed.ally_thw_boost = int(thw_match.group(1))
            else:
                parsed.hero_thw_boost = int(thw_match.group(1))
            parsed.has_effects = True
                
        if def_match:
            if not is_ally_boost:
                parsed.hero_def_boost = int(def_match.group(1))
            parsed.has_effects = True

        # Team-wide buff detection: "each ally you control gets +N ATK"
        if is_ally_boost and re.search(r"each ally", text):
            parsed.is_team_wide_buff = True
                
        # Basic power boost: "+2 to that power" (Rapid Growth)
        basic_match = re.search(r"\+(\d+) to that power", text)
        if basic_match:
            parsed.basic_power_boost = int(basic_match.group(1))
            
        # "You Got This!" / "Unified Strike": add matching power
        if re.search(r"add .*? matching power", text):
            parsed.basic_power_boost = 2

        # Variable stat boost: "exhaust up to N cards, +1 for each" (Dum Dum Dugan)
        m = re.search(r"exhaust up to (\d+).*?for each.*?\+(\d+) to that power", text)
        if m:
            max_cards = int(m.group(1))
            per_card = int(m.group(2))
            # Assume ~2 cards exhausted on average
            parsed.basic_power_boost = min(per_card * 2, per_card * max_cards)

    def _parse_resource_riders(self, parsed: ParsedEffects, text: str) -> None:
        """Detect resource card rider effects.

        - Exhaust-for-resources: "exhaust up to N ... generate the printed resources"
          (Organizational Support)
        """
        # Exhaust-for-resources: "exhaust up to N ... generate the printed resources"
        exhaust_res = re.search(r"exhaust up to (\d+).*?generate.*?printed resource", text)
        if exhaust_res:
            parsed.exhaust_resource_count = int(exhaust_res.group(1))

        # Charge counters: "place N charge counter" (Molecular Acceleration → Gambit)
        charge_match = re.search(r"place (\d+) charge counter", text)
        if charge_match:
            parsed.charge_counter_amount = int(charge_match.group(1))

        # All-purpose counter: "place N all-purpose counter" (Special Funding)
        if re.search(r"place \d+ all-purpose counter", text):
            parsed.all_purpose_counter = True

        # Deck top recovery: "put ... from your discard pile on top of your deck" (Salvage)
        if re.search(r"put .+? from .+? discard pile on top of .+? deck", text):
            parsed.deck_top_recovery = True

        # Acceleration tokens: "for each acceleration token" (Montage)
        accel_match = re.search(r"for each acceleration token.*?max.*?(\d+)", text)
        if accel_match:
            parsed.acceleration_resource = int(accel_match.group(1))

        # Hand size exempt: "does not count toward your hand size" (Worldmind)
        if "does not count toward your hand size" in text:
            parsed.hand_size_exempt = True

        # Progress counter: "place N progress counter" (Stroke of Genius / Stature)
        progress_match = re.search(r"place (\d+) progress counter", text)
        if progress_match:
            parsed.progress_counter = int(progress_match.group(1))

        # Hero/Upgrade counters (Fruition, etc.)
        hc_match = re.search(r"place (\d+) (?:growth|power|energy|web|toon|venom|chi|judo|reflection|ammo|arrow|medical|snoop) counters?", text)
        if hc_match:
            parsed.hero_counters += int(hc_match.group(1))
            
        # 7. Counter Placement (Super Spies)
        counter_match = re.search(r"place a total of (\d+) .*?counters", text)
        if counter_match:
            parsed.counters_placed += int(counter_match.group(1))

        # Resource generation via exhaust:
        # "<b>Resource</b>: Exhaust X → generate a [wild] resource"
        # After text processing (→ becomes space), pattern: "generate a [type] resource"
        res_gen_match = re.search(
            r"generate\s+(?:a\s+)?\[(?:physical|mental|energy|wild)\]\s*resource",
            text
        )
        if res_gen_match:
            parsed.resource_gen_amount = 1
            parsed.resource_gen_wild = "[wild]" in text

        # HP boost: "+N hit points" (Mark V Armor, Reinforced Suit, etc.)
        hp_match = re.search(r"\+(\d+)\s+hit\s+points?", text)
        if hp_match:
            parsed.hp_boost = int(hp_match.group(1))

    def _parse_leader_effects(self, parsed: ParsedEffects, text: str) -> None:
        """Detect Civil War PvP leader-specific effects.

        These only activate in competitive mode and target the player's
        leader (villain fighting in the enemy's game area).
        """
        # "place N [type] counters on your ... leader's ... attachment"
        counter_match = re.search(r"place (\d+) .+? counters? on your .+? leader", text)
        if counter_match:
            parsed.leader_counter_amount = int(counter_match.group(1))

        # "give your ... leader a facedown boost card"
        if re.search(r"give your .+? leader a facedown boost card", text):
            parsed.leader_boost_card = True

        # "move N threat from ... to your leader's ..."
        threat_move = re.search(r"move (\d+) threat from .+? to your leader", text)
        if threat_move:
            parsed.leader_threat_move = int(threat_move.group(1))

        # "flip your ... leader's ... attachment"
        if re.search(r"flip your .+? leader", text):
            parsed.leader_form_flip = True
            
        # Move minion to enemy team (Recruited by Cap)
        if "enemy team" in text and "minion" in text and "engages" in text:
            parsed.leader_minion_move = True

    def _parse_cosmic_mechanics(self, parsed: ParsedEffects, text: str) -> None:
        """Detect cosmic entity card mechanics (Eternity, cosmic cards).
        
        These cards shuffle into the encounter deck, get revealed later,
        and provide benefits when revealed.
        """
        # Shuffle this card into encounter deck action (Eternity: "Action: Shuffle this card into the encounter deck")
        if re.search(r"shuffle (?:this card|this|it) into (?:the )?encounter deck", text):
            parsed.shuffle_into_encounter_deck = True

        # When revealed: remove this card from game (Eternity: "When Revealed: ... remove this card from the game")
        if re.search(r"remove (?:this card|this|it) from the game", text):
            parsed.remove_from_game_when_revealed = True

        # Cannot be canceled (Eternity: "This effect cannot be canceled")
        if re.search(r"(?:this|that|the) (?:effect|ability|card) cannot be (?:canceled|cancelled)", text):
            parsed.cannot_be_canceled = True

        # Prevent encounter phase effects (cosmic cards prevent next villain phase card from acting)
        if re.search(r"prevent.*?encounter.*?(?:card|activation)", text):
            prevent_match = re.search(r"prevent (?:up to )?(\d+)", text)
            if prevent_match:
                parsed.prevent_encounter_card_count = int(prevent_match.group(1))
            else:
                # Default to 1 if not specified
                parsed.prevent_encounter_card_count = 1

    def _parse_encounter_risks(self, parsed: ParsedEffects, text: str) -> None:
        """Detect treachery reveal and encounter deck milling risks."""
        # Treachery reveal: "reveal that treachery", "reveal a treachery"
        if re.search(r"reveal .*(?:a |that )?treachery", text):
            parsed.treachery_reveal = True

        # Encounter card cancel: "cancel all of its effects and discard it"
        # Also: "cancel all effects of one" (Intelligence: no explicit "discard")
        if re.search(r"cancel.*?effects.*?discard", text) or re.search(r"cancel (?:all )?effects? of (?:one|that|it)", text):
            parsed.encounter_cancel = True

        # Encounter card swap/manipulation (Intelligence): "swap any number of those cards"
        # Treat like encounter_cancel — choosing which cards players receive is equivalent value
        if re.search(r"swap any number of those cards", text):
            parsed.encounter_cancel = True

        # Encounter deck tuck: player removes a card from the encounter deck
        # This is a BENEFIT, not a cost — it permanently thins the encounter deck
        if re.search(r"tuck.*?under (?:your |the )?(?:identity|silk|hero)", text):
            parsed.encounter_tuck = True

        # Encounter deck milling: discarding from encounter deck until something
        # Only a penalty if it's forced (not followed by a tuck/removal)
        if re.search(r"discard .*? from .*(?:the |your )?encounter deck", text):
            if not parsed.encounter_tuck:
                parsed.encounter_mill = True

    def _parse_random_effects(self, parsed: ParsedEffects, text: str) -> None:
        """Detect random/uncontrolled triggers (cosmic entity effects, delayed activations)."""
        # Debug: print what we're checking
        # print(f"[DEBUG] _parse_random_effects: shuffle={parsed.shuffle_into_encounter_deck}, 'revealed' in text={'revealed' in text}")
        
        # Cosmic entity pattern: shuffle into encounter deck = delayed, uncontrolled activation
        if parsed.shuffle_into_encounter_deck:
            parsed.effect_is_delayed = True
            parsed.effect_is_uncontrolled = True
            parsed.effect_is_random = True
            parsed.random_trigger_type = "encounter_reveal"
            # print(f"[DEBUG] Set flags for shuffle_into_encounter_deck")
        
        # Pattern: "when ... is revealed" (enemy reveals card, random chance when it happens)
        if re.search(r"when .*? (?:is )?revealed", text):
            # Skip if it's a player action like "when you reveal a card"
            if "when you reveal" not in text.lower():
                # Skip CANCEL/IGNORE effects: canceling a revealed card is CERTAIN
                # (no timing uncertainty for the player), so no random penalty.
                if not re.search(r"\bcancel\b|\bignore\b", text.lower()):
                    parsed.effect_is_delayed = True
                    parsed.effect_is_uncontrolled = True
                    parsed.random_trigger_type = "encounter_reveal"
                # print(f"[DEBUG] Set flags for 'when revealed' pattern")
        
        # Pattern: "Response (turn)" with uncontrolled triggers
        if parsed.is_response and re.search(r"when .*?(?:would|is|enters)", text):
            # These activate based on encounter deck events, not player choice
            parsed.effect_is_uncontrolled = True
            # print(f"[DEBUG] Set uncontrolled for response trigger")
            
        # Pattern: "when ... would be damaged/defeated" (preventative, not immediate)
        if re.search(r"when .{1,30}would be (?:damaged|defeated)", text):
            parsed.effect_is_delayed = True
            parsed.effect_is_uncontrolled = True
            # Value depends on whether the triggering event happens
            if not parsed.effect_is_random:
                parsed.effect_is_random = True
            # print(f"[DEBUG] Set flags for 'would be damaged' pattern")
        
        # Cosmic entity trait detected directly
        if "cosmic entity" in text.lower():
            parsed.effect_is_random = True
            parsed.effect_is_delayed = True
            parsed.effect_is_uncontrolled = True
            # print(f"[DEBUG] Set flags for cosmic entity trait")
            # Most cosmic entities have unpredictable activation timing

    def _parse_defeats(self, parsed: ParsedEffects, text: str) -> None:
        if re.search(r"defeat.*?(?:minion|enemy)", text) or re.search(r"discard\s+that\s+minion", text):
            parsed.defeat_minion = 1

    def _parse_cancels(self, parsed: ParsedEffects, text: str) -> None:
        if re.search(r"(?:cancel|ignore).*?(?:treachery|when revealed)", text):
            parsed.cancel_treachery = True
        elif "treachery" in text and re.search(r"(?:cancel|ignore).*?(?:its|all|the|that card.?s)?\s*effects", text):
            parsed.cancel_treachery = True
            
        if re.search(r"(?:cancel|ignore).*?(?:attack|activation)", text):
            parsed.cancel_attack = True
            
        if re.search(r"(?:cancel|ignore).*?boost icon", text) or re.search(r"discard (?:that|the) boost card", text) or re.search(r"boost card.*?discard it", text):
            parsed.cancel_boost = True
        # PvP Civil War: "Do not give him a boost card" — prevents boost card reveal during
        # a leader activation. Equivalent to canceling the boost card's "when revealed" effects.
        if re.search(r"do not give (?:him|her|it|them) a boost card", text, re.IGNORECASE):
            parsed.cancel_boost = True
        # Target Acquired / similar: "cancel the boost icons on that card" / "cancel that card's boost ability"
        if re.search(r"cancel.*?boost(?:\s+icons?)?(?:\s+on\s+(?:that|the)\s+card|\s+ability)", text):
            parsed.cancel_boost = True

    def _parse_removals(self, parsed: ParsedEffects, text: str) -> None:
        # Attachment removal - handle multiple orderings
        if re.search(r"discard.*attachment", text) or \
           re.search(r"attachment.*discard", text) or \
           re.search(r"choose.*attachment.*discard", text):
            parsed.remove_attachment = 1
            
        if re.search(r"remove.*?(?:stun|stunned)", text):
            parsed.remove_status.append("stun")
        if re.search(r"remove.*?(?:confuse|confused)", text):
            parsed.remove_status.append("confuse")

    def _parse_side_scheme_spawn(self, parsed: ParsedEffects, text: str) -> None:
        """Detect when a card spawns a side scheme against the player."""
        # Pattern 1: "reveal that side scheme" / "reveal a side scheme" (One Way or Another)
        if re.search(r"reveal (?:that |a )?side scheme", text):
            parsed.side_scheme_spawn = True
            # Try to extract threat value
            threat_match = re.search(r"side scheme.*?(\d+)\s*(?:threat|[\w]* ?threat)", text)
            if threat_match:
                parsed.side_scheme_spawn_threat = int(threat_match.group(1))
            return

        # Pattern 2: "a side scheme enters play" / "that side scheme into play"
        if re.search(r"(?:a |that )?side scheme (?:enters?|comes? into|is put into) play", text):
            parsed.side_scheme_spawn = True
            threat_match = re.search(r"side scheme.*?(\d+)\s*(?:threat|[\w]* ?threat)", text)
            if threat_match:
                parsed.side_scheme_spawn_threat = int(threat_match.group(1))
            return

        # Pattern 3: "place a side scheme" / "add a side scheme"
        if re.search(r"(?:place|add|put) (?:a |that )?side scheme", text):
            parsed.side_scheme_spawn = True
            return

    def _parse_extra_activation(self, parsed: ParsedEffects, text: str) -> None:
        """Detect extra basic action grants (make a basic attack/thwart/recovery)
        and keyword grants (gains piercing/overkill/ranged).
        """
        # ── Extra activation ──────────────────────────────────────────
        # "make a basic attack", "make a basic thwart", "make a basic recovery"
        if re.search(r"make a basic attack", text):
            parsed.extra_activation_type = "attack"
        elif re.search(r"make a basic thwart", text):
            parsed.extra_activation_type = "thwart"
        elif re.search(r"make a basic recovery", text):
            parsed.extra_activation_type = "recovery"

        # ── Keyword grants ────────────────────────────────────────────
        # "gains piercing" / "gain piercing" for that attack
        # Also "attacks against attached minion gain overkill" (Marked)
        grants: List[str] = []
        if re.search(r"\bgains? piercing\b", text):
            grants.append("piercing")
        if re.search(r"\bgains? overkill\b", text) or \
           re.search(r"attacks? against .*? gain overkill", text):
            grants.append("overkill")
        if re.search(r"\bgains? ranged\b", text):
            grants.append("ranged")
        if grants:
            parsed.keyword_grants = grants

    def _parse_misc_effects(self, parsed: ParsedEffects, text: str) -> None:
        """Detect miscellaneous effects not covered by other parsers:
        B1: REC boost, enemy stat debuff
        B2: Ally limit increase
        B3: Minion lockdown
        B4: Threat threshold increase
        B8: Death prevention
        B9: Draw through "choose a player" wrapper, Exploit Weakness, Shrink
        
        Also detect multiplayer restriction keywords:
        - Peril: prevents "help" in multiplayer
        - Team-Up: requires teammate or team context
        """
        # ── Multiplayer restriction keywords ────────────────────────
        # Peril: "Peril" keyword prevents ally help
        if re.search(r"\bperil\b", text):
            parsed.has_peril = True
        
        # Team-Up: requires team context or teammate
        if re.search(r"\bteam.?up\b", text):
            parsed.has_team_up = True
        
        # ── Positional effects ──────────────────────────────────────
        # Attack redirect to scheme (Stealth / Invisibility Gear)
        if re.search(r"would attack.*?scheme(?:s)? instead", text) or re.search(r"it schemes instead", text):
            parsed.attack_to_scheme_redirect = True

        # Take control of minion (Redemption / Mind Control)
        if re.search(r"take control of .*?minion", text):
            parsed.minion_control = True

        # Stat swap (Befuddle): enemy uses THW instead of ATK
        if re.search(r"uses? (?:their|its) thw instead of (?:their|its) atk", text):
            parsed.stat_swap = "atk_to_thw"

        # Move threat from one scheme to another (Secret Agent, Blackout)
        # Must start with "move" to avoid matching "remove N threat from a scheme"
        move_threat = re.search(r"\bmove (\d+) threat from .*?scheme\s+to\b", text)
        if move_threat:
            parsed.move_threat_amount = int(move_threat.group(1))

        # Threat spread (Overwatch): remove equal amount of threat from another/different scheme
        if re.search(r"remove .*?equal amount.*?(?:another|a different) scheme", text):
            parsed.threat_spread = True

        # Move damage from hero to enemy (Vibranium Suit)
        move_damage = re.search(r"move (\d+) damage from .*?(?:hero|identity).*?to .*?(?:enemy|minion|villain)", text)
        if move_damage:
            parsed.move_damage_amount = int(move_damage.group(1))
            parsed.move_damage_hero_to_enemy = True

        # Defending damage immunity (Phased)
        if re.search(r"cannot take damage while .*?defending", text) or re.search(r"while .*?defending.*?cannot take damage", text):
            parsed.damage_immunity_defending = True

        # Discard protection (Front Organization style replacement)
        if re.search(r"would be discarded.*?discard .*? instead", text):
            parsed.discard_protection = True

        # Damage soak (Ice Wall, Telekinetic Shield): card absorbs damage up to a threshold
        damage_soak_m = re.search(
            r"place (?:that|the) damage here instead.*?at least (\d+) damage here", text, re.DOTALL
        )
        if damage_soak_m:
            parsed.damage_soak_hp = int(damage_soak_m.group(1))

        # Ally tuck-and-play (Avengers Compound): tuck ally here, then play tucked ally for free
        if re.search(r"play the ally tucked here", text):
            parsed.ally_tuck_play = True

        # ── B1: REC boost ─────────────────────────────────────────────
        rec_match = re.search(r"\+(\d+)\s*rec\b", text)
        if rec_match:
            parsed.hero_rec_boost = int(rec_match.group(1))

        # ── B1: Enemy stat debuff (Frostbite: "-1 SCH and -1 ATK") ───
        # ATK reduction is already caught by _parse_prevent (prevent_count)
        # SCH reduction → prevent_threat (enemy schemes less per activation)
        debuff_sch = re.search(r"gets? -(\d+)\s*sch", text)
        if debuff_sch:
            sch_val = int(debuff_sch.group(1))
            parsed.enemy_stat_debuff += sch_val
            # Value SCH reduction as threat prevention
            parsed.prevent_threat = max(parsed.prevent_threat, sch_val)
        # Also count ATK reduction as part of enemy_stat_debuff marker
        debuff_atk = re.search(r"gets? -(\d+)\s*atk", text)
        if debuff_atk and re.search(r"(?:attached|that|the) (?:enemy|villain|minion)", text):
            parsed.enemy_stat_debuff += int(debuff_atk.group(1))

        # ── B2: Ally limit increase ───────────────────────────────────
        ally_lim = re.search(r"increase (?:your )?ally limit by (\d+)", text)
        if ally_lim:
            parsed.ally_limit_increase = int(ally_lim.group(1))

        # ── B3: Minion lockdown ───────────────────────────────────────
        if re.search(r"(?:attached|that|the) minion cannot activate", text) or \
           re.search(r"cannot activate.*?(?:minion|enemy)", text):
            parsed.minion_lockdown = True

        # ── B4: Threat threshold increase ────────────────────────────
        # "increase the target threat value of attached scheme by N"
        # "increase the target threat value of attached scheme by 2 for each acceleration token" → use 2 base
        thr_thresh = re.search(
            r"increase the target threat value.*?by (\d+)", text)
        if thr_thresh:
            parsed.threat_threshold_increase = int(thr_thresh.group(1))

        # ── B8: Death prevention ──────────────────────────────────────
        # "when X would be defeated, set his/her/its hit point dial to 1 instead"
        if re.search(r"would be defeated.*?set (?:his|her|its|their|your hero's) hit point", text) or \
           re.search(r"set (?:his|her|its|their|your hero's) hit point.*?instead of being defeated", text):
            parsed.death_prevention = True

        # ── B9: Draw through "choose a player" wrapper ────────────────
        # "choose a player. That player draws N card"  (Avengers Mansion)
        if parsed.draw_count == 0:
            choose_draw = re.search(
                r"choose a player[^.]*\.\s*that player draws (\d+) card", text)
            if choose_draw:
                parsed.draw_count = int(choose_draw.group(1))

        # ── B9: Damage through "choose a player" wrapper ──────────────
        # "choose a player. Deal N damage to the villain and each minion engaged with that player"
        # (Bombs Away, Spider Bites, Blast of Wind, etc.)
        if not parsed.damage_amounts:
            choose_dmg = re.search(
                r"choose a player[^.]*\.\s*deal (\d+) damage", text)
            if choose_dmg:
                parsed.damage_amounts = [int(choose_dmg.group(1))]
                # Check for AoE pattern (villain + minions engaged with that player)
                if re.search(r"villain.*?each minion engaged|each minion engaged.*?villain", text):
                    parsed.damage_targets = ["villain", "each_minion"]
                    parsed.damage_target = "villain"
                    parsed.damage_is_aoe = True
                else:
                    parsed.damage_target = "enemy"

        # ── B9: Exploit Weakness — increase damage from each attack by N ──
        exploit = re.search(
            r"increase (?:the amount of )?damage (?:from|of) (?:each|the next|that) attack by (\d+)", text)
        if exploit:
            parsed.event_damage_boost = max(
                parsed.event_damage_boost, int(exploit.group(1)))

        # ── B9: Shrink — "increase the amount of threat that event removes by N" ──
        shrink_match = re.search(
            r"increase the amount of threat.*?(?:event|card).*?removes? by (\d+)", text)
        if shrink_match and parsed.event_threat_boost == 0:
            parsed.event_threat_boost = int(shrink_match.group(1))

        # ── B9: Make Me Angry — counter-attack after hero attacks ─────
        # "after [hero] attacks ... she attacks that enemy" → temp_retaliate
        if re.search(r"after (?:a hero|she-hulk|[\w-]+) attacks? .*?(?:she|he) attacks? that enemy", text):
            if parsed.temp_retaliate == 0:
                parsed.temp_retaliate = 2  # approximate counter-attack value (hero ATK baseline)

        # ── B5: Follow Through — increase excess damage by N ──────────
        # "increase excess damage by N" (permanent upgrade-like effect)
        excess_match = re.search(r"increase (?:the )?excess damage by (\d+)", text)
        if excess_match:
            # Value as an event damage boost (applies to each attack event used)
            parsed.event_damage_boost = max(
                parsed.event_damage_boost, int(excess_match.group(1)))

        # ── Resource gen from top of discard / energy form ────────────
        # "generate the resources of the top card in your discard pile"
        # "generate the printed resource on your faceup energy form upgrade"
        if re.search(r"generate the resources? of the top card", text) or \
           re.search(r"generate the printed resource on your (?:faceup |face-up )?energy form", text):
            if parsed.resource_gen_amount == 0:
                parsed.resource_gen_amount = 1

        # ── Training cards — shuffle an aspect event from discard into deck ──
        # "choose an [aspect] event from your discard pile and shuffle it into your deck"
        # Value as weak recursion: treated like shuffle_into_deck = 1
        if parsed.shuffle_into_deck == 0 and re.search(
            r"(?:choose|take) (?:a|an) \w+ event from your discard pile and shuffle it into your deck", text
        ):
            parsed.shuffle_into_deck = 1

        # ── Counterattack / damage equal to attacker's ATK ─────────────
        # "deal damage equal to that enemy's ATK" (Counterattack, Repercussions)
        if not parsed.damage_amounts and re.search(
            r"deal damage equal to (?:that enemy'?s|the (?:villain'?s|enemy'?s|attacker'?s)) atk", text
        ):
            parsed.damage_amounts = [3]  # Baseline villain ATK ≈ 3
            parsed.damage_target = "enemy"

"""
effect_valuer.py - Contextual effect valuation with game mechanics.

Every value method uses per-villain data AND game mechanics:
- Stun = 0 against stalwart villains
- Tough = 0 against piercing villains
- Damage gets minion-pressure bonus (AOE hits minions too)
- Threat removal scales with side scheme pressure
- Draw value increases with surge pressure (more encounters = need more answers)
"""
import re
from typing import Dict, Set

from mcda.analytics.core.mechanic_values import (
    MINION_SPAWN_COSTS, ENCOUNTER_RATES, ER_BASELINES, TREACHERY_COSTS,
    ENCOUNTER_MILL_PENALTY, DAMAGE_MODIFIERS, THREAT_MODIFIERS,
    STATUS_EFFECT_MULTIPLIERS, STATUS_TARGET_MULTIPLIERS, TRIGGER_MULTIPLIERS,
    PREVENT_MODIFIERS, HEAL_MODIFIERS, SEARCH_MULTIPLIERS,
    SEARCH_CONTEXT_MULTIPLIERS, SCOUT_MODIFIERS,
    READY_VALUES, RECURSION_VALUES, SELF_DAMAGE_PARAMS, INLINE_EFFECT_PARAMS,
    COST_EFFECT_MULTIPLIERS, EFFECT_CALCULATION_CONSTANTS, NICHE_EFFECT_VALUES,
    RULES_FIDELITY_PENALTIES,
    KEYWORD_GRANT_VALUES,
    PLAYER_KEYWORD_VALUES,
    ATTACK_TO_SCHEME_REDIRECT_ER,
    MINION_CONTROL_VALUE,
    CONSEQ_PREVENT_VALUE,
    DAMAGE_IMMUNITY_DEF_VALUE,
    STAT_SWAP_ATK_TO_THW_VALUE,
    THREAT_SPREAD_VALUE,
    DISCARD_PROTECTION_VALUE,
    DAMAGE_SOAK_VALUE_PER_HP,
    ALLY_TUCK_PLAY_VALUE,
)
from mcda.analytics.core.villain_context import (
    ContextualValues,
    VillainProfile,
    compute_block_value,
    DRAW_VALUE,
    READY_VALUE,
    SEARCH_DECK,
    SEARCH_PLAY,
    SEARCH_TOP_X,
    SCOUT_VALUE,
    MINION_AVG_ATK,
    MINION_AVG_HEALTH,
    SIDE_SCHEME_AVG_THREAT,
    ENCOUNTER_SURGE_RATE,
)
from mcda.analytics.balance.text_parser import ParsedEffects

# ── Encounter deck risk penalties (ER) ─────────────────────────────────
# Derived from analysis of 679 treachery cards (412 unique) across all packs:
#   Mean ER cost: 2.934 | Median: 2.642 | Std: 2.693
#   68.3% of treacheries cost >= 1 ER, 15.9% are benign/conditional
TREACHERY_REVEAL_PENALTY = -TREACHERY_COSTS["average_treachery"]["base_cost_er"]


class EffectValuer:
    """
    Values card effects using ER baselines parameterized by villain context
    and game mechanics (minion pressure, surge, keywords, etc.).
    """

    def __init__(self, ctx: ContextualValues):
        self.ctx = ctx

    # ------------------------------------------------------------------
    # Damage
    # ------------------------------------------------------------------
    def value_damage(self, amounts: list, target: str,
                     is_aoe: bool = False, is_overkill: bool = False,
                     is_piercing: bool = False,
                     is_conditional: bool = False,
                     is_splash: bool = False,
                     damage_targets: list = None,
                     damage_variable_count: int = 0,
                     has_ranged: bool = False) -> float:
        """
        ER value of dealing damage.

        Minion pressure: AOE damage hits minions too, which reduces
        incoming damage. Against minion-heavy villains, AOE gets a bonus.
        Overkill: bonus against overkill villains since it can finish minions
        and spill to villain.
        Conditional: "If X, deal Y damage" — reduced by probability factor.
        Variable: "deal X for each Y discarded" — multiply by max count.
        Ranged: "This attack gains ranged" — can hit minions from hand, applies retaliate.
        
        Multi-target: ["villain", "each_minion"] or ["each_minion", "single_enemy"]
        — these are SEQUENTIAL effects (both applied), so sum values.
        BUT: If patterns suggest alternatives, use max instead.
        """
        if not amounts:
            return 0.0

        # Handle variable damage (e.g. Magic Attack: 1 damage for each card discarded up to 5)
        if damage_variable_count > 0:
            amounts = [amt * damage_variable_count for amt in amounts]

        # Handle multi-target damage (e.g. Giant Stomp: 1 to minions + 8 to enemy)
        # These are SEQUENTIAL (both happen), so we sum them.
        # Exception: If we have AOE to minions followed by single target damage,
        # this might represent a "best of both" strategy, but the card text says
        # "Deal 1 to minions. Deal 8 to enemy." — so both happen in sequence.
        if damage_targets and len(damage_targets) > 1:
            total_value = 0.0
            for i, dmg_target in enumerate(damage_targets):
                dmg_amt = amounts[i] if i < len(amounts) else amounts[-1]
                # Determine if this sub-target is AOE
                is_sub_aoe = dmg_target in ["each_minion", "each_enemy"]
                # Evaluate this target's damage separately
                sub_value = self.value_damage(
                    [dmg_amt],
                    dmg_target,
                    is_aoe=is_sub_aoe,
                    is_overkill=is_overkill,
                    is_piercing=is_piercing,
                    is_conditional=is_conditional,
                    is_splash=False,
                    damage_targets=None,  # Prevent recursion
                    damage_variable_count=0,
                    has_ranged=False
                )
                total_value += sub_value
            return round(total_value, 3)

        total = sum(amounts)
        base = total * self.ctx.damage_er

        # Handle AOE with splash (deal 7 to one, 1 to others)
        if is_splash:
            main_dmg = amounts[0] if amounts else 0
            splash_dmg = amounts[1] if len(amounts) > 1 else 0
            return round((main_dmg + splash_dmg * INLINE_EFFECT_PARAMS["splash_other_targets"]) * self.ctx.damage_er, 3)

        # Target modifier
        if target == "minion":
            base *= DAMAGE_MODIFIERS["minion_target"]
        elif target == "each_enemy":
            villain_portion = DAMAGE_MODIFIERS["villain_portion_each_enemy"]
            minion_portion = self.ctx.minion_pressure * DAMAGE_MODIFIERS["minion_pressure_component"]
            base *= villain_portion + minion_portion
        elif target == "each_minion":
            # AOE damage to minions only
            base *= DAMAGE_MODIFIERS["aoe_base"] + self.ctx.minion_pressure * DAMAGE_MODIFIERS["aoe_minion_pressure_bonus"]
        elif is_aoe:
            base *= DAMAGE_MODIFIERS["aoe_base"] + self.ctx.minion_pressure * DAMAGE_MODIFIERS["aoe_minion_pressure_bonus"]

        if is_overkill:
            overkill_mult = DAMAGE_MODIFIERS["overkill_enabled"] if self.ctx.villain_overkill else DAMAGE_MODIFIERS["overkill_standard"]
            base *= overkill_mult
        if is_piercing:
            base *= DAMAGE_MODIFIERS["piercing"]
        if is_conditional:
            # Conditional damage ("if shield leaves play, deal 4") is not
            # guaranteed — applies a ~30% probability factor
            base *= DAMAGE_MODIFIERS["conditional_penalty"]
        if has_ranged:
            # Ranged: prevents 1 retaliate damage on your end
            # Valued at the cost of preventing 1 damage (block_er)
            base += self.ctx.block  # Add the prevent value

        return base

    # ------------------------------------------------------------------
    # Threat removal
    # ------------------------------------------------------------------
    def value_threat(self, amounts: list, target: str) -> float:
        """
        ER value of removing threat.

        Valued at flat threat_er per unit (data-driven from player card pricing).
        No contextual pressure multiplier — each card is evaluated on its own
        merits, not biased by how much the villain schemes.
        """
        if not amounts:
            return 0.0
        total = sum(amounts)
        base = total * self.ctx.threat_er

        # Side scheme removal is slightly less valuable than main scheme
        # because side schemes can be ignored in some scenarios
        if target == "side_scheme":
            base *= THREAT_MODIFIERS["side_scheme_target"]

        return round(base, 3)

    # ------------------------------------------------------------------
    # Stun
    # ------------------------------------------------------------------
    def value_stun(self, count: int, target: str,
                   is_counter: bool = False, counters: int = 0,
                   trigger_type: str = "") -> float:
        """
        Stun value scales with villain block value.

        Legacy: stun = block * (1 - steady*0.5 - stalwart)
        Now: ctx.stun already accounts for this.
        """
        if count == 0:
            return 0.0

        base_val = STATUS_EFFECT_MULTIPLIERS["stun_base"] * self.ctx.stun

        # Counter-based (e.g., enters play with X stun counters)
        if is_counter and counters > 0:
            return counters * base_val

        # Target modifier
        if target == "each_enemy":
            return STATUS_TARGET_MULTIPLIERS["each_enemy"] * self.ctx.stun
        elif target == "villain":
            return STATUS_TARGET_MULTIPLIERS["villain"] * self.ctx.stun
        elif target == "minion":
            return STATUS_TARGET_MULTIPLIERS["minion"] * self.ctx.stun

        # Trigger-based modifiers
        if trigger_type == "entry":
            return STATUS_TARGET_MULTIPLIERS["trigger_entry"] * self.ctx.stun
        elif trigger_type == "after_attack":
            return STATUS_TARGET_MULTIPLIERS["trigger_after_attack"] * self.ctx.stun

        return base_val

    # ------------------------------------------------------------------
    # Confuse
    # ------------------------------------------------------------------
    def value_confuse(self, count: int, target: str,
                      is_counter: bool = False, counters: int = 0) -> float:
        """Confuse value scales with villain scheme value."""
        if count == 0:
            return 0.0

        base_val = STATUS_EFFECT_MULTIPLIERS["confuse_base"] * self.ctx.confuse

        if is_counter and counters > 0:
            return counters * base_val

        if target == "the_villain" or target == "villain":
            return STATUS_TARGET_MULTIPLIERS["villain"] * self.ctx.confuse
        elif target == "minion":
            return STATUS_TARGET_MULTIPLIERS["minion"] * self.ctx.confuse
        elif target == "each_enemy":
            return STATUS_TARGET_MULTIPLIERS["each_enemy"] * self.ctx.confuse

        return base_val

    # ------------------------------------------------------------------
    # Tough
    # ------------------------------------------------------------------
    def value_tough(self, count: int, target: str,
                    is_keyword: bool = False) -> float:
        """Tough prevents 2 * block_value, reduced by piercing rate."""
        if count == 0:
            return 0.0

        # Per-target value (base for 1 tough card)
        value = self.ctx.tough

        if target == "hero":
            value *= STATUS_TARGET_MULTIPLIERS["tough_hero"]
        elif target == "leader":
            # Civil War PvP: tough on your villain/leader — enemy can chip with allies
            value *= STATUS_TARGET_MULTIPLIERS["tough_leader"]
        elif target == "character":
            value *= STATUS_TARGET_MULTIPLIERS["tough_character"]

        # Scale by number of tough cards given (count > 1 for multi-target effects)
        return value * count

    # ------------------------------------------------------------------
    # Block (ally blocking)
    # ------------------------------------------------------------------
    def value_block(self, health: int) -> float:
        """Block value for an ally with given health.
        
        Previously returned flat ctx.block regardless of HP. Now scales
        with HP: higher-HP allies can survive small hits and block
        multiple times. Each extra HP gives ~15% more blocking flexibility.
        
        Examples:
          HP 1: 1.00x  (dies after one block)
          HP 3: 1.30x  (avg ally, can survive splash)
          HP 5: 1.60x  (bulky, multiple blocks possible)
        """
        if health <= 0:
            return 0.0
        hp_mult = 1.0 + (health - 1) * 0.15
        return round(self.ctx.block * hp_mult, 3)

    # ------------------------------------------------------------------
    # Prevent (defense that prevents damage)
    # ------------------------------------------------------------------
    def value_prevent(self, count: int, target: str) -> float:
        """Prevent value depends on count and what it prevents."""
        if count == 0:
            return 0.0

        # Prevent is generally more valuable than block since it costs nothing
        # Base: prevent 1 = block value (0.766) * 1.5 for efficiency
        # But prevent can be conditional or situational
        prevent_mult = {"all damage": PREVENT_MODIFIERS["all_damage"], "that attack": PREVENT_MODIFIERS["that_attack"], "any amount": PREVENT_MODIFIERS["any_amount"]}
        mult = prevent_mult.get(target, PREVENT_MODIFIERS["unknown_target"])

        # Cap extremely high prevent counts (e.g. 999 for "prevent all damage")
        # Players save "prevent all" for big attacks, so we model it as ~6 damage.
        effective_count = PREVENT_MODIFIERS["prevent_count_cap"] if count >= PREVENT_MODIFIERS["prevent_count_cap_threshold"] else count

        # Prevent ER = prevent amount * prevent_er * multiplier
        # Assume prevent_count represents damage amount
        prevent_value = effective_count * ER_BASELINES["prevent_er"] * mult
        return round(prevent_value, 3)

    # ------------------------------------------------------------------
    # Heal
    # ------------------------------------------------------------------
    def value_heal(self, amounts: list, target: str,
                   has_cost: bool = False, is_response: bool = False,
                   is_repeatable: bool = False, trigger_type: str = "") -> float:
        """Heal value depends on target and whether it costs resources.
        
        For repeatable triggers (e.g., "each time you deal damage"), multiply by
        estimated trigger frequency per turn.
        """
        if not amounts:
            return 0.0

        total = sum(amounts)
        target_mult = {"hero": HEAL_MODIFIERS["hero"], "character": HEAL_MODIFIERS["character"], "ally": HEAL_MODIFIERS["ally"],
                       "self": HEAL_MODIFIERS["self"], "unknown": HEAL_MODIFIERS["unknown"]}
        mult = target_mult.get(target, HEAL_MODIFIERS["unknown"])

        val = total * self.ctx.heal_er * mult

        # Penalty for non-Response heals with cost
        if has_cost and not is_response:
            val *= TRIGGER_MULTIPLIERS["non_response_cost_penalty"]

        # For repeatable triggers, multiply by expected frequency per turn
        # "each time you deal damage" (Schadenfreude): ~2.5 triggers per turn
        if is_repeatable:
            trigger_freq = {
                "damage_dealt": TRIGGER_MULTIPLIERS["heal_damage_dealt"],
                "attack": TRIGGER_MULTIPLIERS["heal_attack"],
                "minion_defeated": TRIGGER_MULTIPLIERS["heal_minion_defeated"],
            }
            frequency = trigger_freq.get(trigger_type, 1.0)
            val *= frequency

        return val

    # ------------------------------------------------------------------
    # Draw
    # ------------------------------------------------------------------
    def value_draw(self, count: int, is_accelerating: bool = True,
                   is_conditional: bool = False, condition: str = "",
                   has_cost: bool = False, is_response: bool = False) -> float:
        """
        Draw value: flat DRAW_VALUE per card.

        DRAW_VALUE (1.8) already includes the flexibility premium
        (a card can be played OR used as a resource). No additional
        acceleration needed — each card drawn is worth exactly DRAW_VALUE.
        """
        if count == 0:
            return 0.0

        penalty = 1.0
        if has_cost and not is_response:
            penalty = TRIGGER_MULTIPLIERS["non_response_cost_penalty"]

        val = count * DRAW_VALUE

        # Conditional penalty
        if is_conditional:
            cond_mult = {
                "defeats_side_scheme": TRIGGER_MULTIPLIERS["draw_defeats_side_scheme"],
                "damages_confused": TRIGGER_MULTIPLIERS["draw_damages_confused"],
                "generic_after": TRIGGER_MULTIPLIERS["draw_generic_after"],
            }
            val *= cond_mult.get(condition, TRIGGER_MULTIPLIERS["draw_generic_after"])

        return val * penalty

    # ------------------------------------------------------------------
    # Search
    # ------------------------------------------------------------------
    def value_search(self, search_type: str, put_into_play: bool = False,
                     has_exhaust: bool = False,
                     is_alter_ego: bool = False) -> float:
        """Search value depends on type and depth."""
        if not search_type:
            return 0.0

        type_values = {
            "deck_and_discard": SEARCH_PLAY if put_into_play else SEARCH_DECK,
            "deck": (SEARCH_PLAY if put_into_play else SEARCH_DECK) * SEARCH_MULTIPLIERS["deck_penalty"],
            "top_x": SEARCH_TOP_X,
            "discard_pile": (SEARCH_PLAY if put_into_play else SEARCH_DECK) * SEARCH_MULTIPLIERS["discard_penalty"],
            "discard_until": (SEARCH_PLAY if put_into_play else SEARCH_DECK) * SEARCH_MULTIPLIERS["discard_until_penalty"],
            "discard_top_keep": SEARCH_TOP_X * SEARCH_MULTIPLIERS["discard_top_keep_penalty"],
            "prediction": SEARCH_TOP_X * SEARCH_MULTIPLIERS["prediction_penalty"],
            "encounter": SEARCH_TOP_X * SEARCH_MULTIPLIERS["encounter_penalty"],
        }

        val = type_values.get(search_type, 0.0)

        # Penalties/bonuses
        if is_alter_ego:
            val *= SEARCH_CONTEXT_MULTIPLIERS["alter_ego_penalty"]
        if has_exhaust and search_type:
            val *= SEARCH_CONTEXT_MULTIPLIERS["exhaust_search_premium"]

        return val

    # ------------------------------------------------------------------
    # Scout
    # ------------------------------------------------------------------
    def value_scout(self, cards_seen: int, reorder: bool = False,
                    add_to_hand: bool = False, is_player_deck: bool = False,
                    has_exhaust: bool = False,
                    trigger: str = "") -> float:
        """Scout value for looking at top cards."""
        if cards_seen == 0:
            return 0.0

        base = SCOUT_VALUE * cards_seen

        if reorder:
            base += SCOUT_MODIFIERS["reorder_bonus"]
        if add_to_hand:
            base += SCOUT_MODIFIERS["add_to_hand_bonus"]
        if is_player_deck:
            base *= SCOUT_MODIFIERS["player_deck_factor"]

        # Repeatability
        if trigger == "enters_play":
            factor = SCOUT_MODIFIERS["trigger_enters_play"]
        elif has_exhaust:
            factor = SCOUT_MODIFIERS["trigger_exhaust"]
        elif trigger == "after_basic_power":
            factor = SCOUT_MODIFIERS["trigger_after_basic_power"]
        else:
            factor = SCOUT_MODIFIERS["trigger_enters_play"]

        return round(base * factor, 3)

    # ------------------------------------------------------------------
    # Ready
    # ------------------------------------------------------------------
    def value_ready(self, target: str, has_cost: bool = False,
                    is_response: bool = False, card_type: str = "") -> float:
        """
        Ready value depends on what gets readied.
        For hero-specific cards, use the hero's actual stats: max(ATK*damage_er, THW*threat_er, DEF*prevent_er)
        For hero-faction cards with unknown target (like "Ready Spider-Woman"), treat as hero ready.
        """
        if not target:
            return 0.0

        # For hero-faction cards where parser couldn't identify the target,
        # assume it's readying the hero (e.g., "Ready Spider-Woman" in a Spider-Woman card)
        if target == "unknown" and card_type == "hero":
            target = "hero"

        # For hero and character targets, calculate based on hero stats if available
        if target in ("hero", "character"):
            hero_atk = self.ctx.hero_atk
            hero_thw = self.ctx.hero_thw
            hero_def = self.ctx.hero_def
            
            # Get prevent_er from mechanic_values (ER to prevent 1 damage)
            from mcda.analytics.core.mechanic_values import ER_BASELINES
            prevent_er = ER_BASELINES["prevent_er"]
            
            atk_value = hero_atk * self.ctx.damage_er
            thw_value = hero_thw * self.ctx.threat_er
            def_value = hero_def * prevent_er
            
            val = max(atk_value, thw_value, def_value)
        else:
            target_values = {
                "ally": READY_VALUES["ally"],
                "support_upgrade": READY_VALUES["support_upgrade"],
                "self": READY_VALUES["self"],
                "unknown": READY_VALUES["unknown"],
            }
            val = target_values.get(target, READY_VALUES["unknown"])

        if has_cost and not is_response:
            val *= TRIGGER_MULTIPLIERS["non_response_cost_penalty"]

        return val

    # ------------------------------------------------------------------
    # Recursion (return to hand)
    # ------------------------------------------------------------------
    def value_recursion(self, recursion_type: str, has_spend: bool = False,
                        block_value: float = 0.0) -> float:
        """Recursion value for return-to-hand effects."""
        if not recursion_type:
            return 0.0

        type_values = {
            "action": RECURSION_VALUES["action"],
            "interrupt": RECURSION_VALUES["interrupt"],
            "defeated": RECURSION_VALUES["defeated"],
            "end_of_phase": RECURSION_VALUES["end_of_phase"],
            "generic": RECURSION_VALUES["generic"],
        }
        val = type_values.get(recursion_type, RECURSION_VALUES["generic"])

        if recursion_type == "interrupt" and block_value > 0:
            # Interrupt that prevents damage uses block value
            val = max(val, block_value)

        if has_spend:
            val -= SEARCH_CONTEXT_MULTIPLIERS["recursion_spend_penalty"]

        return round(val, 3)

    # ------------------------------------------------------------------
    # Aggregate
    # ------------------------------------------------------------------
    def value_effects(self, parsed: ParsedEffects, card_type: str = "ally"
                      ) -> Dict[str, float]:
        """
        Sum all effect values for a card.

        Returns dict of {effect_name: value} for breakdown.
        """
        breakdown = {}
        counted: Set[str] = set()

        # Damage - handle modal abilities (multiple modes, pick the best)
        if getattr(parsed, "damage_modes", None) and len(parsed.damage_modes) > 1:
            # Wasp Sting type: multiple modes, evaluate each and take max
            counted.add("damage")
            mode_values = []
            for mode in parsed.damage_modes:
                mode_dmg = mode.get("amount", 0)
                # For split damage modes, apply a split penalty (~0.6x)
                # For direct modes, use full value
                is_split = "split" in str(mode).lower() or mode_dmg == 4  # 4 is typically split in form cards
                split_penalty = NICHE_EFFECT_VALUES["modal_split_penalty"] if is_split else 1.0
                mode_value = self.value_damage(
                    [mode_dmg],
                    parsed.damage_target,
                    parsed.damage_is_aoe,
                    parsed.damage_is_overkill,
                    parsed.damage_is_piercing,
                    False,  # modes are not conditional in nature
                    getattr(parsed, "damage_is_splash", False),
                    damage_targets=None,
                    damage_variable_count=0,
                    has_ranged=getattr(parsed, "damage_has_ranged", False)
                ) * split_penalty
                mode_values.append(mode_value)
            breakdown["damage"] = max(mode_values) if mode_values else 0.0
        # Regular damage
        elif parsed.damage_amounts:
            counted.add("damage")
            breakdown["damage"] = self.value_damage(
                parsed.damage_amounts, parsed.damage_target,
                parsed.damage_is_aoe, parsed.damage_is_overkill,
                parsed.damage_is_piercing,
                parsed.damage_is_conditional,
                getattr(parsed, "damage_is_splash", False),
                damage_targets=getattr(parsed, "damage_targets", None),
                damage_variable_count=getattr(parsed, "damage_variable_count", 0),
                has_ranged=getattr(parsed, "damage_has_ranged", False)
            )
        
        # Villain stage damage (Browbeat: 2 base + X for stage, max 3)
        # Average villain stage = 2, so this adds avg 2 damage
        if getattr(parsed, "damage_equals_villain_stage", 0) > 0:
            if "damage" in breakdown:
                # Add the villain stage bonus (average stage 2)
                stage_bonus = self.value_damage(
                    [INLINE_EFFECT_PARAMS["villain_avg_stage"]],  # Average villain stage
                    parsed.damage_target,
                    parsed.damage_is_aoe, parsed.damage_is_overkill,
                    parsed.damage_is_piercing,
                    parsed.damage_is_conditional,
                    getattr(parsed, "damage_is_splash", False),
                    damage_targets=None,
                    damage_variable_count=0,
                    has_ranged=getattr(parsed, "damage_has_ranged", False)
                )
                breakdown["damage"] = round(breakdown["damage"] + stage_bonus, 3)
            else:
                counted.add("damage")
                breakdown["damage"] = self.value_damage(
                    [INLINE_EFFECT_PARAMS["villain_avg_stage"]],
                    parsed.damage_target,
                    parsed.damage_is_aoe, parsed.damage_is_overkill,
                    parsed.damage_is_piercing,
                    parsed.damage_is_conditional,
                    getattr(parsed, "damage_is_splash", False),
                    damage_targets=None,
                    damage_variable_count=0,
                    has_ranged=getattr(parsed, "damage_has_ranged", False)
                )

        # Threat removal
        # Phase 1.2 fix: When event_threat_boost is present (e.g., Passion for Justice),
        # the "threat" and "event_threat_boost" represent the SAME effect (+1 threat removal).
        # Don't double-count: skip threat if event_threat_boost is also present.
        if parsed.threat_amounts and not parsed.event_threat_boost:
            counted.add("threat")
            breakdown["threat"] = self.value_threat(
                parsed.threat_amounts, parsed.threat_target
            )

        # Stun
        if parsed.stun_count:
            counted.add("stun")
            trigger = ""
            if parsed.is_response or "enters play" in str(parsed.stun_target):
                trigger = "entry"
            breakdown["stun"] = self.value_stun(
                parsed.stun_count, parsed.stun_target,
                parsed.stun_is_counter, parsed.stun_counters,
                trigger
            )

        # Confuse
        if parsed.confuse_count:
            counted.add("confuse")
            breakdown["confuse"] = self.value_confuse(
                parsed.confuse_count, parsed.confuse_target,
                parsed.confuse_is_counter, parsed.confuse_counters
            )

        # Tough
        if parsed.tough_count:
            counted.add("tough")
            breakdown["tough"] = self.value_tough(
                parsed.tough_count, parsed.tough_target,
                parsed.tough_is_keyword
            )

        # Prevent
        if parsed.prevent_count > 0:
            counted.add("prevent")
            breakdown["prevent"] = self.value_prevent(
                parsed.prevent_count, parsed.prevent_target
            )

        # Heal
        if parsed.heal_amounts:
            counted.add("heal")
            breakdown["heal"] = self.value_heal(
                parsed.heal_amounts, parsed.heal_target,
                has_cost=parsed.requires_exhaust or parsed.requires_spend,
                is_response=parsed.is_response,
                is_repeatable=parsed.heal_is_repeatable,
                trigger_type=parsed.heal_trigger_type
            )

        # Draw
        if parsed.draw_count:
            counted.add("draw")
            # Don't apply has_cost penalty if exhaust_ally_cost is present
            # (already deducted separately as exhaust_ally penalty)
            has_draw_cost = (parsed.requires_exhaust or parsed.requires_spend) and not getattr(parsed, "exhaust_ally_cost", 0)
            breakdown["draw"] = self.value_draw(
                parsed.draw_count, parsed.draw_is_accelerating,
                parsed.draw_is_conditional, parsed.draw_condition,
                has_cost=has_draw_cost,
                is_response=parsed.is_response
            )

        # Search
        if parsed.search_type:
            counted.add("search")
            breakdown["search"] = self.value_search(
                parsed.search_type, parsed.search_put_into_play,
                parsed.requires_exhaust, parsed.is_alter_ego_action
            )

        # Free ally from discard/hand: putting ally(ies) into play without paying cost
        # Value = search value + average ally cost saved (~3.0 ER per ally) × count.
        # Search + free play are additive: you get to find the right card AND play it for free.
        if parsed.free_ally_from_discard:
            count = parsed.free_ally_count if parsed.free_ally_count > 0 else 1
            if getattr(parsed, "sneak_attack", False):
                ally_cost_savings = count * INLINE_EFFECT_PARAMS["sneak_attack_ally_assumed_cost"]
            else:
                ally_cost_savings = (
                    count
                    * INLINE_EFFECT_PARAMS["free_ally_avg_cost"]
                    * INLINE_EFFECT_PARAMS["free_ally_controlled_discount"]
                )
            if "search" in counted:
                # Add ally cost savings ON TOP of the search value
                breakdown["search"] = round(breakdown["search"] + ally_cost_savings, 3)
            else:
                breakdown["free_ally"] = round(ally_cost_savings, 3)

        # Missing Event Patterns
        if parsed.defeat_minion > 0:
            from mcda.analytics.core.mechanic_values import CARD_EFFECTS
            breakdown["defeat_minion"] = round(parsed.defeat_minion * CARD_EFFECTS["defeat_minion"]["value"], 3)

        if parsed.remove_attachment > 0:
            from mcda.analytics.core.mechanic_values import CARD_EFFECTS
            breakdown["remove_attachment"] = round(parsed.remove_attachment * CARD_EFFECTS["remove_attachment"]["value"], 3)

        if parsed.cancel_treachery:
            breakdown["cancel_treachery"] = TREACHERY_COSTS["average_treachery"]["surge_chain_cost_er"]

        if parsed.cancel_attack:
            from mcda.analytics.core import mechanic_values as mv
            breakdown["cancel_attack"] = round(mv.BLOCK_FULL_ATTACK, 3)
            
        if parsed.cancel_boost:
            from mcda.analytics.core import mechanic_values as mv
            avg_boost = mv.GAME_CONSTANTS["avg_encounter_boost"]
            breakdown["cancel_boost"] = round(avg_boost * mv.ER_BASELINES["block_er"], 3)
            
        if parsed.damage_equals_boost:
            from mcda.analytics.core import mechanic_values as mv
            avg_boost = mv.GAME_CONSTANTS["avg_encounter_boost"]
            breakdown["damage_equals_boost"] = round(avg_boost * self.ctx.damage_er, 3)

        if parsed.remove_status:
            from mcda.analytics.core.mechanic_values import CARD_EFFECTS
            status_val = len(parsed.remove_status) * CARD_EFFECTS["remove_status_player"]["value"]
            breakdown["remove_status"] = round(status_val, 3)

        if parsed.hero_atk_boost > 0:
            from mcda.analytics.core.mechanic_values import CARD_EFFECTS
            breakdown["hero_atk_boost"] = round(parsed.hero_atk_boost * CARD_EFFECTS["hero_stat_boost_atk"]["value"], 3)
            
        if parsed.hero_thw_boost > 0:
            from mcda.analytics.core.mechanic_values import CARD_EFFECTS
            breakdown["hero_thw_boost"] = round(parsed.hero_thw_boost * CARD_EFFECTS["hero_stat_boost_thw"]["value"], 3)
            
        if parsed.hero_def_boost > 0:
            from mcda.analytics.core.mechanic_values import CARD_EFFECTS
            breakdown["hero_def_boost"] = round(parsed.hero_def_boost * CARD_EFFECTS["hero_stat_boost_def"]["value"], 3)
            
        # Prevent consequential damage (Mission Planning)
        if parsed.prevent_consequential_damage:
            breakdown["prevent_consequential"] = round(CONSEQ_PREVENT_VALUE, 3)

        # Redirect attack (Psychic Misdirection)
        # Prevents full attack against you + deals that damage to an enemy
        if parsed.redirect_attack:
            from mcda.analytics.core import mechanic_values as mv
            breakdown["redirect_attack"] = round(mv.BLOCK_FULL_ATTACK + (mv.VILLAIN_STATS["avg_atk"] * self.ctx.damage_er), 3)

        # Attack-to-scheme redirect (Stealth / Invisibility Gear)
        if getattr(parsed, "attack_to_scheme_redirect", False):
            breakdown["attack_to_scheme_redirect"] = round(ATTACK_TO_SCHEME_REDIRECT_ER, 3)

        # Take control of minion (Redemption / Mind Control)
        if getattr(parsed, "minion_control", False):
            breakdown["minion_control"] = round(MINION_CONTROL_VALUE, 3)

        # Minion stat swap (Befuddle): enemy uses THW instead of ATK
        if getattr(parsed, "stat_swap", "") == "atk_to_thw":
            breakdown["stat_swap"] = round(STAT_SWAP_ATK_TO_THW_VALUE, 3)

        # Threat redistribution utility (move / spread)
        if getattr(parsed, "move_threat_amount", 0) > 0:
            move_val = self.value_threat([parsed.move_threat_amount], "scheme") * NICHE_EFFECT_VALUES["move_threat_discount"]
            breakdown["move_threat"] = round(move_val, 3)
        if getattr(parsed, "threat_spread", False):
            breakdown["threat_spread"] = round(THREAT_SPREAD_VALUE, 3)

        # Move damage from hero to enemy = heal + damage transfer
        if getattr(parsed, "move_damage_hero_to_enemy", False) and getattr(parsed, "move_damage_amount", 0) > 0:
            moved = parsed.move_damage_amount
            breakdown["move_damage"] = round(moved * (self.ctx.heal_er + self.ctx.damage_er), 3)

        # Defending-only damage immunity
        if getattr(parsed, "damage_immunity_defending", False):
            breakdown["damage_immunity_defending"] = round(DAMAGE_IMMUNITY_DEF_VALUE, 3)

        # Discard protection (save one key card from forced discard)
        if getattr(parsed, "discard_protection", False):
            breakdown["discard_protection"] = round(DISCARD_PROTECTION_VALUE, 3)

        # Damage soak (Ice Wall, Telekinetic Shield): card absorbs up to N damage before breaking
        if getattr(parsed, "damage_soak_hp", 0) > 0:
            breakdown["damage_soak"] = round(parsed.damage_soak_hp * DAMAGE_SOAK_VALUE_PER_HP, 3)

        # Ally tuck-and-play (Avengers Compound): exhaust to tuck ally, later play for free
        if getattr(parsed, "ally_tuck_play", False):
            breakdown["ally_tuck_play"] = round(ALLY_TUCK_PLAY_VALUE, 3)

        # Scout
        if parsed.scout_cards_seen:
            counted.add("scout")
            trigger = ""
            if "enters play" in str(parsed):
                trigger = "enters_play"
            elif parsed.requires_exhaust:
                trigger = "exhaust"
            breakdown["scout"] = self.value_scout(
                parsed.scout_cards_seen, parsed.scout_reorder,
                parsed.scout_add_to_hand, parsed.scout_is_player_deck,
                parsed.requires_exhaust, trigger
            )
            
        # Continuous encounter deck scout
        if parsed.scout_encounter_continuous:
            counted.add("scout_continuous")
            breakdown["scout_continuous"] = SCOUT_MODIFIERS["continuous_value"]

        # Ready
        if parsed.ready_target:
            counted.add("ready")
            # For events, the "exhaust" in text is a play requirement (exhaust something
            # to get the effect), not an activation cost like on supports/upgrades.
            # Don't penalize ready value for events' requires_exhaust.
            is_event_exhaust = (card_type == "event" and parsed.requires_exhaust
                                and not parsed.requires_spend)
            ready_has_cost = (parsed.requires_exhaust or parsed.requires_spend) and not is_event_exhaust
            ready_val = self.value_ready(
                parsed.ready_target,
                has_cost=ready_has_cost,
                is_response=parsed.is_response,
                card_type=card_type
            )
            # Multiply by ready_count for "ready up to N" effects (Flying Formation)
            if parsed.ready_count > 1:
                ready_val *= parsed.ready_count
            elif parsed.ready_target == "hero_and_weapons":
                ready_val = READY_VALUE + INLINE_EFFECT_PARAMS["ready_hero_and_weapons_bonus"]
            breakdown["ready"] = round(ready_val, 3)

        # Recursion
        if parsed.recursion_type:
            counted.add("recursion")
            breakdown["recursion"] = self.value_recursion(
                parsed.recursion_type,
                has_spend=parsed.requires_spend,
                block_value=self.ctx.block
            )

        # Deduct resource spend cost from exhaust abilities
        # e.g. "spend a [physical] resource →" costs 1 ER
        if parsed.spend_cost > 0:
            breakdown["spend_cost"] = -float(parsed.spend_cost)
            
        # Handle damage_taken mechanics (Maximum Effort, Yoo-Hoo!)
        # These are strategic: hero chooses to take damage to convert to threat removal or damage
        # Cost = damage taken * heal_er, adjusted for hero recovery
        # Higher recovery heroes can chain these actions more frequently
        if getattr(parsed, "damage_equals_damage_taken", False):
            damage_taken = parsed.damage_amounts[0] if parsed.damage_amounts else 0
            if damage_taken > 0:
                base_penalty = SELF_DAMAGE_PARAMS["base_penalty"]
                recovery_factor = max(
                    SELF_DAMAGE_PARAMS["recovery_floor"],
                    1.0 - (self.ctx.hero_recovery - SELF_DAMAGE_PARAMS["recovery_offset"])
                    / SELF_DAMAGE_PARAMS["recovery_divisor"],
                )
                adjusted_penalty = base_penalty * recovery_factor
                self_damage_value = round(damage_taken * self.ctx.heal_er * adjusted_penalty, 3)
                breakdown["self_damage_cost"] = -self_damage_value

        elif getattr(parsed, "threat_equals_damage_taken", False):
            damage_taken = parsed.threat_amounts[0] if parsed.threat_amounts else 0
            if damage_taken > 0:
                base_penalty = SELF_DAMAGE_PARAMS["base_penalty"]
                recovery_factor = max(
                    SELF_DAMAGE_PARAMS["recovery_floor"],
                    1.0 - (self.ctx.hero_recovery - SELF_DAMAGE_PARAMS["recovery_offset"])
                    / SELF_DAMAGE_PARAMS["recovery_divisor"],
                )
                adjusted_penalty = base_penalty * recovery_factor
                self_damage_value = round(damage_taken * self.ctx.heal_er * adjusted_penalty, 3)
                breakdown["self_damage_cost"] = -self_damage_value
            
        # Deduct hero exhaust costs (Smash the Problem)
        if getattr(parsed, "exhaust_hero_cost", False):
            breakdown["exhaust_hero_cost"] = round(-READY_VALUE, 3)
            
        # Deduct ally exhaust costs (Strength in Numbers, Mutant Peacekeepers)
        if getattr(parsed, "exhaust_ally_cost", 0) > 0:
            # Because you don't take consequential damage when exhausted for an effect,
            # the true cost is only the tempo delay of its block value.
            breakdown["exhaust_ally"] = round(
                -parsed.exhaust_ally_cost * INLINE_EFFECT_PARAMS["exhaust_ally_tempo_cost"], 3
            )
            
        # Deduct ally sacrifice costs (Save the Day)
        if getattr(parsed, "sacrifice_ally", False):
            breakdown["sacrifice_ally"] = INLINE_EFFECT_PARAMS["sacrifice_ally_penalty"]
            
        # Basic power boost (Rapid Growth)
        if getattr(parsed, "basic_power_boost", 0) > 0:
            breakdown["power_boost"] = round(
                parsed.basic_power_boost * INLINE_EFFECT_PARAMS["basic_power_boost_per_pt"], 3
            )

        # Deck recovery from discard pile to deck (Ancestral Knowledge)
        if getattr(parsed, "shuffle_into_deck", 0) > 0:
            breakdown["deck_recovery"] = round(
                parsed.shuffle_into_deck * INLINE_EFFECT_PARAMS["shuffle_to_deck_per_card"], 3
            )

        # Cost reduction: reduces the ER cost of the next card played
        # Each reduced cost = 1 ER saved. Target restriction reduces versatility.
        # Like resources, add a net component for exponential bonus on large values.
        if parsed.cost_reduction > 0:
            val = float(parsed.cost_reduction)
            target = parsed.cost_reduction_target
            if target == "superpower":
                val *= INLINE_EFFECT_PARAMS["cost_reduction_superpower"]
            elif target == "trait":
                val *= INLINE_EFFECT_PARAMS["cost_reduction_trait"]
            # Note: ally/event penalties removed — if you play a cost reduction card,
            # you're planning to use it on the intended card type. No extra penalty.

            breakdown["cost_reduction"] = round(val, 3)
            # Add net component like resource_net: savings after card cost
            # This gives exponential bonus to large cost reductions (like triple resources)
            breakdown["cost_reduction_net"] = round(val - 1.0, 3)

        # Deduct minion spawn cost (Face the Past, Come Get Me Bub!, etc.)
        # Voluntary spawns (player chose to play the card) get reduced cost:
        # players only play these when they have board control and a plan to
        # kill the minion quickly, so the threat-per-attack is often not realized.
        # Voluntary cost ≈ clearance only (killing the minion).
        # Forced spawns (encounter-driven) keep full cost.
        # Conditional spawns (Infiltration: only if minion was milled) get further reduced.
        if parsed.minion_spawn_type:
            spawn_info = MINION_SPAWN_COSTS.get(parsed.minion_spawn_type)
            if spawn_info:
                if card_type in ("event", "hero", "support", "upgrade"):
                    # Voluntary engagement: the player chose to pull this minion.
                    # Clearance resources (damage to kill it) would have been spent on
                    # the villain anyway — no extra opportunity cost.
                    # The only real cost is the one incoming attack before it dies.
                    cost = spawn_info["threat_per_attack_er"]
                    if parsed.minion_spawn_conditional:
                        cost *= INLINE_EFFECT_PARAMS["minion_spawn_conditional_prob"]
                    breakdown["minion_spawn"] = -cost
                else:
                    breakdown["minion_spawn"] = -spawn_info["total_cost_er"]

                # Add combo upside: having a minion enables synergy cards
                MINION_SYNERGY_BONUS = INLINE_EFFECT_PARAMS["minion_synergy_bonus"]
                breakdown["minion_synergy"] = MINION_SYNERGY_BONUS

        # Deduct side scheme spawn cost (cards that spawn a side scheme against you)
        # Cost = threat_threat_cost + clearance_cost
        #   threat_threat_cost = threat_amount * threat_er (ER to remove the threat)
        #   clearance_cost = side_scheme itself costs 0 HP to "clear" but threatens
        if parsed.side_scheme_spawn:
            threat = parsed.side_scheme_spawn_threat or ENCOUNTER_RATES["side_scheme_avg_threat"]
            # Threat that must be removed + scheme itself occupies thwart attention
            scheme_cost = threat * ER_BASELINES["threat_er"]
            breakdown["side_scheme_spawn"] = -scheme_cost

        # Event boost (resource cards that boost the event they pay for)
        # Aggressive Energy: +1 damage per instance, players target multi-hit events
        # Passion for Justice: +1 threat removal per instance
        # Minimum instances = 2 (players deliberately play these with multi-hit events)
        # Phase 1.2 fix: If threat_amounts is also present, it's the SAME effect (+1 threat).
        # Don't double-count: skip event_threat_boost if threat_amounts is present.
        EVENT_MIN_INSTANCES = COST_EFFECT_MULTIPLIERS["event_min_instances"]
        if parsed.event_damage_boost > 0:
            boost_val = parsed.event_damage_boost * EVENT_MIN_INSTANCES * self.ctx.damage_er
            breakdown["event_damage_boost"] = round(boost_val, 3)
        if parsed.event_threat_boost > 0 and not parsed.threat_amounts:
            boost_val = parsed.event_threat_boost * EVENT_MIN_INSTANCES * self.ctx.threat_er
            breakdown["event_threat_boost"] = round(boost_val, 3)

        # Resource card rider effects
        # Ally stat boost: both ATK and THW provide value.
        # Reduced by ally_stat_boost_mult for conditional/attachment nature.
        # Team-wide buffs ("each ally gets +1 ATK") scale by expected ally count.
        if parsed.ally_atk_boost > 0 or parsed.ally_thw_boost > 0:
            atk_val = parsed.ally_atk_boost * self.ctx.damage_er
            thw_val = parsed.ally_thw_boost * self.ctx.threat_er
            boost_val = (atk_val + thw_val) * INLINE_EFFECT_PARAMS["ally_stat_boost_mult"]
            if getattr(parsed, "is_team_wide_buff", False):
                # Buffs all allies simultaneously (e.g., Boot Camp, Command Team)
                boost_val *= INLINE_EFFECT_PARAMS["team_wide_ally_multiplier"]
            breakdown["ally_stat_boost"] = round(boost_val, 3)

        # Technique resolve (Lethal Intent): resolve X technique specials.
        # Best reasonable combo at X=2: Weapons Master (4 dmg) + Cutthroat Ambition (3 threat)
        # = 4 * damage_er + 3 * threat_er = 2.67 + 3.0 = 5.67 ER for 2 techniques
        # Per technique: ~2.83 ER average for the best 2
        if parsed.technique_resolve:
            per_technique = INLINE_EFFECT_PARAMS["per_technique_damage"] * self.ctx.damage_er
            breakdown["technique_resolve"] = round(per_technique, 3)

        # Exhaust-for-resources: exhausting allies/supports has opportunity cost
        # (they can't attack/thwart). Net value ~0.5 per exhausted card.
        if parsed.exhaust_resource_count > 0:
            breakdown["exhaust_resources"] = round(
                parsed.exhaust_resource_count * INLINE_EFFECT_PARAMS["exhaust_resource_net"], 3
            )

        # Charge counters → +1 damage per counter on next attack (Gambit)
        # Single instance, not multi-hit: N * damage_er
        if parsed.charge_counter_amount > 0:
            breakdown["charge_counter"] = round(
                parsed.charge_counter_amount * self.ctx.damage_er, 3)

        # All-purpose counter: useful but situational (SHIELD supports)
        if parsed.all_purpose_counter:
            breakdown["all_purpose_counter"] = INLINE_EFFECT_PARAMS["all_purpose_counter_value"]

        # Deck top recovery (Salvage): put card from discard on top of deck
        # You know what you get but still need to draw it next turn
        if parsed.deck_top_recovery:
            breakdown["deck_recovery"] = round(
                SEARCH_DECK * INLINE_EFFECT_PARAMS["deck_top_recovery_factor"], 3
            )

        # Acceleration tokens: extra resources per token (Montage)
        # Average ~1.5 acceleration tokens in a game (early game = 0, mid = 1-2, late = 3)
        if parsed.acceleration_resource > 0:
            avg_accel_tokens = EFFECT_CALCULATION_CONSTANTS["acceleration_tokens_avg"]
            breakdown["acceleration_resources"] = round(avg_accel_tokens, 3)

        # Hand size exempt (Worldmind): effectively a free draw during draw phase
        # because this card doesn't count, so you draw one extra. = DRAW_VALUE
        if parsed.hand_size_exempt:
            breakdown["hand_size_draw"] = round(DRAW_VALUE, 3)

        # Progress counter: ~2 damage by phase 3, but not guaranteed (~50% of games)
        if parsed.progress_counter > 0:
            breakdown["progress_counter"] = round(
                parsed.progress_counter
                * EFFECT_CALCULATION_CONSTANTS["progress_counter_avg"]
                * self.ctx.damage_er
                * EFFECT_CALCULATION_CONSTANTS["progress_counter_probability"],
                3,
            )

        # Campaign PvP leader effects (Civil War competitive mode)
        # Counters on leader attachment → translate to ATK → damage_er
        # Boost card → ~1 augment from encounter deck analysis
        # Threat move → removal from your scheme + placement on enemy = double
        # Form flip → stat optimization ≈ ready effect
        if parsed.leader_counter_amount > 0:
            breakdown["leader_counters"] = round(
                parsed.leader_counter_amount * self.ctx.damage_er, 3)
        if parsed.leader_boost_card:
            breakdown["leader_boost"] = round(
                INLINE_EFFECT_PARAMS["leader_boost_damage"] * self.ctx.damage_er, 3
            )
        if parsed.leader_threat_move > 0:
            breakdown["leader_threat_move"] = round(
                parsed.leader_threat_move
                * self.ctx.threat_er
                * EFFECT_CALCULATION_CONSTANTS["threat_move_multiplier"],
                3,
            )
        if parsed.leader_form_flip:
            breakdown["leader_form_flip"] = READY_VALUE
            
        if parsed.leader_minion_move:
            from mcda.analytics.core import mechanic_values as mv
            avg_minion_cost = mv.MINION_SPAWN_COSTS["encounter_minion"]["total_cost_er"]
            breakdown["leader_minion_move"] = round(
                avg_minion_cost * NICHE_EFFECT_VALUES["leader_minion_move_mult"] * INLINE_EFFECT_PARAMS["leader_minion_move_factor"], 3
            )
            
        # Cosmic entity mechanics (Eternity, Cosmic cards)
        # These cards shuffle into encounter deck, activate randomly when revealed
        if parsed.shuffle_into_encounter_deck:
            breakdown["shuffle_encounter"] = INLINE_EFFECT_PARAMS["shuffle_encounter_value"]

        if parsed.remove_from_game_when_revealed:
            breakdown["remove_from_game"] = INLINE_EFFECT_PARAMS["remove_from_game_bonus"]

        if parsed.cannot_be_canceled:
            breakdown["cannot_be_canceled"] = INLINE_EFFECT_PARAMS["cannot_be_canceled_bonus"]

        if parsed.prevent_encounter_card_count > 0:
            breakdown["prevent_encounter"] = round(
                parsed.prevent_encounter_card_count
                * INLINE_EFFECT_PARAMS["prevent_encounter_base_ev"]
                * INLINE_EFFECT_PARAMS["prevent_encounter_conditional"],
                3,
            )

        # Deduct encounter deck risks
        if parsed.treachery_reveal:
            breakdown["treachery_risk"] = TREACHERY_REVEAL_PENALTY
        if parsed.encounter_mill:
            breakdown["encounter_mill"] = ENCOUNTER_MILL_PENALTY

        # Encounter deck tuck: permanently removes an encounter card from the deck.
        # Value = thinning the encounter deck (fewer threats) + scout information
        # from seeing the milled cards. ~1.5 ER for removing a card.
        if parsed.encounter_tuck:
            breakdown["encounter_tuck"] = NICHE_EFFECT_VALUES["encounter_tuck"]

        # Ignore resource cost (Chaos Magic): play any card from hand for free.
        # Value = average cost of the best card you'd target (~3 cost = 3 ER saved).
        # You'll target your most expensive card, so model at 3.5 ER average.
        if parsed.ignore_cost_play:
            breakdown["ignore_cost_play"] = NICHE_EFFECT_VALUES["ignore_cost_play"]

        # Variable threat based on combined THW (Problem Solvers):
        # "remove X threat where X = combined THW" — baseline model at THW=4
        # (hero THW 2 + ally THW 2). Already parsed as threat_amounts=[4].
        # The threat_equals_combined_thw flag is informational; threat_amounts
        # was set in the parser with baseline value.
        if parsed.threat_equals_combined_thw:
            # Multi-scheme bonus: removes from EACH scheme — model ~1.3 multiplier
            # (most games have 1-2 schemes active)
            if "threat" in breakdown:
                breakdown["threat"] = round(
                    breakdown["threat"] * NICHE_EFFECT_VALUES["threat_combined_thw_multi_scheme_mult"], 3
                )

        # Damage equals damage sustained (Gamma Slam):
        # "Deal X damage where X = damage sustained". She-Hulk has 14 HP baseline,
        # with endurance/symbiote suit can reach 18-20. 10+ damage is common.
        # Model at 10 damage (sustainable with HP-boosting cards).
        if parsed.damage_equals_sustained:
            breakdown["damage_sustained"] = round(
                NICHE_EFFECT_VALUES["damage_sustained_baseline"] * self.ctx.damage_er, 3
            )

        # Encounter card cancel (Warp Reality): cancel all effects of a revealed
        # encounter card and discard it. Value = average ER cost of whatever was
        # revealed (~2.93 for treacheries, but this cancels ANY card including
        # attachments and minions which can be even more costly).
        if parsed.encounter_cancel:
            if "cancel_treachery" not in breakdown:
                from mcda.analytics.core import mechanic_values as mv
                breakdown["encounter_cancel"] = round(abs(mv.SURGE_CHAIN_EV), 3)

        # Scheme cancellation (Psychic Manipulation): when villain schemes,
        # removes threat instead of placing it. Double value:
        #   1) Prevents X threat from being placed (saves X × threat_er)
        #   2) Removes X threat from the scheme (gains X × threat_er)
        # Total = 2 × avg_sch × threat_er.
        # Also playable in alter-ego form (big flexibility).
        if parsed.scheme_cancel:
            from mcda.analytics.core import mechanic_values as mv
            avg_sch = mv.VILLAIN_STATS["avg_sch"]
            breakdown["scheme_cancel"] = round(
                NICHE_EFFECT_VALUES["scheme_cancel_double"] * avg_sch * self.ctx.threat_er, 3)

        # Damage from combined ATK (Mass Attack): X = ally ATKs + hero ATK.
        # Baseline allies 2.0 + hero 2.0 = 4.0 damage.
        # (Already calculated in damage parser with damage_amounts=[4])
        if parsed.damage_from_combined_atk:
            if "damage" in breakdown:
                breakdown["damage"] = round(breakdown["damage"] * NICHE_EFFECT_VALUES["combined_atk_damage_mult"], 3)

        # ──────────────────────────────────────────────────────────────
        # NEW EVENT MECHANICS (Batch 7 Event Cards)
        # ──────────────────────────────────────────────────────────────

        # 1. Damage Reduction by DEF (Stronger Together)
        # "reduce that damage by your DEF"
        # Hero DEF baseline = 3. Reduces incoming damage once per round.
        # Value = 3 * heal_er * 0.8 (can still overspill on high damage)
        if parsed.damage_reduction_by_def:
            baseline_def = NICHE_EFFECT_VALUES["damage_reduction_def_baseline"]
            breakdown["damage_reduction_def"] = round(
                baseline_def
                * self.ctx.heal_er
                * NICHE_EFFECT_VALUES["damage_reduction_def_overspill_discount"],
                3,
            )

        # 2. Stat Boost Based on Another Stat (Animal Instinct)
        # "gets +X THW where X = her ATK"
        # Hero ATK baseline = 2. Adds 2 THW to her basic thwart.
        # Value = 2 * threat_er (removes 2 threat instead of normal)
        if parsed.hero_thw_boost_equals_atk:
            baseline_atk = NICHE_EFFECT_VALUES["hero_atk_baseline"]
            breakdown["hero_thw_boost_atk"] = round(baseline_atk * self.ctx.threat_er, 3)

        # 3. ATK/DEF Swap (The Best Defense)
        # "use your ATK instead of your DEF for this attack"
        # Hero ATK=2, DEF=3. Swap means taking 2 damage instead of 3.
        # Saves 1 damage per attack defended. 
        # Value = 1 * heal_er (saves 1 HP worth of healing)
        if parsed.def_equals_atk:
            # This is often conditional (only when defending), so apply condition factor
            breakdown["atk_def_swap"] = round(1.0 * self.ctx.heal_er * NICHE_EFFECT_VALUES["atk_def_swap_conditional"], 3)

        # 4. Leader Scheme Action (The Futurist)
        # "Your Iron Man leader schemes"
        # Scheme = remove threat equal to leader's THW (baseline 2)
        # Already handled by leader_scheme_action setting threat_equals_thw,
        # which is parsed and valued in threat block. Can boost if leader has bonuses.
        if parsed.leader_scheme_action:
            if "threat" not in breakdown:
                baseline_leader_thw = NICHE_EFFECT_VALUES["leader_thw_baseline"]
                breakdown["leader_scheme"] = round(baseline_leader_thw * self.ctx.threat_er, 3)

        # 5. Add Cards from Discard to Hand (Tried and True)
        # "add up to 3 cards from discard to hand"
        # This is like draw_count = 3, already valued in draw block.
        # If not already counted, value as draw.
        if parsed.add_from_discard_to_hand > 0 and "draw" not in breakdown:
            draw_val = self.value_draw(
                parsed.add_from_discard_to_hand,
                draw_is_accelerating=False,  # Discard pile is less "acceleration"
                draw_is_conditional=False,
                draw_condition="",
                has_cost=False,
                is_response=False
            )
            breakdown["add_from_discard"] = round(
                draw_val * NICHE_EFFECT_VALUES["add_from_discard_discount"], 3
            )

        # Damage from combined ATK (Mass Attack): X = ally ATKs + hero ATK.
        # Average: 3 allies × 2 ATK + hero 2 ATK = 8 damage.
        if parsed.damage_from_combined_atk:
            breakdown["combined_atk_damage"] = round(NICHE_EFFECT_VALUES["combined_atk_total"] * self.ctx.damage_er, 3)

        # Team-wide damage immunity (Go for Champions!):
        # All champion characters can't take damage for a round.
        # Value ≈ number of champions × tough_value.
        # Solo: hero + ~2 allies = 3 champions. Removed from game (one-time).
        if parsed.team_immunity:
            from mcda.analytics.core.mechanic_values import TOUGH_VALUE
            breakdown["team_immunity"] = round(EFFECT_CALCULATION_CONSTANTS["team_immunity_avg_champions"] * TOUGH_VALUE, 3)

        # Threat from total stats (Push Ahead): ATK + THW + DEF.
        # Average hero: 2+2+2 = 6 threat. Exhausts hero (cost already in card).
        # threat_amounts is already [6] — this flag is informational only.
        # The generic "threat" entry in breakdown already covers the value.

        # Threat from counters (I am Groot): growth counters accumulate.
        # Mid-game average ~6 counters. Late game can reach 10+.
        # threat_amounts is already [6] — this flag is informational only.

        # Hand redraw (Mulligan, Split Personality): discard hand, draw up to hand size.
        # Net gain = hand_size - current_hand. Average: hand_size=5, had ~3 cards = +2.
        # Value = net_draw × DRAW_VALUE.
        if parsed.hand_redraw:
            net_draw = EFFECT_CALCULATION_CONSTANTS["hand_redraw_avg_draw"]
            breakdown["hand_redraw"] = round(net_draw * DRAW_VALUE, 3)

        # Form flip (Split Personality, Armor Up, Bodyslide): change form as part of effect
        if getattr(parsed, "form_flip", False):
            breakdown["form_flip"] = NICHE_EFFECT_VALUES["form_flip_value"]
            # "Each other player may change form" (Bodyslide): at 2P baseline, 1 other player
            # benefits with ~50% probability (optional + situational).
            if getattr(parsed, "form_flip_other_players", False):
                breakdown["form_flip_other_players"] = round(
                    NICHE_EFFECT_VALUES["form_flip_value"] * NICHE_EFFECT_VALUES["form_flip_other_prob"], 3
                )

        # Cards from discard (Tried and True)
        if getattr(parsed, "cards_from_discard", 0) > 0:
            breakdown["cards_from_discard"] = round(
                parsed.cards_from_discard * DRAW_VALUE * NICHE_EFFECT_VALUES["cards_from_discard_mult"], 3
            )

        # Status swap (Vapors of Valtorr)
        if getattr(parsed, "status_swap", False):
            from mcda.analytics.core.mechanic_values import STATUS_EFFECTS
            breakdown["status_swap"] = round(STATUS_EFFECTS["stun_villain"]["value"], 3)
            
        # DEF equals ATK (The Best Defense...)
        if getattr(parsed, "def_equals_atk", False):
            breakdown["def_equals_atk"] = round(NICHE_EFFECT_VALUES["def_atk_swap_savings"] * ER_BASELINES["block_er"], 3)
            
        # Hero/Upgrade counters (Fruition, etc.)
        if getattr(parsed, "hero_counters", 0) > 0:
            breakdown["hero_counters"] = round(parsed.hero_counters * NICHE_EFFECT_VALUES["hero_counter_value"], 3)
            
        # Resource generation via exhaust (Quincarrier, Jemma Simmons, Web-Shooter, etc.)
        # Value: 1 resource = 1 ER per use. Wild adds a small flexibility premium.
        # The card_evaluator scales this by expected uses (exhaust lifetime factor).
        if getattr(parsed, "resource_gen_amount", 0) > 0:
            val = float(parsed.resource_gen_amount)
            if getattr(parsed, "resource_gen_wild", False):
                val += NICHE_EFFECT_VALUES["resource_gen_wild_bonus"]
            breakdown["resource_gen"] = round(val, 3)

        # HP boost: +N maximum hit points (permanent upgrade, e.g. Mark V Armor, Reinforced Suit)
        # Value: N * heal_er * 0.8 — each additional HP absorbs that much damage over the game.
        # 0.8 discount: HP only helps if you actually take that damage (not guaranteed every game).
        if getattr(parsed, "hp_boost", 0) > 0:
            breakdown["hp_boost"] = round(
                parsed.hp_boost * self.ctx.heal_er * NICHE_EFFECT_VALUES["hp_boost_discount"], 3
            )

        # 1. Hand Size Increases (Assess the Situation)
        if getattr(parsed, "hand_size_increase", 0) > 0:
            breakdown["hand_size_increase"] = round(parsed.hand_size_increase * DRAW_VALUE, 3)

        # 2. Threat to Damage Conversion (Not my Responsibility / Great Responsibility)
        # You take threat as damage instead (bad), but can sacrifice block for ally (good)
        # Similar to confuse since block can offset the damage downside
        if getattr(parsed, "threat_to_damage_conversion", False):
            val = NICHE_EFFECT_VALUES["threat_to_damage_conversion"]
            breakdown["threat_to_damage_conversion"] = round(val, 3)

        # 3. Threat Prevention (Emergency)
        if getattr(parsed, "prevent_threat", 0) > 0:
            breakdown["prevent_threat"] = round(parsed.prevent_threat * self.ctx.threat_er, 3)

        # 4. Temporary Retaliate (Cuts Both Ways)
        if getattr(parsed, "temp_retaliate", 0) > 0:
            breakdown["temp_retaliate"] = round(
                parsed.temp_retaliate * NICHE_EFFECT_VALUES["temp_retaliate_mult"] * self.ctx.damage_er, 3
            )

        # 5. Play from Discard (Make the Call)
        if getattr(parsed, "play_ally_from_discard", False):
            breakdown["play_ally_from_discard"] = round(SEARCH_PLAY, 3)

        # 6. Damage Cap (Energy Conversion)
        if getattr(parsed, "damage_cap", 0) > 0:
            breakdown["damage_cap"] = round(NICHE_EFFECT_VALUES["damage_cap_prevent"] * ER_BASELINES["prevent_er"], 3)

        # 7. Counter Placement (Super Spies)
        if getattr(parsed, "counters_placed", 0) > 0:
            breakdown["counters_placed"] = round(parsed.counters_placed * NICHE_EFFECT_VALUES["counter_placement_value"], 3)

        # Free ally replay from board (Mutant Mayhem): return ally to hand,
        # replay ignoring cost + re-triggers enters-play effects.
        # Value = count × avg_ally_cost × 0.8 + enters_play bonus per ally.
        if parsed.free_ally_replay:
            count = parsed.free_ally_replay_count if parsed.free_ally_replay_count > 0 else INLINE_EFFECT_PARAMS["free_ally_replay_default_count"]
            # Savings from not paying cost + enters-play trigger value
            ally_savings = (
                count
                * NICHE_EFFECT_VALUES["free_ally_replay_avg_cost"]
                * NICHE_EFFECT_VALUES["free_ally_replay_discount"]
            )
            enters_play_bonus = count * NICHE_EFFECT_VALUES["free_ally_replay_enters_play_bonus"]
            breakdown["ally_replay"] = round(ally_savings + enters_play_bonus, 3)

        # Apply penalties for random/uncontrolled effects (cosmic entities, delayed triggers)
        # These create "tempo loss" - pay now, benefit maybe later with uncertain timing
        random_penalty = 1.0
        if getattr(parsed, "effect_is_random", False):
            # Outcome is random: lose 20% value.
            random_penalty *= NICHE_EFFECT_VALUES["random_effect_outcome_mult"]
        if getattr(parsed, "effect_is_uncontrolled", False):
            # Timing is uncontrolled: lose 20% value.
            random_penalty *= NICHE_EFFECT_VALUES["random_effect_timing_mult"]
        if getattr(parsed, "effect_is_delayed", False):
            # Effect triggers later: lose 10% value to time value of money.
            random_penalty *= NICHE_EFFECT_VALUES["random_effect_delayed_mult"]
        
        # Apply penalty to ALL effect values (reflects reduced reliability)
        # Final multiplier: 0.8 × 0.8 × 0.9 = 0.576 (42% value loss for heavily random effects)
        if random_penalty < 1.0:
            breakdown["random_effect_penalty"] = round((random_penalty - 1.0) * sum(
                v for k, v in breakdown.items() if k not in 
                ['random_effect_penalty', 'self_damage_cost', 'minion_spawn', 'side_scheme_spawn']
            ), 3)
            
            # Scale all core values by the penalty multiplier
            for key in list(breakdown.keys()):
                if key not in ['random_effect_penalty', 'self_damage_cost', 'minion_spawn', 
                              'side_scheme_spawn', 'treachery_risk', 'encounter_mill']:
                    breakdown[key] = round(breakdown[key] * random_penalty, 3)

        # ── Category A: Extra activation + keyword grants ──────────────
        # Extra activation: hero makes a free basic attack/thwart/recovery.
        # Value ≈ ready value for the hero (same as "readying to use a basic power").
        if getattr(parsed, "extra_activation_type", ""):
            act_type = parsed.extra_activation_type
            if act_type == "attack":
                extra_val = round(self.ctx.hero_atk * self.ctx.damage_er, 3)
            elif act_type == "thwart":
                extra_val = round(self.ctx.hero_thw * self.ctx.threat_er, 3)
            else:  # recovery
                extra_val = round(self.ctx.hero_recovery * self.ctx.heal_er, 3)
            breakdown["extra_activation"] = max(extra_val, READY_VALUES["unknown"])

        # Keyword grants: "gains piercing/overkill/ranged" for an attack.
        # Value scales with damage dealt: overkill on 8 dmg is worth more than on 2 dmg.
        kw_grants = getattr(parsed, "keyword_grants", [])
        if kw_grants:
            # Find the damage amount this keyword applies to
            total_damage = sum(parsed.damage_amounts) if getattr(parsed, "damage_amounts", None) else 0
            kw_val = 0.0
            for kw in kw_grants:
                base_val = KEYWORD_GRANT_VALUES.get(kw, NICHE_EFFECT_VALUES["keyword_grant_default"])
                if kw == "overkill" and total_damage > 0:
                    # Overkill value scales with damage: more damage = more spill potential
                    # Base 0.5 + 0.1 per 2 damage (e.g., 8 dmg = 0.5 + 0.4 = 0.9)
                    kw_val += base_val + (total_damage // 2) * 0.1
                elif kw == "piercing" and total_damage > 0:
                    # Piercing value scales slightly: bypassing tough on big hits matters more
                    kw_val += base_val + (total_damage // 4) * 0.05
                else:
                    kw_val += base_val
            breakdown["keyword_grants"] = round(kw_val, 3)

        # ── Player-side static keywords ─────────────────────────────────
        # Retaliate X on this card (ally/upgrade): deals X damage back when attacked
        if getattr(parsed, "has_retaliate", 0) > 0:
            breakdown["retaliate_passive"] = round(
                parsed.has_retaliate * PLAYER_KEYWORD_VALUES["retaliate_per_point"], 3)

        # Toughness keyword: free tough status card on entry
        if getattr(parsed, "has_toughness", False):
            breakdown["toughness_passive"] = PLAYER_KEYWORD_VALUES["toughness"]

        # Ranged keyword: avoids retaliate damage
        if getattr(parsed, "has_ranged", False):
            breakdown["ranged_passive"] = PLAYER_KEYWORD_VALUES["ranged"]

        # ── Category B new mechanics ────────────────────────────────────
        # B1: REC boost (+N REC to hero)
        if getattr(parsed, "hero_rec_boost", 0) > 0:
            # Each +1 REC means hero recovers N more damage per round in alter-ego.
            # Value similar to heal_er per point, but discounted for alter-ego timing.
            breakdown["hero_rec_boost"] = round(
                parsed.hero_rec_boost * self.ctx.heal_er * NICHE_EFFECT_VALUES["hero_rec_boost_discount"], 3)

        # B2: Ally limit increase (+1 ally slot)
        # An extra ally slot allows playing 1 more ally permanently.
        # Value ≈ average ally cost * probability of needing the extra slot (high).
        if getattr(parsed, "ally_limit_increase", 0) > 0:
            # ~2.0 ER per slot: enables a 3-cost ally with full value
            breakdown["ally_limit_increase"] = round(
                parsed.ally_limit_increase * NICHE_EFFECT_VALUES["ally_limit_increase_per_slot"], 3)

        # B3: Minion lockdown (attached minion cannot activate)
        # Value: prevents 1 minion ATK + 1 minion SCH per round for the lifetime of attachment.
        # Approximate average minion lifetime ≈ 2 rounds. Per-round value:
        # 1 ATK * damage_er + 1 SCH * threat_er = ~1.5 ER. Lifetime: ~1.5 * 1.5 = ~2.0 ER
        # But attachment cards are typically re-evaluated per-play, so use 1-round value.
        if getattr(parsed, "minion_lockdown", False):
            minion_atk_val = self.ctx.block  # ~0.766 ER (prevents 1 minion attack)
            minion_sch_val = self.ctx.threat_er  # ~0.833 ER (prevents 1 scheme)
            breakdown["minion_lockdown"] = round(minion_atk_val + minion_sch_val, 3)

        # B4: Threat threshold increase (raise target value of attached scheme)
        # Each point of extra buffer = 1 threat_er worth of threshold flexibility.
        # Similar in value to removing threat (you need to remove less urgently).
        if getattr(parsed, "threat_threshold_increase", 0) > 0:
            breakdown["threat_threshold"] = round(
                parsed.threat_threshold_increase * self.ctx.threat_er * NICHE_EFFECT_VALUES["threat_threshold_discount"], 3)

        # B8: Death prevention (set HP to 1 when would-be-defeated)
        # Value: saves a ~game-ending situation. Estimated at ~2.0 ER (prevents defeat penalty).
        # Penalty for being conditional (hero must be at 0 HP exactly).
        if getattr(parsed, "death_prevention", False):
            breakdown["death_prevention"] = round(
                NICHE_EFFECT_VALUES["death_prevention_base"] * NICHE_EFFECT_VALUES["death_prevention_conditional_mult"], 3
            )

        # ── Multi-effect synergy discount ─────────────────────────────────────
        # Cards with 3+ distinct effects (jack-of-all-trades) get a small
        # stacking penalty because each effect is diluted across the card's focus.
        # From real data analysis: damage+stun+confuse cards (Adaptive Plumage)
        # score 3.26x cost, suggesting effect bundling is overvalued without
        # a discount for unfocused design.
        positive_effects = [k for k, v in breakdown.items() if v > 0]
        if len(positive_effects) >= 3:
            # -10% for 3 effects, -15% for 4+, diminishing marginal focus
            synergy_penalty = 1.0 - min(0.05 * len(positive_effects), 0.20)
            for key in positive_effects:
                breakdown[key] = round(breakdown[key] * synergy_penalty, 3)

        # ── RULES FIDELITY: Multiplayer restriction keywords ────────────────────
        # Peril: "You cannot use 'help' effects while Peril is active"
        # Penalty depends on player count: solo = 0, multiplayer = -40%
        if getattr(parsed, "has_peril", False):
            if self.ctx.player_count == 1:
                peril_penalty = RULES_FIDELITY_PENALTIES["peril_solo_penalty"]
            else:
                peril_penalty = RULES_FIDELITY_PENALTIES["peril_multiplayer_penalty"]
            
# Apply penalty to all positive effects (scale them down by penalty)
            if peril_penalty < 0:
                total_positive = sum(v for v in breakdown.values() if v > 0)
                if total_positive > 0:
                    breakdown["peril_restriction"] = peril_penalty * total_positive

        # ── PHASE 1: Conditional Hero Form Bonuses (Event Card Improvement) ──
        # Detect and value hero form conditionals that are often missed by parser
        from mcda.analytics.core.mechanic_values import HERO_ABILITY_VALUES
        hero_form_bonus_value = 0.0
        hero_form_bonus_name = ""

        # Angel: "this thwart ignores the crisis icon"
        if getattr(parsed, "hero_form_bonus_type", "") == "angel_ignore_crisis":
            hero_form_bonus_value = HERO_ABILITY_VALUES["angel_ignore_crisis_bonus"]
            hero_form_bonus_name = "angel_ignore_crisis"

        # Archangel: "this attack gains overkill and/or piercing"
        elif getattr(parsed, "hero_form_bonus_is_overkill", False):
            # Base overkill bonus
            hero_form_bonus_value += HERO_ABILITY_VALUES["archangel_overkill_bonus"]

        elif getattr(parsed, "hero_form_bonus_is_piercing", False):
            # Base piercing bonus
            hero_form_bonus_value += HERO_ABILITY_VALUES["archangel_piercing_bonus"]

        # Combined overkill + piercing (Archangel special)
        if getattr(parsed, "hero_form_bonus_is_overkill", False) and getattr(parsed, "hero_form_bonus_is_piercing", False):
            hero_form_bonus_value = HERO_ABILITY_VALUES["archangel_overkill_and_piercing_bonus"]

        # General hero form "ignores cost" bonus
        if getattr(parsed, "hero_form_bonus_ignores_cost", False):
            hero_form_bonus_value += HERO_ABILITY_VALUES["hero_form_ignores_cost_bonus"]

        # Add hero form bonus to breakdown if non-zero
        if hero_form_bonus_value > 0:
            # Use a meaningful name if hero_form_bonus_name is empty
            if not hero_form_bonus_name:
                hero_form_bonus_name = "hero_form_bonus"
            breakdown[hero_form_bonus_name] = round(hero_form_bonus_value, 3)

        # PHASE 2: Multi-effect cost detection for event cards
        # Add self-cost penalties as negative values (reduce net effect value)
        # Each cost type is independent and additive (changed from elif to if)

        # Threat loss cost (lose 1 threat)
        if getattr(parsed, "self_threat_cost", 0) > 0:
            cost_val = self.ctx.threat_er * getattr(parsed, "self_threat_cost", 0)
            breakdown["self_threat_cost"] = round(-cost_val, 3)

        # Discard cost (discard X cards)
        if getattr(parsed, "self_discard_cost", 0) > 0:
            cost_val = getattr(parsed, "self_discard_cost", 0) * NICHE_EFFECT_VALUES["self_discard_cost_per_card"]
            breakdown["self_discard_cost"] = round(-cost_val, 3)

        # Sacrifice cost
        if getattr(parsed, "self_sacrifice_cost", 0) > 0:
            sacrifice_val = NICHE_EFFECT_VALUES["self_sacrifice_cost_per_unit"] * getattr(parsed, "self_sacrifice_cost", 0)
            breakdown["self_sacrifice_cost"] = round(-sacrifice_val, 3)

        # Self-damage cost (take damage as part of effect, e.g. Arctic Attack)
        if getattr(parsed, "self_damage_cost", 0) > 0:
            # Cost = damage taken * heal_er (ER to heal that damage back)
            # Discounted by ~20% because players only play these when they have HP to spare
            damage_taken = getattr(parsed, "self_damage_cost", 0)
            base_penalty = SELF_DAMAGE_PARAMS["base_penalty"]
            recovery_factor = max(
                SELF_DAMAGE_PARAMS["recovery_floor"],
                1.0 - (self.ctx.hero_recovery - SELF_DAMAGE_PARAMS["recovery_offset"])
                / SELF_DAMAGE_PARAMS["recovery_divisor"],
            )
            adjusted_penalty = base_penalty * recovery_factor
            cost_val = round(damage_taken * self.ctx.heal_er * adjusted_penalty, 3)
            breakdown["self_damage_cost"] = -cost_val

        return breakdown

    def total_effect_value(self, parsed: ParsedEffects,
                           card_type: str = "ally") -> float:
        """Sum all effect values for a card."""
        breakdown = self.value_effects(parsed, card_type)
        return sum(breakdown.values())

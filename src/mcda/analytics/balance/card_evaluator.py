"""
card_evaluator.py - Type-specific card evaluation pipelines.

Evaluates ally, event, upgrade, and support cards using the contextual
ER model. Each type has different valuation logic:

- Ally: stats + block + effects - cost - tempo tax
- Event: immediate effects / ER cost, steep cost penalties
- Upgrade: recurring effects * expected_turns, gentle cost penalties
- Support: recurring effects * expected_turns - board slot - fragility
"""
import math
import re
from typing import Dict, Optional

from mcda.analytics.core.villain_context import (
    ContextualValues,
    VillainProfile,
)
from mcda.analytics.core.mechanic_values import ER_BASELINES, AVG_HERO_STATS, ALLY_AVG_STATS, CARD_EVALUATOR_PARAMS, CARD_EVAL_SCALING, PVP_LEADER_STATS
from mcda.analytics.balance.text_parser import CardTextParser, ParsedEffects
from mcda.analytics.balance.effect_valuer import EffectValuer
from mcda.analytics.mathematical.er_model import (
    CardEvaluation,
    ERModel,
    EXPECTED_LIFETIME,
)


def _safe_float(val, default=0.0) -> float:
    """Convert value to float, handling NaN from pandas."""
    if val is None:
        return default
    try:
        f = float(val)
        return default if math.isnan(f) else f
    except (ValueError, TypeError):
        return default


class CardEvaluator:
    """
    Evaluates hero cards of any type using the ER model.

    Usage:
        parser = CardTextParser()
        valuer = EffectValuer(contextual_values)
        evaluator = CardEvaluator(valuer, parser)
        result = evaluator.evaluate_card(card_dict)
    """

    def __init__(self, valuer: EffectValuer, parser: Optional[CardTextParser] = None):
        self.valuer = valuer
        self.parser = parser or CardTextParser()
        self.er_model = ERModel()
        self.base_ctx = valuer.ctx  # Keep reference to base context

    def _get_context_for_card(self, card: dict) -> ContextualValues:
        """
        Get the appropriate context for a card.
        If the card has hero stats (hero-specific card), use those.
        Otherwise, use the base context.
        """
        has_hero_stats = any(k in card for k in ["hero_recovery", "hero_atk", "hero_thw", "hero_def",
                                                   "hero_atk_boosted", "hero_thw_boosted", "hero_def_boosted"])
        if has_hero_stats:
            # Create a new context with the hero's values
            from dataclasses import replace
            ctx_updates = {}
            if "hero_recovery" in card:
                ctx_updates["hero_recovery"] = card["hero_recovery"]
            
            # Use boosted stats if available, otherwise use base stats
            if "hero_atk_boosted" in card:
                ctx_updates["hero_atk"] = card["hero_atk_boosted"]
                ctx_updates["hero_atk_boosted"] = card["hero_atk_boosted"]
            elif "hero_atk" in card:
                ctx_updates["hero_atk"] = card["hero_atk"]
                ctx_updates["hero_atk_boosted"] = card["hero_atk"]
            
            if "hero_thw_boosted" in card:
                ctx_updates["hero_thw"] = card["hero_thw_boosted"]
                ctx_updates["hero_thw_boosted"] = card["hero_thw_boosted"]
            elif "hero_thw" in card:
                ctx_updates["hero_thw"] = card["hero_thw"]
                ctx_updates["hero_thw_boosted"] = card["hero_thw"]
            
            if "hero_def_boosted" in card:
                ctx_updates["hero_def"] = card["hero_def_boosted"]
                ctx_updates["hero_def_boosted"] = card["hero_def_boosted"]
            elif "hero_def" in card:
                ctx_updates["hero_def"] = card["hero_def"]
                ctx_updates["hero_def_boosted"] = card["hero_def"]
            
            return replace(self.base_ctx, **ctx_updates)
        return self.base_ctx

    def _get_valuer_for_card(self, card: dict) -> 'EffectValuer':
        """
        Get an EffectValuer with the appropriate context for this card.
        For hero-specific cards (like Deadpool's Maximum Effort), uses the hero's recovery.
        """
        ctx = self._get_context_for_card(card)
        if ctx is self.base_ctx:
            return self.valuer  # Reuse existing valuer
        else:
            return EffectValuer(ctx)  # Create new valuer with hero context

    def evaluate_card(self, card: dict) -> CardEvaluation:
        """Dispatch to type-specific evaluator."""
        card_type = card.get("type_code", "").lower()

        if card_type == "ally":
            return self._evaluate_ally(card)
        elif card_type == "event":
            return self._evaluate_event(card)
        elif card_type == "upgrade":
            return self._evaluate_upgrade(card)
        elif card_type == "support":
            return self._evaluate_support(card)
        elif card_type == "resource":
            return self._evaluate_resource(card)
        else:
            return self._evaluate_generic(card)

    def _evaluate_ally(self, card: dict) -> CardEvaluation:
        """
        Enhanced version of legacy evaluator.evaluate_ally().

        Pipeline:
        1. Base stat value: (atk * dmg_boon / atk_cost) + (thw * thw_boon / thw_cost)
        2. Block value: ctx.block (was flat main_block_val)
        3. Effect value: parsed effects valued by EffectValuer
        4. Cost penalty: from COST_PENALTIES table
        5. Tempo tax: -0.5 * (health - 1)
        """
        text = str(card.get("text", "") or "")
        parsed = self.parser.parse(text)

        cost = int(_safe_float(card.get("cost", 0)))
        health = int(_safe_float(card.get("health", 0)))

        # 1. Base stats
        base_stat_value = self._calculate_base_stats(card)

        # 2. Block value
        valuer = self._get_valuer_for_card(card)
        block_value = valuer.value_block(health)

        # 3. Effects
        breakdown = valuer.value_effects(parsed, "ally")
        effect_value = sum(breakdown.values())

        # 4. Cost penalty
        cost_penalty = self.er_model.apply_cost_penalty(cost, "ally")

        # 5. Tempo tax
        tempo_tax = self.er_model.apply_tempo_tax("ally", health)

        # Restriction and versatility
        restriction_factor = self.er_model.compute_restriction_factor(
            parsed.trait_restrictions, parsed.form_restriction
        )
        versatility_bonus = self.er_model.compute_versatility_bonus(
            len(breakdown)
        )

        ev = CardEvaluation(
            code=card.get("code", ""),
            name=card.get("name", ""),
            card_type="ally",
            cost=cost,
            faction=card.get("faction_code", ""),
            base_stat_value=base_stat_value,
            effect_value=effect_value,
            block_value=block_value,
            cost_penalty=cost_penalty,
            tempo_tax=tempo_tax,
            restriction_factor=restriction_factor,
            versatility_bonus=versatility_bonus,
            lifetime_factor=EXPECTED_LIFETIME["ally"],
            effect_breakdown=breakdown,
        )

        return self.er_model.finalize(ev)

    def _evaluate_event(self, card: dict) -> CardEvaluation:
        """
        Events are one-shot cards. Evaluation focuses on immediate value.

        Key differences from allies:
        - No block/health value (unless defense event)
        - No ongoing tempo cost
        - Steeper cost penalties (full cost per use)
        - Trait restrictions are more impactful

        X-cost cards (cost=-1): modeled at X=1 (typical overpay).
        Effects scale with X — stun X enemies, remove threat from X schemes, etc.
        """
        text = str(card.get("text", "") or "")
        parsed = self.parser.parse(text)

        cost = int(_safe_float(card.get("cost", 0)))

        # Dynamic cost reduction for specific cards (e.g. Sector Scan)
        if "reduce the cost to play" in text.lower() and "version number" in text.lower():
            cost = max(0, cost - 2)  # Average version is 2

        # Handle X-cost cards (cost=-1 in data)
        # These are cost-0 cards where you choose to overpay for amplified effects.
        # Model at X=2 (best reasonable case): pay 2 resources, get 2 instances.
        # Players typically invest 2 resources for meaningful impact:
        #   Speed Cyclone X=2: stun villain + minion
        #   Everywhere All at Once X=2: clear 3 threat from 2 schemes
        #   Lethal Intent X=2: resolve 2 technique specials (damage + stun/threat)
        x_cost = False
        x_amount = 2  # best reasonable case
        if cost == -1:
            x_cost = True
            cost = 2  # treat as cost-2 for penalty/efficiency (2 resources overpaid)

        # Effects only - events have no persistent stats
        # For ATK-based damage, set damage_amounts from the hero's actual ATK
        # Use average hero ATK (1.69) for basic cards without hero_atk provided
        _avg_atk = CARD_EVALUATOR_PARAMS["avg_hero_atk"]
        _avg_def = CARD_EVALUATOR_PARAMS["avg_hero_def"]
        _avg_thw = CARD_EVALUATOR_PARAMS["avg_hero_thw"]
        _avg_rec = CARD_EVALUATOR_PARAMS["avg_hero_rec"]

        if parsed.damage_equals_atk:
            hero_atk = _safe_float(card.get("hero_atk")) or _avg_atk
            parsed.damage_amounts = [round(hero_atk)]

        if parsed.damage_equals_def:
            hero_def = _safe_float(card.get("hero_def")) or _avg_def
            parsed.damage_amounts = [round(hero_def)]

        if parsed.damage_equals_thw:
            hero_thw = _safe_float(card.get("hero_thw")) or _avg_thw
            parsed.damage_amounts = [round(hero_thw)]

        if parsed.threat_equals_thw:
            hero_thw = _safe_float(card.get("hero_thw")) or _avg_thw
            parsed.threat_amounts = [round(hero_thw)]

        if parsed.threat_equals_atk:
            hero_atk = _safe_float(card.get("hero_atk")) or _avg_atk
            parsed.threat_amounts = [round(hero_atk)]

        if getattr(parsed, "threat_equals_ally_thw", False):
            # Use sacrifice payoff value (above avg): players sacrifice their best ally
            parsed.threat_amounts = [CARD_EVALUATOR_PARAMS["sacrifice_ally_thw"]]

        if getattr(parsed, "threat_equals_ally_cost", False):
            parsed.threat_amounts = [CARD_EVALUATOR_PARAMS["avg_ally_cost_rounded"]]

        if parsed.heal_equals_rec:
            hero_rec = _safe_float(card.get("hero_rec")) or _avg_rec
            parsed.heal_amounts = [round(hero_rec)]

        # For dynamic prevent values (Parry: "equal to double your ATK")
        if parsed.prevent_count == 0 and "equal to double your ATK" in text:
            hero_atk = _safe_float(card.get("hero_atk")) or _avg_atk
            parsed.prevent_count = int(hero_atk * 2)

        if getattr(parsed, "damage_equals_damage_taken", False):
            parsed.damage_amounts = [CARD_EVALUATOR_PARAMS["damage_taken_proxy"]]

        if getattr(parsed, "threat_equals_damage_taken", False):
            parsed.threat_amounts = [CARD_EVALUATOR_PARAMS["damage_taken_proxy"]]

        # "For each different resource type you used to pay" — scale threat/damage
        # by expected resource diversity (CALIBRATED: avg 2.5 types at cost-3).
        # Example: Three Steps Ahead (cost=3, 2 threat per type → 5 expected threat).
        if re.search(r"for each different resource type", text.lower()) and parsed.threat_amounts:
            avg_types = round(CARD_EVALUATOR_PARAMS["avg_resource_diversity"])  # 3 types
            parsed.threat_amounts = [amt * avg_types for amt in parsed.threat_amounts]
        if re.search(r"for each different resource type", text.lower()) and parsed.damage_amounts:
            avg_types = round(CARD_EVALUATOR_PARAMS["avg_resource_diversity"])  # 3 types
            # Only scale damage that looks like a per-type bonus (usually 1-2 per type)
            # Don't scale large base damage (first amount is base, subsequent are per-type)
            if len(parsed.damage_amounts) > 1:
                parsed.damage_amounts[1:] = [amt * avg_types for amt in parsed.damage_amounts[1:]]

        # "Each character that player controls gets +N ATK/THW" — scale by avg characters.
        # Also handles "each [[Trait]] character" (e.g., Avengers Assemble!).
        # Example: Lead from the Front (+1 ATK/THW to each character = 2× hero + ally)
        if re.search(r"each (?:\[\[.*?\]\]\s+)?character.*?\+\d+.*?(?:atk|thw)", text.lower()) or \
           re.search(r"\+\d+\s*(?:atk|thw).*?each (?:\[\[.*?\]\]\s+)?character", text.lower()):
            n_chars = CARD_EVALUATOR_PARAMS["avg_chars_for_mass_boost"]  # 2.0
            parsed.hero_atk_boost = round(parsed.hero_atk_boost * n_chars)
            parsed.hero_thw_boost = round(parsed.hero_thw_boost * n_chars)

        # "For each [X] you control/in play, choose: N threat OR N damage" —
        # The player always picks the better option (threat_er > damage_er).
        # Scale threat by avg_for_each_control_count; drop damage to avoid double-counting.
        # Handles "for each [[X]] support" and "for each different [[Trait]] on friendly".
        if re.search(r"for each (?:different\s+)?(?:\[\[.*?\]\]\s+)?(?:\w+\s+)?(?:you control|in play|on friendly)", text.lower()) and \
           "choose" in text.lower() and parsed.threat_amounts and parsed.damage_amounts:
            avg_count = CARD_EVALUATOR_PARAMS["avg_for_each_control_count"]  # 3.0
            parsed.threat_amounts = [round(amt * avg_count) for amt in parsed.threat_amounts[:1]]
            parsed.damage_amounts = []  # CHOICE (OR), not both

        valuer = self._get_valuer_for_card(card)
        card_type = "hero" if card.get("faction_code") == "hero" else "event"
        breakdown = valuer.value_effects(parsed, card_type)

        # Alliance keyword: multiple players can contribute resources, adding
        # versatility. Small bonus since it makes the card easier to play in multiplayer.
        # Alliance appears in the card text (not the traits field).
        if "alliance" in text.lower():
            breakdown["alliance"] = CARD_EVALUATOR_PARAMS["alliance_bonus"]

        # For X-cost cards, scale effects by X amount
        if x_cost:
            for key in list(breakdown.keys()):
                if breakdown[key] > 0:
                    breakdown[key] = round(breakdown[key] * x_amount, 3)

        # PvP Calculated Risk: "deal it to enemy team as facedown encounter card".
        # The "search" here is into the opponent's deck — no benefit to the player.
        # Replace the generic search value with pvp_encounter_burden ER.
        if re.search(r"as a facedown encounter card", text.lower()):
            breakdown.pop("search", None)
            breakdown["pvp_encounter_burden"] = PVP_LEADER_STATS["pvp_encounter_burden_er"]

        effect_value = sum(breakdown.values())

        # Check if this is a defense event (provides block)
        block_value = 0.0
        if parsed.tough_count > 0 or "prevent" in text.lower():
            valuer = self._get_valuer_for_card(card)
            block_value = valuer.value_block(1) * CARD_EVAL_SCALING["event_partial_block_mult"]

        # Cost penalty (steeper for events)
        cost_penalty = self.er_model.apply_cost_penalty(cost, "event")

        # Restriction factor (events with restrictions are narrower)
        restriction_factor = self.er_model.compute_restriction_factor(
            parsed.trait_restrictions, parsed.form_restriction
        )
        if parsed.form_restriction:
            restriction_factor *= CARD_EVALUATOR_PARAMS["event_form_restriction_factor"]
        if re.search(r"only spend \[", text.lower()):
            restriction_factor *= CARD_EVALUATOR_PARAMS["resource_type_restriction_factor"]

        versatility_bonus = self.er_model.compute_versatility_bonus(
            len(breakdown)
        )

        ev = CardEvaluation(
            code=card.get("code", ""),
            name=card.get("name", ""),
            card_type="event",
            cost=cost,
            faction=card.get("faction_code", ""),
            effect_value=effect_value,
            block_value=block_value,
            cost_penalty=cost_penalty,
            restriction_factor=restriction_factor,
            versatility_bonus=versatility_bonus,
            lifetime_factor=1.0,
            effect_breakdown=breakdown,
        )

        return self.er_model.finalize(ev)

    def _evaluate_upgrade(self, card: dict) -> CardEvaluation:
        """
        Upgrades are permanent attachments with ongoing effects.

        Value is amortized over expected lifetime (~8 turns):
        - Stat bonuses: atk_bonus * dmg_boon + thw_bonus * thw_boon per turn
        - Active abilities: exhaust-triggered effects * uses_per_game
        - Passive abilities: ongoing effects (tough, retaliate, etc.)
        - Gentler cost penalties (amortized)
        """
        text = str(card.get("text", "") or "")
        parsed = self.parser.parse(text)

        cost = int(_safe_float(card.get("cost", 0)))
        lifetime = EXPECTED_LIFETIME["upgrade"]

        # Stat bonuses from the card itself
        atk_bonus = _safe_float(card.get("attack", 0))
        thw_bonus = _safe_float(card.get("thwart", 0))
        base_stat_value = (atk_bonus * ER_BASELINES["damage_er"] + thw_bonus * ER_BASELINES["threat_er"]) * lifetime

        # Effect value (recurring over lifetime)
        valuer = self._get_valuer_for_card(card)
        breakdown = valuer.value_effects(parsed, "upgrade")

        # Structural floor: upgrades with non-empty text and cost>0 but no parsed effects
        # are structural/utility cards that do something the parser can't model.
        if not breakdown and text.strip() and cost > 0:
            breakdown["structural_utility"] = CARD_EVAL_SCALING["structural_utility_floor"]

        # Differentiate between one-shot and recurring effects
        # Key insight: interrupt/response effects ("When X, do Y") fire once
        # per trigger event, not every turn. They should NOT be lifetime-scaled.
        is_triggered = parsed.is_interrupt or parsed.is_response or parsed.is_forced_response

        # Counter-limited cards ("Uses (N counters)"): total uses are finite.
        # Scale ALL scaleable effects by uses_count instead of lifetime × factor.
        uses_count = parsed.uses_count

        effect_value = 0.0
        scaled_breakdown = {}
        for effect_name, val in breakdown.items():
            if effect_name in ("damage", "threat"):
                # Conditional effects ("if X, deal Y damage") are NOT recurring
                if effect_name == "damage" and parsed.damage_is_conditional:
                    scaled_val = val  # one-shot, already reduced by 0.3 factor
                elif uses_count > 0:
                    scaled_val = val * uses_count  # finite counter-limited uses
                elif is_triggered:
                    scaled_val = val  # one-shot: "When defeated, remove 4 threat"
                elif parsed.requires_exhaust:
                    # Exhaust ability: usable once per turn
                    scaled_val = val * min(lifetime * 0.5, 4)
                else:
                    # Passive or triggered: scale differently
                    scaled_val = val * min(lifetime * 0.3, 3)
            elif effect_name in ("stun", "confuse", "tough"):
                # Status effects: very valuable if repeatable
                if uses_count > 0:
                    scaled_val = val * uses_count
                elif is_triggered:
                    scaled_val = val
                elif parsed.requires_exhaust:
                    scaled_val = val * min(lifetime * 0.4, 3)
                else:
                    scaled_val = val
            elif effect_name == "draw":
                # Recurring draw
                if uses_count > 0:
                    scaled_val = val * uses_count
                elif is_triggered:
                    scaled_val = val
                elif parsed.requires_exhaust:
                    scaled_val = val * min(lifetime * 0.5, 4)
                else:
                    scaled_val = val
            elif effect_name == "ready":
                if uses_count > 0:
                    scaled_val = val * uses_count
                elif is_triggered:
                    scaled_val = val
                else:
                    scaled_val = val * min(lifetime * 0.4, 3)
            elif effect_name in ("event_damage_boost", "event_threat_boost"):
                # Upgrade event boosters (Embiggen!, Honed Technique) are repeatable
                # via exhaust — fire once per turn when you play an attack/thwart event
                if uses_count > 0:
                    scaled_val = val * uses_count
                elif parsed.requires_exhaust:
                    scaled_val = val * min(lifetime * 0.5, 4)
                else:
                    scaled_val = val * min(lifetime * 0.4, 3)
            elif effect_name == "resource_gen":
                # Exhaust-to-generate resource (Quincarrier, Black Widow's Gauntlet, etc.)
                # Scale like draw — usable once per turn via exhaust
                if uses_count > 0:
                    scaled_val = val * uses_count
                elif is_triggered:
                    scaled_val = val
                elif parsed.requires_exhaust:
                    scaled_val = val * min(lifetime * 0.5, 4)
                else:
                    scaled_val = val
            elif effect_name in ("hero_atk_boost", "hero_thw_boost", "hero_def_boost",
                                 "ally_atk_boost", "ally_thw_boost"):
                # Per-attack stat boosts: scale by uses_count if counter-limited
                if uses_count > 0:
                    scaled_val = val * uses_count
                else:
                    scaled_val = val  # existing: permanent boost valued per-use
            else:
                # Search, scout, spend_cost, cancel_treachery, etc.
                if uses_count > 0:
                    # Counter-limited: scale finite-use effects (cancel treachery × 3, etc.)
                    _scaleable = ("search", "cancel", "heal", "recursion", "spend_cost")
                    if any(effect_name.startswith(p) for p in _scaleable):
                        scaled_val = val * uses_count
                    else:
                        scaled_val = val
                else:
                    scaled_val = val
            effect_value += scaled_val
            scaled_breakdown[effect_name] = round(scaled_val, 3)

        # Cost penalty (gentler for upgrades)
        cost_penalty = self.er_model.apply_cost_penalty(cost, "upgrade")

        # Tempo tax (slot occupation)
        tempo_tax = self.er_model.apply_tempo_tax("upgrade")

        restriction_factor = self.er_model.compute_restriction_factor(
            parsed.trait_restrictions, parsed.form_restriction
        )
        versatility_bonus = self.er_model.compute_versatility_bonus(
            len(breakdown)
        )

        ev = CardEvaluation(
            code=card.get("code", ""),
            name=card.get("name", ""),
            card_type="upgrade",
            cost=cost,
            faction=card.get("faction_code", ""),
            base_stat_value=base_stat_value,
            effect_value=effect_value,
            cost_penalty=cost_penalty,
            tempo_tax=tempo_tax,
            restriction_factor=restriction_factor,
            versatility_bonus=versatility_bonus,
            lifetime_factor=lifetime,
            effect_breakdown=breakdown,
            scaled_breakdown=scaled_breakdown,
        )

        return self.er_model.finalize(ev)

    def _evaluate_support(self, card: dict) -> CardEvaluation:
        """
        Supports are similar to upgrades but:
        - Takes a board slot (limited slots)
        - Usually no stat bonuses - pure utility
        - Often has health (can be destroyed)
        - Higher variance in power level
        """
        text = str(card.get("text", "") or "")
        parsed = self.parser.parse(text)

        cost = int(_safe_float(card.get("cost", 0)))
        lifetime = EXPECTED_LIFETIME["support"]

        # Supports rarely have stat bonuses
        base_stat_value = 0.0

        # Effect value (recurring)
        valuer = self._get_valuer_for_card(card)
        breakdown = valuer.value_effects(parsed, "support")

        # Structural floor: supports with non-empty text and cost>0 but no parsed effects.
        if not breakdown and text.strip() and cost > 0:
            breakdown["structural_utility"] = CARD_EVAL_SCALING["structural_utility_floor"]

        effect_value = 0.0
        scaled_breakdown = {}
        is_triggered = parsed.is_interrupt or parsed.is_response or parsed.is_forced_response
        uses_count = parsed.uses_count
        for effect_name, val in breakdown.items():
            if uses_count > 0:
                # Counter-limited: finite uses cap all scaleable effects
                scaled_val = val * uses_count
            elif is_triggered:
                scaled_val = val  # one-shot triggered effect
            elif parsed.requires_exhaust:
                scaled_val = val * min(lifetime * 0.5, 3)
            else:
                scaled_val = val * min(lifetime * 0.3, 2)
            effect_value += scaled_val
            scaled_breakdown[effect_name] = round(scaled_val, 3)

        # Cost penalty
        cost_penalty = self.er_model.apply_cost_penalty(cost, "support")

        # Tempo tax
        tempo_tax = self.er_model.apply_tempo_tax("support")

        # Board slot cost
        board_slot = self.er_model.apply_board_slot_cost("support")

        # Fragility penalty: supports with health can be destroyed
        health = int(_safe_float(card.get("health", 0)))
        _frag_lo = CARD_EVALUATOR_PARAMS["support_fragility_low_hp_threshold"]
        _frag_mid = CARD_EVALUATOR_PARAMS["support_fragility_mid_hp_threshold"]
        fragility_penalty = 0.0
        if health > 0 and health <= _frag_lo:
            fragility_penalty = CARD_EVALUATOR_PARAMS["support_fragility_low_penalty"]
        elif health > 0 and health <= _frag_mid:
            fragility_penalty = CARD_EVALUATOR_PARAMS["support_fragility_mid_penalty"]

        restriction_factor = self.er_model.compute_restriction_factor(
            parsed.trait_restrictions, parsed.form_restriction
        )
        versatility_bonus = self.er_model.compute_versatility_bonus(
            len(breakdown)
        )

        ev = CardEvaluation(
            code=card.get("code", ""),
            name=card.get("name", ""),
            card_type="support",
            cost=cost,
            faction=card.get("faction_code", ""),
            base_stat_value=base_stat_value,
            effect_value=effect_value,
            cost_penalty=cost_penalty,
            tempo_tax=tempo_tax,
            board_slot_cost=board_slot + fragility_penalty,
            restriction_factor=restriction_factor,
            versatility_bonus=versatility_bonus,
            lifetime_factor=lifetime,
            effect_breakdown=breakdown,
            scaled_breakdown=scaled_breakdown,
        )

        return self.er_model.finalize(ev)

    def _evaluate_resource(self, card: dict) -> CardEvaluation:
        """
        Resource cards generate resources when discarded to pay for other cards.

        Their value comes from:
        1. Base resource generation (from printed resource icons)
        2. Conditional doubling effects (The Power of X, Self Confidence)
        3. Rider effects (damage, draw, tough, etc.)

        ER logic:
        - Card costs 1 ER (the card itself, printed cost = 0)
        - Card generates N resources = N ER of value
        - Net ER = N - 1, plus rider effects
        """
        import re
        text = str(card.get("text", "") or "")
        text_lower = text.lower()
        parsed = self.parser.parse(text)
        er_cost = 1  # The card itself

        breakdown = {}

        # ── 1. Base resource generation from printed icons ──
        import math
        r_energy = int(card["resource_energy"]) if not math.isnan(card.get("resource_energy", float("nan"))) else 0
        r_mental = int(card["resource_mental"]) if not math.isnan(card.get("resource_mental", float("nan"))) else 0
        r_physical = int(card["resource_physical"]) if not math.isnan(card.get("resource_physical", float("nan"))) else 0
        r_wild = int(card["resource_wild"]) if not math.isnan(card.get("resource_wild", float("nan"))) else 0
        base_resources = r_energy + r_mental + r_physical + r_wild

        # ── 2. Check for conditional doubling ──
        has_double = "double the number of resources" in text_lower
        is_band_together = "generates [wild] for each ally" in text_lower
        is_energy_siphon = "generates 1 additional" in text_lower and "damage" in text_lower

        # Doubling rates vary by how broad the condition is:
        # - Basic cards: ~80% (every deck plays basics like Avengers Mansion, Quincarrier)
        # - Aspect cards: ~50% (only matches same-aspect cards in deck)
        # - Trait cards: ~50% (narrower pool but build-around decks maximize it)
        # - Self X (sustained damage): ~60% (damage is common in most games)
        if has_double and base_resources > 0:
            if "paying for a basic" in text_lower:
                double_rate = CARD_EVAL_SCALING["resource_double_rate_basic"]
            elif "sustained le" in text_lower:  # Self Confidence/Control/Preservation
                # "Double if <5 dmg, triple if 0 dmg"
                # With endurance/HP cards, staying under 5 is very common (~80%)
                # Triple at full HP bumps expected value: 0.8 * 2 + 0.2 * 3 = 2.2 avg multiplier
                # Net: base * 2.2 - base already counted = base + base * 1.2
                double_rate = CARD_EVAL_SCALING["resource_double_rate_sustained"]
            elif re.search(r"paying for an? \[\[", text_lower):  # trait-locked (Aerial, Psionic)
                double_rate = CARD_EVAL_SCALING["resource_double_rate_trait"]
            else:  # aspect-locked (Power of Aggression, etc.)
                double_rate = CARD_EVAL_SCALING["resource_double_rate_aspect"]
            resource_value = base_resources + base_resources * double_rate
        elif is_band_together:
            # Band Together: 0 base, generates 1 wild per ally (max 3)
            # Can be dead early game; avg ~1.5 allies in a typical turn
            resource_value = CARD_EVAL_SCALING["resource_band_together_avg"]
        elif is_energy_siphon:
            # Energy Siphon: 1 base energy + 1 per damage taken (max 3 extra)
            # Taking 1-2 damage is realistic; the damage itself has opportunity cost
            resource_value = CARD_EVAL_SCALING["resource_energy_siphon_avg"]
        else:
            resource_value = float(base_resources)

        breakdown["resource_gen"] = round(resource_value, 2)
        breakdown["resource_net"] = round(resource_value - er_cost, 3)

        # ── 2b. Wild resource versatility ──
        # Wild resources pay for anything — small flexibility premium
        wild_count = r_wild
        if is_band_together:
            wild_count = 1  # generates wild per ally
        if wild_count > 0:
            breakdown["wild_versatility"] = round(wild_count * 0.1, 3)

        # ── 3. Rider effects (damage, threat, draw, tough, etc.) ──
        valuer = self._get_valuer_for_card(card)
        rider_breakdown = valuer.value_effects(parsed, "resource")

        # "Do X OR do Y" effects are mutually exclusive — take max, not sum
        if parsed.heal_amounts and parsed.draw_count > 0:
            heal_key = "heal" if "heal" in rider_breakdown else None
            draw_key = "draw" if "draw" in rider_breakdown else None
            if heal_key and draw_key:
                # Keep only the higher value
                if rider_breakdown[heal_key] >= rider_breakdown[draw_key]:
                    rider_breakdown[draw_key] = 0.0
                else:
                    rider_breakdown[heal_key] = 0.0

        for key, val in rider_breakdown.items():
            breakdown[key] = val

        effect_value = sum(breakdown.values())

        # ── 4. Restriction factor ──
        restriction_factor = self.er_model.compute_restriction_factor(
            parsed.trait_restrictions, parsed.form_restriction
        )
        if has_double and base_resources > 0:
            if "paying for a basic" in text_lower:
                # Basic doubling is barely a restriction — basics in every deck
                restriction_factor = min(restriction_factor * 1.0, 1.0)
            elif re.search(r"paying for an? \[\[", text_lower):
                # Trait-locked doubling: in build-around decks it's ~100%,
                # so reduce the restriction penalty.
                restriction_factor = max(restriction_factor, CARD_EVAL_SCALING["resource_trait_restriction_floor"])
            else:
                # Aspect doubling — slight conditional restriction
                restriction_factor *= CARD_EVAL_SCALING["resource_aspect_restriction_factor"]

        ev = CardEvaluation(
            code=card.get("code", ""),
            name=card.get("name", ""),
            card_type="resource",
            cost=0,
            faction=card.get("faction_code", ""),
            effect_value=effect_value,
            cost_penalty=0.0,
            restriction_factor=restriction_factor,
            lifetime_factor=1.0,
            effect_breakdown=breakdown,
        )

        return self.er_model.finalize(ev)

    def _evaluate_generic(self, card: dict) -> CardEvaluation:
        """Fallback evaluator for unhandled card types."""
        text = str(card.get("text", "") or "")
        parsed = self.parser.parse(text)
        cost = int(_safe_float(card.get("cost", 0)))

        valuer = self._get_valuer_for_card(card)
        breakdown = valuer.value_effects(parsed, "generic")
        effect_value = sum(breakdown.values())

        cost_penalty = self.er_model.apply_cost_penalty(cost, "event")

        ev = CardEvaluation(
            code=card.get("code", ""),
            name=card.get("name", ""),
            card_type=card.get("type_code", "unknown"),
            cost=cost,
            faction=card.get("faction_code", ""),
            effect_value=effect_value,
            cost_penalty=cost_penalty,
            effect_breakdown=breakdown,
        )

        return self.er_model.finalize(ev)

    @staticmethod
    def _calculate_base_stats(card: dict) -> float:
        """Base stat value from ATK/THW (ally-style).

        Value = ATK * damage_er / CD (ER per HP of lifespan used for attacking).
        If CD=0 (free attack): ally can attack every turn without HP cost,
        so use expected_lifetime (2 turns) as the divisor instead.
        """
        atk = _safe_float(card.get("attack", 0))
        thw = _safe_float(card.get("thwart", 0))
        atk_cost = _safe_float(card.get("attack_cost", 1), 1)
        thw_cost = _safe_float(card.get("thwart_cost", 1), 1)

        damage_er = ER_BASELINES["damage_er"]
        threat_er = ER_BASELINES["threat_er"]

        # CD=0 means free attack/thwart: use expected lifetime as divisor
        atk_val = (atk * damage_er / atk_cost) if atk_cost > 0 else (atk * damage_er / 2.0 if atk > 0 else 0)
        thw_val = (thw * threat_er / thw_cost) if thw_cost > 0 else (thw * threat_er / 2.0 if thw > 0 else 0)

        return round(atk_val + thw_val, 2)

"""
pool_effect_evaluator.py - Evaluate cards using pre-parsed effects from the full pool.

The card_parser_full_pool.json contains structured, pre-parsed effects for 1,456 cards
across 31 effect types. This module bridges those parsed effects into the existing
ParsedEffects/EffectValuer pipeline, bypassing the regex-based text parser for
higher accuracy.

Key benefit: Effect types that the regex parser misses (self_damage, cancel,
play_from_outside, etc.) are properly populated from the structured data.
"""
import json
import re
from pathlib import Path
from typing import Dict, List, Optional

from mcda.analytics.balance.text_parser import ParsedEffects
from mcda.analytics.balance.effect_valuer import EffectValuer
from mcda.analytics.core.mechanic_values import ER_BASELINES, DRAW_VALUE_UI

# Per-unit ER weights for comparing modal branch values
_ER_WEIGHTS = {
    "damage": ER_BASELINES["damage_er"],
    "thwart": ER_BASELINES["threat_er"],
    "threat": ER_BASELINES["threat_er"],
    "heal": ER_BASELINES["heal_er"],
    "draw": DRAW_VALUE_UI,       # market price per draw (~1.6), not definitional 1.0
    "stun": 1.2,                 # contextual, estimate
    "confuse": 1.0,
    "tough": 1.3,
    "ready": 1.3,
}


# Condition discount tiers — how much a condition reduces an effect's value
# From 1,454/1,456 cards with condition fields in the pool
_CONDITION_PENALTIES = {
    # Modal choices = player picks best option = full value (no penalty)
    r"modal": 1.0,
    # Form-based conditions (Angel/Archangel) = guaranteed in correct form
    r"while in hero form": 0.85,
    r"while in alter.ego form": 0.75,
    r"if you are": 0.75,
    r"if your identity": 0.80,
    # Resource payment conditions = common, deckbuilder controls this
    r"if you paid for this card using": 0.85,
    r"if you paid for this": 0.85,
    r"if you spent": 0.82,
    r"spend": 0.82,
    # Defeat-based conditions = not guaranteed
    r"if this attack defeats": 0.60,
    r"if this defeats": 0.60,
    r"after .*? defeats": 0.65,
    # "Max X per" = artificial limit, not a discount
    r"max \d+ per": 1.0,
    # "until end of phase/round" = temporary, still reliable
    r"until the end of the": 1.0,
    # Trait-based conditions = deckbuilder controls
    r"if you have the": 0.85,
    r"if .*? has the": 0.85,
    r"if .*? trait": 0.85,
    # Per-X scaling (not conditional, just variable)
    r"for each": 1.0,
    r"equal to": 1.0,
    # "When X happens" = reactive but predictable
    r"when an enemy": 0.80,
    r"when a .*? is": 0.75,
    r"when .*? would": 0.75,
    # Attack-based reactions = common
    r"when .*? attack": 0.80,
    r"after .*? attack": 0.80,
    # "printed resource is" = deckbuilder controls
    r"printed resource is": 0.85,
    # Boss-specific (lowest reliability)
    r"if .*? villain": 0.60,
    r"if .*? stage": 0.40,      # Hard condition: specific villain state
    r"if .*? scheme": 0.65,
    r"if there is": 0.65,
    # Hero-lock: requires specific identity
    r"if your identity is": 0.30,
}

# Trigger flexibility hierarchy (higher = more flexible/valuable)
_TRIGGER_FLEXIBILITY = {
    "hero_action": 1.0,
    "action": 0.95,
    "alter_ego_action": 0.85,
    "response": 0.90,
    "interrupt": 0.95,
    "constant": 1.0,
    "enters_play": 0.90,
    "play": 0.95,
    "forced_response": 0.75,
    "leaves_play": 0.80,
}

# Effect type to cost-penalty mapping (for discard costs)
_EFFECT_IS_COST = {"self_damage", "discard"}


class PoolEffectBridge:
    """
    Bridges structured effects from card_parser_full_pool.json into the
    ParsedEffects format used by EffectValuer.

    Enables cards with pool entries to bypass regex text parsing and use
    the already-parsed structured effects directly.
    """

    def __init__(self, pool_path: Optional[str] = None):
        self.pool_path = pool_path or str(
            Path(__file__).resolve().parents[4] / "data" / "processed" / "card_parser_full_pool.json"
        )
        self._pool: List[dict] = []
        self._by_name: Dict[str, dict] = {}
        self._loaded = False

    def load(self) -> None:
        if self._loaded:
            return
        path = Path(self.pool_path)
        if not path.exists():
            raise FileNotFoundError(f"Pool file not found: {self.pool_path}")
        with open(path, encoding="utf-8") as f:
            self._pool = json.load(f)
        self._by_name = {e["name"]: e for e in self._pool if e.get("name")}
        self._loaded = True

    def find_card(self, name: str) -> Optional[dict]:
        if not self._loaded:
            self.load()
        return self._by_name.get(name)

    @staticmethod
    def _compute_condition_factor(condition: str) -> float:
        """
        Compute a penalty factor for a conditional effect.
        1.0 = no penalty, 0.5 = heavily conditional.
        """
        if not condition:
            return 1.0
        cond_lower = condition.lower().strip()
        # Try each regex pattern
        for pattern, penalty in _CONDITION_PENALTIES.items():
            if re.search(pattern, cond_lower):
                return penalty
        # Generic "if" patterns not matched above
        if cond_lower.startswith("if ") or " if " in cond_lower:
            return 0.70
        # Unknown condition → mild penalty
        return 0.85

    @staticmethod
    def _compute_trigger_factor(trigger: str) -> float:
        """Compute a flexibility factor from the trigger type."""
        if not trigger:
            return 0.90
        return _TRIGGER_FLEXIBILITY.get(trigger, 0.90)

    @staticmethod
    def _is_mutually_exclusive(cond_a: str, cond_b: str) -> bool:
        """
        Detect whether two conditions are mutually exclusive.
        Examples: Angel vs Archangel, "choose one" branches.
        """
        if not cond_a or not cond_b:
            return False
        a = cond_a.lower().strip()
        b = cond_b.lower().strip()
        # Same condition = same group, not mutually exclusive
        if a == b:
            return False
        # Modal "choose one" conditions are always mutually exclusive
        if "choose one" in a or "choose one" in b:
            return True
        if a.startswith("modal:") or b.startswith("modal:"):
            return True
        # Form opposites: "if you are Angel" vs "if you are Archangel"
        if "if you are" in a and "if you are" in b:
            return True
        if "if you are" in a and ("if archangel" in b or "if angel" in b):
            return True
        if ("if archangel" in a or "if angel" in a) and "if you are" in b:
            return True
        # Specific form-dependant patterns
        if ("if angel" in a or "if archangel" in a) and \
           ("if angel" in b or "if archangel" in b):
            return True
        return False

    def _resolve_mutually_exclusive_groups(self, effects: List[dict]) -> List[float]:
        """
        Detect and resolve mutually exclusive condition groups.
        Returns a list of multipliers: one per effect (1.0 = full, 0.0 = excluded).
        """
        # Group effects by condition
        groups = {}
        group_order = []
        for eff in effects:
            cond = eff.get("condition", "") or ""
            if cond not in groups:
                groups[cond] = []
                group_order.append(cond)
            groups[cond].append(eff)

        # Detect which conditions are mutually exclusive with which others
        conds = list(groups.keys())
        exclusive_sets = []  # List of lists: each inner list is a mutually-exclusive set
        assigned = set()

        for i, ca in enumerate(conds):
            if ca in assigned:
                continue
            current_set = [ca]
            assigned.add(ca)
            for j, cb in enumerate(conds):
                if j <= i or cb in assigned:
                    continue
                if self._is_mutually_exclusive(ca, cb):
                    current_set.append(cb)
                    assigned.add(cb)
            if len(current_set) > 1:
                exclusive_sets.append(current_set)

        # Build exclusion map: which conditions to zero out
        exclude = set()
        if exclusive_sets:
            for ex_set in exclusive_sets:
                # Evaluate each group's ER-weighted value, keep the best
                best_val = -1e9
                best_cond = None
                for cond in ex_set:
                    group_val = 0.0
                    for e in groups[cond]:
                        etype = e.get("type", "")
                        raw_val = abs(e.get("value", 0) or 0)
                        weight = _ER_WEIGHTS.get(etype, 0.8)
                        group_val += raw_val * weight
                    if group_val > best_val:
                        best_val = group_val
                        best_cond = cond
                # Exclude all other groups in the set
                for cond in ex_set:
                    if cond != best_cond:
                        exclude.add(cond)

        multipliers = []
        for eff in effects:
            cond = eff.get("condition", "") or ""
            if cond in exclude:
                multipliers.append(0.0)
            else:
                multipliers.append(1.0)
        return multipliers

    def effects_to_parsed(self, effects: List[dict]) -> ParsedEffects:
        """
        Convert a list of structured effects (from the pool JSON) into
        a ParsedEffects object compatible with EffectValuer.

        Key improvements over regex parser:
        - Pre-computed condition and trigger factors scale values directly
        - Mutually exclusive conditions (modal, form-based) use MAX not SUM
        - Splash damage (villain + each_enemy) detected automatically
        - All 31 pool effect types mapped to ParsedEffects fields
        """
        parsed = ParsedEffects()

        damage_amounts = []
        damage_targets = []
        damage_from_aoe = []        # Track which amounts are AOE
        threat_amounts = []
        threat_from_aoe = []
        heal_amounts = []
        kw_grants = []

        # Resolve mutually exclusive condition groups
        exclusivity_factors = self._resolve_mutually_exclusive_groups(effects)

        for i, eff in enumerate(effects):
            etype = eff.get("type", "")
            raw_value = eff.get("value", 0) or 0
            target = eff.get("target", "")
            trigger = eff.get("trigger", "")
            condition = eff.get("condition", "")
            aoe = eff.get("aoe", False)

            # Skip if this effect belongs to an excluded mutually-exclusive branch
            if i < len(exclusivity_factors) and exclusivity_factors[i] == 0.0:
                continue

            # Compute condition factor. Conditions reduce how often an effect
            # triggers (e.g. "if you are Angel" = ~75% of games).
            # The bridge sets correct flags so EffectValuer applies the
            # appropriate conditional penalty. Raw values are NOT scaled here
            # to avoid double-penalizing.
            cond_factor = self._compute_condition_factor(condition)
            is_conditional = cond_factor < 1.0
            trigger_factor = self._compute_trigger_factor(trigger)

            # Detect exhaust-based effects:
            # 1. Condition text contains "exhaust" as a cost
            # 2. Trigger is alter_ego_action (almost always requires exhaust)
            # 3. Trigger is hero_action and condition contains "spend" or "resource"
            if condition and "exhaust" in condition.lower():
                parsed.requires_exhaust = True
            elif trigger == "alter_ego_action":
                # Alter-ego actions on permanents almost always require exhaust
                parsed.requires_exhaust = True
            elif trigger == "hero_action" and condition and "spend" in condition.lower():
                # Some hero actions with resource spend imply exhaust
                pass  # too broad, leave for text parser

            if etype == "damage":
                is_aoe = aoe or target in ("each_enemy", "each_minion")
                if is_aoe:
                    parsed.damage_is_aoe = True

                if raw_value > 0:
                    damage_amounts.append(raw_value)
                    damage_targets.append(target)
                    damage_from_aoe.append(is_aoe)
                elif raw_value == 0 and condition:
                    # Variable damage: value=0 means parser couldn't determine
                    # the amount. Check condition for keyword hints.
                    cond_lower = condition.lower()
                    if "sustained" in cond_lower:
                        # "X = damage sustained" (Gamma Slam, This Card is Fire)
                        parsed.damage_equals_sustained = True
                    elif "equal to" in cond_lower:
                        # "X = hero ATK" or "X = printed cost"
                        if "atk" in cond_lower or "attack" in cond_lower:
                            parsed.damage_equals_atk = True
                        elif "cost" in cond_lower:
                            damage_amounts.append(3)  # avg card cost
                            damage_targets.append(target)
                            damage_from_aoe.append(is_aoe)
                    elif "per" in cond_lower or "for each" in cond_lower:
                        # Scaling damage: "1 damage per X"
                        damage_amounts.append(3)  # baseline 3 instances
                        damage_targets.append(target)
                        damage_from_aoe.append(is_aoe)
                        parsed.damage_is_conditional = True

            elif etype in ("thwart", "threat"):
                if raw_value > 0:
                    threat_amounts.append(raw_value)
                target_map = {
                    "scheme": "scheme",
                    "main_scheme": "main_scheme",
                    "side_scheme": "side_scheme",
                    "any_scheme": "any_scheme",
                }
                parsed.threat_target = target_map.get(target, "scheme")

            elif etype == "stun":
                parsed.stun_count = max(parsed.stun_count, raw_value)
                parsed.stun_target = target

            elif etype == "confuse":
                parsed.confuse_count = max(parsed.confuse_count, raw_value)
                parsed.confuse_target = target

            elif etype == "tough":
                parsed.tough_count = max(parsed.tough_count, raw_value)
                parsed.tough_target = target

            elif etype == "heal":
                if raw_value > 0:
                    heal_amounts.append(raw_value)

            elif etype == "draw":
                parsed.draw_count = max(parsed.draw_count, raw_value)
                parsed.draw_is_conditional = parsed.draw_is_conditional or is_conditional

            elif etype == "ready":
                parsed.ready_target = target
                parsed.ready_count = max(parsed.ready_count, raw_value)

            elif etype == "search":
                parsed.search_type = target

            elif etype == "scout":
                parsed.scout_cards_seen = max(parsed.scout_cards_seen, raw_value)

            elif etype == "cancel":
                if target in ("encounter_card", "encounter_deck", "treachery"):
                    parsed.cancel_treachery = True
                elif target == "villain":
                    parsed.cancel_attack = True
                elif target == "hero":
                    parsed.prevent_count = max(parsed.prevent_count, raw_value)

            elif etype == "self_damage":
                parsed.self_damage_cost = max(parsed.self_damage_cost, raw_value)

            elif etype == "block":
                parsed.prevent_count = max(parsed.prevent_count, raw_value)
                parsed.prevent_target = "all damage"

            elif etype == "overkill":
                kw_grants.append("overkill")
                parsed.damage_is_overkill = True

            elif etype == "piercing":
                kw_grants.append("piercing")
                parsed.damage_is_piercing = True

            elif etype == "ranged":
                kw_grants.append("ranged")
                parsed.damage_has_ranged = True

            elif etype == "retaliate":
                parsed.temp_retaliate = max(parsed.temp_retaliate, raw_value)

            elif etype == "stat_boost":
                self._map_stat_boost(parsed, target, raw_value, condition)

            elif etype == "hp_boost":
                parsed.hp_boost = max(parsed.hp_boost, raw_value)

            elif etype == "cost_reduction":
                parsed.cost_reduction = max(parsed.cost_reduction, raw_value)

            elif etype == "ally_limit_boost":
                parsed.ally_limit_increase = max(parsed.ally_limit_increase, raw_value)

            elif etype == "hand_size_boost":
                parsed.hand_size_increase = max(parsed.hand_size_increase, raw_value)

            elif etype == "move_threat":
                parsed.move_threat_amount = max(parsed.move_threat_amount, raw_value)

            elif etype == "minion_spawn":
                parsed.minion_spawn_type = "encounter_minion"

            elif etype == "play_from_outside":
                self._map_play_from_outside(parsed, target, raw_value, condition)

            elif etype == "discard":
                self._map_discard(parsed, target, raw_value, condition)

            elif etype == "resource":
                parsed.resource_gen_amount = max(parsed.resource_gen_amount, raw_value)

            elif etype == "recursion":
                self._map_recursion(parsed, trigger, raw_value, condition)

            elif etype == "remove_from_game":
                if raw_value > 0:
                    parsed.remove_from_game_when_revealed = True

            elif etype == "attach":
                self._map_attach(parsed, target, raw_value, condition)

            elif etype == "status_remove":
                if target:
                    if parsed.remove_status is None:
                        parsed.remove_status = []
                    parsed.remove_status.append(target)

        # Mark conditional for any effect type
        has_conditional = any(
            self._compute_condition_factor(e.get("condition", "")) < 1.0
            for e in effects
        )
        if has_conditional:
            parsed.damage_is_conditional = True

        # ── Post-processing ─────────────────────────────────────────────

        # Detect splash damage: one villain hit + one each_enemy hit
        splash_villain = 0
        splash_minions = 0
        if damage_amounts and damage_targets:
            for d, t, is_aoe in zip(damage_amounts, damage_targets, damage_from_aoe):
                if t in ("villain", "enemy") and not is_aoe:
                    splash_villain = max(splash_villain, d)
                if t in ("each_enemy", "each_minion") or is_aoe:
                    splash_minions = max(splash_minions, d)

        if splash_villain > 0 and splash_minions > 0:
            parsed.damage_is_splash = True
            # Merge into single damage entry: [primary, splash]
            parsed.damage_amounts = [splash_villain, splash_minions]
            parsed.damage_target = "enemy"
        else:
            parsed.damage_amounts = damage_amounts
            if damage_targets:
                # Primary target from first non-AOE damage effect
                primary_target = None
                for dt, is_aoe in zip(damage_targets, damage_from_aoe):
                    if not is_aoe:
                        primary_target = dt
                        break
                if not primary_target:
                    primary_target = damage_targets[0]
                if primary_target in ("each_enemy", "each_minion"):
                    parsed.damage_target = primary_target
                elif primary_target == "minion":
                    parsed.damage_target = "minion"
                else:
                    parsed.damage_target = "villain"
            if len(damage_targets) > 1 and not parsed.damage_is_splash:
                parsed.damage_targets = damage_targets

        if threat_amounts:
            parsed.threat_amounts = threat_amounts

        if heal_amounts:
            parsed.heal_amounts = heal_amounts
            # Heal target from last heal effect
            for eff in reversed(effects):
                if eff.get("type") == "heal":
                    parsed.heal_target = eff.get("target", "hero")
                    break

        if kw_grants:
            parsed.keyword_grants = list(set(kw_grants))  # Deduplicate

        parsed.has_effects = bool(effects)
        return parsed

    def _map_stat_boost(self, parsed: ParsedEffects, target: str, value: int,
                         condition: str = "") -> None:
        """
        Map stat_boost to appropriate ParsedEffects fields.
        Handles positive (boost) and negative (penalty) values.
        Falls back to hero_atk_boost for generic "hero" target when no
        stat type is specified (most common case: Combat Training).
        """
        target_lower = target.lower()
        cond_lower = (condition or "").lower()

        if target_lower == "scheme":
            return
        if target_lower in ("each_enemy", "villain", "minion"):
            return

        is_ally = "ally" in target_lower
        is_hero = "hero" in target_lower or target_lower == "self"
        is_player = "player" in target_lower
        is_any = target_lower in ("", "hero", "self", "player")

        stat_hint = ""
        if "atk" in target_lower or "attack" in target_lower:
            stat_hint = "atk"
        elif "thw" in target_lower or "thwart" in target_lower:
            stat_hint = "thw"
        elif "def" in target_lower or "defense" in target_lower:
            stat_hint = "def"
        elif "rec" in target_lower or "recovery" in target_lower:
            stat_hint = "rec"

        if not stat_hint and is_any:
            # Generic hero/self boost with no stat hint — card parser couldn't
            # determine which stat (e.g. Combat Training = +1 ATK).
            # Default to ATK as most common generic stat boost.
            if is_hero:
                parsed.hero_atk_boost = max(parsed.hero_atk_boost, value)
            elif is_ally:
                parsed.ally_atk_boost = max(parsed.ally_atk_boost, value)
            return

        if stat_hint == "atk":
            if is_ally:
                parsed.ally_atk_boost = value
            elif is_hero:
                parsed.hero_atk_boost = value
        elif stat_hint == "thw":
            if is_ally:
                parsed.ally_thw_boost = value
            elif is_hero:
                parsed.hero_thw_boost = value
        elif stat_hint == "def":
            if is_hero:
                parsed.hero_def_boost = value
        elif stat_hint == "rec":
            if is_hero:
                parsed.hero_rec_boost = value

    def _map_play_from_outside(self, parsed: ParsedEffects, target: str,
                                value: int, condition: str) -> None:
        """
        Map play_from_outside effects. Different targets mean different
        play-from-external-area mechanics.
        """
        target_lower = target.lower()

        if target_lower == "ally":
            parsed.free_ally_from_discard = True
            parsed.free_ally_count = max(parsed.free_ally_count, value)
        elif target_lower in ("discard_pile", "hand", "player"):
            # "Play card from discard/hand" — similar to search_put_into_play
            parsed.search_type = "deck_and_discard"
            parsed.search_put_into_play = True
        elif target_lower == "self" and value > 0:
            # Recurring card (recursion-type effect)
            if not parsed.recursion_type:
                parsed.recursion_type = "action"

    def _map_discard(self, parsed: ParsedEffects, target: str,
                     value: int, condition: str) -> None:
        """
        Map discard effects. Discarding player cards is a self-cost;
        discarding encounter cards is an encounter mill.
        """
        target_lower = target.lower()

        if target_lower in ("player", "self", "hand"):
            # Player discards their own cards = self-cost
            if value > 0:
                parsed.self_discard_cost = value
            else:
                # value=0 means variable (e.g. "discard hand")
                parsed.self_discard_cost = 1  # baseline 1 card
        elif target_lower in ("encounter_card", "encounter_deck"):
            # Discarding encounter cards = mill (positive effect)
            parsed.has_effects = True
        elif target_lower == "ally":
            # Discarding an ally as cost
            parsed.self_sacrifice_cost = max(parsed.self_sacrifice_cost, value or 1)
        elif target_lower == "minion":
            # Discard a minion → defeat minion effect
            parsed.defeat_minion = max(parsed.defeat_minion, value or 1)

    def _map_recursion(self, parsed: ParsedEffects, trigger: str,
                       value: int, condition: str) -> None:
        """Map recursion effects to recursion_type based on trigger."""
        if trigger == "interrupt":
            parsed.recursion_type = "interrupt"
        elif trigger == "action":
            parsed.recursion_type = "action"
        elif trigger in ("response", "enters_play"):
            parsed.recursion_type = "defeated"
        else:
            parsed.recursion_type = "generic"

    def _map_attach(self, parsed: ParsedEffects, target: str,
                    value: int, condition: str) -> None:
        """Map attach effects. Attaching is mostly a keyword/flag."""
        target_lower = target.lower()
        if target_lower in ("villain", "minion", "encounter_card"):
            # Encounter-style attachment — mark as encounter mill effect
            parsed.has_effects = True

    def try_parse_from_pool(self, card_name: str, card_text: str = "") -> Optional[ParsedEffects]:
        """
        Attempt to find a card in the pool and return its parsed effects.
        Returns None if the card is not in the pool.
        """
        entry = self.find_card(card_name)
        if entry is None:
            return None
        effects = entry.get("effects", [])
        if not effects:
            return None
        return self.effects_to_parsed(effects)

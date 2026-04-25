"""
evaluator.py — Heuristic ER scorer for CardInterlingua objects.

Weights come from verified ER baselines in mechanic_values.py where available,
with guessed values for effects not yet covered by the data pipeline.

Verified (DATA) weights:
  - damage_er:    0.732   (448 ER / 612 dmg, 150 events)
  - threat_er:    0.867   (209 ER / 241 threat, 79 events)
  - draw_er:      1.000   (by definition: 1 card = 1 ER)
  - heal_er:      1.100   (66 ER / 60 HP, 28 events)
  - prevent_er:   0.593   (16 ER / 27 HP, 9 events)

  Status effects (DERIVED from verified ATK/SCH + ER baselines):
  - stun:         1.809   (avg_atk × prevent_er × keyword_factor)
  - confuse:      1.885   (avg_sch × threat_er × keyword_factor)
  - tough:        2.097   (avg_atk × prevent_er × piercing_factor)

Guessed weights (not yet in the verified pipeline):
  - search, ready, cost_reduction, stat_boost, etc.
"""

from __future__ import annotations

from mcda.pipeline.card_parser.schema import (
    CardInterlingua,
    EffectType,
)

# ---------------------------------------------------------------------------
# Weight table — verified values from mechanic_values.py where possible
# ---------------------------------------------------------------------------

# DATA: from ER_BASELINES in mechanic_values.py
_DAMAGE_ER = 0.732     # DATA
_THWART_ER = 0.867     # DATA
_DRAW_ER = 1.000       # STRUCTURAL (1 card = 1 ER by definition)
_HEAL_ER = 1.100       # DATA
_BLOCK_ER = 0.732      # DATA (= damage_er, symmetric)
_PREVENT_ER = 0.593    # DATA

# DERIVED: status effects from verified ATK/SCH + ER baselines
# See CLAUDE.md: stun = avg_atk × prevent_er × keyword_factor
_STUN_ER = 1.809       # DERIVED
_CONFUSE_ER = 1.885    # DERIVED
_TOUGH_ER = 2.097      # DERIVED

# CALIBRATED / GUESSED: not yet covered by the compute pipeline
_SEARCH_ER = 2.000     # CALIBRATED (matches RESOURCE_VALUES["search_deck"] in villain_context)
_READY_ER = 1.500      # CALIBRATED (approximate, varies by target)
_COST_REDUCTION_ER = 1.000  # GUESSED (1 resource saved ≈ 1 ER)
_STAT_BOOST_ER = 0.700  # GUESSED (approximate value per +1 stat)
_HP_BOOST_ER = 0.500    # GUESSED (less valuable than heal — it's max HP, not immediate)
_RESOURCE_ER = 1.000    # STRUCTURAL (1 generated resource = 1 ER)
_RETALIATE_ER = 0.500   # GUESSED (situational, only triggers when attacked)
_EXTRA_ACTIVATION_ER = 1.500  # GUESSED (basic attack ≈ 1.5 ER with avg hero ATK)
_CANCEL_ER = 1.500      # GUESSED (depends on what's canceled)
_STATUS_REMOVE_ER = 0.500  # GUESSED (removing enemy status is niche)
_OVERKILL_ER = 0.200    # GUESSED (bonus value on top of damage)
_PIERCING_ER = 0.300    # GUESSED (negates tough, situational)

# Negative effects (detrimental to the player)
_MINION_SPAWN_PENALTY = -1.500   # GUESSED (encounter minion ≈ -1.5 ER)
_SIDE_SCHEME_SPAWN_PENALTY = -1.000  # GUESSED
_SELF_DAMAGE_PENALTY = -_DAMAGE_ER  # GUESSED (mirror of damage ER)
_DISCARD_PENALTY = -0.500       # GUESSED (forced discard of your own cards)

# Conditional penalty: effects that aren't guaranteed
_CONDITIONAL_FACTOR = 0.6  # 60% value for conditional effects

# Weight lookup by EffectType
_EFFECT_WEIGHTS: dict[EffectType, float] = {
    EffectType.DAMAGE: _DAMAGE_ER,
    EffectType.THWART: _THWART_ER,
    EffectType.HEAL: _HEAL_ER,
    EffectType.BLOCK: _BLOCK_ER,
    EffectType.STUN: _STUN_ER,
    EffectType.CONFUSE: _CONFUSE_ER,
    EffectType.TOUGH: _TOUGH_ER,
    EffectType.DRAW: _DRAW_ER,
    EffectType.RESOURCE: _RESOURCE_ER,
    EffectType.SEARCH: _SEARCH_ER,
    EffectType.READY: _READY_ER,
    EffectType.COST_REDUCTION: _COST_REDUCTION_ER,
    EffectType.STAT_BOOST: _STAT_BOOST_ER,
    EffectType.HP_BOOST: _HP_BOOST_ER,
    EffectType.HAND_SIZE_BOOST: 1.500,    # GUESSED (very valuable — extra card/turn)
    EffectType.ALLY_LIMIT_BOOST: 0.800,   # GUESSED (enables more allies in play)
    EffectType.RETALIATE: _RETALIATE_ER,
    EffectType.OVERKILL: _OVERKILL_ER,
    EffectType.PIERCING: _PIERCING_ER,
    EffectType.STATUS_REMOVE: _STATUS_REMOVE_ER,
    EffectType.CANCEL: _CANCEL_ER,
    EffectType.EXTRA_ACTIVATION: _EXTRA_ACTIVATION_ER,
    EffectType.MINION_SPAWN: _MINION_SPAWN_PENALTY,
    EffectType.SIDE_SCHEME_SPAWN: _SIDE_SCHEME_SPAWN_PENALTY,
    EffectType.DISCARD: _DISCARD_PENALTY,
    EffectType.ATTACH: 0.0,               # utility — value depends on what's attached
    EffectType.PLAY_FROM_OUTSIDE: 0.500,  # GUESSED (flexibility value)
    EffectType.REMOVE_FROM_GAME: 0.0,     # cost mechanic, not an effect
    EffectType.RECURSION: 1.000,          # GUESSED (≈ draw value for targeted retrieval)
    EffectType.MOVE_THREAT: 0.500,        # GUESSED
    EffectType.SELF_DAMAGE: _SELF_DAMAGE_PENALTY,
    EffectType.SCOUT: 0.300,              # GUESSED (info is less valuable than search)
    EffectType.OTHER: 0.0,  # unclassifiable → 0 by default
}


class HeuristicEvaluator:
    """
    Computes a heuristic ER score from a CardInterlingua.

    Formula:
        score = Σ(effect_value × weight × conditionality_factor) / max(cost, 1)

    Where:
      - effect_value: the numeric magnitude from AtomicEffect.value
      - weight: ER weight per unit from the table above
      - conditionality_factor: 1.0 for guaranteed, 0.6 for conditional
      - cost: card's printed cost (treated as 1 if cost=0 for division safety)
    """

    def __init__(
        self,
        custom_weights: dict[EffectType, float] | None = None,
        conditional_factor: float = _CONDITIONAL_FACTOR,
    ):
        self._weights = {**_EFFECT_WEIGHTS}
        if custom_weights:
            self._weights.update(custom_weights)
        self._conditional_factor = conditional_factor

    def score(self, card: CardInterlingua) -> float:
        """
        Compute the heuristic ER score for a card.

        Returns ER-per-cost ratio. Higher is better.
        """
        if card.is_complex_exception:
            return 0.0  # can't score unparseable cards

        total_effect_er = 0.0
        for effect in card.effects:
            weight = self._weights.get(effect.effect_type, 0.0)
            value = effect.value

            # Status effects (stun/confuse/tough) have value baked into weight
            # — use value=1 if the effect is present but value is 0
            if effect.effect_type in (
                EffectType.STUN, EffectType.CONFUSE, EffectType.TOUGH,
                EffectType.SEARCH, EffectType.READY, EffectType.PIERCING,
                EffectType.OVERKILL, EffectType.STATUS_REMOVE,
                EffectType.CANCEL, EffectType.HAND_SIZE_BOOST,
                EffectType.ALLY_LIMIT_BOOST, EffectType.REMOVE_FROM_GAME,
                EffectType.ATTACH, EffectType.PLAY_FROM_OUTSIDE,
                EffectType.RECURSION, EffectType.MOVE_THREAT,
            ):
                value = max(value, 1)

            effect_er = weight * value

            # Reduce conditional effects
            if effect.is_conditional or effect.condition:
                effect_er *= self._conditional_factor

            total_effect_er += effect_er

        cost = max(card.metadata.cost, 1)  # avoid division by zero
        return total_effect_er / cost

    def score_breakdown(self, card: CardInterlingua) -> dict:
        """
        Return a detailed breakdown of the score for debugging/display.

        Returns dict with per-effect contributions and the final score.
        """
        if card.is_complex_exception:
            return {
                "card": card.metadata.name,
                "score": 0.0,
                "note": "complex_exception — cannot score",
            }

        effects_detail = []
        total_er = 0.0
        for effect in card.effects:
            weight = self._weights.get(effect.effect_type, 0.0)
            value = effect.value
            if effect.effect_type in (
                EffectType.STUN, EffectType.CONFUSE, EffectType.TOUGH,
                EffectType.SEARCH, EffectType.READY, EffectType.PIERCING,
                EffectType.OVERKILL, EffectType.STATUS_REMOVE,
                EffectType.CANCEL,
            ):
                value = max(value, 1)

            contribution = weight * value
            if effect.is_conditional or effect.condition:
                contribution *= self._conditional_factor

            total_er += contribution
            effects_detail.append({
                "type": effect.effect_type.value,
                "value": value,
                "weight": round(weight, 3),
                "conditional": effect.is_conditional or bool(effect.condition),
                "contribution": round(contribution, 3),
            })

        cost = max(card.metadata.cost, 1)
        return {
            "card": card.metadata.name,
            "cost": card.metadata.cost,
            "total_effect_er": round(total_er, 3),
            "er_per_cost": round(total_er / cost, 3),
            "effects": effects_detail,
            "parse_confidence": card.parse_confidence,
            "parse_tier": card.parse_tier,
        }

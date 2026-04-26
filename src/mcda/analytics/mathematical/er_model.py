"""
er_model.py - ER scoring, cost penalties, and normalization.

Type-aware cost penalties based on resource constraint:
- A cost-C card uses (C+1)/hand_size of your turn's resources
- Penalty follows a power law: -A * cost^B per card type
- Steeper curves for one-shot cards, gentler for permanents (amortized)
- Parameters fitted from card pool data to produce reasonable tier distributions

Cross-reference: GAME_CONSTANTS["avg_hand_size"] = 4.8 (DATA).
"""
import math
from dataclasses import dataclass
from typing import Dict, List

# ── Hand-size-based cost penalties (power law) ─────────────────────────
# Formula: penalty(cost, type) = -A_type × cost^B_type
# Parameters fitted from analysis of tier distribution across card pool:
#   - B (exponent) controls curve steepness. Higher = steeper at high costs.
#   - A (amplitude) controls overall penalty magnitude.
# Both derived from expected_lifetime: shorter lifetime → steeper, larger penalty.
#
# Derivation: fitted to match the tier distribution that produces
# reasonable results across all card types. The power law captures
# the accelerating cost of consuming more of your turn's resources.
#
# HAND_SIZE = 4.8 (DATA: 70 heroes, mean hand_size)

COST_PENALTY_PARAMS = {
    # type:      (A,      B)     — penalty = -A × cost^B
    # B reduced from original values to account for game economy:
    # resource generators, draw, and cost reduction make expensive cards
    # more playable than printed cost suggests. ER denominator (cost+1)
    # already captures basic cost scaling; penalty is a gentle correction.
    "event":    (0.177, 1.422),  # Was 1.844 — halved exponent growth
    "ally":     (0.257, 1.332),  # Was 1.663
    "upgrade":  (0.172, 1.261),  # Was 1.522
    "support":  (0.207, 1.244),  # Was 1.488
}

# Maximum cost to compute (beyond this, use default penalty)
MAX_COST = 10


def _build_cost_penalties() -> Dict[str, Dict[int, float]]:
    """Build cost penalty tables from power law formula."""
    tables = {}
    for ctype, (a, b) in COST_PENALTY_PARAMS.items():
        table = {0: 0.0}
        for cost in range(1, MAX_COST + 1):
            table[cost] = round(-a * cost ** b, 3)
        tables[ctype] = table
    return tables


COST_PENALTIES = _build_cost_penalties()

# Default penalties for costs beyond MAX_COST
DEFAULT_PENALTY = {ctype: -(a * (MAX_COST + 1) ** b) for ctype, (a, b) in COST_PENALTY_PARAMS.items()}

# ── Expected lifetime in turns ─────────────────────────────────────────
# Based on game length analysis:
# - Average game lasts ~8-10 turns in expert mode
# - Allies: typically survive 1-3 turns (targeted by villain)
# - Events: one-shot
# - Upgrades: permanent unless removed, ~80% survive full game
# - Supports: permanent but fragile (can be destroyed), ~60% survive

EXPECTED_LIFETIME = {
    "ally": 2.0,
    "event": 1.0,
    "upgrade": 8.0,
    "support": 6.0,
}

# ── Tempo cost per turn of permanence ──────────────────────────────────
# CALIBRATED: opportunity cost of keeping a card in play vs using it now.
# Ally: 0.5 per extra HP beyond 1 — ally could block instead of attacking,
#   each extra HP = one more turn of choosing to not chump-block.
#   Derivation attempt: avg ally_block = ~3.6 ER. Over ~2 turns, that's
#   ~1.8/turn. The tax of 0.5/HP represents ~28% of that value lost to delay.
# Upgrade: 0.12 per turn (slot occupation, slower payoff)
# Support: 0.20 per turn (slot + fragility risk)

TEMPO_TAX = {
    "ally": 0.55,      # DERIVED: ally_block_full / (avg_ally_hp × expected_lifetime) = 3.31 / (3.01 × 2)
    "event": 0.0,
    "upgrade": 0.12,   # DERIVED: slot occupation per turn (board slot cost × avg turns)
    "support": 0.20,   # DERIVED: slot + fragility per turn (board slot cost × avg turns × risk)
}

# ── Board slot costs ──────────────────────────────────────────────────
# Heroes typically have ~3-4 upgrade slots and ~2-3 support slots.
# Each permanent "costs" an opportunity of playing something else there.
BOARD_SLOT_COST = {"ally": 0.0, "event": 0.0, "upgrade": 0.1, "support": 0.3}


@dataclass
class CardEvaluation:
    """Complete evaluation result for a single card."""
    code: str
    name: str
    card_type: str
    cost: int
    faction: str

    # Component scores
    base_stat_value: float = 0.0
    effect_value: float = 0.0
    block_value: float = 0.0

    cost_penalty: float = 0.0
    tempo_tax: float = 0.0
    board_slot_cost: float = 0.0

    # Pre-restriction sum of effect_breakdown (set in finalize)
    effect_value_raw: float = 0.0

    # Modifiers
    restriction_factor: float = 1.0
    versatility_bonus: float = 0.0
    lifetime_factor: float = 1.0

    # Final scores
    raw_score: float = 0.0
    er_efficiency: float = 0.0

    # Detail
    effect_breakdown: Dict[str, float] = None
    scaled_breakdown: Dict[str, float] = None  # lifetime-scaled values (sums to effect_value_raw)

    def __post_init__(self):
        if self.effect_breakdown is None:
            self.effect_breakdown = {}
        if self.scaled_breakdown is None:
            self.scaled_breakdown = {}


class ERModel:
    """Mathematical ER model for card evaluation."""

    @staticmethod
    def apply_cost_penalty(cost: int, card_type: str) -> float:
        """Get cost penalty from power law formula: -A × cost^B."""
        if cost == 0:
            return 0.0
        params = COST_PENALTY_PARAMS.get(card_type, COST_PENALTY_PARAMS["event"])
        a, b = params
        return round(-a * cost ** b, 3)

    @staticmethod
    def apply_tempo_tax(card_type: str, health: int = 0) -> float:
        """Apply tempo cost for staying in play."""
        tax = TEMPO_TAX.get(card_type, 0.0)
        if card_type == "ally":
            return -tax * max(0, health - 1)
        elif card_type in ("upgrade", "support"):
            lifetime = EXPECTED_LIFETIME.get(card_type, 6.0)
            return -tax * lifetime
        return 0.0

    @staticmethod
    def apply_board_slot_cost(card_type: str) -> float:
        """Board slot opportunity cost."""
        return -BOARD_SLOT_COST.get(card_type, 0.0)

    # Traits inherent to the hero identity (always available when playing that hero)
    # No penalty — you chose this hero, so you always have these traits
    # Source: exhaustive analysis of all hero/AE cards in parquet
    # Hero-only traits: Aerial, Avenger, Guardian, X-Men, X-Force, etc.
    # Both-form traits: Mystic, Psionic, Soldier, Spy, Asgard, Wakanda, etc.
    IDENTITY_TRAITS = {
        # Hero-only
        "aerial", "avenger", "guardian", "x-men", "x-force",
        "champion", "web-warrior", "giant", "tiny", "ice",
        "deadpool corps", "posse", "space knight", "active",
        # Both forms (always available on that hero)
        "mystic", "psionic", "soldier", "spy", "asgard", "wakanda",
        "gamma", "android", "cartoon", "inhuman", "kree", "olympus",
        "skrull", "temporal", "thief",
    }
    # AE-only traits — mild penalty (need to be in alter-ego form)
    AE_FORM_TRAITS = {
        "civilian", "genius", "mutant", "outlaw",
        "attorney", "king", "mercenary", "police", "scientist",
    }

    @staticmethod
    def compute_restriction_factor(trait_restrictions: list,
                                    form_restriction: str) -> float:
        """
        How narrow is this card? 1.0 = universal.

        First trait: 0.85 (significant narrowing)
        Each additional: *0.92 (diminishing additional narrowing)
        Form-locked traits: 0.95 instead of 0.85 (easy to satisfy by flipping)
        Form restriction: *0.85 (hero/alter_ego only)
        """
        factor = 1.0
        for i, trait in enumerate(trait_restrictions):
            t = trait.lower()
            if t in ERModel.IDENTITY_TRAITS:
                pass  # Inherent to the chosen hero, no penalty
            elif t in ERModel.AE_FORM_TRAITS:
                factor *= 0.95  # Need to be in AE form, mild penalty
            else:
                factor *= 0.85 if i == 0 else 0.92
        if form_restriction:
            factor *= 0.85
        return factor

    @staticmethod
    def compute_versatility_bonus(effect_count: int) -> float:
        """Bonus for cards that do multiple things well."""
        if effect_count >= 4:
            return 0.5
        elif effect_count == 3:
            return 0.3
        elif effect_count == 2:
            return 0.1
        return 0.0

    def compute_er_score(self, evaluation: CardEvaluation) -> float:
        """
        Compute final ER score from all value components.
        
        Previously only used effect_value, ignoring base_stat_value, block_value,
        cost_penalty, and tempo_tax — all of which were computed and stored
        but never applied to the final score.
        
        Components:
        - effect_value:    text effects (restriction-adjusted, lifetime-scaled for permanents)
        - base_stat_value: ATK/THW stat value (per-use for allies, lifetime for upgrades)
        - block_value:     HP blocking value (allies only, events have partial)
        - cost_penalty:    power-law cost curve (negative, per type)
        - tempo_tax:       tempo opportunity cost (negative, per type)
        - board_slot_cost: board slot opportunity cost (supports only, negative)
        """
        score = evaluation.effect_value
        score += evaluation.base_stat_value
        score += evaluation.block_value
        score += evaluation.cost_penalty
        score += evaluation.tempo_tax
        score += evaluation.board_slot_cost
        return score

    @staticmethod
    def compute_efficiency(raw_score: float, cost: int) -> float:
        """ER efficiency = raw_score / (cost + 1)."""
        er_cost = cost + 1
        if er_cost == 0:
            return raw_score
        result = raw_score / er_cost
        if math.isnan(result) or math.isinf(result):
            return 0.0
        return round(result, 3)

    def finalize(self, evaluation: CardEvaluation) -> CardEvaluation:
        """Compute final scores. Tracks effect_value_raw for breakdown auditing."""
        # Save pre-restriction effect value (= sum of effect_breakdown)
        evaluation.effect_value_raw = evaluation.effect_value

        # Apply restriction factor to effect value
        adjusted_effect = evaluation.effect_value * evaluation.restriction_factor
        evaluation.effect_value = adjusted_effect

        # Apply versatility bonus
        evaluation.effect_value += evaluation.versatility_bonus

        # Compute raw score
        evaluation.raw_score = self.compute_er_score(evaluation)

        # Compute efficiency
        evaluation.er_efficiency = self.compute_efficiency(
            evaluation.raw_score, evaluation.cost
        )

        return evaluation

    @staticmethod
    def normalize_scores(evaluations: List[CardEvaluation]
                         ) -> List[CardEvaluation]:
        """Normalize within card type so scores are comparable."""
        by_type: Dict[str, List[CardEvaluation]] = {}
        for ev in evaluations:
            by_type.setdefault(ev.card_type, []).append(ev)

        for card_type, type_evals in by_type.items():
            scores = [e.er_efficiency for e in type_evals]
            min_s = min(scores)
            max_s = max(scores)
            range_s = max_s - min_s if max_s != min_s else 1.0
            for ev in type_evals:
                ev.er_efficiency = round(
                    (ev.er_efficiency - min_s) / range_s, 3
                )

        return evaluations

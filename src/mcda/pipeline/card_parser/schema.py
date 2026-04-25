"""
schema.py — Pydantic Interlingua models for Marvel Champions card parsing.

Defines the structured representation that the LLM parser targets.
Each card becomes a CardInterlingua with metadata + a list of AtomicEffects.

Design notes:
  - EffectType covers the major mechanic categories from the ER model.
  - Target is intentionally broad; the evaluator resolves context.
  - condition captures free-text triggers/requirements the LLM couldn't normalize.
  - is_complex_exception signals "hand this off to human review".
"""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------

class EffectType(str, Enum):
    """Atomic effect categories matching the ER valuation model."""
    DAMAGE = "damage"
    THWART = "thwart"              # threat removal
    HEAL = "heal"
    BLOCK = "block"                # prevent damage
    STUN = "stun"
    CONFUSE = "confuse"
    TOUGH = "tough"                # place tough status card
    DRAW = "draw"
    RESOURCE = "resource"          # resource generation
    SEARCH = "search"              # deck/discard search or look-at
    READY = "ready"                # un-exhaust a card
    COST_REDUCTION = "cost_reduction"
    STAT_BOOST = "stat_boost"      # ATK/THW/DEF/REC bonus (specify which in condition)
    HP_BOOST = "hp_boost"          # max HP increase
    HAND_SIZE_BOOST = "hand_size_boost"  # +N hand size (Asgard, Moira MacTaggert)
    ALLY_LIMIT_BOOST = "ally_limit_boost"  # increase ally limit (Utopia, Triskelion)
    MINION_SPAWN = "minion_spawn"  # negative — creates encounter minions
    SIDE_SCHEME_SPAWN = "side_scheme_spawn"
    RETALIATE = "retaliate"
    OVERKILL = "overkill"
    PIERCING = "piercing"
    STATUS_REMOVE = "status_remove"  # removes stun/confuse/tough from a character
    CANCEL = "cancel"               # cancel attack/scheme/treachery
    EXTRA_ACTIVATION = "extra_activation"  # make a basic attack/thwart/recovery
    DISCARD = "discard"             # discard cards (negative when forced on player)
    ATTACH = "attach"               # attach card to another card
    PLAY_FROM_OUTSIDE = "play_from_outside"  # play a card from discard/attached/outside hand
    REMOVE_FROM_GAME = "remove_from_game"  # remove card from the game
    RECURSION = "recursion"         # return card from discard to hand/deck
    MOVE_THREAT = "move_threat"     # move threat between schemes
    SELF_DAMAGE = "self_damage"     # damage to your own hero/identity (negative)
    SCOUT = "scout"                 # look at top N cards of a deck
    OTHER = "other"                 # catch-all for unclassifiable effects


class Target(str, Enum):
    """Who or what the effect applies to."""
    VILLAIN = "villain"
    MINION = "minion"
    EACH_ENEMY = "each_enemy"       # AOE / "each enemy"
    HERO = "hero"
    ALLY = "ally"
    SELF = "self"                   # the card itself or its controller
    SCHEME = "scheme"               # any scheme
    MAIN_SCHEME = "main_scheme"
    SIDE_SCHEME = "side_scheme"
    ENCOUNTER_CARD = "encounter_card"
    ENCOUNTER_DECK = "encounter_deck"
    PLAYER = "player"               # the player / identity
    ALL_PLAYERS = "all_players"
    DISCARD_PILE = "discard_pile"
    HAND = "hand"


class Trigger(str, Enum):
    """When the effect fires."""
    PLAY = "play"                   # when the card is played
    ACTION = "action"               # exhaust/pay-cost action
    RESPONSE = "response"           # "when/after X"
    INTERRUPT = "interrupt"         # "when X would happen"
    FORCED_RESPONSE = "forced_response"
    CONSTANT = "constant"           # always-on static ability
    ENTERS_PLAY = "enters_play"
    LEAVES_PLAY = "leaves_play"
    HERO_ACTION = "hero_action"
    ALTER_EGO_ACTION = "alter_ego_action"
    ALTER_EGO_RESPONSE = "alter_ego_response"


class CardType(str, Enum):
    """Marvel Champions card types."""
    ALLY = "ally"
    EVENT = "event"
    UPGRADE = "upgrade"
    SUPPORT = "support"
    RESOURCE = "resource"
    HERO = "hero"


class ResourceAffinity(str, Enum):
    """Resource types on the card."""
    ENERGY = "energy"
    MENTAL = "mental"
    PHYSICAL = "physical"
    WILD = "wild"


# ---------------------------------------------------------------------------
# Core models
# ---------------------------------------------------------------------------

class AtomicEffect(BaseModel):
    """A single, atomic game effect extracted from card text."""
    effect_type: EffectType
    value: int = 0
    target: Target = Target.VILLAIN
    trigger: Trigger = Trigger.PLAY
    condition: Optional[str] = None
    is_aoe: bool = False
    is_conditional: bool = False
    is_piercing: bool = False
    is_overkill: bool = False
    notes: Optional[str] = None


class CardMetadata(BaseModel):
    """Card identity and cost information."""
    name: str
    card_type: CardType
    cost: int = 0
    resources: list[ResourceAffinity] = Field(default_factory=list)
    traits: list[str] = Field(default_factory=list)
    set_code: Optional[str] = None
    code: Optional[str] = None


class CardInterlingua(BaseModel):
    """
    Structured representation of a Marvel Champions card.

    The LLM pipeline targets this schema. If parsing fails or produces
    ambiguous results, is_complex_exception is set to True and the
    raw_text is preserved for manual review.
    """
    metadata: CardMetadata
    effects: list[AtomicEffect] = Field(default_factory=list)
    is_complex_exception: bool = False
    parse_confidence: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="LLM confidence in parse quality (1.0 = perfect).",
    )
    raw_text: str = ""
    parse_tier: int = Field(
        default=1,
        description="Which LLM tier produced this parse (1=fast, 2=capable).",
    )

    model_config = {"extra": "forbid"}

"""
card_parser — LLM-driven card text → structured Interlingua pipeline.

Converts raw Marvel Champions card text into typed Pydantic models,
then scores them with a heuristic ER evaluator.

Usage:
    from mcda.pipeline.card_parser import (
        CardInterlingua,
        CardParserPipeline,
        HeuristicEvaluator,
    )

    pipeline = CardParserPipeline()
    card = pipeline.parse("Heroic Strike\nType: Event\nCost: 2\n...")
    score = HeuristicEvaluator().score(card)
"""
from mcda.pipeline.card_parser.schema import (
    EffectType,
    Target,
    Trigger,
    CardType,
    ResourceAffinity,
    AtomicEffect,
    CardMetadata,
    CardInterlingua,
)
from mcda.pipeline.card_parser.router import CardParserPipeline
from mcda.pipeline.card_parser.evaluator import HeuristicEvaluator

__all__ = [
    "EffectType",
    "Target",
    "Trigger",
    "CardType",
    "ResourceAffinity",
    "AtomicEffect",
    "CardMetadata",
    "CardInterlingua",
    "CardParserPipeline",
    "HeuristicEvaluator",
]

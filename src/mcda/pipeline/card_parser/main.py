#!/usr/bin/env python3
"""
main.py — Card parser pipeline CLI.

Usage:
    # Dry run (no LLM calls):
    python -m mcda.pipeline.card_parser.main --dry-run

    # Parse a single card from raw text:
    python -m mcda.pipeline.card_parser.main --text "Heroic Strike\n..."

    # Parse all player cards from parquet with caching:
    python -m mcda.pipeline.card_parser.main --from-parquet data/processed/raw_cards.parquet

    # Parse with limit and output:
    python -m mcda.pipeline.card_parser.main --from-parquet data/processed/raw_cards.parquet --limit 50 --output results.json

    # Show budget stats only (no parsing):
    python -m mcda.pipeline.card_parser.main --stats --cache data/processed/card_parser_cache.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Ensure UTF-8 output on Windows
if sys.stdout.encoding != "utf-8":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from mcda.pipeline.card_parser import (
    CardParserPipeline,
    HeuristicEvaluator,
)

CACHE_DEFAULT = "data/processed/card_parser_cache.json"


def _load_player_cards(parquet_path: str, limit: int | None = None) -> list[dict]:
    """Load player cards (ally/event/upgrade/support) from parquet."""
    import pandas as pd

    df = pd.read_parquet(parquet_path)
    player_types = {"ally", "event", "upgrade", "support"}
    df = df[df["type_code"].isin(player_types) & df["text"].notna() & (df["text"] != "")]
    if limit:
        df = df.head(limit)
    cards = []
    for _, row in df.iterrows():
        d = row.to_dict()
        # Convert NaN to None
        for k, v in d.items():
            if isinstance(v, float) and str(v) == "nan":
                d[k] = None
        cards.append(d)
    return cards


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Marvel Champions card parser pipeline"
    )
    parser.add_argument("--dry-run", action="store_true",
                        help="Don't call any LLM.")
    parser.add_argument("--text", type=str, default=None,
                        help="Raw card text to parse.")
    parser.add_argument("--from-parquet", type=str, default=None,
                        help="Path to raw_cards.parquet.")
    parser.add_argument("--limit", type=int, default=None,
                        help="Max cards to parse.")
    parser.add_argument("--output", type=str, default=None,
                        help="Write results JSON to this file.")
    parser.add_argument("--cache", type=str, default=CACHE_DEFAULT,
                        help=f"Cache file path (default: {CACHE_DEFAULT}).")
    parser.add_argument("--breakdown", action="store_true",
                        help="Show detailed score breakdown.")
    parser.add_argument("--stats", action="store_true",
                        help="Show budget stats from cache and exit.")

    args = parser.parse_args()

    # Stats-only mode
    if args.stats:
        cache_path = Path(args.cache)
        if cache_path.exists():
            data = json.loads(cache_path.read_text(encoding="utf-8"))
            stats = data.get("stats", {})
            cached = len(data.get("results", {}))
            print(f"Cache: {cached} cards parsed")
            print(f"  Tier 1 (free):    {stats.get('tier1_ok', 0)} first-try + "
                  f"{stats.get('tier1_retry_ok', 0)} retry")
            print(f"  Tier 2 (paid):    {stats.get('paid_requests', 0)} requests")
            print(f"  Failed:           {stats.get('failed', 0)}")
            remaining = 500 - stats.get("paid_requests", 0)
            print(f"  Paid budget left: {remaining}")
        else:
            print("No cache file found.")
        return

    pipeline = CardParserPipeline(
        dry_run=args.dry_run,
        cache_path=args.cache if not args.dry_run else None,
    )
    evaluator = HeuristicEvaluator()
    results: list[dict] = []

    if args.text:
        card = pipeline.parse(args.text)
        if args.breakdown:
            detail = evaluator.score_breakdown(card)
            detail["raw_interlingua"] = json.loads(card.model_dump_json())
            results.append(detail)
        else:
            score = evaluator.score(card)
            results.append({
                "name": card.metadata.name,
                "score": round(score, 3),
                "is_complex": card.is_complex_exception,
                "tier": card.parse_tier,
                "effects_count": len(card.effects),
            })

    elif args.from_parquet:
        cards = _load_player_cards(args.from_parquet, args.limit)
        print(f"Loaded {len(cards)} player cards from {args.from_parquet}")
        print(f"Cache: {len(pipeline._cache)} already parsed")
        print()

        parsed_cards = pipeline.parse_batch(cards)

        for parsed in parsed_cards:
            score = evaluator.score(parsed)
            results.append({
                "name": parsed.metadata.name,
                "code": parsed.raw_text[:0],  # placeholder
                "type": parsed.metadata.card_type.value,
                "cost": parsed.metadata.cost,
                "score": round(score, 3),
                "tier": parsed.parse_tier,
                "is_complex": parsed.is_complex_exception,
                "confidence": parsed.parse_confidence,
                "effects": [
                    {"type": e.effect_type.value, "value": e.value,
                     "target": e.target.value, "trigger": e.trigger.value,
                     "condition": e.condition}
                    for e in parsed.effects
                ],
            })

        print()
        stats = pipeline.stats
        print(f"=== BUDGET SUMMARY ===")
        print(f"  Tier 1 (free):    {stats['tier1_ok']} first-try + "
              f"{stats['tier1_retry_ok']} retry = "
              f"{stats['tier1_ok'] + stats['tier1_retry_ok']} free requests")
        print(f"  Tier 2 (paid):    {stats['paid_requests']} paid requests")
        print(f"  Failed:           {stats['failed']}")
        print(f"  Paid budget left: {500 - stats['paid_requests']}")

    else:
        parser.print_help()
        return

    # Output
    output_json = json.dumps(results, indent=2, ensure_ascii=False)
    if args.output:
        Path(args.output).write_text(output_json, encoding="utf-8")
        print(f"Wrote {len(results)} results to {args.output}")
    elif not args.from_parquet:
        print(output_json)


if __name__ == "__main__":
    main()

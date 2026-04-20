"""
output.py - Evaluation runner and result export.

Runs the full evaluation pipeline:
1. Load all hero cards from raw_cards.parquet
2. Build 56 villain profiles + average profile
3. Evaluate ~1,500 hero cards x 57 villain contexts
4. Export: JSON with per-villain + average + variance + rankings
"""
import json
import math
from dataclasses import asdict
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd

from mcda.analytics.core.villain_context import (
    VillainContextEngine,
    VillainProfile,
    ContextualValues,
    compute_contextual_values,
)
from mcda.analytics.balance.text_parser import CardTextParser
from mcda.analytics.balance.effect_valuer import EffectValuer
from mcda.analytics.balance.card_evaluator import CardEvaluator
from mcda.analytics.mathematical.er_model import CardEvaluation


# Card types we evaluate (hero deck cards)
HERO_CARD_TYPES = {"ally", "event", "upgrade", "support"}


class EvaluationRunner:
    """
    Run full evaluation pipeline across all cards and all villain contexts.

    Usage:
        runner = EvaluationRunner(data_dir="path/to/data/processed")
        results = runner.run_full_evaluation(mode="standard")
        runner.export_results(results, output_dir="path/to/data/processed")
    """

    def __init__(self, data_dir: str):
        self.data_dir = Path(data_dir)
        self.context_engine = VillainContextEngine(str(data_dir))
        self.parser = CardTextParser()
        self._hero_cards: Optional[List[dict]] = None

    def _load_hero_cards(self) -> List[dict]:
        """Load hero cards from raw_cards.parquet, filtering to player deck types."""
        if self._hero_cards is not None:
            return self._hero_cards

        parquet_path = self.data_dir / "raw_cards.parquet"
        if not parquet_path.exists():
            raise FileNotFoundError(f"Card data not found: {parquet_path}")

        df = pd.read_parquet(parquet_path)

        # Filter to hero-deck cards only
        hero_mask = df["type_code"].isin(HERO_CARD_TYPES)
        # Exclude face B cards
        hero_mask &= ~df["code"].str.endswith("b", na=False)
        hero_df = df[hero_mask].copy()

        # Convert to list of dicts for evaluation
        cards = hero_df.to_dict("records")
        self._hero_cards = cards
        return cards

    def run_full_evaluation(self, mode: str = "standard") -> Dict:
        """
        Evaluate all hero cards against all villain profiles.

        Returns dict with:
          - metadata
          - average_villain: card scores using average villain profile
          - per_villain: card scores per villain
          - villain_variance: best/worst villain for each card
          - rankings: sorted by efficiency, overall and by type
        """
        print("Loading data...")
        cards = self._load_hero_cards()
        profiles = self.context_engine.build_all_profiles()
        avg_profile = self.context_engine.get_average_profile()
        all_contexts = self.context_engine.get_all_contextual_values(mode)

        print(f"Evaluating {len(cards)} cards across {len(profiles)} villain profiles...")

        # Phase 1: Evaluate with average villain profile
        print("  Phase 1: Average villain evaluation...")
        avg_ctx = all_contexts["average"]
        avg_results = self._evaluate_all_cards(cards, avg_ctx)

        # Phase 2: Evaluate with each villain profile
        print("  Phase 2: Per-villain evaluation...")
        per_villain = {}
        villain_count = len(profiles)
        for i, (slug, profile) in enumerate(profiles.items()):
            if (i + 1) % 10 == 0:
                print(f"    Processing villain {i+1}/{villain_count}...")
            ctx = all_contexts[slug]
            per_villain[slug] = self._evaluate_all_cards(cards, ctx)

        # Phase 3: Compute variance
        print("  Phase 3: Computing variance...")
        variance = self._compute_variance(cards, per_villain, profiles)

        # Phase 4: Rankings
        print("  Phase 4: Building rankings...")
        rankings = self._build_rankings(avg_results)

        results = {
            "metadata": {
                "mode": mode,
                "total_cards": len(cards),
                "total_villains": len(profiles),
                "card_types": list(HERO_CARD_TYPES),
                "avg_villain_atk": round(avg_profile.dmg_standard, 3),
                "avg_villain_sch": round(avg_profile.sch_standard, 3),
                "avg_block_value": round(avg_ctx.block, 3),
            },
            "average_villain": avg_results,
            "per_villain": per_villain,
            "villain_variance": variance,
            "rankings": rankings,
        }

        print("Evaluation complete.")
        return results

    def _evaluate_all_cards(self, cards: List[dict],
                            ctx: ContextualValues) -> Dict:
        """Evaluate all cards with a given villain context."""
        valuer = EffectValuer(ctx)
        evaluator = CardEvaluator(valuer, self.parser)

        results = {}
        for card in cards:
            ev = evaluator.evaluate_card(card)
            results[ev.code] = _evaluation_to_dict(ev)

        return results

    def _compute_variance(self, cards: List[dict],
                          per_villain: Dict[str, Dict],
                          profiles: Dict[str, VillainProfile]) -> Dict:
        """For each card, compute variance across villain matchups."""
        variance = {}

        for card in cards:
            code = card.get("code", "")
            name = card.get("name", "")

            efficiencies = {}
            for slug, villain_results in per_villain.items():
                if code in villain_results:
                    efficiencies[slug] = villain_results[code]["er_efficiency"]

            if not efficiencies:
                continue

            # Filter out NaN/inf values
            efficiencies = {s: v for s, v in efficiencies.items()
                           if v is not None and not math.isnan(v) and not math.isinf(v)}
            if len(efficiencies) < 2:
                continue

            best_slug = max(efficiencies, key=efficiencies.get)
            worst_slug = min(efficiencies, key=efficiencies.get)
            values = list(efficiencies.values())
            mean = sum(values) / len(values)
            std = math.sqrt(sum((v - mean) ** 2 for v in values) / (len(values) - 1))

            variance[code] = {
                "name": name,
                "best_villain": profiles[best_slug].name if best_slug in profiles else best_slug,
                "best_efficiency": round(efficiencies[best_slug], 3),
                "worst_villain": profiles[worst_slug].name if worst_slug in profiles else worst_slug,
                "worst_efficiency": round(efficiencies[worst_slug], 3),
                "std": round(std, 3),
                "range": round(efficiencies[best_slug] - efficiencies[worst_slug], 3),
            }

        return variance

    def _build_rankings(self, avg_results: Dict) -> Dict:
        """Build sorted rankings from average villain results."""
        all_cards = []
        by_type: Dict[str, list] = {}

        for code, data in avg_results.items():
            entry = {
                "code": code,
                "name": data["name"],
                "type": data["card_type"],
                "cost": data["cost"],
                "raw_score": round(data["raw_score"], 3),
                "efficiency": round(data["er_efficiency"], 3),
            }
            all_cards.append(entry)
            by_type.setdefault(data["card_type"], []).append(entry)

        # Sort by efficiency descending
        all_cards.sort(key=lambda x: x["efficiency"], reverse=True)
        for card_type in by_type:
            by_type[card_type].sort(key=lambda x: x["efficiency"], reverse=True)

        return {
            "all": all_cards,
            "by_type": by_type,
        }

    def export_results(self, results: Dict, output_dir: str) -> None:
        """Export results to JSON and CSV."""
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        # Full JSON output
        json_path = output_path / "er_evaluation_results.json"
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        print(f"Exported full results to {json_path}")

        # Flat CSV for spreadsheet analysis
        csv_rows = []
        meta = results.get("metadata", {})
        for code, data in results.get("average_villain", {}).items():
            row = {
                "code": code,
                "name": data["name"],
                "card_type": data["card_type"],
                "cost": data["cost"],
                "faction": data["faction"],
                "avg_raw_score": round(data["raw_score"], 3),
                "avg_efficiency": round(data["er_efficiency"], 3),
            }
            # Add breakdown
            for effect, val in data.get("effect_breakdown", {}).items():
                row[f"avg_{effect}"] = round(val, 3)

            # Add variance data
            variance = results.get("villain_variance", {}).get(code, {})
            row["best_villain"] = variance.get("best_villain", "")
            row["worst_villain"] = variance.get("worst_villain", "")
            row["variance_range"] = variance.get("range", 0)

            csv_rows.append(row)

        csv_path = output_path / "er_evaluation_flat.csv"
        df = pd.DataFrame(csv_rows)
        df.to_csv(csv_path, index=False)
        print(f"Exported flat CSV to {csv_path}")

        # Per-villain summary CSV
        villain_rows = []
        for slug, villain_data in results.get("per_villain", {}).items():
            for code, data in villain_data.items():
                villain_rows.append({
                    "villain": slug,
                    "card_code": code,
                    "card_name": data["name"],
                    "card_type": data["card_type"],
                    "raw_score": round(data["raw_score"], 3),
                    "efficiency": round(data["er_efficiency"], 3),
                })

        villain_csv_path = output_path / "er_per_villain.csv"
        if villain_rows:
            df_v = pd.DataFrame(villain_rows)
            df_v.to_csv(villain_csv_path, index=False)
            print(f"Exported per-villain CSV to {villain_csv_path}")


def _evaluation_to_dict(ev: CardEvaluation) -> Dict:
    """Convert CardEvaluation to serializable dict."""
    return {
        "name": ev.name,
        "card_type": ev.card_type,
        "cost": ev.cost,
        "faction": ev.faction,
        "base_stat_value": round(ev.base_stat_value, 3),
        "effect_value": round(ev.effect_value, 3),
        "block_value": round(ev.block_value, 3),
        "cost_penalty": round(ev.cost_penalty, 3),
        "tempo_tax": round(ev.tempo_tax, 3),
        "raw_score": round(ev.raw_score, 3),
        "er_efficiency": round(ev.er_efficiency, 3),
        "effect_breakdown": {k: round(v, 3) for k, v in ev.effect_breakdown.items()},
    }

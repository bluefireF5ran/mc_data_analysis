"""
Parser & Evaluator Diagnostic Script
=====================================
Runs the full evaluation pipeline on all player cards and generates a focused
report of suspicious cards — no LLM needed.

Three detectors:
  1. ZERO-EFFECT: Cards where parser found no effects (likely parse failure)
  2. SCORE OUTLIER: Cards with extreme er_efficiency (parser missed or double-counted)
  3. UNPARSED TEXT: Card text that no parser pattern matched (missed mechanics)

Usage:
    python -m scripts.diagnose_parser

Outputs:
    data/processed/parser_diagnostics.json  — machine-readable full report
    (console)                               — summary with top issues
"""

import json
import re
import sys
from collections import Counter, defaultdict
from dataclasses import asdict, fields
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd

from mcda.analytics.core.universal_context import build_universal_context
from mcda.analytics.core.mechanic_values import TIER_THRESHOLDS
from mcda.analytics.balance.text_parser import CardTextParser, ParsedEffects
from mcda.analytics.balance.effect_valuer import EffectValuer
from mcda.analytics.balance.card_evaluator import CardEvaluator
from mcda.analytics.mathematical.er_model import CardEvaluation
from mcda.services.scoring.card_tiering_engine import (
    load_player_cards, row_to_card_dict, evaluate_all, evaluation_to_dict,
    PLAYER_TYPES, PLAYER_FACTIONS,
)


# ── Thresholds ──────────────────────────────────────────────────────────
OUTLIER_LOW = -2.0       # er_efficiency below this → suspicious undercount
OUTLIER_HIGH = 8.0       # er_efficiency above this → suspicious overcount
ZERO_EFFECT_TYPES = {"event", "upgrade", "support"}  # Types that MUST have text effects


def get_default_parsed_effects():
    """Return dict of default ParsedEffects field values for residual detection."""
    defaults = {}
    for f in fields(ParsedEffects):
        if f.default is not f.default_factory:
            defaults[f.name] = f.default if f.default is not f.MISSING else None
        else:
            defaults[f.name] = f.default_factory()
    return defaults


def detect_unparsed_mechanics(raw_text: str, parsed: ParsedEffects) -> list:
    """
    Scan card text for mechanically significant patterns that the parser likely missed.
    
    Returns a list of (keyword, matched_snippet) tuples for each unhandled mechanic found.
    This is much more targeted than "residual text" — only flags things that should produce ER.
    """
    if not raw_text:
        return []
    
    text = raw_text.lower()
    text = re.sub(r"<[^>]+>", " ", text)  # strip HTML
    
    findings = []
    
    # ── Mechanics that should produce ER but might be missed ────────────
    mechanic_patterns = [
        # Resource generation (supports/upgrades that generate resources)
        ("resource_gen", r"(?:resource|exhaust).*?→.*?generate\s+(?:a\s+)?\[(?:physical|mental|energy|wild)\]\s*resource"),
        # Hit point boosts
        ("hp_boost", r"(?:gets?|you get)\s+\+\d+\s+hit\s+point"),
        # Hand size changes
        ("hand_size", r"(?:gets?|you get|maximum)\s+[+-]?\d+\s+(?:maximum\s+)?hand\s+size"),
        # Retaliate  
        ("retaliate", r"(?:gains?|gets?)\s+retaliate\s+\d+"),
        # Encounter card cancellation / boost cancellation
        ("boost_cancel", r"cancel\s+(?:the\s+)?(?:boost|treachery|effects?\s+of\s+that\s+boost)"),
        # Discard from play (destroy enemy upgrades/supports)
        ("discard_attachment", r"discard\s+(?:an?\s+)?(?:upgrade|attachment|support)\s+from\s+(?:a\s+)?(?:villain|enemy|minion)"),
        # Change form effects
        ("form_change", r"change\s+(?:to\s+)?(?:hero|alter[- ]ego)\s+form"),
        # Threat placement prevention
        ("threat_prevent", r"(?:prevent|cancel).*?threat.*?(?:placed|being placed)"),
        # Consequential damage prevention/reduction
        ("conseq_prevent", r"(?:do(?:es)?\s+not\s+take|prevent(?:s?\s+all)?|no)\s+consequential\s+damage"),
        # Additional activations (extra basic powers)
        # "use a basic power" is a trigger condition (e.g., Synch), not an extra activation grant
        ("extra_activation", r"(?:make|perform)\s+(?:a\s+)?(?:basic|additional)\s+(?:attack|thwart|power|recovery)"),
        # Trigger-based repeatable effects
        ("repeatable_trigger", r"(?:each\s+time|whenever|each)\s+(?:you|a|an|the)\s+(?:\w+\s+){0,3}(?:deal|remove|attack|thwart|defeat|play)"),
        # Minion control (take control of enemy minion)
        ("minion_control", r"take\s+control\s+of\s+(?:a\s+|attached\s+)?(?:minion|enemy)"),
        # Protection from attacks (attack redirection) — tight pattern: only real redirects
        # Excludes: "(N damage instead if...", "resources instead", "return to hand instead"
        ("redirect_attack", r"(?:would\s+attack.*?\binstead\b|attacks?\s+\S.*?\binstead\b|place.*?damage.*?\binstead\b|takes?\s+(?:that|the)\s+damage.*?\binstead\b|uses?\s+their\s+thw\s+instead|(?:is|are)\s+redirected)"),
        # Shuffle encounter card back  
        ("encounter_shuffle", r"shuffle.*?(?:encounter|boost).*?(?:back|into)"),
        # Permanent stat boosts (not just +X ATK in text but ongoing effects)
        ("ongoing_stat", r"(?:while|as\s+long\s+as).*?(?:gets?|gains?)\s+\+\d+\s+(?:atk|thw|def|rec)"),
        # Counter-based effects (uses counters → effect)
        ("counter_effect", r"remove\s+\d+\s+\w+\s+counter.*?(?:→|from\s+it)"),
        # Move damage/threat between things (but not "remove X threat from a scheme" which is normal threat removal)
        ("move_damage", r"move\s+(?:\d+\s+)?damage\s+(?:from|to)\s+(?:your\s+)?(?:hero|ally|character|identity)"),
        ("move_threat", r"move\s+(?:\d+\s+)?threat\s+from\s+(?:a\s+|the\s+)?(?:main\s+)?scheme\s+to"),
        # Place progress/acceleration tokens
        ("acceleration", r"(?:place|put)\s+(?:\d+\s+)?acceleration\s+token"),
        # Piercing (on the hero attack itself via upgrades)
        ("piercing_grant", r"(?:gains?|gets?)\s+piercing"),
        # Overkill grant
        ("overkill_grant", r"(?:gains?|gets?)\s+overkill"),
        # Ranged grant
        ("ranged_grant", r"(?:gains?|gets?)\s+ranged"),
        # Free trigger that gives a choice (often parser only catches one branch)
        ("choice_effect", r"choose\s+(?:one|a\s+player).*?(?:remove|deal|draw|heal|stun|confuse|ready)"),
    ]
    
    for name, pattern in mechanic_patterns:
        m = re.search(pattern, text)
        if m:
            # Check if the parser already captured this
            already_handled = False
            if name == "resource_gen" and hasattr(parsed, 'resource_gen_amount') and parsed.resource_gen_amount > 0:
                already_handled = True
            elif name == "hp_boost" and hasattr(parsed, 'hp_boost') and parsed.hp_boost > 0:
                already_handled = True
            elif name == "hand_size" and parsed.hand_size_increase != 0:
                already_handled = True
            elif name == "retaliate" and parsed.temp_retaliate > 0:
                already_handled = True
            elif name in ("boost_cancel",) and parsed.cancel_boost:
                already_handled = True
            elif name == "form_change" and parsed.form_flip:
                already_handled = True
            elif name == "conseq_prevent" and parsed.prevent_consequential_damage:
                already_handled = True
            elif name == "minion_control" and getattr(parsed, "minion_control", False):
                already_handled = True
            elif name == "move_threat" and (
                getattr(parsed, "move_threat_amount", 0) > 0
                or getattr(parsed, "threat_spread", False)
                or parsed.threat_amounts
            ):
                already_handled = True
            elif name == "move_damage" and getattr(parsed, "move_damage_hero_to_enemy", False):
                already_handled = True
            elif name == "redirect_attack" and (parsed.redirect_attack or parsed.def_equals_atk or parsed.has_effects):
                already_handled = True
            elif name == "piercing_grant" and (parsed.damage_is_piercing or "piercing" in getattr(parsed, "keyword_grants", [])):
                already_handled = True
            elif name == "overkill_grant" and (parsed.damage_is_overkill or "overkill" in getattr(parsed, "keyword_grants", [])):
                already_handled = True
            elif name == "ranged_grant" and (parsed.damage_has_ranged or "ranged" in getattr(parsed, "keyword_grants", [])):
                already_handled = True
            elif name == "extra_activation" and getattr(parsed, "extra_activation_type", ""):
                already_handled = True
            elif name == "counter_effect" and getattr(parsed, 'uses_count', 0) > 0:
                already_handled = True
            elif name == "counter_effect" and parsed.has_effects:
                # Counter removal is often the cost/activation mechanism;
                # if the card already has scored effects, don't flag as missed
                already_handled = True
            elif name == "ongoing_stat" and (
                parsed.hero_atk_boost > 0 or parsed.hero_thw_boost > 0 or parsed.hero_def_boost > 0
            ):
                already_handled = True
            elif name == "choice_effect" and parsed.has_effects:
                # If the card already has parsed effects (damage, threat, draw, etc.),
                # the choice wrapper has been handled sufficiently
                already_handled = True
            
            if not already_handled:
                snippet = m.group(0)[:80]
                findings.append((name, snippet))
    
    return findings


def run_diagnostics():
    print("=" * 70)
    print("Parser & Evaluator Diagnostics")
    print("=" * 70)

    # ── Load and evaluate ──────────────────────────────────────────────
    data_dir = ROOT / "data" / "processed"
    df = load_player_cards(data_dir)
    print(f"Loaded {len(df)} player cards")

    ctx = build_universal_context()
    parser = CardTextParser()
    valuer = EffectValuer(ctx)
    evaluator = CardEvaluator(valuer, parser)

    results = evaluate_all(evaluator, df)
    print(f"Evaluated {len(results)} cards")

    # ── Build diagnostics ──────────────────────────────────────────────
    zero_effect_cards = []
    outlier_cards = []
    unparsed_cards = []
    all_cards = []
    effect_counter = Counter()
    type_scores = defaultdict(list)

    for ev, is_campaign, is_hero, is_pvp in results:
        card_dict = evaluation_to_dict(ev, is_campaign, is_hero, is_pvp)
        text = ""
        # Find original text from dataframe
        match = df[df["code"] == ev.code]
        if not match.empty:
            text = str(match.iloc[0].get("text", "") or "")

        parsed = parser.parse(text)
        breakdown = ev.effect_breakdown or {}
        
        entry = {
            "name": ev.name,
            "code": ev.code,
            "type": ev.card_type,
            "faction": ev.faction,
            "cost": ev.cost,
            "er_efficiency": round(ev.er_efficiency, 3),
            "tier": card_dict["tier"],
            "text_preview": text[:200] if text else "",
        }

        # Count which effects fired
        for k, v in breakdown.items():
            if v != 0:
                effect_counter[k] += 1

        type_scores[ev.card_type].append(ev.er_efficiency)

        # ── Detector 1: Zero effects ─────────────────────────────────
        non_zero_effects = {k: v for k, v in breakdown.items() if abs(v) > 0.001}
        has_base_stats = ev.base_stat_value > 0.001
        
        if not non_zero_effects and not has_base_stats and ev.card_type in ZERO_EFFECT_TYPES:
            entry["breakdown"] = breakdown
            entry["issue"] = "ZERO_EFFECT"
            zero_effect_cards.append(entry)

        # ── Detector 2: Score outliers ────────────────────────────────
        if ev.er_efficiency < OUTLIER_LOW or ev.er_efficiency > OUTLIER_HIGH:
            # Prefer lifetime/usage-scaled breakdown when present.
            # This keeps reported components aligned with effect_value_raw.
            outlier_breakdown = ev.scaled_breakdown if ev.scaled_breakdown else breakdown
            entry["breakdown"] = {k: round(v, 3) for k, v in outlier_breakdown.items()}
            if ev.scaled_breakdown:
                entry["breakdown_raw"] = {k: round(v, 3) for k, v in breakdown.items()}
            entry["base_stat_value"] = round(ev.base_stat_value, 3)
            entry["effect_value_raw"] = round(ev.effect_value_raw, 3)
            entry["cost_penalty"] = round(ev.cost_penalty, 3)
            entry["issue"] = "OUTLIER_HIGH" if ev.er_efficiency > OUTLIER_HIGH else "OUTLIER_LOW"
            outlier_cards.append(entry)

        # ── Detector 3: Unparsed mechanics ─────────────────────────────
        findings = detect_unparsed_mechanics(text, parsed)
        if findings and ev.er_efficiency > 1.0:
            # High-efficiency cards often trip niche text patterns while already
            # being sufficiently valued by other parsed effects.
            keep_high_score_mechanics = {
                "minion_control", "redirect_attack", "conseq_prevent", "discard_attachment"
            }
            findings = [f for f in findings if f[0] in keep_high_score_mechanics]
        if findings:
            entry["missed_mechanics"] = findings
            entry["issue"] = "MISSED_MECHANIC"
            unparsed_cards.append(entry)

        all_cards.append(entry)

    # ── Sort by severity ──────────────────────────────────────────────
    outlier_cards.sort(key=lambda c: abs(c["er_efficiency"]), reverse=True)
    unparsed_cards.sort(key=lambda c: len(c.get("missed_mechanics", [])), reverse=True)

    # ── Console report ────────────────────────────────────────────────
    print(f"\n{'='*70}")
    print("DETECTOR 1: Zero-Effect Cards (parser found nothing)")
    print(f"{'='*70}")
    print(f"Found: {len(zero_effect_cards)} cards")
    for c in zero_effect_cards[:30]:
        print(f"  [{c['type']:8s}] {c['name']:40s} (cost={c['cost']}, score={c['er_efficiency']:.2f})")
        if c.get("text_preview"):
            preview = c["text_preview"][:100].replace("\n", " ")
            preview = preview.encode("ascii", errors="replace").decode("ascii")
            print(f"           text: {preview}")

    print(f"\n{'='*70}")
    print("DETECTOR 2: Score Outliers")
    print(f"{'='*70}")
    print(f"Found: {len(outlier_cards)} cards (score < {OUTLIER_LOW} or > {OUTLIER_HIGH})")
    for c in outlier_cards[:30]:
        print(f"  [{c['type']:8s}] {c['name']:40s} score={c['er_efficiency']:+.3f} (cost={c['cost']})")
        if c.get("breakdown"):
            top = sorted(c["breakdown"].items(), key=lambda x: abs(x[1]), reverse=True)[:5]
            parts = [f"{k}={v:+.2f}" for k, v in top if abs(v) > 0.01]
            if parts:
                print(f"           breakdown: {', '.join(parts)}")

    print(f"\n{'='*70}")
    print("DETECTOR 3: Missed Mechanics (unhandled patterns in card text)")
    print(f"{'='*70}")
    print(f"Found: {len(unparsed_cards)} cards with potentially missed mechanics")
    mechanic_counter = Counter()
    for c in unparsed_cards:
        for mech, snippet in c.get("missed_mechanics", []):
            mechanic_counter[mech] += 1
    print(f"\nMissed mechanic frequency:")
    for mech, count in mechanic_counter.most_common():
        print(f"  {mech:25s}: {count:4d} cards")
    print(f"\nTop examples:")
    for c in unparsed_cards[:40]:
        mechs = c.get("missed_mechanics", [])
        tags = ", ".join(f"{m}" for m, _ in mechs)
        print(f"  [{c['type']:8s}] {c['name']:40s} score={c['er_efficiency']:+.3f}  missed: {tags}")
        for mech, snippet in mechs[:2]:
            safe_snippet = snippet.encode("ascii", errors="replace").decode("ascii")
            print(f"           -> {safe_snippet}")

    # ── Summary stats ─────────────────────────────────────────────────
    print(f"\n{'='*70}")
    print("SUMMARY")
    print(f"{'='*70}")
    print(f"Total cards evaluated:    {len(all_cards)}")
    print(f"Zero-effect cards:        {len(zero_effect_cards)}")
    print(f"Score outliers:           {len(outlier_cards)}")
    print(f"Unparsed text cards:      {len(unparsed_cards)}")
    
    unique_flagged = set()
    for lst in [zero_effect_cards, outlier_cards, unparsed_cards]:
        for c in lst:
            unique_flagged.add(c["code"])
    print(f"Unique flagged cards:     {len(unique_flagged)}")
    print(f"Clean cards:              {len(all_cards) - len(unique_flagged)}")
    print(f"Flag rate:                {len(unique_flagged)/len(all_cards)*100:.1f}%")

    print(f"\nEffect pattern usage (top 20):")
    for effect, count in effect_counter.most_common(20):
        print(f"  {effect:35s}: {count:4d} cards")

    unused = [effect for effect, count in effect_counter.items() if count == 0]
    if unused:
        print(f"\nNEVER-FIRED patterns: {unused}")

    print(f"\nScore distribution by type:")
    import statistics
    for ctype, scores in sorted(type_scores.items()):
        if scores:
            print(f"  {ctype:20s}: n={len(scores):4d}  "
                  f"mean={statistics.mean(scores):+.3f}  "
                  f"median={statistics.median(scores):+.3f}  "
                  f"min={min(scores):+.3f}  max={max(scores):+.3f}")

    # ── Save full report ──────────────────────────────────────────────
    report = {
        "total_cards": len(all_cards),
        "zero_effect_cards": zero_effect_cards,
        "outlier_cards": outlier_cards,
        "missed_mechanic_cards": unparsed_cards[:200],  # Cap for file size
        "missed_mechanic_frequency": dict(mechanic_counter.most_common()),
        "effect_pattern_usage": dict(effect_counter.most_common()),
        "score_by_type": {
            t: {"n": len(s), "mean": round(statistics.mean(s), 3),
                "median": round(statistics.median(s), 3),
                "min": round(min(s), 3), "max": round(max(s), 3)}
            for t, s in type_scores.items() if s
        },
        "unique_flagged_count": len(unique_flagged),
        "flag_rate": round(len(unique_flagged) / len(all_cards) * 100, 1),
    }
    
    out_path = ROOT / "data" / "processed" / "parser_diagnostics.json"
    out_path.write_text(json.dumps(report, indent=2, default=str))
    print(f"\nFull report -> {out_path}")


if __name__ == "__main__":
    run_diagnostics()

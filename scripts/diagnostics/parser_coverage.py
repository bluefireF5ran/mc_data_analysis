"""
parser_coverage.py - Measure what fraction of card text the parser handles.

Usage:
    python -m scripts.diagnostics.parser_coverage

Output:
  - % of cards with zero parsed effects (complete parser misses)
  - % of cards using structural_utility fallback only
  - Per card-type breakdown
  - Sample unhandled cards for inspection
"""
import collections
import sys
from pathlib import Path

# Ensure project root and src/ are on sys.path for mcda imports
_project_root = str(Path(__file__).resolve().parents[2])
_src_dir = str(Path(__file__).resolve().parents[2] / "src")
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

import pandas as pd

from mcda.analytics.balance.text_parser import CardTextParser

ROOT_DATA = Path(_project_root) / "data" / "processed" / "raw_cards.parquet"


def has_any_effect(parsed) -> bool:
    """Return True if the parser found at least one meaningful effect."""
    return any([
        parsed.damage_amounts,
        parsed.threat_amounts,
        parsed.heal_amounts,
        parsed.draw_count > 0,
        parsed.stun_count > 0,
        parsed.confuse_count > 0,
        parsed.tough_count > 0,
        parsed.prevent_count > 0,
        parsed.search_type,
        parsed.ready_target,
        parsed.recursion_type,
        parsed.cost_reduction > 0,
        parsed.free_ally_from_discard,
        parsed.cancel_treachery,
        parsed.cancel_attack,
        parsed.defeat_minion > 0,
        parsed.remove_attachment > 0,
        parsed.resource_gen_amount > 0,
        parsed.hp_boost > 0,
        parsed.extra_activation_type,
        parsed.keyword_grants,
        parsed.hero_atk_boost > 0,
        parsed.hero_thw_boost > 0,
        parsed.hero_def_boost > 0,
        parsed.prevent_consequential_damage,
        parsed.redirect_attack,
        parsed.minion_control,
        parsed.damage_immunity_defending,
        parsed.discard_protection,
        parsed.damage_soak_hp > 0,
        parsed.ally_tuck_play,
        parsed.damage_reduction_by_def,
        parsed.hero_thw_boost_equals_atk,
        parsed.def_equals_atk,
        parsed.hand_redraw,
        parsed.team_immunity,
        parsed.hand_size_increase > 0,
        parsed.temp_retaliate > 0,
        parsed.play_ally_from_discard,
        parsed.damage_cap > 0,
        parsed.counters_placed > 0,
        parsed.free_ally_replay,
        parsed.technique_resolve,
        parsed.encounter_tuck,
        parsed.ignore_cost_play,
        parsed.damage_equals_sustained,
        parsed.encounter_cancel,
        parsed.scheme_cancel,
        parsed.move_threat_amount > 0,
        parsed.threat_spread,
        parsed.move_damage_hero_to_enemy,
        parsed.hero_rec_boost > 0,
        parsed.ally_limit_increase > 0,
        parsed.minion_lockdown,
        parsed.threat_threshold_increase > 0,
        parsed.death_prevention,
        parsed.enemy_stat_debuff > 0,
        parsed.scout_cards_seen > 0,
        parsed.scout_encounter_continuous,
        parsed.damage_from_combined_atk,
        parsed.add_from_discard_to_hand > 0,
        parsed.leader_counter_amount > 0,
        parsed.leader_boost_card,
        parsed.leader_threat_move > 0,
        parsed.leader_form_flip,
        parsed.leader_minion_move,
        parsed.prevent_encounter_card_count > 0,
        parsed.threat_to_damage_conversion,
        parsed.prevent_threat > 0,
        parsed.all_purpose_counter,
        parsed.deck_top_recovery,
        parsed.acceleration_resource > 0,
        parsed.hand_size_exempt,
        parsed.progress_counter > 0,
        parsed.form_flip,
        parsed.minion_spawn_type,
        parsed.side_scheme_spawn,
        parsed.event_damage_boost > 0,
        parsed.event_threat_boost > 0,
        parsed.ally_atk_boost > 0,
        parsed.ally_thw_boost > 0,
        parsed.basic_power_boost > 0,
        parsed.exhaust_resource_count > 0,
        parsed.charge_counter_amount > 0,
        parsed.shuffle_into_deck > 0,
        parsed.attack_to_scheme_redirect,
        parsed.stat_swap,
        parsed.treachery_reveal,
        parsed.encounter_mill,
        parsed.shuffle_into_encounter_deck,
        parsed.remove_from_game_when_revealed,
        parsed.cannot_be_canceled,
    ])


def main():
    df = pd.read_parquet(ROOT_DATA)
    # Focus on player cards that should have effects
    player_types = {"event", "upgrade", "support", "ally", "player_side_scheme", "resource"}
    df_player = df[df["type_code"].isin(player_types) & df["text"].notna()].copy()

    parser = CardTextParser()
    results = []
    for _, row in df_player.iterrows():
        text = str(row.get("text", "") or "")
        if not text.strip():
            continue
        parsed = parser.parse(text)
        results.append({
            "code": row["code"],
            "name": row["name"],
            "type": row["type_code"],
            "has_effect": has_any_effect(parsed),
            "text_length": len(text),
            "text": text[:200],
        })

    total = len(results)
    no_effect = sum(1 for r in results if not r["has_effect"])
    print(f"Cards analyzed: {total}")
    print(f"Zero parsed effects: {no_effect} ({no_effect/total*100:.1f}%)")
    print(f"With parsed effects:  {total - no_effect} ({(total - no_effect)/total*100:.1f}%)")
    print()

    # Per-type breakdown
    by_type = collections.defaultdict(lambda: {"total": 0, "no_effect": 0})
    for r in results:
        by_type[r["type"]]["total"] += 1
        if not r["has_effect"]:
            by_type[r["type"]]["no_effect"] += 1

    print("Per-type coverage:")
    for t, v in sorted(by_type.items()):
        pct = v["no_effect"] / v["total"] * 100 if v["total"] > 0 else 0
        print(f"  {t:25s}: {v['no_effect']:3d}/{v['total']:3d} zero-effect ({pct:.0f}% miss)")

    # Show sample zero-effect cards
    print("\nSample unhandled cards:")
    for r in [x for x in results if not x["has_effect"]][:15]:
        print(f"  [{r['type']:20s}] {r['name']:30s}: {r['text'][:100]}")

    return 0


if __name__ == "__main__":
    sys.exit(main())

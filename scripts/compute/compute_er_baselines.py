"""
compute_er_baselines.py
=======================
Pipeline script — computes ER per unit for each primary effect type across all
player event cards, then writes `data/processed/er_baselines.json`.

Methodology (matches existing ER_BASELINES comments):
    For each event with a fixed primary-effect amount:
        ER = printed_cost + 1      (the card itself is 1 resource)
    Weighted mean = sum(ER) / sum(primary_effect_amount)
    This is the market rate across all fixed-amount events of that type.

Effect types:
    damage   — "deal N damage"
    threat   — "remove N threat"
    heal     — "heal N damage" / "heal N"
    prevent  — "prevent N damage" / "prevent the next N"
    block_er — defined equal to damage_er (symmetric: stopping 1 dmg = dealing 1 dmg)
    draw_er  — 1.0 by definition (a card = 1 resource)

Run with:
    python -m scripts.compute_er_baselines
from the project root.

Output: data/processed/er_baselines.json
"""

import json
import re
import sys
from pathlib import Path

import pandas as pd

# ─── Paths ───────────────────────────────────────────────────────────────────
ROOT = Path(__file__).resolve().parents[2]
DATA_PATH = ROOT / "data" / "processed" / "raw_cards.parquet"
OUTPUT_PATH = ROOT / "data" / "processed" / "er_baselines.json"

sys.stdout.reconfigure(encoding="utf-8")


# ─── Extraction helpers ───────────────────────────────────────────────────────

def _load_events() -> pd.DataFrame:
    """Load parquet, filter to player events, deduplicate by name."""
    df = pd.read_parquet(DATA_PATH)
    events = df[df["type_code"] == "event"].copy()
    events = events.drop_duplicates(subset="name", keep="first")
    events["cost"] = events["cost"].fillna(0).astype(int)
    events["text"] = events["text"].fillna("").astype(str)
    events["er"] = events["cost"] + 1
    return events


def _is_variable(text: str) -> bool:
    """Return True if the relevant effect amount is variable (X-based, stat-based, etc.)."""
    text_l = text.lower()
    if re.search(r"deal\s+x\s+damage|remove\s+x\s+threat|heal\s+x|prevent\s+x", text_l):
        return True
    if re.search(
        r"equal\s+to\s+(?:your\s+)?(?:hero['\u2019]?s?\s+)?(?:atk|thw|def|rec|hp|hit\s+point)",
        text_l,
    ):
        return True
    if re.search(r"where\s+x\s+(?:is|equals?)", text_l):
        return True
    # "prevent/deal/remove N ... for each" — amount depends on a board count
    if re.search(r"(?:prevent|deal|remove)\s+\d+.*\bfor\s+each\b", text_l):
        return True
    return False


def _is_choice(text: str) -> bool:
    return bool(re.search(r"choose[:\s]|choose\s+one|either\b", text.lower()))


def _max_or_sum(amounts: list[int], is_choice: bool) -> int:
    """For choice cards take the max option; otherwise sum all instances."""
    if not amounts:
        return 0
    return max(amounts) if is_choice else sum(amounts)


# ─── Effect extractors ────────────────────────────────────────────────────────

def _extract_damage(text: str) -> int:
    """Total fixed damage dealt ('deal N damage' patterns)."""
    nums = re.findall(r"deal\s+(\d+)\s+damage", text, re.IGNORECASE)
    nums += re.findall(r"deals?\s+(\d+)\s+(?:additional\s+)?damage", text, re.IGNORECASE)
    amounts = list(dict.fromkeys(int(n) for n in nums))  # deduplicate while preserving order
    return _max_or_sum(amounts, _is_choice(text))


def _extract_threat(text: str) -> int:
    """Total fixed threat removed ('remove N threat' patterns)."""
    nums = re.findall(r"remove\s+(\d+)\s+threat", text, re.IGNORECASE)
    amounts = [int(n) for n in nums]
    return _max_or_sum(amounts, _is_choice(text))


def _extract_heal(text: str) -> int:
    """Total fixed HP healed ('heal N damage' / 'heal N hit point' patterns)."""
    nums = re.findall(r"heal\s+(\d+)\s+damage", text, re.IGNORECASE)
    nums += re.findall(r"heal\s+(\d+)\s+hit\s+point", text, re.IGNORECASE)
    # Plain "heal N" — only if no other heal match to avoid double-counting
    if not nums:
        nums = re.findall(r"\bheal\s+(\d+)(?:\s|$|\.|,|\))", text, re.IGNORECASE)
    # "heal a total of N damage"
    m = re.search(r"heal\s+a\s+total\s+of\s+(\d+)\s+damage", text, re.IGNORECASE)
    if m:
        nums = [m.group(1)]
    amounts = [int(n) for n in nums]
    return _max_or_sum(amounts, _is_choice(text))


def _extract_prevent(text: str) -> int:
    """Total fixed damage prevented.

    Handles all common phrasings:
    - "prevent N damage"                  (e.g. Magic Barrier)
    - "prevent N of that/this/the damage" (e.g. Wiggle Room, Side Step)
    - "prevent up to N [of that] damage"  (e.g. Deflection)
    - "prevent the next N"                (older wording)
    - "cancel N damage"
    - "reduce [that] damage by N"
    """
    nums: list[str] = []
    # "prevent N damage" (direct — e.g. "prevent 3 damage from this attack")
    nums += re.findall(r"prevent\s+(\d+)\s+damage", text, re.IGNORECASE)
    # "prevent N of that/this/the damage" (most common defense interrupt wording)
    nums += re.findall(
        r"prevent\s+(\d+)\s+of\s+(?:that|this|the)\s+damage", text, re.IGNORECASE
    )
    # "prevent up to N [of that/this/the] damage"
    nums += re.findall(
        r"prevent\s+up\s+to\s+(\d+)\s+(?:of\s+(?:that|this|the)\s+)?damage",
        text,
        re.IGNORECASE,
    )
    # Legacy / alternate phrasings
    nums += re.findall(r"prevent\s+the\s+next\s+(\d+)", text, re.IGNORECASE)
    nums += re.findall(r"cancel\s+(\d+)\s+damage", text, re.IGNORECASE)
    nums += re.findall(r"reduce.*damage\s+by\s+(\d+)", text, re.IGNORECASE)
    amounts = [int(n) for n in nums]
    return _max_or_sum(amounts, _is_choice(text))


# ─── Core computation ─────────────────────────────────────────────────────────

def _compute_baseline(
    events: pd.DataFrame,
    has_effect_fn,
    extract_fn,
    label: str,
    include_non_events: bool = False,
    extra_df: pd.DataFrame | None = None,
) -> dict:
    """
    Filter events to those with the relevant effect and a fixed amount > 0.
    Return {'er_sum', 'effect_sum', 'count', 'weighted_mean'}.
    """
    df = events.copy()
    if extra_df is not None:
        df = pd.concat([df, extra_df], ignore_index=True)

    mask = df["text"].apply(has_effect_fn)
    df = df[mask].copy()

    rows = []
    for _, row in df.iterrows():
        text = str(row["text"])
        if _is_variable(text):
            continue
        amount = extract_fn(text)
        if amount <= 0:
            continue
        rows.append({"name": row["name"], "cost": int(row["cost"]), "er": int(row["er"]), "amount": amount})

    if not rows:
        return {"er_sum": 0, "effect_sum": 0, "count": 0, "weighted_mean": None}

    er_sum = sum(r["er"] for r in rows)
    effect_sum = sum(r["amount"] for r in rows)
    weighted_mean = round(er_sum / effect_sum, 3) if effect_sum else None
    return {
        "er_sum": er_sum,
        "effect_sum": effect_sum,
        "count": len(rows),
        "weighted_mean": weighted_mean,
        "cards": rows,
    }


# ─── Main ─────────────────────────────────────────────────────────────────────

def main() -> dict:
    print("=" * 70)
    print("COMPUTE ER BASELINES  — Marvel Champions")
    print("=" * 70)

    events = _load_events()
    print(f"Loaded {len(events)} unique player events\n")

    # ── Damage ────────────────────────────────────────────────────────────────
    dmg = _compute_baseline(
        events,
        has_effect_fn=lambda t: bool(re.search(r"deal.*damage|deals.*damage", t, re.I)),
        extract_fn=_extract_damage,
        label="damage",
    )
    print(f"damage_er:  {dmg['weighted_mean']:.3f}  "
          f"({dmg['er_sum']} ER / {dmg['effect_sum']} dmg across {dmg['count']} events)")

    # ── Threat ────────────────────────────────────────────────────────────────
    thr = _compute_baseline(
        events,
        has_effect_fn=lambda t: bool(re.search(r"remove.*threat", t, re.I)),
        extract_fn=_extract_threat,
        label="threat",
    )
    print(f"threat_er:  {thr['weighted_mean']:.3f}  "
          f"({thr['er_sum']} ER / {thr['effect_sum']} threat across {thr['count']} events)")

    # ── Heal ──────────────────────────────────────────────────────────────────
    heal = _compute_baseline(
        events,
        has_effect_fn=lambda t: bool(re.search(r"\bheal\b", t, re.I)),
        extract_fn=_extract_heal,
        label="heal",
    )
    print(f"heal_er:    {heal['weighted_mean']:.3f}  "
          f"({heal['er_sum']} ER / {heal['effect_sum']} HP across {heal['count']} events)")

    # ── Prevent ───────────────────────────────────────────────────────────────
    # NOTE: Only ~7 pure prevent events, so sample is small.
    prev = _compute_baseline(
        events,
        has_effect_fn=lambda t: bool(
            re.search(r"prevent.*damage|prevent the next|reduce.*damage by|cancel.*damage", t, re.I)
        ),
        extract_fn=_extract_prevent,
        label="prevent",
    )
    print(f"prevent_er: {prev['weighted_mean']}  "
          f"({prev['er_sum']} ER / {prev['effect_sum']} HP across {prev['count']} events)")

    # ── block_er and draw_er ──────────────────────────────────────────────────
    block_er = dmg["weighted_mean"]   # symmetric assumption
    draw_er = 1.000                   # by definition: 1 card = 1 ER

    print(f"block_er:   {block_er:.3f}  (= damage_er by symmetry)")
    print(f"draw_er:    {draw_er:.3f}  (by definition)")

    # ── Delta report vs hardcoded values ─────────────────────────────────────
    hardcoded = {
        "damage_er": 0.766,
        "threat_er": 0.879,
        "heal_er": 1.148,
        "prevent_er": 0.750,
        "block_er": 0.766,
        "draw_er": 1.000,
    }
    computed = {
        "damage_er": dmg["weighted_mean"],
        "threat_er": thr["weighted_mean"],
        "heal_er": heal["weighted_mean"],
        "prevent_er": prev["weighted_mean"],
        "block_er": block_er,
        "draw_er": draw_er,
    }

    print("\n--- Delta report vs current ER_BASELINES ---")
    any_significant = False
    for key in hardcoded:
        h = hardcoded[key]
        c = computed[key]
        if c is None:
            print(f"  {key:<14} hardcoded={h:.3f}  computed=N/A  (no data)")
            continue
        delta = c - h
        pct = delta / h * 100
        flag = " *** SIGNIFICANT" if abs(pct) >= 1.0 else ""
        if abs(pct) >= 1.0:
            any_significant = True
        print(f"  {key:<14} hardcoded={h:.3f}  computed={c:.3f}  delta={delta:+.3f} ({pct:+.1f}%){flag}")
    if not any_significant:
        print("  All values within 1% — no update needed.")

    # ── Assemble output ───────────────────────────────────────────────────────
    output = {
        "damage_er": {"value": dmg["weighted_mean"], "er_sum": dmg["er_sum"],
                      "effect_sum": dmg["effect_sum"], "count": dmg["count"]},
        "threat_er": {"value": thr["weighted_mean"], "er_sum": thr["er_sum"],
                      "effect_sum": thr["effect_sum"], "count": thr["count"]},
        "heal_er": {"value": heal["weighted_mean"], "er_sum": heal["er_sum"],
                    "effect_sum": heal["effect_sum"], "count": heal["count"]},
        "prevent_er": {"value": prev["weighted_mean"], "er_sum": prev["er_sum"],
                       "effect_sum": prev["effect_sum"], "count": prev["count"]},
        "block_er": {"value": block_er, "note": "= damage_er by symmetry"},
        "draw_er": {"value": draw_er, "note": "by definition: 1 card = 1 ER"},
    }

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)

    print(f"\nWrote {OUTPUT_PATH}")
    print("=" * 70)
    return output


if __name__ == "__main__":
    main()

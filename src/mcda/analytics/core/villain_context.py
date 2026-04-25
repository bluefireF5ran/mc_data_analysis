"""
villain_context.py - Per-villain contextual resource values.

Builds VillainProfile for each of the 56 villains from verified data,
with per-villain keywords (steady/stalwart/piercing/overkill) extracted
from card text, minion pressure metrics, and surge-adjusted encounter pressure.

Key improvements over flat model:
- Per-villain keywords instead of game-wide rates (stun=0 vs stalwart villains)
- Minion pressure: total damage = villain ATK + minion ATK * expected_minions
- Stage-weighted stats: villains get ~70% stronger across stages
- Surge accounting: 14.7% of encounter cards chain, increasing pressure
"""
import json
import math
import re
import pandas as pd
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from mcda.analytics.core.mechanic_values import (
    ER_BASELINES, MINION_STATS, ENCOUNTER_RATES, GAME_CONSTANTS,
    AVG_HERO_STATS, READY_VALUE, DRAW_VALUE_UI, CARD_EFFECTS, PLAYER_COUNT_MULTIPLIERS,
)


# ── Game-wide constants (derived from mechanic_values.py — single source of truth) ──
# Do NOT hardcode values here. All calibration changes belong in mechanic_values.py.

MINION_AVG_ATK     = MINION_STATS["encounter"]["avg_atk"]  # 1.76
MINION_AVG_SCH     = MINION_STATS["encounter"]["avg_sch"]  # 1.21
MINION_AVG_HEALTH  = MINION_STATS["encounter"]["avg_hp"]   # 4.53
MINION_GUARD_RATE      = MINION_STATS["guard_rate"]        # 0.152
MINION_RETALIATE_RATE  = MINION_STATS["retaliate_rate"]    # 0.082

ENCOUNTER_SURGE_RATE  = ENCOUNTER_RATES["surge_rate"]               # 0.175
SIDE_SCHEME_AVG_THREAT = ENCOUNTER_RATES["side_scheme_avg_threat"]  # 3.15
SIDE_SCHEME_ACCEL_RATE = ENCOUNTER_RATES["accel_rate"]              # 0.264
SIDE_SCHEME_HAZARD_RATE = ENCOUNTER_RATES["hazard_rate"]            # 0.202
SIDE_SCHEME_CRISIS_RATE = ENCOUNTER_RATES["crisis_rate"]            # 0.166

AVG_ENCOUNTER_BOOST    = GAME_CONSTANTS["avg_encounter_boost"]  # 1.344
AVG_HAND_SIZE          = GAME_CONSTANTS["avg_hand_size"]        # 4.8
AVG_RESOURCES_PER_TURN = GAME_CONSTANTS["avg_hand_size"]        # 4.8

# READY_VALUE imported directly from mechanic_values (formula-derived, ≈ 1.320)
DRAW_VALUE   = DRAW_VALUE_UI                                        # 1.277
SEARCH_DECK  = CARD_EFFECTS["search_deck"]["value"]                 # 2.0
SEARCH_PLAY  = CARD_EFFECTS["search_put_into_play"]["value"]        # 2.5
SEARCH_TOP_X = CARD_EFFECTS["search_top_x"]["value"]               # 0.75
SCOUT_VALUE  = CARD_EFFECTS["search_top_x"]["value"]               # 0.75
RETALIATE    = round(
    MINION_STATS["avg_retaliate_amount"] * ER_BASELINES["damage_er"] * 0.5, 3
)  # ≈ 0.383


@dataclass
class VillainProfile:
    """Per-villain profile with contextual resource values."""
    name: str
    scenario_id: str

    # Raw stats from villain_stats_corrected.csv
    dmg_base: float = 0.0
    dmg_standard: float = 0.0
    dmg_expert: float = 0.0
    sch_base: float = 0.0
    sch_standard: float = 0.0
    sch_expert: float = 0.0

    # Encounter deck composition
    num_cards: int = 0
    tot_augment: float = 0.0
    aug_per_card: float = 0.0

    # Derived encounter composition (from encounter_sets_comprehensive.json)
    minion_creation_augment: float = 0.0
    villain_heal_augment: float = 0.0
    boost_icon_augment: float = 0.0
    player_harm_augment: float = 0.0

    # ── Per-villain keywords (extracted from card text) ──
    has_steady: bool = False
    has_stalwart: bool = False
    has_piercing: bool = False
    has_overkill: bool = False

    # ── Stage progression ──
    stage_atk: Dict[int, float] = field(default_factory=dict)  # {1: atk1, 2: atk2, 3: atk3}
    stage_sch: Dict[int, float] = field(default_factory=dict)
    num_stages: int = 3

    # ── Minion pressure ──
    encounter_minion_count: int = 0    # minions in encounter deck
    encounter_total_cards: int = 0     # total encounter cards
    minion_spawn_rate: float = 0.0     # expected minions in play per turn

    # ── Surge pressure ──
    encounter_surge_rate: float = ENCOUNTER_SURGE_RATE

    # ── Side scheme pressure ──
    encounter_side_scheme_count: int = 0
    avg_side_scheme_threat: float = SIDE_SCHEME_AVG_THREAT
    threat_accel_rate: float = 0.0     # fraction with acceleration

    @property
    def effective_atk(self) -> float:
        return self.dmg_standard

    @property
    def effective_sch(self) -> float:
        return self.sch_standard

    @property
    def expected_active_minions(self) -> float:
        """Expected minions attacking per turn (spawns - defeated)."""
        # Approximate: minions accumulate faster than they're killed
        # Average ~1 active minion at any time in 2-player
        if self.minion_spawn_rate > 0:
            return min(self.minion_spawn_rate * 1.5, 2.0)
        return 0.5  # baseline

    @property
    def total_atk_pressure(self) -> float:
        """Total ATK pressure: villain + minions."""
        return self.dmg_standard + self.expected_active_minions * MINION_AVG_ATK

    @property
    def total_sch_pressure(self) -> float:
        """Total SCH pressure: villain main scheme + side schemes."""
        return self.sch_standard + self.expected_active_minions * MINION_AVG_SCH


@dataclass
class ContextualValues:
    """Pre-computed resource values for a specific villain matchup.
    
    Supports multiplayer scaling via player_count parameter (1-4 players).
    Default player_count=2 matches baseline 2-player tuning.
    """
    block: float = 0.0
    stun: float = 0.0
    confuse: float = 0.0
    tough: float = 0.0
    draw: float = DRAW_VALUE
    ready: float = READY_VALUE
    search_deck: float = SEARCH_DECK
    search_play: float = SEARCH_PLAY
    scout: float = SCOUT_VALUE
    retaliate: float = RETALIATE
    damage_er: float = ER_BASELINES["damage_er"]  # WEIGHTED: 431 ER / 563 dmg, 143 events
    threat_er: float = ER_BASELINES["threat_er"]  # WEIGHTED: 196 ER / 223 threat, 75 events
    heal_er: float = ER_BASELINES["heal_er"]       # WEIGHTED: 62 ER / 54 HP, 26 events

    # Villain mechanics flags for downstream use
    villain_stalwart: bool = False
    villain_steady: bool = False
    villain_piercing: bool = False
    villain_overkill: bool = False

    # Pressure metrics (adjusted for player count)
    minion_pressure: float = 0.0      # expected minion ATK per turn
    surge_factor: float = 1.0         # encounter pressure multiplier
    threat_pressure: float = 0.0      # total threat pressure
    
    # Player count (1-4, default 2 for baseline tuning)
    player_count: int = 2
    
    # Hero metrics (defaults from AVG_HERO_STATS in mechanic_values.py)
    hero_recovery: float = AVG_HERO_STATS["avg_rec"]  # alter-ego recovery (avg 3.52)
                                                        # Used to adjust damage-taken penalties
    hero_atk: float = AVG_HERO_STATS["avg_atk"]        # hero attack stat (avg 1.69)
                                                        # Used to calculate ready value
    hero_thw: float = AVG_HERO_STATS["avg_thw"]        # hero thwart stat (avg 1.53)
                                                        # Used to calculate ready value
    hero_def: float = AVG_HERO_STATS["avg_def"]        # hero defense stat (avg 1.97)
                                                        # Used to calculate ready value

    # Hero boosted stats (after hero abilities trigger)
    # These represent expected stat values when hero ability boosts are active.
    # Default: same as base stats (no boost). For boosting heroes, will be higher.
    hero_atk_boosted: float = AVG_HERO_STATS["avg_atk"]  # hero ATK with boosts active
    hero_thw_boosted: float = AVG_HERO_STATS["avg_thw"]  # hero THW with boosts active
    hero_def_boosted: float = AVG_HERO_STATS["avg_def"]  # hero DEF with boosts active

    profile: Optional[VillainProfile] = field(default=None, repr=False)
    
    def apply_player_count_multipliers(self) -> None:
        """Apply player-count adjustments to pressure and status effect values.
        
        Modifies in-place to scale for 1P, 3P, or 4P (2P is baseline = 1.0).
        """
        if self.player_count not in PLAYER_COUNT_MULTIPLIERS:
            return  # silently ignore invalid player counts
        
        mults = PLAYER_COUNT_MULTIPLIERS[self.player_count]
        
        # Apply status effect multipliers
        self.stun *= mults["status_effect_mult"]
        self.confuse *= mults["status_effect_mult"]
        self.tough *= mults["status_effect_mult"]
        
        # Apply block value multiplier
        self.block *= mults["block_value_mult"]
        
        # Apply pressure multipliers
        self.minion_pressure *= mults["minion_pressure_mult"]
        self.threat_pressure *= mults["threat_pressure_mult"]
        
        # Apply encounter deck cycle adjustment to surge factor
        self.surge_factor *= mults["encounter_deck_cycles_mult"]


def compute_block_value(profile: VillainProfile, mode: str = "standard") -> float:
    """
    Block value = villain ATK × prevent_er (ER cost to prevent that damage).

    Uses the same principle as mechanic_values.BLOCK_FULL_ATTACK:
    the value of absorbing a full villain attack equals the ER cost
    to prevent that much damage through cards.
    """
    atk = profile.dmg_standard if mode == "standard" else profile.dmg_expert
    return atk * ER_BASELINES["prevent_er"]


def compute_stun_value(profile: VillainProfile, mode: str = "standard") -> float:
    """
    Stun prevents a full villain activation: attack (damage) + boost card.

    The boost card carries boost icons (+ATK) and a boost ability (surge, extra
    activation, etc.). Preventing the activation means neither resolves.
    Base: villain ATK × prevent_er (damage prevented).
    Premium: avg boost value × prevent_er (boost icons/abilities prevented).

    Data validation: single-effect stun cards avg 3.0 ER (6 cards).
    Model after boost inclusion: ~3.71 → 2.67 after target multipliers.
    Remaining ~0.33 gap is tempo premium (choosing when to cancel).
    """
    if profile.has_stalwart:
        return 0.0

    block = compute_block_value(profile, mode)
    # Boost card prevention: the avg boost card contributes ~1.29 to the attack
    boost_prevention = GAME_CONSTANTS["avg_encounter_boost"] * ER_BASELINES["prevent_er"]

    if profile.has_steady:
        return (block + boost_prevention) * 0.5

    return round(block + boost_prevention, 3)


def compute_confuse_value(profile: VillainProfile, mode: str = "standard") -> float:
    """
    Confuse prevents a villain scheme activation: threat + boost card.

    Components:
    - Base threat prevention: sch × threat_er (the threat that would be placed)
    - Boost prevention: avg_boost × threat_er (boost icons on the activation card)
    - Tempo premium: ~1.9 ER (choose WHEN to cancel, can target minions too)

    Data validation: single-effect confuse cards avg 4.0 ER (8 cards).
    Without tempo: 2.10. With tempo: 2.10 + 1.90 = 4.00 ≈ market ✓
    """
    if profile.has_stalwart:
        return 0.0

    sch = profile.sch_standard if mode == "standard" else profile.sch_expert

    base = sch * ER_BASELINES["threat_er"]
    boost_prevention = GAME_CONSTANTS["avg_encounter_boost"] * ER_BASELINES["threat_er"]
    # Tempo premium: choosing when to cancel + flexibility to target minions
    tempo_premium = 1.9

    if profile.has_steady:
        return round((base + boost_prevention + tempo_premium) * 0.5, 3)

    return round(base + boost_prevention + tempo_premium, 3)


def compute_tough_value(profile: VillainProfile, mode: str = "standard") -> float:
    """
    Tough prevents all damage from one attack (any size, absorbs 1 hit).

    Data validation: single-effect tough cards avg 3.47 ER (17 cards).
    Model value: BLOCK_FULL_ATTACK = 1.821 → 2.61 with new damage_er=0.85.
    Remaining ~0.86 gap: tough's flexibility (can absorb any size hit, not
    just the villain's current ATK) gives tempo premium.
    """
    if profile.has_piercing:
        return 0.0

    block = compute_block_value(profile, mode)

    if profile.has_overkill:
        return round(block * 0.8, 3)

    return round(block, 3)


def compute_contextual_values(
    profile: VillainProfile,
    mode: str = "standard",
    player_count: int = 2,
) -> ContextualValues:
    """Compute all contextual resource values for a villain matchup.
    
    Args:
        profile: VillainProfile with villain stats and keywords.
        mode: "standard" (default) or "expert" difficulty.
        player_count: Number of players (1-4). Default 2 = baseline tuning.
    
    Returns:
        ContextualValues with resource values, optionally adjusted for player count.
    """
    ctx = ContextualValues(
        block=compute_block_value(profile, mode),
        stun=compute_stun_value(profile, mode),
        confuse=compute_confuse_value(profile, mode),
        tough=compute_tough_value(profile, mode),
        villain_stalwart=profile.has_stalwart,
        villain_steady=profile.has_steady,
        villain_piercing=profile.has_piercing,
        villain_overkill=profile.has_overkill,
        minion_pressure=profile.expected_active_minions * MINION_AVG_ATK,
        surge_factor=1.0 / (1.0 - profile.encounter_surge_rate),  # 1/(1-0.147) ≈ 1.17
        threat_pressure=profile.total_sch_pressure,
        player_count=player_count,
        profile=profile,
    )
    
    # Apply player count multipliers (2-player is baseline = no change)
    if player_count != 2:
        ctx.apply_player_count_multipliers()
    
    return ctx


class VillainContextEngine:
    """
    Loads villain data and builds VillainProfiles with per-villain keywords
    extracted from card text.

    Data sources:
      - villain_stats_corrected.csv (56 villains)
      - encounter_sets_comprehensive.json (per-card augment breakdowns)
      - raw_cards.parquet (villain card text for keyword extraction)
      - scenario.parquet (scenario structure)
    """

    def __init__(self, data_dir: str):
        self.data_dir = Path(data_dir)
        self._profiles: Optional[Dict[str, VillainProfile]] = None
        self._avg_profile: Optional[VillainProfile] = None

    def build_all_profiles(self) -> Dict[str, VillainProfile]:
        """Load all 56 villain profiles from data files."""
        if self._profiles is not None:
            return self._profiles

        stats_csv = self.data_dir / "villain_stats_corrected.csv"
        encounter_json = self.data_dir / "encounter_sets_comprehensive.json"
        cards_parquet = self.data_dir / "raw_cards.parquet"

        # Load villain stats
        stats_df = pd.read_csv(stats_csv)
        stats_df.columns = [c.strip() for c in stats_df.columns]

        # Load encounter set augment breakdowns
        with open(encounter_json, "r", encoding="utf-8") as f:
            encounter_data = json.load(f)

        # Load card data for keyword extraction
        cards_df = pd.read_parquet(cards_parquet)
        villain_cards = cards_df[cards_df["type_code"] == "villain"].copy()

        # Build keyword map: scenario_id -> keywords
        villain_keywords = self._extract_villain_keywords(villain_cards)

        # Build stage progression map: scenario_id -> {stage: atk/sch}
        villain_stages = self._extract_villain_stages(villain_cards)

        profiles = {}
        for _, row in stats_df.iterrows():
            name = str(row["Name"]).strip()
            scenario_id = _name_to_slug(name)

            profile = VillainProfile(
                name=name,
                scenario_id=scenario_id,
                dmg_base=_safe(row.get("DMG_base", 0)),
                dmg_standard=_safe(row.get("DMG_standard", 0)),
                dmg_expert=_safe(row.get("DMG_expert", 0)),
                sch_base=_safe(row.get("SCH_base", 0)),
                sch_standard=_safe(row.get("SCH_standard", 0)),
                sch_expert=_safe(row.get("SCH_expert", 0)),
                num_cards=int(_safe(row.get("num_cards_base", 0))),
                tot_augment=_safe(row.get("tot_augment_base", 0)),
            )
            profile.aug_per_card = (
                profile.tot_augment / profile.num_cards
                if profile.num_cards > 0 else 0.0
            )

            # Per-villain keywords
            kw = villain_keywords.get(scenario_id, {})
            profile.has_steady = kw.get("steady", False)
            profile.has_stalwart = kw.get("stalwart", False)
            profile.has_piercing = kw.get("piercing", False)
            profile.has_overkill = kw.get("overkill", False)

            # Stage progression
            stages = villain_stages.get(scenario_id, {})
            if stages:
                profile.stage_atk = stages.get("atk", {})
                profile.stage_sch = stages.get("sch", {})
                profile.num_stages = len(profile.stage_atk)

            # Encounter composition
            self._enrich_from_encounter_data(profile, encounter_data, cards_df)

            profiles[scenario_id] = profile

        self._profiles = profiles
        return profiles

    def get_profile(self, villain_name: str) -> Optional[VillainProfile]:
        all_profiles = self.build_all_profiles()
        slug = _name_to_slug(villain_name)
        return all_profiles.get(slug)

    def get_average_profile(self) -> VillainProfile:
        if self._avg_profile is not None:
            return self._avg_profile

        profiles = self.build_all_profiles()
        n = len(profiles)
        if n == 0:
            return VillainProfile(name="AVERAGE", scenario_id="average")

        avg = VillainProfile(
            name="AVERAGE",
            scenario_id="average",
            dmg_base=sum(p.dmg_base for p in profiles.values()) / n,
            dmg_standard=sum(p.dmg_standard for p in profiles.values()) / n,
            dmg_expert=sum(p.dmg_expert for p in profiles.values()) / n,
            sch_base=sum(p.sch_base for p in profiles.values()) / n,
            sch_standard=sum(p.sch_standard for p in profiles.values()) / n,
            sch_expert=sum(p.sch_expert for p in profiles.values()) / n,
            num_cards=int(sum(p.num_cards for p in profiles.values()) / n),
            tot_augment=sum(p.tot_augment for p in profiles.values()) / n,
            # Average villain has NO binary keywords - use rates instead
            has_steady=False,
            has_stalwart=False,
            has_piercing=False,
            has_overkill=False,
        )
        avg.aug_per_card = avg.tot_augment / avg.num_cards if avg.num_cards > 0 else 0.0
        avg.minion_creation_augment = sum(
            p.minion_creation_augment for p in profiles.values()) / n
        avg.villain_heal_augment = sum(
            p.villain_heal_augment for p in profiles.values()) / n

        # Average minion and side scheme metrics
        avg.encounter_minion_count = int(sum(
            p.encounter_minion_count for p in profiles.values()) / n)
        avg.encounter_surge_rate = sum(
            p.encounter_surge_rate for p in profiles.values()) / n
        avg.minion_spawn_rate = sum(
            p.minion_spawn_rate for p in profiles.values()) / n

        self._avg_profile = avg
        return avg

    def get_all_contextual_values(self, mode: str = "standard"
                                  ) -> Dict[str, ContextualValues]:
        profiles = self.build_all_profiles()
        result = {}
        for slug, profile in profiles.items():
            result[slug] = compute_contextual_values(profile, mode)
        result["average"] = compute_contextual_values(
            self.get_average_profile(), mode
        )
        return result

    # ── Keyword extraction ──────────────────────────────────────────

    def _extract_villain_keywords(self, villain_cards: pd.DataFrame
                                  ) -> Dict[str, Dict[str, bool]]:
        """Extract steady/stalwart/piercing/overkill from villain card text."""
        keywords = {}
        for _, card in villain_cards.iterrows():
            set_code = str(card.get("set_code", ""))
            text = str(card.get("text", "") or "").lower()
            traits = str(card.get("traits", "") or "").lower()

            combined = text + " " + traits

            if set_code not in keywords:
                keywords[set_code] = {
                    "steady": False, "stalwart": False,
                    "piercing": False, "overkill": False,
                }

            # Any stage having the keyword means the villain "has" it
            if "steady" in combined:
                keywords[set_code]["steady"] = True
            if "stalwart" in combined:
                keywords[set_code]["stalwart"] = True
            if "piercing" in combined:
                keywords[set_code]["piercing"] = True
            if "overkill" in combined:
                keywords[set_code]["overkill"] = True

        return keywords

    def _extract_villain_stages(self, villain_cards: pd.DataFrame
                                ) -> Dict[str, Dict]:
        """Extract stage-by-stage ATK/SCH for each villain."""
        stages = {}
        for _, card in villain_cards.iterrows():
            set_code = str(card.get("set_code", ""))
            stage_raw = card.get("stage", "")
            if not stage_raw or str(stage_raw) == "nan":
                continue

            # Normalize stage to int (I=1, II=2, III=3, A/B variants)
            stage_num = _parse_stage(str(stage_raw))
            if stage_num is None:
                continue

            atk = _safe(card.get("attack", 0))
            sch = _safe(card.get("scheme", 0))

            if set_code not in stages:
                stages[set_code] = {"atk": {}, "sch": {}}

            # Keep max ATK/SCH per stage (face A)
            if stage_num not in stages[set_code]["atk"] or atk > stages[set_code]["atk"][stage_num]:
                stages[set_code]["atk"][stage_num] = atk
            if stage_num not in stages[set_code]["sch"] or sch > stages[set_code]["sch"][stage_num]:
                stages[set_code]["sch"][stage_num] = sch

        return stages

    # ── Encounter deck enrichment ───────────────────────────────────

    def _enrich_from_encounter_data(self, profile: VillainProfile,
                                     encounter_data: dict,
                                     cards_df: pd.DataFrame) -> None:
        """Extract composition rates from encounter data and card data."""
        set_data = encounter_data.get(profile.scenario_id)
        if not set_data or "card_breakdown" not in set_data:
            return

        for card_name, card_info in set_data["card_breakdown"].items():
            reason = card_info.get("reason", "").lower()
            aug_each = card_info.get("augment_each", 0)
            count = card_info.get("count", 1)

            if "minion" in reason or "into play engaged" in reason:
                profile.minion_creation_augment += aug_each * count
            elif "heal" in reason:
                profile.villain_heal_augment += aug_each * count
            elif "boost icon" in reason:
                profile.boost_icon_augment += aug_each * count
            elif "exhaust" in reason or "harm" in reason:
                profile.player_harm_augment += aug_each * count

        # Count minions in encounter set for pressure calculation
        set_cards = cards_df[cards_df["set_code"] == profile.scenario_id]
        minion_cards = set_cards[set_cards["type_code"] == "minion"]
        profile.encounter_minion_count = int(minion_cards["quantity"].fillna(1).astype(int).sum())

        # Calculate minion spawn rate
        if profile.num_cards > 0:
            profile.minion_spawn_rate = profile.encounter_minion_count / profile.num_cards

        # Count surge cards in encounter set
        encounter_types = {"minion", "treachery", "side_scheme", "attachment", "environment"}
        encounter_in_set = set_cards[
            (set_cards["type_code"].isin(encounter_types)) &
            (~set_cards["code"].str.endswith("b", na=False))
        ]
        total_enc = int(encounter_in_set["quantity"].fillna(1).astype(int).sum())
        if total_enc > 0:
            surge_texts = encounter_in_set["text"].fillna("").str.lower()
            surge_flags = surge_texts.str.contains("surge").astype(int)
            quantities = encounter_in_set["quantity"].fillna(1).astype(int)
            surge_count = int((surge_flags * quantities).sum()) if len(surge_texts) > 0 else 0
            profile.encounter_surge_rate = surge_count / total_enc if total_enc > 0 else ENCOUNTER_SURGE_RATE

        # Side scheme pressure
        ss_cards = set_cards[
            (set_cards["type_code"] == "side_scheme") &
            (~set_cards["code"].str.endswith("b", na=False))
        ]
        profile.encounter_side_scheme_count = int(ss_cards["quantity"].fillna(1).astype(int).sum())
        if len(ss_cards) > 0:
            threats = ss_cards["base_threat"].fillna(0).astype(float)
            quantities = ss_cards["quantity"].fillna(1).astype(int)
            total_threat = (threats * quantities).sum()
            total_ss = quantities.sum()
            profile.avg_side_scheme_threat = total_threat / total_ss if total_ss > 0 else SIDE_SCHEME_AVG_THREAT

            # Acceleration rate
            accel = ss_cards["scheme_acceleration"].fillna(0).astype(float)
            accel_cards = int((accel * quantities).clip(0, 1).sum())
            profile.threat_accel_rate = accel_cards / total_ss if total_ss > 0 else 0


def _safe(val, default=0.0) -> float:
    """Convert to float, handling NaN from pandas."""
    if val is None:
        return default
    try:
        f = float(val)
        return default if math.isnan(f) else f
    except (ValueError, TypeError):
        return default


def _parse_stage(stage_str: str) -> Optional[int]:
    """Parse stage field to integer. 'I'->1, 'II'->2, 'III'->3, 'A'/'B' stripped."""
    stage_str = stage_str.strip().upper()
    roman = {"I": 1, "II": 2, "III": 3, "IV": 4, "1": 1, "2": 2, "3": 3, "4": 4}
    # Strip trailing A/B
    clean = re.sub(r"[AB]$", "", stage_str).strip()
    return roman.get(clean)


def _name_to_slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())

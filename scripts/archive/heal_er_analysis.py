"""
Pure Healing Event ER Analysis
Derives ER (Effective Resources) per point of healing from events that ONLY heal.

Three tiers:
  STRICT:  Cards that do nothing except heal a fixed amount.
  RELAXED: Cards where healing is the primary effect, with minor riders
           (trait restrictions, optional status discard, distributable targets).
  BROAD:   Cards where one mode is pure healing (modal choose), or heal is
           clearly the dominant effect with a minor non-heal bonus.
"""

import pandas as pd
import re
import sys
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

df = pd.read_parquet('data/processed/raw_cards.parquet')
events = df[df['type_code'] == 'event'].copy()
healing_events = events[events['text'].str.contains('heal', case=False, na=False)].copy()

# =====================================================================
# Step 1: Extract heal amounts with better regex patterns
# =====================================================================

def extract_heal_amount(text_lower):
    """Extract the fixed heal amount from card text. Returns (amount, is_fully_fixed)."""
    # Pattern: "heal N damage"
    m = re.search(r'heal (\d+) damage', text_lower)
    if m:
        return int(m.group(1)), True

    # Pattern: "heal a total of N damage"
    m = re.search(r'heal a total of (\d+) damage', text_lower)
    if m:
        return int(m.group(1)), True

    # Pattern: "heal N" (without damage)
    m = re.search(r'heal (\d+)(?:\s|$|\.|,|\))', text_lower)
    if m:
        return int(m.group(1)), True

    return None, False


# =====================================================================
# Step 2: Classify each card
# =====================================================================

strict_results = []
relaxed_results = []
broad_results = []
all_classified = []

for _, row in healing_events.iterrows():
    name = row['name']
    code = row['code']
    cost = row['cost']
    text = str(row['text'])
    text_lower = text.lower()

    heal_amount, is_fixed = extract_heal_amount(text_lower)

    card_info = {
        'name': name,
        'code': code,
        'cost': int(cost),
        'er': cost + 1,
        'heal_amount': heal_amount,
        'er_per_heal': round((cost + 1) / heal_amount, 3) if heal_amount else None,
        'text': text,
    }

    # Check for various non-heal effects
    has_damage = bool(re.search(r'deal \d+ damage', text_lower))
    has_threat = bool(re.search(r'remove \d+ threat|remove.*threat from', text_lower))
    has_stun = bool(re.search(r'\bstun\b', text_lower))
    has_confuse = bool(re.search(r'\bconfuse\b', text_lower))
    has_tough = bool(re.search(r'\btough\b', text_lower))
    has_draw = bool(re.search(r'\bdraw\b', text_lower))
    has_search = bool(re.search(r'\bsearch\b', text_lower))
    has_ready = bool(re.search(r'\bready\b', text_lower))
    has_conditional = bool(re.search(r'each (?:time|point|minute)', text_lower))
    has_each_player = 'each player' in text_lower
    has_trait_restricted = bool(re.search(r'play only if.*trait|play only if your identity has', text_lower))
    # Discard cost = mandatory discard as a cost (not "you may discard" which is optional)
    has_discard_cost = bool(re.search(r'discard (?:an? |the |cards from|cards )', text_lower))
    has_optional_discard = bool(re.search(r'you may discard', text_lower))
    if has_optional_discard and not re.search(r'discard (?:an? ally|the top|cards from|cards )', text_lower):
        has_discard_cost = False  # Only optional discard, not a real cost
    has_exhaust = 'exhaust' in text_lower
    has_tokens = bool(re.search(r'token|counter', text_lower))
    has_return = bool(re.search(r'return.*(?:from|discard)', text_lower))
    has_conditional_outcome = bool(re.search(r'if.*(?:defeat|removed all|excess)', text_lower))
    has_multi_each = bool(re.search(r'heal \d+ damage from each|heal \d+ damage each from', text_lower))
    has_max_1 = 'max 1 per deck' in text_lower
    has_shuffle = 'shuffle' in text_lower
    has_arrow_cost = False
    if '\u2192' in text:
        parts = text.split('\u2192')
        for i, p in enumerate(parts):
            if 'heal' in p.lower() and i > 0:
                before = parts[i - 1].lower()
                if re.search(r'deal|damage|discard|remove|attach', before):
                    has_arrow_cost = True
                break
    has_alliance = 'alliance' in text_lower
    has_teamup = 'team-up' in text_lower
    has_unit_cost = 'unit cost' in text_lower
    has_resource_req = bool(re.search(r'requirement\s*\(', text_lower))
    has_rec_variable = bool(re.search(r'equal to your rec|equal to.*recover', text_lower))
    has_response_interrupt = bool(re.search(r'hero interrupt|hero response', text_lower))
    has_attack_tag = bool(re.search(r'attack\)', text_lower))
    has_hero_specific = bool(re.search(r'(?:rogue|spider-woman|phoenix|storm|honey badger|gwen stacy|miles morales|rocket raccoon)', text_lower))
    has_encounter_deck = bool(re.search(r'encounter deck', text_lower))
    has_posse = 'posse' in text_lower
    has_social = 'group break' in text_lower or 'leave the table' in text_lower
    has_heals_enemy = bool(re.search(r'heal \d+ damage from an enemy', text_lower))
    has_stat_boost = bool(re.search(r'\+\d+ (?:thw|atk)', text_lower))
    has_villain_stage = "villain's stage" in text_lower
    has_external_scaling = bool(re.search(r'for each (?:minute|resource|drone)', text_lower))

    # "Choose" modal
    has_choose = bool(re.search(r'choose one|choose:', text_lower))
    # Optional status discard (not mandatory, not a cost)
    has_optional_status = bool(re.search(r'you may discard.*status|you may remove.*status', text_lower))
    # "total of" distributable
    has_distributable = 'total of' in text_lower
    # Resource-conditional bonus to heal amount
    has_resource_bonus = bool(re.search(r'instead if you paid.*using', text_lower))

    # Build reason list
    reasons = []
    if has_damage: reasons.append('damage')
    if has_threat: reasons.append('threat')
    if has_stun: reasons.append('stun')
    if has_confuse: reasons.append('confuse')
    if has_tough: reasons.append('tough')
    if has_draw: reasons.append('draw')
    if has_search: reasons.append('search')
    if has_ready: reasons.append('ready')
    if has_conditional: reasons.append('conditional')
    if has_each_player: reasons.append('each_player')
    if has_trait_restricted: reasons.append('trait_req')
    if has_discard_cost: reasons.append('discard_cost')
    if has_exhaust: reasons.append('exhaust')
    if has_tokens: reasons.append('tokens')
    if has_return: reasons.append('return')
    if has_conditional_outcome: reasons.append('cond_outcome')
    if has_multi_each: reasons.append('multi_each')
    if has_max_1: reasons.append('max1')
    if has_shuffle: reasons.append('shuffle')
    if has_arrow_cost: reasons.append('arrow_cost')
    if has_alliance: reasons.append('alliance')
    if has_teamup: reasons.append('teamup')
    if has_unit_cost: reasons.append('unit_cost')
    if has_resource_req: reasons.append('res_req')
    if has_rec_variable: reasons.append('rec_var')
    if has_response_interrupt: reasons.append('response')
    if has_attack_tag: reasons.append('attack')
    if has_hero_specific: reasons.append('hero_specific')
    if has_encounter_deck: reasons.append('encounter')
    if has_posse: reasons.append('posse')
    if has_social: reasons.append('social')
    if has_heals_enemy: reasons.append('heals_enemy')
    if has_stat_boost: reasons.append('stat_boost')
    if has_villain_stage: reasons.append('villain_stage')
    if has_external_scaling: reasons.append('ext_scaling')
    if has_choose: reasons.append('choose')
    if has_optional_status: reasons.append('optional_status')
    if has_distributable: reasons.append('distributable')
    if has_resource_bonus: reasons.append('res_bonus')
    if heal_amount is None: reasons.append('no_fixed_heal')

    card_info['reasons'] = reasons
    all_classified.append(card_info)

    # === No fixed heal amount at all -> exclude from all tiers ===
    if heal_amount is None:
        continue

    # === STRICT tier: nothing except heal ===
    # Allowed: resource-conditional bonus (just makes heal bigger)
    # Not allowed: anything else
    strict_bad = [
        has_damage, has_threat, has_stun, has_confuse, has_tough,
        has_draw, has_search, has_ready, has_conditional, has_each_player,
        has_trait_restricted, has_discard_cost, has_exhaust, has_tokens,
        has_return, has_conditional_outcome, has_multi_each, has_max_1,
        has_shuffle, has_arrow_cost, has_alliance, has_teamup, has_unit_cost,
        has_resource_req, has_rec_variable, has_response_interrupt,
        has_attack_tag, has_hero_specific, has_encounter_deck, has_posse,
        has_social, has_heals_enemy, has_stat_boost, has_villain_stage,
        has_external_scaling, has_choose, has_optional_status, has_distributable,
    ]
    if not any(strict_bad):
        strict_results.append(card_info.copy())
        strict_results[-1]['tier'] = 'STRICT'

    # === RELAXED tier: heal is primary effect, minor riders allowed ===
    # Allowed additions over strict:
    #   - trait restriction (deckbuilding, not in-play effect)
    #   - optional status discard ("you may")
    #   - distributable targets ("total of N")
    #   - resource-conditional bonus to heal amount
    relaxed_extra_bad = [
        has_damage, has_threat, has_stun, has_confuse, has_tough,
        has_draw, has_search, has_ready, has_conditional, has_each_player,
        has_discard_cost, has_exhaust, has_tokens,
        has_return, has_conditional_outcome, has_multi_each, has_max_1,
        has_shuffle, has_arrow_cost, has_alliance, has_teamup, has_unit_cost,
        has_resource_req, has_rec_variable, has_response_interrupt,
        has_attack_tag, has_hero_specific, has_encounter_deck, has_posse,
        has_social, has_heals_enemy, has_stat_boost, has_villain_stage,
        has_external_scaling, has_choose,
    ]
    if not any(relaxed_extra_bad):
        relaxed_results.append(card_info.copy())
        relaxed_results[-1]['tier'] = 'RELAXED'

    # === BROAD tier: one mode is pure healing, or heal is clearly dominant ===
    # Allowed additions:
    #   - modal "choose" where one option is pure heal
    # But still exclude cards with: damage, threat, ready, draw, search, etc.
    # in the heal option
    broad_extra_bad = [
        has_damage, has_threat, has_ready, has_draw, has_search,
        has_conditional, has_each_player, has_discard_cost, has_exhaust,
        has_tokens, has_return, has_conditional_outcome, has_multi_each,
        has_max_1, has_shuffle, has_arrow_cost, has_alliance, has_teamup,
        has_unit_cost, has_resource_req, has_rec_variable,
        has_response_interrupt, has_attack_tag, has_hero_specific,
        has_encounter_deck, has_posse, has_social, has_heals_enemy,
        has_stat_boost, has_villain_stage, has_external_scaling,
    ]
    if not any(broad_extra_bad):
        broad_results.append(card_info.copy())
        broad_results[-1]['tier'] = 'BROAD'


# =====================================================================
# Print results
# =====================================================================

def print_analysis(title, results_list):
    print('=' * 80)
    print(title)
    print('=' * 80)
    print(f'Events mentioning heal: {len(healing_events)}')
    print(f'Qualifying cards: {len(results_list)}')
    print()

    if not results_list:
        print('  No qualifying cards.')
        print()
        return

    rdf = pd.DataFrame(results_list)

    print('-' * 80)
    print('QUALIFYING CARDS:')
    print('-' * 80)
    for _, r in rdf.iterrows():
        text_clean = r['text'].replace('\n', ' | ')
        flags = ', '.join(r['reasons']) if r['reasons'] else 'none (pure heal)'
        print(f'  {r["name"]}')
        print(f'    Code: {r["code"]}  |  Cost: {r["cost"]}  |  ER: {r["er"]}  |  '
              f'Heal: {r["heal_amount"]}  |  ER/Heal: {r["er_per_heal"]}')
        print(f'    Flags: {flags}')
        print(f'    Text: {text_clean}')
        print()

    total_er = rdf['er'].sum()
    total_heal = rdf['heal_amount'].sum()
    weighted_avg = total_er / total_heal
    simple_mean = rdf['er_per_heal'].mean()
    median_val = rdf['er_per_heal'].median()

    print('SUMMARY STATISTICS')
    print('-' * 80)
    print(f'  Cards:             {len(rdf)}')
    print(f'  Total ER:          {total_er}')
    print(f'  Total Healing:     {total_heal}')
    print(f'  Weighted ER/heal:  {weighted_avg:.3f}')
    print(f'  Simple mean:       {simple_mean:.3f}')
    print(f'  Median:            {median_val:.3f}')
    print(f'  Min:               {rdf["er_per_heal"].min():.3f}')
    print(f'  Max:               {rdf["er_per_heal"].max():.3f}')
    print()

    print('BY COST TIER:')
    print('-' * 80)
    for c in sorted(rdf['cost'].unique()):
        t = rdf[rdf['cost'] == c]
        tw = t['er'].sum() / t['heal_amount'].sum()
        print(f'  Cost {c} (ER={c+1}): {len(t)} card(s) | Weighted ER/heal: {tw:.3f}')
        print(f'    {", ".join(t["name"].tolist())}')
        print()

    print('BY ER/HEAL VALUE:')
    print('-' * 80)
    for erh in sorted(rdf['er_per_heal'].unique()):
        cards = rdf[rdf['er_per_heal'] == erh]
        print(f'  ER/Heal = {erh:.3f}: {", ".join(cards["name"].tolist())}')
    print()
    print()


print_analysis('TIER 1: STRICT - Pure Heal Only', strict_results)
print_analysis('TIER 2: RELAXED - Heal + Minor Riders (trait req, distributable, optional status)', relaxed_results)
print_analysis('TIER 3: BROAD - Includes Modal Heal Options', broad_results)

# Excluded cards
print('=' * 80)
print('EXCLUDED CARDS:')
print('=' * 80)
included_names = {r['name'] for r in broad_results}
for c in all_classified:
    if c['name'] not in included_names:
        text_short = c['text'].replace('\n', ' | ')[:140]
        print(f'  {c["name"]} (cost={c["cost"]})')
        print(f'    Reasons: {", ".join(c["reasons"])}')
        print(f'    Text: {text_short}')
        print()

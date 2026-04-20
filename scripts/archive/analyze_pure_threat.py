"""
Analyze Marvel Champions events that ONLY remove threat to derive ER per point of threat removal.

Methodology:
1. Load card data from raw_cards.parquet
2. Filter to player events (type_code == "event")
3. Filter to events that remove threat but do NOTHING else (pure threat removal)
4. ER = printed cost + 1 (the card itself)
5. Compute ER per point of threat removed
"""

import pandas as pd
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

df = pd.read_parquet('data/processed/raw_cards.parquet')
events = df[df['type_code'] == 'event'].copy()
events['text'] = events['text'].fillna('')
events['traits'] = events['traits'].fillna('')
events['cost'] = events['cost'].fillna(-1)


def extract_threat_amounts(text):
    """Extract all 'remove N threat' patterns and return list of amounts."""
    # Match "remove 3 threat", "remove 3[per_hero] threat", "remove a total of 3 threat", etc.
    matches = re.findall(r'remove\s+(?:a\s+total\s+of\s+)?(\d+)\s*\[?[\w]*\]?\s*threat', text, re.IGNORECASE)
    return [int(m) for m in matches] if matches else []


def should_exclude(text, traits):
    """Return reason for exclusion, or None if card qualifies as pure threat removal."""
    text_lower = text.lower()
    traits_lower = traits.lower()

    # --- Exclude events that deal damage ---
    if re.search(r'deal\s+\d+\s+damage', text_lower):
        return "deals damage"

    # --- Exclude events with status effects ---
    for status in ['stun', 'confuse', 'tough']:
        if re.search(r'\b' + status + r'\b', text_lower):
            return f"has {status}"

    # --- Exclude events that heal ---
    if re.search(r'\bheal\b', text_lower):
        return "heals"

    # --- Exclude events that draw cards ---
    if re.search(r'\bdraw\b', text_lower):
        return "draws cards"

    # --- Exclude events that search deck ---
    if re.search(r'search\b', text_lower):
        return "searches"

    # --- Exclude events that ready ---
    if re.search(r'\bready\b', text_lower):
        return "readies"

    # --- Exclude events that create/put minions ---
    if re.search(r'put.*into\s+play.*minion|minion.*into\s+play', text_lower):
        return "creates minions"

    # --- Exclude conditional threat triggers (if X, remove Y threat) ---
    if re.search(r'if\s+.*remove\s+\d+\s+threat', text_lower):
        return "conditional threat trigger"

    # --- Exclude per-player scaling ---
    if re.search(r'\[per_hero\]|each\s+player', text_lower):
        return "per-player scaling"

    # --- Exclude AOE (each scheme removes independently, each chosen scheme) ---
    # But allow "from among schemes" which is just distributing a fixed total
    if re.search(r'from\s+each\s+scheme|each\s+chosen\s+scheme', text_lower):
        return "AOE threat removal"

    # --- Exclude overkill/piercing ---
    if re.search(r'\boverkill\b|\bpiercing\b', text_lower):
        return "overkill/piercing"

    # --- Exclude trait-restricted events ---
    trait_restrictions = [
        'aerial', 'x-men', 'mystic', 'spy', 'thief', 'psionic',
        'unleashed', 's.h.i.e.l.d.', 'avenger', 'guardian',
        'tiny', 'giant', 'drone', 'mutant',
    ]
    for trait in trait_restrictions:
        if re.search(r'play\s+only\s+if.*' + re.escape(trait), text_lower):
            return f"restricted to {trait}"
        if re.search(r'if\s+you\s+(?:are|have\s+the)\s+.*' + re.escape(trait), text_lower):
            return f"restricted to {trait}"

    # --- Exclude "choose one" ---
    if re.search(r'choose\s+one', text_lower):
        return "choose one"

    # --- Exclude multi-choice bullet effects ---
    if re.search(r'choose(?:\s+two)?\s*:', text_lower):
        return "choose effect"
    if re.search(r'choose:\s*$', text_lower, re.MULTILINE):
        return "choose effect"

    # --- Exclude exhaust/discard costs ---
    if re.search(r'exhaust\s+your\s+hero|discard.*from\s+your\s+hand', text_lower):
        return "exhaust/discard cost"

    # --- Exclude events that trigger Special abilities ---
    if re.search(r'resolve\s+(?:the\s+|its\s+).*special', text_lower):
        return "triggers special ability"

    # --- Exclude team-up cards ---
    if re.search(r'team-up', text_lower):
        return "team-up card"

    # --- Exclude events that exhaust characters as cost ---
    if re.search(r'exhaust\s+an?\s+\[\[', text_lower):
        return "exhausts character as cost"

    # --- Exclude alliance cards ---
    if re.search(r'\balliance\b', text_lower):
        return "alliance card"

    # --- Exclude events that place threat ---
    if re.search(r'place.*threat', text_lower):
        return "places threat"

    # --- Exclude events that take damage as cost ---
    if re.search(r'take\s+\d+\s+damage', text_lower):
        return "takes damage as cost"

    # --- Exclude events that remove counters/status ---
    if re.search(r'remove.*counter|remove\s+a\s+status', text_lower):
        return "removes counter/status"

    # --- Exclude events that return cards to hand ---
    if re.search(r'add\s+it\s+to\s+your\s+hand|return.*to\s+your\s+hand|return\s+this\s+card', text_lower):
        return "returns card to hand"

    # --- Exclude events with "for each" scaling on threat ---
    if re.search(r'for\s+each.*remove.*threat|remove.*threat.*for\s+each', text_lower):
        return "scales with for-each"

    # --- Exclude events that change form ---
    if re.search(r'change\s+(?:to\s+)?form', text_lower):
        return "changes form"

    # --- Exclude events that place progress counters ---
    if re.search(r'place.*progress', text_lower):
        return "places progress counters"

    # --- Exclude variable additional threat ---
    if re.search(r'additional\s+threat|more\s+threat', text_lower):
        return "variable additional threat"

    # --- Exclude damage prevention ---
    if re.search(r'prevent', text_lower):
        return "prevents damage"

    # --- Exclude deck discard costs ---
    if re.search(r'discard.*from.*(?:deck|top\s+of)', text_lower):
        return "deck discard cost"

    # --- Exclude response/trigger-based threat removal ---
    if re.search(r'<b>.*response.*</b>.*remove\s+\d+\s+threat', text_lower):
        return "conditional response trigger"
    if re.search(r'after\s+you\s+.*remove\s+\d+\s+threat', text_lower):
        return "response-based threat removal"

    # --- Exclude conditional on clearing scheme ---
    if re.search(r'if\s+this\s+removes\s+the\s+last\s+threat', text_lower):
        return "conditional on clearing scheme"

    # --- Exclude encounter deck manipulation ---
    if re.search(r'look\s+at\s+the\s+top\s+card\s+of\s+(?:the\s+)?(?:encounter\s+)?deck', text_lower):
        return "manipulates encounter deck"

    # --- Exclude unique / max 1 per deck ---
    if re.search(r'max\s+1\s+per\s+deck', text_lower):
        return "unique/max 1 per deck"

    # --- Exclude hand discard costs ---
    if re.search(r'discard\s+up\s+to\s+\d+\s+cards\s+from\s+your\s+hand', text_lower):
        return "hand discard cost"

    # --- Exclude specific upgrade counter requirements ---
    if re.search(r'remove\s+\d+\s+ammo\s+counter', text_lower):
        return "requires specific upgrade counter"

    # --- Exclude Unit Cost mechanic ---
    if re.search(r'unit\s+cost', text_lower):
        return "unit cost mechanic"

    # --- Exclude multi-effect bullet points ---
    bullet_char = '\u2022'  # bullet
    if bullet_char in text:
        sections = text.split(bullet_char)
        if len(sections) > 1:
            for section in sections[1:]:
                if re.search(r'deal|damage|heal|draw|stun|confuse|tough|ready|search', section, re.IGNORECASE):
                    return "multi-effect bullet points"

    # --- Exclude resource-conditional threat boosts ---
    if re.search(r'\(\d+\s+threat\s+instead\s+if', text_lower):
        return "resource-conditional threat boost"

    # --- Exclude events where villain attacks you as side effect ---
    if re.search(r'the\s+villain\s+attacks\s+you', text_lower):
        return "villain attacks you as side effect"

    # --- Exclude events requiring specific upgrade exhaustion ---
    if re.search(r'exhaust\s+\w+\'s\s+\w+', text_lower):
        return "requires specific upgrade exhaustion"

    # --- Exclude form-restricted events (play only if in X form) ---
    if re.search(r'play\s+only\s+if.*(?:form|mass\s+form)', text_lower):
        return "form-restricted"

    # --- Exclude events that change hero form ---
    if re.search(r'change\s+to\s+\w+\s+(?:energy\s+)?form', text_lower):
        return "changes hero form"

    # --- Exclude events with hero-specific conditional abilities ---
    if re.search(r"resolve\s+\w+[-\s]\w+'s\s+.*ability", text_lower):
        return "hero-specific ability trigger"

    # --- Exclude events with variable cost reduction ---
    if re.search(r'reduce\s+the\s+cost', text_lower):
        return "variable cost reduction"

    # --- Exclude events with special resource rules ---
    if re.search(r'double\s+the\s+number', text_lower):
        return "special resource rules"

    # --- Exclude events that attach cards to enemies ---
    if re.search(r'attach\s+a?\s*(?:set-aside\s+)?(?:copy\s+of\s+)?\w+', text_lower):
        return "attaches card to enemy"

    # --- Exclude non-standard trigger events (encounter deck shuffle, when revealed) ---
    if re.search(r'shuffle\s+this\s+card\s+into\s+the\s+encounter', text_lower):
        return "encounter deck mechanic"

    # --- Exclude events with hero-specific conditional text (if you are X, ...) ---
    if re.search(r'if\s+you\s+are\s+\w+,', text_lower):
        return "hero-specific conditional"

    return None


# Process events
print("=" * 100)
print("PURE THREAT REMOVAL EVENT ANALYSIS")
print("=" * 100)

candidates = []
excluded = []

for _, row in events.iterrows():
    text = row['text']
    name = row['name']
    code = row['code']
    cost = row['cost']
    traits = row.get('traits', '')

    # Must have "remove N threat" with a specific number
    amounts = extract_threat_amounts(text)
    if not amounts:
        continue

    # Skip events with cost < 0 or NaN
    if pd.isna(cost) or cost < 0:
        continue

    # Check exclusions
    reason = should_exclude(text, traits)
    if reason:
        excluded.append((name, code, cost, reason, text[:120]))
        continue

    # Use the first (primary) threat amount found
    base_amount = amounts[0]

    er = cost + 1
    er_per_threat = er / base_amount if base_amount > 0 else float('inf')

    candidates.append({
        'name': name,
        'code': code,
        'cost': int(cost),
        'er': er,
        'threat_amount': base_amount,
        'er_per_threat': round(er_per_threat, 4),
        'traits': traits,
        'text': text
    })

# Remove duplicates by name (some cards have multiple printings/codes like Flash of Light)
seen = set()
unique_candidates = []
for c in candidates:
    if c['name'] not in seen:
        seen.add(c['name'])
        unique_candidates.append(c)

cands = pd.DataFrame(unique_candidates)

threat_events_count = len(events[events['text'].str.contains(r'remove\s+\d+\s+threat', case=False, na=False)])

print(f"\nTotal events examined: {len(events)}")
print(f"Events with 'remove N threat' (fixed number): {threat_events_count}")
print(f"Candidates after strict filtering: {len(cands)}")

print("\n" + "=" * 100)
print("EXCLUDED EVENTS (with reasons):")
print("=" * 100)
for name, code, cost, reason, text_preview in sorted(excluded, key=lambda x: x[0]):
    print(f"  {name} ({code}) cost={cost}: {reason}")

print("\n" + "=" * 100)
print("QUALIFYING PURE THREAT REMOVAL EVENTS:")
print("=" * 100)
header = f"{'Name':<35} {'Code':<10} {'Cost':>4} {'ER':>4} {'Threat':>6} {'ER/T':>7}  Traits"
print(header)
print("-" * len(header))

for _, row in cands.sort_values('er_per_threat').iterrows():
    print(f"{row['name']:<35} {row['code']:<10} {row['cost']:>4} {row['er']:>4} {row['threat_amount']:>6} {row['er_per_threat']:>7.4f}  {row['traits']}")

print("\n" + "=" * 100)
print("SUMMARY STATISTICS:")
print("=" * 100)

if len(cands) > 0:
    total_er = cands['er'].sum()
    total_threat = cands['threat_amount'].sum()
    weighted_avg = total_er / total_threat

    simple_mean = cands['er_per_threat'].mean()
    median_val = cands['er_per_threat'].median()
    std_val = cands['er_per_threat'].std()

    print(f"\nNumber of qualifying cards: {len(cands)}")
    print(f"Total ER across all cards:   {total_er}")
    print(f"Total threat across cards:   {total_threat}")
    print(f"\nWeighted Average ER/Threat (total ER / total threat): {weighted_avg:.4f}")
    print(f"Simple Mean ER/Threat:                               {simple_mean:.4f}")
    print(f"Median ER/Threat:                                    {median_val:.4f}")
    print(f"Std Dev ER/Threat:                                   {std_val:.4f}")
    print(f"Min ER/Threat:                                       {cands['er_per_threat'].min():.4f}")
    print(f"Max ER/Threat:                                       {cands['er_per_threat'].max():.4f}")

    print("\n" + "=" * 100)
    print("BREAKDOWN BY COST TIER:")
    print("=" * 100)
    for cost_tier in sorted(cands['cost'].unique()):
        tier = cands[cands['cost'] == cost_tier]
        tier_total_er = tier['er'].sum()
        tier_total_threat = tier['threat_amount'].sum()
        tier_weighted = tier_total_er / tier_total_threat if tier_total_threat > 0 else 0
        print(f"\nCost {cost_tier} ({len(tier)} cards):")
        print(f"  ER range: {tier['er'].min()}-{tier['er'].max()}")
        print(f"  Threat range: {tier['threat_amount'].min()}-{tier['threat_amount'].max()}")
        print(f"  Weighted avg ER/Threat: {tier_weighted:.4f}")
        print(f"  Simple mean ER/Threat:  {tier['er_per_threat'].mean():.4f}")
        print(f"  Median ER/Threat:       {tier['er_per_threat'].median():.4f}")
        for _, r in tier.sort_values('er_per_threat').iterrows():
            print(f"    {r['name']:<35} ER={r['er']}  Threat={r['threat_amount']}  ER/T={r['er_per_threat']:.4f}")

    print("\n" + "=" * 100)
    print("FINAL ANSWER:")
    print("=" * 100)
    print(f"\n  >>> ER per point of threat removal (weighted average): {weighted_avg:.4f} <<<")
    print(f"  >>> ER per point of threat removal (simple mean):      {simple_mean:.4f} <<<")
    print(f"  >>> ER per point of threat removal (median):           {median_val:.4f} <<<")

    print("\n\nFor reference, the ER model in CLAUDE.md states: 1 Threat Removal = 1.000 ER")

# Print full text of qualifying cards for verification
print("\n" + "=" * 100)
print("FULL TEXT OF QUALIFYING CARDS (for verification):")
print("=" * 100)
for _, row in cands.sort_values('er_per_threat').iterrows():
    print(f"\n--- {row['name']} ({row['code']}) cost={row['cost']} ER={row['er']} threat={row['threat_amount']} ER/T={row['er_per_threat']} ---")
    print(row['text'])

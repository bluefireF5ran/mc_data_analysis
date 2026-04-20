# Quick Reference: ER Model & Card Valuation

## ⚡ Core Concepts (2025-04-15)

### Effective Resources (ER)
```python
ER = Printed Cost + 1  # Always include the card itself
```

**Example**: 3-cost card = 4 ER total

### Villain Statistics (Expert Mode)
```python
Average ATK: 3.29  # Use this, not 2.93
Average SCH: 1.13  # Use this, not 0.84
Total Villains: 56
```

**File**: `data/processed/villain_stats_corrected.csv`

### Augment Calculation Rules

```python
# Rule 1: Direct boost icons
augment = boost_icons  # Each icon = 1.0

# Rule 2: Minion creation
augment = minion_count * 1.0  # (1 ATK × 0.7) + (1 SCH × 0.3) = 1.0

# Rule 3: Player harm (exhaust hero)
augment = 1.0  # (1 ATK × 0.7) + (1 SCH × 0.3) = 1.0

# Rule 4: Villain healing
augment = heal_amount * 0.5

# Rule 5: Everything else
augment = 0.0
```

### ER Values

```python
1 Damage = 1.333 ER
1 Threat Removal = 1.000 ER
1 Block = 1.000 ER

Prevent 1 villain attack (3.29 DMG) = 3.29 ER
Deal 1 villain attack worth (3.29 DMG) = 4.38 ER
Remove 1 full scheme (2.0 THW) = 2.00 ER
```

## 🔧 Common Tasks

### Parse Boost Effects

```python
# Check for boost section
if '[star] <b>Boost</b>:' in text:
    boost_section = text.split('[star] <b>Boost</b>:')[1]
    
    # Minion creation
    if re.search(r'put into play engaged with you', boost_section):
        minion_count = 1
        augment = minion_count * 1.0
    
    # Player harm
    if 'exhaust your hero' in boost_section:
        augment = 1.0
    
    # Villain healing
    heal_match = re.search(r'heals? (\d+) damage', boost_section)
    if heal_match:
        heal_amount = int(heal_match.group(1))
        augment = heal_amount * 0.5
```

### Expand Card Quantities

```python
# WRONG: Count unique cards
card_count = len(cards)  # ❌

# RIGHT: Expand by quantity
all_individual_cards = []
for card in cards:
    quantity = card.get('quantity', 1)
    for i in range(quantity):
        all_individual_cards.append(card)  # ✅
```

### Calculate Card Efficiency

```python
# Step 1: Calculate ER
er = card['cost'] + 1

# Step 2: Calculate value
if 'damage' in card:
    value = card['damage'] / 1.333  # Convert to ER
elif 'block' in card:
    value = card['block'] / 1.000  # Convert to ER

# Step 3: Calculate efficiency
efficiency = value / er
```

## ✅ Verification Sets

Use these to verify parsing logic:

| Set | Cards | Augment | Avg/Card |
|-----|-------|---------|----------|
| Rhino | 17 | 19.0 | 1.118 |
| Klaw | 16 | 23.0 | 1.438 |
| Ultron | 19 | 28.0 | 1.474 |

**Command**:
```bash
python3 scripts/encounter_sets_comprehensive.py
```

## 📁 Key Files

**Analysis Data**:
- `villain_stats_corrected.csv` - Always use this
- `encounter_sets_comprehensive.json` - Verified augment data
- `final_er_model_corrected.json` - ER contextual values

**Scripts**:
- `encounter_sets_comprehensive.py` - Encounter set analysis
- `villain_deck_analyzer_fixed.py` - Villain statistics
- `final_er_model.py` - ER model calculations

**Documentation**:
- `CLAUDE.md` - Complete project documentation
- `CORRECTED_SYSTEM_SUMMARY.md` - System overview
- `MEMORY_ER_Model_Corrections.md` - Session learnings

## 🚨 Common Mistakes

### ❌ Wrong
```python
# Counting unique cards
card_count = len(set([c['name'] for c in cards]))

# Using printed cost instead of ER
efficiency = damage / cost  # Missing +1

# Missing combined effects
if boost_icons > 0:
    return boost_icons  # Missing boost effects!
```

### ✅ Right
```python
# Expanding by quantity
all_cards = []
for card in cards:
    all_cards.extend([card] * card['quantity'])

# Using ER
efficiency = damage / (cost + 1)

# Combining effects
total = boost_icons + analyze_boost_effects()
```

## 🔄 System Evolution

**Version 1** (Basic): 2.15 ATK, 2.00 SCH
**Version 2** (Incorrect): 2.93 ATK, 0.84 SCH  
**Version 3** (CORRECTED): 3.29 ATK, 1.13 SCH ✅

**Key Corrections**:
1. ER = cost + 1 (not just cost)
2. Expand by quantity (not unique cards)
3. Parse boost effects comprehensively
4. Combine icons + effects (not mutually exclusive)

---

**Status**: ✅ VERIFIED AND CORRECTED (2025-04-15)
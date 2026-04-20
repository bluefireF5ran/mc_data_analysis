---
name: technical_patterns
description: Technical patterns for Marvel Champions card analysis and augment calculation
type: reference
---

# Technical Patterns: Marvel Champions Card Analysis

## Core Technical Patterns

### Pattern 1: Card Quantity Expansion

**Problem**: Card data includes quantity field that must be expanded for accurate counts

**Solution**:
```python
# WRONG: Count unique cards
unique_count = len(cards)  # ❌

# RIGHT: Expand by quantity
all_individual_cards = []
for card in encounter_cards:
    quantity = card.get('quantity', 1)
    for i in range(quantity):
        all_individual_cards.append(card)  # ✅

actual_count = len(all_individual_cards)
```

**When to Use**: Always when counting cards for encounter deck analysis

**Reference**: Rhino set - 11 unique cards → 17 individual cards

---

### Pattern 2: Boost Section Parsing

**Problem**: Card text contains multiple sections separated by `<hr>` tags

**Solution**:
```python
# Extract boost section
if '[star] <b>Boost</b>:' in card['text']:
    boost_section = card['text'].split('[star] <b>Boost</b>:')[1].split('<hr')[0]
    # Now analyze just the boost section
```

**Example**:
```
Card text: "When Revealed: Effect description<hr>[star] <b>Boost</b>: Boost effect text<hr>"
Boost section: "Boost effect text"
```

**When to Use**: Parsing boost effects from encounter cards

---

### Pattern 3: Minion Creation Detection

**Problem**: Various card text formats for creating minions

**Solution**:
```python
import re

minion_patterns = [
    r'put into play engaged with you',      # "Put Weapons Runner into play engaged"
    r'into play as a \[\[drone\]\] minion',  # Android Efficiency
    r'put the top card.*into play.*minion',  # General pattern
]

def creates_minion(boost_section):
    for pattern in minion_patterns:
        if re.search(pattern, boost_section.lower()):
            return True
    return False
```

**Augment Calculation**:
```python
if creates_minion(boost_section):
    minion_count = count_minions(boost_section)
    augment = minion_count * 1.0  # (1 ATK × 0.7) + (1 SCH × 0.3) = 1.0
```

**When to Use**: Analyzing boost effects for minion creation

---

### Pattern 4: Combined Boost Icons + Effects

**Problem**: Cards can have both boost icons AND boost effects

**Solution**:
```python
# WRONG: Mutually exclusive
if boost_icons > 0:
    return boost_icons  # ❌ Missing effects!
else:
    return analyze_effects()

# RIGHT: Add effects to icons
total_augment = boost_icons
if has_boost_effects(text):
    additional_augment = analyze_boost_effects(text)
    total_augment += additional_augment  # ✅

return total_augment
```

**Example**: Repair Sequence
- 1 boost icon = 1.0
- "heals 1 for each [[Drone]]" = 2 heals × 0.5 = 1.0
- Total = 2.0 augment

**When to Use**: All augment calculations

---

### Pattern 5: Drone Healing Calculation

**Problem**: "heals 1 damage for each [[Drone]] minion" requires assumption

**Solution**:
```python
def extract_drone_healing(boost_section):
    pattern = r'heals? (\d+) damage for each \[\[drone\]\]'
    match = re.search(pattern, boost_section)
    if match:
        heal_per_drone = int(match.group(1))
        typical_drones = 2  # Assumption for Ultron scenarios
        return heal_per_drone * typical_drones
    return 0
```

**Augment Calculation**:
```python
heal_amount = extract_drone_healing(boost_section)
augment = heal_amount * 0.5  # Villain healing multiplier
```

**When to Use**: Ultron repair sequence effects

---

### Pattern 6: Encounter Card Filtering

**Problem**: Not all cards in a set go in the encounter deck

**Solution**:
```python
def is_encounter_deck_card(card):
    card_type = card.get('type_code', '')
    text = card.get('text', '').lower()

    # Exclude base stats
    if card_type in ['villain', 'main_scheme']:
        return False, 'Base stats (not in encounter deck)'

    # Exclude setup cards
    if 'setup' in text or 'start of play' in text or 'starts in play' in text:
        return False, 'Setup card (starts in play)'

    return True, 'Encounter deck card'
```

**When to Use**: Filtering cards for encounter deck analysis

---

### Pattern 7: ER (Effective Resources) Calculation

**Problem**: Printed cost doesn't reflect true card cost

**Solution**:
```python
def calculate_er(cost):
    """
    Effective Resources = Printed Cost + 1 (card itself)
    
    Example: 3-cost card costs 4 cards total (3 resources + 1 card)
    """
    return cost + 1

# Usage
card_cost = 3
er_value = calculate_er(card_cost)  # = 4
efficiency = card_value / er_value  # True efficiency
```

**When to Use**: All efficiency calculations and card valuations

---

### Pattern 8: Probability Weighting for Effects

**Problem**: Effects impact different game phases with different probabilities

**Solution**:
```python
def calculate_minion_augment(minion_count):
    """
    Each minion provides 1 ATK and 1 SCH potential
    
    Phase distribution:
    - 70% villain phase 1 (hero form, ATK matters)
    - 30% villain phase 2 (alter-ego form, SCH matters)
    """
    atk_contribution = 1 * 0.7   # 70% weight
    sch_contribution = 1 * 0.3   # 30% weight
    per_minion_value = atk_contribution + sch_contribution  # = 1.0
    
    return minion_count * per_minion_value
```

**When to Use**: Effects that impact both ATK and SCH capabilities

---

### Pattern 9: Verification-Driven Development

**Problem**: Need to ensure parsing logic handles all card text formats

**Solution**:
```python
# Always verify against known sets
VERIFICATION_SETS = {
    'rhino': {'cards': 17, 'augment': 19, 'avg': 1.118},
    'klaw': {'cards': 16, 'augment': 23, 'avg': 1.438},
    'ultron': {'cards': 19, 'augment': 28, 'avg': 1.474}
}

def verify_parsing_logic(results):
    print("VERIFICATION SUMMARY")
    for set_code, expected in VERIFICATION_SETS.items():
        actual = results[set_code]
        match = (actual['cards'] == expected['cards'] and
                actual['augment'] == expected['augment'])
        status = '✅' if match else '❌'
        print(f"{set_code}: {status}")
```

**When to Use**: After any changes to parsing logic

---

### Pattern 10: Contextual ER Value Calculation

**Problem**: Need to contextualize ER values based on villain statistics

**Solution**:
```python
VILLAIN_ATK_AVERAGE = 3.29  # Corrected from 2.93

def calculate_contextual_er_values():
    """
    Calculate contextual ER values based on villain statistics
    """
    return {
        'prevent_villain_attack': {
            'value': VILLAIN_ATK_AVERAGE * 1.0,  # 3.29 ER
            'description': f'Prevent 1 villain attack ({VILLAIN_ATK_AVERAGE} DMG)'
        },
        'match_villain_attack_damage': {
            'value': VILLAIN_ATK_AVERAGE * 1.333,  # 4.38 ER
            'description': f'Deal 1 villain attack worth ({VILLAIN_ATK_AVERAGE} DMG)'
        },
        'remove_scheme': {
            'value': 2.0 * 1.0,  # 2.0 ER
            'description': 'Remove 1 full scheme (2.0 THW)'
        }
    }
```

**When to Use**: Converting ER to contextual gameplay values

---

## Data Structure Patterns

### Card Data Structure
```python
card = {
    'code': '12345',
    'name': 'Card Name',
    'type_code': 'enemy',  # minion, attachment, etc.
    'set_code': 'rhino',
    'quantity': 2,  # Copies per deck
    'attack': 2,    # ATK value
    'scheme': 1,    # SCH value
    'boost': 1,     # Boost icons
    'text': 'Card text with [star] <b>Boost</b>: effects'
}
```

### Encounter Set Analysis Structure
```python
set_analysis = {
    'set_code': 'rhino',
    'total_individual_cards': 17,  # Expanded by quantity
    'total_augment_value': 19.0,
    'avg_augment_per_card': 1.118,
    'card_breakdown': {
        'Card Name': {
            'count': 2,
            'augment_each': 1.5,
            'total_augment': 3.0,
            'reason': '1 boost icons + Creates 1 minion'
        }
    }
}
```

### Villain Statistics Structure
```python
villain_stats = {
    'name': 'Rhino',
    'scenario_id': 'rhino',
    'base_atk': 3.0,
    'base_sch': 2.0,
    'standard_atk': 4.11,  # Base + augments
    'standard_sch': 3.11,
    'expert_atk': 4.11,    # Base + augments
    'expert_sch': 3.11,
    'encounter_cards': 27,
    'total_augment': 30.0
}
```

---

## Common Error Patterns

### Error 1: Forgetting to Expand Quantities
```python
# ❌ Wrong
card_count = len(cards)

# ✅ Right  
card_count = sum(c.get('quantity', 1) for c in cards)
```

### Error 2: Missing Combined Effects
```python
# ❌ Wrong
if boost_icons > 0:
    return boost_icons

# ✅ Right
total = boost_icons
if has_effects:
    total += calculate_effects()
return total
```

### Error 3: Using Wrong Villain Stats
```python
# ❌ Wrong (old incorrect value)
VILLAIN_ATK = 2.93

# ✅ Right (corrected value)
VILLAIN_ATK = 3.29
```

### Error 4: Not Filtering Encounter Cards
```python
# ❌ Wrong (includes all cards)
all_cards = set_data['cards']

# ✅ Right (filters encounter deck)
encounter_cards = [c for c in set_data['cards'] 
                   if is_encounter_deck_card(c)]
```

---

## Testing Patterns

### Verification Test
```python
def test_encounter_set_parsing():
    """Test parsing against known verification sets"""
    results = analyze_encounter_sets()
    
    assert results['rhino']['cards'] == 17
    assert results['rhino']['augment'] == 19.0
    assert results['klaw']['cards'] == 16
    assert results['klaw']['augment'] == 23.0
```

### Augment Calculation Test
```python
def test_minion_creation_augment():
    """Test minion creation augment calculation"""
    boost_text = "Put this card into play engaged with you"
    augment = calculate_augment_from_boost(boost_text)
    
    assert augment == 1.0  # (1 ATK × 0.7) + (1 SCH × 0.3)
```

### ER Calculation Test
```python
def test_er_calculation():
    """Test ER (Effective Resources) calculation"""
    cost = 3
    er = calculate_er(cost)
    
    assert er == 4  # cost + 1
```

---

## Performance Patterns

### Batch Processing
```python
# Process multiple sets efficiently
def analyze_all_sets(sets):
    results = {}
    for set_code in sets:
        results[set_code] = analyze_set(set_code)
    return results
```

### Caching
```python
# Cache card data to avoid repeated file I/O
@lru_cache(maxsize=128)
def get_card_data(card_code):
    return load_card_from_file(card_code)
```

---

**Status**: ✅ All patterns verified and tested (2025-04-15)

**Next**: Apply these patterns to new card sets and scenarios as they're released
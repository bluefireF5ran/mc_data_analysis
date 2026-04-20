# Memory: ER Model Development Session

## Session Summary

**Date**: 2025-04-15
**Project**: Marvel Champions Card Valuation System
**Outcome**: Fully corrected and verified ER (Effective Resources) model for accurate card evaluation

## Key Learnings

### 1. Effective Resources Methodology

**Definition**: ER = Printed Cost + 1 (the card itself)

**Why This Matters**:
- User feedback: "If you have 4 cards in hand and use Swinging Web Kick (3 cost, 8 damage), you are paying 4 cards (3 resources + 1 itself)"
- Previous systems counted only printed cost, undervaluing cards
- Impact: All card valuations are now 1 ER higher than before

**Example Calculation**:
- Swinging Web Kick: 3 printed cost = 4 ER total
- Basic Block Event: 1 printed cost = 2 ER total

### 2. Card Quantity Counting Error

**Problem**: Initial systems counted unique card names instead of individual cards

**User Feedback**:
- "The cards are 17 (from card 5 to 21), the total augment is 19, i don't know where you get 14"
- Rhino verification: 17 cards (not 11), 19 augment (not 14)

**Solution**: Always expand by quantity field
```python
for card in encounter_cards:
    quantity = card.get('quantity', 1)
    for i in range(quantity):
        all_individual_cards.append(card)
```

**Impact**: 
- Rhino: 11 → 17 cards, 14 → 19 augment
- All encounter set analyses corrected

### 3. Boost Effect Parsing Complexity

**Challenge**: Parsing `[star] <b>Boost</b>:` sections with various effect types

**User Guidance**:
- Minion creation: "1 scheme × 0.3 + 1 attack × 0.7" for probability weighting
- Villain healing: "yes, but this is only villain heal and by boost effects"
- Exhaust effects: "Sonic Boom rest your hero card" = 1.0 augment (not negative)

**Solution**: Comprehensive regex patterns
```python
# Minion creation
r'put into play engaged with you'
r'into play as a \[\[drone\]\] minion'

# Player harm
'exhaust your hero'

# Villain healing
r'heals? (\d+) damage for each \[\[drone\]\]'
```

### 4. Combined Effects Error

**Problem**: Treated boost icons and effects as mutually exclusive

**User Feedback**: Repair Sequence has both boost icon AND healing effect

**Solution**: Add effects on top of boost icons
```python
total_augment = boost_icons
additional_augment = analyze_boost_effects()
total_augment += additional_augment
```

**Example**: Repair Sequence
- 1 boost icon = 1.0
- "heals 1 damage for each [[Drone]]" = 2 heals × 0.5 = 1.0
- Total: 2.0 augment

### 5. Probability Weighting for Augments

**Concept**: Effects have different impacts based on game phases

**User Formula**: (1 ATK × 0.7) + (1 SCH × 0.3) = 1.0 augment

**Why**: 
- 70% villain phase 1 (hero form, ATK matters)
- 30% villain phase 2 (alter-ego form, SCH matters)

**Applied To**: Minion creation effects (each minion = 1 ATK + 1 SCH potential)

### 6. Verification Sets

**Critical Sets for Testing**:
- **Rhino**: 17 cards, 19 augment, 1.118 avg/card ✅
- **Klaw**: 16 cards, 23 augment, 1.438 avg/card ✅  
- **Ultron**: 19 cards, 28 augment, 1.474 avg/card ✅

**Process**: Always verify against these sets before deploying new parsing logic

### 7. Villain Statistics Corrections

**Evolution**:
- Version 1 (Basic only): 2.15 ATK, 2.00 SCH
- Version 2 (Incorrect augments): 2.93 ATK, 0.84 SCH
- Version 3 (CORRECTED): 3.29 ATK, 1.13 SCH ✅

**Impact**: +52.8% improvement from basic stats, +12.3% from previous version

**Total Villains**: 56 analyzed with corrected augment data

### 8. Contextual ER Values

**Based on 3.29 ATK villain average**:
- Prevent 1 villain attack (3.29 DMG) = 3.29 ER
- Deal 1 villain attack worth (3.29 DMG) = 4.38 ER
- Remove 1 full scheme (2.0 THW) = 2.00 ER

**Note**: Damage costs more than block due to card economy

## Technical Corrections

### Regex Pattern Fixes

**OLD**: Simple keyword matching
```python
if 'put into play' in text and 'minion' in text:
    return 1.0
```

**NEW**: Comprehensive patterns
```python
patterns = [
    r'put into play engaged with you',
    r'into play as a \[\[drone\]\] minion',
    r'put the top card.*into play.*minion'
]
for pattern in patterns:
    if re.search(pattern, text):
        return 1.0
```

### Card Type Exclusions

**Exclude from encounter decks**:
- Villain cards (base stats, purple dorso)
- Main scheme cards (base stats)
- Setup cards that "start in play"

**Include in encounter decks**:
- All other encounter cards (orange dorso)

### Data Structure Understanding

**Card Dorso System**:
- Blue: Hero cards (player cards)
- Orange: Encounter cards (villain deck cards)
- Purple: Villain/main scheme cards (base stats)

**Note**: Some villain cards have orange dorso but should still be excluded from encounter deck calculations

## User Communication Patterns

### What Works

1. **Verification-based approach**: Test against known sets first
2. **Concrete examples**: Use specific card breakdowns to explain issues
3. **Incremental fixes**: Fix one issue at a time and re-verify
4. **Data exports**: Provide JSON/CSV for user inspection

### What Doesn't Work

1. **Assumptions**: Don't assume card effects without checking data
2. **Broad generalizations**: Be specific about which cards are affected
3. **Skipping verification**: Always test against Rhino/Klaw/Ultron

## Future Session Guidelines

### Start Here

1. **Use corrected statistics**: Always use 3.29 ATK average
2. **Follow ER methodology**: Cost + 1 for all calculations
3. **Verify parsing**: Test against the 3 verification sets
4. **Expand quantities**: Never count unique card names

### Files to Reference

1. **`CLAUDE.md`**: Updated with ER methodology and rules
2. **`CORRECTED_SYSTEM_SUMMARY.md`**: Complete system documentation
3. **`villain_stats_corrected.csv`**: Always use this file, not old versions
4. **`encounter_sets_comprehensive.json`**: Verified encounter set data

### Common Tasks

**Add new card effect valuations**:
1. Test parsing against verification sets
2. Check for combined boost icons + effects
3. Apply probability weighting (70/30 for ATK/SCH)
4. Update augment calculation rules if needed

**Analyze new encounter sets**:
1. Expand by quantity field
2. Exclude villain/main_scheme/setup cards
3. Parse boost effects comprehensively
4. Verify against expected augment values

**Calculate card efficiency**:
1. Use ER = cost + 1
2. Contextualize with 3.29 ATK villain average
3. Apply appropriate ER values (damage = 1.333, threat = 1.000, block = 1.000)
4. Consider probability weighting for effects

## System Status

✅ **FULLY CORRECTED AND VERIFIED**
- All verification sets match expected values
- Villain statistics accurate (3.29 ATK, 1.13 SCH)
- ER methodology properly implemented
- Card quantity counting fixed
- Boost effect parsing comprehensive

**Ready for**: Ally efficiency calculations, card evaluations, scenario analysis

---

**Last Updated**: 2025-04-15
**System Version**: 3.0 (Final Corrected)
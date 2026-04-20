---
name: user_feedback_patterns
description: User communication patterns and feedback style for optimal collaboration
type: feedback
---

# User Feedback Patterns & Collaboration Guide

## Communication Style

### User Preferences

**Direct and Specific**: User provides concrete examples and data points
- Gives specific card names, quantities, and expected values
- Provides verification data (Rhino: 17 cards, 19 augment, 1.118 avg)
- Points to exact files and code sections when issues found

**Data-Driven Decisions**: User values verification over assumptions
- Always wants to see actual card data, not theoretical calculations
- Tests against known sets before accepting new methodology
- Expects concrete evidence for claimed improvements

**Incremental Problem-Solving**: User prefers step-by-step fixes
- Addresses one issue at a time
- Re-verifies after each correction
- Builds complexity gradually after basics are confirmed

### What Works Well

1. **Concrete Examples**
   - Use specific card names and quantities
   - Show actual vs expected values
   - Provide verification data

2. **Verification-Based Approach**
   - Test against known sets (Rhino, Klaw, Ultron)
   - Show before/after comparisons
   - Demonstrate accuracy with real data

3. **Data Exports**
   - Provide JSON/CSV files for inspection
   - Show card breakdowns in analysis
   - Include reasoning in comments

4. **Incremental Progress**
   - Fix one issue, re-verify, then move to next
   - Build complexity gradually
   - Don't try to solve everything at once

## Feedback Examples & Responses

### Example 1: Resource Counting Error

**User Feedback**:
> "I think we're measuring resources wrong i'll give an example...
> if you have 4 cards in hand and use Swinging Web Kick (3 cost, 8 damage), 
> you are paying 4 cards (3 resources + 1 itself)"

**What This Taught Us**:
- User thinks in terms of total cards spent, not printed costs
- ER = cost + 1 is the proper methodology
- Need to account for the card itself in all calculations

**How to Apply**:
- Always use ER methodology for efficiency calculations
- Explain calculations in terms of "total cards spent"
- Show the math: cost + 1 = total ER

### Example 2: Card Quantity Counting Error

**User Feedback**:
> "The cards are 17 (from card 5 to 21), the total augment is 19, 
> i don't know where you get 14"

**What This Taught Us**:
- User knows exact card counts from manual inspection
- System was counting unique card names instead of individual cards
- Need to expand by quantity field for accurate counts

**How to Apply**:
- Always expand by quantity field when counting cards
- Verify against known card counts (Rhino = 17 cards)
- Show individual card breakdowns, not just totals

### Example 3: Probability Weighting for Effects

**User Feedback**:
> "no this is wrong, the augment value will be 1 (1 scheme * 0.3 + 1 attack * 0.7)"

**What This Taught Us**:
- Effects have different impacts based on game phases
- 70% hero form (ATK matters), 30% alter-ego form (SCH matters)
- Need to apply probability weighting to complex effects

**How to Apply**:
- Use 70/30 weighting for effects that impact both ATK and SCH
- Explain the probability logic when presenting calculations
- Show the formula: (1 ATK × 0.7) + (1 SCH × 0.3) = 1.0

### Example 4: Scope Corrections

**User Feedback**:
> "yes, but this is only villain heal and by boost effects"

**What This Taught Us**:
- User provides precise scope corrections when system is too broad
- Need to limit calculations to specific effect types
- Context matters (villain healing ≠ player healing)

**How to Apply**:
- Be precise about which effects to include/exclude
- Ask for clarification when scope is unclear
- Document assumptions clearly

## Response Patterns

### When User Corrects You

**Don't**:
- ❌ Defend the incorrect approach
- ❌ Argue based on theoretical correctness
- ❌ Make assumptions about what user meant

**Do**:
- ✅ Accept the correction immediately
- ✅ Investigate the specific issue
- ✅ Show concrete data from card files
- ✅ Fix the issue and re-verify

**Example Response**:
```
You're right, I was counting unique card names instead of expanding by quantity.
Let me check the actual Rhino set data...

[Show card breakdown]
I can see the issue now. Card X has quantity 2, so it should count as 2 cards.
Let me fix this and re-run the analysis.
```

### When User Asks for Verification

**Don't**:
- ❌ Assume your calculations are correct
- ❌ Just show summary statistics
- ❌ Skip verification steps

**Do**:
- ✅ Test against known sets first
- ✅ Show detailed card breakdowns
- ✅ Demonstrate accuracy with concrete examples

**Example Response**:
```
Let me verify this against the known sets before proceeding:

VERIFICATION SUMMARY:
Rhino: 17 cards, 19 augment, 1.118 avg/card ✅
Klaw: 16 cards, 23 augment, 1.438 avg/card ✅
Ultron: 19 cards, 28 augment, 1.474 avg/card ✅

All verification sets match expected values, so the parsing logic is correct.
```

## Red Flags to Watch For

### Warning Signs

1. **User questions your basic assumptions**
   - "I think we're measuring resources wrong"
   - "i don't know where you get [number]"
   - Response: Stop and verify fundamentals

2. **User provides specific correction data**
   - "The cards are 17, the total augment is 19"
   - Response: Use this as verification target

3. **User gives precise formula corrections**
   - "the augment value will be 1 (1 scheme * 0.3 + 1 attack * 0.7)"
   - Response: Update calculation logic immediately

4. **User clarifies scope limitations**
   - "yes, but this is only villain heal and by boost effects"
   - Response: Narrow scope to match clarification

## Optimal Collaboration Workflow

### Phase 1: Understand Current State
- Ask user for verification data if not provided
- Check against known sets (Rhino, Klaw, Ultron)
- Show current vs expected values

### Phase 2: Identify Root Cause
- Examine actual card data, not assumptions
- Check card quantities, text parsing, calculation logic
- Show specific examples of the issue

### Phase 3: Implement Fix
- Update code with precise corrections
- Don't over-correct or add unnecessary complexity
- Test incrementally

### Phase 4: Verify Results
- Run against verification sets
- Show before/after comparisons
- Confirm all verification targets met

### Phase 5: Document Learning
- Update code comments with reasoning
- Create memory files for future reference
- Note patterns for similar issues

## Communication Tips

### Effective Responses

1. **Be Concrete**
   - Use actual card names and numbers
   - Show specific code sections
   - Provide verification data

2. **Show Your Work**
   - Display card breakdowns
   - Explain calculation steps
   - Include reasoning in comments

3. **Verify Before Claiming**
   - Test against known sets
   - Check edge cases
   - Don't assume correctness

4. **Learn from Corrections**
   - Note patterns in user feedback
   - Update documentation
   - Apply lessons to similar problems

### Phrases to Use

- "Let me check the actual card data..."
- "I can see the issue now..."
- "Let me fix this and re-verify..."
- "Testing against known sets..."
- "Here's the card breakdown..."

## Avoid These Mistakes

### Common Pitfalls

1. **Defending incorrect approaches**
   - ❌ "Theoretically this should work..."
   - ✅ "You're right, let me check the actual data..."

2. **Making assumptions**
   - ❌ "I assume this card has X effect"
   - ✅ "Let me read the actual card text..."

3. **Skipping verification**
   - ❌ "This should be correct now"
   - ✅ "Let me verify against the known sets..."

4. **Over-explaining**
   - ❌ Long theoretical explanations
   - ✅ Concrete examples with data

---

**Summary**: User values concrete data, verification, and incremental problem-solving. Always show actual card data, verify against known sets, and accept corrections graciously. Focus on specific examples rather than theoretical explanations.
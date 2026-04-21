# Rules Extraction Pipeline - Implementation Status Report

## Executive Summary

The pipeline has been implemented and tested, but **the knowledge base is empty** because the Python parsing approach doesn't work with the actual data structure.

## Root Cause

**The Glossary Format Doesn't Contain Procedural Terms**

The extracted_rules_v17.json has two data structures:

1. **`keywords` list (28 entries)**: High-level concept summaries
   - ABILITY, CHARACTER, GUARD, TOUGH, QUICKSTRIKE, etc.
   - These are NOT procedural terms like "ROUND_OVERVIEW", "PLAYER_PHASE"

2. **`sections` list (12 containers)**: Page-level organization
   - GLOSSARY section (192KB): Contains detailed definitions but not procedural terms
   - FAQ section (38KB): Contains edge cases
   - Other sections: Setup, deck customization, card anatomy

**The Problem**: The pipeline expects procedural terms (ROUND_OVERVIEW, PLAYER_PHASE, etc.) but the glossary only contains high-level concept terms.

## What Pass 0 Actually Extracted

After fixing Pass 0 to parse the GLOSSARY section properly:

```
Total entries: 26
All terms extracted:
  ABILITY, CLASSIFICATIONS, COUNTER, DAMAGE, ENEMY, FORCED, GENERATE,
  HEAL, ICONS, IDENTITY, IGNORE, MINION, MODIFIERS, MOVE, OBLIGATION,
  PERMISSIONS, QUICKSTRIKE, RANGED, READY, REC, TIMING, TOUGHNESS,
  TRAITS, TREACHERY, TUCK, UNDEFENDED
```

**Missing**: ROUND_OVERVIEW, PLAYER_PHASE, VILLAIN_PHASE, PLAYER_TURN, ATTACK, DEFEND, PERIL, TEAM_UP, etc.

## Why Python Parsing Fails

1. **No procedural terms exist** in the glossary
2. **Complex formatting**: Terms have mixed markdown, OCR artifacts, and inline notes
3. **Cross-references**: "See also: Ability, Ally, Event" - requires semantic understanding
4. **Procedural rules are embedded**: Round flow is spread across multiple terms

## The Real Solution (LLM-Driven Extraction)

As described in RULES_EXTRACTION_PROMPT_PLAN.md, this is fundamentally an **LLM extraction task**, not a Python parsing task.

**Correct Approach**:
1. Pass 0: Extract the GLOSSARY section text (192KB)
2. Pass 1: Send GLOSSARY text to LLM with prompt to extract round flow
3. Pass 2: Send GLOSSARY text to LLM to enumerate player actions
4. Pass 3-9: Continue with LLM-driven extraction for each domain
5. Pass 10: Synthesize all outputs

## Current Pipeline Status

| Pass | Status | Output | Content |
|------|--------|--------|---------|
| 0 | ✅ Working | 26 entries | Glossary terms (not procedural) |
| 1 | ✅ Working | 0 phases | Looking for terms that don't exist |
| 2 | ✅ Working | 0 actions | Looking for terms that don't exist |
| 3 | ✅ Working | 0 steps | Looking for terms that don't exist |
| 4 | ⚠️ Partial | 4 card types | Hardcoded parsing logic |
| 5 | ⚠️ Partial | 3 keywords | Hardcoded parsing logic |
| 6 | ⚠️ Partial | 2 types | Hardcoded parsing logic |
| 7 | ✅ Working | 2 status, 4 tokens | Hardcoded values |
| 8 | ✅ Working | 0 conditions | Looking for terms that don't exist |
| 9 | ⚠️ Partial | 0 interactions | Hardcoded incorrect rulings |
| 10 | ✅ Working | Knowledge base | Empty/invalid structure |

**Final Knowledge Base**:
- Glossary entries: 26 (high-level concepts only)
- Phases: 0 (expected 3+)
- Keywords: 3 (expected 28)
- Card types: 4 (expected 14+)
- Interactions: 0 (expected 30+)

## What Needs to Happen

### Option 1: LLM-Driven Pipeline (Recommended)

Rewrite all passes to use LLM extraction:

```python
# Example Pass 1
import openai

def extract_round_flow(glossary_text):
    prompt = """
    Extract the complete Marvel Champions round flow as a machine-readable state machine.
    Output JSON with phases and steps.
    """

    response = openai.ChatCompletion.create(
        model="gpt-4",
        messages=[
            {"role": "system", "content": "You are a Marvel Champions rules expert."},
            {"role": "user", "content": prompt + "\n\n" + glossary_text}
        ]
    )

    return json.loads(response.choices[0].message.content)
```

### Option 2: Fix Python Parsing (Not Recommended)

This would require:
1. Parsing the 192KB GLOSSARY text with complex regex
2. Understanding cross-references ("See also: Ability, Ally")
3. Extracting procedural information from concept definitions
4. **This is essentially an LLM task**

## Validation

The test script now validates content, not just existence:
- ✅ Checks non-empty arrays
- ✅ Validates required field values
- ✅ Checks cross-reference integrity
- ❌ Still reports 9/11 failures because content is empty

## Conclusion

**The pipeline is implemented but doesn't work** because the data structure doesn't match the expected format. The RULES_EXTRACTION_PROMPT_PLAN.md correctly identifies this as an LLM-driven extraction task.

**Next Steps**:
1. Set up LLM API integration (OpenAI, Anthropic, etc.)
2. Rewrite passes 1-9 to use LLM extraction
3. Remove hardcoded values and incorrect rulings
4. Run validation to ensure proper extraction

**Estimated Effort**: 4-6 hours to implement LLM-driven pipeline properly.
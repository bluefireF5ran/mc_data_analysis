## Event Card Evaluation - Iteration 1 Report

### Executive Summary
Analyzed 521 event cards in the MC Data Analysis platform. Initial classification reveals 72 cards (13.8%) with suspiciously low scores.

### Current Classification
- GREEN (0.8-4.0 ER/cost ratio): 436 cards (83.5%) ✓
- YELLOW (4.0-7.0 ER/cost ratio): 13 cards (2.5%) ✓
- RED (<0.8 or >7.0 ER/cost ratio): 72 cards (13.8%) ✗

### Key Findings

#### 1. Conditional Hero Form Bonuses (HIGHEST IMPACT)
**Scope:** 100+ events affected
**Pattern:** Cards with "If you are [hero form]" conditions missing value extraction
**Impact:** Reduces scores by 40-60% per card

**Examples:**
- Natural Flight: 1.16 ER (should be ~3.0) - missing Angel form benefit
- Razor Dive: 1.42 ER (should be ~4.5) - missing Archangel overkill/piercing
- Concussive Blast: 1.45 ER (should be ~4.0) - missing resource type bonus

#### 2. Cost-1 Event Valuation
**Scope:** 19 events
**Average ratio:** 0.64 (should be ~2.5)
**Issue:** Missing multi-effect detection (ready+damage, draw+ready, etc.)

#### 3. Zero/Very Low ER Events
**Scope:** 12 events with 0.0-0.7 ER
**Examples:** "I Can Do This All Day" (0.66 ER), "Maximum Effort" (0.57 ER)

### Data Files Generated
- `data/processed/event_card_breakdown.json` - Full classification
- `data/processed/suspicious_events.json` - 222 events with low ratios
- `data/processed/iteration1_report.md` - This file

### Next Iteration Priority
1. **Phase 1:** Fix conditional hero form bonuses (100+ cards)
2. **Phase 2:** Fix multi-effect detection (61% of RED events)
3. **Phase 3:** Adjust cost-based valuations

### Files Modified (Current Session)
- Added `tests/unit/test_event_card_breakdown.py` - Classification test
- Added `tests/unit/test_event_sample.py` - Sample evaluation test
- Added `tests/unit/test_suspicious_events.py` - Pattern analysis test
- Generated analysis scripts: `analyze_red_patterns.py`, `find_suspicious_events.py`

### Test Results
- All baseline regression tests passing (21/21)
- New classification test passing (1/1)
- No regressions introduced
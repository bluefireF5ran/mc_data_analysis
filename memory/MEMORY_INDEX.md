# Memory Index - Marvel Champions Card Valuation System

This directory contains persistent memory files for the Marvel Champions card valuation project. These files capture key learnings, patterns, and documentation to prevent knowledge loss across sessions.

## Memory Files Created (2025-04-15)

### Core Documentation

1. **[MEMORY_ER_Model_Corrections.md](MEMORY_ER_Model_Corrections.md)**
   - **Type**: Session summary & learnings
   - **Content**: Complete record of ER model development session
   - **Includes**: User feedback patterns, technical corrections, verification data
   - **Use When**: Starting new session, understanding system evolution

2. **[project_status_2025_04_15.md](project_status_2025_04_15.md)**
   - **Type**: Project status
   - **Content**: Current capabilities, limitations, and recommendations
   - **Includes**: System maturity, data accuracy, integration points
   - **Use When**: Planning new features, assessing system readiness

3. **[user_feedback_patterns.md](user_feedback_patterns.md)**
   - **Type**: Feedback/collaboration guide
   - **Content**: User communication patterns and optimal collaboration methods
   - **Includes**: Response patterns, red flags, workflow recommendations
   - **Use When**: Interacting with user, presenting results, handling corrections

4. **[technical_patterns_augment_analysis.md](technical_patterns_augment_analysis.md)**
   - **Type**: Technical reference
   - **Content**: Code patterns for card analysis and augment calculation
   - **Includes**: Data structures, error patterns, testing patterns
   - **Use When**: Writing analysis code, implementing new features

## Root Documentation Files

### In Project Root

5. **[../CLAUDE.md](../CLAUDE.md)**
   - **Type**: Project documentation
   - **Content**: Main project guide and architecture overview
   - **Includes**: ER methodology, augment rules, common mistakes
   - **Use When**: Understanding project structure, core concepts

6. **[../CORRECTED_SYSTEM_SUMMARY.md](../CORRECTED_SYSTEM_SUMMARY.md)**
   - **Type**: System overview
   - **Content**: Complete summary of corrected ER model system
   - **Includes**: Key corrections, statistics, contextual values, impact analysis
   - **Use When**: Quick reference for corrected system status

7. **[../QUICK_REFERENCE_ER.md](../QUICK_REFERENCE_ER.md)**
   - **Type**: Quick reference
   - **Content**: Condensed ER model reference for daily use
   - **Includes**: Core concepts, common tasks, verification sets
   - **Use When**: Quick lookups during development

## File Categories

### Getting Started
- Start with **QUICK_REFERENCE_ER.md** for immediate concepts
- Read **CLAUDE.md** for project architecture
- Review **CORRECTED_SYSTEM_SUMMARY.md** for current system status

### Understanding Context
- **MEMORY_ER_Model_Corrections.md** - Session learnings and evolution
- **project_status_2025_04_15.md** - Current capabilities and limitations
- **user_feedback_patterns.md** - How to collaborate effectively

### Technical Implementation
- **technical_patterns_augment_analysis.md** - Code patterns and examples
- **CLAUDE.md** - Architecture and data structures
- **QUICK_REFERENCE_ER.md** - Common code snippets

### Verification & Testing
- **CORRECTED_SYSTEM_SUMMARY.md** - Verification sets and results
- **technical_patterns_augment_analysis.md** - Testing patterns
- **MEMORY_ER_Model_Corrections.md** - Verification methodology

## Key Facts Quick Access

### Corrected Statistics (Use These!)
- **Villain Expert ATK**: 3.29 (not 2.93)
- **Villain Expert SCH**: 1.13 (not 0.84)
- **ER Methodology**: Cost + 1 (always)
- **Card Quantities**: Expand by quantity field (not unique names)

### Verification Sets
- **Rhino**: 17 cards, 19 augment, 1.118 avg/card ✅
- **Klaw**: 16 cards, 23 augment, 1.438 avg/card ✅
- **Ultron**: 19 cards, 28 augment, 1.474 avg/card ✅

### ER Contextual Values
- **Prevent 1 attack** (3.29 DMG): 3.29 ER
- **Deal 1 attack worth** (3.29 DMG): 4.38 ER
- **Remove 1 scheme** (2.0 THW): 2.00 ER

### Augment Rules
1. Direct boost icons: 1.0 each
2. Minion creation: 1.0 each (0.7 ATK + 0.3 SCH)
3. Player harm (exhaust): 1.0
4. Villain healing: 0.5 per damage
5. Everything else: 0.0

## Common Session Starters

### "I need to analyze a new card set"
1. Read **technical_patterns_augment_analysis.md** for code patterns
2. Use **QUICK_REFERENCE_ER.md** for augment rules
3. Verify against Rhino/Klaw/Ultron sets
4. Follow **user_feedback_patterns.md** for presenting results

### "I need to calculate card efficiency"
1. Use ER methodology (Cost + 1) from **QUICK_REFERENCE_ER.md**
2. Apply contextual values from **CORRECTED_SYSTEM_SUMMARY.md**
3. Use 3.29 ATK average (not 2.93)
4. Verify calculations with testing patterns

### "I need to understand the system status"
1. Read **project_status_2025_04_15.md** for current capabilities
2. Review **CORRECTED_SYSTEM_SUMMARY.md** for key corrections
3. Check **MEMORY_ER_Model_Corrections.md** for evolution history
4. Use **CLAUDE.md** for architecture overview

### "Something isn't working correctly"
1. Check **technical_patterns_augment_analysis.md** for common errors
2. Verify against known sets (Rhino/Klaw/Ultron)
3. Review **user_feedback_patterns.md** for debugging approach
4. Use incremental fixes with verification at each step

## Maintenance Notes

### Last Updated
- **Date**: 2025-04-15
- **System Version**: 3.0 (Final Corrected)
- **Status**: ✅ Verified and production-ready

### When to Update Memory Files
- New card sets released → Add new analysis patterns
- Rule changes detected → Update augment rules
- New verification sets identified → Add to verification list
- User feedback patterns change → Update collaboration guide
- System limitations discovered → Update project status

### Memory File Lifecycle
- **MEMORY_ER_Model_Corrections.md** - Historical, keep for reference
- **project_status_2025_04_15.md** - Update monthly or after major changes
- **user_feedback_patterns.md** - Update when collaboration patterns change
- **technical_patterns_augment_analysis.md** - Add new patterns as discovered

## Integration with Main Documentation

Memory files complement main documentation:
- **Memory files**: Session learnings, patterns, context
- **Main docs**: Architecture, usage guides, tutorials
- **Quick reference**: Condensed information for daily use

Access memory files for:
- Understanding why certain decisions were made
- Learning from previous session corrections
- Following established patterns and practices
- Avoiding repeated mistakes

Access main docs for:
- Understanding project structure
- Learning how to use the system
- Setting up development environment
- Contributing to the project

---

**Purpose**: These memory files ensure continuity across sessions, prevent knowledge loss, and accelerate future work by capturing key learnings, patterns, and context.

**Usage**: Reference these files at the start of new sessions to understand context, patterns, and optimal collaboration methods. Update them as new learnings emerge.
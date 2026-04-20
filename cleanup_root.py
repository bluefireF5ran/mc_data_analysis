"""
Clean up temporary files from Phase 1-3 analysis.
"""
import os
import glob

# Define files to keep
KEEP_FILES = [
    'app.py',  # Main application
    'check_breakdown.py',  # Might be useful once
]

# Define temporary files to delete
TEMP_FILES = [
    'analyze_cost_patterns.py',
    'analyze_multi_effects.py',
    'analyze_phase1.py',
    'analyze_red_patterns.py',
    'check_events.py',
    'check_first_suspicious.py',
    'check_phase1_event.py',
    'check_types.py',
    'check_valuer.py',
    'debug_cost_patterns.py',
    'debug_razor_div.py',
    'deep_dive.py',
    'deep_dive2.py',
    'deep_dive_patterns.py',
    'find_suspicious_events.py',
    'list_methods.py',
    'list_root_files.py',
    'review_patterns.py',
    'run_event_analysis.py',
    'run_stats.py',
    'temp_sample_parse.py',
    'test_damage_pattern.py',
    'test_db_parsing.py',
    'test_discard_pattern.py',
    'test_event_sample.py',
    'test_parser_state.py',
    'test_phase2_debug.py',
    'test_research_cards.py',
    'view_damage_parse.py',
    'view_parse_costs.py',
    'view_patterns.py',
    '_tmp_cw_cards.py',
    '_tmp_cw_details.py',
    '_tmp_cw_parsed.py',
    '_tmp_cw_scores.py',
    '_tmp_event_analysis.py',
    '_tmp_event_breakdown.py',
    '_tmp_event_texts.py',
    '_tmp_next_patterns.py',
    '_tmp_parse_issues.py',
    '_tmp_remaining_analysis.py',
    '_tmp_remaining_low.py',
]

print("=" * 80)
print("ROOT FOLDER CLEANUP")
print("=" * 80)

deleted_count = 0
kept_count = 0
files_to_delete = []

for filename in TEMP_FILES:
    if os.path.exists(filename):
        files_to_delete.append(filename)
        size = os.path.getsize(filename)
        try:
            os.remove(filename)
            deleted_count += 1
            print(f"[DELETE] {filename} ({size} bytes)")
        except Exception as e:
            print(f"[ERROR] Could not delete {filename}: {e}")

print("\n" + "=" * 80)
print(f"Summary:")
print(f"  Deleted: {deleted_count} files")
print(f"  Kept in root: {len(KEEP_FILES)} files")
print("=" * 80)
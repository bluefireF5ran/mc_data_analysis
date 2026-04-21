"""Run all LLM extraction passes (0–10) in sequence.

Usage (from project root):
    $env:PYTHONIOENCODING="utf-8"
    python scripts/maintenance/run_all_passes.py
"""
from pathlib import Path
import sys

# Ensure project root is on the path when run directly
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

OUTPUT_DIR = Path("data/processed")

for pass_num in range(0, 11):
    print(f"\n{'='*60}")
    print(f"Running Pass {pass_num}")
    print(f"{'='*60}\n")

    try:
        if pass_num == 0:
            from scripts.maintenance.pass_0_preprocessing import run as run_fn
            run_fn()
            success = True
        elif pass_num == 1:
            from scripts.maintenance.pass_1_round_flow import run as run_fn
            run_fn()
            success = True
        elif pass_num == 2:
            from scripts.maintenance.pass_2_player_actions import run as run_fn
            run_fn()
            success = True
        elif pass_num == 3:
            from scripts.maintenance.pass_3_villain_phase import run as run_fn
            run_fn()
            success = True
        elif pass_num == 4:
            from scripts.maintenance.pass_4_card_types import run as run_fn
            run_fn()
            success = True
        elif pass_num == 5:
            from scripts.maintenance.pass_5_keywords import run as run_fn
            run_fn()
            success = True
        elif pass_num == 6:
            from scripts.maintenance.pass_6_ability_timing import run as run_fn
            run_fn()
            success = True
        elif pass_num == 7:
            from scripts.maintenance.pass_7_status_tokens import run as run_fn
            run_fn()
            success = True
        elif pass_num == 8:
            from scripts.maintenance.pass_8_win_loss import run as run_fn
            run_fn()
            success = True
        elif pass_num == 9:
            from scripts.maintenance.pass_9_interactions import run as run_fn
            run_fn()
            success = True
        elif pass_num == 10:
            from scripts.maintenance.pass_10_synthesis import run_pass as run_fn
            success, _ = run_fn(pass_num, OUTPUT_DIR, verbose=True)

        if success:
            print(f"\n[PASS] Pass {pass_num} completed successfully")
        else:
            print(f"\n[FAIL] Pass {pass_num} failed")

    except Exception as e:
        print(f"\n[ERROR] Pass {pass_num} failed: {e}")
        import traceback
        traceback.print_exc()

print(f"\n{'='*60}")
print("Pipeline run complete")
print(f"{'='*60}\n")

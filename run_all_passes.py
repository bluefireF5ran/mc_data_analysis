from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))

for pass_num in range(0, 11):
    print(f"\n{'='*60}")
    print(f"Running Pass {pass_num}")
    print(f"{'='*60}\n")

    try:
        if pass_num == 0:
            from scripts.maintenance.pass_0_preprocessing import run_pass
        elif pass_num == 1:
            from scripts.maintenance.pass_1_round_flow import run_pass
        elif pass_num == 2:
            from scripts.maintenance.pass_2_player_actions import run_pass
        elif pass_num == 3:
            from scripts.maintenance.pass_3_villain_phase import run_pass
        elif pass_num == 4:
            from scripts.maintenance.pass_4_card_types import run_pass
        elif pass_num == 5:
            from scripts.maintenance.pass_5_keywords import run_pass
        elif pass_num == 6:
            from scripts.maintenance.pass_6_ability_timing import run_pass
        elif pass_num == 7:
            from scripts.maintenance.pass_7_status_tokens import run_pass
        elif pass_num == 8:
            from scripts.maintenance.pass_8_win_loss import run_pass
        elif pass_num == 9:
            from scripts.maintenance.pass_9_interactions import run_pass
        elif pass_num == 10:
            from scripts.maintenance.pass_10_synthesis import run_pass

        output_dir = Path("data/processed")
        success, output_file = run_pass(pass_num, output_dir, verbose=False)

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
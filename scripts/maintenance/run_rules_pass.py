#!/usr/bin/env python3
import argparse
import json
import sys
import logging
from pathlib import Path
from datetime import datetime

# config.py lives in the config/ directory
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "config"))
from config import get_config, get_log_level, PipelineConfig

logging.basicConfig(
    level=get_log_level(),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def main():
    parser = argparse.ArgumentParser(
        description="Run a single pass of the Marvel Champions rules extraction pipeline"
    )
    parser.add_argument(
        "--pass",
        # `pass` is a reserved word, so the default attribute name does not parse.
        # The flag keeps its name on the command line; only the attribute changes.
        dest="pass_num",
        type=int,
        choices=range(0, 11),
        required=True,
        help="The pass number to run (0-10)"
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose output"
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Only report warnings and errors"
    )
    parser.add_argument(
        "--output-dir",
        help="Output directory for pass results"
    )
    parser.add_argument(
        "--config",
        type=Path,
        help="Path to config file"
    )

    args = parser.parse_args()

    config = get_config()
    if args.config:
        config = PipelineConfig.load(args.config)

    if args.output_dir:
        output_dir = Path(args.output_dir)
    else:
        output_dir = config.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    if args.quiet:
        logger.setLevel(logging.WARNING)

    print("\n" + "="*60)
    logger.info("Rules Extraction Pipeline - Pass {}".format(args.pass_num))
    print("="*60)
    logger.info("Start time: {}".format(datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
    logger.info("Output directory: {}".format(output_dir))
    print("="*60 + "\n")

    if args.pass_num == 0:
        from scripts.maintenance.pass_0_preprocessing import run_pass
    elif args.pass_num == 1:
        from scripts.maintenance.pass_1_round_flow import run_pass
    elif args.pass_num == 2:
        from scripts.maintenance.pass_2_player_actions import run_pass
    elif args.pass_num == 3:
        from scripts.maintenance.pass_3_villain_phase import run_pass
    elif args.pass_num == 4:
        from scripts.maintenance.pass_4_card_types import run_pass
    elif args.pass_num == 5:
        from scripts.maintenance.pass_5_keywords import run_pass
    elif args.pass_num == 6:
        from scripts.maintenance.pass_6_ability_timing import run_pass
    elif args.pass_num == 7:
        from scripts.maintenance.pass_7_status_tokens import run_pass
    elif args.pass_num == 8:
        from scripts.maintenance.pass_8_win_loss import run_pass
    elif args.pass_num == 9:
        from scripts.maintenance.pass_9_interactions import run_pass
    elif args.pass_num == 10:
        from scripts.maintenance.pass_10_synthesis import run_pass
    else:
        print("ERROR: Invalid pass number: {}".format(args.pass_num))
        sys.exit(1)

    try:
        success, output_file = run_pass(args.pass_num, output_dir, args.verbose)
        print("\n" + "="*60)
        if success:
            print("Pass {} completed successfully".format(args.pass_num))
            print("Output: {}".format(output_file))
        else:
            print("Pass {} failed".format(args.pass_num))
        print("End time: {}".format(datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
        print("="*60 + "\n")

        sys.exit(0 if success else 1)

    except Exception as e:
        print("\n" + "="*60)
        print("Pass {} failed with exception:".format(args.pass_num))
        print("{}".format(type(e).__name__))
        print("{}".format(e))
        print("="*60 + "\n")
        sys.exit(1)


if __name__ == "__main__":
    main()
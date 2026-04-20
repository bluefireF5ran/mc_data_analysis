#!/usr/bin/env python3
"""
Marvel Champions Rules Extraction Pipeline - Main Entry Point

Runs the complete 10-pass rules extraction pipeline:
0. Glossary Normalization (Python)
1-9: LLM-driven extraction passes
10: Knowledge Base Synthesis (Python)

Usage:
    python -m scripts.maintenance.run_rules_pipeline [--pass N] [--dry-run]
    python -m scripts.maintenance.run_rules_pipeline --help
"""

import argparse
import json
import sys
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def run_pass_0(output_dir: Path) -> bool:
    """Run Pass 0: Glossary Normalization (Python only)."""
    logger.info("Starting Pass 0: Glossary Normalization")

    pass_script = Path("scripts/maintenance/pass_0_preprocessing.py")
    if not pass_script.exists():
        logger.error(f"Pass 0 script not found: {pass_script}")
        return False

    logger.info(f"Running: {pass_script}")
    logger.info(f"Output: {output_dir / 'rules_clean.json'}")

    try:
        import subprocess
        result = subprocess.run(
            [sys.executable, str(pass_script)],
            capture_output=True,
            text=True,
            timeout=60,
            cwd=Path(__file__).parent
        )

        if result.returncode == 0:
            logger.info(f"✓ Pass 0 completed successfully")
            return True
        else:
            logger.error(f"✗ Pass 0 failed with return code {result.returncode}")
            logger.error(f"STDOUT:\n{result.stdout}")
            logger.error(f"STDERR:\n{result.stderr}")
            return False

    except subprocess.TimeoutExpired:
        logger.error(f"✗ Pass 0 timed out (60s)")
        return False
    except Exception as e:
        logger.error(f"✗ Pass 0 failed with exception: {e}")
        return False


def run_llm_pass(pass_num: int, dry_run: bool = False) -> bool:
    """Run an LLM extraction pass (1-9)."""
    logger.info(f"Starting Pass {pass_num}")

    pass_script = Path("scripts/maintenance/run_llm_pass.py")
    if not pass_script.exists():
        logger.error(f"LLM executor script not found: {pass_script}")
        return False

    cmd = [sys.executable, str(pass_script), "--pass", str(pass_num)]
    if dry_run:
        cmd.append("--dry-run")

    logger.info(f"Running: {' '.join(cmd)}")
    logger.info(f"Output: {pass_num} will write to data/processed/rules_pass{pass_num}.json")

    try:
        import subprocess
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300,
            cwd=Path(__file__).parent.parent
        )

        if result.returncode == 0:
            logger.info(f"✓ Pass {pass_num} completed successfully")
            return True
        else:
            logger.error(f"✗ Pass {pass_num} failed with return code {result.returncode}")
            logger.error(f"STDOUT:\n{result.stdout}")
            logger.error(f"STDERR:\n{result.stderr}")
            return False

    except subprocess.TimeoutExpired:
        logger.error(f"✗ Pass {pass_num} timed out (300s)")
        return False
    except Exception as e:
        logger.error(f"✗ Pass {pass_num} failed with exception: {e}")
        return False


def run_pass_10(output_dir: Path) -> bool:
    """Run Pass 10: Knowledge Base Synthesis (Python only)."""
    logger.info("Starting Pass 10: Knowledge Base Synthesis")

    pass_script = Path("scripts/maintenance/pass_10_synthesis.py")
    if not pass_script.exists():
        logger.error(f"Pass 10 script not found: {pass_script}")
        return False

    logger.info(f"Running: {pass_script}")
    logger.info(f"Output: {output_dir / 'rules_knowledge_base.json'}")

    try:
        import subprocess
        result = subprocess.run(
            [sys.executable, str(pass_script)],
            capture_output=True,
            text=True,
            timeout=120,
            cwd=Path(__file__).parent.parent
        )

        if result.returncode == 0:
            logger.info(f"✓ Pass 10 completed successfully")
            return True
        else:
            logger.error(f"✗ Pass 10 failed with return code {result.returncode}")
            logger.error(f"STDOUT:\n{result.stdout}")
            logger.error(f"STDERR:\n{result.stderr}")
            return False

    except subprocess.TimeoutExpired:
        logger.error(f"✗ Pass 10 timed out (120s)")
        return False
    except Exception as e:
        logger.error(f"✗ Pass 10 failed with exception: {e}")
        return False


def main():
    """Main entry point for the pipeline runner."""
    parser = argparse.ArgumentParser(
        description="Marvel Champions Rules Extraction Pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python -m scripts.maintenance.run_rules_pipeline              # Run all passes
    python -m scripts.maintenance.run_rules_pipeline --pass 0     # Run single pass
    python -m scripts.maintenance.run_rules_pipeline --dry-run   # Preview all prompts without API calls
        """
    )
    parser.add_argument(
        "--pass",
        type=int,
        choices=range(0, 11),
        default=None,
        dest="pass_num",
        help="Run a specific pass (0-10). Default: run all passes."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print prompts without calling the API (for passes 1-9)"
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress verbose output."
    )

    args = parser.parse_args()

    output_dir = Path("data/processed")
    output_dir.mkdir(parents=True, exist_ok=True)

    logger.info("="*60)
    logger.info("Marvel Champions Rules Extraction Pipeline v2.0")
    logger.info("Output directory: {}".format(output_dir))
    logger.info("Start time: {}".format(datetime.now().strftime('%Y-%m-%d %H:%M:%S')))

    if args.quiet:
        logger.setLevel(logging.WARNING)

    if args.pass_num is not None:
        if args.pass_num == 0:
            success = run_pass_0(output_dir)
        elif 1 <= args.pass_num <= 9:
            success = run_llm_pass(args.pass_num, dry_run=args.dry_run)
        elif args.pass_num == 10:
            success = run_pass_10(output_dir)
        else:
            logger.error(f"Invalid pass number: {args.pass_num}")
            sys.exit(1)
        sys.exit(0 if success else 1)
    else:
        results = {}

        results[0] = run_pass_0(output_dir)

        for pass_num in range(1, 10):
            results[pass_num] = run_llm_pass(pass_num, dry_run=args.dry_run)
            if not results[pass_num]:
                logger.warning("Pipeline halted at Pass {}".format(pass_num))
                break

        results[10] = run_pass_10(output_dir)

        all_passed = all(results.values())

        if all_passed:
            logger.info("="*60)
            logger.info("✓ ALL PASSES COMPLETED SUCCESSFULLY")
            logger.info("="*60)

        logger.info("End time: {}".format(datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
        logger.info("Results:")
        for pass_num, passed in results.items():
            status = "✓" if passed else "✗"
            logger.info("  Pass {}: {}".format(pass_num, status))

        sys.exit(0 if all_passed else 1)


if __name__ == "__main__":
    main()
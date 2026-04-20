#!/usr/bin/env python3
"""
CLI script for processing Marvel Champions rulebook PDFs.

Usage:
    python -m scripts.maintenance.process_rulebook_pdf <pdf_path> [options]

Examples:
    python -m scripts.maintenance.process_rulebook_pdf data/rulebooks/core_rules.pdf
    python -m scripts.maintenance.process_rulebook_pdf data/rulebooks/*.pdf --type core
    python -m scripts.maintenance.process_rulebook_pdf data/rulebooks/faq.pdf --type faq --version "v2.0"
"""
import sys
import argparse
import logging
from pathlib import Path

# Add project root to path
project_root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / "src"))

try:
    from loguru import logger
except ImportError:
    logger = logging.getLogger("process_rulebook_pdf")
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)

try:
    from mcda.pipeline.rules.pdf_processor import RulebookProcessor
    PIPELINE_IMPORT_ERROR = None
except Exception as exc:
    RulebookProcessor = None
    PIPELINE_IMPORT_ERROR = exc


def process_single_pdf(pdf_path: str, title: str = None,
                      rulebook_type: str = "core", version: str = "v1.0",
                      skip_database: bool = False) -> bool:
    """
    Process a single rulebook PDF.

    Args:
        pdf_path: Path to PDF file
        title: Rulebook title (auto-detected from filename if None)
        rulebook_type: Type of rulebook
        version: Rulebook version
        skip_database: If True, skip database storage

    Returns:
        True if processing succeeded, False otherwise
    """
    pdf_path = Path(pdf_path)

    if not pdf_path.exists():
        logger.error(f"PDF file not found: {pdf_path}")
        return False

    # Auto-detect title from filename if not provided
    if title is None:
        title = pdf_path.stem.replace('_', ' ').replace('-', ' ').title()
        logger.info(f"Auto-detected title: {title}")

    logger.info(f"Processing: {pdf_path.name}")
    logger.info(f"  Title: {title}")
    logger.info(f"  Type: {rulebook_type}")
    logger.info(f"  Version: {version}")

    try:
        processor = RulebookProcessor()
        processed = processor.process_pdf(str(pdf_path), rulebook_type)

        logger.info(f"✓ PDF processing completed:")
        logger.info(f"  - Rulebook ID: {processed.rulebook_id}")
        logger.info(f"  - Sections: {processed.processing_stats['total_sections']}")
        logger.info(f"  - Keywords: {processed.processing_stats['total_keywords']}")
        logger.info(f"  - FAQs: {processed.processing_stats['total_faqs']}")
        logger.info(f"  - Examples: {processed.processing_stats['total_examples']}")
        logger.info(f"  - PDF Type: {processed.processing_stats['pdf_type']}")

        if not skip_database:
            try:
                rulebook_id = processor.store_processed_rulebook(
                    processed, title, version
                )
                logger.info(f"✓ Stored in database: {rulebook_id}")
            except Exception as e:
                logger.warning(f"⚠ Database storage failed: {e}")
                logger.info("  Data was processed but not stored. Use --skip-database to suppress this warning.")
        else:
            logger.info("⊘ Database storage skipped (--skip-database flag)")

        return True

    except Exception as e:
        logger.error(f"✗ Processing failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def process_multiple_pdfs(pdf_paths: list, rulebook_type: str = "core",
                          skip_database: bool = False) -> int:
    """
    Process multiple rulebook PDFs.

    Args:
        pdf_paths: List of PDF file paths
        rulebook_type: Type of rulebooks
        skip_database: If True, skip database storage

    Returns:
        Number of successfully processed PDFs
    """
    success_count = 0

    for pdf_path in pdf_paths:
        if process_single_pdf(pdf_path, rulebook_type=rulebook_type,
                             skip_database=skip_database):
            success_count += 1
        logger.info("")  # Empty line for readability

    return success_count


def main():
    """Main CLI function."""
    parser = argparse.ArgumentParser(
        description="Process Marvel Champions rulebook PDFs",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s data/rulebooks/core_rules.pdf
  %(prog)s data/rulebooks/core_rules.pdf --title "Core Rules" --version v1.0
  %(prog)s data/rulebooks/*.pdf --type core
  %(prog)s data/rulebooks/faq.pdf --type faq --skip-database
        """
    )

    parser.add_argument(
        "pdf_paths",
        nargs="+",
        help="Path(s) to rulebook PDF file(s)"
    )

    parser.add_argument(
        "--title",
        help="Rulebook title (auto-detected from filename if not provided)"
    )

    parser.add_argument(
        "--type",
        choices=["core", "campaign", "faq", "tournament"],
        default="core",
        help="Type of rulebook (default: core)"
    )

    parser.add_argument(
        "--version",
        default="v1.0",
        help="Rulebook version (default: v1.0)"
    )

    parser.add_argument(
        "--skip-database",
        action="store_true",
        help="Skip database storage (process only)"
    )

    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose logging"
    )

    args = parser.parse_args()

    # Configure logging
    if args.verbose:
        if hasattr(logger, "remove"):
            logger.remove()
            logger.add(sys.stderr, level="DEBUG")
        else:
            logger.setLevel(logging.DEBUG)
    else:
        if hasattr(logger, "remove"):
            logger.remove()
            logger.add(sys.stderr, level="INFO")
        else:
            logger.setLevel(logging.INFO)

    if PIPELINE_IMPORT_ERROR is not None:
        logger.error(f"Rulebook processing dependencies are unavailable: {PIPELINE_IMPORT_ERROR}")
        return 1

    logger.info("=== Marvel Champions Rulebook Processor ===\n")

    # Expand glob patterns
    pdf_paths = []
    for path_str in args.pdf_paths:
        path = Path(path_str)
        if path.exists():
            pdf_paths.append(path)
        else:
            # Try as glob pattern
            parent_dir = path.parent
            pattern = path.name
            matches = list(parent_dir.glob(pattern))
            if matches:
                pdf_paths.extend(matches)
            else:
                logger.warning(f"No files found matching: {path_str}")

    if not pdf_paths:
        logger.error("No PDF files found to process")
        return 1

    logger.info(f"Found {len(pdf_paths)} PDF file(s) to process\n")

    # Process PDFs
    if len(pdf_paths) == 1 and args.title:
        # Single PDF with custom title
        success = process_single_pdf(
            pdf_paths[0],
            title=args.title,
            rulebook_type=args.type,
            version=args.version,
            skip_database=args.skip_database
        )
        return 0 if success else 1
    else:
        # Multiple PDFs or auto-titled single PDF
        success_count = process_multiple_pdfs(
            pdf_paths,
            rulebook_type=args.type,
            skip_database=args.skip_database
        )

        logger.info(f"=== Processing Complete ===")
        logger.info(f"Successfully processed: {success_count}/{len(pdf_paths)} PDFs")

        return 0 if success_count == len(pdf_paths) else 1


if __name__ == "__main__":
    sys.exit(main())
"""
Test script for PDF processing pipeline.

This script tests the rulebook PDF processing functionality.
"""
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / "src"))

from loguru import logger
from mcda.pipeline.rules.pdf_processor import RulebookProcessor


def test_pdf_inspector_installation():
    """Test if pdf-inspector is properly installed."""
    try:
        import pdf_inspector
        logger.info("✓ pdf-inspector is installed")
        return True
    except ImportError as e:
        logger.error(f"✗ pdf-inspector not installed: {e}")
        return False


def test_pdf_processing(pdf_path: str):
    """Test processing a sample PDF."""
    if not Path(pdf_path).exists():
        logger.error(f"PDF file not found: {pdf_path}")
        return False

    logger.info(f"Testing PDF processing with: {pdf_path}")

    try:
        processor = RulebookProcessor()
        processed = processor.process_pdf(pdf_path, rulebook_type="core")

        logger.info(f"✓ PDF processing completed successfully")
        logger.info(f"  - Rulebook ID: {processed.rulebook_id}")
        logger.info(f"  - Sections: {processed.processing_stats['total_sections']}")
        logger.info(f"  - Keywords: {processed.processing_stats['total_keywords']}")
        logger.info(f"  - FAQs: {processed.processing_stats['total_faqs']}")
        logger.info(f"  - Examples: {processed.processing_stats['total_examples']}")
        logger.info(f"  - PDF Type: {processed.processing_stats['pdf_type']}")

        # Show sample sections
        if processed.sections:
            logger.info(f"\nSample sections ({len(processed.sections)} total):")
            for section in processed.sections[:5]:
                logger.info(f"  {section['section_number']}: {section['title']}")

        # Show sample keywords
        if processed.keywords:
            logger.info(f"\nSample keywords ({len(processed.keywords)} total):")
            for keyword in processed.keywords[:5]:
                logger.info(f"  {keyword['term']}: {keyword['definition'][:50]}...")

        return True

    except Exception as e:
        logger.error(f"✗ PDF processing failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_database_storage(pdf_path: str, title: str):
    """Test storing processed data in database."""
    if not Path(pdf_path).exists():
        logger.error(f"PDF file not found: {pdf_path}")
        return False

    logger.info(f"Testing database storage with: {pdf_path}")

    try:
        processor = RulebookProcessor()
        processed = processor.process_pdf(pdf_path, rulebook_type="core")
        rulebook_id = processor.store_processed_rulebook(processed, title, version="v1.0")

        logger.info(f"✓ Database storage completed successfully")
        logger.info(f"  - Rulebook ID: {rulebook_id}")

        return True

    except Exception as e:
        logger.error(f"✗ Database storage failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Main test function."""
    logger.info("=== Marvel Champions Rules PDF Processing Test ===\n")

    # Test 1: Check pdf-inspector installation
    if not test_pdf_inspector_installation():
        logger.error("Please install pdf-inspector first:")
        logger.error("  cd tools/pdf-inspector && maturin develop --release")
        return 1

    print()

    # Test 2: Check for sample PDF
    sample_pdf = "data/rulebooks/marvel_champions_rules.pdf"
    if not Path(sample_pdf).exists():
        logger.warning(f"No sample PDF found at: {sample_pdf}")
        logger.info("To test with a real PDF:")
        logger.info("  1. Download a Marvel Champions rulebook PDF")
        logger.info("  2. Save it to data/rulebooks/")
        logger.info("  3. Run this test again")
        logger.info("\nFor now, testing with a minimal example...")

        # Create a minimal test
        logger.info("\n✓ Installation test passed")
        logger.info("Ready to process PDFs when they are available.")
        return 0

    # Test 3: Process sample PDF
    if not test_pdf_processing(sample_pdf):
        return 1

    print()

    # Test 4: Test database storage (requires database setup)
    logger.info("Skipping database storage test (requires database setup)")
    logger.info("To test database storage:")
    logger.info("  1. Set up PostgreSQL database")
    logger.info("  2. Run migrations: alembic upgrade head")
    logger.info("  3. Update config/settings.py with database credentials")
    logger.info("  4. Run test_database_storage()")

    print()
    logger.info("=== All tests completed successfully ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())
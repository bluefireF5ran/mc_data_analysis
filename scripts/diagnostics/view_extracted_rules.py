#!/usr/bin/env python3
"""
View extracted rules from processed rulebook PDFs.

Shows sections, keywords, and other extracted data in a readable format.
"""
import sys
import json
from pathlib import Path

# Add project root to path
project_root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / "src"))

from loguru import logger
from mcda.pipeline.rules.pdf_processor import RulebookProcessor


def display_processed_rules(rulebook_id: str = None, pdf_path: str = None):
    """
    Display extracted rules data.

    Args:
        rulebook_id: Rulebook ID (if stored in database)
        pdf_path: Path to PDF file (for live processing)
    """
    if pdf_path:
        # Process PDF live
        processor = RulebookProcessor()
        processed = processor.process_pdf(pdf_path, "core")

        print(f"\n{'='*80}")
        print(f"MARVEL CHAMPIONS RULES REFERENCE - EXTRACTED DATA")
        print(f"{'='*80}\n")

        # Display metadata
        print(f"📖 RULEBOOK METADATA")
        print(f"{'─'*80}")
        print(f"Rulebook ID: {processed.rulebook_id}")
        print(f"Source File: {processed.metadata['source_file']}")
        print(f"Processing Timestamp: {processed.metadata['processing_timestamp']}")
        print(f"PDF Type: {processed.processing_stats['pdf_type']}")
        print()

        # Display sections
        print(f"📑 SECTIONS ({len(processed.sections)} total)")
        print(f"{'─'*80}")
        for section in processed.sections:
            indent = "  " * section['hierarchy_level']
            print(f"{indent}• {section['section_number']}: {section['title']}")
        print()

        # Display keywords
        print(f"🔑 KEYWORDS ({len(processed.keywords)} total)")
        print(f"{'─'*80}")
        for i, keyword in enumerate(processed.keywords, 1):
            print(f"{i:2d}. **{keyword['term']}**")
            print(f"    Category: {keyword['category']}")

            # Show definition with better formatting
            definition = keyword['definition']
            if len(definition) > 200:
                definition = definition[:200] + "..."

            # Clean up definition formatting
            definition = definition.replace('**', '').replace('»', '').replace('|', '')
            definition = ' '.join(definition.split())  # Remove extra whitespace

            print(f"    Definition: {definition}")
            print()

        # Display processing stats
        print(f"📊 PROCESSING STATISTICS")
        print(f"{'─'*80}")
        for key, value in processed.processing_stats.items():
            print(f"  {key}: {value}")

        return processed

    elif rulebook_id:
        # Load from database (not implemented yet)
        print(f"Loading rulebook {rulebook_id} from database...")
        print("Database query not implemented yet.")
        return None


def save_extracted_rules(processed, output_file: str):
    """
    Save extracted rules to file.

    Args:
        processed: ProcessedRulebook object
        output_file: Output file path
    """
    # Convert to dictionary
    output_data = {
        'rulebook_id': processed.rulebook_id,
        'metadata': processed.metadata,
        'processing_stats': processed.processing_stats,
        'sections': processed.sections,
        'keywords': processed.keywords,
        'faqs': processed.faqs,
        'examples': processed.examples
    }

    # Save as JSON
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)

    logger.info(f"Saved extracted rules to: {output_file}")


def main():
    """Main function."""
    import argparse

    parser = argparse.ArgumentParser(
        description="View extracted Marvel Champions rules data"
    )
    parser.add_argument(
        "--pdf",
        help="Path to rulebook PDF file"
    )
    parser.add_argument(
        "--output", "-o",
        help="Save extracted data to JSON file"
    )

    args = parser.parse_args()

    # Default to your rules reference
    if not args.pdf:
        default_pdf = "data/rulebooks/mc_rulesreference_v17-compressed.pdf"
        if Path(default_pdf).exists():
            args.pdf = default_pdf
            logger.info(f"No PDF specified, using default: {default_pdf}")
        else:
            logger.error("No PDF found. Please specify --pdf path")
            return 1

    # Process and display
    processed = display_processed_rules(pdf_path=args.pdf)

    # Save if requested
    if args.output and processed:
        save_extracted_rules(processed, args.output)

    return 0


if __name__ == "__main__":
    sys.exit(main())
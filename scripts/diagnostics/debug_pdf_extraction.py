#!/usr/bin/env python3
"""
Debug script to inspect PDF extraction results.

Shows raw markdown output from pdf-inspector to help identify correct patterns.
"""
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import pdf_inspector

def inspect_pdf(pdf_path: str, max_lines: int = 100):
    """Inspect PDF and show extracted content."""
    print(f"=== PDF Inspector: {pdf_path} ===\n")

    # Classify PDF
    print("1. Classifying PDF...")
    classification = pdf_inspector.classify_pdf(pdf_path)
    print(f"   PDF Type: {classification.pdf_type}")
    print(f"   Confidence: {classification.confidence}")
    print()

    # Process PDF
    print("2. Processing PDF...")
    result = pdf_inspector.process_pdf(pdf_path)

    if result and result.markdown:
        markdown = result.markdown
        print(f"   Markdown length: {len(markdown)} characters")
        print()

        # Show first N lines
        print(f"3. First {max_lines} lines of extracted markdown:")
        print("=" * 60)
        lines = markdown.split('\n')
        for i, line in enumerate(lines[:max_lines], 1):
            # Show line numbers and content
            print(f"{i:3d}: {line}")

        if len(lines) > max_lines:
            print(f"... ({len(lines) - max_lines} more lines)")

        print("=" * 60)
        print()

        # Look for patterns
        print("4. Pattern Analysis:")
        print()

        # Section-like patterns
        print("   Lines that look like sections:")
        section_patterns = [
            r'^\d+\.\d+\s+',  # 1.0
            r'^\d+\.\d+\.\d+\s+',  # 1.0.1
            r'^[A-Z][A-Z\s]+:$',  # KEYWORD:
            r'^\d+\.\s+',  # 1.
        ]

        for i, line in enumerate(lines[:200], 1):
            for pattern in section_patterns:
                if re.match(pattern, line):
                    print(f"   Line {i}: {line.strip()}")
                    break

        print()

        # Look for keywords
        print("   Lines that look like keywords (ALL CAPS with colon):")
        import re
        keyword_pattern = r'^([A-Z][A-Z\s]{2,}):'
        for i, line in enumerate(lines, 1):
            if re.match(keyword_pattern, line.strip()) and len(line.strip()) < 60:
                print(f"   Line {i}: {line.strip()}")
                if i > 50:  # Limit output
                    print("   ... (more found)")
                    break

        print()

        # Save full markdown to file for inspection
        output_file = "data/rulebooks/debug_extracted_markdown.md"
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(markdown)
        print(f"5. Full markdown saved to: {output_file}")
        print(f"   You can inspect this file to identify the correct patterns.")

    else:
        print("   No markdown extracted!")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python debug_pdf_extraction.py <pdf_path>")
        sys.exit(1)

    import re  # Import for patterns
    pdf_path = sys.argv[1]

    if not Path(pdf_path).exists():
        print(f"PDF file not found: {pdf_path}")
        sys.exit(1)

    inspect_pdf(pdf_path, max_lines=100)
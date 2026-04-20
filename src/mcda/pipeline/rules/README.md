# Marvel Champions Rules Processing Pipeline

This module processes Marvel Champions rulebook PDFs using the pdf-inspector tool to extract structured rules data for academic research and game analysis.

## Features

- **PDF Classification**: Automatically detects if PDFs are text-based, scanned, or mixed
- **Text Extraction**: High-quality text extraction with position awareness using pdf-inspector
- **Structure Parsing**: Extracts hierarchical rule sections, subsections, and content
- **Keyword Extraction**: Identifies game keywords, mechanics, and terms with definitions
- **FAQ Parsing**: Extracts FAQ entries and official clarifications
- **Example Detection**: Finds example scenarios and diagram descriptions
- **Database Storage**: Stores all extracted data in PostgreSQL for research queries

## Installation

### Prerequisites

1. **Rust compiler** (for pdf-inspector):
   ```bash
   curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
   source "$HOME/.cargo/env"
   ```

2. **Python dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

### Build pdf-inspector

```bash
cd tools/pdf-inspector
maturin develop --release
```

### Database Setup

```bash
# Create database
createdb marvel_champions

# Run migrations
alembic upgrade head
```

## Usage

### Basic Usage

```python
from pipeline.rules.pdf_processor import RulebookProcessor

# Create processor
processor = RulebookProcessor()

# Process a rulebook PDF
processed = processor.process_pdf(
    "data/rulebooks/core_rules.pdf",
    rulebook_type="core"
)

# Store in database
rulebook_id = processor.store_processed_rulebook(
    processed,
    title="Marvel Champions: Core Rulebook",
    version="v1.0"
)
```

### Command Line Interface

```bash
# Process a single PDF
python -m scripts.maintenance.process_rulebook_pdf data/rulebooks/core_rules.pdf

# Process multiple PDFs
python -m scripts.maintenance.process_rulebook_pdf data/rulebooks/*.pdf

# Test installation
python -m scripts.diagnostics.test_pdf_processor
```

## Database Schema

The rules database contains the following tables:

### `rulebooks`
- Stores rulebook metadata and processing information
- Links to sections, keywords, FAQs, and examples

### `rule_sections`
- Hierarchical rule sections (1.0, 1.1, 1.1.1, etc.)
- Contains content in text, HTML, and Markdown formats
- Supports parent-child relationships for subsections

### `keywords`
- Game keywords and terms with definitions
- Categorized by type (mechanic, resource, card_type, game_term)
- Includes alternative terms and examples

### `faq_entries`
- FAQ questions and answers
- Categorized for easy searching
- Links to related cards and rule sections

### `rules_examples`
- Example scenarios and diagrams
- Linked to specific rule sections
- Includes diagram data for visualization

### `rule_interactions`
- Complex rule interactions and edge cases
- Resolution explanations for conflicting rules
- Official ruling references

## Data Extraction Process

### 1. PDF Classification
First, the PDF is classified to determine the best extraction method:
- **Text-based**: Direct text extraction (fast, accurate)
- **Scanned**: Requires OCR (slow, less accurate)
- **Mixed**: Some pages need OCR, others don't

### 2. Text Extraction
Using pdf-inspector, the system extracts:
- Position-aware text with font information
- Reading order (handles multi-column layouts)
- Tables (rectangle-based and heuristic detection)
- Links and formatting

### 3. Structure Parsing
The extracted content is parsed to identify:
- Section hierarchy (main sections, subsections)
- Keywords and definitions (pattern matching)
- FAQ entries (Q&A patterns)
- Examples and diagrams

### 4. Database Storage
Extracted data is stored with:
- Unique IDs for cross-referencing
- Metadata about extraction confidence
- Relationships between different data types
- Timestamps for reproducibility

## Rulebook Types

The system supports different types of rulebooks:

- **`core`**: Core rulebooks and general rules documents
- **`campaign`**: Campaign-specific rulebooks and guides
- **`faq`**: FAQ and errata documents
- **`tournament`**: Tournament regulations and organized play rules

## Pattern Matching

The system uses regex patterns to identify rule elements:

### Sections
```python
r'^(\d+\.\d+)\s+(.+)$'  # 1.0 Game Overview
r'^(\d+\.\d+\.\d+)\s+(.+)$'  # 1.1.1 Components
```

### Keywords
```python
r'^([A-Z][A-Z\s]+):\s*(.+)$'  # DAZE: A stunned hero...
```

### FAQs
```python
r'^Q(\d+):\s*(.+)$'  # Q1: When can I play events?
```

### Examples
```python
r'^EXAMPLE:\s*(.+)$'  # EXAMPLE: Scarlet Witch attacks
```

## Research Applications

This rules database enables:

1. **Rules Analysis**: Study rule complexity and structure
2. **Keyword Research**: Analyze keyword usage and interactions
3. **FAQ Mining**: Identify common player confusion areas
4. **Cross-referencing**: Link rules to specific cards and scenarios
5. **Version Tracking**: Track rule changes over time
6. **Semantic Search**: Find rules by natural language queries

## Performance

- **Text-based PDFs**: ~200ms processing time
- **Scanned PDFs**: ~2-10s (requires OCR)
- **Classification**: ~20-50ms
- **Database storage**: ~500ms per rulebook

## Troubleshooting

### pdf-inspector not found
```bash
# Rebuild pdf-inspector
cd tools/pdf-inspector
maturin develop --release
```

### Database connection errors
```bash
# Check database is running
pg_isready marvel_champions

# Verify migrations
alembic current
```

### Poor extraction quality
- Check PDF is text-based (not scanned)
- Try different pdf-inspector options
- Consider manual OCR for problematic pages

## Future Enhancements

- [ ] OCR integration for scanned PDFs
- [ ] Machine learning for better keyword extraction
- [ ] Cross-reference with card database
- [ ] Version comparison tools
- [ ] Natural language query interface
- [ ] Visual diagram extraction
- [ ] Rules interaction detection algorithm

## Contributing

When adding new rulebook sources:

1. Test PDF classification first
2. Verify section parsing works correctly
3. Check keyword extraction accuracy
4. Validate FAQ detection
5. Test database storage

## References

- [pdf-inspector documentation](https://github.com/firecrawl/pdf-inspector)
- [Marvel Champions Rules](https://marvel-champions.fandom.com/wiki/Rules)
- [Fantasy Flight Games Rules Resources](https://www.fantasyflightgames.com/en/products/marvel-champions/)
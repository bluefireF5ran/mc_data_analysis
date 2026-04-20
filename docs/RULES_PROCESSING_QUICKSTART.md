# Marvel Champions Rules Processing - Quick Start Guide

## Installation & Setup

### 1. Install Rust (Required for pdf-inspector)
```bash
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
source "$HOME/.cargo/env"
```

### 2. Build pdf-inspector Python Bindings
```bash
cd tools/pdf-inspector
pip install maturin
maturin develop --release
```

### 3. Install Python Dependencies
```bash
pip install loguru pandas sqlalchemy
```

### 4. Set Up Database
```bash
# Create PostgreSQL database
createdb marvel_champions

# Run migrations to create rules tables
alembic upgrade head
```

## Quick Start

### Test Installation
```bash
python -m scripts.diagnostics.test_pdf_processor
```

### Process Your First Rulebook
```bash
# Create directory for rulebooks
mkdir -p data/rulebooks

# Download a Marvel Champions rulebook PDF and save it to data/rulebooks/

# Process the rulebook
python -m scripts.maintenance.process_rulebook_pdf data/rulebooks/your_rulebook.pdf
```

### Using as a Python Library
```python
from pipeline.rules.pdf_processor import RulebookProcessor

# Create processor instance
processor = RulebookProcessor()

# Process a rulebook
processed = processor.process_pdf(
    "path/to/rulebook.pdf",
    rulebook_type="core"  # or "campaign", "faq", "tournament"
)

# Access extracted data
print(f"Sections: {len(processed.sections)}")
print(f"Keywords: {len(processed.keywords)}")
print(f"FAQs: {len(processed.faqs)}")

# Store in database
rulebook_id = processor.store_processed_rulebook(
    processed,
    title="Marvel Champions: Core Rulebook",
    version="v1.0"
)
```

## CLI Usage

### Basic Usage
```bash
# Process single PDF (auto-detects title from filename)
python -m scripts.maintenance.process_rulebook_pdf data/rulebooks/core_rules.pdf

# Process with custom metadata
python -m scripts.maintenance.process_rulebook_pdf data/rulebooks/core_rules.pdf \
    --title "Core Rulebook" \
    --version "v1.0" \
    --type core

# Process multiple PDFs
python -m scripts.maintenance.process_rulebook_pdf data/rulebooks/*.pdf --type core

# Process without storing in database
python -m scripts.maintenance.process_rulebook_pdf data/rulebooks/faq.pdf --skip-database

# Verbose output
python -m scripts.maintenance.process_rulebook_pdf data/rulebook.pdf --verbose
```

## What Gets Extracted

For each rulebook PDF, the system extracts:

1. **Rulebook Metadata**
   - Title, type, version
   - PDF classification (text-based, scanned, mixed)
   - Processing timestamp
   - Quality metrics

2. **Hierarchical Sections**
   - Section numbers and titles
   - Section content in multiple formats
   - Parent-child relationships
   - Page numbers

3. **Game Keywords**
   - Keyword terms and definitions
   - Categories (mechanic, resource, card_type)
   - Alternative terms
   - Examples and references

4. **FAQ Entries**
   - Questions and answers
   - Categories for searching
   - Related cards and sections
   - Question numbers

5. **Example Scenarios**
   - Example descriptions
   - Related sections
   - Diagram data

## Database Schema

The extracted data is stored in PostgreSQL tables:

- `rulebooks`: Rulebook documents
- `rule_sections`: Hierarchical rule sections
- `keywords`: Game terms and definitions
- `faq_entries`: FAQ entries and clarifications
- `rules_examples`: Example scenarios
- `rule_interactions`: Complex rule interactions

## Research Applications

Once processed, you can use the rules database for:

1. **Rules Analysis**: Study rule complexity and structure
2. **Keyword Research**: Analyze keyword usage patterns
3. **FAQ Mining**: Identify common confusion areas
4. **Cross-Reference**: Link rules to cards and scenarios
5. **Version Tracking**: Track rule changes over time
6. **Semantic Search**: Natural language queries

## Troubleshooting

### "pdf-inspector not found"
```bash
cd tools/pdf-inspector
maturin develop --release
```

### "Rust compiler not found"
```bash
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
source "$HOME/.cargo/env"
```

### Database connection errors
```bash
# Check database exists
psql -l | grep marvel_champions

# Run migrations
alembic upgrade head
```

### Poor extraction quality
- Ensure PDF is text-based (not scanned)
- Check PDF formatting is standard
- Try processing different rulebooks to compare

## Performance Expectations

- **Text-based PDFs**: ~200ms processing time
- **Classification**: ~20-50ms
- **Database storage**: ~500ms per rulebook
- **Accuracy**: 78% overall score (pdf-inspector benchmark)

## Next Steps

1. **Download Rulebooks**: Get official Marvel Champions rulebook PDFs
2. **Process PDFs**: Use the CLI tool to process them
3. **Query Database**: Use SQL or Python to analyze rules
4. **Build Analysis**: Create custom research queries
5. **Integrate**: Link rules to cards and scenarios

## Advanced Usage

### Custom Processing
```python
from pipeline.rules.pdf_processor import RulebookProcessor

processor = RulebookProcessor()

# Access raw classification data
classification = processor._classify_pdf("rules.pdf")
print(f"PDF Type: {classification['pdf_type']}")
print(f"Confidence: {classification['confidence']}")

# Extract only sections
sections = processor._parse_sections(markdown_content)

# Custom keyword detection
keywords = processor._parse_keywords(markdown_content, sections)
```

### Database Queries
```python
from database.connection import DatabaseManager
from database.rules_models import Rulebook, RuleSection, Keyword

db = DatabaseManager()

# Find all rulebooks
with db.get_sync_session() as session:
    rulebooks = session.query(Rulebook).all()

    # Find sections containing specific term
    sections = session.query(RuleSection).filter(
        RuleSection.content_text.like("%confused%")
    ).all()

    # Get all keywords with category
    keywords = session.query(Keyword).filter(
        Keyword.category == "mechanic"
    ).all()
```

## Support

For issues or questions:
1. Check the full documentation: `pipeline/rules/README.md`
2. Review the summary: `docs/RULES_PROCESSING_SUMMARY.md`
3. Test installation: `python scripts/test_pdf_processor.py`

## System Requirements

- Python 3.12+
- PostgreSQL 16+ (with JSON support)
- Rust compiler (for pdf-inspector)
- 4GB RAM minimum (8GB recommended)
- 100MB disk space for tools and dependencies
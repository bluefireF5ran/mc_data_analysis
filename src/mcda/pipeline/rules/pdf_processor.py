"""
PDF processing pipeline for Marvel Champions rulebooks using pdf-inspector.

This module processes rulebook PDFs and extracts structured rules data:
- Classify PDF type (text-based, scanned, mixed)
- Extract text with position awareness
- Parse hierarchical structure (sections, subsections)
- Identify keywords, definitions, examples
- Extract FAQ entries and clarifications
"""
import os
import re
import json
import hashlib
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime
import logging

try:
    import pdf_inspector
except ImportError:
    pdf_inspector = None
    logging.warning("pdf-inspector not available. Install with: maturin develop --release")

from loguru import logger
import pandas as pd

from mcda.db.rules_models import (
    Rulebook, RuleSection, Keyword, FAQEntry, RulesExample, RuleInteraction
)
from mcda.db.connection import DatabaseManager


@dataclass
class ProcessedRulebook:
    """Result of processing a rulebook PDF."""
    rulebook_id: str
    metadata: Dict[str, Any]
    sections: List[Dict[str, Any]]
    keywords: List[Dict[str, Any]]
    faqs: List[Dict[str, Any]]
    examples: List[Dict[str, Any]]
    processing_stats: Dict[str, Any]


class RulebookProcessor:
    """
    Process Marvel Champions rulebook PDFs using pdf-inspector.

    Extracts structured rules data from PDF rulebooks including:
    - Hierarchical section structure
    - Keywords and definitions
    - FAQ entries
    - Example scenarios
    - Rule interactions
    """

    def __init__(self, db_manager: Optional[DatabaseManager] = None):
        """
        Initialize rulebook processor.

        Args:
            db_manager: Optional database manager for storing results
        """
        if pdf_inspector is None:
            raise ImportError(
                "pdf-inspector is not installed. "
                "Build it with: cd tools/pdf-inspector && maturin develop --release"
            )

        self.db_manager = db_manager or DatabaseManager()

        # Regex patterns for Marvel Champions Rules Reference format
        self.section_pattern = re.compile(r'^##\s+(.+)$')  # ## SECTION_NAME
        self.subsection_pattern = re.compile(r'^###\s+(.+)$')  # ### Subsection Name
        self.glossary_keyword_pattern = re.compile(r'^\*\*([A-Z][A-Z\s\-/\'\(\)\d]+)\*\*\s+(.+)$')  # **KEYWORD** Definition
        self.faq_pattern = re.compile(r'^[Qq](\d+):?\s*(.+)$')  # FAQ questions
        self.example_pattern = re.compile(r'^EXAMPLE:\s*(.+)$', re.IGNORECASE)
        self.index_pattern = re.compile(r'^(.+)\s+\.\.\.\s+(\d+)$')  # Term ... Page number

    def process_pdf(self, pdf_path: str, rulebook_type: str = "core") -> ProcessedRulebook:
        """
        Process a rulebook PDF file.

        Args:
            pdf_path: Path to PDF file
            rulebook_type: Type of rulebook ('core', 'campaign', 'faq', 'tournament')

        Returns:
            ProcessedRulebook with extracted structured data
        """
        logger.info(f"Processing rulebook PDF: {pdf_path}")

        # Generate rulebook ID from file path
        rulebook_id = self._generate_rulebook_id(pdf_path)

        # First, classify the PDF
        classification = self._classify_pdf(pdf_path)

        # Extract content based on PDF type
        if classification['pdf_type'] == 'text_based':
            markdown_content = self._extract_text_based_pdf(pdf_path)
        else:
            # For scanned or mixed PDFs, we'd need OCR
            logger.warning(f"PDF type {classification['pdf_type']} may require OCR")
            markdown_content = self._extract_text_based_pdf(pdf_path)  # Try anyway

        # Parse structured content
        sections = self._parse_sections(markdown_content)
        keywords = self._parse_keywords(markdown_content, sections)
        faqs = self._parse_faqs(markdown_content)
        examples = self._parse_examples(markdown_content, sections)

        # Calculate processing statistics
        processing_stats = {
            'total_sections': len(sections),
            'total_keywords': len(keywords),
            'total_faqs': len(faqs),
            'total_examples': len(examples),
            'pdf_type': classification['pdf_type'],
            'confidence': classification.get('confidence', 0.0),
            'processing_time_seconds': classification.get('processing_time', 0)
        }

        # Create metadata
        metadata = {
            'source_file': str(pdf_path),
            'file_name': Path(pdf_path).name,
            'file_size_bytes': os.path.getsize(pdf_path),
            'rulebook_type': rulebook_type,
            'processing_timestamp': datetime.utcnow().isoformat(),
            'pdf_classification': classification,
            'table_of_contents': self._extract_table_of_contents(markdown_content)
        }

        logger.info(f"Processing complete: {len(sections)} sections, {len(keywords)} keywords, "
                   f"{len(faqs)} FAQs, {len(examples)} examples")

        return ProcessedRulebook(
            rulebook_id=rulebook_id,
            metadata=metadata,
            sections=sections,
            keywords=keywords,
            faqs=faqs,
            examples=examples,
            processing_stats=processing_stats
        )

    def store_processed_rulebook(self, processed: ProcessedRulebook,
                                 title: str, version: str = "v1.0") -> str:
        """
        Store processed rulebook data in database.

        Args:
            processed: Processed rulebook data
            title: Rulebook title
            version: Rulebook version

        Returns:
            Database ID of created rulebook
        """
        with self.db_manager.get_sync_session() as session:
            # Create rulebook entry
            rulebook = Rulebook(
                id=processed.rulebook_id,
                title=title,
                type_code=processed.metadata['rulebook_type'],
                pdf_path=processed.metadata['source_file'],
                version=version,
                pdf_type=processed.processing_stats['pdf_type'],
                processing_status='completed',
                processing_timestamp=datetime.utcnow(),
                total_pages=processed.metadata.get('total_pages', 0),
                table_of_contents=processed.metadata.get('table_of_contents', {}),
                pdf_metadata=processed.metadata,
                text_quality_score=processed.processing_stats.get('confidence', 0.0)
            )

            session.add(rulebook)
            session.flush()  # Get the ID

            # Store sections
            for section_data in processed.sections:
                section = RuleSection(
                    id=self._generate_section_id(processed.rulebook_id, section_data['section_number']),
                    rulebook_id=processed.rulebook_id,
                    section_number=section_data['section_number'],
                    title=section_data['title'],
                    hierarchy_level=section_data['hierarchy_level'],
                    content_text=section_data['content'],
                    content_markdown=section_data.get('markdown', ''),
                    page_number=section_data.get('page_number'),
                    extraction_method='pdf-inspector',
                    extraction_confidence=section_data.get('confidence', 0.8)
                )
                session.add(section)

            # Store keywords
            for keyword_data in processed.keywords:
                keyword = Keyword(
                    id=self._generate_keyword_id(keyword_data['term']),
                    rulebook_id=processed.rulebook_id,
                    term=keyword_data['term'],
                    category=keyword_data.get('category', 'game_term'),
                    definition=keyword_data['definition'],
                    detailed_explanation=keyword_data.get('explanation'),
                    page_number=keyword_data.get('page_number'),
                    examples=keyword_data.get('examples', [])
                )
                session.add(keyword)

            # Store FAQs
            for faq_data in processed.faqs:
                faq = FAQEntry(
                    id=self._generate_faq_id(processed.rulebook_id, faq_data['question_number']),
                    rulebook_id=processed.rulebook_id,
                    question=faq_data['question'],
                    answer=faq_data['answer'],
                    category=faq_data.get('category', 'general'),
                    question_number=faq_data.get('question_number'),
                    keywords=faq_data.get('keywords', [])
                )
                session.add(faq)

            # Store examples
            for example_data in processed.examples:
                example = RulesExample(
                    id=self._generate_example_id(processed.rulebook_id, example_data.get('title', '')),
                    section_id=self._generate_section_id(processed.rulebook_id, example_data.get('section_number')),
                    title=example_data.get('title'),
                    description=example_data['description'],
                    page_number=example_data.get('page_number')
                )
                session.add(example)

            session.commit()
            logger.info(f"Stored rulebook {processed.rulebook_id} in database")

            return processed.rulebook_id

    def _classify_pdf(self, pdf_path: str) -> Dict[str, Any]:
        """Classify PDF type using pdf-inspector."""
        try:
            result = pdf_inspector.classify_pdf(pdf_path)
            return {
                'pdf_type': result.pdf_type.lower(),
                'confidence': result.confidence if hasattr(result, 'confidence') else 1.0,
                'pages_needing_ocr': result.pages_needing_ocr if hasattr(result, 'pages_needing_ocr') else []
            }
        except Exception as e:
            logger.error(f"Error classifying PDF: {e}")
            return {
                'pdf_type': 'unknown',
                'confidence': 0.0,
                'error': str(e)
            }

    def _extract_text_based_pdf(self, pdf_path: str) -> str:
        """Extract text from text-based PDF using pdf-inspector."""
        try:
            result = pdf_inspector.process_pdf(pdf_path)
            if result and result.markdown:
                return result.markdown
            else:
                logger.warning(f"No markdown extracted from {pdf_path}")
                return ""
        except Exception as e:
            logger.error(f"Error extracting PDF: {e}")
            return ""

    def _parse_sections(self, markdown_content: str) -> List[Dict[str, Any]]:
        """Parse hierarchical sections from markdown content."""
        sections = []
        lines = markdown_content.split('\n')

        current_section = None
        current_subsection = None
        content_buffer = []
        section_counter = 0

        for line in lines:
            # Check for main sections (## SECTION_NAME)
            section_match = self.section_pattern.match(line.strip())
            if section_match:
                # Save previous section
                if current_section:
                    current_section['content'] = '\n'.join(content_buffer).strip()
                    sections.append(current_section)
                    content_buffer = []

                section_counter += 1
                section_title = section_match.group(1).strip()
                # Remove duplicate words (e.g., "GLOSSARY GLOSSARY" -> "GLOSSARY")
                section_title = ' '.join(dict.fromkeys(section_title.split()))

                current_section = {
                    'section_number': f"{section_counter}",
                    'title': section_title,
                    'hierarchy_level': 0,
                    'content': '',
                    'markdown': line
                }
                continue

            # Check for subsections (### Subsection Name)
            subsection_match = self.subsection_pattern.match(line.strip())
            if subsection_match and current_section:
                # Save current section content first
                if content_buffer:
                    current_section['content'] = '\n'.join(content_buffer).strip()
                    content_buffer = []

                # Create subsection
                subsection_title = subsection_match.group(1).strip()
                subsection = {
                    'section_number': f"{current_section['section_number']}.{len(sections) + 1}",
                    'title': subsection_title,
                    'hierarchy_level': 1,
                    'parent_section': current_section['section_number'],
                    'content': '',
                    'markdown': line
                }
                sections.append(subsection)
                continue

            # Accumulate content
            if line.strip():
                content_buffer.append(line)

        # Don't forget the last section
        if current_section:
            if content_buffer:
                current_section['content'] = '\n'.join(content_buffer).strip()
            sections.append(current_section)

        return sections

    def _parse_keywords(self, markdown_content: str, sections: List[Dict]) -> List[Dict[str, Any]]:
        """Parse keywords and definitions from content."""
        keywords = []
        lines = markdown_content.split('\n')

        in_glossary = False
        current_keyword = None
        definition_buffer = []

        for line in lines:
            # Check if we're entering the GLOSSARY section (must be ## heading with GLOSSARY)
            if line.startswith('## ') and 'GLOSSARY' in line.upper():
                in_glossary = True
                continue

            # Check if we're leaving the GLOSSARY section (next ## heading that's not GLOSSARY)
            if in_glossary and line.startswith('## ') and 'GLOSSARY' not in line:
                in_glossary = False
                # Save any remaining keyword
                if current_keyword and definition_buffer:
                    current_keyword['definition'] = ' '.join(definition_buffer).strip()
                    keywords.append(current_keyword)
                    current_keyword = None
                    definition_buffer = []
                continue

            # Only process keywords when in glossary section
            if not in_glossary:
                continue

            # Check for glossary keyword pattern: **KEYWORD** Definition
            keyword_match = self.glossary_keyword_pattern.match(line.strip())
            if keyword_match:
                # Save previous keyword if exists
                if current_keyword and definition_buffer:
                    current_keyword['definition'] = ' '.join(definition_buffer).strip()
                    keywords.append(current_keyword)
                    definition_buffer = []

                term = keyword_match.group(1).strip()
                first_definition = keyword_match.group(2).strip()

                # Skip if too short or too long (likely a false positive)
                if len(term) < 2 or len(term) > 60:
                    continue

                current_keyword = {
                    'term': term,
                    'definition': first_definition,
                    'category': self._categorize_keyword(term),
                    'explanation': None,
                    'examples': []
                }

                if first_definition:
                    definition_buffer = [first_definition]
                else:
                    definition_buffer = []
                continue

            # Accumulate definition content for current keyword
            if current_keyword and line.strip():
                # Skip index lines (e.g., "Ability ... 4")
                if self.index_pattern.match(line.strip()):
                    continue

                definition_buffer.append(line.strip())

        # Don't forget the last keyword
        if current_keyword and definition_buffer:
            current_keyword['definition'] = ' '.join(definition_buffer).strip()
            keywords.append(current_keyword)

        return keywords

    def _parse_faqs(self, markdown_content: str) -> List[Dict[str, Any]]:
        """Parse FAQ entries from content."""
        faqs = []
        lines = markdown_content.split('\n')

        in_faq_section = False
        current_question = None
        question_number = 0

        for line in lines:
            # Check if we're entering an FAQ section
            if 'FAQ' in line.upper() and line.startswith('##'):
                in_faq_section = True
                continue

            # Check if we're leaving the FAQ section
            if in_faq_section and line.startswith('##') and 'FAQ' not in line:
                in_faq_section = False
                # Save any remaining FAQ
                if current_question and current_question['answer'].strip():
                    faqs.append(current_question)
                    current_question = None
                continue

            # Only process FAQs when in FAQ section
            if not in_faq_section:
                continue

            # Look for FAQ patterns - try multiple formats
            faq_match = self.faq_pattern.match(line.strip())
            if faq_match:
                # Save previous FAQ if exists
                if current_question and current_question['answer'].strip():
                    faqs.append(current_question)

                question_number = int(faq_match.group(1))
                current_question = {
                    'question_number': f"Q{question_number}",
                    'question': faq_match.group(2).strip(),
                    'answer': '',
                    'category': 'general',
                    'keywords': []
                }
                continue

            # If we have a current question, accumulate answer text
            if current_question and line.strip():
                # Look for "A:" pattern or just continue accumulating
                if line.strip().upper().startswith('A:') or line.strip().upper().startswith('A.'):
                    continue  # Skip the "A:" marker
                elif not self.faq_pattern.match(line.strip()):
                    current_question['answer'] += line.strip() + ' '

        # Don't forget the last FAQ
        if current_question and current_question['answer'].strip():
            faqs.append(current_question)

        return faqs

    def _parse_examples(self, markdown_content: str, sections: List[Dict]) -> List[Dict[str, Any]]:
        """Parse example scenarios from content."""
        examples = []

        lines = markdown_content.split('\n')
        current_example = None
        current_section = None

        for line in lines:
            example_match = self.example_pattern.match(line.strip())
            if example_match:
                # Save previous example
                if current_example and current_example['description']:
                    examples.append(current_example)

                current_example = {
                    'title': example_match.group(1).strip(),
                    'description': '',
                    'section_number': current_section['section_number'] if current_section else None
                }
                continue

            # Update current section
            section_match = self.section_pattern.match(line.strip())
            if section_match:
                section_title = section_match.group(1).strip()
                # Remove duplicate words
                section_title = ' '.join(dict.fromkeys(section_title.split()))
                current_section = {
                    'section_number': section_title,  # Use title as identifier for now
                    'title': section_title
                }

            # Accumulate example description
            if current_example and line.strip():
                current_example['description'] += line.strip() + ' '

        # Don't forget the last example
        if current_example and current_example['description'].strip():
            examples.append(current_example)

        return examples

    def _extract_table_of_contents(self, markdown_content: str) -> Dict[str, Any]:
        """Extract table of contents structure."""
        # Look for TOC patterns (e.g., "1.0 Game Overview ....... 3")
        toc_pattern = re.compile(r'^(\d+\.\d+)\s+(.+?)\s+\.{3,}\s+(\d+)$', re.MULTILINE)

        toc_entries = []
        for match in toc_pattern.finditer(markdown_content):
            toc_entries.append({
                'section_number': match.group(1),
                'title': match.group(2).strip(),
                'page_number': int(match.group(3))
            })

        return {'entries': toc_entries}

    def _categorize_keyword(self, term: str) -> str:
        """Categorize a keyword by type."""
        # Game mechanics
        if term in ['DAZE', 'TOUGH', 'STUN', 'CONFUSED']:
            return 'mechanic'
        # Resource types
        elif term in ['ENERGY', 'MENTAL', 'PHYSICAL', 'WILD']:
            return 'resource'
        # Card types
        elif term in ['ALLY', 'EVENT', 'UPGRADE', 'SUPPORT']:
            return 'card_type'
        # Default
        else:
            return 'game_term'

    def _generate_rulebook_id(self, pdf_path: str) -> str:
        """Generate unique rulebook ID from file path."""
        file_hash = hashlib.md5(pdf_path.encode()).hexdigest()[:8]
        file_name = Path(pdf_path).stem
        clean_name = re.sub(r'[^a-zA-Z0-9]', '_', file_name).lower()
        return f"rb_{clean_name}_{file_hash}"

    def _generate_section_id(self, rulebook_id: str, section_number: str) -> str:
        """Generate unique section ID."""
        clean_number = section_number.replace('.', '_')
        return f"{rulebook_id}_sec_{clean_number}"

    def _generate_keyword_id(self, term: str) -> str:
        """Generate unique keyword ID."""
        clean_term = re.sub(r'[^a-zA-Z0-9]', '_', term).lower()
        return f"kw_{clean_term}"

    def _generate_faq_id(self, rulebook_id: str, question_number: str) -> str:
        """Generate unique FAQ ID."""
        return f"{rulebook_id}_faq_{question_number}"

    def _generate_example_id(self, rulebook_id: str, title: str) -> str:
        """Generate unique example ID."""
        clean_title = re.sub(r'[^a-zA-Z0-9]', '_', title).lower()[:20]
        return f"{rulebook_id}_ex_{clean_title}"


def process_rulebook_file(pdf_path: str, title: str,
                          rulebook_type: str = "core",
                          version: str = "v1.0") -> str:
    """
    Convenience function to process a rulebook PDF file.

    Args:
        pdf_path: Path to PDF file
        title: Rulebook title
        rulebook_type: Type of rulebook ('core', 'campaign', 'faq', 'tournament')
        version: Rulebook version

    Returns:
        Database ID of created rulebook
    """
    processor = RulebookProcessor()
    processed = processor.process_pdf(pdf_path, rulebook_type)
    return processor.store_processed_rulebook(processed, title, version)
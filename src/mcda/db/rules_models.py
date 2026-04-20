"""
Database models for Marvel Champions rules data.

Stores structured rules data from rulebook PDFs including:
- Rule sections and subsections
- Keywords and game terms
- Card abilities and mechanics
- FAQs and clarifications
- Rules interactions and edge cases
"""
from sqlalchemy import Column, String, Text, Integer, ForeignKey, Boolean, DateTime, JSON, Float, Table
from sqlalchemy.orm import relationship
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime
from typing import Optional, List, Dict, Any

Base = declarative_base()


class Rulebook(Base):
    """
    Represents a Marvel Champions rulebook or document.

    Rulebooks can be:
    - Core rulebooks (Rules of the Road)
    - Campaign rulebooks (Campaign guides)
    - FAQ/errata documents
    - Tournament regulations
    """
    __tablename__ = "rulebooks"

    # Primary identifiers
    id = Column(String(50), primary_key=True)
    title = Column(String(255), nullable=False, index=True)
    type_code = Column(String(50), nullable=False, index=True)  # 'core', 'campaign', 'faq', 'tournament'

    # Source information
    source_url = Column(String(500))
    pdf_path = Column(String(500))
    version = Column(String(20))  # e.g., "v1.0", "v2.1"

    # Processing metadata
    pdf_type = Column(String(50))  # From pdf-inspector: 'text_based', 'scanned', etc.
    processing_status = Column(String(20), default="pending")  # 'pending', 'processing', 'completed', 'failed'
    processing_timestamp = Column(DateTime, default=datetime.utcnow)

    # Document structure
    total_pages = Column(Integer)
    table_of_contents = Column(JSON)  # Structured TOC data
    pdf_metadata = Column(JSON)  # Additional PDF metadata (renamed from 'metadata' to avoid SQLAlchemy reserved word)

    # Quality metrics
    text_quality_score = Column(Float)  # OCR/extraction quality
    structure_quality_score = Column(Float)  # How well structured the content is

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    sections = relationship("RuleSection", back_populates="rulebook", cascade="all, delete-orphan")
    keywords = relationship("Keyword", back_populates="rulebook", cascade="all, delete-orphan")
    faqs = relationship("FAQEntry", back_populates="rulebook", cascade="all, delete-orphan")


class RuleSection(Base):
    """
    Represents a section or subsection within a rulebook.

    Sections form a hierarchical structure representing the organization
    of rules in the rulebook (e.g., "1.0 Game Overview" -> "1.1 Components").
    """
    __tablename__ = "rule_sections"

    id = Column(String(50), primary_key=True)
    rulebook_id = Column(String(50), ForeignKey("rulebooks.id"), nullable=False)

    # Section structure
    section_number = Column(String(20))  # e.g., "1.0", "1.1", "A.1"
    title = Column(String(255), nullable=False)
    parent_section_id = Column(String(50), ForeignKey("rule_sections.id"))

    # Level in hierarchy (0 = top-level section)
    hierarchy_level = Column(Integer, default=0)
    page_number = Column(Integer)

    # Content
    content_text = Column(Text, nullable=False)
    content_html = Column(Text)  # Formatted HTML version
    content_markdown = Column(Text)  # Markdown version from pdf-inspector

    # Classification
    section_type = Column(String(50))  # 'rules', 'setup', 'example', 'glossary', etc.
    tags = Column(JSON)  # Tags for categorization

    # Extraction metadata
    extraction_confidence = Column(Float)  # Confidence in extraction accuracy
    extraction_method = Column(String(50))  # 'pdf-inspector', 'ocr', 'manual'

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    rulebook = relationship("Rulebook", back_populates="sections")
    parent_section = relationship("RuleSection", remote_side=[id], backref="subsections")
    related_keywords = relationship("Keyword", secondary="section_keywords", back_populates="sections")
    examples = relationship("RulesExample", back_populates="section", cascade="all, delete-orphan")


class Keyword(Base):
    """
    Represents a game keyword or term with its definition.

    Keywords include:
    - Game mechanics (daze, tough, stun)
    - Card types (ally, event, upgrade)
    - Icons (energy, mental, physical)
    - Game terms (stage, boost, thwart)
    """
    __tablename__ = "keywords"

    id = Column(String(50), primary_key=True)
    rulebook_id = Column(String(50), ForeignKey("rulebooks.id"), nullable=False)

    # Keyword information
    term = Column(String(100), nullable=False, index=True)
    alternative_terms = Column(JSON)  # Alternative names or abbreviations
    category = Column(String(50))  # 'mechanic', 'icon', 'card_type', 'game_term'

    # Definition
    definition = Column(Text, nullable=False)
    detailed_explanation = Column(Text)
    ruling_notes = Column(Text)  # Official rulings or clarifications

    # Examples and references
    examples = Column(JSON)  # Array of examples
    related_cards = Column(JSON)  # References to cards that use this keyword
    see_also = Column(JSON)  # Related keywords

    # Extraction metadata
    source_section_id = Column(String(50), ForeignKey("rule_sections.id"))
    page_number = Column(Integer)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    rulebook = relationship("Rulebook", back_populates="keywords")
    sections = relationship("RuleSection", secondary="section_keywords", back_populates="related_keywords")


class RulesExample(Base):
    """
    Represents an example scenario or diagram in the rules.

    Examples help illustrate complex rules and interactions.
    """
    __tablename__ = "rules_examples"

    id = Column(String(50), primary_key=True)
    section_id = Column(String(50), ForeignKey("rule_sections.id"), nullable=False)

    # Example information
    title = Column(String(255))
    example_type = Column(String(50))  # 'scenario', 'diagram', 'illustration'

    # Content
    description = Column(Text, nullable=False)
    diagram_data = Column(JSON)  # Structured diagram information

    # Context
    page_number = Column(Integer)
    illustrates_rules = Column(JSON)  # Array of rule IDs this example demonstrates

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    section = relationship("RuleSection", back_populates="examples")


class FAQEntry(Base):
    """
    Represents a FAQ entry or official clarification.

    FAQs address common questions and edge cases not covered
    in the main rulebook.
    """
    __tablename__ = "faq_entries"

    id = Column(String(50), primary_key=True)
    rulebook_id = Column(String(50), ForeignKey("rulebooks.id"), nullable=False)

    # FAQ information
    question = Column(Text, nullable=False)
    answer = Column(Text, nullable=False)

    # Classification
    category = Column(String(100))  # 'rules', 'cards', 'campaign', 'multiplayer'
    keywords = Column(JSON)  # Relevant keywords for searching

    # References
    related_cards = Column(JSON)  # Cards mentioned in the FAQ
    related_sections = Column(JSON)  # Rule sections referenced
    official_source = Column(String(255))  # Where this FAQ originated

    # Metadata
    publication_date = Column(DateTime)
    last_updated = Column(DateTime)
    question_number = Column(String(20))  # e.g., "1.1", "2.3"

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    rulebook = relationship("Rulebook", back_populates="faqs")


class RuleInteraction(Base):
    """
    Represents complex rule interactions and edge cases.

    These are specific scenarios where multiple rules interact
    in ways that may not be immediately obvious.
    """
    __tablename__ = "rule_interactions"

    id = Column(String(50), primary_key=True)

    # Interaction information
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)

    # Rules involved
    involved_rules = Column(JSON)  # Array of rule references
    involved_keywords = Column(JSON)  # Array of keyword references
    involved_cards = Column(JSON)  # Cards in this interaction

    # Resolution
    resolution = Column(Text, nullable=False)
    reasoning = Column(Text)

    # Classification
    interaction_type = Column(String(50))  # 'timing', 'priority', 'cumulative', etc.
    complexity_level = Column(String(20))  # 'simple', 'moderate', 'complex'

    # References
    source_section_id = Column(String(50), ForeignKey("rule_sections.id"))
    official_ruling = Column(Text)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


# Association table for many-to-many relationship between sections and keywords
section_keywords = Table(
    'section_keywords',
    Base.metadata,
    Column('section_id', String(50), ForeignKey('rule_sections.id'), primary_key=True),
    Column('keyword_id', String(50), ForeignKey('keywords.id'), primary_key=True),
    Column('relevance_score', Float, default=1.0),  # How relevant the keyword is to this section
    Column('created_at', DateTime, default=datetime.utcnow)
)
"""
Add rules database schema migration

Creates tables for storing structured Marvel Champions rules data:
- rulebooks: Rulebook documents and metadata
- rule_sections: Hierarchical rule sections
- keywords: Game keywords and terms
- rules_examples: Example scenarios and diagrams
- faq_entries: FAQ entries and clarifications
- rule_interactions: Complex rule interactions
"""
from alembic import op
import sqlalchemy as sa
from datetime import datetime


# revision identifiers, used by Alembic.
revision = '002_rules_schema'
down_revision = '001_initial_schema'
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create rules database tables."""

    # Create rulebooks table
    op.create_table(
        'rulebooks',
        sa.Column('id', sa.String(50), primary_key=True),
        sa.Column('title', sa.String(255), nullable=False),
        sa.Column('type_code', sa.String(50), nullable=False),
        sa.Column('source_url', sa.String(500)),
        sa.Column('pdf_path', sa.String(500)),
        sa.Column('version', sa.String(20)),
        sa.Column('pdf_type', sa.String(50)),
        sa.Column('processing_status', sa.String(20), default='pending'),
        sa.Column('processing_timestamp', sa.DateTime, default=datetime.utcnow),
        sa.Column('total_pages', sa.Integer),
        sa.Column('table_of_contents', sa.JSON),
        sa.Column('pdf_metadata', sa.JSON),
        sa.Column('text_quality_score', sa.Float),
        sa.Column('structure_quality_score', sa.Float),
        sa.Column('created_at', sa.DateTime, default=datetime.utcnow, nullable=False),
        sa.Column('updated_at', sa.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False),
    )
    op.create_index('ix_rulebooks_title', 'rulebooks', ['title'])
    op.create_index('ix_rulebooks_type_code', 'rulebooks', ['type_code'])
    op.create_index('ix_rulebooks_processing_status', 'rulebooks', ['processing_status'])

    # Create rule_sections table
    op.create_table(
        'rule_sections',
        sa.Column('id', sa.String(50), primary_key=True),
        sa.Column('rulebook_id', sa.String(50), sa.ForeignKey('rulebooks.id'), nullable=False),
        sa.Column('section_number', sa.String(20)),
        sa.Column('title', sa.String(255), nullable=False),
        sa.Column('parent_section_id', sa.String(50), sa.ForeignKey('rule_sections.id')),
        sa.Column('hierarchy_level', sa.Integer, default=0),
        sa.Column('page_number', sa.Integer),
        sa.Column('content_text', sa.Text, nullable=False),
        sa.Column('content_html', sa.Text),
        sa.Column('content_markdown', sa.Text),
        sa.Column('section_type', sa.String(50)),
        sa.Column('tags', sa.JSON),
        sa.Column('extraction_confidence', sa.Float),
        sa.Column('extraction_method', sa.String(50)),
        sa.Column('created_at', sa.DateTime, default=datetime.utcnow, nullable=False),
        sa.Column('updated_at', sa.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False),
    )
    op.create_index('ix_rule_sections_rulebook_id', 'rule_sections', ['rulebook_id'])
    op.create_index('ix_rule_sections_parent_section_id', 'rule_sections', ['parent_section_id'])
    op.create_index('ix_rule_sections_section_number', 'rule_sections', ['section_number'])

    # Create keywords table
    op.create_table(
        'keywords',
        sa.Column('id', sa.String(50), primary_key=True),
        sa.Column('rulebook_id', sa.String(50), sa.ForeignKey('rulebooks.id'), nullable=False),
        sa.Column('term', sa.String(100), nullable=False),
        sa.Column('alternative_terms', sa.JSON),
        sa.Column('category', sa.String(50)),
        sa.Column('definition', sa.Text, nullable=False),
        sa.Column('detailed_explanation', sa.Text),
        sa.Column('ruling_notes', sa.Text),
        sa.Column('examples', sa.JSON),
        sa.Column('related_cards', sa.JSON),
        sa.Column('see_also', sa.JSON),
        sa.Column('source_section_id', sa.String(50)),
        sa.Column('page_number', sa.Integer),
        sa.Column('created_at', sa.DateTime, default=datetime.utcnow, nullable=False),
        sa.Column('updated_at', sa.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False),
    )
    op.create_index('ix_keywords_term', 'keywords', ['term'])
    op.create_index('ix_keywords_category', 'keywords', ['category'])
    op.create_index('ix_keywords_rulebook_id', 'keywords', ['rulebook_id'])

    # Create rules_examples table
    op.create_table(
        'rules_examples',
        sa.Column('id', sa.String(50), primary_key=True),
        sa.Column('section_id', sa.String(50), sa.ForeignKey('rule_sections.id'), nullable=False),
        sa.Column('title', sa.String(255)),
        sa.Column('example_type', sa.String(50)),
        sa.Column('description', sa.Text, nullable=False),
        sa.Column('diagram_data', sa.JSON),
        sa.Column('page_number', sa.Integer),
        sa.Column('illustrates_rules', sa.JSON),
        sa.Column('created_at', sa.DateTime, default=datetime.utcnow, nullable=False),
        sa.Column('updated_at', sa.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False),
    )
    op.create_index('ix_rules_examples_section_id', 'rules_examples', ['section_id'])

    # Create faq_entries table
    op.create_table(
        'faq_entries',
        sa.Column('id', sa.String(50), primary_key=True),
        sa.Column('rulebook_id', sa.String(50), sa.ForeignKey('rulebooks.id'), nullable=False),
        sa.Column('question', sa.Text, nullable=False),
        sa.Column('answer', sa.Text, nullable=False),
        sa.Column('category', sa.String(100)),
        sa.Column('keywords', sa.JSON),
        sa.Column('related_cards', sa.JSON),
        sa.Column('related_sections', sa.JSON),
        sa.Column('official_source', sa.String(255)),
        sa.Column('publication_date', sa.DateTime),
        sa.Column('last_updated', sa.DateTime),
        sa.Column('question_number', sa.String(20)),
        sa.Column('created_at', sa.DateTime, default=datetime.utcnow, nullable=False),
        sa.Column('updated_at', sa.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False),
    )
    op.create_index('ix_faq_entries_rulebook_id', 'faq_entries', ['rulebook_id'])
    op.create_index('ix_faq_entries_category', 'faq_entries', ['category'])

    # Create rule_interactions table
    op.create_table(
        'rule_interactions',
        sa.Column('id', sa.String(50), primary_key=True),
        sa.Column('title', sa.String(255), nullable=False),
        sa.Column('description', sa.Text, nullable=False),
        sa.Column('involved_rules', sa.JSON),
        sa.Column('involved_keywords', sa.JSON),
        sa.Column('involved_cards', sa.JSON),
        sa.Column('resolution', sa.Text, nullable=False),
        sa.Column('reasoning', sa.Text),
        sa.Column('interaction_type', sa.String(50)),
        sa.Column('complexity_level', sa.String(20)),
        sa.Column('source_section_id', sa.String(50)),
        sa.Column('official_ruling', sa.Text),
        sa.Column('created_at', sa.DateTime, default=datetime.utcnow, nullable=False),
        sa.Column('updated_at', sa.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False),
    )

    # Create association table for section-keywords relationship
    op.create_table(
        'section_keywords',
        sa.Column('section_id', sa.String(50), sa.ForeignKey('rule_sections.id'), primary_key=True),
        sa.Column('keyword_id', sa.String(50), sa.ForeignKey('keywords.id'), primary_key=True),
        sa.Column('relevance_score', sa.Float, default=1.0),
        sa.Column('created_at', sa.DateTime, default=datetime.utcnow),
    )
    op.create_index('ix_section_keywords_section_id', 'section_keywords', ['section_id'])
    op.create_index('ix_section_keywords_keyword_id', 'section_keywords', ['keyword_id'])


def downgrade() -> None:
    """Drop rules database tables."""

    op.drop_table('section_keywords')
    op.drop_table('rule_interactions')
    op.drop_table('faq_entries')
    op.drop_table('rules_examples')
    op.drop_table('keywords')
    op.drop_table('rule_sections')
    op.drop_table('rulebooks')
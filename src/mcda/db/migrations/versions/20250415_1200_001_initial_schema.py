"""
Initial database schema migration

Creates all core tables for the Marvel Champions Research Platform:
- cards: All Marvel Champions cards
- card_sets: Card sets/expansions
- card_packs: Physical card packs
- scenarios: Game scenarios with encounter deck information
- data_versions: Data versioning for reproducibility
- processing_runs: Audit trail for data processing
"""
from alembic import op
import sqlalchemy as sa
from datetime import datetime


# revision identifiers, used by Alembic.
revision = '001_initial_schema'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create all database tables."""

    # Create card_sets table
    op.create_table(
        'card_sets',
        sa.Column('code', sa.String(100), primary_key=True),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('type_code', sa.String(50)),
        sa.Column('release_date', sa.DateTime),
    )
    op.create_index('ix_card_sets_name', 'card_sets', ['name'])

    # Create card_packs table
    op.create_table(
        'card_packs',
        sa.Column('code', sa.String(50), primary_key=True),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('set_code', sa.String(100), sa.ForeignKey('card_sets.code')),
    )
    op.create_index('ix_card_packs_name', 'card_packs', ['name'])

    # Create cards table
    op.create_table(
        'cards',
        sa.Column('code', sa.String(20), primary_key=True),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('type_code', sa.String(50), nullable=False),
        sa.Column('faction_code', sa.String(50)),
        sa.Column('set_code', sa.String(100), nullable=False),
        sa.Column('pack_code', sa.String(50), sa.ForeignKey('card_packs.code')),

        # Combat stats
        sa.Column('attack', sa.Float),
        sa.Column('scheme', sa.Float),
        sa.Column('defense', sa.Float),
        sa.Column('thwart', sa.Float),
        sa.Column('health', sa.Integer),
        sa.Column('hand_size', sa.Integer),
        sa.Column('recover', sa.Integer),

        # Costs and resources
        sa.Column('cost', sa.Integer),
        sa.Column('attack_cost', sa.Integer),
        sa.Column('thwart_cost', sa.Integer),
        sa.Column('resource_mental', sa.Integer),
        sa.Column('resource_physical', sa.Integer),
        sa.Column('resource_energy', sa.Integer),
        sa.Column('resource_wild', sa.Integer),

        # Card metadata
        sa.Column('quantity', sa.Integer, default=1),
        sa.Column('deck_limit', sa.Integer),
        sa.Column('is_unique', sa.Boolean, default=False),
        sa.Column('position', sa.Integer),
        sa.Column('octgn_id', sa.String(100)),

        # Stage and boost (for encounter cards)
        sa.Column('stage', sa.String(10)),
        sa.Column('boost', sa.Float),
        sa.Column('health_per_hero', sa.Boolean, default=False),

        # Text fields
        sa.Column('text', sa.Text),
        sa.Column('traits', sa.Text),
        sa.Column('flavor', sa.Text),

        # Enhanced fields for analytics
        sa.Column('text_json', sa.JSON),
        sa.Column('meta_json', sa.JSON),

        # Timestamps
        sa.Column('created_at', sa.DateTime, default=datetime.utcnow, nullable=False),
        sa.Column('updated_at', sa.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False),
    )

    # Create indexes for cards
    op.create_index('ix_cards_name', 'cards', ['name'])
    op.create_index('ix_cards_type_code', 'cards', ['type_code'])
    op.create_index('ix_cards_faction_code', 'cards', ['faction_code'])
    op.create_index('ix_cards_set_code', 'cards', ['set_code'])
    op.create_index('ix_cards_pack_code', 'cards', ['pack_code'])
    op.create_index('ix_cards_name_type', 'cards', ['name', 'type_code'])
    op.create_index('ix_cards_set_type', 'cards', ['set_code', 'type_code'])

    # Create check constraints
    op.create_check_constraint('ck_cards_cost_nonnegative', 'cards', 'cost >= 0')
    op.create_check_constraint('ck_cards_quantity_nonnegative', 'cards', 'quantity >= 0')

    # Create scenarios table
    op.create_table(
        'scenarios',
        sa.Column('scenario_id', sa.String(100), primary_key=True),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('set_code', sa.String(100)),

        # Encounter deck composition
        sa.Column('mandatory_sets', sa.ARRAY(sa.String), default=list),
        sa.Column('optional_sets', sa.ARRAY(sa.String), default=list),
        sa.Column('standard_variant', sa.String(100)),
        sa.Column('expert_variant', sa.String(100)),

        # Starting conditions
        sa.Column('starting_envs', sa.ARRAY(sa.String), default=list),
        sa.Column('starting_sides', sa.ARRAY(sa.String), default=list),

        # Special scenarios
        sa.Column('multi_deck', sa.Boolean, default=False),

        # Enhanced fields for analytics
        sa.Column('text_json', sa.JSON),
        sa.Column('difficulty_metrics', sa.JSON),

        # Timestamps
        sa.Column('created_at', sa.DateTime, default=datetime.utcnow, nullable=False),
        sa.Column('updated_at', sa.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False),
    )

    op.create_index('ix_scenarios_name', 'scenarios', ['name'])
    op.create_index('ix_scenarios_set_code', 'scenarios', ['set_code'])
    op.create_index('ix_scenarios_multi_deck', 'scenarios', ['multi_deck'])

    # Create data_versions table
    op.create_table(
        'data_versions',
        sa.Column('id', sa.String(50), primary_key=True),
        sa.Column('timestamp', sa.DateTime, default=datetime.utcnow, nullable=False),

        # Change tracking
        sa.Column('changes_added', sa.Integer, default=0),
        sa.Column('changes_modified', sa.Integer, default=0),
        sa.Column('changes_deleted', sa.Integer, default=0),

        # Source information
        sa.Column('marvelsdb_commit', sa.String(100)),
        sa.Column('source_url', sa.String(500)),

        # Processing metadata
        sa.Column('processing_duration_seconds', sa.Float),
        sa.Column('processing_status', sa.String(20)),
        sa.Column('error_message', sa.Text),

        # Data quality metrics
        sa.Column('quality_score', sa.Float),
        sa.Column('validation_errors', sa.Integer, default=0),

        # Additional metadata
        sa.Column('metadata', sa.JSON),
    )

    op.create_index('ix_data_versions_timestamp', 'data_versions', ['timestamp'])

    # Create processing_runs table
    op.create_table(
        'processing_runs',
        sa.Column('run_id', sa.String(50), primary_key=True),
        sa.Column('timestamp', sa.DateTime, default=datetime.utcnow, nullable=False),

        # Input/output versions
        sa.Column('input_version_id', sa.String(50), sa.ForeignKey('data_versions.id')),
        sa.Column('output_version_id', sa.String(50), sa.ForeignKey('data_versions.id')),

        # Processing status
        sa.Column('status', sa.String(20), nullable=False),
        sa.Column('processing_stage', sa.String(50)),

        # Performance metrics
        sa.Column('duration_seconds', sa.Float),
        sa.Column('memory_used_mb', sa.Float),
        sa.Column('cpu_percent', sa.Float),

        # Results
        sa.Column('cards_processed', sa.Integer, default=0),
        sa.Column('scenarios_processed', sa.Integer, default=0),
        sa.Column('errors_count', sa.Integer, default=0),

        # Error information
        sa.Column('error_message', sa.Text),
        sa.Column('stack_trace', sa.Text),
    )

    op.create_index('ix_processing_runs_timestamp', 'processing_runs', ['timestamp'])
    op.create_index('ix_processing_runs_status', 'processing_runs', ['status'])


def downgrade() -> None:
    """Drop all database tables."""

    op.drop_table('processing_runs')
    op.drop_table('data_versions')
    op.drop_table('scenarios')
    op.drop_table('cards')
    op.drop_table('card_packs')
    op.drop_table('card_sets')
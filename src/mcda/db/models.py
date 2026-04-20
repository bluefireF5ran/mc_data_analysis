"""
Database models for Marvel Champions Research Platform.

Defines SQLAlchemy models for cards, scenarios, and related entities.
"""
from sqlalchemy import (
    Column, String, Integer, Float, Boolean, Text, DateTime,
    ForeignKey, Index, JSON, ARRAY, CheckConstraint
)
from sqlalchemy.orm import DeclarativeBase, relationship
from sqlalchemy.sql import func
from datetime import datetime
from typing import Optional, List


class Base(DeclarativeBase):
    """Base class for all models."""
    pass


class Card(Base):
    """
    Card model representing all Marvel Champions cards.

    Based on the structure from raw_cards.parquet with enhanced fields
    for research analytics.
    """
    __tablename__ = "cards"

    # Primary identifiers
    code = Column(String(20), primary_key=True)
    name = Column(String(255), nullable=False, index=True)
    type_code = Column(String(50), nullable=False, index=True)
    faction_code = Column(String(50), index=True)
    set_code = Column(String(100), nullable=False, index=True)
    pack_code = Column(String(50), index=True)

    # Combat stats
    attack = Column(Float)
    scheme = Column(Float)
    defense = Column(Float)
    thwart = Column(Float)
    health = Column(Integer)
    hand_size = Column(Integer)
    recover = Column(Integer)

    # Costs and resources
    cost = Column(Integer)
    attack_cost = Column(Integer)
    thwart_cost = Column(Integer)
    resource_mental = Column(Integer)
    resource_physical = Column(Integer)
    resource_energy = Column(Integer)
    resource_wild = Column(Integer)

    # Card metadata
    quantity = Column(Integer, default=1)
    deck_limit = Column(Integer)
    is_unique = Column(Boolean, default=False)
    position = Column(Integer)
    octgn_id = Column(String(100))

    # Stage and boost (for encounter cards)
    stage = Column(String(10))
    boost = Column(Float)
    health_per_hero = Column(Boolean, default=False)

    # Text fields
    text = Column(Text)
    traits = Column(Text)
    flavor = Column(Text)

    # Enhanced fields for analytics
    text_json = Column(JSON)  # Structured card text data
    meta_json = Column(JSON)   # Additional metadata

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    set = relationship("CardSet", back_populates="cards")
    pack = relationship("CardPack", back_populates="cards")

    # Indexes
    __table_args__ = (
        Index('ix_cards_name_type', 'name', 'type_code'),
        Index('ix_cards_set_type', 'set_code', 'type_code'),
        CheckConstraint('cost >= 0', name='ck_cards_cost_nonnegative'),
        CheckConstraint('quantity >= 0', name='ck_cards_quantity_nonnegative'),
    )

    def __repr__(self):
        return f"<Card(code='{self.code}', name='{self.name}', type='{self.type_code}')>"

    def to_dict(self):
        """Convert card to dictionary for API responses."""
        return {
            'code': self.code,
            'name': self.name,
            'type_code': self.type_code,
            'faction_code': self.faction_code,
            'set_code': self.set_code,
            'attack': self.attack,
            'scheme': self.scheme,
            'defense': self.defense,
            'thwart': self.thwart,
            'health': self.health,
            'cost': self.cost,
            'text': self.text,
            'traits': self.traits,
        }


class CardSet(Base):
    """Card set model for organizing cards by expansion/set."""
    __tablename__ = "card_sets"

    code = Column(String(100), primary_key=True)
    name = Column(String(255), nullable=False)
    type_code = Column(String(50))  # campaign, hero, villain, etc.
    release_date = Column(DateTime)

    # Relationships
    cards = relationship("Card", back_populates="set")

    def __repr__(self):
        return f"<CardSet(code='{self.code}', name='{self.name}')>"


class CardPack(Base):
    """Card pack model for organizing cards by physical pack."""
    __tablename__ = "card_packs"

    code = Column(String(50), primary_key=True)
    name = Column(String(255), nullable=False)
    set_code = Column(String(100), ForeignKey('card_sets.code'))

    # Relationships
    cards = relationship("Card", back_populates="pack")
    set = relationship("CardSet")

    def __repr__(self):
        return f"<CardPack(code='{self.code}', name='{self.name}')>"


class Scenario(Base):
    """
    Scenario model representing Marvel Champions game scenarios.

    Based on the structure from scenario.parquet with enhanced fields
    for encounter deck building and analytics.
    """
    __tablename__ = "scenarios"

    # Primary identifiers
    scenario_id = Column(String(100), primary_key=True)
    name = Column(String(255), nullable=False)
    set_code = Column(String(100), index=True)

    # Encounter deck composition
    mandatory_sets = Column(ARRAY(String), default=list)
    optional_sets = Column(ARRAY(String), default=list)
    standard_variant = Column(String(100))
    expert_variant = Column(String(100))

    # Starting conditions
    starting_envs = Column(ARRAY(String), default=list)
    starting_sides = Column(ARRAY(String), default=list)

    # Special scenarios
    multi_deck = Column(Boolean, default=False, index=True)

    # Enhanced fields for analytics
    text_json = Column(JSON)  # Structured scenario data
    difficulty_metrics = Column(JSON)  # Calculated difficulty metrics

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<Scenario(scenario_id='{self.scenario_id}', name='{self.name}')>"

    def to_dict(self):
        """Convert scenario to dictionary for API responses."""
        return {
            'scenario_id': self.scenario_id,
            'name': self.name,
            'mandatory_sets': self.mandatory_sets,
            'optional_sets': self.optional_sets,
            'standard_variant': self.standard_variant,
            'expert_variant': self.expert_variant,
            'starting_envs': self.starting_envs,
            'starting_sides': self.starting_sides,
            'multi_deck': self.multi_deck,
        }


class DataVersion(Base):
    """
    Data version tracking for reproducibility.

    Tracks different versions of the Marvel Champions data for
    research reproducibility and rollback capabilities.
    """
    __tablename__ = "data_versions"

    id = Column(String(50), primary_key=True)  # Version identifier (e.g., "v1.0.42")
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    # Change tracking
    changes_added = Column(Integer, default=0)
    changes_modified = Column(Integer, default=0)
    changes_deleted = Column(Integer, default=0)

    # Source information
    marvelsdb_commit = Column(String(100))
    source_url = Column(String(500))

    # Processing metadata
    processing_duration_seconds = Column(Float)
    processing_status = Column(String(20))  # success, failed, partial
    error_message = Column(Text)

    # Data quality metrics
    quality_score = Column(Float)
    validation_errors = Column(Integer, default=0)

    # Additional metadata
    metadata = Column(JSON)

    def __repr__(self):
        return f"<DataVersion(id='{self.id}', timestamp='{self.timestamp}')>"


class ProcessingRun(Base):
    """
    Audit trail for data processing runs.

    Tracks each execution of the data pipeline for monitoring
    and debugging purposes.
    """
    __tablename__ = "processing_runs"

    run_id = Column(String(50), primary_key=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    # Input/output versions
    input_version_id = Column(String(50), ForeignKey('data_versions.id'))
    output_version_id = Column(String(50), ForeignKey('data_versions.id'))

    # Processing status
    status = Column(String(20), nullable=False)  # running, completed, failed
    processing_stage = Column(String(50))

    # Performance metrics
    duration_seconds = Column(Float)
    memory_used_mb = Column(Float)
    cpu_percent = Column(Float)

    # Results
    cards_processed = Column(Integer, default=0)
    scenarios_processed = Column(Integer, default=0)
    errors_count = Column(Integer, default=0)

    # Error information
    error_message = Column(Text)
    stack_trace = Column(Text)

    def __repr__(self):
        return f"<ProcessingRun(run_id='{self.run_id}', status='{self.status}')>"
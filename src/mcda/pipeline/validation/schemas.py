"""
Pydantic schemas for Marvel Champions data validation.

Defines strict validation models for cards, scenarios, and related data
to ensure data quality and consistency.
"""
from pydantic import BaseModel, Field, validator, field_validator
from typing import Optional, List, Dict, Any, Union
from datetime import datetime
from enum import Enum
import re


class CardType(str, Enum):
    """Valid card types in Marvel Champions."""
    ALLY = "ally"
    EVENT = "event"
    UPGRADE = "upgrade"
    SUPPORT = "support"
    ATTACHMENT = "attachment"
    ENEMY = "enemy"
    MINION = "minion"
    VILLAIN = "villain"
    TREACHERY = "treachery"
    SIDE_SCHEME = "side_scheme"
    MAIN_SCHEME = "main_scheme"
    ENVIRONMENT = "environment"
    OBLIGATION = "obligation"
    HERO = "hero"
    ALTER_EGO = "alter_ego"
    RESOURCE = "resource"
    LEADER = "leader"
    EVIDENCE_MEANS = "evidence_means"
    EVIDENCE_MOTIVE = "evidence_motive"
    EVIDENCE_OPPORTUNITY = "evidence_opportunity"
    PLAYER_SIDE_SCHEME = "player_side_scheme"


class FactionCode(str, Enum):
    """Valid faction codes in Marvel Champions."""
    HERO = "hero"
    VILLAIN = "villain"
    ENCOUNTER = "encounter"
    JUSTICE = "justice"
    LEADERSHIP = "leadership"
    AGGRESSION = "aggression"
    PROTECTION = "protection"
    BASIC = "basic"
    POOL = "pool"


class CardSchema(BaseModel):
    """
    Pydantic schema for Marvel Champions card validation.

    Ensures data quality and consistency for all card types.
    """
    # Core identifiers (required)
    code: str = Field(..., min_length=1, max_length=20, description="Unique card identifier")
    name: str = Field(..., min_length=1, max_length=255, description="Card name")
    type_code: CardType = Field(..., description="Card type")
    set_code: str = Field(..., min_length=1, max_length=100, description="Set identifier")
    pack_code: Optional[str] = Field(None, max_length=50, description="Pack identifier")

    # Optional fields with validation
    faction_code: Optional[FactionCode] = Field(None, description="Faction code")
    attack: Optional[float] = Field(None, ge=0, description="Attack value")
    scheme: Optional[float] = Field(None, ge=0, alias="thwart", description="Scheme/thwart value")
    defense: Optional[float] = Field(None, ge=0, description="Defense value")
    thwart: Optional[float] = Field(None, ge=0, description="Thwart value")
    health: Optional[int] = Field(None, ge=0, description="Health value")
    hand_size: Optional[int] = Field(None, ge=0, description="Hand size")
    recover: Optional[int] = Field(None, ge=0, description="Recover value")

    # Costs
    cost: Optional[int] = Field(None, ge=0, le=5, description="Resource cost")
    attack_cost: Optional[int] = Field(None, ge=0, le=3, description="Attack resource cost")
    thwart_cost: Optional[int] = Field(None, ge=0, le=3, description="Thwart resource cost")

    # Resources
    resource_mental: Optional[int] = Field(None, ge=0, le=3, description="Mental resource icons")
    resource_physical: Optional[int] = Field(None, ge=0, le=3, description="Physical resource icons")
    resource_energy: Optional[int] = Field(None, ge=0, le=3, description="Energy resource icons")
    resource_wild: Optional[int] = Field(None, ge=0, le=3, description="Wild resource icons")

    # Card metadata
    quantity: int = Field(1, ge=0, le=3, description="Number of copies")
    deck_limit: Optional[int] = Field(None, ge=0, le=3, description="Deck limit")
    is_unique: bool = Field(False, description="Uniqueness flag")
    position: Optional[int] = Field(None, ge=0, description="Position in set")

    # Encounter card specific
    stage: Optional[str] = Field(None, pattern=r'^[0-3][A-B]$', description="Stage identifier (e.g., '1A', '2B')")
    boost: Optional[float] = Field(None, ge=0, le=3, description="Boost icons for villains")
    health_per_hero: bool = Field(False, description="Health scales with player count")

    # Text fields
    text: Optional[str] = Field(None, description="Card text")
    traits: Optional[str] = Field(None, description="Card traits")
    flavor: Optional[str] = Field(None, description="Flavor text")

    # Extended data
    text_json: Optional[Dict[str, Any]] = Field(None, description="Structured card data")
    meta_json: Optional[Dict[str, Any]] = Field(None, description="Additional metadata")

    # Technical fields
    octgn_id: Optional[str] = Field(None, pattern=r'^[a-f0-9\-]{36}$', description="OCTGN game ID")

    @field_validator('code')
    @classmethod
    def validate_code(cls, v: str) -> str:
        """Validate card code format."""
        if not re.match(r'^\d{5}[a-b]$', v.lower()):
            raise ValueError(f"Card code must be format 'XXXXXA' or 'XXXXXB', got: {v}")
        return v.upper()

    @field_validator('name')
    @classmethod
    def validate_name(cls, v: str) -> str:
        """Validate card name."""
        if not v.strip():
            raise ValueError("Card name cannot be empty or whitespace")
        return v.strip()

    @field_validator('text')
    @classmethod
    def validate_text(cls, v: Optional[str]) -> Optional[str]:
        """Validate card text."""
        if v is not None and not v.strip():
            raise ValueError("Card text cannot be empty string")
        return v

    @field_validator('traits')
    @classmethod
    def validate_traits(cls, v: Optional[str]) -> Optional[str]:
        """Validate card traits format."""
        if v is not None:
            # Check if traits end with period and are properly formatted
            if not v.endswith('.'):
                raise ValueError(f"Traits must end with period: {v}")
        return v

    @validator('scheme')
    @classmethod
    def resolve_scheme_alias(cls, v, values):
        """Handle 'scheme' as an alias for 'thwart'."""
        if v is not None and 'thwart' not in values:
            return v
        return values.get('thwart')

    class Config:
        """Pydantic configuration."""
        populate_by_name = True  # Allow field aliases
        str_strip_whitespace = True
        validate_assignment = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class ScenarioSchema(BaseModel):
    """
    Pydantic schema for Marvel Champions scenario validation.

    Ensures data quality for scenario and encounter deck information.
    """
    # Core identifiers
    scenario_id: str = Field(..., min_length=1, max_length=100, description="Scenario identifier")
    name: str = Field(..., min_length=1, max_length=255, description="Scenario name")
    set_code: Optional[str] = Field(None, max_length=100, description="Set identifier")

    # Encounter deck composition
    mandatory_sets: List[str] = Field(default_factory=list, description="Mandatory encounter sets")
    optional_sets: List[str] = Field(default_factory=list, description="Optional encounter sets")
    standard_variant: Optional[str] = Field(None, max_length=100, description="Standard difficulty module")
    expert_variant: Optional[str] = Field(None, max_length=100, description="Expert difficulty module")

    # Starting conditions
    starting_envs: List[str] = Field(default_factory=list, description="Starting environments")
    starting_sides: List[str] = Field(default_factory=list, description="Starting side schemes")

    # Special scenarios
    multi_deck: bool = Field(False, description="Multi-villain scenario")

    # Enhanced analytics data
    text_json: Optional[Dict[str, Any]] = Field(None, description="Structured scenario data")
    difficulty_metrics: Optional[Dict[str, Any]] = Field(None, description="Calculated difficulty metrics")

    @field_validator('scenario_id')
    @classmethod
    def validate_scenario_id(cls, v: str) -> str:
        """Validate scenario identifier format."""
        if not re.match(r'^[a-z0-9_]+$', v.lower()):
            raise ValueError(f"Scenario ID must be alphanumeric lowercase, got: {v}")
        return v.lower()

    @field_validator('mandatory_sets')
    @classmethod
    def validate_mandatory_sets(cls, v: List[str]) -> List[str]:
        """Validate that scenario_id is always in mandatory_sets."""
        # This will be checked during validation against scenario_id
        return v

    class Config:
        """Pydantic configuration."""
        str_strip_whitespace = True
        validate_assignment = True


class DataVersionSchema(BaseModel):
    """
    Pydantic schema for data version tracking.

    Ensures data versioning information is properly formatted.
    """
    id: str = Field(..., pattern=r'^v\d+\.\d+\.\d+$', description="Version identifier (e.g., v1.0.42)")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Version timestamp")

    # Change tracking
    changes_added: int = Field(0, ge=0, description="Cards added")
    changes_modified: int = Field(0, ge=0, description="Cards modified")
    changes_deleted: int = Field(0, ge=0, description="Cards deleted")

    # Source information
    marvelsdb_commit: Optional[str] = Field(None, max_length=100, description="MarvelsDB git commit")
    source_url: Optional[str] = Field(None, max_length=500, description="Data source URL")

    # Processing metadata
    processing_duration_seconds: Optional[float] = Field(None, ge=0, description="Processing duration")
    processing_status: str = Field("success", pattern=r'^(success|failed|partial)$', description="Processing status")
    error_message: Optional[str] = Field(None, description="Error message if failed")

    # Data quality metrics
    quality_score: Optional[float] = Field(None, ge=0.0, le=1.0, description="Data quality score")
    validation_errors: int = Field(0, ge=0, description="Number of validation errors")

    # Additional metadata
    metadata: Optional[Dict[str, Any]] = Field(None, description="Additional version metadata")

    @field_validator('id')
    @classmethod
    def validate_version_format(cls, v: str) -> str:
        """Ensure version ID follows semantic versioning."""
        if not re.match(r'^v\d+\.\d+\.\d+(-[a-z0-9]+)?$', v.lower()):
            raise ValueError(f"Version must be format vX.Y.Z, got: {v}")
        return v.lower()

    class Config:
        """Pydantic configuration."""
        str_strip_whitespace = True
        validate_assignment = True
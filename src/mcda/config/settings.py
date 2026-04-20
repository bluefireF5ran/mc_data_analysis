"""
Configuration management for Marvel Champions Research Platform.

Uses Pydantic for type-safe configuration with environment variable support.
"""
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional, List
import os
from pathlib import Path


class Settings(BaseSettings):
    """Application settings with environment variable support."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )

    # Application
    app_name: str = "Marvel Champions Research Platform"
    app_version: str = "1.0.0"
    debug: bool = False

    # Project Paths
    project_root: Path = Field(
        default_factory=lambda: Path(__file__).resolve().parents[3]
    )
    data_dir: Path = Field(
        default_factory=lambda: Path(__file__).resolve().parents[3] / "data"
    )

    # Database
    database_url: str = "postgresql://mc_user:mc_password@localhost:5432/marvel_champions"
    database_pool_size: int = 10
    database_max_overflow: int = 20
    database_echo: bool = False

    # Redis (for caching and sessions)
    redis_url: str = "redis://localhost:6379/0"
    redis_cache_ttl: int = 3600  # 1 hour

    # MarvelsDB Data Source
    marvelsdb_url: str = "https://github.com/zzorba/marvelsdb-json-data"
    marvelsdb_local_path: Path = Field(
        default_factory=lambda: Path(__file__).resolve().parents[3] / "marvelsdb-json-data"
    )
    marvelsdb_update_interval_hours: int = 24

    # Data Processing
    strict_validation: bool = True
    quality_threshold: float = 0.95
    max_retries: int = 3
    retry_delay_seconds: int = 5

    # Data Versioning
    dvc_remote: Optional[str] = None
    max_data_versions: int = 100
    auto_commit_data: bool = True

    # API Configuration (for later phases)
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_workers: int = 4
    api_cors_origins: List[str] = ["http://localhost:3000"]

    # Security
    secret_key: str = "change-this-in-production-use-environment-variable"
    api_key_header: str = "X-API-Key"

    # Monitoring
    enable_metrics: bool = True
    metrics_port: int = 9090
    log_level: str = "INFO"

    # Processing
    parallel_workers: int = 4
    chunk_size: int = 1000
    memory_limit_mb: int = 2048

    @field_validator('data_dir', 'marvelsdb_local_path')
    @classmethod
    def create_directories(cls, v: Path) -> Path:
        """Create directories if they don't exist."""
        v.mkdir(parents=True, exist_ok=True)
        return v

    @field_validator('database_url')
    @classmethod
    def validate_database_url(cls, v: str) -> str:
        """Ensure database URL is properly formatted."""
        if not v.startswith(('postgresql://', 'postgresql+asyncpg://')):
            raise ValueError("Database URL must use postgresql:// or postgresql+asyncpg://")
        return v

    @property
    def raw_data_dir(self) -> Path:
        """Directory for raw data files."""
        return self.data_dir / "raw"

    @property
    def staging_data_dir(self) -> Path:
        """Directory for staging data files."""
        return self.data_dir / "staging"

    @property
    def processed_data_dir(self) -> Path:
        """Directory for processed data files."""
        return self.data_dir / "processed"

    @property
    def versions_dir(self) -> Path:
        """Directory for versioned data."""
        return self.data_dir / "versions"

    def get_database_url(self, async_driver: bool = True) -> str:
        """Get database URL with specified driver."""
        if async_driver:
            return self.database_url.replace("postgresql://", "postgresql+asyncpg://")
        return self.database_url.replace("postgresql+asyncpg://", "postgresql://")


# Global settings instance
settings = Settings()


def get_settings() -> Settings:
    """Return the global settings instance."""
    return settings
"""
Marvel Champions Rules Extraction Pipeline Configuration

Loads and provides configuration for the rules extraction pipeline.

Configuration is loaded from config/rules_pipeline.json and can be overridden
by environment variables.

Environment Variables:
    MCDA_CONFIG_DIR: Configuration directory (default: config)
    MCDA_DATA_DIR: Data directory (default: data)
    MCDA_LOG_LEVEL: Logging level (default: INFO)
"""

import os
import json
from pathlib import Path
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from logging import INFO, WARNING, DEBUG, ERROR


@dataclass
class PipelineConfig:
    """Configuration for the rules extraction pipeline."""

    # Directories
    config_dir: Path = field(default_factory=lambda: Path(os.getenv('MCDA_CONFIG_DIR', 'config')))
    data_dir: Path = field(default_factory=lambda: Path(os.getenv('MCDA_DATA_DIR', 'data')))

    # Pipeline settings
    output_dir: Path = field(default_factory=lambda: Path('data/processed'))
    input_dir: Path = field(default_factory=lambda: Path('data'))
    log_level: str = field(default_factory=lambda: os.getenv('MCDA_LOG_LEVEL', 'INFO'))
    max_passes: int = 11
    timeout_per_pass: int = 300
    skip_validation: bool = False

    # Pass configuration
    passes: Dict[int, Dict[str, Any]] = field(default_factory=dict)

    # Validation settings
    validation_enabled: bool = True
    check_referential_integrity: bool = True
    check_schema_completeness: bool = True
    check_coverage: bool = True
    check_edge_cases: bool = True

    # Output settings
    output_format: str = 'json'
    output_indent: int = 2
    output_encoding: str = 'utf-8'

    # Source files
    raw_rules_file: Path = field(default_factory=lambda: Path('data/extracted_rules_v17.json'))

    @classmethod
    def load(cls, config_path: Optional[Path] = None) -> 'PipelineConfig':
        """
        Load configuration from JSON file.

        Args:
            config_path: Path to config file. If None, uses default path.

        Returns:
            PipelineConfig instance
        """
        if config_path is None:
            config_path = Path('config/rules_pipeline.json')

        if not config_path.exists():
            print(f"WARNING: Config file not found: {config_path}")
            print(f"Using default configuration")
            return cls()

        with open(config_path, 'r', encoding='utf-8') as f:
            config_data = json.load(f)

        # Extract pipeline settings
        pipeline = config_data.get('pipeline', {})

        # Create config instance
        config = cls(
            output_dir=Path(pipeline.get('output_dir', 'data/processed')),
            input_dir=Path(pipeline.get('input_dir', 'data')),
            log_level=pipeline.get('log_level', 'INFO'),
            max_passes=pipeline.get('max_passes', 11),
            timeout_per_pass=pipeline.get('timeout_per_pass', 300),
            skip_validation=pipeline.get('skip_validation', False),
            passes=config_data.get('passes', {}),
            validation_enabled=config_data.get('validation', {}).get('enabled', True),
            check_referential_integrity=config_data.get('validation', {}).get('check_referential_integrity', True),
            check_schema_completeness=config_data.get('validation', {}).get('check_schema_completeness', True),
            check_coverage=config_data.get('validation', {}).get('check_coverage', True),
            check_edge_cases=config_data.get('validation', {}).get('check_edge_cases', True),
            output_format=config_data.get('output', {}).get('format', 'json'),
            output_indent=config_data.get('output', {}).get('indent', 2),
            output_encoding=config_data.get('output', {}).get('encoding', 'utf-8')
        )

        config.raw_rules_file = config.input_dir / 'extracted_rules_v17.json'

        return config

    def get_log_level(self) -> int:
        """Get logging level as integer."""
        level_map = {
            'DEBUG': DEBUG,
            'INFO': INFO,
            'WARNING': WARNING,
            'ERROR': ERROR,
            'CRITICAL': ERROR
        }
        return level_map.get(self.log_level.upper(), INFO)

    def get_pass_config(self, pass_num: int) -> Optional[Dict[str, Any]]:
        """
        Get configuration for a specific pass.

        Args:
            pass_num: Pass number (0-10)

        Returns:
            Pass configuration dict or None
        """
        return self.passes.get(str(pass_num))

    def get_pass_input(self, pass_num: int) -> Optional[Path]:
        """Get input file path for a pass."""
        pass_config = self.get_pass_config(pass_num)
        if pass_config:
            input_path = pass_config.get('input', '')
            if input_path.startswith('data/'):
                return self.data_dir / input_path[5:]
            elif input_path.startswith('./'):
                return Path(input_path[2:])
            else:
                return Path(input_path)
        return None

    def get_pass_output(self, pass_num: int) -> Optional[Path]:
        """Get output file path for a pass."""
        pass_config = self.get_pass_config(pass_num)
        if pass_config:
            output_path = pass_config.get('output', '')
            if output_path.startswith('data/'):
                return self.output_dir / output_path[5:]
            elif output_path.startswith('./'):
                return Path(output_path[2:])
            else:
                return Path(output_path)
        return None

    def validate_config(self) -> List[str]:
        """
        Validate configuration.

        Returns:
            List of validation errors (empty if valid)
        """
        errors = []

        # Check directories exist
        if not self.data_dir.exists():
            errors.append(f"Data directory not found: {self.data_dir}")

        if not self.config_dir.exists():
            errors.append(f"Config directory not found: {self.config_dir}")

        # Check source file exists
        if not self.raw_rules_file.exists():
            errors.append(f"Source file not found: {self.raw_rules_file}")

        # Validate pass numbers
        for pass_num, pass_config in self.passes.items():
            if not pass_num.isdigit():
                errors.append(f"Invalid pass number: {pass_num}")

            # Check input file exists (skip wildcards)
            input_path = self.get_pass_input(int(pass_num))
            if input_path and '*' not in str(input_path):
                if not input_path.exists():
                    errors.append(f"Pass {pass_num} input file not found: {input_path}")

            # Check output directory exists
            output_path = self.get_pass_output(int(pass_num))
            if output_path:
                output_path.parent.mkdir(parents=True, exist_ok=True)

        return errors


# Global config instance
_config: Optional[PipelineConfig] = None


def get_config() -> PipelineConfig:
    """
    Get the global configuration instance.

    Returns:
        PipelineConfig instance
    """
    global _config
    if _config is None:
        _config = PipelineConfig.load()
    return _config


def reload_config() -> PipelineConfig:
    """
    Reload configuration from file.

    Returns:
        New PipelineConfig instance
    """
    global _config
    _config = PipelineConfig.load()
    return _config


def reset_config() -> None:
    """Reset global config to None (will reload on next access)."""
    global _config
    _config = None


# Convenience functions
def get_output_dir() -> Path:
    """Get output directory from config."""
    return get_config().output_dir


def get_input_dir() -> Path:
    """Get input directory from config."""
    return get_config().input_dir


def get_log_level() -> int:
    """Get log level from config."""
    return get_config().get_log_level()


def get_pass_input(pass_num: int) -> Optional[Path]:
    """Get input file path for a pass."""
    return get_config().get_pass_input(pass_num)


def get_pass_output(pass_num: int) -> Optional[Path]:
    """Get output file path for a pass."""
    return get_config().get_pass_output(pass_num)
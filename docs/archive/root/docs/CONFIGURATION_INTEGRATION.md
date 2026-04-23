# Configuration Integration - Summary

## What Changed

The rules extraction pipeline now uses the same configuration pattern as the rest of the opencode platform.

## New Configuration Module

**File**: `config.py`

This module provides a centralized configuration system that:
- Loads from `config/rules_pipeline.json`
- Supports environment variable overrides
- Validates configuration
- Provides helper methods for common operations

### Configuration Structure

```python
@dataclass
class PipelineConfig:
    # Directories
    config_dir: Path
    data_dir: Path
    output_dir: Path
    input_dir: Path

    # Pipeline settings
    log_level: str
    max_passes: int
    timeout_per_pass: int
    skip_validation: bool

    # Pass configuration
    passes: Dict[int, Dict[str, Any]]

    # Validation settings
    validation_enabled: bool
    check_referential_integrity: bool
    check_schema_completeness: bool
    check_coverage: bool
    check_edge_cases: bool

    # Output settings
    output_format: str
    output_indent: int
    output_encoding: str

    # Source files
    raw_rules_file: Path
```

## Environment Variables

The configuration can be overridden with environment variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `MCDA_CONFIG_DIR` | `config` | Configuration directory |
| `MCDA_DATA_DIR` | `data` | Data directory |
| `MCDA_LOG_LEVEL` | `INFO` | Logging level |

## Usage

### Load Configuration

```python
from config import get_config, PipelineConfig

# Get global config instance
config = get_config()

# Reload config from file
config = PipelineConfig.load()

# Or specify custom path
config = PipelineConfig.load(Path('custom/config.json'))
```

### Access Configuration

```python
from config import (
    get_output_dir,
    get_input_dir,
    get_log_level,
    get_pass_input,
    get_pass_output
)

# Get directories
output_dir = get_output_dir()
input_dir = get_input_dir()

# Get log level
log_level = get_log_level()

# Get pass file paths
input_path = get_pass_input(0)
output_path = get_pass_output(0)
```

### Validate Configuration

```python
from config import get_config

config = get_config()
errors = config.validate_config()

if errors:
    for error in errors:
        print(f"ERROR: {error}")
```

## Updated Scripts

### Main Pipeline Runner

**File**: `scripts/maintenance/run_rules_pipeline.py`

Now uses configuration for:
- Loading settings
- Setting up directories
- Logging configuration
- Timeout settings

### Individual Pass Runner

**File**: `scripts/maintenance/run_rules_pass.py`

Now uses configuration for:
- Loading settings
- Setting up output directory
- Logging configuration

### Pass Scripts

All pass scripts now use configuration:
- `pass_0_preprocessing.py` - Uses `config.raw_rules_file`
- `pass_1_round_flow.py` - Uses config output directory
- `pass_2_player_actions.py` - Uses config output directory
- `pass_3_villain_phase.py` - Uses config output directory
- `pass_4_card_types.py` - Uses config output directory
- `pass_5_keywords.py` - Uses config output directory
- `pass_6_ability_timing.py` - Uses config output directory
- `pass_7_status_tokens.py` - Uses config output directory
- `pass_8_win_loss.py` - Uses config output directory
- `pass_9_interactions.py` - Uses config output directory
- `pass_10_synthesis.py` - Uses config output directory

### Test Configuration

**File**: `test_config.py`

New test script that verifies:
- Configuration loading
- Configuration validation
- Pass configuration retrieval
- File path resolution
- Source file existence

## Running the Pipeline

### Using Default Configuration

```bash
# Run full pipeline
python run_all_passes.py

# Or using module syntax
python -m scripts.maintenance.run_rules_pipeline

# Run specific pass
python -m scripts.maintenance.run_rules_pass --pass 0

# Run with validation
python -m scripts.maintenance.run_rules_pipeline --validate

# Run with custom output directory
python -m scripts.maintenance.run_rules_pass --pass 0 --output-dir custom/output

# Run with custom config file
python -m scripts.maintenance.run_rules_pipeline --config custom/config.json

# Run with custom log level
MCDA_LOG_LEVEL=DEBUG python -m scripts.maintenance.run_rules_pipeline
```

### Environment Variables

```bash
# Set environment variables before running
export MCDA_DATA_DIR=/custom/data
export MCDA_CONFIG_DIR=/custom/config
export MCDA_LOG_LEVEL=DEBUG

# Then run pipeline
python -m scripts.maintenance.run_rules_pipeline
```

## Configuration File

**File**: `config/rules_pipeline.json`

The configuration file defines:
- Pipeline settings (output directory, timeout, etc.)
- Pass configurations (input/output files for each pass)
- Validation settings
- Output formatting options

### Example Configuration

```json
{
  "pipeline": {
    "output_dir": "data/processed",
    "input_dir": "data",
    "log_level": "INFO",
    "max_passes": 11,
    "timeout_per_pass": 300,
    "skip_validation": false
  },
  "passes": {
    "0": {
      "name": "Preprocessing & Deduplication",
      "input": "data/extracted_rules_v17.json",
      "output": "rules_clean.json"
    },
    "1": {
      "name": "Game Structure & Round Flow",
      "input": "data/processed/rules_clean.json",
      "output": "rules_round_flow.json"
    }
    // ... other passes
  },
  "validation": {
    "enabled": true,
    "check_referential_integrity": true,
    "check_schema_completeness": true,
    "check_coverage": true,
    "check_edge_cases": true
  }
}
```

## Benefits

1. **Centralized Configuration**: All settings in one place
2. **Environment Override**: Easy to customize without editing files
3. **Validation**: Configuration is validated before use
4. **Consistent Pattern**: Uses same pattern as rest of opencode
5. **Type Safety**: Uses dataclasses for type checking
6. **Easy Testing**: Simple to test configuration loading

## Testing

Run the configuration test:

```bash
python test_config.py
```

This will verify:
- Configuration loading
- Configuration validation
- Pass configuration retrieval
- File path resolution
- Source file existence

## Migration Notes

### Before (Hardcoded Paths)

```python
# Old way - hardcoded paths
output_dir = Path("data/processed")
input_file = Path("data/extracted_rules_v17.json")
```

### After (Configuration)

```python
# New way - using config
from config import get_config

config = get_config()
output_dir = config.output_dir
input_file = config.raw_rules_file
```

## Future Enhancements

The configuration system can be extended with:

1. **LLM Settings**: API keys, model selection, timeout
2. **Database Settings**: Connection strings, models
3. **Feature Flags**: Enable/disable features
4. **Environment-Specific Configs**: dev/staging/prod
5. **Custom Passes**: User-defined extraction passes

## Conclusion

The pipeline now uses the same configuration pattern as the rest of the opencode platform, making it consistent, maintainable, and easy to customize.
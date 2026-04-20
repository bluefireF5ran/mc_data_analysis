#!/usr/bin/env python3
"""
Test Configuration Loading
"""

import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from config import get_config, PipelineConfig, reload_config, reset_config

print("="*60)
print("Testing Configuration Loading")
print("="*60 + "\n")

# Test 1: Load default config
print("Test 1: Load default config")
config = get_config()
print(f"  Output dir: {config.output_dir}")
print(f"  Input dir: {config.input_dir}")
print(f"  Raw rules file: {config.raw_rules_file}")
print(f"  Log level: {config.log_level}")
print(f"  Max passes: {config.max_passes}")
print(f"  Timeout per pass: {config.timeout_per_pass}s")
print(f"  Validation enabled: {config.validation_enabled}")
print(f"  Passes configured: {len(config.passes)}")
print(f"  [OK] Test 1 passed\n")

# Test 2: Validate config
print("Test 2: Validate config")
errors = config.validate_config()
if errors:
    print(f"  [FAIL] Test 2 failed with {len(errors)} errors:")
    for error in errors:
        print(f"    - {error}")
else:
    print(f"  [OK] Test 2 passed (no errors)")

# Test 3: Get pass config
print(f"\nTest 3: Get pass configuration")
pass_config = config.get_pass_config(0)
if pass_config:
    print(f"  Pass 0 name: {pass_config.get('name')}")
    print(f"  Pass 0 input: {pass_config.get('input')}")
    print(f"  Pass 0 output: {pass_config.get('output')}")
    print(f"  [OK] Test 3 passed\n")
else:
    print(f"  [FAIL] Test 3 failed\n")

# Test 4: Get pass paths
print("Test 4: Get pass file paths")
input_path = config.get_pass_input(0)
output_path = config.get_pass_output(0)
print(f"  Pass 0 input path: {input_path}")
print(f"  Pass 0 output path: {output_path}")
if input_path and output_path:
    print(f"  [OK] Test 4 passed\n")
else:
    print(f"  [FAIL] Test 4 failed\n")

# Test 5: Reload config
print("Test 5: Reload config")
config2 = reload_config()
print(f"  Same instance: {config is config2}")
print(f"  [OK] Test 5 passed\n")

# Test 6: Check source file exists
print("Test 6: Check source file exists")
print(f"  Source file: {config.raw_rules_file}")
print(f"  Exists: {config.raw_rules_file.exists()}")
if config.raw_rules_file.exists():
    print(f"  [OK] Test 6 passed\n")
else:
    print(f"  [FAIL] Test 6 failed\n")

print("="*60)
print("All tests completed")
print("="*60)
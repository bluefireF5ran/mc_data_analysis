#!/usr/bin/env python3
import sys
import io
from pathlib import Path

# Set UTF-8 encoding for stdout
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# Add current directory to path
sys.path.insert(0, str(Path(__file__).parent))

print("Testing imports...")

try:
    import json
    from datetime import datetime
    print("[OK] Basic imports successful")
except Exception as e:
    print("[ERROR] Basic imports failed: {}".format(e))
    sys.exit(1)

try:
    from scripts.maintenance.pass_1_round_flow import run_pass
    print("[OK] Pass 1 import successful")
except Exception as e:
    print("[ERROR] Pass 1 import failed: {}".format(e))
    sys.exit(1)

print("\nAll imports successful!")
print("Running Pass 1...")

try:
    output_dir = Path("data/processed")
    success, output_file = run_pass(1, output_dir, verbose=False)
    if success:
        print("[OK] Pass 1 completed successfully")
        print("Output: {}".format(output_file))
    else:
        print("[ERROR] Pass 1 failed")
except Exception as e:
    print("[ERROR] Pass 1 failed with exception: {}".format(e))
    import traceback
    traceback.print_exc()
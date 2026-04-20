"""
export_mechanic_values.py - Export universal mechanic values to JSON.

Usage:
    python scripts/export_mechanic_values.py
"""
import sys
from pathlib import Path

# Add project root to path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from mcda.analytics.core.mechanic_values import export_to_json, print_summary


def main():
    output_path = ROOT / "data" / "processed" / "mechanic_values.json"
    print(f"Exporting mechanic values to: {output_path}")
    export_to_json(output_path)
    print("Export complete.\n")
    print_summary()


if __name__ == "__main__":
    main()

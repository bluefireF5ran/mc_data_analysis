"""
audit_constants.py - Audit all constants in mechanic_values.py for provenance.

Outputs a table with columns:
  constant_name, section, provenance, has_derivation_comment, value

Usage:
    python -m scripts.diagnostics.audit_constants
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = Path(__file__).resolve().parents[2] / "src" / "mcda" / "analytics" / "core" / "mechanic_values.py"

# Section header format: "# SECTION A: FOUNDATIONAL CONSTANTS"
SECTION_PATTERN = re.compile(r"#\s*SECTION\s+([A-Z0-9]+)")


def main():
    text = SRC.read_text(encoding="utf-8")
    lines = text.split("\n")

    results = []
    section = "PREAMBLE"
    provenance_labels = ("DATA", "DERIVED", "CALIBRATED", "STRUCTURAL")

    # Track section headers
    # Top-level variable assignment (no leading whitespace)
    top_assign = re.compile(r'^([A-Z_][A-Z0-9_]*)\s*=')
    # Dict entry (indented): "key": value
    dict_entry = re.compile(r'^\s+"([^"]+)"\s*:')
    # Skip meta keys that are never standalone values
    meta_keys = {"derivation", "formula", "unit", "example", "note",
                 "confidence", "assumptions", "keyword_modifiers", "source",
                 "derivation_note", "ready_for_defense"}

    for i, line in enumerate(lines):
        stripped = line.strip()

        # Track section
        sec_match = SECTION_PATTERN.match(stripped)
        if sec_match:
            section = sec_match.group(1)
            continue

        # Check top-level assignment
        assign_match = top_assign.match(stripped)
        if assign_match:
            name = assign_match.group(1)
            context = "\n".join(lines[max(0, i - 3): i + 1])
            has_prov = any(f"# {p}" in context or f"{p}:" in context for p in provenance_labels)
            prov = None
            for p in provenance_labels:
                if f"# {p}" in context or f"{p}:" in context:
                    prov = p
                    break
            results.append({
                "constant": name,
                "section": section,
                "provenance": prov,
                "has_provenance": has_prov,
                "line": i + 1,
            })
            continue

        # Check dict entry
        entry_match = dict_entry.match(stripped)
        if entry_match:
            key = entry_match.group(1)
            if key in meta_keys:
                continue
            context = "\n".join(lines[max(0, i - 2): i + 1])
            has_prov = any(f"# {p}" in context or f"{p}:" in context for p in provenance_labels)
            prov = None
            for p in provenance_labels:
                if f"# {p}" in context or f"{p}:" in context:
                    prov = p
                    break
            results.append({
                "constant": key,
                "section": section,
                "provenance": prov,
                "has_provenance": has_prov,
                "line": i + 1,
            })

    total = len(results)
    missing = [r for r in results if not r["has_provenance"]]

    print(f"Total constants audited: {total}")
    print(f"With provenance label:   {total - len(missing)}")
    print(f"Missing provenance:      {len(missing)}")
    print()

    if missing:
        print("Constants needing provenance labels:")
        for r in missing:
            print(f"  L{r['line']:4d} [{r['section']:6s}] {r['constant']}")
    else:
        print("All constants have provenance labels.")

    # Summary by section
    by_section = {}
    for r in results:
        s = r["section"]
        if s not in by_section:
            by_section[s] = {"total": 0, "missing": 0}
        by_section[s]["total"] += 1
        if not r["has_provenance"]:
            by_section[s]["missing"] += 1

    print("\nSection summary:")
    for s in sorted(by_section.keys()):
        v = by_section[s]
        status = "OK" if v["missing"] == 0 else f"{v['missing']} MISSING"
        print(f"  SECTION {s:6s}: {v['total']:3d} constants  {status}")

    return len(missing)


if __name__ == "__main__":
    sys.exit(main())

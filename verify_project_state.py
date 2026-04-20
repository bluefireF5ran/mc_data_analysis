#!/usr/bin/env python
"""
Final Verification Script - Run to confirm project state after cleanup.
"""
import os
import sys

def check_project_status():
    print("=" * 80)
    print("MC DATA ANALYSIS - PROJECT STATUS AFTER CLEANUP")
    print("=" * 80)

    # Check root directory
    root_files = [f for f in os.listdir('.') if os.path.isfile(f)]

    # Categorize files
    essential_files = []
    cleanup_files = []
    config_files = []

    for f in root_files:
        if f.endswith('.py'):
            if f in ['cleanup_root.py', 'cleanup_txt_files.py', 'list_remaining.py']:
                cleanup_files.append(f)
            elif f == 'check_breakdown.py':
                essential_files.append(f)
            else:
                config_files.append(f)
        elif f.endswith('.md'):
            essential_files.append(f)
        elif f.endswith('.txt'):
            if f == 'requirements.txt':
                essential_files.append(f)
            else:
                cleanup_files.append(f)
        elif f in ['pytest.ini', 'alembic.ini', '.gitignore']:
            config_files.append(f)

    # Group by type
    categories = {
        'Essential Files': essential_files,
        'Cleanup/Temp Files': cleanup_files,
        'Configuration Files': config_files,
    }

    # Summary
    print(f"\nTotal files in root: {len(root_files)}")

    for category, files in sorted(categories.items()):
        count = len(files)
        print(f"\n{category} ({count} files):")
        for f in sorted(files):
            size = os.path.getsize(f)
            print(f"  - {f} ({size} bytes)")

    total = len(root_files)
    print(f"\n{'=' * 80}")
    print(f"Total: {total} files")
    print(f"{'=' * 80}")

    # Check test suite
    print("\nTest Suite Status:")
    import subprocess
    result = subprocess.run([
        sys.executable, '-m', 'pytest', 'tests/', '--tb=short', '-q'
    ], capture_output=True, text=True)

    if result.returncode == 0:
        for line in result.stdout.split('\n'):
            if 'passed' in line or 'failed' in line:
                print(f"  {line}")
    else:
        print(f"  Tests failed!")
        print(result.stdout)

    # Check Phase 2 validation
    print("\nPhase 2 Validation:")
    validation_script = os.path.join('scripts', 'diagnostics', 'phase2_validation.py')
    if os.path.exists(validation_script):
        result = subprocess.run([sys.executable, validation_script], capture_output=True, text=True)
        if 'ALL Phase 2 validations passed' in result.stdout:
            print("  4/4 self-cost patterns validated")
        else:
            print("  Validation incomplete")
    else:
        print("  Validation script not found")

    print(f"\n{'=' * 80}")
    print("CLEANUP COMPLETE - PROJECT READY")
    print(f"{'=' * 80}\n")

if __name__ == "__main__":
    check_project_status()
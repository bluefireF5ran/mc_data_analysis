"""
Clean temporary text output files.
"""
import os

temp_txt_files = [
    '_tmp_breakdown_output.txt',
    '_tmp_low_out.txt',
    '_tmp_low_out2.txt',
]

print("Cleaning temporary text files...")
deleted = 0
for filename in temp_txt_files:
    if os.path.exists(filename):
        try:
            os.remove(filename)
            size = os.path.getsize(filename)
            print(f"Deleted: {filename} ({size} bytes)")
            deleted += 1
        except Exception as e:
            print(f"Error deleting {filename}: {e}")

print(f"\nDeleted {deleted} temporary files")
if deleted < len(temp_txt_files):
    remaining = len(temp_txt_files) - deleted
    print(f"Remaining: {remaining} files")
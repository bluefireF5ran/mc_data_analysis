import os

files_to_delete = ['investigate_repo.py', 'check_configs.py', 'analyze_agents.py', 'list_remaining.py']
os.remove('check_agents_md.py')  # This one doesn't exist, should ignore

print("Cleaning up temporary analysis scripts...")
for f in files_to_delete:
    if os.path.exists(f):
        try:
            size = os.path.getsize(f)
            os.remove(f)
            print(f"Deleted: {f} ({size} bytes)")
        except Exception as e:
            print(f"Error deleting {f}: {e}")

print("\nCurrent Python files in root:")
for f in os.listdir('.'):
    if f.endswith('.py') and not f.startswith('verify'):
        size = os.path.getsize(f) if os.path.exists(f) else 0
        print(f"  {f} ({size} bytes)")
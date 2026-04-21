import json

with open('data/processed/rules_clean.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

print(f"Total glossary entries: {len(data)}")
print("\nAll terms in glossary:")
for entry in data:
    print(f"  {entry['id']}: {entry['term']}")
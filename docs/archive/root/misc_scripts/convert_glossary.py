import json

with open('data/processed/rules_glossary_v17.json', 'r', encoding='utf-8') as f:
    glossary_dict = json.load(f)

# Convert to the expected list format
glossary_list = []
for term_id, term_name in glossary_dict.items():
    glossary_list.append({
        "id": term_id,
        "term": term_name,
        "section": "GLOSSARY",
        "raw_text": term_name,  # For now, use term name as text
        "see_also": []
    })

print(f'Converted {len(glossary_list)} glossary entries')

# Check a few
print(f'\nFirst 5 entries:')
for entry in glossary_list[:5]:
    print(f"  {entry['id']}: {entry['term']}")
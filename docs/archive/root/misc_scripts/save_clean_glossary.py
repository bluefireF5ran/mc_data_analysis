import json
from pathlib import Path

with open('data/processed/rules_glossary_v17.json', 'r', encoding='utf-8') as f:
    glossary_dict = json.load(f)

# Convert to the expected list format
glossary_list = []
for term_id, term_content in glossary_dict.items():
    glossary_list.append({
        "id": term_id,
        "term": term_content.split('\n')[0],  # Use first line as display name
        "section": "GLOSSARY",
        "raw_text": term_content,
        "see_also": []
    })

# Save to cleaned rules file
output_path = Path("data/processed/rules_clean.json")
with open(output_path, 'w', encoding='utf-8') as f:
    json.dump(glossary_list, f, indent=2, ensure_ascii=False)

print(f'Saved {len(glossary_list)} glossary entries to: {output_path}')
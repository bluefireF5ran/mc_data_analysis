import json

with open('data/extracted_rules_v17.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

sections = data.get('sections', [])
print(f'Number of sections: {len(sections)}')

if len(sections) > 0:
    print(f'\nFirst section:')
    print(f'  ID: {sections[0].get("id", "N/A")}')
    print(f'  Title: {sections[0].get("title", "N/A")}')
    print(f'  Content length: {len(sections[0].get("content", ""))}')
    print(f'\nFirst 500 chars:')
    print(sections[0].get("content", "")[:500])

print(f'\n\nAll section IDs:')
for section in sections:
    print(f'  - {section.get("id", "N/A")}')
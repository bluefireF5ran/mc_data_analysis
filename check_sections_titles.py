import json

with open('data/extracted_rules_v17.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

sections = data.get('sections', [])

print(f"Total sections: {len(sections)}")
print("\nSection titles:")
for section in sections:
    title = section.get('title', 'N/A')
    print(f"  {title}")
    print(f"    Content length: {len(section.get('content', ''))}")
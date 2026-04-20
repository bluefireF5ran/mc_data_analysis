import json

with open('data/extracted_rules_v17.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

# Check the GLOSSARY section content
glossary_section = None
for section in data.get('sections', []):
    if section.get('title') == 'GLOSSARY':
        glossary_section = section
        break

if glossary_section:
    content = glossary_section.get('content', '')
    print(f"GLOSSARY section length: {len(content)} characters")
    print("\nFirst 1000 characters:")
    print(content[:1000])
    print("\n...\n")
    print("Last 500 characters:")
    print(content[-500:])
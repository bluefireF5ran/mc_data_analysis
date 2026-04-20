import json

with open('data/extracted_rules_v17.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

print('Top-level keys:', list(data.keys()))
print('\nKeywords count:', len(data.get('keywords', [])))
print('Sections count:', len(data.get('sections', [])))
print('FAQs count:', len(data.get('faqs', [])))

print('\n--- First 5 Keywords ---')
for kw in data['keywords'][:5]:
    print(f"  Term: {kw.get('term', 'N/A')}")
    print(f"  Definition: {kw.get('definition', 'N/A')[:200]}...")
    print()

print('\n--- First Section ---')
section = data['sections'][0]
print(f"  ID: {section.get('id', 'N/A')}")
print(f"  Title: {section.get('title', 'N/A')}")
print(f"  Content length: {len(section.get('content', ''))}")
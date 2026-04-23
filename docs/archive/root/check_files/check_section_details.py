import json

with open('data/extracted_rules_v17.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

sections = data.get('sections', [])

print(f"Total sections: {len(sections)}")
print("\nSection details:")
for section in sections:
    title = section.get('title', 'N/A')
    content = section.get('content', '')
    print(f"\n  Title: {title}")
    print(f"    Length: {len(content)} characters")
    print(f"    Lines: {len(content.split(chr(10)))}")
    print(f"    First 200 chars: {content[:200].encode('ascii', 'ignore').decode('ascii')}")

print(f"\n\nKey sections that likely contain procedural rules:")
key_sections = ['OVERVIEW', 'ROUND', 'PLAYER', 'VILLAIN', 'ACTION', 'ATTACK', 'DEFEND']
for section in sections:
    title = section.get('title', '')
    if any(keyword in title for keyword in key_sections):
        print(f"  - {title}")
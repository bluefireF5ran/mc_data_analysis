import json

with open('data/processed/rules_glossary_v17.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

print(f'Type: {type(data)}')

if isinstance(data, list):
    print(f'Length: {len(data)}')
    if len(data) > 0:
        print(f'\nFirst item keys: {list(data[0].keys())}')
        print(f'\nFirst item:')
        print(json.dumps(data[0], indent=2, ensure_ascii=False)[:500])

print(f'\n\nSample entries (first 10):')
for i, item in enumerate(data[:10]):
    print(f'{i+1}. {item.get("id", "N/A")}: {item.get("term", "N/A")}')
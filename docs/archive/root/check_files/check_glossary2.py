import json

with open('data/processed/rules_glossary_v17.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

print(f'Type: {type(data)}')
print(f'Keys: {list(data.keys())}')

if isinstance(data, dict):
    print(f'\nNumber of glossary entries: {len(data)}')
    print(f'\nFirst 10 entries:')
    for i, (key, value) in enumerate(list(data.items())[:10]):
        print(f'{i+1}. {key}: {value.get("term", "N/A")}')
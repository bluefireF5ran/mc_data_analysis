import json

with open('data/processed/rules_clean.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

print('Total entries:', len(data))
print('\nAll terms extracted:')
for entry in data:
    print(f'  {entry["id"]}: {entry["term"]}')
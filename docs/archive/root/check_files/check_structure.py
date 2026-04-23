import json

with open('data/extracted_rules_v17.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

print(f'Type: {type(data)}')

if isinstance(data, dict):
    print(f'Keys: {list(data.keys())}')
    print(f'First key: {list(data.keys())[0]}')
    print(f'First value type: {type(data[list(data.keys())[0]])}')
    if isinstance(data[list(data.keys())[0]], list) and len(data[list(data.keys())[0]]) > 0:
        print(f'First item: {data[list(data.keys())[0]][0]}')
elif isinstance(data, list):
    print(f'Length: {len(data)}')
    if len(data) > 0:
        print(f'First item keys: {list(data[0].keys())}')
        print(f'First item: {data[0]}')
else:
    print(f'Value: {data}')
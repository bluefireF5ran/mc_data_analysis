import json
data = json.load(open('data/processed/card_tier_list_improved.json', encoding='utf-8'))
print('Metadata:')
print(json.dumps(data['metadata'], indent=2))
print()
print('Tier Distribution:')
print(json.dumps(data['tier_distribution'], indent=2))
print()
print('Top 5 cards:')
for card in data['all_cards_ranked'][:5]:
    print(f"  {card['name']:<35} {card['type']:<8} {card['cost']:>4} {card['er_efficiency']:>6.3f} {card['tier']:>4}")

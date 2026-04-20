import json

test_codes = ['16176', '57076', '25020', '58019', '43004', '56129', '56130']

with open('data/processed/card_tier_list.json') as f:
    data = json.load(f)

found_cards = []
for card in data['all_cards_ranked']:
    if card['code'] in test_codes:
        found_cards.append(card)

print("Updated 7 Event Cards:")
print("=" * 100)
print(f"{'Name':<40} {'Code':<8} {'Tier':<6} {'Effect Value':<15} {'Raw Score':<12}")
print("-" * 100)
for card in found_cards:
    print(f"{card['name']:<40} {card['code']:<8} {card['tier']:<6} {card['effect_value_raw']:<15} {card['raw_score']:<12.3f}")
print()
print(f"Summary: {len(found_cards)}/7 cards found and updated")

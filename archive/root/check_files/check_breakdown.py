import json

with open('data/processed/event_card_breakdown.json') as f:
    data = json.load(f)

print(f"Total events: {data['total_events']}")
print(f"GREEN: {data['green']}")
print(f"YELLOW: {data['yellow']}")
print(f"RED: {data['red']}")

# Show some RED cards
print(f"\nFirst 10 RED cards:")
for i, card in enumerate(data['red_cards'][:10]):
    print(f"  {i+1}. {card['cost']} ER: {card['score']:.2f} - {card['name']}")
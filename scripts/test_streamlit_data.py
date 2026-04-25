import sys
sys.path.insert(0, 'src')

from mcda.web.config import DATA_PATH, MECH_PATH
from mcda.web.data_loader import load_cards, load_mechanics

print('Data paths:')
print(f'  Tier list: {DATA_PATH}')
print(f'  Mechanics: {MECH_PATH}')
print()

print('Loading tier list...')
cards = load_cards()
print(f'  Total cards: {len(cards)}')
print(f'  Sample card: {cards[0]["name"]} (Tier {cards[0]["tier"]})')
print()

print('Loading mechanics...')
mech = load_mechanics()
print(f'  Improved baselines: {mech.get("improved_baselines", False)}')
if 'baselines' in mech:
    print(f'  Damage ER: {mech["baselines"].get("damage_er", 0):.3f}')
    print(f'  Threat ER: {mech["baselines"].get("threat_er", 0):.3f}')
    print(f'  Heal ER: {mech["baselines"].get("heal_er", 0):.3f}')
    print(f'  Draw ER: {mech["baselines"].get("draw_er", 0):.3f}')

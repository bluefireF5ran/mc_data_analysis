#!/usr/bin/env python3
"""
Categorize Marvel Champions cards by type and dorso (card back) color.
Works directly with JSON data from the zip file.

Usage:
    python scripts/categorize_cards_json.py
"""
import json
import zipfile
from pathlib import Path
from collections import defaultdict


def get_dorso_category(card_type: str, set_code: str = None, name: str = None) -> str:
    """
    Determine the dorso (card back) category based on card type and properties.

    Returns:
        'BLUE' - Hero cards (player deck cards)
        'ORANGE' - Encounter cards (villain/encounter deck cards)
        'PURPLE' - Villain-specific cards
    """
    # Hero card types (Blue dorso)
    hero_card_types = {
        'hero', 'alter_ego', 'ally', 'event', 'upgrade', 'support',
        'player_side_scheme', 'resource'
    }

    # Encounter card types (Orange dorso)
    encounter_card_types = {
        'minion', 'treachery', 'environment', 'side_scheme',
        'obligation', 'nemesis', 'attachment', 'leader'
    }

    # Villain-specific (Purple dorso)
    villain_card_types = {'villain', 'main_scheme', 'villain_asset'}

    # Normalize the card type
    card_type_normalized = card_type.lower().replace('-', '_').replace(' ', '_')

    if card_type_normalized in villain_card_types:
        return 'PURPLE'
    elif card_type_normalized in hero_card_types:
        return 'BLUE'
    elif card_type_normalized in encounter_card_types:
        return 'ORANGE'
    else:
        # Default fallback based on card type naming patterns
        if 'villain' in card_type_normalized or 'main_scheme' in card_type_normalized:
            return 'PURPLE'
        elif 'obligation' in card_type_normalized or 'nemesis' in card_type_normalized:
            return 'ORANGE'
        elif 'attachment' in card_type_normalized or 'leader' in card_type_normalized:
            return 'ORANGE'
        elif 'evidence' in card_type_normalized:
            # Evidence cards act as optional treacheries
            return 'ORANGE'
        elif 'side_scheme' in card_type_normalized:
            # Could be either, default to orange (encounter)
            return 'ORANGE'
        else:
            return 'UNKNOWN'


def get_game_category(card_type: str, set_code: str = None, name: str = None) -> str:
    """
    Categorize cards into Hero-based vs Villain-based game categories.

    Returns:
        'HERO_CARD' - Cards used in player decks
        'ENCOUNTER_CARD' - Cards used in encounter decks
        'SPECIAL_CARD' - Special case cards (obligations, nemesis)
    """
    card_type_normalized = card_type.lower().replace('-', '_').replace(' ', '_')

    # Hero cards (player deck)
    hero_types = {'hero', 'alter_ego', 'ally', 'event', 'upgrade', 'support', 'resource'}
    if card_type_normalized in hero_types:
        return 'HERO_CARD'

    # Special cards that belong to heroes but have encounter card backs
    if card_type_normalized == 'obligation':
        return 'SPECIAL_CARD_OBLIGATION'
    if card_type_normalized == 'nemesis':
        return 'SPECIAL_CARD_NEMESIS'

    # Villain-based encounter cards
    villain_encounter_types = {'minion', 'treachery', 'environment', 'main_scheme', 'attachment', 'leader'}
    if card_type_normalized in villain_encounter_types:
        return 'ENCOUNTER_CARD'

    # Evidence cards - act as optional treacheries (encounter cards)
    if 'evidence' in card_type_normalized:
        return 'ENCOUNTER_CARD_EVIDENCE'

    # Side schemes can be either
    if 'side_scheme' in card_type_normalized:
        return 'SIDE_SCHEME'

    # Villain cards
    if 'villain' in card_type_normalized:
        return 'ENCOUNTER_CARD_VILLAIN'

    return 'UNKNOWN'


def load_cards_from_json(zip_path: str):
    """
    Load all cards from the JSON zip file.
    """
    all_cards = []
    with zipfile.ZipFile(zip_path) as z:
        for name in z.namelist():
            try:
                data = json.loads(z.read(name))
                if isinstance(data, list):
                    all_cards.extend(data)
                else:
                    all_cards.append(data)
            except Exception as e:
                print(f"Warning: Could not read {name}: {e}")

    return all_cards


def categorize_cards(cards):
    """
    Add categorization to cards.
    """
    # Create a mapping of card codes to full card data for duplicate lookup
    card_map = {card['code']: card for card in cards if 'name' in card and card.get('name') != 'N/A'}

    for card in cards:
        card_type = card.get('type_code', 'unknown')
        set_code = card.get('set_code', '')
        name = card.get('name', '')

        # Handle duplicate cards - inherit categorization from original
        if card_type == 'unknown' or not name:
            duplicate_of = card.get('duplicate_of')
            if duplicate_of and duplicate_of in card_map:
                original = card_map[duplicate_of]
                card_type = original.get('type_code', 'unknown')
                set_code = original.get('set_code', '')
                name = original.get('name', '')
                # Store the reference to original
                card['is_duplicate'] = True
                card['original_name'] = name
                card['original_type'] = card_type

        card['dorso_category'] = get_dorso_category(card_type, set_code, name)
        card['game_category'] = get_game_category(card_type, set_code, name)
        card['card_description'] = f"{card_type.upper()} ({card['dorso_category']} dorso)"

    return cards


def print_summary(cards):
    """
    Print a summary of card categorization.
    """
    print("=" * 80)
    print("MARVEL CHAMPIONS CARD CATEGORIZATION SUMMARY")
    print("=" * 80)

    total_cards = len(cards)
    print(f"\nTotal cards in database: {total_cards:,}")

    # By dorso category
    print("\n" + "=" * 80)
    print("BY DORSO (CARD BACK) CATEGORY")
    print("=" * 80)

    dorso_counts = defaultdict(int)
    for card in cards:
        dorso_counts[card['dorso_category']] += 1

    for dorso in ['BLUE', 'ORANGE', 'PURPLE', 'UNKNOWN']:
        count = dorso_counts.get(dorso, 0)
        if count > 0:
            percentage = (count / total_cards) * 100
            print(f"{dorso:12} {count:6,} cards ({percentage:5.1f}%)")

    # By card type
    print("\n" + "=" * 80)
    print("BY CARD TYPE")
    print("=" * 80)

    type_counts = defaultdict(int)
    type_dorso_map = {}
    for card in cards:
        card_type = card.get('type_code', 'unknown')
        type_counts[card_type] += 1
        if card_type not in type_dorso_map:
            type_dorso_map[card_type] = card['dorso_category']

    for card_type, count in sorted(type_counts.items(), key=lambda x: x[1], reverse=True):
        dorso = type_dorso_map[card_type]
        percentage = (count / total_cards) * 100
        print(f"{card_type:20} {count:6,} cards ({percentage:5.1f}%) - {dorso} dorso")

    # By game category
    print("\n" + "=" * 80)
    print("BY GAME CATEGORY")
    print("=" * 80)

    game_counts = defaultdict(int)
    for card in cards:
        game_counts[card['game_category']] += 1

    for category, count in sorted(game_counts.items(), key=lambda x: x[1], reverse=True):
        percentage = (count / total_cards) * 100
        print(f"{category:30} {count:6,} cards ({percentage:5.1f}%)")

    # Sample cards from each category
    print("\n" + "=" * 80)
    print("SAMPLE CARDS FROM EACH CATEGORY")
    print("=" * 80)

    card_types = set(card.get('type_code', 'unknown') for card in cards)
    for card_type in sorted(card_types):
        subset = [c for c in cards if c.get('type_code') == card_type]
        if subset:
            dorso = subset[0]['dorso_category']
            print(f"\n{card_type.upper()} ({dorso} dorso):")
            sample_cards = subset[:3]
            for card in sample_cards:
                name = card.get('name', 'N/A')
                set_code = card.get('set_code', 'N/A')
                print(f"  - {name} (set: {set_code})")


def main():
    """
    Main function to categorize cards and generate output.
    """
    # Define paths
    base_path = Path('data/processed')
    zip_path = Path('data/raw/cards.zip')
    output_file = base_path / 'categorized_cards.json'
    summary_file = base_path / 'categorization_summary.json'

    # Load the data
    print("Loading card data from JSON...")
    cards = load_cards_from_json(zip_path)
    print(f"Loaded {len(cards):,} cards")

    # Categorize
    print("\nCategorizing cards...")
    cards = categorize_cards(cards)

    # Print summary
    print_summary(cards)

    # Save categorized data
    print(f"\nSaving categorized data to {output_file}...")
    with open(output_file, 'w') as f:
        json.dump(cards, f, indent=2)

    # Save summary
    summary = {
        'total_cards': len(cards),
        'by_dorso_category': {
            'BLUE': sum(1 for c in cards if c['dorso_category'] == 'BLUE'),
            'ORANGE': sum(1 for c in cards if c['dorso_category'] == 'ORANGE'),
            'PURPLE': sum(1 for c in cards if c['dorso_category'] == 'PURPLE'),
            'UNKNOWN': sum(1 for c in cards if c['dorso_category'] == 'UNKNOWN')
        },
        'by_game_category': {
            cat: sum(1 for c in cards if c['game_category'] == cat)
            for cat in set(c['game_category'] for c in cards)
        }
    }

    with open(summary_file, 'w') as f:
        json.dump(summary, f, indent=2)

    print(f"Summary saved to {summary_file}")
    print("\n✅ Card categorization complete!")


if __name__ == "__main__":
    main()

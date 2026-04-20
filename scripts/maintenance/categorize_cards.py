#!/usr/bin/env python3
"""
Categorize Marvel Champions cards by type and dorso (card back) color.
Based on the official Marvel Champions card classification system.

Usage:
    python scripts/categorize_cards.py
"""
import pandas as pd
import json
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
        'hero', 'alter-ego', 'ally', 'event', 'upgrade', 'support',
        'player_side_scheme', 'resource'
    }

    # Encounter card types (Orange dorso)
    encounter_card_types = {
        'minion', 'treachery', 'environment', 'side_scheme',
        'obligation', 'nemesis'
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
        'CAMPAIGN_CARD' - Campaign-specific cards
        'SPECIAL_CARD' - Special case cards (obligations, nemesis)
    """
    card_type_normalized = card_type.lower().replace('-', '_').replace(' ', '_')

    # Hero cards (player deck)
    hero_types = {'hero', 'alter-ego', 'ally', 'event', 'upgrade', 'support', 'resource'}
    if card_type_normalized in hero_types:
        return 'HERO_CARD'

    # Special cards that belong to heroes but have encounter card backs
    if card_type_normalized == 'obligation':
        return 'SPECIAL_CARD_OBLIGATION'
    if card_type_normalized == 'nemesis':
        return 'SPECIAL_CARD_NEMESIS'

    # Encounter cards
    encounter_types = {'minion', 'treachery', 'environment', 'main_scheme'}
    if card_type_normalized in encounter_types:
        return 'ENCOUNTER_CARD'

    # Side schemes can be either
    if 'side_scheme' in card_type_normalized:
        # This would need additional logic to determine player vs encounter
        return 'SIDE_SCHEME'

    # Villain cards
    if 'villain' in card_type_normalized:
        return 'ENCOUNTER_CARD_VILLAIN'

    return 'UNKNOWN'


def categorize_cards(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add categorization columns to the card DataFrame.
    """
    # Create new categorization columns
    df['dorso_category'] = df['type_code'].apply(
        lambda x: get_dorso_category(x)
    )

    df['game_category'] = df['type_code'].apply(
        lambda x: get_game_category(x)
    )

    # Add a human-readable description
    df['card_description'] = df.apply(
        lambda row: f"{row['type_code'].upper()} ({row['dorso_category']} dorso)",
        axis=1
    )

    return df


def print_summary(df: pd.DataFrame):
    """
    Print a summary of card categorization.
    """
    print("=" * 80)
    print("MARVEL CHAMPIONS CARD CATEGORIZATION SUMMARY")
    print("=" * 80)

    # Overall statistics
    total_cards = len(df)
    print(f"\nTotal cards in database: {total_cards:,}")

    # By dorso category
    print("\n" + "=" * 80)
    print("BY DORSO (CARD BACK) CATEGORY")
    print("=" * 80)

    dorso_counts = df['dorso_category'].value_counts()
    for dorso, count in dorso_counts.items():
        percentage = (count / total_cards) * 100
        print(f"{dorso:12} {count:6,} cards ({percentage:5.1f}%)")

    # By card type
    print("\n" + "=" * 80)
    print("BY CARD TYPE")
    print("=" * 80)

    type_counts = df['type_code'].value_counts()
    for card_type, count in type_counts.items():
        dorso = df[df['type_code'] == card_type]['dorso_category'].iloc[0]
        percentage = (count / total_cards) * 100
        print(f"{card_type:20} {count:6,} cards ({percentage:5.1f}%) - {dorso} dorso")

    # By game category
    print("\n" + "=" * 80)
    print("BY GAME CATEGORY")
    print("=" * 80)

    game_counts = df['game_category'].value_counts()
    for category, count in game_counts.items():
        percentage = (count / total_cards) * 100
        print(f"{category:30} {count:6,} cards ({percentage:5.1f}%)")

    # Sample cards from each category
    print("\n" + "=" * 80)
    print("SAMPLE CARDS FROM EACH CATEGORY")
    print("=" * 80)

    for card_type in df['type_code'].unique():
        subset = df[df['type_code'] == card_type]
        print(f"\n{card_type.upper()} ({subset['dorso_category'].iloc[0]} dorso):")
        sample_cards = subset[['name', 'set_code']].head(3)
        for _, card in sample_cards.iterrows():
            print(f"  - {card['name']} (set: {card['set_code']})")


def main():
    """
    Main function to categorize cards and generate output.
    """
    # Define paths
    base_path = Path('data/processed')
    input_file = base_path / 'raw_cards.parquet'
    output_file = base_path / 'categorized_cards.parquet'
    summary_file = base_path / 'categorization_summary.json'

    # Load the data
    print("Loading card data...")
    df = pd.read_parquet(input_file)
    print(f"Loaded {len(df):,} cards")

    # Categorize
    print("\nCategorizing cards...")
    df = categorize_cards(df)

    # Print summary
    print_summary(df)

    # Save categorized data
    print(f"\nSaving categorized data to {output_file}...")
    df.to_parquet(output_file, index=False)

    # Save summary as JSON
    summary = {
        'total_cards': int(len(df)),
        'by_dorso_category': df['dorso_category'].value_counts().to_dict(),
        'by_card_type': df['type_code'].value_counts().to_dict(),
        'by_game_category': df['game_category'].value_counts().to_dict(),
        'card_types_with_dorso': {
            card_type: df[df['type_code'] == card_type]['dorso_category'].iloc[0]
            for card_type in df['type_code'].unique()
        }
    }

    with open(summary_file, 'w') as f:
        json.dump(summary, f, indent=2)

    print(f"Summary saved to {summary_file}")
    print("\n✅ Card categorization complete!")


if __name__ == "__main__":
    main()

import pandas as pd
import json
from collections import Counter

# Load the parquet file
print('Loading raw_cards.parquet...')
df = pd.read_parquet('data/processed/raw_cards.parquet')

print(f'\nTotal cards: {len(df)}')
print(f'Total columns: {len(df.columns)}')

# 1. List ALL columns and their basic statistics
print('\n=== ALL COLUMNS ANALYSIS ===')
for col in df.columns:
    non_null = df[col].notna().sum()
    unique_vals = df[col].nunique()
    
    # Get sample values
    if non_null > 0:
        sample = df[col].dropna().head(5).tolist()
    else:
        sample = []
        
    print(f'{col}: Non-null={non_null}, Unique={unique_vals}, Sample={sample[:2]}')

# 2. Traits analysis
if 'traits' in df.columns:
    print('\n--- TRAITS ANALYSIS ---')
    all_traits = []
    for traits_list in df['traits'].dropna():
        if isinstance(traits_list, list):
            all_traits.extend(traits_list)
    
    trait_counts = Counter(all_traits)
    print(f'\nTotal unique traits: {len(trait_counts)}')
    print('\nTop 20 most common traits:')
    for trait, count in trait_counts.most_common(20):
        print(f'  {trait}: {count}')
    
    # Check for specific traits
    specific_traits = ['steady', 'stalwart', 'piercing', 'overkill']
    for trait in specific_traits:
        count = trait_counts.get(trait, 0)
        print(f'\n{trait.upper()} appears in {count} cards ({count/len(df)*100:.1f}%)')

# Hand size analysis
if 'hand_size' in df.columns:
    print('\n--- HAND SIZE ANALYSIS ---')
    hand_size_df = df[df['hand_size'].notna()]
    print(f'\nCards with hand_size: {len(hand_size_df)}')
    print('\nHand size distribution:')
    print(hand_size_df['hand_size'].value_counts().sort_index())

# Scheme acceleration and threat
if 'scheme_acceleration' in df.columns:
    print('\n--- SCHEME ACCELERATION ---')
    acc_df = df[df['scheme_acceleration'].notna()]
    print(f'\nCards with scheme_acceleration: {len(acc_df)}')
    print('Scheme acceleration distribution:')
    print(acc_df['scheme_acceleration'].value_counts().sort_index())

if 'scheme_threat' in df.columns:
    print('\n--- SCHEME THREAT ---')
    threat_df = df[df['scheme_threat'].notna()]
    print(f'\nCards with scheme_threat: {len(threat_df)}')
    print('Scheme threat distribution:')
    print(threat_df['scheme_threat'].value_counts().sort_index())

if 'hazard' in df.columns:
    print('\n--- HAZARD ---')
    hazard_df = df[df['hazard'].notna()]
    print(f'\nCards with hazard: {len(hazard_df)}')
    print('Hazard distribution:')
    print(hazard_df['hazard'].value_counts().sort_index())

if 'crisis' in df.columns:
    print('\n--- CRISIS ---')
    crisis_df = df[df['crisis'].notna()]
    print(f'\nCards with crisis: {len(crisis_df)}')
    print('Crisis distribution:')
    print(crisis_df['crisis'].value_counts().sort_index())

# Boost distribution on encounter cards
if 'boost' in df.columns:
    print('\n--- BOOST ANALYSIS ---')
    boost_df = df[df['boost'].notna()]
    print(f'\nEncounter cards with boost: {len(boost_df)}')
    print('Boost distribution:')
    boost_counts = boost_df['boost'].value_counts().sort_index()
    for boost, count in boost_counts.items():
        print(f'  {boost}: {count}')

# Attack, Scheme, Health distributions on minions
if 'card_type' in df.columns:
    minions = df[(df['card_type'] == 'Minion') & df['attack'].notna()]
    print(f'\n--- MINION ATTACK ---')
    print(f'Minions with attack: {len(minions)}')
    print('Attack distribution:')
    print(minions['attack'].value_counts().sort_index())
    
    minion_scheme = df[(df['card_type'] == 'Minion') & df['scheme'].notna()]
    print(f'\n--- MINION SCHEME ---')
    print(f'Minions with scheme: {len(minion_scheme)}')
    print('Scheme distribution:')
    print(minion_scheme['scheme'].value_counts().sort_index())
    
    minion_health = df[(df['card_type'] == 'Minion') & df['health'].notna()]
    print(f'\n--- MINION HEALTH ---')
    print(f'Minions with health: {len(minion_health)}')
    print('Health distribution:')
    print(minion_health['health'].value_counts().sort_index())

# Stage field on villains and main schemes
if 'stage' in df.columns:
    print('\n--- STAGE ANALYSIS ---')
    stage_df = df[df['stage'].notna()]
    print(f'\nCards with stage: {len(stage_df)}')
    print('Stage distribution:')
    stage_counts = stage_df['stage'].value_counts().sort_index()
    for stage, count in stage_counts.items():
        print(f'  Stage {stage}: {count} cards')

# Resource fields
resource_fields = ['resource_physical', 'resource_mental', 'resource_energy', 'resource_wild']
for field in resource_fields:
    if field in df.columns:
        print(f'\n--- {field.upper()} ---')
        field_df = df[df[field].notna()]
        print(f'Cards with {field}: {len(field_df)}')
        print('Resource distribution:')
        print(field_df[field].value_counts().sort_index())

# Quantity fields
quantity_fields = [col for col in df.columns if 'quantity' in col.lower()]
for field in quantity_fields:
    print(f'\n--- {field.upper()} ---')
    field_df = df[df[field].notna()]
    print(f'Cards with {field}: {len(field_df)}')
    print('Quantity distribution:')
    print(field_df[field].value_counts().sort_index())

# 3. Check villain trait data
if 'card_type' in df.columns and 'traits' in df.columns:
    print('\n=== VILLAIN TRAIT ANALYSIS ===')
    villain_df = df[df['card_type'] == 'Villain']
    print(f'\nTotal villains: {len(villain_df)}')
    
    # Check for specific villain traits
    villain_traits = []
    for traits_list in villain_df['traits'].dropna():
        if isinstance(traits_list, list):
            villain_traits.extend(traits_list)
    
    villain_trait_counts = Counter(villain_traits)
    specific_villain_traits = ['steady', 'stalwart', 'piercing', 'overkill']
    
    for trait in specific_villain_traits:
        count = villain_trait_counts.get(trait, 0)
        print(f'\nVillains with "{trait}": {count} ({count/len(villain_df)*100:.1f}%)')

# 4. Encounter card types analysis
if 'card_type' in df.columns:
    print('\n=== ENCOUNTER CARD TYPES ANALYSIS ===')
    encounter_types = ['Side Scheme', 'Environment', 'Attachment', 'Treachery']
    
    for enc_type in encounter_types:
        type_df = df[df['card_type'] == enc_type]
        print(f'\n--- {enc_type.upper()} ({len(type_df)} cards) ---')
        
        if 'base_threat' in type_df.columns:
            threat_df = type_df[type_df['base_threat'].notna()]
            print(f'With base_threat: {len(threat_df)}')
            if not threat_df.empty:
                print('Base threat distribution:')
                print(threat_df['base_threat'].value_counts().sort_index())
        
        if 'threat_per_player' in type_df.columns:
            per_player_df = type_df[type_df['threat_per_player'].notna()]
            print(f'With threat_per_player: {len(per_player_df)}')
            if not per_player_df.empty:
                print('Threat per player distribution:')
                print(per_player_df['threat_per_player'].value_counts().sort_index())
        
        if enc_type == 'Treachery' and 'text' in type_df.columns:
            print('\nSample treachery texts:')
            sample_texts = type_df['text'].dropna().head(3).tolist()
            for i, text in enumerate(sample_texts, 1):
                print(f'  {i}. {text[:200]}...')

print('\n=== ANALYSIS COMPLETE ===')

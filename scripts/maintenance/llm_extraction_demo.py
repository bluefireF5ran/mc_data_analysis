"""
LLM-Driven Rules Extraction - Demonstration

This demonstrates the correct approach: using an LLM to extract structured
rules from the raw GLOSSARY section.

This script requires OpenAI API access.
"""

import json
import sys
from pathlib import Path

# Set UTF-8 encoding
if sys.stdout.encoding != 'utf-8':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')


def load_glossary_section():
    """Load the GLOSSARY section from extracted_rules_v17.json."""
    with open('data/extracted_rules_v17.json', 'r', encoding='utf-8') as f:
        data = json.load(f)

    for section in data.get('sections', []):
        if section.get('title') == 'GLOSSARY':
            return section.get('content', '')

    return None


def extract_with_llm(prompt, text):
    """
    Extract structured information from text using LLM.

    Note: This requires OpenAI API access.
    Remove the if False check and add your API key to use.
    """
    if False:  # Set to True to enable LLM extraction
        import openai

        response = openai.ChatCompletion.create(
            model="gpt-4",
            messages=[
                {"role": "system", "content": "You are a Marvel Champions LCG rules expert. Extract structured information from rules text."},
                {"role": "user", "content": prompt + "\n\n" + text}
            ],
            temperature=0
        )

        return response.choices[0].message.content
    else:
        # Demo mode: Return mock response
        print("[DEMO MODE] LLM extraction would go here")
        print(f"Prompt length: {len(prompt)} characters")
        print(f"Text length: {len(text)} characters")
        return None


def extract_round_flow_demo():
    """Extract round flow structure from GLOSSARY section."""
    print("="*60)
    print("LLM-Driven Round Flow Extraction")
    print("="*60 + "\n")

    # Load GLOSSARY section
    glossary_text = load_glossary_section()
    if not glossary_text:
        print("ERROR: GLOSSARY section not found")
        return

    print(f"Loaded GLOSSARY section: {len(glossary_text)} characters\n")

    # Define extraction prompt
    prompt = """
    Extract the complete Marvel Champions round flow as a machine-readable state machine.

    The round consists of:
    1. Player Phase (beginning, each player takes a turn, ending)
    2. Villain Phase (threat placement, villain/minion activation, reveal encounter cards)

    Output JSON with this structure:
    {
      "phases": [
        {
          "phase_id": "player_phase",
          "display_name": "Player Phase",
          "controller": "players",
          "steps": [
            {
              "step_number": 1,
              "label": "Player phase begins",
              "description": "Player phase begins",
              "mandatory": true,
              "triggers_abilities": [],
              "ends_lasting_effects": [],
              "source_term": "PLAYER_PHASE"
            }
          ]
        }
      ]
    }

    Rules:
    - Do not invent steps. Only use steps explicitly listed in the source.
    - Preserve the exact wording from the rules.
    """

    # Extract with LLM (disabled in demo mode)
    result = extract_with_llm(prompt, glossary_text)

    if result:
        try:
            round_flow = json.loads(result)
            print("\nExtracted Round Flow:")
            print(json.dumps(round_flow, indent=2, ensure_ascii=False))

            # Save to file
            output_path = Path("data/processed/rules_round_flow.json")
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(round_flow, f, indent=2, ensure_ascii=False)

            print(f"\n[OK] Saved to: {output_path}")

        except json.JSONDecodeError as e:
            print(f"\n[ERROR] Failed to parse LLM response: {e}")
            print(f"Response:\n{result}")
    else:
        print("\n[DEMO MODE] LLM extraction disabled")
        print("To enable, set extract_with_llm() to True and add OpenAI API key")


def extract_player_actions_demo():
    """Extract player actions from GLOSSARY section."""
    print("\n" + "="*60)
    print("LLM-Driven Player Actions Extraction")
    print("="*60 + "\n")

    glossary_text = load_glossary_section()
    if not glossary_text:
        print("ERROR: GLOSSARY section not found")
        return

    print(f"Loaded GLOSSARY section: {len(glossary_text)} characters\n")

    prompt = """
    Extract all legal player actions from the Marvel Champions rules.

    Output JSON array with this structure:
    [
      {
        "action_id": "play_card",
        "display_name": "Play a Card",
        "action_type": "play_card",
        "cost": {
          "exhaust_identity": false,
          "resource_cost": null,
          "other": null
        },
        "form_restriction": "any",
        "frequency": "once_per_round",
        "valid_targets": "cards in hand",
        "restrictions": [
          "Card must be played during player phase",
          "Player must have enough resources"
        ],
        "source_term": "PLAYING CARDS"
      }
    ]

    Rules:
    - Extract all action types: basic power, play card, change form, etc.
    - Include costs and restrictions.
    """

    result = extract_with_llm(prompt, glossary_text)

    if result:
        try:
            actions = json.loads(result)
            print("\nExtracted Player Actions:")
            print(json.dumps(actions, indent=2, ensure_ascii=False))

            # Save to file
            output_path = Path("data/processed/rules_player_actions.json")
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(actions, f, indent=2, ensure_ascii=False)

            print(f"\n[OK] Saved to: {output_path}")

        except json.JSONDecodeError as e:
            print(f"\n[ERROR] Failed to parse LLM response: {e}")
    else:
        print("\n[DEMO MODE] LLM extraction disabled")


if __name__ == "__main__":
    print("LLM-Driven Rules Extraction - Demonstration\n")

    extract_round_flow_demo()
    extract_player_actions_demo()

    print("\n" + "="*60)
    print("Demo Complete")
    print("="*60)
    print("\nTo enable actual LLM extraction:")
    print("1. Install: pip install openai")
    print("2. Set extract_with_llm() to True")
    print("3. Add your OpenAI API key")
    print("\nOr use Anthropic API, Azure OpenAI, etc.")
#!/usr/bin/env python3
"""
LLM Pass Executor — Shared Module for Passes 1-9

Loads LLM provider config from llm_settings.json in the project root.
Supports any OpenAI-compatible API (CrofAI, OpenAI, etc.) via the openai SDK.
"""

import json
import os
import re
from pathlib import Path
from typing import Dict, List, Any

ROOT = Path(__file__).resolve().parents[2]
RULES_CLEAN = ROOT / "data" / "processed" / "rules_clean.json"
LLM_SETTINGS = ROOT / "config" / "llm_settings.json"


def load_llm_settings() -> Dict[str, Any]:
    """Load LLM provider config from llm_settings.json."""
    if not LLM_SETTINGS.exists():
        raise FileNotFoundError(
            f"LLM settings not found: {LLM_SETTINGS}\n"
            f"Copy llm_settings.template.json → llm_settings.json and add your API key."
        )
    return json.loads(LLM_SETTINGS.read_text(encoding="utf-8"))


def load_glossary() -> Dict[str, Dict[str, Any]]:
    """Load rules_clean.json into a dict keyed by ID."""
    entries = json.loads(RULES_CLEAN.read_text(encoding="utf-8"))
    return {e["id"]: e for e in entries}


def build_context(term_ids: List[str]) -> str:
    """Format selected glossary entries as rules context."""
    glossary = load_glossary()
    lines = []
    missing = []
    for tid in term_ids:
        entry = glossary.get(tid)
        if entry is None:
            missing.append(tid)
            continue
        lines.append(f"### {entry['term']}\n{entry['raw_text']}\n")
    if missing:
        print(f"WARNING: Term IDs not found in rules_clean.json: {missing}")
    return "\n".join(lines)


def call_llm(system_prompt: str, user_message: str) -> str:
    """Call LLM via OpenAI-compatible API using settings from llm_settings.json."""
    import time
    import openai

    settings = load_llm_settings()
    base_url = settings["base_url"]
    api_key = settings["api_key"]
    model = settings.get("model", "kimi-k2.5")
    max_tokens = settings.get("max_tokens", 32768)
    retries = settings.get("retries", 3)
    timeout = settings.get("timeout", 300)

    client = openai.OpenAI(
        base_url=base_url,
        api_key=api_key,
        timeout=timeout,
    )

    last_error = None
    for attempt in range(1, retries + 1):
        try:
            response = client.chat.completions.create(
                model=model,
                max_tokens=max_tokens,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message}
                ]
            )
            content = response.choices[0].message.content
            if not content:
                raise RuntimeError(
                    f"LLM returned empty content. "
                    f"finish_reason={response.choices[0].finish_reason}, "
                    f"model={response.model}"
                )
            return content
        except (openai.APITimeoutError, openai.InternalServerError, RuntimeError) as e:
            last_error = e
            if attempt < retries:
                wait = 10 * attempt
                print(f"  Attempt {attempt}/{retries} failed ({type(e).__name__}), "
                      f"retrying in {wait}s...")
                time.sleep(wait)
            else:
                print(f"  All {retries} attempts failed.")
    raise last_error


def extract_json(text: str) -> Dict | List:
    """Parse JSON from LLM response, stripping code fences if present."""
    text = text.strip()
    # Strip markdown code fences (```json ... ``` or ``` ... ```)
    if text.startswith("```"):
        lines = text.split("\n")
        # Remove first line (```json or ```) and last line (```)
        end = len(lines) - 1
        while end > 0 and not lines[end].strip().startswith("```"):
            end -= 1
        text = "\n".join(lines[1:end]).strip()
    # Try to find JSON array or object if text has leading prose
    if text and text[0] not in ("{", "["):
        for i, ch in enumerate(text):
            if ch in ("{", "["):
                text = text[i:]
                break
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        # Show first 500 chars for debugging
        preview = text[:500] if text else "(empty)"
        raise json.JSONDecodeError(
            f"Failed to parse LLM response as JSON. Preview:\n{preview}",
            text or "", 0
        ) from e


def run_pass(pass_num: int, system_prompt: str, term_ids: List[str],
             output_filename: str, dry_run: bool = False) -> Dict | List:
    """
    Execute one LLM extraction pass.

    1. Load the requested term IDs from rules_clean.json
    2. Build the user message with those term texts
    3. Call the LLM with the system prompt from the plan
    4. Parse and save JSON output

    If dry_run=True, prints the prompt to stdout instead of calling the API.
    """
    context = build_context(term_ids)
    user_message = (
        "Use ONLY the following rules entries to produce the requested JSON output.\n"
        "Do NOT invent rules. Every field must trace to the provided text.\n"
        "Output valid JSON only — no prose before or after the JSON block.\n\n"
        f"{context}"
    )

    output_path = ROOT / "data" / "processed" / output_filename

    if dry_run:
        print(f"=== PASS {pass_num} — DRY RUN ===")
        print(f"System prompt length: {len(system_prompt)} chars")
        print(f"User message length: {len(user_message)} chars")
        print(f"Term IDs: {term_ids}")
        print(f"Would write to: {output_path}")
        return {}

    raw_response = call_llm(system_prompt, user_message)
    # Retry once on empty/unparseable response
    for attempt in range(2):
        try:
            result = extract_json(raw_response)
            break
        except (json.JSONDecodeError, RuntimeError) as e:
            if attempt == 0:
                print(f"  Attempt 1 failed ({type(e).__name__}), retrying...")
                raw_response = call_llm(system_prompt, user_message)
            else:
                raise

    output_path.write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"Pass {pass_num} → {output_path} ({len(json.dumps(result))} bytes)")
    return result


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(
        description="Run a single LLM extraction pass (1-9)"
    )
    parser.add_argument(
        "--pass-num",
        type=int,
        choices=range(1, 10),
        required=True,
        help="Pass number to run (1-9)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print prompts without calling the API"
    )
    parser.add_argument(
        "--output",
        type=str,
        help="Output filename (default: rules_<pass_num>.json)"
    )

    args = parser.parse_args()
    pass_num = args.pass_num

    if args.output:
        output_filename = args.output
    else:
        output_filename = f"rules_pass{pass_num}.json"

    result = run_pass(pass_num, "", [], output_filename, dry_run=args.dry_run)
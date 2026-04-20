"""Quick API connectivity test — delete after use."""
import json, openai

settings = json.load(open("llm_settings.json", encoding="utf-8"))
client = openai.OpenAI(base_url=settings["base_url"], api_key=settings["api_key"])

print(f"Testing {settings['model']} at {settings['base_url']}...")
try:
    r = client.chat.completions.create(
        model=settings["model"],
        max_tokens=200,
        messages=[{"role": "user", "content": "Reply with exactly: {\"status\": \"ok\"}"}]
    )
    content = r.choices[0].message.content
    print(f"Response: {content!r}")
    print(f"finish_reason: {r.choices[0].finish_reason}")
    print(f"model: {r.model}")
    print(f"content length: {len(content) if content else 0}")
except Exception as e:
    print(f"ERROR: {type(e).__name__}: {e}")

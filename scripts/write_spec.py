"""topic -> spec JSON using any OpenAI-compatible chat API (default: Google Gemini's free tier).

Environment:  LLM_API_KEY (required)   LLM_BASE_URL (default Gemini)   LLM_MODEL (default gemini-flash-latest)
"""
import json, os, sys, urllib.request, urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import spec_tools

SPEC_DOC = (Path(__file__).resolve().parent.parent / "docs" / "SPEC.md").read_text()
SYSTEM = ("You are a scriptwriter and director for 40-second vertical explainer Shorts. You answer with ONE JSON object and nothing else.\n"
          "The JSON must follow this format exactly:\n\n" + SPEC_DOC)


class NoKey(RuntimeError):
    pass


def chat(messages):
    key = os.environ.get("LLM_API_KEY", "").strip()
    if not key:
        raise NoKey("No LLM_API_KEY secret is set, so the topic could not be turned into a script. "
                    "Either add a free Gemini key as the repository secret LLM_API_KEY (see GUIDE.md), or paste a ready-made spec into the issue.")
    base = (os.environ.get("LLM_BASE_URL") or "https://generativelanguage.googleapis.com/v1beta/openai").rstrip("/")
    body = {"model": (os.environ.get("LLM_MODEL") or "gemini-flash-latest"), "messages": messages, "temperature": 0.8, "response_format": {"type": "json_object"}}
    req = urllib.request.Request(base + "/chat/completions", data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    try:
        r = json.load(urllib.request.urlopen(req, timeout=120))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"LLM API error {e.code}: {e.read().decode()[:300]}")
    return r["choices"][0]["message"]["content"]


def write_spec(topic, theme=None):
    user = (f"Topic: {topic}\n" + (f"Use theme: {theme}\n" if theme else "") +
            "Write the Short now: 8 to 10 scenes, 105 to 125 words of narration in total, a strong hook, accurate facts only. JSON only.")
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]
    last = None
    for attempt in range(3):
        txt = chat(msgs)
        try:
            raw = spec_tools.extract_json(txt)
            if theme and "theme" not in raw: raw["theme"] = theme
            spec = spec_tools.normalize(raw)
            if not 80 <= spec["words"] <= 150:
                raise spec_tools.SpecError(f"narration is {spec['words']} words; it must be 105 to 125 words")
            return raw
        except Exception as e:
            last = e; print(f"spec attempt {attempt + 1} rejected: {e}", file=sys.stderr)
            msgs += [{"role": "assistant", "content": txt}, {"role": "user", "content": f"That was rejected: {e}. Return the corrected full JSON object only."}]
    raise RuntimeError(f"could not get a valid spec after 3 tries: {last}")


if __name__ == "__main__":
    print(json.dumps(write_spec(" ".join(sys.argv[1:]) or "why is the sky blue"), indent=2, ensure_ascii=False))

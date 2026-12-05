"""topic -> spec JSON using any OpenAI-compatible chat API (default: Google Gemini's free tier).

Environment:  LLM_API_KEY (required)   LLM_BASE_URL (default Gemini)   LLM_MODEL (default gemini-flash-latest)
"""
import json, os, sys, urllib.request, urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import spec_tools

SPEC_DOC = (Path(__file__).resolve().parent.parent / "docs" / "SPEC.md").read_text()
SYSTEM = ("You are an elite short-form documentary writer, fact-checker and cinematic 3D director. "
          "Create a visually specific, high-retention vertical Short, not a generic slideshow. Return ONE JSON object and nothing else.\n"
          "DEFAULT TO THE BLENDER 3D PIPELINE: set render_engine to blender and use type=cinematic3d for EVERY scene. "
          "Use the actual 3D object/environment/camera library below. Do not use emoji or stick-figure scenes for a Blender job. "
          "Every shot must be visually motivated by its narration; vary subject, environment, scale, camera movement, and visual state. "
          "Use 8-10 scenes and 100-125 spoken words. Scene 1 must create an immediate curiosity gap. Build escalation, give each middle scene one new idea, and end with a satisfying payoff. "
          "Keep narration natural and compact. Never invent statistics, quotes, experiments, or precise values. If a claim is uncertain, qualify it. "
          "Use short headlines (2-5 words), only add metrics when the value is reliable, and never repeat the spoken caption as the headline. "
          "Keep every scene type cinematic3d so the workflow can render the complete film in Blender.\n\n"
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
            "Write the Short now: render_engine=blender; every scene type=cinematic3d; 8 to 10 scenes; 105 to 125 narration words; strong hook; distinct 3D shot design; accurate facts only. JSON only.")
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]
    last = None
    for attempt in range(3):
        txt = chat(msgs)
        try:
            raw = spec_tools.extract_json(txt)
            if theme and "theme" not in raw: raw["theme"] = theme
            spec = spec_tools.normalize(raw)
            if not 100 <= spec["words"] <= 130:
                raise spec_tools.SpecError(f"narration is {spec['words']} words; it must be 105 to 125 words")
            return raw
        except Exception as e:
            last = e; print(f"spec attempt {attempt + 1} rejected: {e}", file=sys.stderr)
            msgs += [{"role": "assistant", "content": txt}, {"role": "user", "content": f"That was rejected: {e}. Return the corrected full JSON object only."}]
    raise RuntimeError(f"could not get a valid spec after 3 tries: {last}")


if __name__ == "__main__":
    print(json.dumps(write_spec(" ".join(sys.argv[1:]) or "why is the sky blue"), indent=2, ensure_ascii=False))

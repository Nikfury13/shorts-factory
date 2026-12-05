"""Validate and normalise a Short spec (JSON) so a sloppy LLM answer can never crash the renderer."""
import json, re

SCENE_TYPES = ["hero", "stage", "number", "versus", "chart", "list", "flow", "timeline", "title"]
THEMES = ["bright", "night", "sunset", "paper", "mint"]
MOODS = ["chill", "upbeat", "dark", "none"]
TRANS = ["whip", "zoom", "cut"]
ACTIONS = ["idle", "walk", "run", "wave", "cheer", "jump", "shock", "point", "shrug", "think", "fall", "dance"]
EMOTIONS = ["happy", "excited", "shocked", "sad", "smug", "scared", "confused", "angry", "dizzy", "cool", "neutral", "laugh", "sleepy"]
COLORS = ["red", "blue", "yellow", "green", "navy", "purple"]


class SpecError(Exception):
    pass


def _clean_str(s, n):
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(s)).strip()
    return s[:n]


def _sanitize(v, depth=0, key=""):
    """keep JSON-safe values only; clip strings, lists and depth"""
    if depth > 5:
        return None
    if isinstance(v, bool) or v is None:
        return v
    if isinstance(v, (int, float)):
        return v if abs(v) < 1e15 else 0
    if isinstance(v, str):
        return _clean_str(v, 320 if key in ("say", "text", "description") else 120)
    if isinstance(v, list):
        return [_sanitize(x, depth + 1, key) for x in v[:12]]
    if isinstance(v, dict):
        return {_clean_str(k, 40): _sanitize(x, depth + 1, k) for k, x in list(v.items())[:30]}
    return None


def extract_json(text):
    """pull the first JSON object out of an LLM answer (handles ```json fences and chatter)"""
    t = text.strip()
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", t, re.S)
    if m:
        t = m.group(1)
    else:
        a, b = t.find("{"), t.rfind("}")
        if a >= 0 and b > a:
            t = t[a:b + 1]
    return json.loads(t)


def _pick(v, allowed, default):
    return v if isinstance(v, str) and v in allowed else default


def normalize(raw):
    if not isinstance(raw, dict):
        raise SpecError("spec must be a JSON object")
    raw = _sanitize(raw)
    scenes_in = raw.get("scenes")
    if not isinstance(scenes_in, list) or not scenes_in:
        raise SpecError('spec needs a non-empty "scenes" list')
    spec = {
        "title": _clean_str(raw.get("title") or "Untitled Short", 100),
        "description": _clean_str(raw.get("description") or "", 400),
        "hashtags": [("#" + re.sub(r"[^\w]", "", str(h))) for h in (raw.get("hashtags") or [])[:6] if re.sub(r"[^\w]", "", str(h))],
        "theme": _pick(raw.get("theme"), THEMES, "bright"),
        "mood": _pick(raw.get("mood"), MOODS, "chill"),
        "voice": _clean_str(raw.get("voice") or "", 40),
        "captions": raw.get("captions") is not False,
        "target_seconds": min(58, max(15, float(raw.get("target_seconds") or 43))),
        "scenes": [],
    }
    tr_cycle = ["whip", "zoom", "whip", "cut"]
    for i, s in enumerate(scenes_in[:18]):
        if not isinstance(s, dict):
            continue
        say = _clean_str(s.get("say") or "", 320)
        if not say:
            continue
        sc = dict(s)
        sc["say"] = say
        sc["type"] = _pick(sc.get("type"), SCENE_TYPES, "title")
        sc["tr"] = _pick(sc.get("tr"), TRANS, tr_cycle[i % len(tr_cycle)])
        if sc["type"] == "title" and not sc.get("text"):
            sc["text"] = say[:60]
        if sc["type"] == "stage":
            sc["actors"] = [dict(a, action=_pick(a.get("action"), ACTIONS, "idle"), emotion=_pick(a.get("emotion"), EMOTIONS, "happy"),
                                 color=_pick(a.get("color"), COLORS, COLORS[j % 6])) for j, a in enumerate(sc.get("actors") or []) if isinstance(a, dict)][:3]
            sc["props"] = [p for p in (sc.get("props") or []) if isinstance(p, dict) and p.get("emoji")][:5]
        if sc["type"] in ("list", "flow", "timeline"):
            sc["items"] = [it for it in (sc.get("items") or []) if isinstance(it, dict) and it.get("text")][:4]
            if not sc["items"]:
                sc["type"] = "title"; sc["text"] = say[:60]
        if sc["type"] == "chart" and not isinstance(sc.get("values"), list):
            sc["type"] = "title"; sc["text"] = say[:60]
        spec["scenes"].append(sc)
    if len(spec["scenes"]) < 3:
        raise SpecError("need at least 3 scenes with a non-empty 'say'")
    spec["words"] = sum(len(s["say"].split()) for s in spec["scenes"])
    return spec


EMOJI_KEYS = ("emoji",)


def collect_emoji(spec):
    found = []
    def walk(v, key=""):
        if isinstance(v, dict):
            for k, x in v.items(): walk(x, k)
        elif isinstance(v, list):
            for x in v: walk(x, key)
        elif isinstance(v, str) and key in ("emoji", "orbit") and v and len(v) <= 12:
            found.append(v)
        elif isinstance(v, str) and key == "bubble" and len(v) <= 6 and ord(v[0]) > 0x2000:
            found.append(v)
    walk(spec.get("scenes"))
    found += ["👑"]
    return sorted(set(found))

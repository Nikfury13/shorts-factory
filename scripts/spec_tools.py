"""Validate and normalise a Short spec (JSON) so a sloppy LLM answer can never crash the renderer."""
import json, re

SCENE_TYPES = ["hero", "stage", "minecraft", "number", "versus", "chart", "list", "flow", "timeline", "title", "cinematic", "cinematic3d", "3d"]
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
    """Keep JSON-safe values while allowing bounded voxel/scene arrays."""
    if depth > 7:
        return None
    if isinstance(v, bool) or v is None:
        return v
    if isinstance(v, (int, float)):
        return v if abs(v) < 1e15 else 0
    if isinstance(v, str):
        return _clean_str(v, 320 if key in ("say", "text", "description", "title") else 160)
    if isinstance(v, list):
        limits = {"scenes": 18, "blocks": 320, "structures": 16, "actors": 12, "props": 40, "elements": 4}
        return [_sanitize(x, depth + 1, key) for x in v[:limits.get(key, 12)]]
    if isinstance(v, dict):
        return {_clean_str(k, 40): _sanitize(x, depth + 1, k) for k, x in list(v.items())[:80]}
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
    requested_engine = raw.get("render_engine", "auto")
    if requested_engine not in ("auto", "blender", "canvas"):
        requested_engine = "auto"
    spec = {
        "title": _clean_str(raw.get("title") or "Untitled Short", 100),
        "description": _clean_str(raw.get("description") or "", 400),
        "hashtags": [("#" + re.sub(r"[^\w]", "", str(h))) for h in (raw.get("hashtags") or [])[:6] if re.sub(r"[^\w]", "", str(h))],
        "theme": _pick(raw.get("theme"), THEMES, "bright"),
        "mood": _pick(raw.get("mood"), MOODS, "chill"),
        "voice": _clean_str(raw.get("voice") or "", 40),
        "render_engine": requested_engine,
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
        if sc["type"] == "3d":
            sc["type"] = "cinematic3d"
        sc["tr"] = _pick(sc.get("tr"), TRANS, tr_cycle[i % len(tr_cycle)])
        if sc["type"] == "title" and not sc.get("text"):
            sc["text"] = say[:60]
        if sc["type"] == "cinematic":
            sc["object"] = _pick(sc.get("object"), ["bottle", "molecule", "sun", "blackhole", "sphere", "cube"], "sphere")
            sc["camera"] = _pick(sc.get("camera"), ["push", "pull", "drift", "locked"], "push")
            sc["size"] = min(1.5, max(.45, float(sc.get("size") or 1)))
            sc["particles"] = min(100, max(0, int(sc.get("particles") or 0)))
            sc["fill"] = min(1, max(0, float(sc.get("fill", .55))))
            sc["x"] = min(980, max(100, float(sc.get("x") or 540)))
            sc["y"] = min(1300, max(350, float(sc.get("y") or 750)))
            if isinstance(sc.get("metric"), dict):
                sc["metric"] = {k: _clean_str(v, 40) for k, v in sc["metric"].items() if k in ("value", "label")}
        if sc["type"] == "cinematic3d":
            sc["object"] = _pick(sc.get("object"), ["bottle", "beaker", "testtube", "molecule", "atom", "dna", "sun", "blackhole", "planet", "earth", "moon", "cell", "heart", "brain", "skull", "gear", "rocket", "car", "house", "tree", "hourglass", "mountain", "volcano", "microscope", "phone", "book", "microchip", "magnet", "lightbulb", "satellite", "wind_turbine", "person", "cat", "dog", "bird", "fish", "dinosaur", "airplane", "ship", "train", "cube", "sphere", "generic"], "sphere")
            sc["environment"] = _pick(sc.get("environment"), ["studio", "space", "lab", "forest", "ocean", "city", "industrial", "desert", "micro"], "studio")
            sc["camera"] = _pick(sc.get("camera"), ["push", "pull", "macro", "wide", "top_down", "orbit", "orbit_left", "orbit_right", "pan_left", "pan_right", "tilt_up", "tilt_down", "handheld", "locked"], "push")
            sc["action"] = _pick(sc.get("action"), ["idle", "spin", "rise", "fall", "pulse", "explode", "shake", "orbit", "fill", "heat", "open"], "idle")
            sc["size"] = min(1.5, max(.55, float(sc.get("size") or 1)))
            sc["particles"] = min(100, max(0, int(sc.get("particles") or 0)))
            sc["fill"] = min(1, max(0, float(sc.get("fill", .35))))
            sc["table"] = bool(sc.get("table", sc["object"] == "bottle"))
            for flag in ("pressure", "arrows", "hot", "heat", "glow", "explode"):
                sc[flag] = bool(sc.get(flag, False))
            if sc["action"] == "heat":
                sc["heat"] = True
            if sc["action"] == "explode":
                sc["explode"] = True
            for key in ("headline", "callout", "sub", "background", "color", "liquid_color"):
                if key in sc:
                    sc[key] = _clean_str(sc[key], 80)
            if isinstance(sc.get("metric"), dict):
                sc["metric"] = {k: _clean_str(v, 40) for k, v in sc["metric"].items() if k in ("value", "label")}
            else:
                sc.pop("metric", None)
            sc["transition_seconds"] = min(.24, max(.12, float(sc.get("transition_seconds") or .18)))
            # Optional secondary 3D objects let Claude direct composed scenes
            # (e.g. bottle + glass fragments + measuring cylinder), not just one hero.
            valid_objects = ["bottle", "beaker", "testtube", "molecule", "atom", "dna", "sun", "blackhole", "planet", "earth", "moon", "cell", "heart", "brain", "skull", "gear", "rocket", "car", "house", "tree", "hourglass", "mountain", "volcano", "microscope", "phone", "book", "microchip", "magnet", "lightbulb", "satellite", "wind_turbine", "person", "cat", "dog", "bird", "fish", "dinosaur", "airplane", "ship", "train", "cube", "sphere", "generic"]
            elements = []
            for element in (sc.get("elements") or [])[:4]:
                if not isinstance(element, dict):
                    continue
                eobj = _pick(element.get("object"), valid_objects, "sphere")
                e = {"object": eobj}
                for key, low, high, default in (("x", -5, 5, 0), ("y", -4, 4, .4), ("z", -2, 5, 0), ("size", .15, .9, .35), ("rotation", -6.28, 6.28, 0), ("fill", 0, 1, .35)):
                    try: value = float(element.get(key, default))
                    except (TypeError, ValueError): value = default
                    e[key] = min(high, max(low, value))
                for key in ("color", "liquid_color"):
                    if key in element:
                        e[key] = _clean_str(element[key], 16)
                if eobj == "bottle":
                    e["table"] = False
                elements.append(e)
            sc["elements"] = elements
        if sc["type"] == "stage":
            sc["actors"] = [dict(a, action=_pick(a.get("action"), ACTIONS, "idle"), emotion=_pick(a.get("emotion"), EMOTIONS, "happy"),
                                 color=_pick(a.get("color"), COLORS, COLORS[j % 6])) for j, a in enumerate(sc.get("actors") or []) if isinstance(a, dict)][:3]
            sc["props"] = [p for p in (sc.get("props") or []) if isinstance(p, dict) and p.get("emoji")][:5]
        if sc["type"] == "minecraft":
            # Preserve the repository's existing voxel Canvas scene type.
            sc["environment"] = _clean_str(sc.get("environment") or "plains", 40)
            sc["blocks"] = [b for b in (sc.get("blocks") or []) if isinstance(b, dict)][:320]
            sc["structures"] = [b for b in (sc.get("structures") or []) if isinstance(b, dict)][:16]
            sc["actors"] = [a for a in (sc.get("actors") or []) if isinstance(a, dict)][:12]
            sc["props"] = [p for p in (sc.get("props") or []) if isinstance(p, dict)][:40]
            try:
                sc["particles"] = max(0, min(100, int(sc.get("particles", 24))))
            except (TypeError, ValueError):
                sc["particles"] = 24
            for actor in sc["actors"]:
                actor["kind"] = _clean_str(actor.get("kind") or actor.get("type") or "steve", 40)
                actor["action"] = _clean_str(actor.get("action") or "idle", 24)
                try:
                    actor["scale"] = max(.4, min(3.0, float(actor.get("scale", 1))))
                except (TypeError, ValueError):
                    actor["scale"] = 1.0
        if sc["type"] in ("list", "flow", "timeline"):
            sc["items"] = [it for it in (sc.get("items") or []) if isinstance(it, dict) and it.get("text")][:4]
            if not sc["items"]:
                sc["type"] = "title"; sc["text"] = say[:60]
        if sc["type"] == "chart" and not isinstance(sc.get("values"), list):
            sc["type"] = "title"; sc["text"] = say[:60]
        spec["scenes"].append(sc)
    if len(spec["scenes"]) < 3:
        raise SpecError("need at least 3 scenes with a non-empty 'say'")
    has_3d = any(s["type"] == "cinematic3d" for s in spec["scenes"])
    all_3d = all(s["type"] == "cinematic3d" for s in spec["scenes"])
    if has_3d and not all_3d:
        raise SpecError("A Short cannot mix cinematic3d shots with legacy Canvas shots yet. Use cinematic3d for every scene, or use only Canvas scene types.")
    if spec["render_engine"] == "blender" and not all_3d:
        raise SpecError("render_engine='blender' requires every scene to use type='cinematic3d'.")
    if spec["render_engine"] == "canvas" and has_3d:
        raise SpecError("render_engine='canvas' cannot render cinematic3d scenes. Set render_engine='blender'.")
    if spec["render_engine"] == "auto":
        spec["render_engine"] = "blender" if all_3d else "canvas"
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

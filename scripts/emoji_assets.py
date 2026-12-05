"""Best-effort: download crisp Twemoji SVGs for the emoji a spec uses. All-or-nothing so one video never mixes two emoji styles."""
import urllib.request, os

BASES = ["https://cdn.jsdelivr.net/gh/jdecked/twemoji@15.1.0/assets/svg/", "https://raw.githubusercontent.com/jdecked/twemoji/v15.1.0/assets/svg/"]


def fname(e):
    cps = [f"{ord(c):x}" for c in e]
    if "200d" not in cps:
        cps = [c for c in cps if c != "fe0f"]
    return "-".join(cps) + ".svg"


def fetch(emojis, dest):
    os.makedirs(dest, exist_ok=True)
    got = []
    for e in emojis:
        f = fname(e); p = os.path.join(dest, f); ok = os.path.exists(p)
        for base in ([] if ok else BASES):
            try:
                data = urllib.request.urlopen(urllib.request.Request(base + f, headers={"User-Agent": "shorts-factory"}), timeout=8).read()
                if b"<svg" in data[:400]:
                    open(p, "wb").write(data); ok = True; break
            except Exception:
                continue
        if not ok:
            print(f"emoji: could not fetch {e} ({f}); using the system emoji font for this video")
            return []
        got.append([e, f])
    return got

"""Music bed + sound effects, synthesised in code (no downloads, no copyright). Voice always dominates."""
import numpy as np
from tts import SR, read_wav, write_wav

MOODS = {  # bpm, root midi, chord offsets (minor/major triads) progression, pluck density
    "chill":  dict(bpm=84,  root=57, prog=[(0, "m"), (-4, "M"), (-9, "M"), (-2, "M")], arp=2, hat=False),
    "upbeat": dict(bpm=112, root=60, prog=[(0, "M"), (-3, "m"), (-7, "M"), (-5, "M")], arp=2, hat=True),
    "dark":   dict(bpm=90,  root=52, prog=[(0, "m"), (-2, "M"), (-4, "M"), (-7, "m")], arp=1, hat=False),
}
TRI = {"m": (0, 3, 7), "M": (0, 4, 7)}
mtof = lambda m: 440.0 * 2 ** ((m - 69) / 12)


def _env(n, a, r):
    e = np.ones(n, np.float32); na, nr = min(n, int(a * SR)), min(n, int(r * SR))
    if na: e[:na] = np.linspace(0, 1, na)
    if nr: e[-nr:] *= np.linspace(1, 0, nr)
    return e


def music(total, mood):
    m = MOODS.get(mood)
    out = np.zeros(int(total * SR) + SR, np.float32)
    if not m:
        return out[:int(total * SR)]
    beat = 60 / m["bpm"]; bar = beat * 4; nbars = int(total / bar) + 2
    for b in range(nbars):
        off, kind = m["prog"][b % 4]; t0 = int(b * bar * SR)
        if t0 >= len(out): break
        notes = [m["root"] + off + x for x in TRI[kind]]
        n = int(bar * SR); t = np.arange(n) / SR
        pad = sum(np.sin(2 * np.pi * mtof(x) * t) + .4 * np.sin(2 * np.pi * mtof(x) * 2.003 * t) for x in notes) * _env(n, .35, .5) * .05
        bass = np.sin(2 * np.pi * mtof(notes[0] - 12) * t) * _env(n, .02, .3) * .16
        seg = (pad + bass).astype(np.float32)
        step = beat / m["arp"]; k = 0
        while k * step < bar:
            nn = int(step * 1.6 * SR); tt = np.arange(nn) / SR; f = mtof(notes[k % 3] + 12 * (1 + (k // 3) % 2))
            pl = (np.sin(2 * np.pi * f * tt) + .35 * np.sin(2 * np.pi * 2 * f * tt)) * np.exp(-tt * 7) * .07
            s0 = int(k * step * SR); e0 = min(n, s0 + nn); seg[s0:e0] += pl[:e0 - s0]; k += 1
        if m["hat"]:
            rng = np.random.default_rng(b)
            for h in range(8):
                s0 = int(h * beat / 2 * SR); nn = int(.05 * SR); seg[s0:s0 + nn] += rng.standard_normal(nn).astype(np.float32) * np.exp(-np.arange(nn) / SR * 90) * .018
        e1 = min(len(out), t0 + n); out[t0:e1] += seg[:e1 - t0]
    out = out[:int(total * SR)]
    out *= np.clip(np.minimum(np.arange(len(out)) / (2 * SR), (len(out) - np.arange(len(out))) / (2.5 * SR)), 0, 1)   # fade in / out
    return out


def whoosh(dur=.38):
    n = int(dur * SR); rng = np.random.default_rng(1); x = rng.standard_normal(n).astype(np.float32); y = np.zeros(n, np.float32); s = 0.0
    for i in range(n):                                   # one-pole low-pass whose cutoff sweeps up then down
        p = i / n; a = .02 + .5 * np.sin(np.pi * p) ** 2; s += a * (x[i] - s); y[i] = s
    return y * np.sin(np.pi * np.arange(n) / n) ** 1.5 * 1.6


def pop(f0=900, dur=.09):
    n = int(dur * SR); t = np.arange(n) / SR
    return (np.sin(2 * np.pi * (f0 * np.exp(-t * 14)) * t) * np.exp(-t * 38)).astype(np.float32)


def chime():
    out = np.zeros(int(1.4 * SR), np.float32)
    for k, f in enumerate([784, 988, 1175]):
        n = int(1.1 * SR); t = np.arange(n) / SR; s0 = int(k * .09 * SR)
        out[s0:s0 + n] += (np.sin(2 * np.pi * f * t) + .3 * np.sin(2 * np.pi * 2 * f * t)) * np.exp(-t * 3.2) * .5
    return out


def place(buf, clip, at, gain):
    s = int(at * SR)
    if s >= len(buf): return
    e = min(len(buf), s + len(clip)); buf[s:e] += clip[:e - s] * gain


def build(scenes, lines, total, mood, out_path):
    """scenes: list of {start,end,tr,type}; lines: tts results (wav per scene). Writes a mixed 48k mono wav."""
    N = int(total * SR); voice = np.zeros(N, np.float32)
    for sc, ln in zip(scenes, lines):
        a = read_wav(ln["wav"]); s = int((sc["start"] + sc["voice_at"]) * SR); e = min(N, s + len(a)); voice[s:e] += a[:e - s]
    # duck the music under speech
    win = int(.05 * SR); env = np.convolve(np.abs(voice), np.ones(win, np.float32) / win, mode="same")
    duck = np.clip(env / .03, 0, 1); k = np.exp(-1 / (.25 * SR)); sm = np.zeros(N, np.float32); c = 0.0
    step = 48
    for i in range(0, N, step):                            # fast attack, slow release
        v = duck[i:i + step].max(); c = v if v > c else c * (k ** step) + v * (1 - k ** step); sm[i:i + step] = c
    mus = music(total, mood) * (1 - .72 * sm) * .85
    sfx = np.zeros(N, np.float32); wh = whoosh(); pp = pop()
    for i, sc in enumerate(scenes[:-1]):
        nxt = scenes[i + 1]
        if sc.get("tr") in ("whip", "zoom"): place(sfx, wh, nxt["start"] - .2, .22)
        else: place(sfx, pp, nxt["start"], .3)
    place(sfx, chime(), scenes[-1]["start"] + .15, .16)
    mix = voice * 1.0 + mus + sfx
    peak = np.abs(mix).max()
    if peak > .95: mix *= .95 / peak
    write_wav(out_path, mix)

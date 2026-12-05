"""Text-to-speech for each scene. Returns one 48 kHz mono 16-bit wav per scene plus word timings.

Providers (tried in this order unless you ask for one):
  kokoro  free, runs on the GitHub runner (Kokoro-82M via kokoro-onnx; model files downloaded once and cached)
  edge    Microsoft neural voices through the edge-tts package (gives exact word timings)
  espeak  robotic last resort (apt install espeak-ng)
  fake    TEST ONLY: speech-shaped noise so the pipeline can be tested without a voice
"""
import asyncio, os, re, subprocess, sys, tempfile, wave
import numpy as np

SR = 48000


def _to_wav48(src, dst):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", dst], check=True)


def wav_info(path):
    with wave.open(path) as w:
        return w.getnframes() / w.getframerate()


def read_wav(path):
    with wave.open(path) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768
    return a


def write_wav(path, a):
    a = np.clip(a, -1, 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((a * 32767).astype("<i2").tobytes())


def trim_silence(path, thr=0.008):
    a = read_wav(path); idx = np.where(np.abs(a) > thr)[0]
    if len(idx) == 0:
        return
    s, e = max(0, idx[0] - int(.03 * SR)), min(len(a), idx[-1] + int(.08 * SR))
    write_wav(path, a[s:e])


def proportional_words(text, dur):
    """spread the words of a sentence over its voice duration, by length, with pauses after punctuation"""
    words = text.split()
    wts = [max(2, len(re.sub(r"\W", "", w))) + (3 if w[-1:] in ",;:" else 5 if w[-1:] in ".?!" else 0) for w in words]
    speak = [max(2, len(re.sub(r"\W", "", w))) for w in words]
    tot = sum(wts); out = []; t = 0.0
    for w, wt, sp in zip(words, wts, speak):
        span = dur * wt / tot; out.append((w, t, t + span * sp / wt)); t += span
    return out


# ---------- kokoro ----------
_kokoro = None
def _kokoro_model():
    global _kokoro
    if _kokoro is None:
        from kokoro_onnx import Kokoro, EspeakConfig
        import espeakng_loader, shutil
        data = espeakng_loader.get_data_path()
        if len(data) > 100:                                     # espeak-ng dislikes very long data paths
            short = os.path.join(tempfile.gettempdir(), "kokoro-espeak-ng-data")
            if not os.path.exists(os.path.join(short, "phontab")):
                shutil.rmtree(short, ignore_errors=True); shutil.copytree(data, short)
            data = short
        espeak = EspeakConfig(lib_path=espeakng_loader.get_library_path(), data_path=data)
        d = os.environ.get("KOKORO_DIR", "models")
        _kokoro = Kokoro(os.path.join(d, "kokoro-v1.0.onnx"), os.path.join(d, "voices-v1.0.bin"), espeak_config=espeak)
    return _kokoro


def synth_kokoro(texts, voice, speed, outdir):
    k = _kokoro_model(); res = []
    for i, line in enumerate(texts):
        samples, sr = k.create(line, voice=voice or "am_michael", speed=speed, lang="en-us")
        raw = os.path.join(outdir, f"s{i:02d}.raw.wav")
        import soundfile as sf
        sf.write(raw, samples, sr)
        p = os.path.join(outdir, f"s{i:02d}.wav"); _to_wav48(raw, p); trim_silence(p)
        d = wav_info(p); res.append({"wav": p, "dur": d, "words": proportional_words(line, d)})
    return res


# ---------- edge-tts ----------
def synth_edge(texts, voice, speed, outdir):
    import edge_tts
    voice = voice if voice and "Neural" in voice else "en-US-AndrewNeural"
    rate = f"{int(round((speed / 1.1 - 1) * 100)):+d}%"
    async def one(i, line):
        try:
            com = edge_tts.Communicate(line, voice, rate=rate, boundary="WordBoundary")
        except TypeError:
            com = edge_tts.Communicate(line, voice, rate=rate)
        mp3 = os.path.join(outdir, f"s{i:02d}.mp3"); marks = []
        with open(mp3, "wb") as f:
            async for ch in com.stream():
                if ch["type"] == "audio": f.write(ch["data"])
                elif ch["type"] == "WordBoundary": marks.append((ch["text"], ch["offset"] / 1e7, (ch["offset"] + ch["duration"]) / 1e7))
        return mp3, marks
    res = []
    for i, line in enumerate(texts):
        mp3, marks = asyncio.run(one(i, line))
        p = os.path.join(outdir, f"s{i:02d}.wav"); _to_wav48(mp3, p)
        a = read_wav(p); idx = np.where(np.abs(a) > .008)[0]; lead = max(0, idx[0] - int(.03 * SR)) / SR if len(idx) else 0
        trim_silence(p); d = wav_info(p)
        ws = [(w, max(0, s - lead), max(0, e - lead)) for w, s, e in marks] if len(marks) >= max(1, len(line.split()) // 2) else proportional_words(line, d)
        res.append({"wav": p, "dur": d, "words": ws if len(ws) == len(line.split()) else proportional_words(line, d)})
    return res


# ---------- espeak ----------
def synth_espeak(texts, voice, speed, outdir):
    res = []
    for i, line in enumerate(texts):
        raw = os.path.join(outdir, f"s{i:02d}.raw.wav")
        subprocess.run(["espeak-ng", "-v", "en-us+m3", "-s", str(int(150 * speed / 1.1)), "-w", raw, line], check=True)
        p = os.path.join(outdir, f"s{i:02d}.wav"); _to_wav48(raw, p); trim_silence(p)
        d = wav_info(p); res.append({"wav": p, "dur": d, "words": proportional_words(line, d)})
    return res


# ---------- fake (tests only) ----------
def synth_fake(texts, voice, speed, outdir):
    rng = np.random.default_rng(3); res = []
    for i, line in enumerate(texts):
        parts = []
        for w in line.split():
            n = int(SR * (0.05 + 0.055 * len(re.sub(r"\W", "", w))) / (speed / 1.1)); t = np.arange(n) / SR
            f0 = 120 + 20 * rng.random(); env = np.sin(np.pi * np.arange(n) / n) ** .6 * (0.6 + 0.4 * np.sin(2 * np.pi * 4 * t))
            sig = (np.sin(2 * np.pi * f0 * t) + .5 * np.sin(2 * np.pi * 2 * f0 * t) + .3 * rng.standard_normal(n)) * env * .25
            parts.append(sig.astype(np.float32)); parts.append(np.zeros(int(SR * (.18 if w[-1:] in ".?!" else .09 if w[-1:] in ",;:" else .02)), np.float32))
        a = np.concatenate(parts); p = os.path.join(outdir, f"s{i:02d}.wav"); write_wav(p, a)
        res.append({"wav": p, "dur": len(a) / SR, "words": proportional_words(line, len(a) / SR)})
    return res


PROVIDERS = {"kokoro": synth_kokoro, "edge": synth_edge, "espeak": synth_espeak, "fake": synth_fake}


def synthesize(texts, provider, voice, speed, outdir):
    os.makedirs(outdir, exist_ok=True)
    order = [provider] if provider == "fake" else ([provider] + [p for p in ("kokoro", "edge", "espeak") if p != provider]) if provider and provider != "auto" else ["kokoro", "edge", "espeak"]
    errs = []
    for name in order:
        try:
            r = PROVIDERS[name](texts, voice if name == provider or provider in (None, "auto") else "", speed, outdir)
            print(f"voice: {name} ({len(r)} lines)")
            return name, r
        except Exception as e:
            errs.append(f"{name}: {type(e).__name__}: {e}"); print(f"voice provider {name} failed -> {errs[-1]}", file=sys.stderr)
    raise RuntimeError("no voice provider worked:\n" + "\n".join(errs))

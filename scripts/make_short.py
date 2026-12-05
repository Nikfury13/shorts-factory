#!/usr/bin/env python3
"""spec.json -> finished 1080x1920 MP4 (voice, captions, music, sfx) + QC report + metadata.

  python scripts/make_short.py requests/foo.json --out out/foo [--tts auto|kokoro|edge|espeak|fake] [--workers 4]
"""
import argparse, json, os, shutil, subprocess, sys, math
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import spec_tools, tts, audio, emoji_assets  # noqa: E402

FPS = 30


def run(cmd, **kw):
    return subprocess.run([str(c) for c in cmd], check=True, **kw)


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate:format=duration", "-of", "json", str(path)], capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec"); ap.add_argument("--out", required=True)
    ap.add_argument("--tts", default=os.environ.get("TTS_PROVIDER", "auto"))
    ap.add_argument("--voice", default=os.environ.get("TTS_VOICE", ""))
    ap.add_argument("--workers", type=int, default=int(os.environ.get("WORKERS", min(4, os.cpu_count() or 2))))
    ap.add_argument("--stills", default="", help="only write stills at these seconds (fast preview) and stop")
    a = ap.parse_args()

    out = Path(a.out).resolve(); work = out / "work"
    if work.exists(): shutil.rmtree(work)
    work.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    spec = spec_tools.normalize(json.loads(Path(a.spec).read_text()))
    print(f"spec ok: {len(spec['scenes'])} scenes, {spec['words']} words, theme {spec['theme']}")

    # 1. voice (re-fit once so the Short lands near the target length)
    texts = [s["say"] for s in spec["scenes"]]
    speed = float(os.environ.get("TTS_SPEED", 1.1))
    GAP, LEAD, TAIL = .34, .08, 1.1
    def timeline(lines):
        t = 0.0; res = []
        for i, (sc, ln) in enumerate(zip(spec["scenes"], lines)):
            gap = TAIL if i == len(lines) - 1 else (GAP + (.14 if sc["say"].rstrip().endswith("?") else 0))
            d = max(1.6, LEAD + ln["dur"] + gap); res.append((t, t + d)); t += d
        return res, t
    provider, lines = tts.synthesize(texts, a.tts, a.voice or spec["voice"], speed, str(work / "voice"))
    _, total = timeline(lines)
    target = spec["target_seconds"]
    if provider != "fake" and abs(total - target) / target > .07:
        new = max(.85, min(1.35, speed * total / target))
        if abs(new - speed) > .03:
            print(f"voice length {total:.1f}s vs target {target:.0f}s -> retrying at speed {new:.2f}")
            try:
                provider, lines = tts.synthesize(texts, provider, a.voice or spec["voice"], new, str(work / "voice"))
            except Exception as e:
                print("retry failed, keeping first take:", e)
    spans, total = timeline(lines)

    # 2. timeline + words
    scenes, words = [], []
    for i, (sc, ln, (s0, s1)) in enumerate(zip(spec["scenes"], lines, spans)):
        sc = dict(sc); sc["start"], sc["end"], sc["voice_at"] = round(s0, 3), round(s1, 3), LEAD; scenes.append(sc)
        for w, ws, we in ln["words"]:
            words.append({"w": w, "s": round(s0 + LEAD + ws, 3), "e": round(s0 + LEAD + we, 3), "scene": i})
    duration = round(total, 3)

    # 3. render visuals. Full 3D specs use Blender/Cycles; legacy specs keep
    # the fast Canvas renderer. Both paths share the same word timing/audio.
    use_blender = spec.get("render_engine") == "blender"
    if use_blender:
        if a.stills:
            raise SystemExit("--stills is currently supported by the Canvas renderer only; run a full Blender render for 3D previews.")
        import blender_renderer
        blender_spec_path = work / "normalized.spec.json"
        blender_spec_path.write_text(json.dumps({k: v for k, v in spec.items() if k != "words"}, ensure_ascii=False, indent=2), encoding="utf-8")
        silent = blender_renderer.render_blender(blender_spec_path, scenes, spans, work, duration)
        ass_path = work / "captions.ass"
        if spec["captions"]:
            blender_renderer.write_ass(words, scenes, ass_path)
    else:
        (work / "web").mkdir(parents=True, exist_ok=True)
        emo = emoji_assets.fetch(spec_tools.collect_emoji(spec), str(work / "web" / "emoji")) if os.environ.get("NO_EMOJI_FETCH") != "1" else []
        data = {"theme": spec["theme"], "scenes": scenes, "words": words, "duration": duration, "captions": spec["captions"], "emojiFiles": emo}
        for f in (ROOT / "engine" / "web").iterdir():
            if f.is_dir():
                if f.name == "fonts": shutil.copytree(f, work / "web" / "fonts")
            else: shutil.copy(f, work / "web" / f.name)
        (work / "web" / "data.js").write_text("const SPEC = " + json.dumps(data, ensure_ascii=False) + ";")
        render_js = ROOT / "engine" / "render.js"
        if a.stills:
            run(["node", render_js, work, "stills", a.stills]); print("stills in", work / "stills"); return

        # Render frames in parallel using Chromium, then concatenate.
        total_frames = int(round(duration * FPS)); W = max(1, a.workers); per = math.ceil(total_frames / W)
        procs = []; parts = []
        for w in range(W):
            f0, f1 = w * per, min(total_frames, (w + 1) * per)
            if f0 >= f1: continue
            part = work / f"part_{w:02d}.mp4"; parts.append(part)
            procs.append(subprocess.Popen(["node", str(render_js), str(work), "frames", str(f0), str(f1), str(part)]))
        codes = [p.wait() for p in procs]
        if any(codes): sys.exit(f"frame rendering failed (exit codes {codes})")
        (work / "list.txt").write_text("".join(f"file '{p}'\n" for p in parts))
        silent = work / "silent.mp4"
        run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", work / "list.txt", "-c", "copy", silent])

    # 4. audio + mux
    mix = work / "mix.wav"; audio.build(scenes, lines, duration, spec["mood"], str(mix))
    final = out / (Path(a.spec).stem + ".mp4")
    if use_blender:
        cmd = ["ffmpeg", "-v", "error", "-y", "-i", silent, "-i", mix, "-map", "0:v", "-map", "1:a"]
        if spec["captions"]:
            ass = str(ass_path.resolve()).replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
            fontdir = str((ROOT / "engine" / "web" / "fonts").resolve()).replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
            cmd += ["-vf", f"subtitles=filename='{ass}':fontsdir='{fontdir}'"]
        cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-maxrate", "12M", "-bufsize", "24M", "-pix_fmt", "yuv420p",
                "-af", "alimiter=limit=0.89:attack=2:release=60,loudnorm=I=-14:TP=-1.5:LRA=9", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                "-shortest", "-movflags", "+faststart", final]
        run(cmd)
    else:
        run(["ffmpeg", "-v", "error", "-y", "-i", silent, "-i", mix, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-maxrate", "9M", "-bufsize", "18M", "-pix_fmt", "yuv420p",
             "-af", "alimiter=limit=0.89:attack=2:release=60,loudnorm=I=-14:TP=-1.5:LRA=9", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
             "-shortest", "-movflags", "+faststart", final])

    # 6. QC + extras
    info = probe(final); v = next(s for s in info["streams"] if s["codec_type"] == "video"); au = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    dur = float(info["format"]["duration"]); num, den = v["r_frame_rate"].split("/")
    vd = subprocess.run(["ffmpeg", "-v", "info", "-i", str(final), "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
    mean = next((l.split("mean_volume:")[1].strip() for l in vd.splitlines() if "mean_volume" in l), "?")
    warns = []
    if not (38 <= dur <= 48) and spec["target_seconds"] == 43: warns.append(f"duration {dur:.1f}s is outside 38-48 s (write ~100-120 words of narration)")
    if (v["width"], v["height"]) != (1080, 1920): warns.append("not 1080x1920")
    if au is None: warns.append("no audio stream")
    qc = {"duration_s": round(dur, 2), "resolution": f"{v['width']}x{v['height']}", "fps": round(int(num) / int(den), 2), "video": v["codec_name"], "audio": au["codec_name"] if au else None,
          "mean_volume": mean, "voice": provider, "scenes": len(scenes), "words": spec["words"], "status": "PASS" if not warns else "PASS WITH WARNINGS", "warnings": warns}
    (out / "qc.json").write_text(json.dumps(qc, indent=2))
    n = 8; tw, th = 270, 480
    run(["ffmpeg", "-v", "error", "-y", "-i", final, "-vf", f"fps={n / dur:.5f},scale={tw}:{th},tile={n}x1", "-frames:v", "1", out / "sheet.jpg"])
    run(["ffmpeg", "-v", "error", "-y", "-ss", "1.2", "-i", final, "-frames:v", "1", "-q:v", "3", out / "thumb.jpg"])
    meta = f"{spec['title']}\n\n{spec['description']}\n\n{' '.join(spec['hashtags'])}\n"
    (out / "meta.txt").write_text(meta)
    print(json.dumps(qc, indent=2)); print("done:", final)


if __name__ == "__main__":
    main()

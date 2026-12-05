"""Orchestrate Blender scene clips, FFmpeg transitions and word-level subtitles."""
from __future__ import annotations
import json
import os
import shutil
import subprocess
from pathlib import Path

FPS = int(os.environ.get("BLENDER_FPS", "30"))
RES_X = int(os.environ.get("BLENDER_RES_X", "720"))
RES_Y = int(os.environ.get("BLENDER_RES_Y", "1280"))


def run(cmd, **kwargs):
    return subprocess.run([str(x) for x in cmd], check=True, **kwargs)

def _run_streaming(cmd, cwd: Path, env: dict):
    """Stream Blender output into Actions logs while retaining it for fallback detection."""
    proc = subprocess.Popen(
        [str(x) for x in cmd],
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    output = []
    assert proc.stdout is not None
    for line in proc.stdout:
        print(line, end="", flush=True)
        output.append(line)
    return proc.wait(), "".join(output)


def _run_blender_with_fallback(cmd, cwd: Path, env: dict, out_dir: Path):
    """Retry without OIDN if Blender was compiled without OpenImageDenoiser."""
    code, output = _run_streaming(cmd, cwd, env)
    if code == 0:
        return

    if "Build without OpenImageDenoiser" not in output:
        raise subprocess.CalledProcessError(code, cmd)

    print(
        "[3D] This Blender build has no OpenImageDenoiser. "
        "Retrying with Cycles denoising disabled and more samples.",
        flush=True,
    )
    for clip in out_dir.glob("scene_*.mp4"):
        try:
            clip.unlink()
        except OSError:
            pass

    fallback_env = env.copy()
    fallback_env["BLENDER_DENOISE"] = "0"
    current_samples = int(fallback_env.get("BLENDER_SAMPLES", "16"))
    fallback_samples = int(fallback_env.get("BLENDER_FALLBACK_SAMPLES", "32"))
    fallback_env["BLENDER_SAMPLES"] = str(max(current_samples, fallback_samples))
    retry_code, _ = _run_streaming(cmd, cwd, fallback_env)
    if retry_code != 0:
        raise subprocess.CalledProcessError(retry_code, cmd)



def _write_timeline(scenes, spans, path: Path):
    timeline = []
    for sc, (start, end) in zip(scenes, spans):
        timeline.append({"start": round(float(start), 4), "end": round(float(end), 4)})
    path.write_text(json.dumps(timeline, indent=2), encoding="utf-8")


def render_blender(spec_path: Path, scenes, spans, work_dir: Path, total_duration: float) -> Path:
    """Render a full 3D short to a silent MP4, keeping scene/audio timing aligned."""
    root = Path(__file__).resolve().parent.parent
    blender = os.environ.get("BLENDER_BIN") or shutil.which("blender")
    if not blender:
        raise RuntimeError("This spec requests Blender 3D rendering, but Blender is not installed. Install the updated GitHub Actions workflow or run with render_engine='canvas'.")

    out_dir = work_dir / "blender"
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    timeline_path = out_dir / "timeline.json"
    _write_timeline(scenes, spans, timeline_path)

    cmd = [
        blender, "--background", "--factory-startup", "--threads", os.environ.get("BLENDER_THREADS", "2"),
        "--python", root / "engine" / "blender" / "render_short.py", "--",
        Path(spec_path).resolve(), timeline_path, out_dir,
    ]
    env = os.environ.copy()
    env.setdefault("BLENDER_THREADS", "2")
    env.setdefault("BLENDER_FPS", str(FPS))
    env.setdefault("BLENDER_RES_X", "720")
    env.setdefault("BLENDER_RES_Y", "1280")
    env.setdefault("BLENDER_SAMPLES", "8")
    print("Starting Blender 3D renderer:", " ".join(map(str, cmd)))
    _run_blender_with_fallback(cmd, cwd=root, env=env, out_dir=out_dir)

    clips = [out_dir / f"scene_{i:02d}.mp4" for i in range(len(scenes))]
    missing = [str(p) for p in clips if not p.exists() or p.stat().st_size < 50_000]
    if missing:
        raise RuntimeError("Blender did not produce all scene clips: " + ", ".join(missing))

    silent = out_dir / "silent_3d.mp4"
    if len(clips) == 1:
        run(["ffmpeg", "-y", "-v", "error", "-i", clips[0], "-t", total_duration, "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", silent])
        return silent

    # Each shot is rendered for its own duration plus its outgoing blend window.
    # The first xfade starts exactly at the next scene's narration start; later
    # offsets are cumulative scene end times, preserving the voice timeline.
    inputs = []
    for clip in clips:
        inputs.extend(["-i", clip])
    graph = []
    for i in range(len(clips)):
        graph.append(f"[{i}:v]settb=AVTB,setpts=PTS-STARTPTS,fps={FPS},scale={RES_X}:{RES_Y}:flags=lanczos,setsar=1,format=yuv420p[v{i}]")
    prev = "v0"
    cumulative = 0.0
    for i in range(1, len(clips)):
        cumulative += max(1.6, float(spans[i - 1][1]) - float(spans[i - 1][0]))
        trans = str(scenes[i - 1].get("tr", "fade"))
        trans_name = {"whip": "slideleft", "zoom": "zoomin", "cut": "fade"}.get(trans, "fade")
        # FFmpeg's xfade uses output timeline offset. Clip i-1 includes the
        # transition handle, so this offset equals the next narration start.
        out_label = f"vx{i}"
        transition_seconds = max(.12, min(.24, float(scenes[i - 1].get("transition_seconds", .18))))
        graph.append(f"[{prev}][v{i}]xfade=transition={trans_name}:duration={transition_seconds:.4f}:offset={cumulative:.4f}[{out_label}]")
        prev = out_label
    graph.append(f"[{prev}]fps={FPS},scale=1080:1920:flags=lanczos,setsar=1,format=yuv420p[vout]")
    cmd = ["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(graph), "-map", "[vout]", "-an", "-t", total_duration,
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-maxrate", "12M", "-bufsize", "24M", "-pix_fmt", "yuv420p", "-movflags", "+faststart", silent]
    run(cmd)
    if not silent.exists() or silent.stat().st_size < 100_000:
        raise RuntimeError("FFmpeg could not assemble the Blender scene clips into a video.")
    return silent


def write_ass(words, scenes, out_path: Path):
    """Create bold 1-2 word captions timed to the synthesized voice."""
    chunks = []
    current = None
    for i, word in enumerate(words):
        previous = words[i - 1] if i else None
        text = str(word.get("w", "")).strip()
        if not text:
            continue
        boundary = (
            current is None
            or len(current["words"]) >= 2
            or len(current["text"] + " " + text) > 16
            or bool(previous and previous.get("scene") != word.get("scene"))
            or bool(previous and previous.get("w", "").rstrip().endswith((".", ",", "?", "!", ";", ":")))
        )
        if boundary:
            current = {"words": [word], "text": text, "start": float(word["s"]), "end": float(word["e"])}
            chunks.append(current)
        else:
            current["words"].append(word)
            current["text"] += " " + text
            current["end"] = float(word["e"])
    for i, chunk in enumerate(chunks):
        if i + 1 < len(chunks) and chunks[i + 1]["start"] - chunk["end"] < .5:
            chunk["end"] = chunks[i + 1]["start"]
        else:
            chunk["end"] += .20

    def ts(seconds):
        cs = max(0, int(round(float(seconds) * 100)))
        h, rem = divmod(cs, 360000)
        m, rem = divmod(rem, 6000)
        s, c = divmod(rem, 100)
        return f"{h}:{m:02d}:{s:02d}.{c:02d}"

    def escape(text):
        return text.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}").replace("\n", " ")

    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: 1080",
        "PlayResY: 1920",
        "ScaledBorderAndShadow: yes",
        "WrapStyle: 2",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Default,Poppins,70,&H00FFFFFF,&H0000FFFF,&H0010141F,&H78000000,-1,0,0,0,100,100,0,0,1,5,2,2,90,90,560,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for ch in chunks:
        if ch["end"] <= ch["start"]:
            continue
        lines.append(f"Dialogue: 0,{ts(ch['start'])},{ts(ch['end'])},Default,,0,0,0,,{escape(ch['text'].upper())}")
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_path

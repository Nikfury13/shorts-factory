# Shorts Factory

Type a topic, get a finished **1080x1920 MP4 (about 40-45 s)** with a voiceover, captions, music and sound effects.
It renders on GitHub's servers (GitHub Actions), so it costs no Claude usage. Full setup: **[GUIDE.md](GUIDE.md)**.

Three ways to start a render (all end with an MP4 under **Releases**):

| Way | What you do | Needs |
|---|---|---|
| Issue form | Issues > New issue > **New Short** > type a topic | `LLM_API_KEY` secret (free Gemini key) |
| Claude | Tell Claude `/shorts <topic>`: it writes a small JSON and commits it to `requests/` | the `shorts` skill + GitHub connector |
| Manual | Actions > **Render Short** > Run workflow (topic, or paste a spec, or leave empty for the demo) | nothing for the demo |

## How it works
```
topic ──(Gemini free tier, or Claude)──> spec.json ──> scripts/make_short.py
   voice (Kokoro, runs on the runner) -> scene timing -> frames (Chromium canvas engine, engine/web/*) -> ffmpeg -> MP4 + QC
```
- `docs/SPEC.md` is the spec format (also embedded in the Claude skill and in the LLM prompt).
- Scene types: hero, stage (stick figures + emoji props), number, versus, chart, list, flow, timeline, title. Five colour themes.
- Local test (needs Node, ffmpeg, Python): `pip install -r requirements.txt && npm i && python scripts/make_short.py examples/demo.json --out out/demo`

## Credits
The stick-figure rig and drawing helpers (`engine/web/lib.js`, `engine/web/chars.js`) come from
[claude-animation-skills](https://github.com/artemnovitckii/claude-animation-skills) by Artem Novitckii (MIT). Poppins font: SIL OFL.
Voice: [Kokoro](https://github.com/thewh1teagle/kokoro-onnx). Emoji art: Noto Color Emoji or Twemoji (CC-BY 4.0, fetched at render time when reachable).

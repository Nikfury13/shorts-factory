# Shorts Factory

Type a topic, get a finished **1080x1920 MP4 (about 40-45 s)** with voiceover, captions, music and sound effects. Rendering runs on GitHub Actions. Full setup: **[GUIDE.md](GUIDE.md)**.

## Start a render
- Issue form: Issues > New issue > New Short (requires `LLM_API_KEY` for topic-to-script generation).
- Claude: ask the Shorts skill to write a JSON spec and commit it to `requests/`.
- Manual: Actions > Render Short > Run workflow (topic, pasted spec, or demo).

## Rendering pipeline
```
topic -> spec.json -> scripts/spec_tools.py -> scripts/make_short.py
voice (Kokoro) -> scene timeline -> Chromium Canvas renderer -> ffmpeg -> MP4 + QC
```
The factory retains the original explainer scene types and adds `minecraft`, a separate cinematic voxel scene renderer. See [docs/SPEC.md](docs/SPEC.md) for the complete format and multi-world movie guidance.

**Minecraft renderer limitation:** the new path is a procedural 2.5D/isometric Canvas renderer. It is not the Minecraft game engine or a full 3D renderer. It builds stylized block scenes from custom blocks, box structures, actors, props, per-scene environments, lighting and atmospheric effects.

## Local test
```bash
pip install -r requirements.txt
npm install
python scripts/make_short.py examples/demo.json --out out/demo
```

## Credits
The existing stick-figure rig and drawing helpers in `engine/web/lib.js` and `engine/web/chars.js` are from [claude-animation-skills](https://github.com/artemnovitckii/claude-animation-skills) (MIT). Poppins font: SIL OFL. Voice: [Kokoro](https://github.com/thewh1teagle/kokoro-onnx).

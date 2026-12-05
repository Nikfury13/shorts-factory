# Shorts Factory

A GitHub Actions-powered vertical Shorts renderer. Give it a topic or a JSON spec; it produces an MP4 with narration, word-timed captions, music, sound effects, metadata and a visual quality report.

## Two visual engines

- **Blender/Cycles 3D (recommended):** procedural 3D models, studio/lab/space/nature environments, physically lit materials, camera moves, particles, motion and FFmpeg transitions. Use `render_engine: "blender"` and `type: "cinematic3d"` for every scene.
- **Canvas 2D (legacy):** emoji-led explainers, stick figures, charts, cards and kinetic titles. Existing specs remain supported; set `render_engine: "canvas"` or leave `auto` with legacy scene types.

With `render_engine: "auto"`, the validator chooses Blender only when every scene is `cinematic3d`; it chooses Canvas otherwise. A video cannot mix the two scene engines in one spec.

## Quick start

1. Enable Actions and grant the repository workflow read/write access so it can publish Releases.
2. Add the optional `LLM_API_KEY` secret if you want GitHub itself to generate a script from a topic.
3. Run **Actions → Render Short → Run workflow** to render `examples/demo.json`, or create a `requests/*.json` file and push it.
4. Download the MP4 from the generated GitHub Release or the workflow artifact.

Claude can create and commit a ready-made JSON file through a write-enabled GitHub connector using the companion `shorts` skill. Without that connector, it can return the JSON for submission through the **New Short** issue form.

See [`docs/SPEC.md`](docs/SPEC.md) for the complete JSON format and [`GUIDE.md`](GUIDE.md) for setup details.

## Render pipeline

`Blender/Cycles → FFmpeg scene transitions → Kokoro/Edge voice + sound design → word-level ASS captions → H.264 MP4 → QC + thumbnail + contact sheet`

The Blender workflow renders at 900×1600 and 30 fps with 16 Cycles samples (adaptive sampling and denoising), then upscales the finished video to 1080×1920. This keeps GitHub-hosted CPU rendering practical while preserving vertical delivery resolution. It does not depend on a GPU or third-party 3D asset downloads.


### Composed 3D shots

A `cinematic3d` scene may include an optional `elements` array with up to four secondary models, each positioned relative to the main subject. This supports simple compositions (for example, a planet and moon or a bottle beside a measuring cylinder) while retaining a fully procedural, no-download render path.


## Existing Minecraft-style stories

The repository retains its procedural voxel-style `minecraft` Canvas scene type and `engine/web/minecraft.js` plugin. `render_engine: "auto"` routes these legacy scenes to Canvas; do not mix them with `cinematic3d` scenes in one Short. The upgraded renderer keeps the plugin loaded and exposes the shared scene registry on `window`.

# Shorts Factory setup and operating guide

## What it does

A topic or JSON specification is turned into a vertical Short with voiceover, timed captions, music, sound effects, an MP4, thumbnail, contact sheet, metadata and a QC report. GitHub Actions performs the render; Claude only creates the script/specification and submits it to the repository.

The default production path is **Blender/Cycles 3D**. The original Canvas renderer remains available for emoji explainers, stick figures, charts and simple infographics.

## One-time GitHub setup

1. Open the `Nikfury13/shorts-factory` repository and enable GitHub Actions if GitHub prompts you.
2. Go to **Settings → Actions → General → Workflow permissions** and select **Read and write permissions**. Save.
3. Optional, for topic-only requests made directly through GitHub: create a free LLM API key and save it as repository secret `LLM_API_KEY`. The default endpoint/model can be changed using repository variables `LLM_BASE_URL` and `LLM_MODEL`.
4. Run **Actions → Render Short → Run workflow** with the inputs empty. It renders the 3D demo in `examples/demo.json`.
5. Open the run, inspect the render log and QC summary, then download the MP4 from **Releases** or the workflow artifact.

The workflow installs Blender, FFmpeg, fonts and Python/Node dependencies on the GitHub runner. It uses CPU rendering and does not require a GPU.

## Using Claude

1. Install the companion `shorts-skill.zip` in Claude as a skill.
2. Connect Claude to GitHub and authorize write access to `Nikfury13/shorts-factory` (prefer repository-scoped access).
3. Ask for `/shorts <topic>`.
4. When the connector confirms the commit, GitHub Actions starts from the new `requests/*.json` file. The completed MP4 is published as a Release and uploaded as a workflow artifact.

If the connector is read-only or unavailable, Claude returns the JSON spec. Submit it through **Issues → New Short → Paste a ready-made spec** or commit it manually to `requests/`.

Never paste a personal access token into chat. Use GitHub's OAuth connector instead.

## Choosing a render engine

### Blender/Cycles 3D

Use this for cinematic, object-led visuals like product demonstrations, scientific cutaways, macro/micro scenes, nature and environment shots, machinery, technology, and illustrative reconstructions.

- Set `render_engine` to `blender`.
- Every scene must use `type: "cinematic3d"`.
- The current procedural model library includes bottles, beakers, test tubes, molecules, atoms, DNA, planets, sun, black holes, cells, hearts, brains, skulls, magnets, light bulbs, volcanoes, satellites, wind turbines, gears, rockets, cars, houses, trees, hourglasses, mountains, microscopes, phones, books, microchips, generic people, several animals, aircraft, ships and trains.
- The environment library includes studio, space, lab, forest, ocean, city, industrial, desert and micro-scale looks. Scenes can also include up to four positioned secondary models through the `elements` field.
- Use camera movement and model state to make each shot change visually. Do not use the same model and same camera move in every scene.

The procedural assets are illustrative models, not photorealistic scans or exact reconstructions. A specific real person, branded product, rare animal or historically exact artefact may need a custom licensed 3D asset that is not included in this repository. Do not imply a generic model is an exact copy.

### Canvas 2D

Use this for simple graphic explainers, charts, lists, diagrams, emoji-led clips and stick-figure stories. Use `render_engine: "canvas"` and existing scene types (`hero`, `stage`, `number`, `versus`, `chart`, `list`, `flow`, `timeline`, `title`, `cinematic`).

Do not mix Canvas and Blender scene types inside one Short. Select one engine per video.

## Spec quality guidelines

- Aim for 8–10 scenes and 100–125 narration words for a 40–48 second Short.
- The first scene must create curiosity immediately; no introductions.
- Give each middle scene one new idea and change subject, scale, camera, environment or visual state.
- End with a concrete payoff that answers the opening question.
- Use only facts you can support. Verify current facts and statistics; qualify uncertainty and avoid fabricated numbers.
- Headlines are short visual labels, not a duplicate of the voiceover.
- Use metric callouts only for values backed by reliable sources.

Full schema: [`docs/SPEC.md`](docs/SPEC.md). Example 3D project: [`examples/3d-unbreakable-bottle.json`](examples/3d-unbreakable-bottle.json).

## Render settings

The defaults are chosen for GitHub-hosted CPU rendering:

| Variable | Default | Purpose |
|---|---:|---|
| `BLENDER_THREADS` | `2` | Blender CPU threads |
| `BLENDER_FPS` | `30` | Scene and delivery frame rate |
| `BLENDER_RES_X` | `900` | Blender render width before upscale |
| `BLENDER_RES_Y` | `1600` | Blender render height before upscale |
| `BLENDER_SAMPLES` | `16` | Cycles samples per frame; increase for cleaner renders at higher cost |
| `WORKERS` | `4` | Parallel Chromium workers for Canvas jobs |
| `TTS_PROVIDER` | `auto` | Voice provider (`auto`, `kokoro`, `edge`, `espeak`, `fake`) |
| `TTS_VOICE` | `am_michael` | Configured voice, unless overridden in the spec |

You may set these in the workflow or repository Actions variables. Higher Blender resolution and sample counts increase render time considerably. The 900×1600 render is upscaled to the final 1080×1920 output.

## Output and troubleshooting

Each successful job creates:

- `*.mp4` — final vertical video with audio and captions
- `thumb.jpg` — thumbnail
- `sheet.jpg` — 8-frame contact sheet for visual review
- `meta.txt` — title, description and hashtags
- `qc.json` — duration, resolution, frame rate, codec, voice provider and warnings

| Problem | What to check |
|---|---|
| `Blender is not installed` | Use the updated workflow file; it installs Blender from the Ubuntu package repository. |
| Blender render fails | Open the Actions log and inspect the `[3D]` output. Check object names and the scene specification. |
| `requires every scene to use type='cinematic3d'` | A Blender spec contains a legacy scene. Make all scenes 3D or change the entire video to `render_engine: "canvas"`. |
| No voice or fallback voice | Check `TTS_PROVIDER`, `TTS_VOICE`, model download logs, and available network access. |
| Caption font differs | The workflow downloads Poppins; DejaVu Sans is the system fallback. |
| Render exceeds the job timeout | Reduce `BLENDER_RES_X`, `BLENDER_RES_Y` or `BLENDER_SAMPLES`; avoid excessive particles and complex scenes. |
| Actions cannot publish a Release | Check repository workflow permissions and `contents: write`. |

## Costs and reliability

This project uses the repository's GitHub Actions allowance. Blender CPU rendering is heavier than the old Canvas-only renderer, so a 3D Short can use more Actions minutes. The exact runtime depends on scene complexity, runner load and render settings; no fixed render-time guarantee is made. Review the usage shown in the Actions run and your GitHub billing page.


### Composed 3D shots

A `cinematic3d` scene may include an optional `elements` array with up to four secondary models, each positioned relative to the main subject. This supports simple compositions (for example, a planet and moon or a bottle beside a measuring cylinder) while retaining a fully procedural, no-download render path.


## Existing Minecraft-style stories

The existing voxel-style `minecraft` scene type remains available through `engine/web/minecraft.js`. It is a procedural Canvas/isometric renderer. The upgraded page keeps that plugin loaded, and the shared scene registry is exposed for registration. These legacy scenes stay on the Canvas engine; use `cinematic3d` for Blender/Cycles scenes, and never mix both renderer types in one Short.

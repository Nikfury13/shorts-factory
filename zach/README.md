# 3D "what if" Shorts, rendered on GitHub Actions

The `/zach-d-films` skill writes the script and a `spec.json`; this folder renders it into a 1080x1920 MP4 on GitHub's
servers, so nothing has to be installed on your computer and no Blender is needed (it is three.js, drawn in headless
Chromium with software WebGL).

## Making a Short

1. Claude commits `zach/jobs/<name>/spec.json` (or you add one by hand).
2. Record the narration in ElevenLabs and upload the audio into the same folder: open
   `zach/jobs/<name>` on github.com, then **Add file > Upload files**, drop `vo.mp3` (or `.wav`/`.m4a`), commit.
   Claude cannot upload audio itself; this one drag-and-drop is the only manual step.
3. The upload starts **Actions > Render 3D Short (Zach style)**. About 5 minutes in, a `stills-<name>` artifact appears
   (one picture per shot, to check the look). The finished MP4 is published under **Releases** (and as an artifact) when
   the run ends. The video step is the slow one: software WebGL, roughly 1 to 3 hours for a 36 s Short.
4. Not happy with a shot? Edit `spec.json` and re-run: **Actions > Render 3D Short > Run workflow**, job = `<name>`.

## spec.json

Same format as the skill (`engine/spec.example.json` is a worked example). Notes:

- `"use_transcript": true` takes each shot's wording from what the narrator actually said (one sentence per shot, in
  order), so the `say` lines can be rough. Leave it out to align to the exact `say` text instead.
- Hero kinds: `bottle`, `ball`, `block`, `plane` (paper dart; states `glow`, `burn`, `pitch`, `roll`, `yaw`, `shake`; option `size`).
- `"ground": false` on a hero shot removes the floor shadow for a flying hero. `"bench": false` floats it.
- `zoomout` references accept `"atmo": "#5cc8ff", "atmoThickness": 0.016` for a thin glowing atmosphere shell.

## What runs where

| Piece | Where |
|---|---|
| `engine/` | the three.js scene, `plan.py` (shot timing), `render.mjs` (frame renderer) |
| `kit/` | npm packages (`package.json`), `words.py` (Parakeet word timings) |
| `scripts/render_job.sh` | the four stages: prep, stills, video, finish |
| `../.github/workflows/zach-render.yml` | installs everything on the runner and runs the stages |

To add a package, put it in `kit/package.json`. To change the render speed, use the `fps` input (24 is about 20% faster).

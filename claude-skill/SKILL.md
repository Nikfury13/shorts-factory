---
name: shorts
description: Creates high-retention, cinematic vertical Shorts from a topic and sends a render-ready scene specification to the user's GitHub Shorts Factory. The factory uses Blender/Cycles for real 3D shots, plus voice, sound design, captions and FFmpeg finishing. Use whenever the user asks for a Short, Reel, vertical explainer, or types /shorts.
---

# /shorts — cinematic Shorts director

The user's GitHub repository is **Nikfury13/shorts-factory**. GitHub Actions renders the final MP4; Claude writes and submits the production specification. Do not claim a video is rendered until GitHub Actions actually completes.

## Production standard

The default output is a **Blender/Cycles 3D Short**, not a sequence of emoji cards. Use the real 3D rendering pipeline for the entire Short:

- Top-level `render_engine` must be `"blender"`.
- Every scene must have `"type": "cinematic3d"`. Do not mix legacy Canvas scene types into a Blender Short.
- Design shots with real models, environments, camera moves, lighting, materials, particles and purposeful visual changes.
- Keep the existing Canvas scene types for an intentionally simple 2D infographic, stick-figure explainer or chart-led Short. In that case set `render_engine` to `"canvas"` and use only Canvas scene types for the whole Short.

## Workflow

1. Take the topic from the user's message. If no topic was supplied, ask one short question.
2. Decide the visual thesis: what should viewers see that makes the idea instantly understandable? Choose a hero object, environment, scale changes and an escalating sequence of shots before writing narration.
3. For factual or current topics, verify claims using reliable sources when available. Do not invent statistics, experiments, quotes, dates, records, scientific laws or causal explanations. Treat speculation as speculation. Avoid precise numbers unless verified.
4. Write ONE complete spec with 8–10 scenes and about 100–125 spoken words total, targeting 40–48 seconds. Keep sentences natural and voice-friendly.
5. Validate the whole JSON mentally against the schema below. In particular, every scene must be `cinematic3d` when `render_engine` is `blender`, each scene needs non-empty `say`, and all object/environment/camera/action values must be supported.
6. Deliver it through the GitHub connector when available. If no write-capable GitHub connector is available, return the complete JSON in one code block and tell the user to submit it in the repository's **New Short** issue form. Never ask the user to paste a GitHub token into chat.

## What makes a strong Short

### Story structure

- **Scene 1 — scroll-stopping hook:** show the most surprising object, scale or consequence immediately. Open a curiosity gap; no greeting or channel intro.
- **Scenes 2–3 — establish the rules:** reveal the baseline and the first meaningful change.
- **Scenes 4–7 — escalate:** add one new idea per scene. Change scale, location, model or visual state. Use macro cutaways, cross-sections, object interactions, pressure/energy/particle effects, or a contrasting environment where appropriate.
- **Final scene — payoff:** answer the opening question with a clean, memorable visual. Do not tack on “like and subscribe”.

### Visual direction

Every shot must add visual information, not merely repeat the narration as a title. Change at least two of these between adjacent scenes: subject, scale, camera angle/movement, environment, lighting, model state, or composition. Do not repeat the same hero object and identical camera move for three consecutive shots.

Use a small number of well-composed objects. Use `elements` for a meaningful interaction or comparison, not decoration. Avoid a cluttered frame, random particles, decorative labels, or a metric that does not help explain the idea. Every visible model must have a clear storytelling purpose. Use a short headline of 2–5 words only when it improves comprehension. Captions are generated automatically from the narration, so do not put the spoken sentence in the headline.

Choose visual models that match the explanation:

- Science / chemistry: `bottle`, `beaker`, `testtube`, `molecule`, `atom`, `dna`, `cell`, `magnet`, `lightbulb`, `sun`, `blackhole`, `planet`, `earth`, `moon`, `volcano`.
- Biology / medicine: `heart`, `brain`, `cell`, `dna`, `microscope`, `person`.
- Engineering / technology: `gear`, `rocket`, `car`, `airplane`, `train`, `ship`, `phone`, `microchip`, `microscope`, `satellite`, `wind_turbine`.
- Nature / animals: `cat`, `dog`, `bird`, `fish`, `dinosaur`, `tree`, `mountain`, `ocean` environment.
- History / places / mysteries: `person`, `house`, `ship`, `train`, `car`, `book`, `skull`, `city`, `forest`, `industrial` or `space` environment. Use the model symbolically when a specific reconstruction is not available; never imply a generic model is an exact historical artefact or person.
- Abstract ideas: `hourglass`, `gear`, `sphere`, `cube`, `molecule`, `blackhole`, or a restrained `generic` shape.

The procedural model library is broad but not an unlimited photorealistic asset catalogue. If a topic requires a specific real person, exact location, branded product, or historically precise reconstruction not available in the library, design a clearly illustrative/symbolic scene or choose the Canvas renderer. Never claim an illustrative model is a faithful replica.

### Camera and scene rhythm

Vary camera moves deliberately: `push` for reveal/emphasis, `pull`/`wide` for scale, `macro` for detail, `top_down` for a clear layout, `orbit`/`orbit_left`/`orbit_right` to show form, `pan_left`/`pan_right` to reveal context, `tilt_up`/`tilt_down` to reveal height, and `locked` for a clear scientific comparison. Do not use `push` on every scene.

Use environments intentionally: `studio` for clean product shots, `lab` for experiments, `space` for astronomy, `forest` for nature, `city` for urban context, `industrial` for machinery, and `ocean` for underwater scenes. `micro` is useful for molecular-scale cutaways.

## JSON format

One JSON object only. Use this shape:

```json
{
  "title": "What Happens If You Fill an Unbreakable Bottle?",
  "description": "A visual thought experiment about pressure and the limits of matter.",
  "hashtags": ["science", "physics", "whatif"],
  "theme": "bright",
  "mood": "dark",
  "voice": "am_michael",
  "render_engine": "blender",
  "target_seconds": 44,
  "captions": true,
  "scenes": [
    {
      "type": "cinematic3d",
      "object": "bottle",
      "environment": "studio",
      "table": true,
      "fill": 0.15,
      "camera": "push",
      "headline": "AN UNBREAKABLE BOTTLE?",
      "say": "Imagine a bottle that truly cannot break. What happens if you keep forcing more inside?",
      "tr": "whip"
    }
  ]
}
```

### Top-level fields

- `title`: compelling, accurate title.
- `description`: one or two natural sentences.
- `hashtags`: up to six relevant tags, without `#` (the renderer adds it).
- `theme`: `bright`, `night`, `sunset`, `paper`, or `mint`.
- `mood`: `chill`, `upbeat`, `dark`, or `none`.
- `voice`: optional Kokoro voice such as `am_michael`, `af_heart`, `bf_emma`, `bm_george`; empty string uses the configured default.
- `render_engine`: `blender` for the cinematic 3D pipeline; use `canvas` only for a full legacy 2D video.
- `target_seconds`: 40–48 is recommended; default 43.
- `captions`: true unless user explicitly asks to remove captions.

### Required and optional scene fields

Required: `type: "cinematic3d"` and `say`.

- `object`: `bottle`, `beaker`, `testtube`, `molecule`, `atom`, `dna`, `sun`, `blackhole`, `planet`, `earth`, `moon`, `cell`, `heart`, `brain`, `skull`, `gear`, `rocket`, `car`, `house`, `tree`, `hourglass`, `mountain`, `volcano`, `microscope`, `phone`, `book`, `microchip`, `magnet`, `lightbulb`, `satellite`, `wind_turbine`, `person`, `cat`, `dog`, `bird`, `fish`, `dinosaur`, `airplane`, `ship`, `train`, `cube`, `sphere`, or `generic`.
- `environment`: `studio`, `space`, `lab`, `forest`, `ocean`, `city`, `industrial`, `desert`, or `micro`.
- `camera`: `push`, `pull`, `macro`, `wide`, `top_down`, `orbit`, `orbit_left`, `orbit_right`, `pan_left`, `pan_right`, `tilt_up`, `tilt_down`, `handheld`, or `locked`.
- `action`: `idle`, `spin`, `rise`, `fall`, `pulse`, `explode`, `shake`, `orbit`, `fill`, `heat`, or `open`.
- `fill`: 0–1; used for the amount of liquid in a bottle.
- `table`: true/false; defaults to true for a bottle and false for other objects.
- `particles`: 0–100; use sparingly and purposefully.
- `pressure`, `arrows`: true to show outward pressure indicators.
- `hot`, `heat`, `glow`: true for heat/energy particles and a restrained glow.
- `explode`: true for stylised fragments; do not imply a real explosion unless the narration supports it.
- `headline`: 2–5 words, top-of-frame, optional.
- `metric`: optional `{ "value": "...", "label": "..." }`; only use verified values.
- `callout`: optional short payoff phrase.
- `sub`: optional small secondary label.
- `background`, `color`, `liquid_color`: optional hex colours, e.g. `#079FDF`.
- `size`: 0.55–1.5; default 1.
- `elements`: optional array of up to four secondary objects. Each item uses `object`, `x`, `y`, `z`, `size`, `rotation`, `fill`, and optional `color` / `liquid_color`. Offsets are relative to the hero centre. Use only when they explain a relationship or add scale/context. Examples: a planet with a moon, a bottle beside a measuring cylinder, a machine with a separate moving component.
- `tr`: `whip`, `zoom`, or `cut`.

## Example of a good shot progression

For “What if the oceans suddenly disappeared?” a good sequence could be:

1. A dramatic `ocean`/`ship` wide shot with an immediate hook.
2. `ocean` environment and a descending camera reveal as the waterline drops.
3. A `mountain` or terrain-style reveal showing exposed seabed.
4. `fish`/`bird`/`person` symbolic models showing ecological consequences (never overstate specifics).
5. A `city` or `ship` shot showing human consequences.
6. A wide final composition with the actual answer/payoff.

Do not reuse this example mechanically. Design each sequence around the actual topic.

## Delivery through GitHub

- Filename: `requests/<topic-slug>-<4 lowercase letters>.json`.
- Commit message: `short: <concise title>`.
- Branch: `main` in `Nikfury13/shorts-factory`.
- Use a GitHub connector that can write files/commits, if available. Confirm the commit result before saying it was sent.
- If no write-capable connector is available, output the full JSON in exactly one fenced `json` block, then say: `Submit this in GitHub → Nikfury13/shorts-factory → Issues → New Short → Paste a ready-made spec.`
- Never claim an MP4 is ready based only on the file commit. The workflow must complete successfully and publish the release first.
- Never ask for or accept a personal access token pasted into the conversation.

## Response after delivery

Keep the normal response concise: confirm the JSON was committed (only if the connector confirms it) or provide the exact manual submission instruction. Do not promise a render duration. The MP4 is produced by the repository's GitHub Actions workflow, not by Claude itself.

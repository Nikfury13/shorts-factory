# Short spec (JSON)

One JSON object. The renderer turns it into a 1080x1920 MP4 of about 43 seconds with voice, captions, music and sound effects.
**Target: 8 to 10 scenes, 105 to 125 words of narration in total.** Every scene has `say` (what the voice says during that scene)
and a `type` (what is drawn). Scene length = length of its narration, so there are no timings to write.

## Top level
```json
{
  "title": "Why do cats always land on their feet?",
  "description": "One or two sentences for the video description.",
  "hashtags": ["cats", "science", "animals"],
  "theme": "bright",
  "mood": "upbeat",
  "voice": "",
  "scenes": [ ... ]
}
```
- `theme`: `bright` (sky blue, default), `night` (dark purple), `sunset`, `paper` (cream, dark text), `mint` (dark green).
- `mood` (music): `chill`, `upbeat`, `dark`, `none`.
- `voice` (optional): Kokoro voice like `am_michael` (default), `af_heart`, `bf_emma`, `bm_george`, or an edge-tts voice like `en-US-AndrewNeural`.
- `target_seconds` (optional, default 43): the voice speed is adjusted to land near this.

## Every scene
- `say` (required): the narration for this scene, one to three short sentences. Plain spoken English. No emoji, no stage directions.
- `type`: one of `hero stage number versus chart list flow timeline title`.
- `tr` (optional): transition out: `whip`, `zoom`, `cut`.
- `scenery` (optional): `clouds`, `hills`, `city`, `stars`, `none`.

## Scene types
**hero**: one huge emoji with a label. `{"type":"hero","emoji":"🐱","label":"max 4 words","sub":"optional","orbit":["💥","🌀"],"enter":"pop|fall|zoom"}`

**stage**: stick people and emoji props on a stage. Up to 3 actors and 5 props.
`{"type":"stage","scenery":"hills","label":"optional headline",
  "actors":[{"color":"red|blue|yellow|green|navy|purple","emotion":"happy|excited|shocked|sad|smug|scared|confused|angry|dizzy|cool|neutral|laugh|sleepy",
             "action":"idle|walk|run|wave|cheer|jump|shock|point|shrug|think|fall|dance","x":0.5,"bubble":"short text or one emoji","hat":"none|bandana|sailor|captain"}],
  "props":[{"emoji":"🏢","x":0.8,"y":0.5,"size":260,"anim":"pop|fall|rise|bounce|float|spin|shake|slide|grow|pulse","layer":"back"}]}`
`x` and `y` run 0 to 1 across the stage. Use `layer:"back"` for scenery props that sit behind the actors.

**number**: a count-up. `{"type":"number","value":2400,"from":0,"decimals":0,"prefix":"","suffix":" km","label":"what it measures","emoji":"🌍"}`.
With `"suffix":"%"` a progress ring is drawn.

**versus**: two cards. `{"type":"versus","title":"optional","left":{"emoji":"🐱","label":"cat","value":"fast","sub":"optional"},"right":{...},"winner":"left|right"}`

**chart**: `{"type":"chart","kind":"bar|line","title":"...","labels":["2019","2020"],"values":[10,25],"unit":"%","prefix":"","emoji":"📈","highlight":1}` (up to 8 values; use only real numbers you are sure of).

**list**: up to 4 cards. `{"type":"list","title":"optional","items":[{"emoji":"1️⃣","text":"max ~9 words"}]}`
**flow**: same items, joined by arrows (cause then effect). **timeline**: items use `"when":"1969"` instead of a number badge.

**title**: big kinetic text, good for the hook and the payoff. `{"type":"title","text":"Cats don't have luck. They have *physics*.","emoji":"🐾","sub":"optional"}`. Words wrapped in `*asterisks*` are highlighted.

## Writing rules for a good Short
1. Scene 1 is the hook: a striking image (`hero` or `stage`) and a line that makes the viewer need the answer. No greetings, no "welcome".
2. Scenes 2 to 8 each add ONE new fact or step. Alternate scene types so no two in a row look the same.
3. Last scene pays off the hook (`title` works well). No "like and subscribe".
4. Spoken style: short sentences, concrete words, numbers written the way you would say them ("about three tenths of a second").
5. Only facts you are sure of. Do not invent statistics. Hedge theories ("scientists think").
6. Emoji must be real single emoji. Pick ones that clearly show the thing (🐱 not ✨ for a cat).


## Cinematic object-led scene (NEW — preferred for premium explainers)
Use `cinematic` when the story needs a clear physical subject, macro detail, a scientific process, pressure, motion, scale, or a dramatic reveal. It creates a layered studio composition with shaded objects, glass/liquid, perspective tabletop, particles, arrows, camera movement, metric callouts and lens lighting. It is not restricted to science topics.
```json
{"type":"cinematic","object":"bottle","background":"#079fdf","camera":"push","x":540,"y":750,"size":1,"fill":0.6,"table":true,"particles":30,"particleSpeed":45,"particleColor":"rgba(255,255,255,.75)","arrows":true,"headline":"THE PRESSURE BUILDS","callout":"The walls are under stress","metric":{"value":"× 300","label":"AIR PRESSURE"},"flare":true}
```
- `object`: `bottle`, `molecule`, `sun`, `blackhole`, `sphere`, `cube`.
- `camera`: `push`, `pull`, `drift`, `locked`.
- `fill`: bottle liquid fraction from 0 to 1; `hot:true` makes the contents glow and bubble.
- `table`: default true; `tableY` moves the tabletop.
- `particles`: 0–100; `particleSpeed`, `particleColor` tune movement and color.
- `arrows`: pressure / force arrows around the subject.
- `metric`: compact value + label card. `headline`, `callout`, `flare` are optional.
- Reuse the same object across adjacent scenes while changing fill, heat, camera, particle density, metrics and framing to create continuity. Change object/scale only when the narration changes the visual idea.
- Keep the key subject central and captions clear; do not put essential text at the bottom caption line.

---

# Cinematic 3D mode (recommended for polished, object-led Shorts)

Set `render_engine` to `"blender"` and make **every scene** use `type: "cinematic3d"`. The workflow renders real 3D geometry with Blender/Cycles on GitHub Actions, then adds the voice, music, sound effects and word-timed captions. `render_engine: "auto"` automatically selects Blender only when all scenes are `cinematic3d`; legacy scene types continue to use the Canvas engine.

```json
{
  "title": "What Happens If You Fill an Unbreakable Bottle?",
  "description": "A visual thought experiment about pressure and the limits of matter.",
  "hashtags": ["science", "physics", "whatif"],
  "theme": "bright",
  "mood": "dark",
  "render_engine": "blender",
  "target_seconds": 44,
  "scenes": [
    {
      "type": "cinematic3d",
      "object": "bottle",
      "environment": "studio",
      "table": true,
      "fill": 0.12,
      "camera": "push",
      "headline": "AN UNBREAKABLE BOTTLE?",
      "say": "Imagine a bottle that truly cannot break. What happens if you keep forcing more inside?",
      "tr": "whip"
    },
    {
      "type": "cinematic3d",
      "object": "bottle",
      "environment": "studio",
      "table": true,
      "fill": 0.48,
      "action": "fill",
      "camera": "orbit_left",
      "headline": "THE LEVEL KEEPS RISING",
      "say": "At first, the liquid level rises. But every extra drop leaves less empty space inside.",
      "tr": "zoom"
    },
    {
      "type": "cinematic3d",
      "object": "bottle",
      "environment": "studio",
      "table": true,
      "fill": 0.82,
      "pressure": true,
      "particles": 28,
      "metric": {"value": "RISING", "label": "INTERNAL PRESSURE"},
      "headline": "THE WALLS FEEL IT",
      "say": "If you force in more material, pressure can rise and push against every part of the container.",
      "tr": "whip"
    },
    {
      "type": "cinematic3d",
      "object": "molecule",
      "environment": "micro",
      "table": false,
      "camera": "pull",
      "particles": 18,
      "headline": "ZOOM IN TO THE PARTICLES",
      "say": "Zoom in to the molecular scale. The particles are packed closer together, with less room to move.",
      "tr": "cut"
    }
  ]
}
```

## 3D scene fields

Every 3D scene requires `say` and `type`. The rest are optional:

- `object`: `bottle`, `beaker`, `testtube`, `molecule`, `atom`, `dna`, `sun`, `blackhole`, `planet`, `earth`, `moon`, `cell`, `heart`, `brain`, `skull`, `gear`, `rocket`, `car`, `house`, `tree`, `hourglass`, `mountain`, `volcano`, `microscope`, `phone`, `book`, `microchip`, `magnet`, `lightbulb`, `satellite`, `wind_turbine`, `person`, `cat`, `dog`, `bird`, `fish`, `dinosaur`, `airplane`, `ship`, `train`, `cube`, `sphere`, or `generic`.
- `environment`: `studio`, `space`, `lab`, `forest`, `ocean`, `city`, `industrial`, `desert`, or `micro`.
- `camera`: `push`, `pull`, `macro`, `wide`, `top_down`, `orbit`, `orbit_left`, `orbit_right`, `pan_left`, `pan_right`, `tilt_up`, `tilt_down`, `handheld`, or `locked`.
- `action`: `idle`, `spin`, `rise`, `fall`, `pulse`, `explode`, `shake`, `orbit`, `fill`, `heat`, or `open`. Use `fill` for the bottle's liquid-level animation; use `open` to lift its cap; use `explode` for stylised fragments, not as a claim about real physics.
- `fill`: 0 to 1; bottle liquid fill fraction.
- `table`: true/false; defaults to true for bottles.
- `particles`: 0 to 100; use sparingly and only when they explain the scene.
- `pressure`, `arrows`, `hot`, `heat`, `glow`, `explode`: optional visual cues. `pressure`/`arrows` add outward force arrows; `hot`/`heat` add warm energy particles and a restrained glow.
- `headline`: short top-of-frame title. Prefer 2-5 words; do not duplicate the spoken caption.
- `metric`: optional `{ "value": "...", "label": "..." }` callout. Only use grounded values; never invent scientific numbers.
- `callout`: optional short payoff at the lower-middle of the frame.
- `sub`: optional secondary label.
- `background`, `color`, `liquid_color`: optional hex colours such as `#079FDF` or `#0B1830`.
- `size`: optional hero-model scale from 0.55 to 1.5.
- `elements`: optional array of up to four secondary objects. Each item accepts `object` (same model list), `x`, `y`, `z` offsets from the hero centre, `size` (0.15–0.9), `rotation` (radians), `fill`, and optional `color` / `liquid_color`. Use these to compose meaningful scenes such as a bottle with a measuring cylinder, a planet with a moon, or a machine with a detached component. Avoid clutter.
- `tr`: outgoing transition: `whip`, `zoom`, or `cut`.

## Cinematic direction rules

1. Design a shot sequence, not a slideshow. Every scene should change at least two of: subject, camera angle/movement, scale, environment, lighting, or visual state.
2. Prefer one clear hero object and one readable action per shot. Use `headline` for a short visual cue, not a second narration paragraph.
3. Open with the most visually surprising shot. Escalate through close-ups, cutaways, wider scale, a reveal, and a final payoff.
4. Match the model to the narration. Molecules/atoms for microscopic explanations; cells/brain/heart for biology; planetary/space objects for astronomy; machinery for engineering; buildings/trees/vehicles for places and human-made subjects.
5. Use `studio` for clean product demonstrations, `lab` for experiments, `space` for astronomical scenes, and `forest`/`city`/`ocean` for contextual scenes.
6. Do not use a bottle/table in every scene. Vary 3D subjects and environments when the story moves to a different scale or location.
7. Use metrics only when supported by reliable facts. For uncertain or disputed claims, narrate the uncertainty instead of displaying a precise number.
8. Keep captions clear: short spoken sentences, no stage directions, no more than two sentences per scene.
9. Use 8-10 scenes and roughly 100-125 spoken words for a 40-48 second Short. Avoid filler and repeated conclusions.
10. All scenes in a Blender spec must use `cinematic3d`. Do not mix Blender and legacy Canvas scene types in one spec; if a topic is better served by a 2D chart, use the legacy format for the entire video. The validator rejects mixed renderer specs instead of silently dropping unsupported shots.

## Legacy 2D scenes

The original `hero`, `stage`, `number`, `versus`, `chart`, `list`, `flow`, `timeline`, `title`, and `cinematic` types remain supported by the Canvas renderer. They are useful for emoji explainers, stick-figure stories and simple infographics. Leave `render_engine` as `auto` or set it to `canvas` for those jobs.


## Existing Minecraft-style voxel scenes

The repository retains the existing `type: "minecraft"` scene plugin in `engine/web/minecraft.js`. It renders a stylized procedural voxel/isometric scene through Canvas, not the Minecraft game engine. These specs are selected as Canvas by `render_engine: "auto"`; set `render_engine: "canvas"` explicitly when desired. Do not mix `minecraft` and `cinematic3d` scene types within one video. The renderer page loads `minecraft.js` after `scenes.js`, and the shared `SCENES` registry remains exposed on `window` for plugin registration.

## Minecraft scene fields (preserved Canvas renderer)

Use `type: "minecraft"` for voxel-style Minecraft stories. The `engine/web/minecraft.js` scene plugin renders this as procedural 2.5D/isometric Canvas artwork, not as the Minecraft game engine or full real-time 3D.

```json
{
  "say": "The signal led Steve into a forest no map had ever shown.",
  "type": "minecraft",
  "environment": "jungle",
  "weather": "rain",
  "light_color": "rgba(115,220,190,.25)",
  "particles": 35,
  "actors": [{"kind": "steve", "x": 0, "z": 2, "action": "walk", "scale": 1}],
  "structures": [{"x": -3, "y": 0, "z": 4, "width": 5, "height": 4, "depth": 4, "material": "moss", "hollow": true}],
  "blocks": [{"x": 0, "y": 4, "z": 3, "material": "glowstone", "light": 1.4}],
  "props": [{"x": 2, "y": 1, "z": 2, "material": "amethyst", "size": 48}]
}
```

- `environment`: `plains`, `forest`, `jungle`, `desert`, `snow`, `ocean`, `city`, `castle`, `deep_dark`, `nether`, `end`, or a descriptive custom label.
- `actors`: up to 12 voxel characters/creatures, with `kind`, `x`, `z`, `scale`, `action`, and optional `skin`, `shirt`, `pants`, `dark` colors.
- `blocks`: up to 320 individual blocks with `x,y,z` and `material` or `color`; optional `size`, `light`, and `alpha`.
- `structures`: up to 16 block-built structures with `x,y,z,width,height,depth,material,block_size,hollow`.
- `props`: up to 40 additional placed props with `x,y,z,material` or `color`, and `size`.
- `weather`, `particles`, `particle_color`, `light_color`, `light_x`, `light_y`, `fog_color`, `ground_color`, and `seed` control atmosphere.

Available materials include grass, dirt, stone, cobblestone, moss, sand, sandstone, snow, ice, water, prismarine, deepslate, sculk, wood, dark_wood, leaves, brick, quartz, gold, copper, obsidian, netherrack, endstone, glass, lava, glowstone, redstone, iron, emerald, and amethyst. Any hex color is also accepted.

**Renderer selection:** `render_engine: "auto"` sends all-`cinematic3d` Shorts to Blender and legacy/Minecraft scene types to Canvas. Do not mix `cinematic3d` and Canvas scene types in one Short.

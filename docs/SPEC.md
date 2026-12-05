# Shorts Factory scene specification

Every render is a 1080x1920 MP4 with narration, captions, music and sound effects. A spec contains 8-10 scenes and roughly 105-125 narration words for a 40-45 second Short. Each scene needs a spoken `say` line and a `type`.

## Shared top-level fields
```json
{"title":"Movie title","description":"Short description","hashtags":["minecraft","story"],"theme":"night","mood":"dark","voice":"am_michael","target_seconds":43,"scenes":[]}
```
Theme: `bright|night|sunset|paper|mint`. Mood: `chill|upbeat|dark|none`. Voice is an optional Kokoro/edge-tts voice.

## Scene types
- `hero`: oversized emoji/title scene.
- `stage`: stick-figure explainer scene with emoji props.
- `minecraft`: cinematic Minecraft-inspired voxel scene; this is a procedural Canvas 2D/isometric renderer, not the Minecraft game engine or full 3D.
- `number`, `versus`, `chart`, `list`, `flow`, `timeline`, `title`: existing explainer scenes.

## Universal Minecraft scene
Use `type:"minecraft"` whenever the request is a Minecraft movie, story, cinematic, build, adventure or scene. The environment is descriptive rather than a locked genre. A single film may mix any locations and moods: village, forest, desert, snowy mountain, ocean, underwater ruin, cave, ancient city, castle, modern city, laboratory, spaceship, Nether-like world, End-like world, or invented worlds.

Example:
```json
{
  "say":"The signal led Steve beyond the city, into a forest no map had ever shown.",
  "type":"minecraft",
  "environment":"jungle",
  "weather":"rain",
  "fog_color":"rgba(12,30,25,.4)",
  "light_color":"rgba(115,220,190,.25)",
  "particles":35,
  "seed":12,
  "actors":[{"kind":"steve","x":0,"z":2,"action":"walk","scale":1}],
  "structures":[{"x":-3,"y":0,"z":4,"width":5,"height":4,"depth":4,"material":"moss","hollow":true}],
  "blocks":[{"x":0,"y":4,"z":3,"material":"glowstone","light":1.4}],
  "props":[{"x":2,"y":1,"z":2,"material":"amethyst","size":48}]
}
```

### Minecraft fields
- `environment`: descriptive world label. Built-in atmosphere presets include `plains`, `forest`, `jungle`, `desert`, `snow`, `ocean`, `city`, `castle`, `deep_dark`, `nether`, and `end`. Unknown labels still render using a neutral sky/ground fallback; use custom colors and blocks to define them.
- `actors`: up to 12 voxel actors. Each can have `kind` (e.g. steve, alex, warden, creeper, enderman or a descriptive custom kind), `x`, `z`, `scale`, `action`, `skin`, `shirt`, `pants`, `dark`.
- `blocks`: up to 320 individually placed voxel blocks with `x,y,z,material` or `color`, optional `size`, `light`, `alpha`.
- `structures`: up to 16 block-built box structures with `x,y,z,width,height,depth,material,block_size,hollow`.
- `props`: up to 40 extra placed blocks/props with `x,y,z,material|color,size`.
- `weather`: descriptive weather such as rain, snow, ash, spores; `particles` controls density (0-100), `particle_color` changes particle color.
- `light_color`, `light_x`, `light_y`, `fog_color`, `ground_color`, `seed`: per-scene art direction controls.

Materials: grass, dirt, stone, cobblestone, moss, sand, sandstone, snow, ice, water, prismarine, deepslate, sculk, wood, dark_wood, leaves, brick, quartz, gold, copper, obsidian, netherrack, endstone, glass, lava, glowstone, redstone, iron, emerald, amethyst. Any hex color is also accepted.

## Movie direction rules
1. Design each scene from the story beat, not from a fixed template. Change location, time of day, palette, weather, scale and composition when the story calls for it.
2. Preserve character continuity by reusing the same actor description and colors across scenes. Characters may move between different worlds.
3. Build important landmarks with structures and blocks; don't rely on the environment preset alone.
4. Use a mix of wide establishing shots, low-angle reveals, close character moments and dramatic silhouettes. Narration should match what is visible.
5. Make transitions purposeful; vary scene composition and avoid repeating the same camera layout.
6. Minecraft visual fidelity is block-based and stylized. The current renderer is procedural 2.5D/isometric Canvas, not true real-time 3D, skeletal animation, or an in-game Minecraft capture pipeline.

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

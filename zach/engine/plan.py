#!/usr/bin/env python3
"""plan.py - escalation mode planner for /zach-d-films. Two steps, run from the project folder.

  python3 plan.py script spec.json
      Writes script.json (what kit/words.py aligns) and script_for_elevenlabs.txt (paste this into ElevenLabs),
      and prints the script with an estimated runtime. Run it BEFORE you have any audio.

  python3 plan.py times
      Prints one still timestamp per shot (for render.mjs stills). Run after build.

  python3 plan.py build spec.json audio/vo.words.json
      Needs the word timings from kit/words.py (run it with script.json). Writes src/spec.js: every shot's
      start/end, the 1-3 word captions, the on-screen stats and the duration. Run it AFTER the voiceover arrives.

spec.json: {"title", "bg", "hero": {...}, "tail": 0.8, "shots": [{"say": "...", "kind": "hero", ...}]}
Each shot's "say" is the exact sentence the narrator speaks over that shot. Spell numbers out in "say"
(so the voice reads them right); the digits go in the shot's "stat" instead.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from captions import chunks  # noqa: E402

KINDS = {'hero', 'micro', 'cutaway', 'fuse', 'zoomout', 'tunnel', 'earthcut'}
WPS = 2.5  # words per second at a natural narration pace


def load_spec(path):
    spec = json.load(open(path))
    shots = spec.get('shots') or []
    if not shots:
        sys.exit('spec.json has no shots.')
    for i, s in enumerate(shots, 1):
        if not str(s.get('say', '')).strip() and not spec.get('use_transcript'):
            sys.exit(f'shot {i} has no "say" line (or set "use_transcript": true to take the wording from the recording).')
        if s.get('kind', 'hero') not in KINDS:
            sys.exit(f'shot {i}: unknown kind "{s.get("kind")}". Use one of: {", ".join(sorted(KINDS))}')
    return spec


def cmd_script(spec_path):
    spec = load_spec(spec_path)
    lines = [s['say'].strip() for s in spec['shots']]
    warn = []
    for i, l in enumerate(lines, 1):
        if re.search(r'\d', l):
            warn.append(f'shot {i} has digits - spell the numbers out so the voice reads them correctly: "{l}"')
        if not re.search(r'[.?!]$', l):
            warn.append(f'shot {i} does not end with . ? or ! - add one so the captions break cleanly.')
    words = sum(len(l.split()) for l in lines)
    out_dir = os.path.dirname(os.path.abspath(spec_path))
    json.dump(lines, open(os.path.join(out_dir, 'script.json'), 'w'), indent=1)
    open(os.path.join(out_dir, 'script_for_elevenlabs.txt'), 'w').write(' '.join(lines) + '\n')
    print('\n'.join(lines))
    print(f'\n{words} words, about {words / WPS:.0f} seconds at a natural pace.')
    for w in warn:
        print('WARNING:', w)
    print('wrote script.json and script_for_elevenlabs.txt')


def sentence_groups(words):
    """split timed words into sentences at . ? ! (the recogniser punctuates; script-spelled words keep their own punctuation)"""
    groups, cur = [], []
    for w in words:
        cur.append(w)
        if re.search(r'[.?!]["\')\]]*$', w['w']):
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)
    return groups


def cmd_build(spec_path, words_path):
    spec = load_spec(spec_path)
    words = json.load(open(words_path))
    counts = [len((s.get('say') or '').split()) for s in spec['shots']]
    if spec.get('use_transcript') or sum(counts) != len(words):
        groups = sentence_groups(words)
        if len(groups) == len(spec['shots']):
            why = 'use_transcript is set' if spec.get('use_transcript') else f'the script has {sum(counts)} words but the recording has {len(words)}'
            print(f'NOTE: {why}; shots follow the sentences actually spoken.')
            counts = [len(g) for g in groups]
            for s, g in zip(spec['shots'], groups):
                s['say'] = ' '.join(x['w'] for x in g)
        else:
            heard = ' | '.join(' '.join(x['w'] for x in g) for g in groups)
            sys.exit(f'The recording has {len(groups)} sentences but spec.json has {len(spec["shots"])} shots, so shots cannot be matched to the speech. Heard: {heard}')
    if sum(counts) != len(words):
        sys.exit(
            f'The script has {sum(counts)} words but the timings have {len(words)}. '
            'Run kit/words.py with script.json again (python words.py audio/vo.wav script.json), and make sure '
            'the audio says exactly the words in script_for_elevenlabs.txt. If the narrator changed any wording, '
            'update the "say" lines to match what was actually spoken.')
    lead = float(spec.get('lead', 0.08))
    tail = float(spec.get('tail', 0.8))
    idx = 0
    starts = []
    for n in counts:
        starts.append(words[idx]['s'])
        idx += n
    duration = round(words[-1]['e'] + tail, 2)
    shots = []
    for i, s in enumerate(spec['shots']):
        start = 0.0 if i == 0 else max(0.0, round(starts[i] - lead, 3))
        end = round(starts[i + 1] - lead, 3) if i + 1 < len(starts) else round(duration + 1, 3)
        item = {k: v for k, v in s.items() if k != 'say'}
        item.update(start=start, end=end, kind=s.get('kind', 'hero'))
        shots.append(item)
    caps = []
    groups = chunks(words)
    for i, g in enumerate(groups):
        text = re.sub(r'[.,;:]+$', '', ' '.join(x['w'] for x in g))
        row = [round(g[0]['s'], 2), text]
        if i == len(groups) - 1:
            row.append(round(g[-1]['e'] + 0.3, 2))
        caps.append(row)
    out = {
        'title': spec.get('title', ''), 'bg': spec.get('bg', '#14a3ea'), 'hero': spec.get('hero', {'kind': 'bottle'}),
        'duration': duration, 'fades': spec.get('fades', []), 'captions': caps, 'shots': shots,
    }
    path = os.path.join(os.path.dirname(os.path.abspath(spec_path)), 'src', 'spec.js')
    with open(path, 'w') as f:
        f.write('// Written by plan.py from spec.json and the voiceover word timings. Re-run plan.py build to regenerate.\n')
        f.write('export const SPEC = ' + json.dumps(out, indent=1) + ';\n')
    print(f'{"shot":<5}{"kind":<9}{"start":>7}{"end":>8}  says')
    for i, (s, raw) in enumerate(zip(shots, spec['shots']), 1):
        print(f'{i:<5}{s["kind"]:<9}{s["start"]:>7.2f}{min(s["end"], duration):>8.2f}  {raw["say"][:60]}')
    n_stats = sum(len(s['stat']) if isinstance(s.get('stat'), list) else (1 if s.get('stat') else 0) for s in shots)
    print(f'duration {duration}s, {len(caps)} captions, {n_stats} stats')
    print(f'wrote {path}')
    if not 20 <= duration <= 40:
        print(f'NOTE: {duration}s is outside the 20-40 s Shorts window. Shorten or extend the script unless that is intended.')


def cmd_times():
    """print one still timestamp per shot (their midpoints) from src/spec.js, comma separated, plus the duration on stderr"""
    raw = open(os.path.join(HERE, 'src', 'spec.js')).read()
    spec = json.loads(raw[raw.index('{'):raw.rindex('}') + 1])
    dur = spec['duration']
    mids = [round(min(s['start'] + (min(s['end'], dur) - s['start']) * 0.6, dur - 0.05), 2) for s in spec['shots']]
    print(','.join(str(m) for m in mids))
    print(f'duration {dur}', file=sys.stderr)


def main():
    a = sys.argv[1:]
    if len(a) == 1 and a[0] == 'times':
        cmd_times()
    elif len(a) == 2 and a[0] == 'script':
        cmd_script(a[1])
    elif len(a) == 3 and a[0] == 'build':
        cmd_build(a[1], a[2])
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()

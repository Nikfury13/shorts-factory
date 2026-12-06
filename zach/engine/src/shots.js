// Escalation mode entry point. Copy this over src/shots.js (the armour example) in a new project:
//   (in this repo this file IS src/shots.js)
// The spec comes from src/spec.js, which plan.py writes from spec.json + the voiceover word timings.
import { SPEC } from './spec.js';
import { compile } from './escalation.js';

export const { SHOTS, CAPTIONS, DURATION, FADES, STATS } = compile(SPEC);

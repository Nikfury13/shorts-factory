// ---------- Shorts Factory scene library ----------
// Every scene is a function  (ctx, sc, lt, d, t, T, idx)  drawing one 1080x1920 frame.
//   sc = the scene object from the spec, lt = seconds into the scene, d = scene length, t = global time.
// Safe area: x 100..980, y 220..1500. Captions live at y ~1345, so main visuals stay in y 260..1250.

const THEMES = {
  bright: { top: '#4fb4f2', bot: '#fdecc8', accent: '#ffd23a', accent2: '#ff5d5d', text: '#ffffff', outline: '#221c22', card: '#ffffff', cardInk: '#221c22', ground: '#7fd069', groundDark: '#5bb04a', dark: false },
  night:  { top: '#0d0f2e', bot: '#38215f', accent: '#59e0ff', accent2: '#ff6bd6', text: '#ffffff', outline: '#0a0a1c', card: '#1d1d4a', cardInk: '#ffffff', ground: '#2a1d52', groundDark: '#1e1540', dark: true },
  sunset: { top: '#ff8a5b', bot: '#6c3fa3', accent: '#ffe066', accent2: '#4de1d2', text: '#ffffff', outline: '#2a1238', card: '#ffffff', cardInk: '#2a1238', ground: '#512c82', groundDark: '#3d2063', dark: false },
  paper:  { top: '#f8f3e9', bot: '#eadfc8', accent: '#e0392f', accent2: '#2f63c9', text: '#221c22', outline: '#f8f3e9', card: '#fffdf7', cardInk: '#221c22', ground: '#e2d6bb', groundDark: '#cfc09f', dark: false },
  mint:   { top: '#0d3a3a', bot: '#1f8068', accent: '#ffe27a', accent2: '#ff7a6b', text: '#ffffff', outline: '#07201f', card: '#14594f', cardInk: '#ffffff', ground: '#17604f', groundDark: '#0f4a3d', dark: true },
};

// ---------- helpers ----------
const EMO_IMG = window.EMOJI_IMAGES || {};           // emoji -> loaded <img> (optional crisp Twemoji SVGs)
const stickerCache = new Map();
function emojiGlyph(e, size) {
  const c = document.createElement('canvas'); c.width = c.height = size; const g = c.getContext('2d');
  const img = EMO_IMG[e];
  if (img && img.complete && img.naturalWidth) { const k = size / Math.max(img.naturalWidth, img.naturalHeight); const w = img.naturalWidth * k, h = img.naturalHeight * k; g.drawImage(img, (size - w) / 2, (size - h) / 2, w, h); }
  else { g.font = `${Math.round(size * .82)}px "Noto Color Emoji","Apple Color Emoji","Segoe UI Emoji",sans-serif`; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(e, size / 2, size * .54); }
  return c;
}
// emoji "sticker": glyph + white outline + soft shadow, baked once per (emoji, size)
function sticker(e, size) {
  size = Math.max(48, Math.round(size / 16) * 16);
  const k = e + '|' + size; if (stickerCache.has(k)) return stickerCache.get(k);
  const pad = Math.round(size * .16), S = size + pad * 2;
  const c = document.createElement('canvas'); c.width = c.height = S; const g = c.getContext('2d');
  const glyph = emojiGlyph(e, size);
  const sil = document.createElement('canvas'); sil.width = sil.height = size; const sg = sil.getContext('2d');
  sg.drawImage(glyph, 0, 0); sg.globalCompositeOperation = 'source-in'; sg.fillStyle = '#fff'; sg.fillRect(0, 0, size, size);
  const r = Math.max(3, size * .035);
  g.save(); g.shadowColor = 'rgba(20,10,40,.35)'; g.shadowBlur = size * .08; g.shadowOffsetY = size * .035;
  for (let a = 0; a < 16; a++) g.drawImage(sil, pad + Math.cos(a / 16 * TAU) * r, pad + Math.sin(a / 16 * TAU) * r);
  g.restore();
  g.drawImage(glyph, pad, pad);
  stickerCache.set(k, c); return c;
}
function drawEmoji(ctx, e, x, y, size, o = {}) {
  if (!e) return; const s = o.scale == null ? 1 : o.scale; if (s <= 0.001) return;
  const base = Math.min(size, 640), c = sticker(e, base); const k = size / base;
  ctx.save(); ctx.translate(x, y); if (o.rot) ctx.rotate(o.rot); ctx.scale(s * k, s * k * (o.squash || 1));
  if (o.alpha != null) ctx.globalAlpha = o.alpha; ctx.imageSmoothingQuality = 'high';
  ctx.drawImage(c, -c.width / 2, -c.height / 2); ctx.restore();
}
function fit(ctx, str, maxW, size, min = 34, weight = 700, font = 'Poppins') {
  let s = size; ctx.font = `${weight} ${s}px ${font}`;
  while (ctx.measureText(str).width > maxW && s > min) { s -= 2; ctx.font = `${weight} ${s}px ${font}`; }
  return s;
}
function wrapLines(ctx, str, maxW, size, weight = 700, font = 'Poppins') {
  ctx.font = `${weight} ${size}px ${font}`; const words = String(str).split(/\s+/); const lines = []; let cur = '';
  for (const w of words) { const tryS = cur ? cur + ' ' + w : w; if (ctx.measureText(tryS).width > maxW && cur) { lines.push(cur); cur = w; } else cur = tryS; }
  if (cur) lines.push(cur); return lines;
}
const pop = (lt, delay = 0, dur = .45) => { const p = clamp((lt - delay) / dur); return p <= 0 ? 0 : backOut(p); };
const fade = (lt, delay = 0, dur = .3) => clamp((lt - delay) / dur);
function label(ctx, str, x, y, size, T, o = {}) {      // headline text: fill + thick outline
  ctx.save(); if (o.alpha != null) ctx.globalAlpha = o.alpha;
  if (o.scale != null) { ctx.translate(x, y); ctx.scale(o.scale, o.scale); x = 0; y = 0; }
  const outline = o.outline != null ? o.outline : T.outline;
  text(ctx, str, x, y, size, o.fill || T.text, outline, o.sw == null ? size * .2 : o.sw, 'Poppins', 700, o.align || 'center'); ctx.restore();
}
function card(ctx, x, y, w, h, T, o = {}) {
  ctx.save(); ctx.translate(x, y); if (o.scale != null) ctx.scale(o.scale, o.scale); if (o.alpha != null) ctx.globalAlpha = o.alpha;
  ctx.shadowColor = 'rgba(15,5,30,.28)'; ctx.shadowBlur = 36; ctx.shadowOffsetY = 14;
  rrect(ctx, -w / 2, -h / 2, w, h, o.r || 44); ctx.fillStyle = o.fill || T.card; ctx.fill();
  ctx.shadowColor = 'transparent'; if (o.stroke !== false) { ctx.lineWidth = 7; ctx.strokeStyle = o.strokeCol || (T.dark ? 'rgba(255,255,255,.25)' : INK); ctx.stroke(); }
  ctx.restore();
}
const fmtNum = (v, dec = 0) => Number(v).toLocaleString('en-US', { minimumFractionDigits: dec, maximumFractionDigits: dec });
const E = (s, d) => (typeof s === 'string' && s.trim()) ? s.trim() : d;

// ---------- background ----------
function drawBG(ctx, T, sc, idx, t, lt) {
  const flip = idx % 2 === 1;
  const g = ctx.createLinearGradient(0, 0, 0, H); g.addColorStop(0, flip ? T.bot : T.top); g.addColorStop(1, flip ? T.top : T.bot);
  ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
  if (sc.accentWash) { const w = ctx.createRadialGradient(540, 760, 80, 540, 760, 1100); w.addColorStop(0, T.accent + '66'); w.addColorStop(1, T.accent + '00'); ctx.fillStyle = w; ctx.fillRect(0, 0, W, H); }
  const R = rng(idx * 97 + 13);                              // slow drifting bokeh
  for (let i = 0; i < 14; i++) {
    const x = R() * W, y = R() * H, r = 40 + R() * 150, sp = (R() - .5) * 26, ph = R() * TAU;
    ctx.globalAlpha = (T.dark ? .09 : .13) * (.5 + .5 * Math.sin(t * .6 + ph)); ctx.fillStyle = i % 3 === 0 ? T.accent : '#ffffff';
    circle(ctx, (x + t * sp + W * 4) % (W + 300) - 150, y + Math.sin(t * .4 + ph) * 26, r); ctx.fill();
  }
  ctx.globalAlpha = 1;
}
function scenery(ctx, T, kind, t, cam) {
  if (kind === 'stars' || (T.dark && kind == null)) { const R = rng(5); for (let i = 0; i < 70; i++) { const x = R() * W, y = R() * 1000, tw = .5 + .5 * Math.sin(t * 2 + i); ctx.globalAlpha = .25 + .6 * tw; ctx.fillStyle = '#fff'; circle(ctx, x, y, 1.5 + R() * 3); ctx.fill(); } ctx.globalAlpha = 1; }
  if (kind === 'clouds') { drawCloud(ctx, 200 + t * 8, 330, 120, 1, .95); drawCloud(ctx, 800 + t * 5, 470, 90, 2, .9); drawCloud(ctx, 1150 - (t * 6) % 1500, 250, 80, 3, .85); }
  if (kind === 'hills') {
    for (const [col, base, amp, ph, k] of [[T.groundDark, 1010, 70, 0, .9], [T.ground, 1090, 55, 2, 1]]) {
      ctx.beginPath(); ctx.moveTo(-10, H); for (let x = -10; x <= W + 10; x += 20) ctx.lineTo(x, base + Math.sin(x / 190 + ph) * amp * k + Math.sin(x / 70 + ph * 2) * 12); ctx.lineTo(W + 10, H); ctx.closePath(); ctx.fillStyle = col; ctx.fill();
    }
  }
  if (kind === 'city') {
    const R = rng(21); let x = -20;
    while (x < W + 40) { const w = 90 + R() * 80, h = 260 + R() * 420; ctx.fillStyle = T.dark ? '#1a1546' : 'rgba(40,55,110,.35)'; ctx.fillRect(x, 1150 - h, w, h);
      ctx.fillStyle = T.dark ? 'rgba(255,225,120,.75)' : 'rgba(255,255,255,.35)'; for (let yy = 1150 - h + 24; yy < 1120; yy += 46) for (let xx = x + 14; xx < x + w - 18; xx += 30) if (R() > .45) ctx.fillRect(xx, yy, 14, 20); x += w + 8; }
  }
}
function ground(ctx, T, y = 1150) {
  const g = ctx.createLinearGradient(0, y, 0, H); g.addColorStop(0, T.ground); g.addColorStop(1, T.groundDark);
  ctx.fillStyle = g; ctx.fillRect(-20, y, W + 40, H - y + 20);
  ctx.fillStyle = T.dark ? 'rgba(255,255,255,.18)' : 'rgba(0,0,0,.22)'; ctx.fillRect(-20, y - 3, W + 40, 8);
}

// ---------- stick figure helpers ----------
const FACES = {
  happy: { eyes: 'normal', mouth: 'smile' }, excited: { eyes: 'happy', mouth: 'grin', browUp: 1 }, shocked: { eyes: 'wide', mouth: 'o', browUp: 1.4 },
  sad: { eyes: 'normal', mouth: 'frown', browAng: -.35 }, smug: { eyes: 'half', mouth: 'smirk' }, scared: { eyes: 'wide', mouth: 'o', browAng: -.4, browUp: 1 },
  confused: { eyes: 'normal', mouth: 'flat', browOne: 1 }, angry: { eyes: 'normal', mouth: 'frown', browAng: .45 }, dizzy: { eyes: 'spiral', mouth: 'o' },
  cool: { eyes: 'half', mouth: 'grin' }, neutral: { eyes: 'normal', mouth: 'flat' }, laugh: { eyes: 'happy', mouth: 'teeth' }, sleepy: { eyes: 'squint', mouth: 'flat' },
};
const walkLegs = (t, sp = 9, amp = .55) => ({ L: [Math.sin(t * sp) * amp + .05, -Math.max(0, Math.sin(t * sp + 1)) * .7], R: [-Math.sin(t * sp) * amp + .05, -Math.max(0, -Math.sin(t * sp + 1)) * .7] });
const walkArms = (t, sp = 9, amp = .6) => ({ L: [.3 - Math.sin(t * sp) * amp, -.3], R: [.3 + Math.sin(t * sp) * amp, -.3] });
function actorPose(action, t, lt) {
  let o = { arms: { L: [.3, -.1], R: [.3, -.1] }, legs: { L: [.1, -.04], R: [.1, -.04] }, dy: 0, lean: 0, tilt: 0 };
  switch (action) {
    case 'walk': o.legs = walkLegs(t); o.arms = walkArms(t); o.dy = -Math.abs(Math.sin(t * 9)) * 8; break;
    case 'run': o.legs = walkLegs(t, 15, .8); o.arms = walkArms(t, 15, .9); o.dy = -Math.abs(Math.sin(t * 15)) * 22; o.lean = .12; break;
    case 'wave': o.arms = { L: [.3, -.1], R: [2.55 + Math.sin(t * 11) * .4, .35] }; break;
    case 'cheer': { const j = Math.abs(Math.sin(t * 6)); o.arms = { L: [2.6 + Math.sin(t * 12) * .1, .3], R: [2.6 - Math.sin(t * 12) * .1, .3] }; o.dy = -j * 110; o.legs = { L: [.2 + j * .3, -.2], R: [.2 + j * .3, -.2] }; break; }
    case 'jump': { const j = Math.abs(Math.sin(t * 4.5)); o.dy = -j * 150; o.arms = { L: [1.2 * j + .3, -.2], R: [1.2 * j + .3, -.2] }; o.legs = { L: [.25 * j, -.5 * j], R: [.25 * j, -.5 * j] }; break; }
    case 'shock': { const k = clamp(lt / .25); o.arms = { L: [2.2 + Math.sin(t * 30) * .08, .4], R: [2.2 - Math.sin(t * 30) * .08, .4] }; o.dy = -Math.sin(k * Math.PI) * 60; o.lean = -.06 * k; break; }
    case 'point': o.arms = { L: [.3, -.1], R: [1.55, -.05 + Math.sin(t * 5) * .06] }; break;
    case 'shrug': o.arms = { L: [.9, -2.3], R: [.9, -2.3] }; o.tilt = Math.sin(t * 2) * .08; break;
    case 'think': o.arms = { L: [.3, -.1], R: { ik: [.04, -.7], bend: -1 } }; o.tilt = .08; break;
    case 'fall': o.lean = clamp(lt / .8) * 1.4; o.dy = easeIn(clamp(lt / .8)) * 60; o.arms = { L: [2.4, .3], R: [2.4, .3] }; break;
    case 'dance': o.arms = { L: [2.3 + Math.sin(t * 8) * .5, .2], R: [2.3 - Math.sin(t * 8) * .5, .2] }; o.dy = -Math.abs(Math.sin(t * 8)) * 40; o.tilt = Math.sin(t * 8) * .12; o.lean = Math.sin(t * 4) * .06; break;
    default: o.dy = Math.sin(t * 2.2) * 4;
  }
  return o;
}
function speechBubble(ctx, x, y, bub, T, p) {
  if (p <= 0) return; const isE = /^\p{Extended_Pictographic}/u.test(bub) && bub.length <= 6;
  ctx.save(); ctx.translate(x, y); ctx.scale(p, p);
  let w, h; if (isE) { w = 210; h = 190; } else { const sz = 46; const lines = wrapLines(ctx, bub, 460, sz); w = Math.min(560, Math.max(...lines.map(l => ctx.measureText(l).width)) + 80); h = lines.length * sz * 1.2 + 60; bub = lines; }
  ctx.beginPath(); ctx.roundRect(-w / 2, -h, w, h, 40); ctx.moveTo(-26, -2); ctx.lineTo(10, 46); ctx.lineTo(24, -2); ctx.closePath();
  ctx.fillStyle = '#fff'; ctx.fill(); ctx.lineWidth = 7; ctx.strokeStyle = INK; ctx.lineJoin = 'round'; ctx.stroke();
  ctx.beginPath(); ctx.moveTo(-24, -6); ctx.lineTo(10, 40); ctx.lineTo(22, -6); ctx.fillStyle = '#fff'; ctx.fill();
  if (isE) drawEmoji(ctx, bub, 0, -h / 2, 130); else bub.forEach((l, i) => text(ctx, l, 0, -h + 40 + 28 + i * 55, 46, INK, INK, 0, 'Poppins', 700));
  ctx.restore();
}

// ---------- scenes ----------
const SCENES = {};

SCENES.hero = (ctx, sc, lt, d, t, T, idx) => {
  scenery(ctx, T, sc.scenery, t);
  const e = E(sc.emoji, '✨'), size = sc.size || 470;
  const p = pop(lt, 0, .55), enter = sc.enter || 'pop';
  let y = 760 + Math.sin(t * 2.2) * 16, rot = Math.sin(t * 1.4) * .05, sc2 = .55 + .45 * p;
  if (enter === 'fall') { const k = clamp(lt / .7); y = lerp(-200, 760, easeIn(k)) + (k >= 1 ? -Math.abs(Math.sin((lt - .7) * 9)) * 40 * Math.exp(-(lt - .7) * 5) : 0); }
  if (enter === 'zoom') sc2 = lerp(.2, 1, easeOut(clamp(lt / .6)));
  // glow disc
  ctx.save(); const gl = ctx.createRadialGradient(540, 760, 40, 540, 760, 420); gl.addColorStop(0, T.accent + 'aa'); gl.addColorStop(1, T.accent + '00'); ctx.fillStyle = gl; ctx.fillRect(0, 300, W, 900); ctx.restore();
  const orbit = (sc.orbit || []).slice(0, 5);
  orbit.forEach((o, i) => { const a = t * .9 + i / orbit.length * TAU, rx = 360, ry = 130; const ox = 540 + Math.cos(a) * rx, oy = 760 + Math.sin(a) * ry; const back = Math.sin(a) < 0; if (back) drawEmoji(ctx, o, ox, oy - 40, 120 * (.85 + .15 * Math.sin(a)), { scale: pop(lt, .4 + i * .12), alpha: .85 }); });
  drawEmoji(ctx, e, 540, y, size, { scale: sc2, rot });
  orbit.forEach((o, i) => { const a = t * .9 + i / orbit.length * TAU, rx = 360, ry = 130; const ox = 540 + Math.cos(a) * rx, oy = 760 + Math.sin(a) * ry; if (Math.sin(a) >= 0) drawEmoji(ctx, o, ox, oy + 40, 140 * (.9 + .15 * Math.sin(a)), { scale: pop(lt, .4 + i * .12) }); });
  if (sc.label) { const s = fit(ctx, sc.label, 860, 120, 56); label(ctx, sc.label, 540, 1110, s, T, { scale: pop(lt, .3, .45) }); }
  if (sc.sub) label(ctx, sc.sub, 540, 1210, fit(ctx, sc.sub, 860, 54, 34), T, { alpha: fade(lt, .6), sw: 8 });
};

SCENES.stage = (ctx, sc, lt, d, t, T, idx) => {
  scenery(ctx, T, sc.scenery || (T.dark ? 'stars' : 'clouds'), t);
  if (sc.scenery === 'hills' || sc.scenery === 'city') { /* backdrop already drew its own ground */ }
  if (sc.ground !== false && sc.scenery !== 'hills') ground(ctx, T, 1150);
  const actors = (sc.actors || []).slice(0, 3), props = (sc.props || []).slice(0, 5);
  const n = actors.length, s0 = n >= 3 ? 400 : n === 2 ? 500 : 600;
  const px = f => 100 + f * 880, py = f => 260 + f * 890;
  // props behind actors first
  const drawProp = (pr, i) => {
    const at = pr.at != null ? pr.at * d : .25 + i * .3; const lt2 = lt - at; if (lt2 < -.01) return;
    const x = px(pr.x == null ? .5 : pr.x), y0 = py(pr.y == null ? .45 : pr.y), size = (pr.size || 220);
    let y = y0, rot = 0, sc2 = pop(lt2, 0, .4), a = 1, dx = 0;
    switch (pr.anim) {
      case 'fall': { const k = clamp(lt2 / .6); y = lerp(-150, y0, easeIn(k)); if (k >= 1) y -= Math.abs(Math.sin((lt2 - .6) * 9)) * 50 * Math.exp(-(lt2 - .6) * 4); sc2 = 1; break; }
      case 'rise': y = lerp(y0 + 260, y0, easeOut(clamp(lt2 / .7))); a = clamp(lt2 / .3); sc2 = 1; break;
      case 'bounce': y = y0 - Math.abs(Math.sin(lt2 * 4.2)) * 70; break;
      case 'float': y = y0 + Math.sin(t * 2.4 + i) * 22; rot = Math.sin(t * 1.5 + i) * .1; break;
      case 'spin': rot = lt2 * 3.2; break;
      case 'shake': dx = Math.sin(t * 40) * 9; rot = Math.sin(t * 33) * .05; break;
      case 'slide': dx = lerp(700, 0, easeOut(clamp(lt2 / .6))); sc2 = 1; break;
      case 'grow': sc2 = lerp(.3, 1.25, easeOut(clamp(lt2 / (d * .8)))); break;
      case 'pulse': sc2 = 1 + Math.sin(t * 6) * .08 + (pop(lt2, 0, .4) - 1) * .3; break;
    }
    drawEmoji(ctx, pr.emoji, x + dx, y, size, { scale: sc2, rot, alpha: a });
  };
  props.filter(p => p.layer === 'back').forEach(drawProp);
  actors.forEach((a, i) => {
    const fx = a.x != null ? a.x : (n === 1 ? .5 : n === 2 ? [.28, .72][i] : [.2, .5, .8][i]);
    const s = (a.size || s0) , pose = actorPose(a.action, t + i * .7, lt);
    const enterK = (a.enter === 'none') ? 1 : clamp((lt - i * .12) / .55);
    let X = px(fx), Y = 1150 + (a.depth || 0) * 60; let sq = 1;
    if (a.enter === 'slide') X += lerp(fx < .5 ? -700 : 700, 0, easeOut(enterK));
    else { sq = enterK <= 0 ? .001 : (.6 + .4 * backOut(enterK)); }
    const face = Object.assign({}, FACES[a.emotion || 'happy'] || FACES.happy);
    if (a.emotion === 'dizzy' || face.eyes === 'spiral') face.t = t;
    const blink = (Math.floor(t * 1.0 + i * .37) % 4 === 0 && (t * 1.0 + i * .37) % 1 < .12) ? 1 : 0; face.blink = blink;
    face.look = a.look || [Math.sin(t * .8 + i) * .5, 0];
    const arms = pose.arms;
    if (a.action === 'think' || a.action === 'point') { /* keep */ }
    drawStick(ctx, { x: X, y: Y + pose.dy * (s / 560), s: s, squash: sq, flip: a.flip || (fx > .55 ? -1 : 1) * (a.face === 'away' ? -1 : 1), cols: PAL[a.color || ['red', 'blue', 'green'][i % 3]] || PAL.red, hat: a.hat || 'none', hatCol: a.hatColor, arms, legs: pose.legs, headTilt: pose.tilt, lean: pose.lean, face, blush: a.emotion === 'happy' || a.emotion === 'excited', t, bob: Math.sin(t * 2 + i) * .004, vest: a.vest, belt: false });
    if (a.bubble) speechBubble(ctx, X + (fx > .55 ? -.12 : .12) * s, Y - .98 * s + pose.dy * (s / 560) - 20, a.bubble, T, pop(lt, .7 + i * .15, .35));
    if (a.emotion === 'scared') sweat(ctx, X + .2 * s, Y - .95 * s, 36, .9);
    if (a.emotion === 'excited' || a.action === 'cheer') { sparkle(ctx, X - .25 * s, Y - .95 * s + Math.sin(t * 6) * 8, 34, .9); sparkle(ctx, X + .27 * s, Y - .8 * s, 26, .8); }
  });
  props.filter(p => p.layer !== 'back').forEach(drawProp);
  if (sc.label) label(ctx, sc.label, 540, 330, fit(ctx, sc.label, 880, 92, 50), T, { scale: pop(lt, .15, .45) });
};

SCENES.number = (ctx, sc, lt, d, t, T, idx) => {
  scenery(ctx, T, sc.scenery, t);
  const from = Number(sc.from || 0), to = Number(sc.value == null ? 100 : sc.value), dec = sc.decimals || 0;
  const k = easeOut(clamp((lt - .2) / Math.max(.8, d * .62))), v = lerp(from, to, k);
  const str = (sc.prefix || '') + fmtNum(v, dec) + (sc.suffix || '');
  const cy = 760;
  if (sc.ring != null || sc.suffix === '%') {            // progress ring
    const frac = clamp((sc.suffix === '%' ? to : sc.ring) / (sc.ringMax || 100)) * k;
    ctx.save(); ctx.lineWidth = 46; ctx.lineCap = 'round'; ctx.strokeStyle = T.dark ? 'rgba(255,255,255,.18)' : 'rgba(0,0,0,.14)'; ctx.beginPath(); ctx.arc(540, cy, 400, 0, TAU); ctx.stroke();
    ctx.strokeStyle = T.accent; ctx.beginPath(); ctx.arc(540, cy, 400, -Math.PI / 2, -Math.PI / 2 + TAU * frac); ctx.stroke(); ctx.restore();
  }
  if (sc.emoji) drawEmoji(ctx, sc.emoji, 540, cy - 330, 210, { scale: pop(lt, .1, .5), rot: Math.sin(t * 2) * .06 });
  const size = fit(ctx, str, 820, 260, 90);
  const bump = 1 + (lt > d * .62 ? Math.max(0, .08 - (lt - d * .62) * .2) : 0);
  label(ctx, str, 540, cy + 20, size, T, { scale: (.8 + .2 * pop(lt, 0, .4)) * bump, sw: size * .12 });
  if (sc.label) label(ctx, sc.label, 540, cy + size * .62 + 70, fit(ctx, sc.label, 860, 78, 40), T, { alpha: fade(lt, .5), sw: 9 });
};

SCENES.versus = (ctx, sc, lt, d, t, T, idx) => {
  scenery(ctx, T, sc.scenery, t);
  const L = sc.left || {}, R = sc.right || {}; const cw = 440, ch = 700, cy = 740;
  const win = sc.winner, decide = clamp((lt - d * .5) / .4);
  const side = (o, sx, who, delay) => {
    const p = pop(lt, delay, .5); const isW = win === who, isL = win && win !== who;
    const sc2 = p * (isW ? 1 + .07 * easeOut(decide) : isL ? 1 - .06 * decide : 1); const a = isL ? 1 - .42 * decide : 1;
    ctx.save(); ctx.globalAlpha = a; card(ctx, sx, cy, cw, ch, T, { scale: sc2, strokeCol: isW && decide > 0 ? T.accent : undefined }); ctx.restore();
    ctx.save(); ctx.translate(sx, cy); ctx.scale(sc2, sc2); ctx.globalAlpha = a;
    drawEmoji(ctx, E(o.emoji, '❓'), 0, -150, 250, { rot: Math.sin(t * 2 + sx) * .05 });
    const lab = E(o.label, ''); text(ctx, lab, 0, 100, fit(ctx, lab, cw - 60, 62, 32), T.cardInk, T.cardInk, 0, 'Poppins', 700);
    if (o.value != null && o.value !== '') { const vs = String(o.value); text(ctx, vs, 0, 200, fit(ctx, vs, cw - 60, 92, 40), T.accent2, T.accent2, 0, 'Poppins', 700); }
    if (o.sub) text(ctx, o.sub, 0, 275, fit(ctx, o.sub, cw - 60, 40, 26), T.cardInk, T.cardInk, 0, 'Poppins', 700);
    ctx.restore();
    if (isW && decide > 0) drawEmoji(ctx, '👑', sx, cy - ch / 2 - 30, 150, { scale: backOut(decide), rot: -.15 });
  };
  side(L, 280, 'left', 0); side(R, 800, 'right', .18);
  const vp = pop(lt, .35, .4); ctx.save(); ctx.translate(540, cy); ctx.scale(vp, vp); circle(ctx, 0, 0, 62); fillStroke(ctx, T.accent, 7); text(ctx, 'VS', 0, 4, 54, INK, INK, 0, 'Poppins', 700); ctx.restore();
  if (sc.title) label(ctx, sc.title, 540, 300, fit(ctx, sc.title, 880, 70, 40), T, { alpha: fade(lt, 0) });
};

SCENES.chart = (ctx, sc, lt, d, t, T, idx) => {
  scenery(ctx, T, sc.scenery, t);
  const vals = (sc.values || []).map(Number).slice(0, 8), labs = sc.labels || [], n = vals.length; if (!n) return;
  const mx = Math.max(...vals, 1) * 1.08, x0 = 140, x1 = 940, yB = 1120, yT = 520, hi = sc.highlight != null ? sc.highlight : vals.indexOf(Math.max(...vals));
  if (sc.title) label(ctx, sc.title, 540, 300, fit(ctx, sc.title, 880, 70, 38), T, { scale: pop(lt, 0, .4) });
  if (sc.emoji) drawEmoji(ctx, sc.emoji, 860, 380, 130, { scale: pop(lt, .2), rot: .12 });
  ctx.save(); ctx.strokeStyle = T.dark ? 'rgba(255,255,255,.2)' : 'rgba(0,0,0,.14)'; ctx.lineWidth = 3;
  for (let g = 0; g <= 4; g++) { const y = lerp(yB, yT, g / 4); ctx.beginPath(); ctx.moveTo(x0, y); ctx.lineTo(x1, y); ctx.stroke(); } ctx.restore();
  const fmtV = v => (sc.prefix || '') + fmtNum(v, sc.decimals || 0) + (sc.unit || sc.suffix || '');
  const X = i => n === 1 ? 540 : lerp(x0 + 60, x1 - 60, i / (n - 1)), Y = v => lerp(yB, yT, v / mx);
  if (sc.kind === 'line') {
    const prog = easeOut(clamp((lt - .15) / Math.max(.9, d * .65))); const pts = vals.map((v, i) => [X(i), Y(v)]);
    ctx.save(); ctx.beginPath(); ctx.rect(0, 0, lerp(x0, x1 + 20, prog) , H); ctx.clip();
    ctx.beginPath(); ctx.moveTo(pts[0][0], pts[0][1]); for (let i = 1; i < n; i++) { const mxp = (pts[i - 1][0] + pts[i][0]) / 2; ctx.bezierCurveTo(mxp, pts[i - 1][1], mxp, pts[i][1], pts[i][0], pts[i][1]); }
    ctx.lineWidth = 16; ctx.lineCap = 'round'; ctx.lineJoin = 'round'; ctx.strokeStyle = T.accent; ctx.shadowColor = T.accent; ctx.shadowBlur = 30; ctx.stroke(); ctx.restore();
    pts.forEach((p, i) => { const pp = pop(lt, .15 + (i / (n - 1 || 1)) * Math.max(.9, d * .65), .3); if (pp > 0) { circle(ctx, p[0], p[1], 20 * pp); fillStroke(ctx, '#fff', 8); if (i === n - 1 || i === hi) label(ctx, fmtV(vals[i]), p[0], p[1] - 58, 52, T, { scale: pp }); } });
  } else {
    const bw = Math.min(150, (x1 - x0) / n * .62);
    vals.forEach((v, i) => { const p = easeOut(clamp((lt - .15 - i * .1) / .7)); const h = (yB - Y(v)) * p; const x = X(i);
      ctx.save(); rrect(ctx, x - bw / 2, yB - h, bw, h, 18); ctx.fillStyle = i === hi ? T.accent : (T.dark ? T.accent2 : T.accent2); ctx.fill(); ctx.lineWidth = 6; ctx.strokeStyle = T.dark ? 'rgba(255,255,255,.35)' : INK; ctx.stroke(); ctx.restore();
      if (p > .6) label(ctx, fmtV(v), x, yB - h - 44, fit(ctx, fmtV(v), bw + 70, 46, 26), T, { alpha: clamp((p - .6) / .4), sw: 8 }); });
  }
  labs.slice(0, n).forEach((l, i) => label(ctx, String(l).slice(0, 12), X(i), yB + 54, fit(ctx, String(l).slice(0, 12), 130, 36, 20), T, { alpha: fade(lt, .2 + i * .05), sw: 6 }));
};

function rowCards(ctx, sc, lt, d, t, T, mode) {
  const items = (sc.items || []).slice(0, 4), n = items.length; if (!n) return;
  const top = sc.title ? 400 : 270, avail = 1210 - top, gap = mode === 'flow' ? 84 : 36;
  const h = Math.min(mode === 'flow' ? 220 : 210, (avail - gap * (n - 1)) / n), w = 880;
  if (sc.title) label(ctx, sc.title, 540, 310, fit(ctx, sc.title, 880, 76, 40), T, { scale: pop(lt, 0, .4) });
  const span = Math.max(1.2, d * .75);
  items.forEach((it, i) => {
    const at = .15 + i / n * span, p = pop(lt, at, .45), cy = top + h / 2 + i * (h + gap); if (p <= 0) return;
    const ox = (1 - easeOut(clamp((lt - at) / .45))) * 260;
    ctx.save(); ctx.translate(ox, 0);
    card(ctx, 540, cy, w, h, T, { scale: .85 + .15 * Math.min(1, p), alpha: clamp(p * 1.6), r: 40 });
    const lx = 540 - w / 2 + 110;
    if (mode === 'timeline') { circle(ctx, lx, cy, 62); fillStroke(ctx, T.accent, 7); const wh = String(it.when || i + 1); text(ctx, wh, lx, cy + 2, fit(ctx, wh, 110, 40, 22), INK, INK, 0, 'Poppins', 700); }
    else if (it.emoji) drawEmoji(ctx, it.emoji, lx, cy, Math.min(h * .72, 130));
    else { circle(ctx, lx, cy, 50); fillStroke(ctx, T.accent, 7); text(ctx, String(i + 1), lx, cy + 3, 56, INK, INK, 0, 'Poppins', 700); }
    const tx = lx + 100, tw = w - 110 - 100 - 40; const size0 = Math.min(58, h * .32);
    let lines = wrapLines(ctx, it.text || '', tw, size0); let sz = size0; while (lines.length > 2 && sz > 30) { sz -= 4; lines = wrapLines(ctx, it.text || '', tw, sz); }
    lines.slice(0, 3).forEach((l, j) => text(ctx, l, tx, cy + (j - (lines.length - 1) / 2) * sz * 1.18, sz, T.cardInk, T.cardInk, 0, 'Poppins', 700, 'left'));
    if (mode === 'timeline' && it.emoji) drawEmoji(ctx, it.emoji, 540 + w / 2 - 70, cy, 90);
    ctx.restore();
    if (mode === 'flow' && i < n - 1) { const ap = clamp((lt - at - .35) / .35); if (ap > 0) { const y0 = cy + h / 2 + 8, y1 = y0 + (gap - 16) * ap; ctx.save(); ctx.strokeStyle = T.accent; ctx.fillStyle = T.accent; ctx.lineWidth = 14; ctx.lineCap = 'round'; ctx.beginPath(); ctx.moveTo(540, y0); ctx.lineTo(540, y1 - 6); ctx.stroke(); if (ap > .8) { ctx.beginPath(); ctx.moveTo(512, y1 - 16); ctx.lineTo(568, y1 - 16); ctx.lineTo(540, y1 + 8); ctx.closePath(); ctx.fill(); } ctx.restore(); } }
  });
}
SCENES.list = (ctx, sc, lt, d, t, T) => { scenery(ctx, T, sc.scenery, t); rowCards(ctx, sc, lt, d, t, T, 'list'); };
SCENES.flow = (ctx, sc, lt, d, t, T) => { scenery(ctx, T, sc.scenery, t); rowCards(ctx, sc, lt, d, t, T, 'flow'); };
SCENES.timeline = (ctx, sc, lt, d, t, T) => { scenery(ctx, T, sc.scenery, t); rowCards(ctx, sc, lt, d, t, T, 'timeline'); };

SCENES.title = (ctx, sc, lt, d, t, T, idx) => {
  scenery(ctx, T, sc.scenery, t);
  const raw = E(sc.text, ''), toks = raw.split(/\s+/).filter(Boolean).map(w => ({ w: w.replace(/\*/g, ''), hl: /^\*|\*$/.test(w) }));
  const maxW = 860, maxH = sc.emoji ? 520 : 700; let size = 150, lines;
  for (; size >= 60; size -= 6) { lines = []; let cur = []; ctx.font = `700 ${size}px Poppins`;
    for (const k of toks) { const test = [...cur, k].map(x => x.w).join(' '); if (ctx.measureText(test).width > maxW && cur.length) { lines.push(cur); cur = [k]; } else cur.push(k); } if (cur.length) lines.push(cur);
    if (lines.length * size * 1.18 <= maxH && Math.max(...lines.map(l => ctx.measureText(l.map(x => x.w).join(' ')).width)) <= maxW) break; }
  const lh = size * 1.18, blockH = lines.length * lh, extraTop = sc.emoji ? 250 : 0, extraBot = sc.sub ? 120 : 0;
  const yTop = Math.max(270, 760 - (extraTop + blockH + extraBot) / 2), y0 = yTop + extraTop + lh / 2; let wi = 0;
  if (sc.emoji) drawEmoji(ctx, sc.emoji, 540, yTop + 110, 220, { scale: pop(lt, .05, .5), rot: Math.sin(t * 2) * .07 });
  lines.forEach((ln, li) => {
    const full = ln.map(x => x.w).join(' '); ctx.font = `700 ${size}px Poppins`; const sp = ctx.measureText(' ').width; let x = 540 - ctx.measureText(full).width / 2;
    ln.forEach(k => { const w = ctx.measureText(k.w).width, p = pop(lt, .08 + wi * .14, .38); wi++;
      if (p > 0) { ctx.save(); ctx.translate(x + w / 2, y0 + li * lh); ctx.scale(p, p); text(ctx, k.w, 0, 0, size, k.hl ? T.accent : T.text, T.outline, size * .17, 'Poppins', 700); ctx.restore(); }
      x += w + sp; });
  });
  if (sc.sub) label(ctx, sc.sub, 540, y0 + (lines.length - 1) * lh + lh / 2 + 70, fit(ctx, sc.sub, 860, 56, 34), T, { alpha: fade(lt, .8, .4), sw: 9 });
};

const SCENE_TYPES = Object.keys(SCENES);

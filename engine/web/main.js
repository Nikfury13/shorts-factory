// ---------- compositor: scenes, transitions, captions, grade ----------
const canvas = document.getElementById('c'); canvas.width = W; canvas.height = H;
const out = canvas.getContext('2d');
const buf = document.createElement('canvas'); buf.width = W; buf.height = H; const bctx = buf.getContext('2d');
const SC = SPEC.scenes, WORDS = SPEC.words, TH = THEMES[SPEC.theme] || THEMES.bright;
const DUR = SPEC.duration, TOTAL_FRAMES = Math.round(DUR * FPS);

const grains = [];
for (let k = 0; k < 4; k++) { const g = document.createElement('canvas'); g.width = g.height = 256; const gc = g.getContext('2d'); const id = gc.createImageData(256, 256); const R = rng(k + 11); for (let i = 0; i < id.data.length; i += 4) { const v = 128 + (R() - .5) * 120; id.data[i] = id.data[i + 1] = id.data[i + 2] = v; id.data[i + 3] = 255; } gc.putImageData(id, 0, 0); grains.push(g); }

// captions: 1-2 word chunks (all lowercase, no punctuation)
const CHUNKS = (() => {
  const ch = []; let cur = null;
  WORDS.forEach((w, i) => {
    const prev = WORDS[i - 1];
    const brk = !cur || cur.words.length >= 2 || (cur.text + ' ' + w.w).length > 14 || /[.,?!;:]$/.test(prev ? prev.w : '') || (prev && prev.scene !== w.scene);
    if (brk) { cur = { words: [w], text: w.w, s: w.s, e: w.e }; ch.push(cur); } else { cur.words.push(w); cur.text += ' ' + w.w; cur.e = w.e; }
  });
  ch.forEach((c, i) => { const n = ch[i + 1]; c.e = n && n.s - c.e < .5 ? n.s : c.e + .25; });
  return ch;
})();
const capText = s => s.toLowerCase().replace(/[-–—]/g, ' ').replace(/[^\p{L}\p{N}% ]/gu, '').replace(/\s+/g, ' ').trim();
function drawCaption(ctx, t) {
  if (SPEC.captions === false) return;
  const c = CHUNKS.find(c => t >= c.s && t < c.e); if (!c) return;
  const k = clamp((t - c.s) / .1), sc = .82 + .18 * backOut(k), str = capText(c.text); if (!str) return;
  ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.translate(540, 1345); ctx.scale(sc, sc);
  const size = fit(ctx, str, 900, 76, 48);
  ctx.shadowColor = 'rgba(0,0,0,.55)'; ctx.shadowBlur = 18; ctx.shadowOffsetY = 5;
  text(ctx, str, 0, 0, size, '#fff', '#111', 14, 'Poppins', 700);
  ctx.shadowColor = 'transparent'; text(ctx, str, 0, 0, size, '#fff', '#111', 0, 'Poppins', 700);
  ctx.restore();
}
function renderScene(ctx, i, t) {
  const s = SC[i], lt = t - s.start, d = s.end - s.start;
  ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over'; ctx.filter = 'none';
  ctx.save();
  drawBG(ctx, TH, s, i, t, lt);
  // slow push-in + handheld drift (per scene)
  const p = clamp(lt / d), z = 1 + (s.push == null ? .05 : s.push) * p * (i % 2 ? -1 : 1) + (i % 2 ? .05 : 0);
  const dr = shake(t * .35, 4, 1, i);
  ctx.translate(540 + dr[0], 800 + dr[1]); ctx.scale(z, z); ctx.translate(-540, -800);
  const fn = SCENES[s.type] || SCENES.title;
  try { fn(ctx, s, lt, d, t, TH, i); } catch (e) { console.log('scene error', i, s.type, e.message); }
  ctx.restore();
}
function blit(src, dx, blur) {
  const n = blur > 2 ? 9 : 1; out.save(); out.setTransform(1, 0, 0, 1, 0, 0);
  for (let k = 0; k < n; k++) { const off = n > 1 ? (k / (n - 1) - .5) * blur : 0; out.globalAlpha = 1 / (k + 1); const x = dx + off; out.drawImage(src, x, 0); if (x > 0) out.drawImage(src, x - W, 0); if (x < 0) out.drawImage(src, x + W, 0); }
  out.restore();
}
function renderFrame(f) {
  const t = Math.min(f / FPS, DUR - 1e-3);
  let i = SC.findIndex(s => t >= s.start && t < s.end); if (i < 0) i = SC.length - 1;
  const s = SC[i], WT = .2, prev = SC[i - 1];
  out.setTransform(1, 0, 0, 1, 0, 0); out.globalAlpha = 1; out.fillStyle = '#000'; out.fillRect(0, 0, W, H);
  let dx = 0, blur = 0, zoom = 1, za = 1;
  if (i < SC.length - 1) {
    if (s.tr === 'whip' && t > s.end - WT) { const p = easeIn((t - (s.end - WT)) / WT); dx = -p * 420; blur = p * 260; }
    if (s.tr === 'zoom' && t > s.end - WT) { const p = easeIn((t - (s.end - WT)) / WT); zoom = 1 + p * .22; za = 1 - p * .5; }
  }
  if (prev && prev.tr === 'whip' && t < s.start + WT) { const p = 1 - easeOut((t - s.start) / WT); dx = p * 420; blur = p * 260; }
  if (prev && prev.tr === 'zoom' && t < s.start + WT) { const p = 1 - easeOut((t - s.start) / WT); zoom = 1 - p * .1; za = 1 - p * .6; }
  renderScene(bctx, i, t);
  if (zoom !== 1) { out.save(); out.globalAlpha = za; out.translate(540, 960); out.scale(zoom, zoom); out.translate(-540, -960); out.drawImage(buf, 0, 0); out.restore(); }
  else blit(buf, dx, blur);
  out.save(); out.setTransform(1, 0, 0, 1, 0, 0);
  const g = out.createRadialGradient(540, 900, 500, 540, 960, 1250); g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(1, 'rgba(10,5,20,.30)'); out.fillStyle = g; out.fillRect(0, 0, W, H);
  out.globalCompositeOperation = 'overlay'; out.globalAlpha = .06; const gr = grains[f % 4]; out.fillStyle = out.createPattern(gr, 'repeat'); out.translate((f * 37) % 256, (f * 91) % 256); out.fillRect(-256, -256, W + 512, H + 512);
  out.restore();
  drawCaption(out, t);
}
window.renderFrame = renderFrame; window.TOTAL_FRAMES = TOTAL_FRAMES; window.DUR = DUR;
window.grab = (q = .93) => canvas.toDataURL('image/jpeg', q);

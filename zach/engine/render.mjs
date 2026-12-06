// V4 native 1080x1920 renderer.
// Usage:
//   node render.mjs stills 0.5,3,7.2 out_dir
//   node render.mjs video out.mp4 [fps] [from] [to]
import { chromium } from 'playwright';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawn } from 'node:child_process';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const { getLaunchOptions } = require('../kit/browser.cjs');

const ROOT = path.dirname(fileURLToPath(import.meta.url));
const WIDTH = 1080;
const HEIGHT = 1920;
const types = { '.html': 'text/html', '.js': 'text/javascript', '.woff2': 'font/woff2', '.m4a': 'audio/mp4' };
const server = http.createServer((req, res) => {
  let requestPath;
  try { requestPath = decodeURIComponent((req.url || '/').split('?')[0]); }
  catch { res.writeHead(400); res.end('Bad request'); return; }
  const target = path.resolve(ROOT, `.${requestPath}`);
  if (target !== ROOT && !target.startsWith(`${ROOT}${path.sep}`)) { res.writeHead(403); res.end('Forbidden'); return; }
  fs.readFile(target, (err, data) => {
    if (err) { res.writeHead(404); res.end('Not found'); return; }
    res.writeHead(200, { 'content-type': types[path.extname(target)] || 'application/octet-stream' });
    res.end(data);
  });
});

let browser;
try {
  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(0, '127.0.0.1', resolve);
  });
  const port = server.address().port;
  const GL = process.env.GL === 'swiftshader'
    ? ['--use-angle=swiftshader', '--enable-unsafe-swiftshader']
    : ['--enable-gpu'];
  browser = await chromium.launch(await getLaunchOptions([...GL, '--ignore-gpu-blocklist']));
  const page = await browser.newPage({ viewport: { width: WIDTH, height: HEIGHT }, deviceScaleFactor: 1 });
  const pageErrors = [];
  page.on('console', msg => {
    if (msg.type() === 'error' || msg.type() === 'warning') console.log('[page]', msg.text());
  });
  page.on('pageerror', error => {
    pageErrors.push(error.message);
    console.error('[pageerror]', error.message);
  });
  await page.goto(`http://127.0.0.1:${port}/index.html?render=1`, { waitUntil: 'load' });
  await page.waitForFunction(() => window.renderAt && window.ready, null, { timeout: 60000 });
  await page.evaluate(() => window.ready);
  if (pageErrors.length) throw new Error(`Browser page reported ${pageErrors.length} error(s): ${pageErrors.join(' | ')}`);

  const shot = () => page.screenshot({ clip: { x: 0, y: 0, width: WIDTH, height: HEIGHT }, type: 'png' });
  const [mode, a, b, c, d] = process.argv.slice(2);
  if (mode === 'stills') {
    if (!a || !b) throw new Error('Usage: node render.mjs stills 0.5,3,7.2 out_dir');
    fs.mkdirSync(b, { recursive: true });
    for (const t of a.split(',').map(Number)) {
      if (!Number.isFinite(t) || t < 0) throw new Error(`Invalid still timestamp: ${t}`);
      const started = Date.now();
      await page.evaluate(time => window.renderAt(time), t);
      fs.writeFileSync(path.join(b, `t_${t.toFixed(2)}.png`), await shot());
      console.log('still', t, Date.now() - started, 'ms');
    }
  } else if (mode === 'video') {
    if (!a) throw new Error('Usage: node render.mjs video out.mp4 [fps] [from] [to]');
    const fps = Number(b || 30);
    const duration = await page.evaluate(() => window.DURATION);
    const from = Number(c || 0);
    const to = Math.min(d == null ? duration : Number(d), duration);
    if (!Number.isFinite(fps) || fps < 1 || fps > 60) throw new Error('FPS must be between 1 and 60.');
    if (!Number.isFinite(from) || !Number.isFinite(to) || from < 0 || to <= from) throw new Error(`Invalid render range ${from}–${to}.`);
    const firstFrame = Math.round(from * fps);
    const lastFrame = Math.floor(to * fps);
    const ff = spawn('ffmpeg', [
      '-y', '-hide_banner', '-v', 'error', '-f', 'image2pipe', '-framerate', String(fps), '-c:v', 'png', '-i', '-',
      '-an', '-c:v', 'libx264', '-preset', 'slow', '-crf', '17', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', a,
    ], { stdio: ['pipe', 'inherit', 'inherit'] });
    const started = Date.now();
    for (let frame = firstFrame; frame < lastFrame; frame++) {
      await page.evaluate(time => window.renderAt(time), frame / fps);
      const buffer = await shot();
      if (!ff.stdin.write(buffer)) await new Promise(resolve => ff.stdin.once('drain', resolve));
      if (frame % fps === 0) console.log(`frame ${frame}/${lastFrame} ${((Date.now() - started) / (frame - firstFrame + 1)).toFixed(2)} s/frame`);
    }
    ff.stdin.end();
    const exitCode = await new Promise((resolve, reject) => {
      ff.once('error', reject);
      ff.once('close', resolve);
    });
    if (exitCode !== 0) throw new Error(`ffmpeg exited with status ${exitCode}.`);
    console.log(`Rendered native ${WIDTH}x${HEIGHT} at ${fps} fps: ${a}`);
  } else {
    throw new Error('Mode must be "stills" or "video".');
  }
} catch (error) {
  console.error(`Render failed: ${error.stack || error.message}`);
  process.exitCode = 1;
} finally {
  if (browser) await browser.close().catch(() => {});
  if (server.listening) await new Promise(resolve => server.close(resolve));
}

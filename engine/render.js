// node engine/render.js <workdir> stills 1.5,4 | frames <from> <to> <out.mp4>
// <workdir> holds web/ (engine + data.js). Playwright is resolved from node_modules or NODE_PATH.
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const fs = require('fs'), path = require('path');
(async () => {
  const [work, mode, a, b, c] = process.argv.slice(2);
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined, args: ['--no-sandbox', '--allow-file-access-from-files', '--font-render-hinting=none', '--disable-lcd-text'] });
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
  page.on('console', m => console.log('[page]', m.text()));
  page.on('pageerror', e => console.log('[err]', e.message));
  await page.goto('file://' + path.resolve(work, 'web/index.html'));
  await page.evaluate(async () => { await document.fonts.load('700 40px Poppins'); await document.fonts.load('40px "Noto Color Emoji"'); await window.EMOJI_READY; });
  const total = await page.evaluate(() => window.TOTAL_FRAMES);
  if (mode === 'info') { console.log(JSON.stringify({ total })); }
  else if (mode === 'stills') {
    fs.mkdirSync(path.join(work, 'stills'), { recursive: true });
    for (const t of a.split(',').map(Number)) {
      const d = await page.evaluate(f => { renderFrame(f); return grab(.92); }, Math.round(t * 30));
      fs.writeFileSync(path.join(work, 'stills', `s_${t.toFixed(2)}.jpg`), Buffer.from(d.split(',')[1], 'base64'));
    }
  } else if (mode === 'frames') {
    const f0 = Number(a), f1 = Math.min(Number(b), total), outF = c;
    const ff = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', '30', '-c:v', 'mjpeg', '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', '-pix_fmt', 'yuv420p', '-r', '30', outF], { stdio: ['pipe', 'inherit', 'inherit'] });
    for (let f = f0; f < f1; f++) {
      const d = await page.evaluate(f => { renderFrame(f); return grab(.95); }, f);
      if (!ff.stdin.write(Buffer.from(d.split(',')[1], 'base64'))) await new Promise(r => ff.stdin.once('drain', r));
    }
    ff.stdin.end(); const code = await new Promise(r => ff.on('close', r)); if (code !== 0) process.exitCode = 1;
    console.log('rendered frames', f0, f1);
  }
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });

// Headless Chromium launch options for the renderer. On the GitHub runner Playwright's own Chromium is used
// (installed by the workflow). Set CHROME=/path/to/chrome to use a different browser.
const path = require('node:path');

async function getLaunchOptions(extraArgs = []) {
  const o = { headless: true, args: ['--no-sandbox', '--disable-setuid-sandbox', '--disable-dev-shm-usage', ...extraArgs] };
  if (process.env.CHROME) o.executablePath = path.resolve(process.env.CHROME);
  return o;
}

module.exports = { getLaunchOptions };

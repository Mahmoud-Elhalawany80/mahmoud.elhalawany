// Usage: node render.js scene.html out.mp4 [seconds=8] [fps=30] [width=1080] [height=1920]
// scene.html must define window.render(t) that draws the frame at time t (seconds).
const { chromium } = require('playwright');
const { execFileSync } = require('child_process');
const fs = require('fs'), path = require('path'), os = require('os');
(async () => {
  const [html, out, secs = 8, fps = 30, w = 1080, h = 1920] = process.argv.slice(2);
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'frames-'));
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: +w, height: +h } });
  await page.goto('file://' + path.resolve(html));
  await page.waitForFunction(() => typeof window.render === 'function');
  await page.evaluate(() => document.fonts && document.fonts.ready);
  const n = Math.round(secs * fps);
  for (let i = 0; i < n; i++) {
    await page.evaluate(t => window.render(t), i / fps);
    await page.screenshot({ path: path.join(dir, `f${String(i).padStart(5, '0')}.png`) });
  }
  await browser.close();
  execFileSync('ffmpeg', ['-loglevel', 'error', '-y', '-framerate', String(fps), '-i', path.join(dir, 'f%05d.png'),
    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', out], { stdio: 'inherit' });
  fs.rmSync(dir, { recursive: true, force: true });
  console.log('wrote', out, n, 'frames');
})();

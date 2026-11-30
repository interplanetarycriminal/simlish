#!/usr/bin/env node
// Render a built world's viewer in headless Chrome with software WebGL. Needs the network once for three@0.187.0.
//   node render.mjs <build dir> --out dir [--cameras a,b] [--frames 0,30] [--size 1280x720]
import { mkdirSync, writeFileSync } from 'node:fs';
import { resolve, join } from 'node:path';
import { serve, launch, open, screenshot, evaluate } from '../../fixtures/lib/cdp.mjs';

const argv = process.argv.slice(2);
const opt = (k, d) => { const i = argv.indexOf(`--${k}`); return i < 0 ? d : argv[i + 1]; };
if (!argv[0] || argv[0].startsWith('--')) { console.error('usage: render.mjs <build dir> --out dir [--cameras a,b] [--frames 0,30] [--size 1280x720]'); process.exit(3); }
const dir = resolve(argv[0]), out = resolve(opt('out', dir));
const [w, h] = opt('size', '1280x720').split('x').map(Number);
mkdirSync(out, { recursive: true });
const server = await serve(dir);
const base = `http://127.0.0.1:${server.address().port}/viewer.html`;
const chrome = await launch(undefined, { width: w, height: h, args: ['--disable-threaded-animation'] });
const report = { chrome: chrome.version, size: [w, h], shots: [] };
try {
  for (const cam of opt('cameras', 'orbit').split(',')) {
    for (const f of opt('frames', 'still').split(',')) {
      await open(chrome, `${base}?camera=${cam}${f === 'still' ? '' : `&frame=${f}`}`);
      const name = f === 'still' ? `${cam}.png` : `${cam}_${String(f).padStart(4, '0')}.png`;
      writeFileSync(join(out, name), await screenshot(chrome));
      report.shots.push({ file: name, camera: cam, frame: f, info: await evaluate(chrome, 'window.__info') });
    }
  }
  report.nodes = await evaluate(chrome, 'window.__nodes()');
} finally { await chrome.close(); server.close(); }
writeFileSync(join(out, 'render.json'), JSON.stringify(report, null, 1) + '\n');
console.log(`${report.shots.length} shots`);

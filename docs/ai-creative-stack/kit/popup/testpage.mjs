// Browser checks for the popup test: open a scene HTML, seek out of order, compare pixels and digests, sample colors.
//   node testpage.mjs <scene.html> <WxH> <out.json>
import { createHash } from 'node:crypto';
import { existsSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { basename, dirname, join, resolve } from 'node:path';
import { serve, launch, evaluate, open, screenshot, findChrome } from '../../fixtures/lib/cdp.mjs';

const [file, size, out] = process.argv.slice(2);
const [width, height] = size.split('x').map(Number);
const srv = await serve(dirname(resolve(file)));
const url = `http://127.0.0.1:${srv.address().port}/${basename(file)}`;
/** Ask Chrome to quit by itself. The shared close() kills it and then waits on locked profile files, which takes over a minute on a busy PC. */
async function quit(cdp, n = 1) {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms)), profile = join(tmpdir(), `fixture-chrome-${process.pid}-${n}`);
  await Promise.race([cdp.send('Browser.close').catch(() => {}), wait(3000)]);
  for (let i = 0; i < 12 && existsSync(profile); i++) { await wait(200); try { rmSync(profile, { recursive: true, force: true }); } catch { /* still locked; it is a temporary folder */ } }
}
const rec = { errors: [] };
const sha = (b) => createHash('sha256').update(b).digest('hex');
const session = async () => {
  const cdp = await launch(findChrome(), { width, height, args: ['--disable-threaded-animation'] });
  await cdp.send('Page.enable'); await cdp.send('Runtime.enable');
  await open(cdp, url, 'window.__ready === true || !!window.__error');
  const err = await evaluate(cdp, 'window.__error || null');
  if (err) rec.errors.push(err);
  return cdp;
};
const a = await session();
if (!rec.errors.length) {
  rec.api = await evaluate(a, "({ seek: typeof window.seek, duration: window.duration, frames: window.frames, scene: Object.keys(window.__scene).sort(), beats: window.__scene.beats.length })");
  const D = rec.api.duration, times = [0, 0.2, 0.45, 0.6, 0.8, 1].map((k) => k * D), first = {}, dig = {};
  const grab = async (cdp, t) => { await evaluate(cdp, `window.seek(${t})`); return { png: await screenshot(cdp), digest: await evaluate(cdp, 'window.__scene.digest()') }; };
  for (const t of times) { const s = await grab(a, t); first[t] = sha(s.png); dig[t] = s.digest; }
  rec.outOfOrder = [];
  for (const t of [times[4], times[0], times[5], times[2], times[2], times[1]]) { const s = await grab(a, t); rec.outOfOrder.push(sha(s.png) === first[t] && s.digest === dig[t]); }
  rec.distinct = new Set(Object.values(first)).size;
  // how many pixels differ from the corner tone, at the closed and open times
  const count = (cdp) => evaluate(cdp, `(() => { const c = document.getElementById('c'), k = document.createElement('canvas'); k.width = 96; k.height = 64; const g = k.getContext('2d'); g.drawImage(c, 0, 0, 96, 64); const d = g.getImageData(0, 0, 96, 64).data; let n = 0, hues = new Set(); for (let i = 0; i < d.length; i += 4) { const m = Math.max(d[i], d[i+1], d[i+2]), l = Math.min(d[i], d[i+1], d[i+2]); if (m - l > 60) { n++; } hues.add((d[i] >> 5) * 64 + (d[i+1] >> 5) * 8 + (d[i+2] >> 5)); } return { vivid: n / (96 * 64), tones: hues.size }; })()`);
  await evaluate(a, 'window.seek(0)'); rec.closed = await count(a);
  await evaluate(a, `window.seek(${D})`); rec.open = await count(a);
  await quit(a, 1);
  const b = await session(); rec.fresh = [];
  for (const t of [times[3], times[5]]) { const s = await grab(b, t); rec.fresh.push(sha(s.png) === first[t]); }
  await quit(b, 2);
} else await quit(a, 1);
srv.close();
writeFileSync(out, JSON.stringify(rec, null, 1) + '\n');
process.exit(0);

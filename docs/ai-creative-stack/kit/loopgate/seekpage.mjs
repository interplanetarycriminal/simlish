// Capture a seekable page for loopgate: in order, in a shuffled order, and again after a fresh load.
//   node seekpage.mjs <page.html|url> --out dir [--fps 24] [--frames N] [--duration s] [--size 640x360] [--alpha] [--probe 12] [--seed 7]
// Writes dir/f00000.png ... and dir/seek.json. Exit 0 on capture, 3 on bad input. The verdict is loopgate's.
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { basename, dirname, join, resolve } from 'node:path';
import { findChrome, serve, launch, evaluate } from '../../fixtures/lib/cdp.mjs';

const o = { fps: 24, size: '640x360', probe: 12, seed: 7 }, rest = [];
for (let i = 2; i < process.argv.length; i++) { const a = process.argv[i]; if (a === '--alpha') o.alpha = true; else if (a.startsWith('--')) o[a.slice(2)] = process.argv[++i]; else rest.push(a); }
const input = rest[0];
const die = (m) => { console.error(m); process.exit(3); };
if (!input || !o.out) die('usage: seekpage.mjs <page> --out dir');
const [width, height] = o.size.split('x').map(Number), fps = Number(o.fps);
if (!(width > 0 && height > 0 && fps > 0)) die('bad --size or --fps');
mkdirSync(o.out, { recursive: true });

let server = null, url = input;
if (!/^https?:/i.test(input)) {
  const file = resolve(input);
  if (!existsSync(file)) die(`page not found: ${input}`);
  server = await serve(dirname(file));
  url = `http://127.0.0.1:${server.address().port}/${encodeURIComponent(basename(file))}`;
}

const INSTALL = `(() => {
  const s = window.__scene;
  const fn = typeof window.seek === 'function' ? (t) => window.seek(t) : s && typeof s.seek === 'function' ? (t) => s.seek(t) : s && typeof s.setTime === 'function' ? (t) => s.setTime(t) : null;
  window.__lg = fn;
  return { seek: typeof window.seek === 'function' ? 'window.seek' : s && s.seek ? '__scene.seek' : s && s.setTime ? '__scene.setTime' : null,
    duration: typeof window.duration === 'number' ? window.duration : s && typeof s.duration === 'number' ? s.duration : null, digest: !!(s && s.digest) };
})()`;

/** Ask Chrome to quit by itself. The shared close() kills it and then waits on locked profile files, which takes over a minute on a busy PC. */
async function quit(cdp, n = 1) {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms)), profile = join(tmpdir(), `fixture-chrome-${process.pid}-${n}`);
  await Promise.race([cdp.send('Browser.close').catch(() => {}), wait(3000)]);
  for (let i = 0; i < 12 && existsSync(profile); i++) { await wait(200); try { rmSync(profile, { recursive: true, force: true }); } catch { /* still locked; it is a temporary folder */ } }
}
async function load(cdp) {
  await cdp.send('Page.navigate', { url: 'about:blank' });
  for (let i = 0; i < 100 && (await evaluate(cdp, 'location.href').catch(() => '')) !== 'about:blank'; i++) await new Promise((r) => setTimeout(r, 50));
  await cdp.send('Page.navigate', { url });
  let ready = false;
  for (let i = 0; i < 600 && !ready; i++) { ready = await evaluate(cdp, "location.href !== 'about:blank' && document.readyState === 'complete' && window.__ready !== false").catch(() => false); if (!ready) await new Promise((r) => setTimeout(r, 100)); }
  if (!ready) throw new Error('page never became ready');
  await evaluate(cdp, 'document.fonts ? document.fonts.ready.then(() => true) : true');
  return evaluate(cdp, INSTALL);
}
async function shot(cdp, t) {
  await evaluate(cdp, `Promise.resolve(window.__lg(${t})).then(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))))`);
  // Wait until two captures agree, so a slow compositor is not mistaken for a nondeterministic page. A page that
  // never settles returns its last capture.
  let data = null, settle = 0;
  for (let k = 0; k < 5; k++) { const d = (await cdp.send('Page.captureScreenshot', { format: 'png', fromSurface: true })).data; if (d === data) break; data = d; settle++; await evaluate(cdp, 'new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))'); }
  const buf = Buffer.from(data, 'base64');
  return { buf, sha: createHash('sha256').update(buf).digest('hex'), settle };
}

let cdp = null;
try {
  cdp = await launch(findChrome(), { width, height, args: ['--disable-threaded-animation'] });
  if (o.alpha) await cdp.send('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
  const info = await load(cdp);
  if (!info.seek) { writeFileSync(join(o.out, 'seek.json'), JSON.stringify({ seek: null, note: 'the page exposes no seek function' }, null, 1) + String.fromCharCode(10)); await quit(cdp); process.exit(0); }
  const duration = Number(o.duration ?? info.duration);
  const frames = o.frames ? Number(o.frames) : Math.round(duration * fps);
  if (!(frames > 1)) throw new Error('the page has no duration: pass --frames or --duration');
  const pad = (n) => String(n).padStart(5, '0'), hashes = [], digests = [];
  for (let i = 0; i < frames; i++) { const s = await shot(cdp, i / fps); writeFileSync(join(o.out, `f${pad(i)}.png`), s.buf); hashes.push(s.sha); }
  // probes spread over the film, visited in a seeded shuffle, each from a different predecessor
  let seed = Number(o.seed) >>> 0; const rnd = () => { seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0; return seed / 4294967296; };
  const n = Math.min(Number(o.probe), frames), probes = [...new Set(Array.from({ length: n }, (_, i) => Math.round(i * (frames - 1) / Math.max(1, n - 1))))];
  const order = probes.slice(); for (let i = order.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [order[i], order[j]] = [order[j], order[i]]; }
  const shuffled = []; for (const i of order) { const s = await shot(cdp, i / fps); shuffled.push({ frame: i, same: s.sha === hashes[i] }); if (info.digest) digests.push(await evaluate(cdp, 'String(window.__scene.digest())')); }
  // the same page loaded again from scratch, probed in the reverse of the shuffle
  await load(cdp);
  const fresh = [];
  for (const i of order.slice().reverse()) { const s = await shot(cdp, i / fps); fresh.push({ frame: i, same: s.sha === hashes[i] }); }
  writeFileSync(join(o.out, 'seek.json'), JSON.stringify({ seek: info.seek, duration, declaredDuration: info.duration, fps, frames, width, height, unique: new Set(hashes).size, shuffled, fresh }, null, 1) + '\n');
} catch (e) { console.error(String((e && (e.stack || e.message)) || e || 'unknown error')); if (cdp) await quit(cdp); process.exit(3); }
await quit(cdp);
process.exit(0);

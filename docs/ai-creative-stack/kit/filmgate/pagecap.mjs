// Measure a seekable page for filmgate: pictures, subject masks, projected bounds, pose numbers and state, at given times.
//   node pagecap.mjs job.json out.json
// job: { root, file, query, size:[w,h], ready, inject, patch:[{file,find,replace}], outDir, times:[{t, frame, shot, masks:[ids], bounds:[ids], exprs:[..]}], poses:{id:[t...]} }
// Files are served from `root`; patches change the served text in memory only. Exit 0 on capture, 3 on bad input.
import { createServer } from 'node:http';
import { existsSync, readFileSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { extname, join, resolve, sep } from 'node:path';
import { findChrome, launch, evaluate } from '../../fixtures/lib/cdp.mjs';

const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.glb': 'model/gltf-binary', '.bin': 'application/octet-stream', '.woff2': 'font/woff2' };
const die = (m) => { console.error(m); process.exit(3); };
const job = JSON.parse(readFileSync(process.argv[2], 'utf8'));
const root = resolve(job.root);
if (!existsSync(join(root, job.file))) die(`page not found: ${job.file}`);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const patched = {};
for (const p of job.patch || []) {
  const f = join(root, p.file);
  if (!existsSync(f)) die(`patch file not found: ${p.file}`);
  const body = patched[resolve(f)] ?? readFileSync(f, 'utf8');
  if (body.split(p.find).length !== 2) die(`patch text must occur exactly once in ${p.file}`);
  patched[resolve(f)] = body.replace(p.find, () => p.replace);
}

/** One server for the folder, also used by `--serve` so another tool can open the unpatched page by URL. */
function serveRoot(patches) {
  const server = createServer((req, res) => {
    const path = decodeURIComponent(new URL(req.url, 'http://x').pathname);
    const file = resolve(root, '.' + path);
    if (!(file + sep).startsWith(root + sep) || !existsSync(file) || !statSync(file).isFile()) { res.writeHead(404); return res.end(); }
    res.writeHead(200, { 'content-type': TYPES[extname(file)] || 'application/octet-stream', 'cache-control': 'no-store' });
    res.end(patches[file] ?? readFileSync(file));
  });
  return new Promise((ok) => server.listen(0, '127.0.0.1', () => ok(server)));
}

if (process.argv[3] === '--serve') {
  const server = await serveRoot({});
  console.log(`http://127.0.0.1:${server.address().port}/${job.file}${job.query || ''}`);
  process.stdin.resume();
  process.stdin.on('end', () => process.exit(0));
} else {
  const server = await serveRoot(patched);
  const url = `http://127.0.0.1:${server.address().port}/${job.file}${job.query || ''}`;
  const [width, height] = job.size;
  const out = { chrome: null, hooks: null, duration: null, times: {}, poses: {}, errors: [] };
  let cdp = null;
  const call = (expr) => evaluate(cdp, expr);
  const raf = () => call('new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))');
  async function picture(file) {
    await raf();
    let data = null;
    for (let k = 0; k < 5; k++) { const d = (await cdp.send('Page.captureScreenshot', { format: 'png', fromSurface: true })).data; if (d === data) break; data = d; await raf(); }
    writeFileSync(join(job.outDir, file), Buffer.from(data, 'base64'));
    return file;
  }
  try {
    cdp = await launch(findChrome(), { width, height, args: ['--disable-threaded-animation'] });
    out.chrome = cdp.version;
    await cdp.send('Page.enable');
    await cdp.send('Page.addScriptToEvaluateOnNewDocument', { source: "window.__fgErrors=[];addEventListener('error',e=>window.__fgErrors.push(String(e.message)));addEventListener('unhandledrejection',e=>window.__fgErrors.push(String(e.reason&&e.reason.message||e.reason)))" });
    await cdp.send('Page.navigate', { url });
    const ready = job.ready || 'window.__ready === true || (window.__ready === undefined && document.readyState === "complete")';
    let ok = false;
    for (let i = 0; i < 900 && !ok; i++) { ok = await call(`location.href !== 'about:blank' && Boolean(${ready})`).catch(() => false); if (!ok) await sleep(100); }
    if (!ok) throw new Error('page never became ready: ' + JSON.stringify(await call('window.__fgErrors').catch(() => [])));
    await call('document.fonts ? document.fonts.ready.then(() => true) : true');
    if (job.inject) await call(readFileSync(job.inject, 'utf8') + '\n;true');
    out.hooks = await call(`(() => { const s = window.__scene; window.__fg = typeof window.seek === 'function' ? (t) => window.seek(t) : s && typeof s.seek === 'function' ? (t) => s.seek(t) : s && typeof s.setTime === 'function' ? (t) => s.setTime(t) : null;
      return { seek: !!window.__fg, mask: typeof window.__mask === 'function', bounds: typeof window.__bounds === 'function', pose: typeof window.__pose === 'function' }; })()`);
    out.duration = await call("typeof window.duration === 'number' ? window.duration : window.__scene && typeof window.__scene.duration === 'number' ? window.__scene.duration : null");
    if (!out.hooks.seek) throw new Error('the page has no seek function (window.seek or window.__scene.seek)');
    for (const j of job.times) {
      const r = (out.times[j.frame] = { t: j.t });
      // A hook that sets __maskSeeks poses the scene itself from the time it is given, so the full picture need not be drawn.
      const needSeek = j.shot || (j.bounds || []).length || (j.exprs || []).length || ((j.masks || []).length && !(await call('window.__maskSeeks === true')));
      if (needSeek) await call(`Promise.resolve(window.__fg(${j.t})).then(() => true)`);
      if (j.shot) r.shot = await picture(`s${String(j.frame).padStart(6, '0')}.png`);
      for (const id of j.bounds || []) (r.bounds ||= {})[id] = out.hooks.bounds ? await call(`Promise.resolve(window.__bounds(${JSON.stringify(id)}))`) : null;
      for (const [k, e] of (j.exprs || []).entries()) (r.exprs ||= {})[e] = await call(`(async () => { try { return await (${e}); } catch (x) { return { error: String(x) }; } })()`);
      if (out.hooks.mask && (j.masks || []).length) {
        for (const id of j.masks) {
          const got = await call(`Promise.resolve(window.__mask(${JSON.stringify(id)}, ${j.t})).then((v) => v !== false)`);
          (r.masks ||= {})[id] = got ? await picture(`m${String(j.frame).padStart(6, '0')}-${id}.png`) : null;
        }
        await call('Promise.resolve(window.__mask(null)).then(() => true)');
      }
    }
    if (out.hooks.pose) for (const [id, ts] of Object.entries(job.poses || {})) out.poses[id] = await call(`Promise.all(${JSON.stringify(ts)}.map((t) => window.__pose(${JSON.stringify(id)}, t)))`);
    out.errors = await call('window.__fgErrors');
    writeFileSync(process.argv[3], JSON.stringify(out));
  } catch (e) { console.error(String((e && (e.stack || e.message)) || e)); process.exitCode = 3; }
  if (cdp) {
    const profile = join(tmpdir(), `fixture-chrome-${process.pid}-1`);
    await Promise.race([cdp.send('Browser.close').catch(() => {}), sleep(3000)]);
    for (let i = 0; i < 12 && existsSync(profile); i++) { await sleep(200); try { rmSync(profile, { recursive: true, force: true }); } catch { /* still locked; a temporary folder */ } }
  }
  server.close();
  process.exit(process.exitCode || 0);
}

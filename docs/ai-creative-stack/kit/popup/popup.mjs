#!/usr/bin/env node
// popup: pop-up paper worlds from fold kinematics. Node 22+, no npm dependencies.
//
//   node popup.mjs check  <spec.json> [--json report.json] [--step 1] [--clear-from 30] [--poses poses.json]
//   node popup.mjs poses  <spec.json> --angles 0,45,90,180 [--out poses.json]
//   node popup.mjs poses  <spec.json> --times 0,4.5,6.5 [--out poses.json]     at film times, with the hand-pulled tabs
//   node popup.mjs html   <spec.json> [--out scene.html]       seekable Three.js scene (window.seek, window.duration)
//   node popup.mjs glb    <spec.json> [--out scene.glb]        fold baked as rigid node animation (needs Chrome for textures)
//   node popup.mjs svg    <spec.json> [--out pattern.svg]      printable cut-and-fold pattern, not verified for fabrication
//   node popup.mjs still  <spec.json> [--out still.png] [--time 6.3] [--passes 96] [--size 1200x800]
//   node popup.mjs film   <spec.json> [--out film.mp4]         through kit/framecap
//   node popup.mjs make   <scene.mjs> [--out spec.json]        run a scene module's buildSpec()
//
// Exit codes: 0 pass, 1 a check failed, 2 a required check is unknown, 3 bad input.
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { compile, solve, solveAnchored, moveTabs, at, SpecError, LockError } from './core.mjs';
import { check } from './check.mjs';
import { filmOf, stageAt } from './stage.mjs';
import { buildHtml, THREE_URL } from './bundle.mjs';
import { buildGlb, buildPattern, packAtlas } from './export.mjs';
import { findChrome, serve, launch, evaluate, open, screenshot } from '../../fixtures/lib/cdp.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
class InputError extends Error {}

function args(argv) {
  const o = { _: [] };
  for (let i = 0; i < argv.length; i++) {
    if (argv[i].startsWith('--')) { const k = argv[i].slice(2); if (i + 1 < argv.length && !argv[i + 1].startsWith('--')) o[k] = argv[++i]; else o[k] = true; }
    else o._.push(argv[i]);
  }
  return o;
}
function load(file) {
  if (!file || !existsSync(file)) throw new InputError(`spec not found: ${file}`);
  let raw; try { raw = JSON.parse(readFileSync(file, 'utf8')); } catch (e) { throw new InputError(`${file} is not JSON: ${e.message}`); }
  const K = compile(raw);
  const artFile = raw.art ? resolve(dirname(resolve(file)), raw.art) : null;
  if (artFile && !existsSync(artFile)) throw new InputError(`art module not found: ${raw.art}`);
  return { raw, K, artFile };
}
const outPath = (o, def) => { const p = resolve(o.out || join('out', def)); mkdirSync(dirname(p), { recursive: true }); return p; };
const writeJson = (p, v) => { mkdirSync(dirname(resolve(p)), { recursive: true }); writeFileSync(p, JSON.stringify(v, null, 1) + '\n'); };

export function report(r) {
  for (const [k, v] of Object.entries(r.checks)) console.log(`${v.status.padEnd(8)}${k.padEnd(16)}${v.detail}`);
  console.log(`${r.verdict}${r.spec ? `  ${r.spec}` : ''}`);
  return { PASS: 0, FAIL: 1, UNKNOWN: 2 }[r.verdict];
}

/** Poses for other tools: outline points of every panel in the book frame, per angle, or per film time with the tabs where the film has them. */
export function poses(K, angles, anchored = false, times = null) {
  const rec = { tool: 'popup', units: 'mm', anchored, angles: [] };
  for (const st of times ? times.map((t) => stageAt(K.spec, t)) : angles.map((deg) => ({ deg }))) {
    const deg = st.deg, s = anchored ? solveAnchored(K, deg) : solve(K, deg);
    if (times) moveTabs(K, s.frames, st.tabs);
    rec.angles.push({ ...(times ? { t: st.t } : {}), deg, panels: Object.fromEntries(Object.values(K.panels).map((P) => [P.id, P.outline.map((p) => at(s.frames[P.id], p[0], p[1]))])), hinges: s.hinges.map((h) => ({ id: h.id, kind: h.kind, panels: h.panels, angle: h.angle })), creases: Object.fromEntries(Object.entries(s.creases).map(([k, c]) => [k, { O: c.O, d: c.d, theta: c.theta }])), straps: s.straps.map((q) => ({ id: q.id, chord: q.chord, slide: q.slide, turn: q.turn, anchor: q.anchor, slot: q.slot, pin: q.pin })) });
  }
  rec.outlines = Object.fromEntries(Object.values(K.panels).map((P) => [P.id, P.outline]));
  return rec;
}

/** Turn a poses file into a pose source for check(): affine interpolation over each recorded outline, per angle. */
function posesSource(K, rec) {
  const by = new Map(rec.angles.map((a) => [a.deg, a.panels]));
  const basis = {};
  for (const P of Object.values(K.panels)) { // three well-spread outline points define the panel's affine map
    let best = [0, 1, 2, 0];
    for (let i = 0; i < P.outline.length; i++) for (let j = i + 1; j < P.outline.length; j++) for (let k = j + 1; k < P.outline.length; k += Math.max(1, Math.floor(P.outline.length / 24))) {
      const [a, b, c] = [P.outline[i], P.outline[j], P.outline[k]], s = Math.abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]));
      if (s > best[3]) best = [i, j, k, s];
    }
    basis[P.id] = best.slice(0, 3);
  }
  const index = {};
  for (const P of Object.values(K.panels)) index[P.id] = new Map(P.outline.map((p, i) => [p.join(','), i]));
  return (deg, id, p) => {
    let deg2 = deg; if (!by.has(deg)) { const ks = [...by.keys()]; deg2 = ks.reduce((m, v) => (Math.abs(v - deg) < Math.abs(m - deg) ? v : m)); if (Math.abs(deg2 - deg) > 1e-6) throw new InputError(`poses file has no angle ${deg}`); }
    const w = by.get(deg2)[id]; if (!w) throw new InputError(`poses file has no panel ${id}`);
    const i = index[id].get(p.join(',')); if (i !== undefined) return w[i];
    const [a, b, c] = basis[id], A = K.panels[id].outline[a], B = K.panels[id].outline[b], C = K.panels[id].outline[c];
    const d = (B[0] - A[0]) * (C[1] - A[1]) - (B[1] - A[1]) * (C[0] - A[0]);
    const u = ((p[0] - A[0]) * (C[1] - A[1]) - (p[1] - A[1]) * (C[0] - A[0])) / d, v = ((B[0] - A[0]) * (p[1] - A[1]) - (B[1] - A[1]) * (p[0] - A[0])) / d;
    return [0, 1, 2].map((k) => w[a][k] + u * (w[b][k] - w[a][k]) + v * (w[c][k] - w[a][k]));
  };
}

// ---------------------------------------------------------------- browser work (software WebGL)
/** Ask Chrome to quit by itself. The shared close() kills it and then waits on locked profile files, which takes over a minute on a busy PC. */
async function quit(cdp, n = 1) {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms)), profile = join(tmpdir(), `fixture-chrome-${process.pid}-${n}`);
  await Promise.race([cdp.send('Browser.close').catch(() => {}), wait(3000)]);
  for (let i = 0; i < 12 && existsSync(profile); i++) { await wait(200); try { rmSync(profile, { recursive: true, force: true }); } catch { /* still locked; it is a temporary folder */ } }
}
async function withPage(html, size, fn, query = '') {
  const tmp = join(HERE, 'out', `.tmp-${process.pid}`);
  mkdirSync(tmp, { recursive: true });
  writeFileSync(join(tmp, 'scene.html'), html);
  const srv = await serve(tmp), cdp = await launch(findChrome(), { width: size[0], height: size[1], args: ['--disable-threaded-animation'] });
  try {
    await cdp.send('Page.enable'); await cdp.send('Runtime.enable');
    await open(cdp, `http://127.0.0.1:${srv.address().port}/scene.html?render=1${query}`, 'window.__ready === true || !!window.__error');
    const err = await evaluate(cdp, 'window.__error || null');
    if (err) throw new Error(`scene failed: ${err}`);
    return await fn(cdp);
  } finally { await quit(cdp); srv.close(); rmSync(tmp, { recursive: true, force: true }); }
}

/** Paint the texture atlas in Chrome from the SVG art. Returns a JPEG buffer. */
async function paintAtlas(K, artFile, layout, quality = 0.82) {
  const art = artFile ? await import(pathToFileURL(artFile).href) : {};
  const items = Object.values(K.panels).map((P) => { const c = layout.cells[P.id]; return { id: P.id, cell: c, outline: P.outline, markup: art.panelArt ? art.panelArt(P.id) : '' }; });
  const html = '<!doctype html><meta charset="utf-8"><title>atlas</title><body><script>window.__ready = true;</script>';
  const tmp = join(HERE, 'out', `.tmp-atlas-${process.pid}`);
  mkdirSync(tmp, { recursive: true }); writeFileSync(join(tmp, 'scene.html'), html);
  const srv = await serve(tmp), cdp = await launch(findChrome(), { width: 400, height: 300 });
  try {
    await open(cdp, `http://127.0.0.1:${srv.address().port}/scene.html`);
    await evaluate(cdp, `window.__cv = document.createElement('canvas'); __cv.width = __cv.height = ${layout.size}; window.__g = __cv.getContext('2d'); __g.fillStyle = '#e6dcc8'; __g.fillRect(0, 0, ${layout.size}, ${layout.size}); __g.fillStyle = '#e2d8c6'; __g.fillRect(0, 0, 6, 8); __g.fillStyle = '#f3ead8'; __g.fillRect(6, 0, 6, 8); true`);
    for (const it of items) {
      const xs = it.outline.map((p) => p[0]), ys = it.outline.map((p) => p[1]), b = [Math.min(...xs) - 0.6, Math.min(...ys) - 0.6, Math.max(...xs) + 0.6, Math.max(...ys) + 0.6], [x, y, w, h] = it.cell;
      const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="${b[0]} ${-b[3]} ${b[2] - b[0]} ${b[3] - b[1]}" preserveAspectRatio="none"><g transform="scale(1 -1)"><rect x="${b[0]}" y="${b[1]}" width="${b[2] - b[0]}" height="${b[3] - b[1]}" fill="#e2d8c6"/>${it.markup}</g></svg>`;
      await evaluate(cdp, `(async () => { const i = new Image(); i.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(${JSON.stringify(svg)}); await i.decode(); __g.drawImage(i, ${x}, ${y}, ${w}, ${h}); return true; })()`);
    }
    const url = await evaluate(cdp, `__cv.toDataURL('image/jpeg', ${quality})`);
    return Buffer.from(url.split(',')[1], 'base64');
  } finally { await quit(cdp); srv.close(); rmSync(tmp, { recursive: true, force: true }); }
}

async function main() {
  const o = args(process.argv.slice(2)), [cmd, file] = o._;
  if (!cmd || o.help) { console.log(readFileSync(fileURLToPath(import.meta.url), 'utf8').split('\n').slice(1, 16).map((l) => l.replace(/^\/\/ ?/, '')).join('\n')); return cmd ? 0 : 3; }
  if (cmd === 'make') {
    if (!file || !existsSync(file)) throw new InputError(`scene module not found: ${file}`);
    const m = await import(pathToFileURL(resolve(file)).href), spec = m.buildSpec();
    const p = resolve(o.out || file.replace(/\.mjs$/, '.json'));
    writeFileSync(p, JSON.stringify(spec) + '\n'); console.log(`wrote ${spec.mechanisms.length} mechanisms`); return 0;
  }
  if (!['check', 'poses', 'html', 'glb', 'svg', 'still', 'film'].includes(cmd)) throw new InputError(`unknown command ${cmd}`);
  const { raw, K, artFile } = load(file), film = filmOf(K.spec);
  const name = K.spec.name || 'popup';
  if (cmd === 'check') {
    const opts = {};
    if (o.step) opts.step = Number(o.step);
    if (o['clear-from']) opts.clearFrom = Number(o['clear-from']);
    if (o.poses) { const rec = JSON.parse(readFileSync(o.poses, 'utf8')); opts.poses = posesSource(K, rec); const ds = rec.angles.map((a) => a.deg); opts.step = opts.step || (ds.length > 1 ? ds[1] - ds[0] : 1); opts.tol = Number(o.tol || 1e-5); opts.tolHinge = Number(o.tol || 1e-5); }
    const r = check(K, opts);
    if (o.json) writeJson(o.json, r);
    return report(r);
  }
  if (cmd === 'poses') {
    const angles = String(o.angles || `0,${K.spec.open / 2},${K.spec.open}`).split(',').map(Number);
    const times = o.times ? String(o.times).split(',').map(Number) : null;
    const rec = poses(K, angles, !!o.anchored, times), p = outPath(o, `${name}.poses.json`);
    writeFileSync(p, JSON.stringify(rec) + '\n'); console.log(`${rec.angles.length} ${times ? 'times' : 'angles'}, ${Object.keys(rec.outlines).length} panels`); return 0;
  }
  if (cmd === 'html') { const p = outPath(o, `${name}.html`); writeFileSync(p, buildHtml(raw, artFile)); console.log(`wrote ${name} scene (${THREE_URL.split('/').slice(-3)[0]})`); return 0; }
  if (cmd === 'svg') {
    const art = artFile ? await import(pathToFileURL(artFile).href) : null;
    const r = buildPattern(K, art), p = outPath(o, `${name}.pattern.svg`);
    writeFileSync(p, r.svg); console.log(`${r.pieces} pieces on ${r.sheets} sheets, ${(r.svg.length / 1024).toFixed(0)} KB; not verified for fabrication${r.notes.length ? `; ${r.notes.join('; ')}` : ''}`); return 0;
  }
  if (cmd === 'glb') {
    const layout = packAtlas(K, Number(o.atlas || 1024)), jpeg = o['no-art'] ? null : await paintAtlas(K, artFile, layout, Number(o.quality || 0.82));
    const glb = buildGlb(K, jpeg ? { layout, jpeg } : null), p = outPath(o, `${name}.glb`);
    writeFileSync(p, glb); console.log(`${(glb.length / 1024).toFixed(0)} KB, atlas ${jpeg ? `${layout.size} px at ${layout.ppm.toFixed(2)} px/mm` : 'none'}`); return 0;
  }
  if (cmd === 'still') {
    const size = o.size ? o.size.split('x').map(Number) : film.size, t = Number(o.time ?? film.still), p = outPath(o, `${name}.png`);
    await withPage(buildHtml(raw, artFile), size, async (cdp) => { await evaluate(cdp, `window.seek(${t})`); writeFileSync(p, await screenshot(cdp)); }, `&passes=${Number(o.passes || 96)}`);
    console.log(`still at ${t} s, ${size.join(' x ')}`); return 0;
  }
  if (cmd === 'film') {
    const html = outPath({ out: o.html }, `${name}.html`), p = outPath(o, `${name}.mp4`);
    writeFileSync(html, buildHtml(raw, artFile));
    execFileSync(process.execPath, [join(HERE, '..', 'framecap', 'framecap.mjs'), html, '--duration', String(film.duration), '--fps', String(film.fps), '--size', film.size.join('x'), '--crf', String(o.crf || 22), '--out', p], { stdio: 'inherit' });
    return 0;
  }
  return 3;
}

if (process.argv[1] && pathToFileURL(resolve(process.argv[1])).href === import.meta.url) {
  main().then((c) => process.exit(c)).catch((e) => {
    if (e instanceof InputError || e instanceof SpecError) { console.error(`bad input: ${e.message}`); process.exit(3); }
    if (e instanceof LockError) { console.error(e.message); process.exit(1); }
    console.error(e.stack || e.message); process.exit(3);
  });
}

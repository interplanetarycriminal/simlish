// Thumbnails for the cabinet: our own renders of every study that can be drawn, as small WebP files.
//   node film/thumbs.mjs [--workers 8] [--timeout 90000] [--only id,id] [--missing]
// Chrome processes in parallel, software WebGL, a time limit per study. Renders at twice the size and
// averages in linear light, or at once the size when twice was too slow. No picture is ever faked.
import { mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { Browser, Timeout, serve } from '../lib/chrome.mjs';

const KIT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const UP = resolve(KIT, '../../library/glsl-studies/upstream');
const OUT = join(KIT, 'out', 'thumbs');
const arg = (name, d) => {
  const i = process.argv.indexOf(`--${name}`), v = process.argv[i + 1];
  return i < 0 ? d : v === undefined || v.startsWith('--') ? true : v;
};
const W = 176, H = 132, WORKERS = Number(arg('workers', 8)), LIMIT = Number(arg('timeout', 90000)), Q = Number(arg('quality', 0.9));
const nameOf = (id) => id.replace('/', '-').replace(/_.*/, '');       // animal-01

const index = JSON.parse(readFileSync(join(KIT, 'out', 'index.json'), 'utf8'));
const only = arg('only', '') ? String(arg('only')).split(',') : null;
mkdirSync(OUT, { recursive: true });
const file = join(OUT, 'thumbs.json');
let old = { list: {} };
try { old = JSON.parse(readFileSync(file, 'utf8')); } catch { /* first run */ }

// Host code for modules, when the hosts of this kit are present.
let hosts = null;
try { hosts = await import('../lib/hosts.mjs'); } catch { /* none yet */ }
const read = (f) => readFileSync(join(UP, f), 'utf8').replace(/\r\n/g, '\n');
const studies = index.list.map((s) => {
  if (s.kind !== 'module' || s.hosted === 'upstream' || !hosts?.host) return s;
  const h = hosts.host(s, { read });
  return h ? { ...s, hosted: 'kit', hostGlsl: h.glsl, recipe: h.recipe || s.recipe, defines: [...(s.defines || []), ...(h.defines || [])], defaults: { ...s.defaults, ...(h.defaults || {}) } } : s;
});
// What the browser needs to draw a hosted module: file names, checked to give the same text as lib/hosts.mjs.
const hostList = {};
for (const s of studies) if (s.hostGlsl) {
  const parts = ['hosts/_head.glsl', `hosts/${s.id.replace('/', '-')}.glsl`, 'hosts/_studio.glsl'];
  let same = false;
  try { same = parts.map((f) => readFileSync(join(KIT, f), 'utf8').replace(/\r\n/g, '\n')).join('\n') === s.hostGlsl; } catch { /* another layout */ }
  if (same) { const h = hosts.host(s, { read }); hostList[s.id] = { files: parts, defaults: h.defaults, uniforms: h.uniforms, recipe: h.recipe, defines: h.defines }; } else console.log(`${s.id}: the host is not in the expected files, so the page cannot draw it`);
}
const queue = studies.filter((s) => s.hosted && (!only || only.some((o) => s.id.startsWith(o))) && (!arg('missing', false) || old.list[s.id]?.status !== 'drawn'));

const page = `<!doctype html><meta charset="utf-8"><canvas id="c"></canvas><script type="module">
import { Stage, assembleStudy } from '/gallery.js';
const stage = new Stage(document.getElementById('c'));
const lin = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
const srgb = (v) => 255 * (v <= 0.0031308 ? 12.92 * v : 1.055 * v ** (1 / 2.4) - 0.055);
window.thumb = async ({ s, files, w, h, ss, q }) => {
  const r = await stage.load(assembleStudy(s, new Map(files)));
  if (!r.ok) return { error: r.log.slice(0, 160) };
  const { ms } = await stage.paint(s.defaults, w * ss, h * ss, { tileMs: 200 });
  const px = stage.pixels(), out = new ImageData(w, h);
  let L = 0, A = 0, B = 0, sum = 0, sq = 0;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const c = [0, 0, 0];
    for (let j = 0; j < ss; j++) for (let i = 0; i < ss; i++) for (let k = 0; k < 3; k++) c[k] += lin(px[((y * ss + j) * w * ss + x * ss + i) * 4 + k]) / (ss * ss);
    out.data.set([srgb(c[0]), srgb(c[1]), srgb(c[2]), 255], (y * w + x) * 4);
    // OKLab, weighted to the middle of the picture, where the subject is
    const g = Math.exp(-(((x / w - 0.5) / 0.28) ** 2 + ((y / h - 0.5) / 0.28) ** 2) / 2);
    const l = Math.cbrt(0.4122214708 * c[0] + 0.5363325363 * c[1] + 0.0514459 * c[2]), m = Math.cbrt(0.2119034982 * c[0] + 0.6806995451 * c[1] + 0.1073969566 * c[2]), n = Math.cbrt(0.0883024619 * c[0] + 0.2817188376 * c[1] + 0.6299787005 * c[2]);
    const light = 0.2104542553 * l + 0.793617785 * m - 0.0040720468 * n;
    L += g * light; sq += g * light * light; sum += g;
    A += g * (1.9779984951 * l - 2.428592205 * m + 0.4505937099 * n); B += g * (0.0259040371 * l + 0.7827717662 * m - 0.808675766 * n);
  }
  const c = new OffscreenCanvas(w, h); c.getContext('2d').putImageData(out, 0, 0);
  const u8 = new Uint8Array(await (await c.convertToBlob({ type: 'image/webp', quality: q })).arrayBuffer());
  let t = ''; for (const b of u8) t += String.fromCharCode(b);
  return { data: btoa(t), ms, lab: [L / sum, A / sum, B / sum], spread: Math.sqrt(Math.max(0, sq / sum - (L / sum) ** 2)) };
};
window.__ready = true;
</script>`;
const server = await serve({}, { '/thumb.html': page, '/gallery.js': readFileSync(join(KIT, 'gallery.js'), 'utf8') });
const filesOf = (s) => [...s.recipe, ...(s.collection === 'interfaces' ? ['interfaces/examples/receiver.vert.glsl', 'interfaces/examples/receiver.frag.glsl'] : [])];
const total = queue.length, results = {};
let done = 0;
const t0 = Date.now();

async function worker() {
  let b = null;
  while (queue.length) {
    const s = queue.shift();
    let r = null, error = null;
    for (const ss of [2, 1]) {
      const ms = ss === 2 ? LIMIT : LIMIT * 2;
      try {
        if (!b || b.dead) { b = await Browser.launch({ width: 320, height: 240 }); await b.open(`${server.url}/thumb.html`); }
        r = await b.call('(x) => thumb(x)', { s, files: filesOf(s).map((f) => [f, read(f)]), w: W, h: H, ss, q: Q }, ms);
        error = r.error || null;
        r.ss = ss;
        break;
      } catch (e) { error = e instanceof Timeout ? `over ${ms} ms` : e.message.slice(0, 120); r = null; b?.kill(); b = null; }
    }
    if (r && !error) {
      const f = `${nameOf(s.id)}.webp`;
      writeFileSync(join(OUT, f), Buffer.from(r.data, 'base64'));
      results[s.id] = { file: f, status: r.spread < 0.006 ? 'flat' : 'drawn', ms: Math.round(r.ms), samples: r.ss * r.ss, lab: r.lab.map((v) => +v.toFixed(3)), spread: +r.spread.toFixed(3) };
    } else results[s.id] = { status: 'not drawn', reason: error };
    done++;
    if (results[s.id].status !== 'drawn' || done % 20 === 0) console.log(`${done}/${total} ${Math.round((Date.now() - t0) / 1000)} s ${s.id} ${JSON.stringify(results[s.id])}`);
  }
  b?.kill();
}
await Promise.all(Array.from({ length: Math.min(WORKERS, queue.length) }, worker));
await server.close();

const list = only || arg('missing', false) ? { ...old.list, ...results } : results;
for (const f of readdirSync(OUT)) if (f.endsWith('.webp') && !Object.values(list).some((r) => r.file === f)) rmSync(join(OUT, f));
const bytes = Object.values(list).reduce((a, r) => a + (r.file ? statSync(join(OUT, r.file)).size : 0), 0);
const drawn = Object.values(list).filter((r) => r.status === 'drawn').length;
const lines = Object.keys(list).sort().map((k) => `${JSON.stringify(k)}: ${JSON.stringify(list[k])}`);
writeFileSync(file, `{\n"note": "Own renders by film/thumbs.mjs, software WebGL, default controls. lab is the mean OKLab color of the middle of the picture.",\n"commit": ${JSON.stringify(index.commit)},\n"size": [${W}, ${H}],\n"drawn": ${drawn},\n"bytes": ${bytes},\n"list": {\n${lines.join(',\n')}\n},\n"hosts": {\n${Object.keys(hostList).map((k) => `${JSON.stringify(k)}: ${JSON.stringify(hostList[k])}`).join(',\n')}\n}\n}\n`);
JSON.parse(readFileSync(file, 'utf8'));
console.log(`${drawn} of ${Object.keys(list).length} drawn, ${(bytes / 1e6).toFixed(2)} MB, ${Math.round((Date.now() - t0) / 1000)} s`);

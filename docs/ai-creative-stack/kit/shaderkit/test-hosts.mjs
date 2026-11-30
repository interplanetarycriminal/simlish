#!/usr/bin/env node
// Tests for the hosts, the baker, the three.js wrapper and upstream's common/wind.glsl. Writes out/hosts.json.
// Software WebGL only. The three.js page loads three@0.187.0 from jsDelivr.
import { writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { inflateSync } from 'node:zlib';
import { Browser, serve } from './lib/chrome.mjs';
import { KIT, openLibrary } from './lib/catalog.mjs';
import { assemble, hostSpec, loadHosts } from './lib/assemble.mjs';
import { HEAD, assembleHost, hosted, moduleOff, hostText } from './lib/hosts.mjs';
import { bake, seam } from './lib/bake.mjs';
import { declared, emit } from './lib/three.mjs';

await loadHosts();
const checks = [];
const check = (name, pass, detail) => { checks.push({ name, pass: !!pass, detail }); console.log(`${pass ? 'PASS' : 'FAIL'} ${name}: ${detail}`); };
const files = {};
const server = await serve({ '/kit/': KIT }, files);
const open = async () => { const b = await Browser.launch(); await b.open(`${server.url}/kit/host/host.html`, undefined, 120000); return b; };
const pixels = async (b, frag, w = 120, h = 90, uniforms = {}) => {
  const l = await b.call('(s) => sk.load(s)', { frag, uniforms }, 120000);
  if (!l.ok) throw new Error(l.log.slice(0, 300));
  return Buffer.from((await b.call('(s) => sk.bytes(s)', { w, h, tile: 30 }, 240000)).data, 'base64');
};
const changed = (a, b) => { let n = 0; for (let i = 0; i < a.length; i += 4) if (Math.max(Math.abs(a[i] - b[i]), Math.abs(a[i + 1] - b[i + 1]), Math.abs(a[i + 2] - b[i + 2])) > 6) n++; return n / (a.length / 4); };

// Independent PNG reader, so the baker is not checked with its own writer.
function readPng(buf) {
  let o = 8, w = 0, h = 0, bits = 0, type = 0; const parts = [];
  while (o < buf.length) {
    const n = buf.readUInt32BE(o), t = buf.toString('latin1', o + 4, o + 8), d = buf.subarray(o + 8, o + 8 + n);
    if (t === 'IHDR') { w = d.readUInt32BE(0); h = d.readUInt32BE(4); bits = d[8]; type = d[9]; } else if (t === 'IDAT') parts.push(d);
    o += 12 + n;
  }
  const raw = inflateSync(Buffer.concat(parts)), ch = type === 0 ? 1 : 3, bytes = bits / 8, row = w * ch * bytes + 1, out = new Float64Array(w * h * ch);
  for (let y = 0; y < h; y++) for (let i = 0; i < w * ch; i++) { const p = y * row + 1 + i * bytes; out[y * w * ch + i] = bits === 16 ? raw.readUInt16BE(p) : raw[p]; }
  return { w, h, ch, data: out };
}
/** Median angle in degrees between a normal PNG and the gradient of the height PNG it came with. */
function normalAngle(normalPng, heightPng, rec) {
  const n = readPng(normalPng), q = readPng(heightPng), span = rec.heightMax - rec.heightMin, a = [];
  const H = (x, y) => rec.heightMin + q.data[y * q.w + x] / 65535 * span;
  for (let y = 2; y < q.h - 2; y += 3) for (let x = 2; x < q.w - 2; x += 3) {
    const gx = (H(x + 1, y) - H(x - 1, y)) / (2 * rec.pixel[0]), gy = -(H(x, y + 1) - H(x, y - 1)) / (2 * rec.pixel[1]);   // row 0 is the top
    const l = Math.hypot(gx, gy, 1), v = [0, 1, 2].map((c) => n.data[(y * n.w + x) * 3 + c] / 127.5 - 1), m = Math.hypot(...v);
    a.push(Math.acos(Math.min(1, Math.max(-1, (-gx * v[0] - gy * v[1] + v[2]) / (l * m)))) * 180 / Math.PI);
  }
  return a.sort((x, y) => x - y)[Math.floor(a.length * 0.95)];
}

// 1. Every hosted module compiles and draws something, in four Chromes.
const ids = hosted(), queue = [...ids], bad = [], flat = [];
await Promise.all(Array.from({ length: 4 }, async () => {
  let b = await open();
  while (queue.length) {
    const id = queue.shift();
    try {
      const px = await pixels(b, assemble(id).source, 80, 60, { uLightAzimuth: 0, uOrbit: 0, uDebug: 0 });
      let s = 0, q = 0; for (let i = 0; i < px.length; i += 4) { s += px[i + 1]; q += px[i + 1] ** 2; }
      const n = px.length / 4, sd = Math.sqrt(q / n - (s / n) ** 2);
      if (sd < 6) flat.push(`${id} ${sd.toFixed(1)}`);
    } catch (e) { bad.push(`${id}: ${e.message.slice(0, 100)}`); b.kill(); b = await open(); }
  }
  b.kill();
}));
check('hosts compile and draw', !bad.length && !flat.length, bad.length || flat.length ? [...bad, ...flat].join('; ') : `${ids.length} original hosts at 80x60`);

const b = await open();
// 2. The picture depends on the module. Planted: a host that never calls it.
{
  const used = async (id, hostSource) => changed(await pixels(b, assembleHost(id, { hostSource })), await pixels(b, assembleHost(id, { hostSource, mutate: moduleOff(id) })));
  const clean = [];
  for (const id of ['sculpt/01_terrace', 'sculpt/07_knurl', 'sculpt/10_weave']) clean.push([id, await used(id)]);
  check('host uses its module: clean hosts pass', clean.every(([, v]) => v > 0.05), clean.map(([i, v]) => `${i} ${(v * 100).toFixed(0)}% of pixels`).join(', '));
  const fake = hostText('sculpt/07_knurl').replace('{ return knurl(vec2(atan(p.z, p.x) * HR, p.y), hostSpec()); }', '{ return Knurl(.01 * sin(80. * p.y), 0., 0., 0., 0., vec2(0), 0.); }');
  const v = await used('sculpt/07_knurl', fake);
  check('host uses its module: planted fake host is caught', fake !== hostText('sculpt/07_knurl') && v <= 0.05, `${(v * 100).toFixed(1)}% of pixels depend on the module, limit 5%`);
}
// 3. Baking: normals agree with heights, decoded heights agree with floats, seams are measured.
{
  const r = await bake(b, 'sculpt/20_wrinkle', { size: 160 }), k = await bake(b, 'sculpt/07_knurl', { size: 160 }), mud = await bake(b, 'sculpt/04_mudcrack', { size: 128 });
  const ang = normalAngle(r.normal, r.height16, r.record);
  check('bake: normal map agrees with the height PNG', ang < 3, `95% of pixels within ${ang.toFixed(2)} degrees, limit 3`);
  const img = { ...r.raw, nrm: Uint8Array.from(r.raw.nrm, (x, i) => (i % 3 === 1 ? 255 - x : x)) };
  const { encodePng } = await import('./lib/bake.mjs');
  const flip = normalAngle(encodePng(img.nrm, img.w, img.h, 3, 8), r.height16, r.record);
  check('bake: planted flipped normal map is caught', flip >= 3, `${flip.toFixed(1)} degrees`);
  const worst = (rec) => { const q = readPng(r.height16); let e = 0; for (let y = 0; y < q.h; y++) for (let x = 0; x < q.w; x++) e = Math.max(e, Math.abs(rec.heightMin + q.data[y * q.w + x] / 65535 * (rec.heightMax - rec.heightMin) - r.raw.hgt[(q.h - 1 - y) * q.w + x])); return e / (r.record.heightMax - r.record.heightMin); };
  const good = worst(r.record);
  check('bake: 16-bit height decodes to the shader value', good < 2e-5, `worst error ${good.toExponential(1)} of the range`);
  check('bake: knurl plate tiles, wrinkle plate does not', k.record.tileable && !r.record.tileable, `knurl ${k.record.seam.x} / ${k.record.seam.y}, wrinkle ${r.record.seam.x} / ${r.record.seam.y}, limit ${r.record.seam.limit}`);
  const half = k.raw.hgt.map((_, i) => { const x = i % k.raw.w, y = Math.floor(i / k.raw.w); return k.raw.hgt[y * k.raw.w + Math.min(k.raw.w - 1, Math.floor(x * 0.83))]; });
  const fs = seam(half, k.raw.w, k.raw.h);
  check('bake: mudcrack plate is not called tileable although its wrap step looks ordinary', !mud.record.tileable, `seam ${mud.record.seam.x} / ${mud.record.seam.y}, continuation error ${mud.record.seam.continuesX.toFixed(3)} / ${mud.record.seam.continuesY.toFixed(3)} of the range, limit 0.005; knurl ${k.record.seam.continuesX.toExponential(1)} / ${k.record.seam.continuesY.toExponential(1)}`);
  check('bake: planted fake tileable plate is caught', !fs.tileable, `seam ${fs.x} / ${fs.y}`);
}
// 4. wind.glsl on a synthetic blade: 64 stations by 32 points round the section, in float.
{
  const lib = openLibrary(), wind = lib.read('common/wind.glsl');
  const frag = `${HEAD}${wind}
uniform vec2 uResolution; uniform float uTwist; out vec4 fragColor;
void main() {
    vec2 i = floor(gl_FragCoord.xy) / (uResolution - 1.);
    float span = 1.4, a = 6.2831853 * i.y; vec3 anchor = vec3(.2, -.3, .1);
    mat3 fr = windFrame(normalize(vec3(.1, 1., .2)), vec3(1., 0., .3));
    vec3 g = windSample(2.6, 5., .9); vec2 pose = vec2(.3 * span * g.x, .65 * g.y * uTwist);
    vec3 rest = anchor + fr * vec3(.04 * cos(a), .015 * sin(a), span * i.x), n = normalize(fr * vec3(cos(a) / .04, sin(a) / .015, 0.));
    vec3 moved = windDeform(rest, anchor, fr, span, pose), back = windRestPoint(moved, anchor, fr, span, pose);
    vec3 dn = windDeformNormal(rest, n, anchor, fr, span, pose);
    vec3 fixed_ = windDeform(anchor, anchor, fr, span, pose);
    fragColor = vec4(length(moved - rest), length(back - rest), abs(length(dn) - 1.), length(fixed_ - anchor));
}`;
  const l = await b.call('(s) => sk.load(s)', { frag, uniforms: { uTwist: 1 } }, 60000);
  if (!l.ok) throw new Error(l.log);
  const inverse = async (uTwist) => { const q = new Float32Array(Uint8Array.from(Buffer.from((await b.call('(s) => sk.floats(s)', { w: 64, h: 32, uniforms: { uTwist } }, 60000)).data, 'base64')).buffer); let m = 0; for (let i = 1; i < q.length; i += 4) m = Math.max(m, q[i]); return m; };
  const bendOnly = await inverse(0);
  const f = new Float32Array(Uint8Array.from(Buffer.from((await b.call('(s) => sk.floats(s)', { w: 64, h: 32 }, 60000)).data, 'base64')).buffer);
  let root = 0, tip = Infinity, inv = 0, unit = 0, anchor = 0;
  for (let y = 0; y < 32; y++) for (let x = 0; x < 64; x++) { const o = (y * 64 + x) * 4; if (x === 0) root = Math.max(root, f[o]); if (x === 63) tip = Math.min(tip, f[o]); inv = Math.max(inv, f[o + 1]); unit = Math.max(unit, f[o + 2]); anchor = Math.max(anchor, f[o + 3]); }
  check('wind: anchor fixed, tip moves, normals unit, inverse recovers rest', root < 1e-7 && anchor === 0 && tip > 0.02 && unit < 1e-5 && inv < 3e-5 && bendOnly < 2e-6,
    `2048 points: anchor ${anchor}, root ring ${root.toExponential(1)}, tip moves at least ${tip.toFixed(3)} units on a span of 1.4, normal length error ${unit.toExponential(1)}, inverse error ${inv.toExponential(2)} (limit 3e-5), bend without twist ${bendOnly.toExponential(1)} (limit 2e-6)`);
}
// 5. three.js: pixels against plain WebGL2, and as a texture on a mesh. Planted: a missing uniform.
{
  const page = `<!doctype html><canvas id="c"></canvas><script type="importmap">{"imports":{"three":"https://cdn.jsdelivr.net/npm/three@0.187.0/build/three.module.js"}}</script><script type="module">
import * as THREE from 'three';
const renderer = new THREE.WebGLRenderer({ canvas: document.getElementById('c'), antialias: false, preserveDrawingBuffer: true });
const b64 = (u) => { let s = ''; for (let i = 0; i < u.length; i += 8192) s += String.fromCharCode.apply(null, u.subarray(i, i + 8192)); return btoa(s); };
window.run = async ({ url, w, h, values }) => {
  const m = await import(url);
  renderer.setSize(w, h, false); renderer.setPixelRatio(1);
  const errors = []; renderer.debug.onShaderError = (gl, p) => errors.push(gl.getProgramInfoLog(p) || 'link failed');
  const full = m.createFullscreen(THREE, values); full.resize(w, h);
  const rt = new THREE.WebGLRenderTarget(w, h, { depthBuffer: false });
  renderer.setRenderTarget(rt); renderer.render(full.scene, full.camera);
  const a = new Uint8Array(w * h * 4); renderer.readRenderTargetPixels(rt, 0, 0, w, h, a);
  renderer.setRenderTarget(null);
  const tex = m.createTexture(THREE, renderer, w, h, values);
  const scene = new THREE.Scene(), cam = new THREE.OrthographicCamera(-1, 1, 1, -1, -1, 1);
  scene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.MeshBasicMaterial({ map: tex.texture, toneMapped: false })));
  renderer.render(scene, cam);
  const gl = renderer.getContext(), q = new Uint8Array(w * h * 4); gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, q);
  const prog = renderer.properties.get(full.material).currentProgram.program, active = [];
  for (let i = 0; i < gl.getProgramParameter(prog, gl.ACTIVE_UNIFORMS); i++) active.push(gl.getActiveUniform(prog, i).name);
  return { full: b64(a), mesh: b64(q), errors, missing: active.filter((n) => !(n in full.material.uniforms)), revision: THREE.REVISION };
};
window.__ready = true;
</script>`;
  files['/three.html'] = page;
  const t = await Browser.launch();
  await t.open(`${server.url}/three.html`, undefined, 60000);
  const rows = [];
  let revision = '', ok = true;
  const W = 96, Hh = 72;
  for (const id of ['sculpt/20_wrinkle', 'textiles/01', 'minerals/01']) {
    const a = assemble(id);
    files[`/w-${rows.length}.js`] = emit(id);
    const r = await t.call('(x) => run(x)', { url: `/w-${rows.length}.js`, w: W, h: Hh, values: {} }, 180000);
    const l = await b.call('(s) => sk.load(s)', hostSpec(a), 120000);
    if (!l.ok) throw new Error(l.log);
    const ref = Buffer.from((await b.call('(s) => sk.bytes(s)', { w: W, h: Hh }, 180000)).data, 'base64');
    const diff = (x) => { const p = Buffer.from(x, 'base64'); let m = 0; for (let i = 0; i < p.length; i++) if (i % 4 < 3) m = Math.max(m, Math.abs(p[i] - ref[i])); return m; };
    const f = diff(r.full), m = diff(r.mesh);
    revision = r.revision; ok = ok && f <= 1 && m <= 2 && !r.missing.length && !r.errors.length;
    rows.push(`${a.id}: full screen ${f}, on a mesh ${m} of 255${r.missing.length ? `, missing ${r.missing}` : ''}`);
  }
  check('three: pixels match plain WebGL2 (1 of 255 full screen, 2 as a mesh texture)', ok, `r${revision}, ${rows.join('; ')}`);
  files['/w-bad.js'] = emit('sculpt/20_wrinkle', { drop: ['uLightAzimuth'] });
  const bad_ = await t.call('(x) => run(x)', { url: '/w-bad.js', w: W, h: Hh, values: {} }, 180000);
  check('three: planted missing uniform is caught', bad_.missing.includes('uLightAzimuth'), `missing: ${bad_.missing.join(', ') || 'none reported'} (declared ${declared(assemble('sculpt/20_wrinkle').source).length})`);
  t.kill();
}
b.kill();
await server.close();
const pass = checks.every((c) => c.pass);
writeFileSync(join(KIT, 'out', 'hosts.json'), JSON.stringify({ pass, hosted: ids.length, checks }, null, 1) + '\n');
console.log(`${checks.filter((c) => c.pass).length} of ${checks.length}`);
process.exit(pass ? 0 : 1);

// Bake a hosted height field to a color PNG, a 16-bit height PNG and a normal map, and measure the seam.
//   node lib/bake.mjs <id> [--size 512] [--out folder] [--x0 -1 --y0 -1 --w 2 --h 2]
// Heights are in the module's own units, in the same units as the plate's width. The PNG stores
// (height - min) / (max - min) * 65535; min and max are in the record. Normals are OpenGL: X right,
// Y up, Z out, and row 0 of every PNG is the top (largest v). A plate is called tileable only when the
// measured wrap is no rougher than the plate's own interior and the field itself continues into the wrap.
import { mkdirSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { crc32, deflateSync } from 'node:zlib';
import { Browser, serve } from './chrome.mjs';
import { KIT } from './catalog.mjs';
import { HEAD, headText, hostText, hosted, moduleText, studyOf } from './hosts.mjs';

/** Plates with a chosen window: [x0, y0, width, height] in module units, color space sRGB. */
export const PLATES = {
  'sculpt/01_terrace': { window: [-1.2, -1.2, 2.4, 2.4], note: 'cut block of hillside, water level included' },
  'sculpt/02_polish': { window: [-0.8, -0.8, 1.6, 1.6], note: 'tilted lap plane, pinholes included' },
  'sculpt/03_crater': { window: [-1, -1, 2, 2], note: 'one large crater over a crater field' },
  'sculpt/04_mudcrack': { window: [-1, -1, 2, 2], note: 'top surface only; undercut flakes need the 3D field' },
  'sculpt/06_scales': { window: [0, 0, 1, 1], note: 'open lattice, whole columns need columns = 34' },
  'sculpt/07_knurl': { window: [0.013, 0.007, 'knurl', 'knurl'], note: 'band only, one lattice period each way' },
  'sculpt/08_panels': { window: [-1, -1, 2, 2], note: 'louver slats are not in the height' },
  'sculpt/10_weave': { window: [0, 0, 8, 8], note: 'pitch units; per-thread variation does not repeat' },
  'sculpt/12_facetnoise': { window: [-1, -1, 2, 2], note: 'sheet height' },
  'sculpt/20_wrinkle': { window: [-1.2, -1.2, 2.4, 2.4], note: 'gather point inside the plate' },
  'materials/02_brocade': { window: [0, 0, 0.52, 0.78], note: 'one design repeat; thread variation is not periodic' },
  'materials/05_citrus': { window: [-1, -1, 2, 2], note: 'cut face only' },
  'materials/07_endgrain': { window: [-0.6, -0.6, 1.2, 1.2], note: 'end grain, vessel relief' },
};
/** A window entry may name a period that the module fixes. The diamond knurl repeats every pitch / cos
 *  around the part and every pitch / sin along it (pitch = TAU R cos(helix) / N in the host). */
const PERIODS = { knurl: () => { const pitch = 2 * Math.PI * 0.74 * Math.cos(Math.PI / 6) / 46; return [pitch / Math.cos(Math.PI / 6) * 4, pitch / Math.sin(Math.PI / 6) * 2]; } };

export function plateOf(id) {
  const p = PLATES[id];
  if (!p) return null;
  const w = [...p.window];
  if (typeof w[2] === 'string') { const [a, b] = PERIODS[w[2]](); w[2] = a; w[3] = b; }
  return { window: w, note: p.note };
}

export function bakeShader(id, hostSource = hostText(id)) {
  if (!/^#define BAKE\b/m.test(hostSource)) return null;
  // The baker has no studio, so the host's calls to it are stubbed; only bakeHeight and bakeColor are read.
  return `${HEAD}${moduleText(id)}\n${headText()}\n${hostSource}
uniform vec4 uWindow;
uniform int uChannel;
vec3 st_env(vec3 d, float r) { return vec3(0); }
float st_map(vec3 p) { return 1.; }
float st_march(vec3 a, vec3 b, float t) { return -1.; }
vec3 st_normal(vec3 p, float t) { return vec3(0, 1, 0); }
float st_shadow(vec3 p, vec3 l, float k) { return 1.; }
float st_ao(vec3 p, vec3 n, float s) { return 1.; }
vec3 st_light(vec3 p, vec3 v, Surf s, float a) { return vec3(0); }
vec3 st_world(vec3 a, vec3 b) { return vec3(0); }
vec3 st_keyDir() { return vec3(0, 1, 0); }
vec3 st_back(vec3 d) { return vec3(0); }
float st_ggx(float a, float b) { return 0.; }
void main() {
    vec2 uv = uWindow.xy + uWindow.zw * gl_FragCoord.xy / uResolution;
    if (uChannel == 0) fragColor = vec4(bakeHeight(uv), 0., 0., 1.);
    else {
        vec3 c = clamp(bakeColor(uv), 0., 1.);
        fragColor = vec4(mix(12.92 * c, 1.055 * pow(c, vec3(1. / 2.4)) - .055, step(.0031308, c)), 1.);
    }
}
`;
}

function chunk(type, data) {
  const b = Buffer.alloc(12 + data.length);
  b.writeUInt32BE(data.length, 0); b.write(type, 4, 'latin1'); data.copy(b, 8);
  b.writeUInt32BE(crc32(b.subarray(4, 8 + data.length)) >>> 0, 8 + data.length);
  return b;
}
/** values: channel-interleaved integers, bottom row first. */
export function encodePng(values, w, h, channels, bits) {
  const step = channels * bits / 8, raw = Buffer.alloc((w * step + 1) * h);
  for (let y = 0; y < h; y++) for (let x = 0; x < w * channels; x++) {
    const v = values[(h - 1 - y) * w * channels + x], o = y * (w * step + 1) + 1 + x * bits / 8;
    if (bits === 16) raw.writeUInt16BE(v, o); else raw[o] = v;
  }
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(w, 0); ihdr.writeUInt32BE(h, 4); ihdr.set([bits, channels === 1 ? 0 : 2, 0, 0, 0], 8);
  return Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), chunk('IHDR', ihdr), chunk('IDAT', deflateSync(raw, { level: 9 })), chunk('IEND', Buffer.alloc(0))]);
}

/** Wrap roughness against interior roughness, per axis: mean |step| across the wrap over the 95th
 *  percentile of the same mean taken at every interior line. 1 or less: the wrap looks like the inside. */
export function seam(height, w, h, limit = 1.25) {
  const axis = (n, m, at) => {
    const line = (i) => { let s = 0; for (let j = 0; j < m; j++) s += Math.abs(at((i + 1) % n, j) - at(i, j)); return s / m; };
    const inner = Array.from({ length: n - 1 }, (_, i) => line(i)).sort((a, b) => a - b);
    return line(n - 1) / Math.max(inner[Math.floor(0.95 * inner.length)], 1e-12);
  };
  const x = axis(w, h, (i, j) => height[j * w + i]), y = axis(h, w, (i, j) => height[i * w + j]);
  return { x: +x.toFixed(3), y: +y.toFixed(3), limit, tileableX: x <= limit, tileableY: y <= limit, tileable: x <= limit && y <= limit };
}

/** Tangent-space normals from a height array, OpenGL convention. dx, dy: module units per pixel. */
export function normals(height, w, h, dx, dy, wrap = false) {
  const out = new Uint8Array(w * h * 3), id = (v, n) => (wrap ? (v + n) % n : Math.min(Math.max(v, 0), n - 1));
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const x0 = id(x - 1, w), x1 = id(x + 1, w), y0 = id(y - 1, h), y1 = id(y + 1, h);
    const sx = wrap ? 2 : x1 - x0, sy = wrap ? 2 : y1 - y0;
    const gx = (height[y * w + x1] - height[y * w + x0]) / (sx * dx), gy = (height[y1 * w + x] - height[y0 * w + x]) / (sy * dy);
    const l = Math.hypot(gx, gy, 1), n = [-gx / l, -gy / l, 1 / l];
    for (let c = 0; c < 3; c++) out[(y * w + x) * 3 + c] = Math.round((n[c] * 0.5 + 0.5) * 255);
  }
  return out;
}

/** Returns { color, height16, normal, record } as buffers and a plain record. `b` is a Browser on host.html. */
export async function bake(b, id, { size = 512, window, hostSource, timeout = 120000 } = {}) {
  const frag = bakeShader(id, hostSource), plate = plateOf(id);
  if (!frag) return { record: { id, status: 'N/A', detail: 'not a height field, or the host gives no height' } };
  const win = window || plate?.window || [-1, -1, 2, 2], w = size, h = Math.max(2, Math.round(size * win[3] / win[2]));
  const l = await b.call('(s) => sk.load(s)', { frag, uniforms: { uWindow: win, uChannel: 0 } }, timeout);
  if (!l.ok) throw new Error(`${id}: ${l.log.slice(0, 400)}`);
  const f = await b.call('(s) => sk.floats(s)', { w, h, uniforms: { uChannel: 0 } }, timeout);
  const rgba = new Float32Array(Uint8Array.from(Buffer.from(f.data, 'base64')).buffer), hgt = new Float32Array(w * h);
  let min = Infinity, max = -Infinity;
  for (let i = 0; i < hgt.length; i++) { const v = rgba[i * 4]; if (!Number.isFinite(v)) throw new Error(`${id}: height is not finite`); hgt[i] = v; if (v < min) min = v; if (v > max) max = v; }
  // What the field does just past the right and top edges, against what the wrapped plate would show there.
  // Needed as well as the seam: on a plate full of steps a broken wrap looks like one more step.
  const past = async (ox, oy) => {
    const q = await b.call('(s) => sk.floats(s)', { w, h, uniforms: { uChannel: 0, uWindow: [win[0] + ox * win[2], win[1] + oy * win[3], win[2], win[3]] } }, timeout);
    const v = new Float32Array(Uint8Array.from(Buffer.from(q.data, 'base64')).buffer), n = ox ? h : w;
    let e = 0;
    for (let j = 0; j < n; j++) for (let k = 0; k < 2; k++) { const i = ox ? j * w + k : k * w + j; e += Math.abs(v[i * 4] - hgt[i]); }
    return e / (2 * n) / Math.max(max - min, 1e-9);
  };
  const c = Buffer.from((await b.call('(s) => sk.bytes(s)', { w, h, uniforms: { uChannel: 1 } }, timeout)).data, 'base64');
  const rgb = new Uint8Array(w * h * 3), h16 = new Uint16Array(w * h), span = Math.max(max - min, 1e-9);
  for (let i = 0; i < w * h; i++) { rgb.set([c[i * 4], c[i * 4 + 1], c[i * 4 + 2]], i * 3); h16[i] = Math.round((hgt[i] - min) / span * 65535); }
  const dx = win[2] / w, dy = win[3] / h, s = { ...seam(hgt, w, h), continuesX: await past(1, 0), continuesY: await past(0, 1), continuesLimit: 0.005 };
  s.tileableX = s.tileableX && s.continuesX <= s.continuesLimit; s.tileableY = s.tileableY && s.continuesY <= s.continuesLimit; s.tileable = s.tileableX && s.tileableY;
  const nrm = normals(hgt, w, h, dx, dy, s.tileable);
  const record = {
    id, status: 'baked', size: [w, h], window: win, units: 'module units, the same for height and plate width', heightMin: min, heightMax: max,
    heightFormat: '16-bit gray PNG, (height - heightMin) / (heightMax - heightMin) * 65535', color: 'sRGB, unlit', normal: 'tangent space, OpenGL (X right, Y up, Z out), 8 bits',
    pixel: [dx, dy], seam: s, tileable: s.tileable, note: plate?.note,
  };
  return { record, raw: { hgt, h16, nrm, w, h, dx, dy }, color: encodePng(rgb, w, h, 3, 8), height16: encodePng(h16, w, h, 1, 16), normal: encodePng(nrm, w, h, 3, 8) };
}

export async function withHost(fn) {
  const server = await serve({ '/kit/': KIT });
  const b = await Browser.launch();
  try { await b.open(`${server.url}/kit/host/host.html`); return await fn(b, server); } finally { b.kill(); await server.close(); }
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  const [id, ...rest] = process.argv.slice(2), opt = {};
  for (let i = 0; i < rest.length; i += 2) opt[rest[i].slice(2)] = rest[i + 1];
  if (!id) { console.error(`bake.mjs <id> [--size 512] [--out folder] [--x0 --y0 --w --h]\nplates: ${Object.keys(PLATES).join(', ')}\nhosted: ${hosted().length}`); process.exit(3); }
  const full = studyOf(id).id, window = opt.w ? ['x0', 'y0', 'w', 'h'].map((k) => Number(opt[k] ?? 0)) : undefined;
  const r = await withHost((b) => bake(b, full, { size: Number(opt.size || 512), window }));
  if (!r.color) { console.error(r.record.detail); process.exit(3); }
  const dir = opt.out || '.', stem = full.replace('/', '-');
  mkdirSync(dir, { recursive: true });
  for (const [k, ext] of [['color', 'color'], ['height16', 'height'], ['normal', 'normal']]) writeFileSync(join(dir, `${stem}-${ext}.png`), r[k]);
  writeFileSync(join(dir, `${stem}.json`), JSON.stringify(r.record, null, 1) + '\n');
  console.log(JSON.stringify(r.record, null, 1));
}

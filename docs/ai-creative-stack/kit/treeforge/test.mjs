#!/usr/bin/env node
// treeforge test. Everything is measured from the GLB bytes by the parser below, or against closed-form expectations,
// Chrome, or trimesh. Each planted defect must be caught by the named check; each clean tree must not be flagged.
import { execFileSync, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { inflateSync } from 'node:zlib';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { serve, launch, open, evaluate, screenshot } from '../../fixtures/lib/cdp.mjs';
import { makeTree, SPECIES } from './lib/tree.mjs';
import { displace, strength, uniformsFor, GLSL, FREQ } from './lib/wind.mjs';
import { exportTree, rasterParts, frameOf, gate, measure, impostorMesh } from './treeforge.mjs';
import { rasterize } from './lib/raster.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
process.chdir(HERE);
mkdirSync('out', { recursive: true });
const TMP = mkdtempSync(join(tmpdir(), 'treeforge-'));
const checks = [];
const add = (name, pass, detail) => { checks.push({ name, pass: !!pass, detail }); console.log(`${pass ? 'PASS' : 'FAIL'}  ${name}${pass ? '' : `  ${JSON.stringify(detail).slice(0, 900)}`}`); };
const sha = (b) => createHash('sha256').update(b).digest('hex');
const r3 = (x) => Math.round(x * 1000) / 1000;

// ------------------------------------------------------------------ an independent GLB reader
function readGlb(buf) {
  const u32 = (o) => buf.readUInt32LE(o);
  if (u32(0) !== 0x46546c67 || u32(4) !== 2 || u32(8) !== buf.length) throw new Error('bad header');
  const jl = u32(12); if (u32(16) !== 0x4e4f534a) throw new Error('no JSON chunk');
  const json = JSON.parse(buf.subarray(20, 20 + jl).toString('utf8')), bo = 20 + jl;
  if (u32(bo + 4) !== 0x004e4942) throw new Error('no BIN chunk');
  const bin = buf.subarray(bo + 8, bo + 8 + u32(bo));
  const comps = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 }, size = { 5120: 1, 5121: 1, 5123: 2, 5125: 4, 5126: 4 };
  const accessor = (i) => {
    const a = json.accessors[i], v = json.bufferViews[a.bufferView], n = comps[a.type], s = size[a.componentType], stride = v.byteStride || n * s, base = (v.byteOffset || 0) + (a.byteOffset || 0);
    if (base + stride * (a.count - 1) + n * s > (v.byteOffset || 0) + v.byteLength) throw new Error('accessor leaves its view');
    const out = new Float64Array(a.count * n);
    for (let k = 0; k < a.count; k++) for (let c = 0; c < n; c++) { const o = base + k * stride + c * s; let x = a.componentType === 5126 ? bin.readFloatLE(o) : a.componentType === 5125 ? bin.readUInt32LE(o) : a.componentType === 5123 ? bin.readUInt16LE(o) : a.componentType === 5121 ? bin.readUInt8(o) : bin.readInt8(o); if (a.normalized) x = a.componentType === 5120 ? Math.max(-1, x / 127) : a.componentType === 5121 ? x / 255 : x / 65535; out[k * n + c] = x; }
    return { data: out, count: a.count, n, min: a.min, max: a.max };
  };
  const lod = (name) => { const node = json.nodes.find((q) => q.name === name); return json.meshes[node.mesh].primitives.map((p) => ({ material: json.materials[p.material].name, position: accessor(p.attributes.POSITION), normal: accessor(p.attributes.NORMAL), uv: accessor(p.attributes.TEXCOORD_0), color: accessor(p.attributes.COLOR_0), wind: accessor(p.attributes._WIND), index: accessor(p.indices) })); };
  return { json, bin, accessor, lod, image: (i) => { const v = json.bufferViews[json.images[i].bufferView]; return bin.subarray(v.byteOffset, v.byteOffset + v.byteLength); } };
}
/** Decode an 8-bit RGB or RGBA PNG with our own unfilter. */
function readPng(b) {
  let o = 8, w = 0, h = 0, ch = 0; const idat = [];
  while (o < b.length) { const n = b.readUInt32BE(o), t = b.toString('latin1', o + 4, o + 8), d = b.subarray(o + 8, o + 8 + n); if (t === 'IHDR') { w = d.readUInt32BE(0); h = d.readUInt32BE(4); ch = d[9] === 6 ? 4 : 3; } else if (t === 'IDAT') idat.push(d); o += 12 + n; }
  const raw = inflateSync(Buffer.concat(idat)), st = w * ch, out = new Uint8Array(st * h);
  for (let y = 0; y < h; y++) { const f = raw[y * (st + 1)]; for (let x = 0; x < st; x++) { const v = raw[y * (st + 1) + 1 + x], a = x >= ch ? out[y * st + x - ch] : 0, u = y ? out[(y - 1) * st + x] : 0, c = x >= ch && y ? out[(y - 1) * st + x - ch] : 0; let p = 0; if (f === 1) p = a; else if (f === 2) p = u; else if (f === 3) p = (a + u) >> 1; else if (f === 4) { const q = a + u - c, pa = Math.abs(q - a), pb = Math.abs(q - u), pc = Math.abs(q - c); p = pa <= pb && pa <= pc ? a : pb <= pc ? u : c; } out[y * st + x] = (v + p) & 255; } }
  return { w, h, ch, data: out };
}
/** Closed, one piece, consistent, outward: weld exact positions, then count. */
function solidFacts(prim) {
  const P = prim.position.data, ids = new Map(), map = new Int32Array(prim.position.count);
  for (let i = 0; i < prim.position.count; i++) { const k = `${P[i * 3]},${P[i * 3 + 1]},${P[i * 3 + 2]}`; if (!ids.has(k)) ids.set(k, ids.size); map[i] = ids.get(k); }
  const edges = new Map(), parent = Array.from({ length: ids.size }, (_, i) => i), find = (x) => { while (parent[x] !== x) { parent[x] = parent[parent[x]]; x = parent[x]; } return x; };
  let vol = 0, faces = 0, degenerate = 0, agree = 0; const I = prim.index.data, used = new Set(), N = prim.normal.data;
  for (let t = 0; t < I.length; t += 3) {
    const [a, b, c] = [I[t], I[t + 1], I[t + 2]], v = [map[a], map[b], map[c]];
    if (v[0] === v[1] || v[1] === v[2] || v[0] === v[2]) { degenerate++; continue; }
    faces++; v.forEach((q) => used.add(q));
    for (const [x, y] of [[v[0], v[1]], [v[1], v[2]], [v[2], v[0]]]) { const k = x < y ? `${x},${y}` : `${y},${x}`, e = edges.get(k) || [0, 0]; e[x < y ? 0 : 1]++; edges.set(k, e); parent[find(x)] = find(y); }
    const p = [a, b, c].map((q) => [P[q * 3], P[q * 3 + 1], P[q * 3 + 2]]), u = p[1].map((x, k) => x - p[0][k]), w = p[2].map((x, k) => x - p[0][k]), n = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]];
    vol += (p[0][0] * n[0] + p[0][1] * n[1] + p[0][2] * n[2]) / 6;
    const m = [0, 1, 2].map((k) => N[a * 3 + k] + N[b * 3 + k] + N[c * 3 + k]); if (m[0] * n[0] + m[1] * n[1] + m[2] * n[2] > 0) agree++;
  }
  let boundary = 0, nonmanifold = 0, flipped = 0; for (const [f, r] of edges.values()) { if (f + r === 1) boundary++; else if (f + r > 2) nonmanifold++; else if (f !== 1) flipped++; }
  const comps = new Set([...used].map(find)).size;
  return { vertices: used.size, edges: edges.size, faces, euler: used.size - edges.size + faces, boundary, nonmanifold, flipped, components: comps, degenerate, volume: vol, normalsAgree: agree / faces };
}
const solidOk = (f) => f.boundary === 0 && f.nonmanifold === 0 && f.flipped === 0 && f.components === 1 && f.euler === 2 && f.volume > 0 && f.normalsAgree > 0.97;
function pointTri(p, a, b, c) { // closest distance, after Ericson
  const s = (x, y) => [x[0] - y[0], x[1] - y[1], x[2] - y[2]], d = (x, y) => x[0] * y[0] + x[1] * y[1] + x[2] * y[2], ab = s(b, a), ac = s(c, a), ap = s(p, a), d1 = d(ab, ap), d2 = d(ac, ap);
  const at = (q) => Math.hypot(...s(p, q)), mad = (q, v, k) => [q[0] + v[0] * k, q[1] + v[1] * k, q[2] + v[2] * k];
  if (d1 <= 0 && d2 <= 0) return at(a); const bp = s(p, b), d3 = d(ab, bp), d4 = d(ac, bp); if (d3 >= 0 && d4 <= d3) return at(b);
  const vc = d1 * d4 - d3 * d2; if (vc <= 0 && d1 >= 0 && d3 <= 0) return at(mad(a, ab, d1 / (d1 - d3)));
  const cp = s(p, c), d5 = d(ab, cp), d6 = d(ac, cp); if (d6 >= 0 && d5 <= d6) return at(c);
  const vb = d5 * d2 - d1 * d6; if (vb <= 0 && d2 >= 0 && d6 <= 0) return at(mad(a, ac, d2 / (d2 - d6)));
  const va = d3 * d6 - d5 * d4; if (va <= 0 && d4 - d3 >= 0 && d5 - d6 >= 0) return at(mad(b, s(c, b), (d4 - d3) / (d4 - d3 + d5 - d6)));
  const k = 1 / (va + vb + vc); return at(mad(mad(a, ab, vb * k), ac, vc * k));
}
/** Inside a closed surface: odd crossings on at least two of three tilted rays. */
function inside(c, Q, J) {
  let votes = 0;
  for (const d of [[0.36, 0.83, 0.42], [-0.71, 0.31, 0.63], [0.13, -0.55, -0.82]]) {
    let hits = 0;
    for (let t = 0; t < J.length; t += 3) {
      const p = [0, 1, 2].map((k) => [0, 1, 2].map((q) => Q[J[t + k] * 3 + q])), e1 = [0, 1, 2].map((q) => p[1][q] - p[0][q]), e2 = [0, 1, 2].map((q) => p[2][q] - p[0][q]), h = [d[1] * e2[2] - d[2] * e2[1], d[2] * e2[0] - d[0] * e2[2], d[0] * e2[1] - d[1] * e2[0]], det = e1[0] * h[0] + e1[1] * h[1] + e1[2] * h[2];
      if (Math.abs(det) < 1e-14) continue; const s = [0, 1, 2].map((q) => c[q] - p[0][q]), u = (s[0] * h[0] + s[1] * h[1] + s[2] * h[2]) / det; if (u < 0 || u > 1) continue;
      const q = [s[1] * e1[2] - s[2] * e1[1], s[2] * e1[0] - s[0] * e1[2], s[0] * e1[1] - s[1] * e1[0]], v = (d[0] * q[0] + d[1] * q[1] + d[2] * q[2]) / det; if (v < 0 || u + v > 1) continue;
      if ((e2[0] * q[0] + e2[1] * q[1] + e2[2] * q[2]) / det > 0) hits++;
    }
    votes += hits % 2;
  }
  return votes >= 2;
}
/** Each card's root is where its flutter weight is zero. How far is it from the nearest wood triangle? */
function leafGaps(wood, leaves) {
  const P = leaves.position.data, W = leaves.wind.data, I = leaves.index.data, n = leaves.position.count, par = Array.from({ length: n }, (_, i) => i), f = (x) => { while (par[x] !== x) { par[x] = par[par[x]]; x = par[x]; } return x; };
  for (let t = 0; t < I.length; t += 3) { par[f(I[t])] = f(I[t + 1]); par[f(I[t + 1])] = f(I[t + 2]); }
  const cards = new Map(); for (let i = 0; i < n; i++) { const c = f(i); if (!cards.has(c)) cards.set(c, []); if (W[i * 4 + 2] === 0) cards.get(c).push(i); }
  const Q = wood.position.data, J = wood.index.data, cell = 0.25, grid = new Map(), key = (x, y, z) => `${Math.floor(x / cell)},${Math.floor(y / cell)},${Math.floor(z / cell)}`;
  for (let t = 0; t < J.length; t += 3) { const v = [0, 1, 2].map((k) => [0, 1, 2].map((c) => Q[J[t + k] * 3 + c])), lo = [0, 1, 2].map((c) => Math.floor(Math.min(v[0][c], v[1][c], v[2][c]) / cell)), hi = [0, 1, 2].map((c) => Math.floor(Math.max(v[0][c], v[1][c], v[2][c]) / cell)); for (let x = lo[0]; x <= hi[0]; x++) for (let y = lo[1]; y <= hi[1]; y++) for (let z = lo[2]; z <= hi[2]; z++) { const k = `${x},${y},${z}`; if (!grid.has(k)) grid.set(k, []); grid.get(k).push(v); } }
  const gaps = [], roots = [];
  for (const ids of cards.values()) {
    const c = [0, 1, 2].map((k) => ids.reduce((s, i) => s + P[i * 3 + k], 0) / ids.length); let best = Infinity; const g = c.map((x) => Math.floor(x / cell));
    for (let x = -1; x <= 1; x++) for (let y = -1; y <= 1; y++) for (let z = -1; z <= 1; z++) for (const v of grid.get(`${g[0] + x},${g[1] + y},${g[2] + z}`) || []) best = Math.min(best, pointTri(c, ...v));
    // A root on the axis of a thick limb is far from the bark and still held by it: inside the closed wood counts as attached.
    gaps.push(best > 0.02 && inside(c, Q, J) ? 0 : best); roots.push(c);
  }
  void key;
  return { cards: cards.size, max: Math.max(...gaps), gaps, roots };
}
const iou = (a, b) => { let i = 0, u = 0; for (let k = 0; k < a.length; k++) { if (a[k] && b[k]) i++; if (a[k] || b[k]) u++; } return u ? i / u : 0; };

// ------------------------------------------------------------------ determinism, through the CLI in separate processes
const cli = (args) => spawnSync(process.execPath, ['treeforge.mjs', ...args], { encoding: 'utf8' });
{
  const a = cli(['tree', '--species', 'birch', '--seed', '6', '--season', 'autumn', '--out', join(TMP, 'a.glb')]), b = cli(['tree', '--species', 'birch', '--seed', '6', '--season', 'autumn', '--out', join(TMP, 'b.glb')]), c = cli(['tree', '--species', 'birch', '--seed', '7', '--season', 'autumn', '--out', join(TMP, 'c.glb')]);
  const A = readFileSync(join(TMP, 'a.glb')), B = readFileSync(join(TMP, 'b.glb')), C = readFileSync(join(TMP, 'c.glb'));
  add('same seed, two processes: same bytes', a.status === 0 && b.status === 0 && sha(A) === sha(B), { sha: sha(A).slice(0, 16), bytes: A.length });
  const pa = readGlb(A).lod('LOD0')[0].position, pc = readGlb(C).lod('LOD0')[0].position, set = new Set(); for (let i = 0; i < pa.count; i++) set.add([0, 1, 2].map((k) => pa.data[i * 3 + k].toFixed(3)).join()); let same = 0; for (let i = 0; i < pc.count; i++) if (set.has([0, 1, 2].map((k) => pc.data[i * 3 + k].toFixed(3)).join())) same++;
  add('different seed: different tree', c.status === 0 && sha(A) !== sha(C) && same / pc.count < 0.02, { sharedVertices: r3(same / pc.count) });
  add('bad input exits 3', cli(['tree', '--species', 'kelp']).status === 3 && cli(['tree', '--season', 'monsoon']).status === 3 && cli(['forest', '--spacing', '0']).status === 3 && cli([]).status === 3, {});
  writeFileSync(join(TMP, 'tight.json'), JSON.stringify({ lod0: 5000 }));
  add('a budget that is too small exits 1', cli(['tree', '--species', 'oak', '--out', join(TMP, 'd.glb'), '--budget', join(TMP, 'tight.json')]).status === 1, {});
}

// ------------------------------------------------------------------ every species: file, wood, leaves, levels, growth
const all = {}, rows = {};
for (const species of Object.keys(SPECIES)) for (const seed of [1, 2]) {
  const key = `${species}/${seed}`, tree = makeTree({ species, seed, season: 'summer' }), ex = exportTree(tree), g = readGlb(ex.glb), m = measure(tree, ex.frame);
  all[key] = { tree, ex, g, m };
  const lods = ['LOD0', 'LOD1', 'LOD2'].map((n) => g.lod(n));
  let file = true, why = [];
  for (const prims of [...lods, g.lod('IMPOSTOR')]) for (const p of prims) {
    const n = p.position.count; if ([p.normal, p.uv, p.color, p.wind].some((x) => x.count !== n)) { file = false; why.push('counts differ'); }
    if ([p.position, p.normal, p.uv, p.color, p.wind].some((x) => x.data.some((v) => !Number.isFinite(v)))) { file = false; why.push('not finite'); }
    if (p.index.data.some((v) => v >= n)) { file = false; why.push('index out of range'); }
    for (let k = 0; k < 3; k++) { let lo = Infinity, hi = -Infinity; for (let i = k; i < p.position.data.length; i += 3) { lo = Math.min(lo, p.position.data[i]); hi = Math.max(hi, p.position.data[i]); } if (Math.abs(lo - p.position.min[k]) > 1e-6 || Math.abs(hi - p.position.max[k]) > 1e-6) { file = false; why.push('min/max'); } }
    for (let i = 0; i < n; i++) { const l = Math.hypot(p.normal.data[i * 3], p.normal.data[i * 3 + 1], p.normal.data[i * 3 + 2]); if (Math.abs(l - 1) > 0.015) { file = false; why.push(`normal length ${l}`); break; } }
  }
  for (let i = 0; i < g.json.images.length; i++) { const im = readPng(g.image(i)); if (!im.w || im.data.length !== im.w * im.h * im.ch) { file = false; why.push('image'); } }
  const solids = lods.map((prims) => solidFacts(prims.find((p) => p.material === 'bark')));
  const gaps = lods.map((prims) => leafGaps(prims.find((p) => p.material === 'bark'), prims.find((p) => p.material === 'leaves')));
  const tol = [1.6 * tree.skel.tip + 0.012, 1.6 * tree.skel.tip + 0.02, 1.6 * tree.skel.tip + 0.03];
  const skel = tree.skel, sp = tree.sp;
  // Pipe model from the skeleton's own radii, against the sum over children with the declared growth term.
  let pipeErr = 0; skel.nodes.forEach((nd, i) => { const ks = skel.kids[i]; if (!ks.length) return; const lhs = (skel.radius[i] / skel.tip) ** sp.pipe, rhs = ks.reduce((s, c) => s + (skel.radius[c] / skel.tip) ** sp.pipe + skel.growth * skel.len[c], 0); pipeErr = Math.max(pipeErr, Math.abs(lhs - rhs) / lhs); });
  // Trunk taper measured on the built mesh: mean radius of the wood sliced below the crown.
  const bark = lods[0].find((p) => p.material === 'bark'), slice = (y) => { const P = bark.position.data, I = bark.index.data, pts = []; for (let t = 0; t < I.length; t += 3) for (const [a, b] of [[0, 1], [1, 2], [2, 0]]) { const i = I[t + a], j = I[t + b], y0 = P[i * 3 + 1] - y, y1 = P[j * 3 + 1] - y; if (y0 * y1 < 0) { const k = y0 / (y0 - y1); pts.push([P[i * 3] + (P[j * 3] - P[i * 3]) * k, P[i * 3 + 2] + (P[j * 3 + 2] - P[i * 3 + 2]) * k]); } } const cx = pts.reduce((s, p) => s + p[0], 0) / pts.length, cz = pts.reduce((s, p) => s + p[1], 0) / pts.length; return pts.reduce((s, p) => s + Math.hypot(p[0] - cx, p[1] - cz), 0) / pts.length; };
  const ys = [0.04, 0.2, 0.45, 0.75].map((f) => f * sp.bole), radii = ys.map(slice);
  const taper = radii.every((r, i) => i === 0 || r < radii[i - 1] * 1.06) && radii[0] > radii[3] * 1.05 && Math.abs(radii[3] - sp.trunkRadius) < 0.35 * sp.trunkRadius;
  // Branching angle of each lateral against the axis it leaves.
  const ang = []; for (const b of skel.branches) if (b.level > 0) { const P = skel.branches[b.parent], i = P.nodes[b.at], prev = skel.nodes[i].parent >= 0 ? skel.nodes[skel.nodes[i].parent].p : [0, -1, 0], d0 = skel.nodes[i].p.map((x, k) => x - prev[k]), d1 = skel.nodes[b.nodes[0]].p.map((x, k) => x - skel.nodes[i].p[k]), dot = d0.reduce((s, x, k) => s + x * d1[k], 0) / (Math.hypot(...d0) * Math.hypot(...d1)); ang.push((Math.acos(Math.max(-1, Math.min(1, dot))) * 180) / Math.PI); }
  ang.sort((a, b) => a - b); const med = ang[ang.length >> 1];
  // Leaf normals point away from the foliage mass.
  const lf = lods[0].find((p) => p.material === 'leaves'); let out = 0; for (let i = 0; i < lf.position.count; i++) { const d = [0, 1, 2].map((k) => lf.position.data[i * 3 + k] - skel.center[k]); if ([0, 1, 2].reduce((s, k) => s + d[k] * lf.normal.data[i * 3 + k], 0) > 0) out++; } out /= lf.position.count;
  const sil = (k, yaw) => rasterize(rasterParts(tree, k), { yaw, width: 128, height: 128, frame: ex.frame }).cover;
  const imp = (yaw) => rasterize([{ mesh: ex.impostor, texture: ex.atlas, cutoff: 0.5 }], { yaw, width: 128, height: 128, frame: ex.frame }).cover;
  const iou1 = iou(sil(0, 0.7), sil(1, 0.7)), iou2 = iou(sil(0, 0.7), sil(2, 0.7)), impFront = iou(sil(0, 0), imp(0)), impSide = iou(sil(0, Math.PI / 2), imp(Math.PI / 2)), impHalf = iou(sil(0, Math.PI / 4), imp(Math.PI / 4));
  const gates = gate(m);
  rows[key] = { tri: m.triangles, cards: m.leafCards, overdraw: m.overdraw.meanLayers, shaded: m.overdraw.meanShaded, bytes: ex.glb.length, leafGap_mm: gaps.map((q) => r3(q.max * 1000)), angleMedian: r3(med), iou: [iou1, iou2, impFront, impSide, impHalf].map(r3), trunkRadius_cm: radii.map((x) => r3(x * 100)) };
  add(`${key}: file is sound (bounds, finite, unit normals, images)`, file, { why: why.slice(0, 3), bytes: ex.glb.length });
  add(`${key}: wood is one closed outward surface at three levels`, solids.every(solidOk), solids.map(({ vertices, faces, euler, boundary, nonmanifold, flipped, components, degenerate }) => ({ vertices, faces, euler, boundary, nonmanifold, flipped, components, degenerate })));
  add(`${key}: no floating leaves at three levels`, gaps.every((q, k) => q.max <= tol[k]), { max_mm: gaps.map((q) => r3(q.max * 1000)), tolerance_mm: tol.map((x) => r3(x * 1000)) });
  add(`${key}: radii follow the pipe model, trunk tapers, angles are in range`, pipeErr < 1e-9 && taper && med >= sp.angle[0] && med <= sp.angle[1], { pipeErr, radii: radii.map(r3), median: r3(med), range: sp.angle });
  add(`${key}: leaf normals leave the crown`, out > 0.85, { share: r3(out) });
  add(`${key}: budgets and silhouettes`, gates.every((c) => c.status === 'PASS') && iou1 >= 0.6 && iou2 >= 0.55 && impFront >= 0.88 && impSide >= 0.88, rows[key]);
}

// A second implementation for the solid check.
{
  const t = all['hawthorn/1'], p = t.g.lod('LOD0').find((q) => q.material === 'bark');
  writeFileSync(join(TMP, 'm.json'), JSON.stringify({ v: Array.from(p.position.data), f: Array.from(p.index.data) }));
  const py = `import json,sys,numpy as np,trimesh\nd=json.load(open(sys.argv[1]));m=trimesh.Trimesh(np.array(d['v']).reshape(-1,3),np.array(d['f'],int).reshape(-1,3),process=False);m.merge_vertices(merge_tex=True,merge_norm=True,digits_vertex=7)\nprint(json.dumps({'watertight':bool(m.is_watertight),'winding':bool(m.is_winding_consistent),'euler':int(m.euler_number),'bodies':int(m.body_count),'volume':float(m.volume)}))`;
  let o = null; try { o = JSON.parse(execFileSync(process.env.PYTHON || 'python', ['-c', py, join(TMP, 'm.json')], { encoding: 'utf8' })); } catch (e) { o = { error: String(e.message).slice(0, 200) }; }
  const mine = solidFacts(p);
  add('trimesh agrees: watertight, one body, same volume', o.watertight && o.winding && o.euler === 2 && o.bodies === 1 && Math.abs(o.volume - mine.volume) < 1e-6, { ...o, ours: mine.volume });
}

// ------------------------------------------------------------------ seasons
{
  const tone = (species, season) => { const t = makeTree({ species, seed: 3, season }); if (!t.leafTexture) return { cards: t.levels[0].leaves.cards, rgb: null, pink: 0 }; let n = 0, pink = 0; const s = [0, 0, 0]; const d = t.leafTexture.data; for (let i = 0; i < d.length; i += 4) if (d[i + 3] > 200) { n++; for (let k = 0; k < 3; k++) s[k] += d[i + k]; if (d[i] > 225 && d[i + 1] > 180 && d[i + 2] > 180) pink++; } return { cards: t.levels[0].leaves.cards, rgb: s.map((x) => x / n), pink: pink / n }; };
  const q = Object.fromEntries(['spring', 'summer', 'autumn', 'winter'].map((s) => [s, tone('hawthorn', s)]));
  add('seasons: summer is green, autumn is red over green, spring blooms, winter is bare', q.summer.rgb[1] > q.summer.rgb[0] && q.autumn.rgb[0] > q.autumn.rgb[1] * 1.2 && q.spring.pink > 0.02 && q.summer.pink === 0 && q.winter.cards === 0 && q.autumn.cards > 0, Object.fromEntries(Object.entries(q).map(([k, v]) => [k, { cards: v.cards, rgb: v.rgb?.map(Math.round), pink: r3(v.pink) }])));
  const snow = makeTree({ species: 'hawthorn', seed: 3, season: 'winter', textures: false }).levels[0].wood.mesh; let up = 0, un = 0, dn = 0, dd = 0; for (let i = 0; i < snow.normal.length / 3; i++) { if (snow.normal[i * 3 + 1] > 0.7) { up += snow.color[i * 4]; un++; } else if (snow.normal[i * 3 + 1] < 0) { dn += snow.color[i * 4]; dd++; } }
  add('winter snow lies on faces that look up', up / un > 1.6 * (dn / dd), { up: r3(up / un), down: r3(dn / dd) });
}

// ------------------------------------------------------------------ wind as a function of time
{
  const { tree, g } = all['oak/1'], bark = g.lod('LOD0').find((p) => p.material === 'bark'), leaf = g.lod('LOD0').find((p) => p.material === 'leaves');
  const wind = { dir: [0.8, 0.6], base: 0.3, gusts: [{ at: 2, rise: 0.8, hold: 0.5, fall: 1.2, gain: 0.7 }], speed: 8 }, root = [3, -2], H = tree.sp.height;
  const at = (p, i, t) => displace([0, 1, 2].map((k) => p.position.data[i * 3 + k]), [0, 1, 2, 3].map((k) => p.wind.data[i * 4 + k]), wind, t, root, H);
  const seen = new Map(); let tear = 0, ground = 0, peak = 0;
  for (let i = 0; i < bark.position.count; i++) { const k = [0, 1, 2].map((c) => bark.position.data[i * 3 + c]).join(), d = at(bark, i, 3.1); peak = Math.max(peak, Math.hypot(...d)); if (bark.position.data[i * 3 + 1] <= 0) ground = Math.max(ground, Math.hypot(...d)); if (seen.has(k)) tear = Math.max(tear, Math.hypot(...d.map((x, c) => x - seen.get(k)[c]))); else seen.set(k, d); }
  // A leaf card's root must ride with the nearest wood vertex.
  let slip = 0; const P = bark.position.data; for (let i = 0; i < leaf.position.count; i += 41) if (leaf.wind.data[i * 4 + 2] === 0) { const q = [0, 1, 2].map((k) => leaf.position.data[i * 3 + k]); let best = -1, bd = 1e9; for (let j = 0; j < bark.position.count; j++) { const d = (P[j * 3] - q[0]) ** 2 + (P[j * 3 + 1] - q[1]) ** 2 + (P[j * 3 + 2] - q[2]) ** 2; if (d < bd) { bd = d; best = j; } } if (Math.sqrt(bd) < 0.10) for (const t of [0.7, 2.6, 3.4]) { const a = at(leaf, i, t), b = at(bark, best, t); slip = Math.max(slip, Math.hypot(...a.map((x, k) => x - b[k]))); } }
  add('wind: shared vertices move together, the ground stays, leaves ride their twigs', tear === 0 && ground === 0 && slip < 0.05 && peak > 0.05 && peak < 1.2, { tear, ground, slip_mm: r3(slip * 1000), peak_m: r3(peak) });
  const order = [0.1, 0.9, 1.7, 2.5, 3.3, 4.1], run = (ts) => Object.fromEntries(ts.map((t) => [t, at(leaf, 1234, t).join()])), f = run(order), b = run([...order].reverse());
  add('wind: a pure function of time', order.every((t) => f[t] === b[t]), {});
  const arrive = (x) => { for (let t = 0; t < 12; t += 0.001) if (strength({ ...wind, base: 0, dir: [1, 0] }, t, x, 0) > 0.35) return t; return NaN; }, lag = arrive(20) - arrive(-4);
  add('wind: a gust front crosses 24 m in distance over speed', Math.abs(lag - 24 / 8) < 0.003, { measured: r3(lag), expected: 3 });
  const L = 6, lw = { dir: [1, 0], base: 0.5, gusts: [], speed: 8, loop: L }; let err = 0, step = 0; for (let k = 0; k < 40; k++) { const t = k * 0.137, p = [0.4, 3 + k * 0.05, 0.2], w = [0.6, 0.31, 0.8, 0.44], a = displace(p, w, lw, t, root, H), q = displace(p, w, lw, t + L, root, H), z = displace(p, w, lw, t + 0.02, root, H); err = Math.max(err, Math.hypot(...a.map((x, i) => x - q[i]))); step = Math.max(step, Math.hypot(...a.map((x, i) => x - z[i]))); }
  add('wind: a looped breeze closes exactly and is moving', err < 1e-9 && step > 1e-3, { gap: err, step: r3(step), cycles: Object.fromEntries(Object.entries(FREQ).map(([k, v]) => [k, Math.max(1, Math.round(v * L))])) });
  // Planted: one limb with its own phase at the joint tears the mesh.
  let torn = 0; const sv = new Map(); for (let i = 0; i < bark.position.count; i++) { const k = [0, 1, 2].map((c) => bark.position.data[i * 3 + c]).join(), w = [0, 1, 2, 3].map((c) => bark.wind.data[i * 4 + c]); if (i % 2) w[1] += 0.2; const d = displace([0, 1, 2].map((c) => bark.position.data[i * 3 + c]), w, wind, 3.1, root, H); if (sv.has(k)) torn = Math.max(torn, Math.hypot(...d.map((x, c) => x - sv.get(k)[c]))); else sv.set(k, d); }
  add('planted: a limb with its own phase at the joint is seen as a tear', torn > 1e-3, { torn_mm: r3(torn * 1000) });
}

// ------------------------------------------------------------------ planted structural defects
{
  const { tree, ex } = all['birch/1'], clone = () => Buffer.from(ex.glb), prim = (b, mat, lodName = 'LOD0') => { const j = readGlb(b).json, node = j.nodes.find((n) => n.name === lodName), p = j.meshes[node.mesh].primitives.find((q) => j.materials[q.material].name === mat), jl = b.readUInt32LE(12), base = 20 + jl + 8, off = (i) => { const a = j.accessors[i], v = j.bufferViews[a.bufferView]; return base + (v.byteOffset || 0) + (a.byteOffset || 0); }; return { pos: off(p.attributes.POSITION), idx: off(p.indices), j, p }; };
  const bark = (b) => solidFacts(readGlb(b).lod('LOD0').find((q) => q.material === 'bark'));
  let b = clone(), o = prim(b, 'bark'); for (let k = 0; k < 3; k++) b.writeUInt16LE(b.readUInt16LE(o.idx + 600), o.idx + 600 + k * 2);
  const hole = bark(b); add('planted: a missing triangle opens the trunk', hole.boundary === 3 && !solidOk(hole), { boundary: hole.boundary });
  b = clone(); o = prim(b, 'bark'); { const x = b.readUInt16LE(o.idx + 602), y = b.readUInt16LE(o.idx + 604); b.writeUInt16LE(y, o.idx + 602); b.writeUInt16LE(x, o.idx + 604); }
  const flip = bark(b); add('planted: a flipped triangle breaks the winding', flip.flipped >= 3 && !solidOk(flip), { flipped: flip.flipped });
  b = clone(); o = prim(b, 'bark'); { // cut a limb off and move it 20 cm: shift every vertex of the last branch by its welded position
    const g = readGlb(b).lod('LOD0').find((q) => q.material === 'bark'), P = g.position.data; let top = 0; for (let i = 0; i < g.position.count; i++) top = Math.max(top, P[i * 3 + 1]); const I = g.index.data; void I; const far = [];
    for (let i = 0; i < g.position.count; i++) if (P[i * 3 + 1] > top - 0.35) far.push(i); for (const i of far) if (i % 3 === 0) b.writeFloatLE(P[i * 3] + 0.2, o.pos + i * 12); }
  const cut = bark(b); add('planted: a torn limb no longer closes', !solidOk(cut) && cut.boundary > 0, { boundary: cut.boundary, components: cut.components });
  b = clone(); o = prim(b, 'leaves'); { const g = readGlb(b).lod('LOD0').find((q) => q.material === 'leaves'); for (let k = 0; k < 6; k++) b.writeFloatLE(g.position.data[(6 * 40 + k) * 3 + 1] + 0.3, o.pos + (6 * 40 + k) * 12 + 4); }
  const gp = leafGaps(readGlb(b).lod('LOD0').find((q) => q.material === 'bark'), readGlb(b).lod('LOD0').find((q) => q.material === 'leaves')), tol = 1.6 * tree.skel.tip + 0.012, over = gp.gaps.filter((x) => x > tol).length;
  add('planted: one card lifted 30 cm floats, and only that one', over === 1 && gp.max > 1.5 * tol, { floating: over, gap_mm: r3(gp.max * 1000) });
  b = clone(); o = prim(b, 'bark'); b.writeFloatLE(NaN, o.pos + 120); add('planted: a NaN vertex is seen', readGlb(b).lod('LOD0')[0].position.data.some((v) => !Number.isFinite(v)), {});
  const m = structuredClone(all['birch/1'].m); m.triangles.lod0 = 90000; m.overdraw.meanLayers = 20; const bad = gate(m).filter((c) => c.status === 'FAIL').map((c) => c.name);
  add('planted: too many triangles and too much overdraw fail their gates', bad.includes('triangles lod0') && bad.includes('canopy overdraw'), bad);
  const u = structuredClone(all['birch/1'].m); delete u.triangles.lod2; add('a missing measurement is UNKNOWN, not a pass', gate(u).some((c) => c.name === 'triangles lod2' && c.status === 'UNKNOWN'), {});
  const solidImp = impostorMesh(ex.frame, { ...ex.atlas }); const shifted = structuredClone(solidImp); for (let i = 0; i < shifted.position.length; i += 3) shifted.position[i] += 0.6; const s0 = rasterize(rasterParts(tree, 0), { yaw: 0, width: 128, height: 128, frame: ex.frame }).cover, s1 = rasterize([{ mesh: shifted, texture: ex.atlas, cutoff: 0.5 }], { yaw: 0, width: 128, height: 128, frame: ex.frame }).cover;
  add('planted: an impostor 60 cm off fails the silhouette', iou(s0, s1) < 0.75, { iou: r3(iou(s0, s1)) });
}
// Overdraw counted against a closed form: n stacked full cards give n layers.
{
  const tex = { width: 2, height: 2, channels: 4, data: new Uint8Array(16).fill(255) }, card = { position: [], normal: [], uv: [], color: [], wind: [], index: [] };
  for (let k = 0; k < 5; k++) { const b = card.position.length / 3; card.position.push(-1, 0, k * 0.1, 1, 0, k * 0.1, 1, 2, k * 0.1, -1, 2, k * 0.1); for (let v = 0; v < 4; v++) { card.normal.push(0, 0, 1); card.uv.push(0.3, 0.3); card.color.push(1, 1, 1, 1); } card.index.push(b, b + 1, b + 2, b, b + 2, b + 3); }
  const r = rasterize([{ mesh: card, texture: tex, cutoff: 0.5 }], { width: 64, height: 64, frame: { w: 2, h: 2, y0: 0 } }); let mean = 0; for (const v of r.layers) mean += v; mean /= r.layers.length;
  add('overdraw counter: five stacked cards are five layers', Math.abs(mean - 5) < 1e-9, { mean });
}

// ------------------------------------------------------------------ forests
{
  const f = cli(['forest', '--species', 'oak', '--seed', '4', '--count', '120', '--area', '-20,-20,20,20', '--spacing', '2.6', '--out', join(TMP, 'f.json'), '--glb', join(TMP, 'f.glb')]), g2 = cli(['forest', '--species', 'oak', '--seed', '4', '--count', '120', '--area', '-20,-20,20,20', '--spacing', '2.6', '--out', join(TMP, 'f2.json')]);
  const d = JSON.parse(readFileSync(join(TMP, 'f.json'), 'utf8')); let near = Infinity, outside = 0; d.instances.forEach((a, i) => { if (Math.abs(a[0]) > 20 || Math.abs(a[2]) > 20) outside++; for (let j = 0; j < i; j++) near = Math.min(near, Math.hypot(a[0] - d.instances[j][0], a[2] - d.instances[j][2])); });
  add('forest: 120 trees, spaced, inside, repeatable', f.status === 0 && g2.status === 0 && d.instances.length === 120 && near >= 2.6 - 1e-4 && outside === 0 && readFileSync(join(TMP, 'f.json'), 'utf8') === readFileSync(join(TMP, 'f2.json'), 'utf8'), { nearest: r3(near) });
  const g = readGlb(readFileSync(join(TMP, 'f.glb'))), inst = g.json.nodes[0].extensions.EXT_mesh_gpu_instancing.attributes, T = g.accessor(inst.TRANSLATION), Q = g.accessor(inst.ROTATION), n = g.json.meshes[0].primitives.length; let q = 0; for (let i = 0; i < Q.count; i++) q = Math.max(q, Math.abs(Math.hypot(...[0, 1, 2, 3].map((k) => Q.data[i * 4 + k])) - 1)); let off = 0; d.instances.forEach((a, i) => { off = Math.max(off, Math.abs(T.data[i * 3] - a[0]), Math.abs(T.data[i * 3 + 2] - a[2])); });
  add('forest GLB: instancing carries the same places, one mesh', T.count === 120 && q < 1e-6 && off < 1e-4 && g.json.meshes.length === 1, { primitives: n, drawCallsInstanced: n, drawCallsNaive: n * 120, bytes: readFileSync(join(TMP, 'f.glb')).length });
}

// ------------------------------------------------------------------ in Chrome: the exported file loads, matches our rasterizer, instances, and the GLSL wind equals the JavaScript one
{
  const e = all['hawthorn/1']; writeFileSync(join(TMP, 't.glb'), e.ex.glb); writeFileSync(join(TMP, 'f.html'), `<!doctype html><script type="importmap">{"imports":{"three":"https://cdn.jsdelivr.net/npm/three@0.187.0/build/three.module.js","three/addons/":"https://cdn.jsdelivr.net/npm/three@0.187.0/examples/jsm/"}}</script><body style="margin:0"><canvas id="c" width="256" height="256"></canvas><script>window.__ready=false</script><script type="module">
import * as THREE from 'three'; import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
const r = new THREE.WebGLRenderer({ canvas: document.getElementById('c'), preserveDrawingBuffer: true }); r.setSize(256, 256, false);
const load = (u) => new Promise((ok, no) => new GLTFLoader().load(u, ok, undefined, no));
const g = await load('t.glb'); const F = ${JSON.stringify(e.ex.frame)};
const cam = new THREE.OrthographicCamera(-F.w / 2, F.w / 2, F.h, 0, -50, 50);
window.cover = (k) => { const s = new THREE.Scene(); s.background = new THREE.Color('#000'); const o = g.scenes[k].clone(true); o.traverse((m) => { if (m.isMesh) { const b = m.material; m.material = new THREE.MeshBasicMaterial({ color: '#fff', alphaTest: b.alphaTest, side: THREE.DoubleSide, alphaMap: null }); if (b.alphaTest) { m.material.map = b.map; m.material.onBeforeCompile = (q) => { q.fragmentShader = q.fragmentShader.replace('#include <opaque_fragment>', 'outgoingLight = vec3(1.);\\n#include <opaque_fragment>'); }; } } }); o.position.set(-F.cx, 0, -F.cz); s.add(o); r.render(s, cam); const gl = r.getContext(), px = new Uint8Array(256 * 256 * 4); gl.readPixels(0, 0, 256, 256, gl.RGBA, gl.UNSIGNED_BYTE, px); const out = []; for (let y = 255; y >= 0; y--) for (let x = 0; x < 256; x++) out.push(px[(y * 256 + x) * 4] > 127 ? 1 : 0); return out.join(''); };
window.info = g.scenes.map((s) => { let n = 0, t = 0, wind = true; s.traverse((m) => { if (m.isMesh) { n++; t += m.geometry.index.count / 3; wind = wind && !!m.geometry.attributes._wind; } }); return { name: s.name, meshes: n, triangles: t, wind }; });
const f = await load('f.glb'); const sc = new THREE.Scene(); sc.add(new THREE.AmbientLight('#fff', 2)); sc.add(f.scene); const pc = new THREE.PerspectiveCamera(60, 1, 0.1, 200); pc.position.set(0, 40, 40); pc.lookAt(0, 0, 0); r.info.autoReset = true; r.render(sc, pc); window.inst = { calls: r.info.render.calls, triangles: r.info.render.triangles };
const im = []; f.scene.traverse((o) => { if (o.isInstancedMesh) im.push(o); }); const naive = new THREE.Scene(); naive.add(new THREE.AmbientLight('#fff', 2)); const M = new THREE.Matrix4(); for (const o of im) for (let i = 0; i < o.count; i++) { o.getMatrixAt(i, M); const m = new THREE.Mesh(o.geometry, o.material); m.applyMatrix4(M); m.frustumCulled = false; naive.add(m); } r.render(naive, pc); window.naive = { calls: r.info.render.calls, triangles: r.info.render.triangles };
// GLSL wind through transform feedback.
const gl = document.createElement('canvas').getContext('webgl2'); const U = ${JSON.stringify(uniformsFor({ dir: [0.8, 0.6], base: 0.3, gusts: [{ at: 2, rise: 0.8, hold: 0.5, fall: 1.2, gain: 0.7 }], speed: 8 }, 0, 5.1, 1))};
const vs = '#version 300 es\\nprecision highp float; in vec3 p; in vec4 w; in vec2 root; out vec3 d;' + ${JSON.stringify(GLSL)} + 'void main(){ d = treeWind(p, w, root); gl_Position = vec4(0.); }';
const mk = (t, s) => { const q = gl.createShader(t); gl.shaderSource(q, s); gl.compileShader(q); if (!gl.getShaderParameter(q, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(q)); return q; };
const pr = gl.createProgram(); gl.attachShader(pr, mk(gl.VERTEX_SHADER, vs)); gl.attachShader(pr, mk(gl.FRAGMENT_SHADER, '#version 300 es\\nprecision highp float; out vec4 c; void main(){ c = vec4(1.); }')); gl.transformFeedbackVaryings(pr, ['d'], gl.INTERLEAVED_ATTRIBS); gl.linkProgram(pr); gl.useProgram(pr);
window.glslWind = (pts, t) => { const n = pts.length; const bind = (name, k, a) => { const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(a), gl.STATIC_DRAW); const l = gl.getAttribLocation(pr, name); gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l, k, gl.FLOAT, false, 0, 0); }; bind('p', 3, pts.flatMap((q) => q.p)); bind('w', 4, pts.flatMap((q) => q.w)); bind('root', 2, pts.flatMap((q) => q.root));
  const loc = (x) => gl.getUniformLocation(pr, x); gl.uniform1f(loc('uWindT'), t); gl.uniform1f(loc('uWindBase'), U.uWindBase); gl.uniform1f(loc('uWindSpeed'), U.uWindSpeed); gl.uniform1f(loc('uWindHeight'), U.uWindHeight); gl.uniform1f(loc('uWindGain'), U.uWindGain); gl.uniform2fv(loc('uWindDir'), U.uWindDir); gl.uniform4fv(loc('uGustA'), U.uGustA.flat()); gl.uniform1fv(loc('uGustG'), U.uGustG); gl.uniform1fv(loc('uOm'), U.uOm);
  const tf = gl.createTransformFeedback(), out = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, null); gl.bindTransformFeedback(gl.TRANSFORM_FEEDBACK, tf); gl.bindBufferBase(gl.TRANSFORM_FEEDBACK_BUFFER, 0, out); gl.bufferData(gl.TRANSFORM_FEEDBACK_BUFFER, n * 12, gl.STATIC_READ); gl.enable(gl.RASTERIZER_DISCARD); gl.beginTransformFeedback(gl.POINTS); gl.drawArrays(gl.POINTS, 0, n); gl.endTransformFeedback(); gl.disable(gl.RASTERIZER_DISCARD); gl.finish(); const r2 = new Float32Array(n * 3); gl.getBufferSubData(gl.TRANSFORM_FEEDBACK_BUFFER, 0, r2); return Array.from(r2); };
window.__ready = true;
</script>`);
  const server = await serve(TMP), cdp = await launch(undefined, { width: 256, height: 256, args: ['--disable-threaded-animation'] });
  try {
    await open(cdp, `http://127.0.0.1:${server.address().port}/f.html`);
    const info = await evaluate(cdp, 'window.info'), lods = [0, 1, 2].map((k) => e.m.triangles[`lod${k}`]);
    add('Three.js GLTFLoader: four scenes, the same triangles, _WIND on every mesh', info.length === 4 && info.map((q) => q.name).join() === 'LOD0,LOD1,LOD2,IMPOSTOR' && [0, 1, 2].every((k) => info[k].triangles === lods[k] && info[k].wind) && info[3].triangles === 4, info);
    const got = []; for (const k of [0, 2, 3]) { const a = (await evaluate(cdp, `window.cover(${k})`)).split('').map(Number), parts = k === 3 ? [{ mesh: e.ex.impostor, texture: e.ex.atlas, cutoff: 0.5 }] : rasterParts(e.tree, k), b = rasterize(parts, { yaw: 0, width: 256, height: 256, frame: e.ex.frame }).cover; got.push(r3(iou(a, b))); }
    add('Chrome draws the same silhouettes as our rasterizer', got[0] > 0.93 && got[1] > 0.93 && got[2] > 0.9, { iou: got });
    const inst = await evaluate(cdp, 'window.inst'), naive = await evaluate(cdp, 'window.naive');
    add('instancing: same triangles, far fewer draw calls', inst.triangles === naive.triangles && naive.calls === inst.calls * 120, { instanced: inst, naive });
    const rnd = (() => { let a = 5; return () => { a = (a * 48271) % 2147483647; return a / 2147483647; }; })(), pts = Array.from({ length: 400 }, () => ({ p: [rnd() * 4 - 2, rnd() * 5 - 0.3, rnd() * 4 - 2], w: [rnd(), rnd(), rnd(), rnd()], root: [rnd() * 20 - 10, rnd() * 20 - 10] }));
    let worst = 0; for (const t of [0, 0.73, 2.4, 3.9, 11.2]) { const q = await evaluate(cdp, `window.glslWind(${JSON.stringify(pts)}, ${t})`); pts.forEach((o, i) => { const d = displace(o.p, o.w, { dir: [0.8, 0.6], base: 0.3, gusts: [{ at: 2, rise: 0.8, hold: 0.5, fall: 1.2, gain: 0.7 }], speed: 8 }, t, o.root, 5.1, 1); for (let k = 0; k < 3; k++) worst = Math.max(worst, Math.abs(d[k] - q[i * 3 + k])); }); }
    add('the shader wind equals the JavaScript wind', worst < 1e-4, { worst_m: worst, samples: 400 * 5 });
  } catch (err) { add('Chrome checks ran', false, { error: String(err.message).slice(0, 400) }); } finally { await cdp.close(); server.close(); }
}

// ------------------------------------------------------------------ pictures and one sample file
{
  const server = await serve('../..'), cdp = await launch(undefined, { width: 1800, height: 640, args: ['--disable-threaded-animation'] });
  try {
    await open(cdp, `http://127.0.0.1:${server.address().port}/kit/treeforge/viewer.html?trees=hawthorn:4:spring,oak:4:summer,birch:6:autumn,poplar:3:autumn,pine:2:winter,hawthorn:5:winter&cols=6&gap=6.2&dist=52&ty=4.4&el=0.05&az=0&fov=17&wind=0.5&t=1.3`);
    writeFileSync(join(TMP, 's.png'), await screenshot(cdp)); execFileSync('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-y', '-i', join(TMP, 's.png'), '-q:v', '4', 'out/species.jpg']);
    add('species picture rendered', true, { file: 'out/species.jpg' });
  } catch (err) { add('species picture rendered', false, { error: String(err.message).slice(0, 300) }); } finally { await cdp.close(); server.close(); }
  writeFileSync('out/birch-6-autumn.glb', exportTree(makeTree({ species: 'birch', seed: 6, season: 'autumn' })).glb);
}
rmSync(TMP, { recursive: true, force: true });
const pass = checks.every((c) => c.pass);
writeFileSync('out/result.json', `${JSON.stringify({ pass, node: process.version, checks, measured: rows }, (k, v) => (typeof v === 'number' && !Number.isFinite(v) ? null : v), 1)}\n`);
console.log(`${checks.filter((c) => c.pass).length}/${checks.length} checks`);
process.exit(pass ? 0 : 1);

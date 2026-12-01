#!/usr/bin/env node
// Export every asset the page builds to world/assets/*.glb (positions, one color per material) and record the file, its
// hash and its measured bounds in world/manifest.json. The page is the author; these files are what other tools measure,
// walk and view.
//
//   node checks/assets.mjs            write
//   node checks/assets.mjs --check    exit 1 if any stored file or hash differs from what the page builds now
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { serve, launch, open, evaluate } from '../../lib/cdp.mjs';
import { format } from '../world/heights.mjs';

const HERE = dirname(fileURLToPath(import.meta.url)), FIX = join(HERE, '..'), ROOT = join(HERE, '../../..');

/** Parts: [{ name, color: [r, g, b] linear, position, index }] to a minimal glTF 2.0 binary. */
export function glb(parts, extras = {}) {
  const bin = [], views = [], acc = [], prims = [], mats = []; let size = 0;
  const push = (buf, target) => { const pad = (4 - (size % 4)) % 4; if (pad) { bin.push(Buffer.alloc(pad)); size += pad; } views.push({ buffer: 0, byteOffset: size, byteLength: buf.length, target }); bin.push(buf); size += buf.length; return views.length - 1; };
  for (const p of parts) {
    const f = Float32Array.from(p.position), n = f.length / 3, min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
    for (let i = 0; i < f.length; i++) { const k = i % 3; min[k] = Math.min(min[k], f[i]); max[k] = Math.max(max[k], f[i]); }
    const idx = n > 65535 ? Uint32Array.from(p.index) : Uint16Array.from(p.index);
    acc.push({ bufferView: push(Buffer.from(f.buffer), 34962), componentType: 5126, count: n, type: 'VEC3', min, max }); const a = acc.length - 1;
    acc.push({ bufferView: push(Buffer.from(idx.buffer), 34963), componentType: n > 65535 ? 5125 : 5123, count: idx.length, type: 'SCALAR' });
    mats.push({ name: p.name, pbrMetallicRoughness: { baseColorFactor: [...p.color.map((c) => Math.round(c * 1e4) / 1e4), 1], metallicFactor: 0, roughnessFactor: 0.85 } });
    prims.push({ attributes: { POSITION: a }, indices: acc.length - 1, material: mats.length - 1 });
  }
  const json = { asset: { version: '2.0', generator: 'miniature-world', extras }, scene: 0, scenes: [{ nodes: [0] }], nodes: [{ mesh: 0, name: extras.id }], meshes: [{ name: extras.id, primitives: prims }], materials: mats, accessors: acc, bufferViews: views, buffers: [{ byteLength: size + ((4 - (size % 4)) % 4) }] };
  let j = Buffer.from(JSON.stringify(json)); if (j.length % 4) j = Buffer.concat([j, Buffer.alloc(4 - (j.length % 4), 32)]);
  let b = Buffer.concat(bin); if (b.length % 4) b = Buffer.concat([b, Buffer.alloc(4 - (b.length % 4))]);
  const h = Buffer.alloc(12); h.writeUInt32LE(0x46546c67, 0); h.writeUInt32LE(2, 4); h.writeUInt32LE(28 + j.length + b.length, 8);
  const c = (n, t) => { const q = Buffer.alloc(8); q.writeUInt32LE(n, 0); q.writeUInt32LE(t, 4); return q; };
  return Buffer.concat([h, c(j.length, 0x4e4f534a), j, c(b.length, 0x004e4942), b]);
}

/** Runs in the page: one asset in its own frame, welded at 0.01 mm, colors averaged per material. */
export const GATHER = `(id) => {
  const { world } = window.__film, T = window.__three, g = id === 'heron' ? world.kite.root : world.objects.get(id); g.updateMatrixWorld(true);
  const inv = g.matrixWorld.clone().invert(), out = new Map(), v = new T.Vector3(), M = new T.Matrix4(), I = new T.Matrix4();
  g.traverse((o) => { if (!o.isMesh || !o.geometry.attributes.position || /needle|thread/.test(o.name) || (o.parent && /needle/.test(o.parent.name))) return;
    const key = o.name.split(':').pop() || 'part', P = o.geometry.attributes.position, X = o.geometry.index, C = o.geometry.attributes.color, n = o.isInstancedMesh ? o.count : 1;
    if (!out.has(key)) out.set(key, { name: key, sum: [0, 0, 0], w: 0, position: [], index: [], weld: new Map() }); const e = out.get(key);
    for (let k = 0; k < n; k++) { M.copy(inv).multiply(o.matrixWorld); let tint = null; if (o.isInstancedMesh) { o.getMatrixAt(k, I); M.multiply(I); if (o.instanceColor) tint = [o.instanceColor.getX(k), o.instanceColor.getY(k), o.instanceColor.getZ(k)]; if (Math.abs(I.determinant()) < 1e-9) continue; }
      const map = []; for (let i = 0; i < P.count; i++) { v.fromBufferAttribute(P, i).applyMatrix4(M); const q = [v.x, v.y, v.z].map((x) => Math.round(x * 1e5) / 1e5), s = q.join(); let j = e.weld.get(s); if (j === undefined) { j = e.position.length / 3; e.position.push(...q); e.weld.set(s, j); } map.push(j); for (let c = 0; c < 3; c++) e.sum[c] += (C ? C.array[i * C.itemSize + c] : 1) * (tint ? tint[c] : 1); e.w++; }
      const m = X ? X.count : P.count; for (let i = 0; i < m; i += 3) { const a = map[X ? X.getX(i) : i], b = map[X ? X.getX(i + 1) : i + 1], c = map[X ? X.getX(i + 2) : i + 2]; if (a !== b && b !== c && a !== c) e.index.push(a, b, c); } } });
  return [...out.values()].map((e) => ({ name: e.name, color: e.sum.map((x) => Math.min(1, x / e.w)), position: e.position, index: e.index }));
}`;

export async function gather(manifest) {
  const server = await serve(ROOT), cdp = await launch(undefined, { width: 320, height: 180, args: ['--disable-threaded-animation'] });
  try {
    await open(cdp, `http://127.0.0.1:${server.address().port}/fixtures/miniature-world/film.html?quality=export&noao=1&nodof=1`);
    const out = {};
    for (const a of manifest.assets) {
      const p = manifest.placements.find((q) => q.asset === a.id); if (!p || a.extras.generator === 'far_ridges') continue;
      out[a.id] = await evaluate(cdp, `(${GATHER})(${JSON.stringify(p.id)})`);
    }
    return out;
  } finally { await cdp.close(); server.close(); }
}

if (process.argv[1] && pathToFileURL(resolve(process.argv[1])).href === import.meta.url) {
  const file = join(FIX, 'world/manifest.json'), m = JSON.parse(readFileSync(file, 'utf8')), all = await gather(m), stale = []; let bytes = 0;
  mkdirSync(join(FIX, 'world/assets'), { recursive: true });
  for (const [id, parts] of Object.entries(all)) {
    const a = m.assets.find((q) => q.id === id), buf = glb(parts, { id, source: 'miniature-world page' }), sha = createHash('sha256').update(buf).digest('hex'), path = join(FIX, 'world/assets', `${id}.glb`);
    bytes += buf.length;
    if (process.argv.includes('--check')) { if (a.sha256 !== sha || !existsSync(path) || createHash('sha256').update(readFileSync(path)).digest('hex') !== sha) stale.push(id); continue; }
    writeFileSync(path, buf);
    const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
    for (const p of parts) for (let i = 0; i < p.position.length; i += 3) { const e = [p.position[i], -p.position[i + 2], p.position[i + 1]]; for (let k = 0; k < 3; k++) { lo[k] = Math.min(lo[k], e[k]); hi[k] = Math.max(hi[k], e[k]); } }
    const r = (x) => Math.round(x * 1e4) / 1e4; a.file = `assets/${id}.glb`; a.sha256 = sha; a.bounds_m = { min: lo.map(r), max: hi.map(r) };
  }
  if (process.argv.includes('--check')) { console.log(stale.length ? `FAIL stale: ${stale.join(', ')}` : `PASS ${Object.keys(all).length} assets match the page`); process.exitCode = stale.length ? 1 : 0; } else { writeFileSync(file, `${format(m)}\n`); console.log(`${Object.keys(all).length} assets, ${(bytes / 1024).toFixed(0)} KB`); }
}

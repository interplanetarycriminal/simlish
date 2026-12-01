// Pinned upstream builds and the measurement helpers used by every page (and by run.mjs in Node).
// Nothing here is upstream code. The browser fetches upstream files at run time and nothing is saved.
export const PINS = {
  three: { version: '0.187.0', url: 'https://cdn.jsdelivr.net/npm/three@0.187.0/build/three.module.js', sha256: 'EE9WFFiZciCUVWSQ14eq4GF8wvwzgvMd8C1yTqGu40E=' },
  eztree_npm: {
    version: '1.1.0', sha: '89083a033a354856acae05f8856bf37c6ebcfa9b',
    url: 'https://cdn.jsdelivr.net/npm/@dgreenheck/ez-tree@1.1.0/build/ez-tree.es.js',
    sha256: 'oIxRUEnvLyYG5XUjp12scPHuveV9XpchAdfc8PQtY6w=',
  },
  eztree_sha: {
    version: 'unpublished; its CHANGELOG calls it 2.0.0', sha: 'dcf309bd86bd521083d9c70f01f2de45fdc7c457',
    url: 'https://esm.sh/gh/dgreenheck/ez-tree@dcf309bd86bd521083d9c70f01f2de45fdc7c457/src/lib/index.js?external=three',
    raw: 'https://cdn.jsdelivr.net/gh/dgreenheck/ez-tree@dcf309bd86bd521083d9c70f01f2de45fdc7c457/',
  },
  model_viewer: {
    version: '4.4.0', sha: 'adc877c66f97e1498d8b19a8850976aee3d0197f', registrySha: '5cc277a497f6e13fc75ff4821da73164a12570c9',
    url: 'https://cdn.jsdelivr.net/npm/@google/model-viewer@4.4.0/dist/model-viewer.min.js',
    sha256: 'GLLnEQNapHBe4oFTClXcIzj/Be7T1wrhbVQQUoKnXtU=',
  },
  kaykit_city: {
    sha: '63976910ca04d16f0fc531b9c614244be8128713', repo: 'KayKit-Game-Assets/KayKit-City-Builder-Bits-1.0',
    assets: 'addons/kaykit_city_builder_bits/Assets/', texture: 'citybits_texture.png',
  },
  kaykit_furniture: {
    sha: '96d5930a8dbdb363409bbc2d3341718b00e17c9c', repo: 'KayKit-Game-Assets/KayKit-Furniture-Bits-1.0',
    assets: 'addons/kaykit_furniture_bits/Assets/', texture: 'furniturebits_texture.png',
  },
  playcanvas: {
    version: '2.24.3', note: 'the engine version SuperSplat 3.9.2 pins in package.json at 70bbed7',
    url: 'https://cdn.jsdelivr.net/npm/playcanvas@2.24.3/build/playcanvas.min.mjs',
    sha256: 'ABONYqfHvhsC4XiL/pcADFY3TCeiWNalRvLRuhlbEBU=',
  },
};
export const packUrl = (pack) => `https://cdn.jsdelivr.net/gh/${pack.repo}@${pack.sha}/${pack.assets}`;

/** A CDN that cannot be reached is NOT RUN. It must never look like a pass or like a defect of the tool. */
export class CdnError extends Error {
  constructor(url, why) { super(`CDN unreachable: ${url} (${why})`); this.cdn = true; this.url = url; }
}
const b64 = (buf) => btoa(String.fromCharCode(...new Uint8Array(buf)));
/** Fetch a pinned file, check its SHA-256 when one is pinned, and return what was found. */
export async function cdn(pin) {
  let res;
  try { res = await fetch(pin.url); } catch (e) { throw new CdnError(pin.url, e.message); }
  if (!res.ok) throw new CdnError(pin.url, `HTTP ${res.status}`);
  const buf = await res.arrayBuffer();
  const got = b64(await crypto.subtle.digest('SHA-256', buf));
  return { url: pin.url, bytes: buf.byteLength, sha256: got, hashMatchesPin: pin.sha256 ? got === pin.sha256 : null };
}
/** Run a page's setup. window.__ready is always set; window.__fail says whether it was the CDN or the page. */
export async function boot(setup) {
  try { await setup(); } catch (e) {
    const msg = String((e && e.message) || e);
    const net = Boolean(e && e.cdn) || /dynamically imported module|Importing a module script failed|Failed to fetch|NetworkError/i.test(msg);
    window.__fail = { kind: net ? 'cdn' : 'page', message: String((e && e.stack) || e).slice(0, 900) };
  }
  window.__ready = true;
}

export async function sha256hex(bytes) {
  const d = await crypto.subtle.digest('SHA-256', bytes);
  return [...new Uint8Array(d)].map((v) => v.toString(16).padStart(2, '0')).join('');
}
/** SHA-256 over the raw attribute and index bytes: the exact numbers, not a rounded summary. */
export function geometryHash(geometries) {
  const views = [];
  for (const g of geometries) {
    for (const name of ['position', 'normal', 'uv']) if (g.attributes[name]) views.push(g.attributes[name].array);
    if (g.index) views.push(g.index.array);
  }
  const out = new Uint8Array(views.reduce((n, v) => n + v.byteLength, 0));
  let o = 0;
  for (const v of views) { out.set(new Uint8Array(v.buffer, v.byteOffset, v.byteLength), o); o += v.byteLength; }
  return sha256hex(out);
}

/** Triangle-level measurements from raw arrays (our own math; no three.js helpers). */
export function measureMesh(position, normal, index) {
  const n = index ? index.length : position.length / 3;
  const at = (i) => (index ? index[i] : i);
  const verts = position.length / 3;
  const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
  let nan = 0, badNormals = 0, outOfRange = 0, degenerate = 0, against = 0, area = 0, maxIndex = 0;
  for (let i = 0; i < position.length; i++) {
    const v = position[i];
    if (!Number.isFinite(v)) { nan++; continue; }
    const k = i % 3;
    if (v < min[k]) min[k] = v;
    if (v > max[k]) max[k] = v;
  }
  if (normal) {
    for (let i = 0; i < normal.length; i += 3) {
      const l = Math.hypot(normal[i], normal[i + 1], normal[i + 2]);
      if (!(Math.abs(l - 1) < 0.01)) badNormals++;
    }
  }
  const edges = new Map();
  const key = (p) => `${Math.round(p[0] * 1e5)},${Math.round(p[1] * 1e5)},${Math.round(p[2] * 1e5)}`;
  for (let t = 0; t < n; t += 3) {
    const ia = at(t), ib = at(t + 1), ic = at(t + 2);
    maxIndex = Math.max(maxIndex, ia, ib, ic);
    if (ia >= verts || ib >= verts || ic >= verts) { outOfRange++; continue; }
    const a = [position[3 * ia], position[3 * ia + 1], position[3 * ia + 2]];
    const b = [position[3 * ib], position[3 * ib + 1], position[3 * ib + 2]];
    const c = [position[3 * ic], position[3 * ic + 1], position[3 * ic + 2]];
    const u = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], v = [c[0] - a[0], c[1] - a[1], c[2] - a[2]];
    const x = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]];
    const len = Math.hypot(...x);
    area += len / 2;
    // Degenerate: the height over the longest edge is under one millionth of that edge (scale free).
    const longest = Math.max(Math.hypot(...u), Math.hypot(...v), Math.hypot(c[0] - b[0], c[1] - b[1], c[2] - b[2]));
    if (!(len > 1e-6 * longest * longest)) { degenerate++; continue; }
    if (normal) {
      const s = [0, 1, 2].map((k) => normal[3 * ia + k] + normal[3 * ib + k] + normal[3 * ic + k]);
      if (s[0] * x[0] + s[1] * x[1] + s[2] * x[2] < 0) against++;
    }
    const ks = [key(a), key(b), key(c)];
    for (let e = 0; e < 3; e++) {
      const p = ks[e], q = ks[(e + 1) % 3], id = p < q ? `${p}|${q}` : `${q}|${p}`;
      edges.set(id, (edges.get(id) || 0) + 1);
    }
  }
  let boundary = 0, nonManifold = 0;
  for (const c of edges.values()) { if (c === 1) boundary++; else if (c > 2) nonManifold++; }
  return {
    vertices: verts, triangles: n / 3, min, max, size: max.map((v, k) => v - min[k]), area, nanValues: nan, badNormals,
    indicesOutOfRange: outOfRange, maxIndex, degenerateTriangles: degenerate, normalsAgainstWinding: against,
    boundaryEdges: boundary, nonManifoldEdges: nonManifold,
  };
}

// --- Our own minimal GLB reader: a second implementation to check three's exporter and model-viewer against. ---
export function readGLB(buf) {
  const u8 = buf instanceof Uint8Array ? buf : new Uint8Array(buf);
  const dv = new DataView(u8.buffer, u8.byteOffset, u8.byteLength);
  if (dv.getUint32(0, true) !== 0x46546c67) throw new Error('not a GLB');
  const jl = dv.getUint32(12, true);
  const json = JSON.parse(new TextDecoder().decode(u8.subarray(20, 20 + jl)));
  const bo = 20 + jl;
  const bin = bo + 8 <= u8.byteLength ? u8.subarray(bo + 8, bo + 8 + dv.getUint32(bo, true)) : new Uint8Array(0);
  return { json, bin };
}
const COMP = { 5120: [1, 'getInt8', 127], 5121: [1, 'getUint8', 255], 5122: [2, 'getInt16', 32767], 5123: [2, 'getUint16', 65535], 5125: [4, 'getUint32', 1], 5126: [4, 'getFloat32', 1] };
const NUM = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 };
export function readAccessor({ json, bin }, i) {
  const a = json.accessors[i], bv = json.bufferViews[a.bufferView], [size, get, norm] = COMP[a.componentType], k = NUM[a.type];
  const stride = bv.byteStride || size * k, base = (bv.byteOffset || 0) + (a.byteOffset || 0);
  const dv = new DataView(bin.buffer, bin.byteOffset, bin.byteLength), out = new Float64Array(a.count * k);
  for (let e = 0; e < a.count; e++) {
    for (let c = 0; c < k; c++) {
      const v = dv[get](base + e * stride + c * size, true);
      out[e * k + c] = a.normalized ? Math.max(v / norm, -1) : v;
    }
  }
  return out;
}
const mul = (a, b) => {
  const o = new Array(16).fill(0);
  for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) for (let k = 0; k < 4; k++) o[c * 4 + r] += a[k * 4 + r] * b[c * 4 + k];
  return o;
};
export function trs(n) {
  if (n.matrix) return n.matrix.slice();
  const [tx, ty, tz] = n.translation || [0, 0, 0], [x, y, z, w] = n.rotation || [0, 0, 0, 1], [sx, sy, sz] = n.scale || [1, 1, 1];
  return [(1 - 2 * (y * y + z * z)) * sx, 2 * (x * y + z * w) * sx, 2 * (x * z - y * w) * sx, 0,
    2 * (x * y - z * w) * sy, (1 - 2 * (x * x + z * z)) * sy, 2 * (y * z + x * w) * sy, 0,
    2 * (x * z + y * w) * sz, 2 * (y * z - x * w) * sz, (1 - 2 * (x * x + y * y)) * sz, 0, tx, ty, tz, 1];
}
const apply = (m, x, y, z) => [m[0] * x + m[4] * y + m[8] * z + m[12], m[1] * x + m[5] * y + m[9] * z + m[13], m[2] * x + m[6] * y + m[10] * z + m[14]];
/** World bounds and triangle count of the default scene in its stored pose. Skinned vertices go through the joint matrices. */
export function glbBounds(glb) {
  const { json } = glb;
  const world = new Array(json.nodes.length);
  const visit = (i, parent) => { world[i] = mul(parent, trs(json.nodes[i])); for (const c of json.nodes[i].children || []) visit(c, world[i]); };
  for (const r of json.scenes[json.scene || 0].nodes) visit(r, [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]);
  const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
  let triangles = 0;
  json.nodes.forEach((n, i) => {
    if (n.mesh === undefined || !world[i]) return;
    let joints = null;
    if (n.skin !== undefined) {
      const s = json.skins[n.skin], ibm = readAccessor(glb, s.inverseBindMatrices);
      joints = s.joints.map((j, k) => mul(world[j], [...ibm.subarray(k * 16, k * 16 + 16)]));
    }
    for (const p of json.meshes[n.mesh].primitives) {
      const pos = readAccessor(glb, p.attributes.POSITION);
      triangles += (p.indices !== undefined ? json.accessors[p.indices].count : pos.length / 3) / 3;
      const J = joints && p.attributes.JOINTS_0 !== undefined ? readAccessor(glb, p.attributes.JOINTS_0) : null;
      const W = J ? readAccessor(glb, p.attributes.WEIGHTS_0) : null;
      for (let v = 0; v < pos.length / 3; v++) {
        const x = pos[3 * v], y = pos[3 * v + 1], z = pos[3 * v + 2];
        let q;
        if (J) {
          q = [0, 0, 0];
          let ws = 0;
          for (let k = 0; k < 4; k++) {
            const w = W[4 * v + k];
            if (!w) continue;
            ws += w;
            const r = apply(joints[J[4 * v + k]], x, y, z);
            q[0] += w * r[0]; q[1] += w * r[1]; q[2] += w * r[2];
          }
          q = q.map((c) => c / ws);
        } else q = apply(world[i], x, y, z);
        for (let k = 0; k < 3; k++) { if (q[k] < min[k]) min[k] = q[k]; if (q[k] > max[k]) max[k] = q[k]; }
      }
    }
  });
  return { min, max, size: max.map((v, k) => v - min[k]), triangles };
}
/** Put images side by side with captions, in the page, so no image tool is needed. */
export async function contactSheet(urls, { cols = urls.length, w, h, captions = [], background = '#efe6d6' } = {}) {
  const imgs = await Promise.all(urls.map(async (u) => createImageBitmap(await (await fetch(u)).blob())));
  const W = w || imgs[0].width, H = h || imgs[0].height, bar = captions.length ? 30 : 0, rows = Math.ceil(imgs.length / cols);
  const c = new OffscreenCanvas(cols * W, rows * (H + bar)), g = c.getContext('2d');
  g.fillStyle = background;
  g.fillRect(0, 0, c.width, c.height);
  imgs.forEach((im, i) => {
    const x = (i % cols) * W, y = Math.floor(i / cols) * (H + bar), k = Math.max(W / im.width, H / im.height), sw = W / k, sh = H / k;
    g.drawImage(im, (im.width - sw) / 2, (im.height - sh) / 2, sw, sh, x, y, W, H);
    if (bar) { g.fillStyle = '#2e2a25'; g.font = '600 14px system-ui, sans-serif'; g.textBaseline = 'middle'; g.fillText(captions[i] || '', x + 12, y + H + bar / 2); }
  });
  const b = await c.convertToBlob({ type: 'image/png' });
  return new Promise((ok) => { const f = new FileReader(); f.onload = () => ok(f.result); f.readAsDataURL(b); });
}
export const fetchedModules = () => [...new Set(performance.getEntriesByType('resource').map((e) => e.name).filter((u) => /^https:/.test(u)))];

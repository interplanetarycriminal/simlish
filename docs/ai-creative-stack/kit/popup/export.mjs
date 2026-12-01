// popup export: GLB with the fold baked as rigid node animation, and a printable cut-and-fold SVG.
import { solveAnchored, solve, at, toLocal } from './core.mjs';
import { stageAt, filmOf, tabsAt } from './stage.mjs';
import { panelMesh, artBox } from './mesh.mjs';

const r2 = (v) => { const n = Math.round(v * 100) / 100; return Object.is(n, -0) ? 0 : n; };

// ---------------------------------------------------------------- texture atlas layout
/** Shelf-pack panel art boxes into a square atlas. Returns { size, ppm, cells: { id: [x, y, w, h] } } in pixels, origin top left. */
export function packAtlas(K, size = 1024, pad = 2) {
  const items = Object.values(K.panels).map((P) => { const b = artBox(P); return { id: P.id, w: b[2] - b[0], h: b[3] - b[1] }; }).sort((a, b) => b.h - a.h);
  const attempt = (ppm) => {
    const cells = {}; let x = pad, y = pad + 10, row = 0;
    for (const it of items) {
      const w = Math.ceil(it.w * ppm), h = Math.ceil(it.h * ppm);
      if (w + 2 * pad > size) return null;
      if (x + w + pad > size) { x = pad; y += row + pad; row = 0; }
      if (y + h + pad > size) return null;
      cells[it.id] = [x, y, w, h]; x += w + pad; row = Math.max(row, h);
    }
    return cells;
  };
  let lo = 0.05, hi = 20;
  for (let i = 0; i < 40; i++) { const m = (lo + hi) / 2; if (attempt(m)) lo = m; else hi = m; }
  return { size, ppm: lo, cells: attempt(lo) };
}

// ---------------------------------------------------------------- GLB
/** Unit quaternion [x, y, z, w] of the rotation whose matrix columns are f.x, f.y, f.z. */
export function quatOf(f) {
  const [m00, m10, m20] = f.x, [m01, m11, m21] = f.y, [m02, m12, m22] = f.z, tr = m00 + m11 + m22;
  let q;
  if (tr > 0) { const s = Math.sqrt(tr + 1) * 2; q = [(m21 - m12) / s, (m02 - m20) / s, (m10 - m01) / s, s / 4]; }
  else if (m00 > m11 && m00 > m22) { const s = Math.sqrt(1 + m00 - m11 - m22) * 2; q = [s / 4, (m01 + m10) / s, (m02 + m20) / s, (m21 - m12) / s]; }
  else if (m11 > m22) { const s = Math.sqrt(1 + m11 - m00 - m22) * 2; q = [(m01 + m10) / s, s / 4, (m12 + m21) / s, (m02 - m20) / s]; }
  else { const s = Math.sqrt(1 + m22 - m00 - m11) * 2; q = [(m02 + m20) / s, (m12 + m21) / s, s / 4, (m10 - m01) / s]; }
  const l = Math.hypot(...q); return q.map((v) => v / l);
}

/** Share the vertices of a cut edge (averaged normals), which halves its size. */
function weld(g) {
  const key = new Map(), out = { pos: [], nor: [], uv: [], idx: [] }, map = [];
  for (let i = 0; i < g.pos.length / 3; i++) {
    const p = g.pos.slice(3 * i, 3 * i + 3), k = p.join(',');
    if (!key.has(k)) { key.set(k, out.pos.length / 3); out.pos.push(...p); out.nor.push(0, 0, 0); out.uv.push(g.uv[2 * i], g.uv[2 * i + 1]); }
    const j = key.get(k); map.push(j); for (let c = 0; c < 3; c++) out.nor[3 * j + c] += g.nor[3 * i + c];
  }
  for (let j = 0; j < out.nor.length; j += 3) { const l = Math.hypot(out.nor[j], out.nor[j + 1], out.nor[j + 2]); if (l > 1e-6) for (let c = 0; c < 3; c++) out.nor[j + c] /= l; else { out.nor[j] = 1; out.nor[j + 1] = 0; out.nor[j + 2] = 0; } }
  out.idx = g.idx.map((i) => map[i]);
  return out;
}

/** Build a GLB. atlas: { layout, jpeg: Buffer } or null for flat colors. Units: meters, y up. */
export function buildGlb(K, atlas, opts = {}) {
  const { spec } = K, film = filmOf(spec), T = spec.paper.thickness, fps = opts.fps || film.fps / 2;
  const bin = []; let offset = 0;
  const views = [], accessors = [], meshes = [], nodes = [], materials = [];
  const view = (buf, target) => { const pad = (4 - (offset % 4)) % 4; if (pad) { bin.push(Buffer.alloc(pad)); offset += pad; } bin.push(buf); views.push({ buffer: 0, byteOffset: offset, byteLength: buf.length, ...(target ? { target } : {}) }); offset += buf.length; return views.length - 1; };
  const accessor = (arr, comps, type, ct, target, minmax, normalized) => {
    const buf = Buffer.from(arr.buffer, arr.byteOffset, arr.byteLength), a = { bufferView: view(buf, target), componentType: ct, count: arr.length / comps, type, ...(normalized ? { normalized: true } : {}) };
    if (minmax) { a.min = []; a.max = []; for (let k = 0; k < comps; k++) { let lo = Infinity, hi = -Infinity; for (let i = k; i < arr.length; i += comps) { lo = Math.min(lo, arr[i]); hi = Math.max(hi, arr[i]); } a.min.push(lo); a.max.push(hi); } }
    accessors.push(a); return accessors.length - 1;
  };
  if (atlas) materials.push({ name: 'paper', pbrMetallicRoughness: { baseColorTexture: { index: 0 }, metallicFactor: 0, roughnessFactor: 0.92 }, doubleSided: false });
  else materials.push({ name: 'paper', pbrMetallicRoughness: { baseColorFactor: [0.85, 0.78, 0.66, 1], metallicFactor: 0, roughnessFactor: 0.92 } });
  materials.push({ name: 'cloth', pbrMetallicRoughness: { baseColorFactor: [0.014, 0.029, 0.102, 1], metallicFactor: 0, roughnessFactor: 0.8 } });
  const addMesh = (name, groups, mat, cell) => {
    const pos = [], nor = [], uv = [], idx = [];
    for (const [key, g0] of Object.entries(groups)) {
      const g = key === 'edge' ? weld(g0) : g0, o = pos.length / 3; pos.push(...g.pos); nor.push(...g.nor);
      for (let i = 0; i < g.uv.length; i += 2) {
        if (!cell) uv.push(0, 0);
        else if (key === 'front') uv.push((cell[0] + g.uv[i] * cell[2]) / atlas.layout.size, (cell[1] + (1 - g.uv[i + 1]) * cell[3]) / atlas.layout.size);
        else uv.push((key === 'back' ? 3 : 9) / atlas.layout.size, 3 / atlas.layout.size); // swatches in the top strip
      }
      for (const i of g.idx) idx.push(o + i);
    }
    const prim = { attributes: { POSITION: accessor(new Float32Array(pos), 3, 'VEC3', 5126, 34962, true), NORMAL: accessor(new Float32Array(nor), 3, 'VEC3', 5126, 34962), TEXCOORD_0: accessor(Uint16Array.from(uv, (v) => Math.round(Math.min(1, Math.max(0, v)) * 65535)), 2, 'VEC2', 5123, 34962, false, true) }, indices: accessor(pos.length / 3 > 65535 ? new Uint32Array(idx) : new Uint16Array(idx), 1, 'SCALAR', pos.length / 3 > 65535 ? 5125 : 5123, 34963), material: mat };
    meshes.push({ name, primitives: [prim] });
    return meshes.length - 1;
  };
  const ids = Object.keys(K.panels);
  const node = {};
  for (const id of ids) {
    const m = addMesh(id, panelMesh(K.panels[id], T), 0, atlas ? atlas.layout.cells[id] : null);
    nodes.push({ name: id, mesh: m, extras: { kind: K.panels[id].kind, mechanism: K.panels[id].mech || null, front: K.panels[id].front } }); node[id] = nodes.length - 1;
  }
  const board = (spec.cover && spec.cover.board) || 0, oh = (spec.cover && spec.cover.overhang) || 3;
  if (board) for (const k of ['A', 'B']) {
    const W = spec.page.width + oh, D = spec.page.depth / 2 + oh, n = k === 'A' ? 1 : -1, z1 = -(T / 2) * n, z0 = -(T / 2 + board) * n;
    const pos = [], nor = [], idx = [], lo = Math.min(z0, z1), hi = Math.max(z0, z1);
    const face = (a, b, c, d, nn) => { const o = pos.length / 3; for (const p of [a, b, c, d]) { pos.push(...p); nor.push(...nn); } idx.push(o, o + 1, o + 2, o, o + 2, o + 3); };
    face([-D, 0, hi], [D, 0, hi], [D, W, hi], [-D, W, hi], [0, 0, 1]); face([-D, W, lo], [D, W, lo], [D, 0, lo], [-D, 0, lo], [0, 0, -1]);
    face([-D, 0, lo], [D, 0, lo], [D, 0, hi], [-D, 0, hi], [0, -1, 0]); face([D, W, lo], [-D, W, lo], [-D, W, hi], [D, W, hi], [0, 1, 0]);
    face([D, 0, lo], [D, W, lo], [D, W, hi], [D, 0, hi], [1, 0, 0]); face([-D, W, lo], [-D, 0, lo], [-D, 0, hi], [-D, W, hi], [-1, 0, 0]);
    const m = addMesh(`board.${k}`, { back: { pos, nor, uv: new Array(pos.length / 3 * 2).fill(0), idx } }, 1, null);
    nodes.push({ name: `board.${k}`, mesh: m, extras: { kind: 'board' } });
    nodes[node[`page.${k}`]].children = [nodes.length - 1];
  }
  // keyframes: one per second film frame while the book moves; rigid interpolation between them stays within a few hundredths of a millimeter
  const moving = [], total = Math.round(film.duration * fps);
  let prev = null;
  for (let i = 0; i <= total; i++) { const t = i / fps, d = stageAt(spec, t).deg; if (prev === null || i === total || Math.abs(d - prev) > 1e-9 || Math.abs(stageAt(spec, Math.min(film.duration, (i + 1) / fps)).deg - d) > 1e-9) moving.push(i); prev = d; }
  const times = new Float32Array(moving.map((i) => i / fps)), tAcc = accessor(times, 1, 'SCALAR', 5126, undefined, true);
  const samplers = [], channels = [], sol = moving.map((i) => solveAnchored(K, stageAt(spec, i / fps).deg));
  for (const id of ids) {
    const tr = new Float32Array(moving.length * 3), ro = new Float32Array(moving.length * 4); let last = null;
    sol.forEach((s, i) => { const f = s.frames[id]; let q = quatOf(f); if (last && q[0] * last[0] + q[1] * last[1] + q[2] * last[2] + q[3] * last[3] < 0) q = q.map((v) => -v); last = q; tr.set(f.o, 3 * i); ro.set(q, 4 * i); });
    nodes[node[id]].translation = [...tr.slice(-3)]; nodes[node[id]].rotation = [...ro.slice(-4)];
    const vary = (a, n) => { for (let i = n; i < a.length; i++) if (Math.abs(a[i] - a[i % n]) > 1e-7) return true; return false; };
    for (const [path, arr, comps, type] of [['translation', tr, 3, 'VEC3'], ['rotation', ro, 4, 'VEC4']]) {
      if (!vary(arr, comps)) continue;
      samplers.push({ input: tAcc, output: accessor(arr, comps, type, 5126), interpolation: 'LINEAR' });
      channels.push({ sampler: samplers.length - 1, target: { node: node[id], path } });
    }
  }
  const s = Math.SQRT1_2;
  nodes.push({ name: spec.name || 'popup', children: ids.map((id) => node[id]), scale: [0.001, 0.001, 0.001], rotation: [-s, 0, 0, s], extras: { units: 'millimeters under a 0.001 scale', openDegrees: spec.open, note: 'Panels are rigid nodes. Pull strips slide through slots and are not exported.' } });
  const gltf = { asset: { version: '2.0', generator: 'popup kit' }, scene: 0, scenes: [{ nodes: [nodes.length - 1] }], nodes, meshes, materials, accessors, bufferViews: views, buffers: [], animations: channels.length ? [{ name: 'fold-open', samplers, channels }] : undefined };
  if (atlas) { gltf.images = [{ bufferView: view(atlas.jpeg), mimeType: 'image/jpeg' }]; gltf.textures = [{ source: 0, sampler: 0 }]; gltf.samplers = [{ magFilter: 9729, minFilter: 9987, wrapS: 33071, wrapT: 33071 }]; }
  const body = Buffer.concat(bin), padB = Buffer.alloc((4 - (body.length % 4)) % 4), binChunk = Buffer.concat([body, padB]);
  gltf.buffers.push({ byteLength: binChunk.length });
  let json = Buffer.from(JSON.stringify(gltf)); json = Buffer.concat([json, Buffer.alloc((4 - (json.length % 4)) % 4, 0x20)]);
  const head = Buffer.alloc(12); head.writeUInt32LE(0x46546c67, 0); head.writeUInt32LE(2, 4); head.writeUInt32LE(12 + 8 + json.length + 8 + binChunk.length, 8);
  const ch = (len, type) => { const b = Buffer.alloc(8); b.writeUInt32LE(len, 0); b.writeUInt32LE(type, 4); return b; };
  return Buffer.concat([head, ch(json.length, 0x4e4f534a), json, ch(binChunk.length, 0x004e4942), binChunk]);
}

// ---------------------------------------------------------------- fold types
/** Mountain or valley of every ridge, seen from the printed face of its first panel. */
export function foldTypes(K) {
  const out = {};
  for (const h of solve(K, K.spec.open * 0.5).hinges) if (h.kind === 'ridge' && h.id !== 'spine') out[h.id] = K.panels[h.panels[0]].front * (h.zIn ?? 1) > 0 ? 'valley' : 'mountain';
  return out;
}

// ---------------------------------------------------------------- printable pattern
/** Print-size drawing: 0.1 mm coordinates, and no strokes thinner than a printer can hold. */
const slim = (markup) => markup.replace(/<path [^>]*stroke-width="0\.(?:[01]\d*|2[0-4]?)"[^>]*\/>/g, '').replace(/(\d+\.\d)\d+/g, '$1').replace(/ stroke-linecap="round" stroke-linejoin="round"/g, '');
const apply = (m, p) => [m[0] * p[0] + m[2] * p[1] + m[4], m[1] * p[0] + m[3] * p[1] + m[5]];
/** Flat layout of one piece: panel-local to piece coordinates, printed face up, y up. */
export function pieceLayout(piece) {
  const M = {}; let y = 0;
  for (const c of piece.chain) {
    if (c.kind === 'strip') { M[c.panel] = c.up ? [1, 0, 0, 1, 0, y] : [1, 0, 0, -1, 0, y + c.width]; y += c.width; }
    else if (c.kind === 'fan') {
      const first = c === piece.chain[0];
      if (first) { const a = Math.PI / 2 - c.beta; M[c.panel] = [Math.cos(a), Math.sin(a), -Math.sin(a), Math.cos(a), 0, 0]; }
      else { const a = Math.PI / 2 + c.beta; M[c.panel] = [Math.cos(a), Math.sin(a), Math.sin(a), -Math.cos(a), 0, 0]; }
    } else M[c.panel] = [1, 0, 0, 1, 0, 0];
  }
  if (piece.mirror) for (const k of Object.keys(M)) { M[k][0] *= -1; M[k][2] *= -1; M[k][4] *= -1; }
  return M;
}

export function buildPattern(K, art, { sheet = [297, 210], gap = 8 } = {}) {
  const ref = solve(K, K.spec.open * 0.5), folds = foldTypes(K), pieces = [];
  const D = K.spec.page.depth, W = K.spec.page.width;
  const hingesOf = (id) => ref.hinges.filter((h) => h.panels.includes(id));
  const pt = (ln, s) => [ln[0][0] + (ln[1][0] - ln[0][0]) * s, ln[0][1] + (ln[1][1] - ln[0][1]) * s];
  const all = [...['A', 'B'].map((k) => ({ id: `page-${k === 'A' ? 'left' : 'right'}`, chain: [{ panel: `page.${k}`, kind: 'flat' }], mirror: k === 'B', page: true })), ...K.pieces];
  for (const piece of all) {
    const M = pieceLayout(piece), g = { art: [], cut: [], mountain: [], valley: [], glue: [], guide: [], clip: [] };
    let box = [Infinity, Infinity, -Infinity, -Infinity];
    const grow = (p) => { box = [Math.min(box[0], p[0]), Math.min(box[1], p[1]), Math.max(box[2], p[0]), Math.max(box[3], p[1])]; };
    for (const c of piece.chain) {
      const P = K.panels[c.panel], m = M[c.panel];
      if (P.kind === 'arm' || P.kind === 'disc') { // a single loose part: mirror it if its printed face is the -z side
        if (P.front < 0) { m[0] *= -1; m[2] *= -1; }
      }
      const hs = hingesOf(c.panel).filter((h) => h.id !== 'spine');
      const lines = hs.map((h) => { const second = h.panels[1] === c.panel; if (h.kind === 'glue' && !second) return null; if (h.seat) return null; const ln = second && h.kind === 'ridge' ? h.lineB : h.line; return { h, a: pt(ln, h.range[0]), b: pt(ln, h.range[1]), ridge: h.kind === 'ridge' }; }).filter(Boolean);
      // An outline edge is a fold, not a cut, when it lies along the hinge line and overlaps the hinge for most of its length.
      const onLine = (p, q, L) => {
        const dx = L.b[0] - L.a[0], dy = L.b[1] - L.a[1], l = Math.hypot(dx, dy), ux = dx / l, uy = dy / l;
        const off = (v) => Math.abs(ux * (v[1] - L.a[1]) - uy * (v[0] - L.a[0])), s = (v) => ux * (v[0] - L.a[0]) + uy * (v[1] - L.a[1]);
        if (off(p) > 0.05 || off(q) > 0.05) return false;
        const lo = Math.min(s(p), s(q)), hi = Math.max(s(p), s(q));
        return Math.min(hi, l) - Math.max(lo, 0) > 0.5 * (hi - lo);
      };
      const ring = P.outline, n = ring.length;
      ring.forEach((p) => grow(apply(m, p)));
      let run = [];
      const flush = () => { if (run.length > 1) g.cut.push(run.slice()); run = []; };
      for (let i = 0; i < n; i++) {
        const p = ring[i], q = ring[(i + 1) % n], L = lines.find((x) => onLine(p, q, x));
        if (L) {
          flush();
          const seg = [apply(m, p), apply(m, q)];
          if (L.ridge) { if (L.h.panels[0] === c.panel) g[folds[L.h.id]].push(seg); }
          else { // glue edge with a tab
            g.mountain.push(seg);
            const dx = q[0] - p[0], dy = q[1] - p[1], l = Math.hypot(dx, dy), nx = -dy / l, ny = dx / l, cx = P.outline.reduce((s, v) => s + v[0], 0) / n, cy = P.outline.reduce((s, v) => s + v[1], 0) / n;
            const s = nx * (cx - p[0]) + ny * (cy - p[1]) > 0 ? -1 : 1, w = Math.min(6, l * 0.4), k = Math.min(w, l * 0.22);
            const tab = [p, [p[0] + dx / l * k + s * nx * w, p[1] + dy / l * k + s * ny * w], [q[0] - dx / l * k + s * nx * w, q[1] - dy / l * k + s * ny * w], q].map((v) => apply(m, v));
            tab.forEach(grow); g.glue.push(tab); g.cut.push(tab);
          }
        } else { if (!run.length) run.push(apply(m, p)); run.push(apply(m, q)); }
      }
      flush();
      for (const hole of P.holes) g.cut.push([...hole, hole[0]].map((v) => apply(m, v)));
      g.clip.push({ id: c.panel, d: ring.map((p) => apply(m, p)) });
      g.art.push({ id: c.panel, m, markup: art && art.panelArt ? art.panelArt(c.panel) : '' });
      // where other pieces are glued onto this panel
      for (const h of hingesOf(c.panel)) if (h.kind === 'glue' && h.panels[0] === c.panel) {
        const seg = h.range.map((s) => { const w = toLocal(ref.frames[c.panel], at(ref.frames[h.panels[1]], ...pt(h.line, s))); return apply(m, [w[0], w[1]]); });
        g.guide.push({ seg, label: h.id });
      }
      for (const s of ref.straps) if (s.anchorPanel === c.panel || s.carrier === c.panel) { const w = toLocal(ref.frames[c.panel], s.anchorPanel === c.panel ? s.anchor : s.slot); g.guide.push({ seg: [apply(m, [w[0] - 2.5, w[1]]), apply(m, [w[0] + 2.5, w[1]])], label: s.anchorPanel === c.panel ? `${s.id} strip anchor` : `${s.id} strip guide` }); }
    }
    for (const P of Object.values(K.panels)) if (P.tab && M[P.rides]) { // where the pin of a hand-pulled sheet sits and slides
      const film = filmOf(K.spec), q = (film.tabs || {})[P.mech], [px, py] = P.tab.pin;
      const way = Array.from({ length: 13 }, (_, i) => { const s = q ? tabsAt(film, film.duration * i / 12)[P.mech] : { dx: 0, dy: 0 }; return apply(M[P.rides], [px + s.dx, py + s.dy]); });
      g.guide.push({ seg: [apply(M[P.rides], [px + 0.8, py]), ...way], label: `${P.mech} pin and slot` });
    }
    if (piece.strap) { const y0 = box[1] - 6 - piece.strap.width, x0 = box[0]; const r = [[x0, y0], [x0 + piece.strap.length + 8, y0], [x0 + piece.strap.length + 8, y0 + piece.strap.width], [x0, y0 + piece.strap.width]]; r.forEach(grow); g.cut.push([...r, r[0]]); g.valley.push([[x0 + 8, y0], [x0 + 8, y0 + piece.strap.width]]); }
    pieces.push({ piece, g, box, w: box[2] - box[0], h: box[3] - box[1], size: [0, 0] });
  }
  // shelf packing over sheets; pages get their own
  const sheets = [];
  const order = pieces.slice().sort((a, b) => (b.piece.page ? 1 : 0) - (a.piece.page ? 1 : 0) || b.h - a.h);
  const head = 16, M0 = 8;
  let cur = null;
  const open = () => { cur = { items: [], x: M0, y: head, row: 0 }; sheets.push(cur); };
  const notes = [];
  for (const it of order) {
    const turn = it.w > sheet[0] - 2 * M0 || it.h > sheet[1] - head - M0 ? it.h <= sheet[0] - 2 * M0 && it.w <= sheet[1] - head - M0 : false;
    const w = turn ? it.h : it.w, h = turn ? it.w : it.h;
    if (w > sheet[0] - 2 * M0 || h > sheet[1] - head - M0) notes.push(`${it.piece.id} is larger than one ${sheet.join(' x ')} mm sheet`);
    let placed = false;
    if (!it.piece.page) for (const s of sheets) {
      if (s.page) continue;
      for (const row of s.rows) if (row.x + w <= sheet[0] - M0 && h <= row.h) { s.items.push({ it, x: row.x, y: row.y, turn }); row.x += w + gap; placed = true; break; }
      if (placed) break;
      if (s.y + h <= sheet[1] - M0) { s.rows.push({ x: M0 + w + gap, y: s.y, h }); s.items.push({ it, x: M0, y: s.y, turn }); s.y += h + gap; placed = true; break; }
    }
    if (!placed) { open(); Object.assign(cur, { page: !!it.piece.page, rows: [{ x: M0 + w + gap, y: head, h }], y: head + h + gap }); cur.items.push({ it, x: M0, y: head, turn }); }
  }
  const total = sheets.length, H = total * (sheet[1] + 10) - 10;
  const f = (list, close) => 'M' + list.map((p) => `${r2(p[0])} ${r2(p[1])}`).join('L') + (close ? 'Z' : '');
  let defs = '', body = '', shared = {}, nextId = 0;
  sheets.forEach((s, si) => {
    const sy = si * (sheet[1] + 10);
    body += `<g transform="translate(0 ${sy})"><rect width="${sheet[0]}" height="${sheet[1]}" fill="#fff" stroke="#bbb" stroke-width="0.2"/><text x="${M0}" y="7.5" font-size="4">${K.spec.title || K.spec.name || 'Pop-up'}: sheet ${si + 1} of ${total}</text><text x="${M0}" y="12" font-size="2.6" fill="#8a1f1f">Not verified for fabrication. A geometric pattern only: paper weight, grain, glue, fold order and safety are untested. Print at 100 percent.</text>`;
    for (const { it, x, y, turn } of s.items) {
      // piece coordinates (y up) to sheet coordinates (y down)
      const T = turn ? `matrix(0 -1 -1 0 ${r2(x + it.box[3])} ${r2(y + it.box[2])})` : `matrix(1 0 0 -1 ${r2(x - it.box[0])} ${r2(y + it.box[3])})`;
      let a = '';
      it.g.art.forEach((p, i) => {
        const cid = `c${nextId++}`;
        defs += `<clipPath id="${cid}" data-panel="${p.id}"><path d="${f(it.g.clip[i].d, true)}"/></clipPath>`;
        if (p.markup) {
          // a drawing shared by two panels (the sea on both pages) is stored once
          const wrap = /^<g transform="([^"]+)">([\s\S]*)<\/g>$/.exec(p.markup), key = wrap ? wrap[2] : p.markup;
          let ref2 = shared[key];
          if (!ref2) { ref2 = shared[key] = `a${Object.keys(shared).length}`; defs += `<g id="${ref2}">${slim(key)}</g>`; }
          const use = `<use href="#${ref2}"${wrap ? ` transform="${wrap[1]}"` : ''}/>`;
          a += `<g clip-path="url(#${cid})"><g transform="matrix(${p.m.map((v) => +v.toFixed(5)).join(' ')})">${use}</g></g>`;
        }
      });
      const G = (cls, list, close) => list.map((q) => `<path class="${cls}" d="${f(q, close)}"/>`).join('');
      body += `<g transform="${T}" data-piece="${it.piece.id}">${a}${G('glue', it.g.glue, true)}${it.g.guide.map((q) => `<path class="guide" d="${f(q.seg)}"><title>${q.label}</title></path>`).join('')}${G('cut', it.g.cut)}${G('mountain', it.g.mountain)}${G('valley', it.g.valley)}</g>`;
      body += `<text x="${r2(x)}" y="${r2(y - 1)}" font-size="2.4" fill="#444">${it.piece.id}</text>`;
    }
    body += `<g transform="translate(${sheet[0] - 92} 5)" font-size="2.6"><path class="cut" d="M0 0h10"/><text x="12" y="1">cut</text><path class="mountain" d="M22 0h10"/><text x="34" y="1">mountain</text><path class="valley" d="M48 0h10"/><text x="60" y="1">valley</text><path class="guide" d="M71 0h7"/><text x="80" y="1">glue line</text></g></g>`;
  });
  // the two page sheets share one sea drawing through <use>, so the file stays small
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${sheet[0]}mm" height="${H}mm" viewBox="0 0 ${sheet[0]} ${H}" font-family="Georgia, serif"><title>${K.spec.title || K.spec.name || 'Pop-up'}: cut and fold pattern, not verified for fabrication</title><style>.cut{fill:none;stroke:#111;stroke-width:.25}.mountain{fill:none;stroke:#c22;stroke-width:.25;stroke-dasharray:3 .8 .6 .8}.valley{fill:none;stroke:#1a5fb4;stroke-width:.25;stroke-dasharray:1.6 1}.glue{fill:#d9d2c3;stroke:none}.guide{fill:none;stroke:#d316a0;stroke-width:.3;stroke-dasharray:.8 .8}</style><defs>${defs}</defs>${body}</svg>\n`;
  return { svg, sheets: total, pieces: all.length, notes, page: [W, D] };
}

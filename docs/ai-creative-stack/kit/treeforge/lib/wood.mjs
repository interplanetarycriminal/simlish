// Wood: one closed, genus-0 surface for the trunk and every branch.
// A branch starts by opening a hole of 4, 6 or 8 edges in its parent's wall and continuing that loop as its own first
// ring, so branches share vertices with the limb they grow from and nothing can float or gap.
import { V, hash32 } from './grow.mjs';
import { SNOW } from './paint.mjs';

export const LODS = [
  { name: 'LOD0', trunkK: 12, rings: (r) => (r > 0.045 ? 8 : r > 0.02 ? 6 : 4), minRadius: 0, rowGap: 0.13 },
  { name: 'LOD1', trunkK: 8, rings: (r) => (r > 0.055 ? 6 : 4), minRadius: 1.2, rowGap: 0.36 },
  { name: 'LOD2', trunkK: 6, rings: () => 4, minRadius: 2.4, rowGap: 0.8 },
];

function curve(points, radii) {
  const s = [0];
  for (let i = 1; i < points.length; i++) s.push(s[i - 1] + Math.max(1e-5, V.dist(points[i], points[i - 1])));
  const L = s[s.length - 1];
  const seg = (x) => { let i = 0; while (i < s.length - 2 && s[i + 1] < x) i++; return i; };
  const at = (x) => { const i = seg(x), f = (x - s[i]) / (s[i + 1] - s[i]); return V.lerp(points[i], points[i + 1], f); };
  const rad = (x) => { const i = seg(Math.max(0, Math.min(L, x))), f = Math.max(0, Math.min(1, (x - s[i]) / (s[i + 1] - s[i]))); return radii[i] + (radii[i + 1] - radii[i]) * f; };
  const tan = (x) => { const e = Math.min(0.07, L * 0.2), a = Math.max(0, x - e), b = Math.min(L, x + e); return V.norm(V.sub(at(b), at(a))); };
  return { s, L, at, rad, tan, points };
}
const ortho = (n, t) => V.norm(V.mad(n, t, -V.dot(n, t)));

export function buildWood(skel, sp, lodIndex, { frost = 0, rootDepth = 0.45 } = {}) {
  const lod = LODS[lodIndex];
  const { nodes, radius, branches } = skel;
  const keep = branches.map((b) => b.level === 0 || radius[b.nodes[0]] >= lod.minRadius * skel.tip);
  branches.forEach((b) => { if (b.level > 0 && !keep[b.parent]) keep[b.id] = false; });
  const children = branches.map(() => []);
  branches.forEach((b) => { if (b.level > 0 && keep[b.id]) children[b.parent].push(b); });

  const T = { p: [], w: [], shade: [] };                       // topological vertices
  const R = { topo: [], u: [], v: [] };                        // render vertices (UV seams duplicated)
  const tris = [];
  const topo = (p, w, shade) => { T.p.push(p); T.w.push(w); T.shade.push(shade); return T.p.length - 1; };
  const built = new Array(branches.length);                    // per branch: curve, K, flex, rows, sample functions
  const phaseOf = (limb) => (limb < 0 ? 0 : (hash32(`limb${limb}`) % 4096) / 4096);

  for (const b of branches) {
    if (!keep[b.id]) continue;
    const P = b.level ? built[b.parent] : null;
    const r0 = radius[b.nodes[0]];
    let pts = b.nodes.map((i) => nodes[i].p), rad = b.nodes.map((i) => radius[i]);
    let ev = null, start = 0, K;
    if (!P) {
      pts = [[pts[0][0], -rootDepth, pts[0][2]], ...pts]; rad = [rad[0], ...rad];
      K = lod.trunkK;
    } else {
      ev = P.events.find((e) => e.child === b.id);
      pts = [P.curve.at(ev.mid), ...pts]; rad = [r0, ...rad];
      if (b.nodes.length === 1) { const d = V.norm(V.sub(pts[1], pts[0])); pts.push(V.mad(pts[1], d, 0.04)); rad.push(rad[rad.length - 1]); }
      K = ev.loop.length;
    }
    let C = curve(pts, rad);
    if (P) {
      // Where this branch leaves the parent's surface.
      const d = V.norm(V.sub(pts[1], pts[0])), t = P.curve.tan(ev.mid), cos = Math.abs(V.dot(d, t)), sin = Math.max(0.38, Math.sqrt(Math.max(0, 1 - cos * cos)));
      start = (P.ringRadius(ev.mid, ev.azimuth) + 0.55 * r0) / sin;
      const need = start + Math.max(0.05, 4 * r0);
      if (C.L < need) { // too short to clear the parent: extend along its own direction
        const n = pts.length, dir = V.norm(V.sub(pts[n - 1], pts[n - 2]));
        pts[n - 1] = V.mad(pts[n - 1], dir, need - C.L + 0.01); C = curve(pts, rad);
      }
    }
    const isTrunk = !P;
    const ph = (hash32(`flare${b.id}`) % 628) / 100;
    const ringRadius = (s, theta) => {
      let r = C.rad(s);
      if (isTrunk) { const y = Math.max(0, C.at(s)[1]); const f = sp.flare * Math.exp(-y / 0.26); r *= 1 + f * (1 + 0.32 * Math.cos(5 * theta + ph)) ; r *= 1 + 0.05 * Math.sin(3 * theta + y * 2.6 + ph); }
      else r *= 1 + 0.28 * Math.exp(-(s - start) / Math.max(0.02, 2.2 * r0));
      return r;
    };
    // Lateral events: rows [lo, hi] (or lo, mid, hi) reserved on this branch for each child.
    const kids = children[b.id].map((c) => ({ child: c.id, s: C.s[c.at + 1], rc: radius[c.nodes[0]] })).sort((a, z) => a.s - z.s || a.child - z.child);
    const end = C.L - Math.min(0.06, C.L * 0.08);
    const first = isTrunk ? rootDepth + 0.25 : start + Math.max(0.012, 0.6 * r0);
    for (const k of kids) { k.kid = Math.min(lod.rings(k.rc), K >= 8 ? 8 : K >= 6 ? 6 : 4); k.h = Math.max(0.006, Math.min(0.16, k.rc * (k.kid === 8 ? 1.2 : 1.05))); k.gap = Math.max(0.004, 0.35 * k.h); }
    const need = kids.reduce((s, k) => s + 2 * k.h + k.gap, 0), room = Math.max(0.01, end - first);
    const scale = need > room * 0.95 ? (room * 0.95) / need : 1;
    for (const k of kids) { k.h *= scale; k.gap *= scale; }
    let cursor = first;
    for (const k of kids) { k.lo = Math.max(cursor, k.s - k.h); k.hi = k.lo + 2 * k.h; cursor = k.hi + k.gap; }
    let cap = end;
    for (let i = kids.length - 1; i >= 0; i--) { const k = kids[i]; if (k.hi > cap) { k.hi = cap; k.lo = cap - 2 * k.h; } cap = k.lo - k.gap; }
    for (const k of kids) k.mid = (k.lo + k.hi) / 2;

    // Rows along the branch.
    const rows = [];
    const add = (s, e = null, part = 0) => rows.push({ s, ev: e, part });
    add(isTrunk ? 0 : start);
    const busy = (s, g) => kids.some((k) => s > k.lo - g && s < k.hi + g);
    let last = rows[0].s;
    const minGap = lod.rowGap * Math.max(1, sp.trunkRadius / 0.2);
    const base = [];
    if (isTrunk) for (const s of lodIndex === 2 ? [0.45, 0.9] : [0.3, 0.45, 0.6, 0.85]) base.push(s);
    for (const s of C.s.slice(1, -1)) base.push(s);
    base.sort((a, z) => a - z);
    for (const s of base) if (s > last + minGap && s < end - 0.02 && !busy(s, 0.012)) { add(s); last = s; }
    for (const k of kids) { add(k.lo, k, 0); if (k.kid === 8) add(k.mid, k, 1); add(k.hi, k, 2); }
    if (end > Math.max(...rows.map((r) => r.s)) + 0.012) add(end);
    rows.sort((a, z) => a.s - z.s);

    // Frames by parallel transport.
    const flexBase = P ? P.flex(ev.mid) : 0;
    const flex = (s) => (isTrunk ? 0 : Math.min(1, flexBase + Math.max(0, s - start * 0.7) / skel.reach));
    const t0 = C.tan(rows[0].s);
    let N, phase = 0;
    if (!P) N = ortho([1, 0, 0.0001], t0);
    else {
      const any = Math.abs(t0[1]) < 0.9 ? [0, 1, 0] : [1, 0, 0];
      N = ortho(any, t0);
      const B = V.cross(t0, N), c = C.at(rows[0].s);
      let sx = 0, sy = 0;
      ev.loop.forEach((v, k) => { const q = V.sub(T.p[v], c), a = Math.atan2(V.dot(q, B), V.dot(q, N)) - (2 * Math.PI * k) / K; sx += Math.cos(a); sy += Math.sin(a); });
      phase = Math.atan2(sy, sx);
    }
    const frames = [];
    for (const row of rows) {
      const t = C.tan(row.s); N = ortho(N, t);
      frames.push({ t, N, B: V.cross(t, N), c: C.at(row.s) });
    }
    const theta = (c) => phase + (2 * Math.PI * c) / K;
    const limbPhase = phaseOf(b.limb);
    // Which vertices does a hole remove? The center of a 2x2 block.
    const ids = rows.map(() => new Int32Array(K).fill(-1));
    const hole = new Set(); const skip = new Set();
    rows.forEach((row, j) => {
      if (!row.ev || row.part !== 0) return;
      const k = row.ev, f = frames[j + (k.kid === 8 ? 1 : 0)];
      const c = branches[k.child], dir = V.sub(nodes[c.nodes[0]].p, C.at(k.mid));
      let az = Math.atan2(V.dot(dir, f.B), V.dot(dir, f.N)) - phase;
      az = ((az % (2 * Math.PI)) + 2 * Math.PI) % (2 * Math.PI);
      const stepA = (2 * Math.PI) / K;
      const a = k.kid === 4 ? Math.floor(az / stepA) % K : Math.round(az / stepA) % K;
      const m = (x) => ((x % K) + K) % K;
      k.azimuth = az + phase; k.row = j;
      if (k.kid === 8) { hole.add(`${j},${m(a - 1)}`); hole.add(`${j},${a}`); hole.add(`${j + 1},${m(a - 1)}`); hole.add(`${j + 1},${a}`); skip.add(`${j + 1},${a}`); k.ring = [[j, m(a - 1)], [j, a], [j, m(a + 1)], [j + 1, m(a + 1)], [j + 2, m(a + 1)], [j + 2, a], [j + 2, m(a - 1)], [j + 1, m(a - 1)]]; } else if (k.kid === 6) { hole.add(`${j},${m(a - 1)}`); hole.add(`${j},${a}`); k.ring = [[j, m(a - 1)], [j, a], [j, m(a + 1)], [j + 1, m(a + 1)], [j + 1, a], [j + 1, m(a - 1)]]; } else { hole.add(`${j},${a}`); k.ring = [[j, a], [j, m(a + 1)], [j + 1, m(a + 1)], [j + 1, a]]; }
    });
    rows.forEach((row, j) => {
      const f = frames[j];
      for (let c = 0; c < K; c++) {
        if (skip.has(`${j},${c}`)) continue;
        const th = theta(c), r = ringRadius(row.s, th);
        const p = V.add(f.c, V.add(V.mul(f.N, Math.cos(th) * r), V.mul(f.B, Math.sin(th) * r)));
        const depth = Math.min(1, V.dist(p, skel.center) / Math.max(0.01, skel.reach));
        const inCrown = p[1] > sp.crown.bottom * 0.8 ? 0.62 + 0.38 * depth : 1;
        const ground = 0.72 + 0.28 * Math.min(1, Math.max(0, p[1]) / 0.5);
        ids[j][c] = topo(p, [flex(row.s), limbPhase], inCrown * ground);
      }
    });
    const rep = Math.max(1, Math.round((2 * Math.PI * (isTrunk ? sp.trunkRadius : r0)) / 0.42));
    const cache = new Map();
    const rv = (j, c) => { // render vertex for row j, column c in 0..K; row -1 is the loop on the parent
      const key = j * 64 + c; if (cache.has(key)) return cache.get(key);
      const id = j < 0 ? ev.loop[c % K] : ids[j][c % K];
      R.topo.push(id); R.u.push((c / K) * rep); R.v.push((j < 0 ? rows[0].s - 0.5 * start : rows[j].s) / sp.bark.tile);
      cache.set(key, R.topo.length - 1); return R.topo.length - 1;
    };
    const quad = (a, b2, c2, d) => { tris.push([a, b2, c2], [a, c2, d]); };
    if (P) for (let c = 0; c < K; c++) quad(rv(-1, c), rv(-1, c + 1), rv(0, c + 1), rv(0, c));
    else { // closed underground
      const bottom = topo(V.mad(frames[0].c, [0, -1, 0], 0.02), [0, 0], 0.7);
      for (let c = 0; c < K; c++) { R.topo.push(bottom); R.u.push(0); R.v.push(0); tris.push([R.topo.length - 1, rv(0, c + 1), rv(0, c)]); }
    }
    for (let j = 0; j + 1 < rows.length; j++) for (let c = 0; c < K; c++) if (!hole.has(`${j},${c}`)) quad(rv(j, c), rv(j, c + 1), rv(j + 1, c + 1), rv(j + 1, c));
    const tipP = C.at(C.L), tipId = topo(tipP, [flex(C.L), limbPhase], 1), J = rows.length - 1;
    for (let c = 0; c < K; c++) { R.topo.push(tipId); R.u.push(((c + 0.5) / K) * rep); R.v.push(C.L / sp.bark.tile); tris.push([rv(J, c), rv(J, c + 1), R.topo.length - 1]); }
    for (const k of kids) k.loop = k.ring.map(([j, c]) => ids[j][c]);
    // The centerline actually built (chords between rows), used to anchor leaves on real wood.
    const line = [...rows.map((row, j) => ({ s: row.s, p: frames[j].c })), { s: C.L, p: tipP }];
    const built2 = (s) => { let i = 0; while (i < line.length - 2 && line[i + 1].s < s) i++; const f = Math.max(0, Math.min(1, (s - line[i].s) / Math.max(1e-6, line[i + 1].s - line[i].s))); return V.lerp(line[i].p, line[i + 1].p, f); };
    built[b.id] = { curve: C, K, events: kids, flex, ringRadius, phase: limbPhase, start: rows[0].s, end: C.L, at: built2, limb: b.limb };
  }

  // Normals, angle weighted over the shared topological surface.
  const N = T.p.map(() => [0, 0, 0]);
  for (const t of tris) {
    const [a, b, c] = t.map((i) => R.topo[i]);
    for (const [i, j, k] of [[a, b, c], [b, c, a], [c, a, b]]) {
      const e1 = V.sub(T.p[j], T.p[i]), e2 = V.sub(T.p[k], T.p[i]);
      const n = V.cross(e1, e2), l = V.len(n); if (l < 1e-14) continue;
      const w = Math.acos(Math.max(-1, Math.min(1, V.dot(V.norm(e1), V.norm(e2))))) / l;
      N[i] = V.mad(N[i], n, w);
    }
  }
  const lin = (c) => Math.pow(c / 255, 2.2), bare = [0, 1, 2].map((q) => { const m = (sp.bark.light[q] + sp.bark.dark[q]) / 2; return lin(m) / lin(m + (SNOW[q] - m) * frost); });
  const out = { position: [], normal: [], uv: [], color: [], wind: [], index: [], topo: R.topo.slice() };
  R.topo.forEach((id, i) => {
    const n = V.norm(N[id]); let s = T.shade[id], col = [s, s, s];
    if (frost) { const f = Math.max(0, Math.min(1, (n[1] - 0.25) / 0.45)); col = bare.map((k) => (k + (1 - k) * f) * (s + (1 - s) * f)); }
    out.position.push(...T.p[id]); out.normal.push(...n); out.uv.push(R.u[i], R.v[i]); out.color.push(col[0], col[1], col[2], 1);
    out.wind.push(T.w[id][0], T.w[id][1], 0, 0);
  });
  for (const t of tris) out.index.push(...t);
  return { mesh: out, built, keep, triangles: tris.length };
}

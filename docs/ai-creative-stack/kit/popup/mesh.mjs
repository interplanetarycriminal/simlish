// popup mesh: triangulation of panel outlines and thin extruded panel meshes. Pure functions.
const area2 = (p) => { let s = 0; for (let i = 0; i < p.length; i++) { const a = p[i], b = p[(i + 1) % p.length]; s += a[0] * b[1] - b[0] * a[1]; } return s; };
const orient = (a, b, c) => (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
const inTri = (p, a, b, c) => orient(a, b, p) >= -1e-9 && orient(b, c, p) >= -1e-9 && orient(c, a, p) >= -1e-9;

/** Merge holes into the outer ring with bridge edges. Returns one counter-clockwise ring of points. */
function bridge(outline, holes) {
  let ring = area2(outline) > 0 ? outline.slice() : outline.slice().reverse();
  const hs = holes.map((h) => (area2(h) < 0 ? h.slice() : h.slice().reverse()));
  hs.sort((a, b) => Math.max(...b.map((p) => p[0])) - Math.max(...a.map((p) => p[0])));
  for (const h of hs) {
    let hi = 0; for (let i = 1; i < h.length; i++) if (h[i][0] > h[hi][0]) hi = i;
    const m = h[hi];
    let best = -1, bd = Infinity;
    for (let i = 0; i < ring.length; i++) {
      const q = ring[i], d = (q[0] - m[0]) ** 2 + (q[1] - m[1]) ** 2;
      if (d >= bd) continue;
      let clear = true;
      for (const poly of [ring, ...hs]) for (let k = 0; k < poly.length && clear; k++) {
        const a = poly[k], b = poly[(k + 1) % poly.length];
        if (orient(m, q, a) * orient(m, q, b) < -1e-12 && orient(a, b, m) * orient(a, b, q) < -1e-12) clear = false;
      }
      if (clear) { bd = d; best = i; }
    }
    if (best < 0) best = 0;
    ring = [...ring.slice(0, best + 1), ...h.slice(hi), ...h.slice(0, hi + 1), ring[best], ...ring.slice(best + 1)];
  }
  return ring;
}

/** Ear clipping. Returns { points, triangles } with counter-clockwise triangles. */
export function triangulate(outline, holes = []) {
  const pts = bridge(outline, holes), idx = pts.map((_, i) => i), tris = [];
  let guard = 0;
  while (idx.length > 3 && guard++ < 100000) {
    let cut = false, bestI = -1, bestQ = -1;
    for (let k = 0; k < idx.length; k++) {
      const a = pts[idx[(k + idx.length - 1) % idx.length]], b = pts[idx[k]], c = pts[idx[(k + 1) % idx.length]];
      const o = orient(a, b, c);
      if (o <= 1e-12) continue;
      let ear = true;
      for (const j of idx) { const p = pts[j]; if (p === a || p === b || p === c || (p[0] === a[0] && p[1] === a[1]) || (p[0] === b[0] && p[1] === b[1]) || (p[0] === c[0] && p[1] === c[1])) continue; if (inTri(p, a, b, c)) { ear = false; break; } }
      if (!ear) continue;
      const l = Math.max((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2, (b[0] - c[0]) ** 2 + (b[1] - c[1]) ** 2, (c[0] - a[0]) ** 2 + (c[1] - a[1]) ** 2), q = o / l;
      if (q > bestQ) { bestQ = q; bestI = k; }
      if (q > 0.5) break;
    }
    if (bestI >= 0) { tris.push([idx[(bestI + idx.length - 1) % idx.length], idx[bestI], idx[(bestI + 1) % idx.length]]); idx.splice(bestI, 1); cut = true; }
    if (!cut) { // only collinear or degenerate corners are left: drop one
      let worst = 0, wv = Infinity;
      for (let k = 0; k < idx.length; k++) { const v = Math.abs(orient(pts[idx[(k + idx.length - 1) % idx.length]], pts[idx[k]], pts[idx[(k + 1) % idx.length]])); if (v < wv) { wv = v; worst = k; } }
      idx.splice(worst, 1);
    }
  }
  if (idx.length === 3 && orient(pts[idx[0]], pts[idx[1]], pts[idx[2]]) > 1e-12) tris.push([idx[0], idx[1], idx[2]]);
  return { points: pts, triangles: tris };
}

/** Texture rectangle of a panel in its own mm coordinates, with a small bleed. */
export function artBox(P, bleed = 0.6) {
  const xs = P.outline.map((p) => p[0]), ys = P.outline.map((p) => p[1]);
  return [Math.min(...xs) - bleed, Math.min(...ys) - bleed, Math.max(...xs) + bleed, Math.max(...ys) + bleed];
}

/** A thin panel: groups front, back and edge, each { pos, nor, uv, mm, idx } in panel coordinates. */
export function panelMesh(P, thickness) {
  const { points, triangles } = triangulate(P.outline, P.holes), h = thickness / 2, b = artBox(P);
  const uv = ([x, y]) => [(x - b[0]) / (b[2] - b[0]), (y - b[1]) / (b[3] - b[1])];
  const face = (z, up) => {
    const g = { pos: [], nor: [], uv: [], mm: [], idx: [] };
    for (const p of points) { g.pos.push(p[0], p[1], z); g.nor.push(0, 0, up ? 1 : -1); g.uv.push(...uv(p)); g.mm.push(p[0], p[1]); }
    for (const t of triangles) g.idx.push(...(up ? t : [t[0], t[2], t[1]]));
    return g;
  };
  const top = face(h, true), bottom = face(-h, false);
  const edge = { pos: [], nor: [], uv: [], mm: [], idx: [] };
  for (const [k, ring0] of [P.outline, ...P.holes].entries()) {
    const ccw = area2(ring0) > 0, ring = (k === 0) === ccw ? ring0 : ring0.slice().reverse();
    for (let i = 0; i < ring.length; i++) {
      const a = ring[i], c = ring[(i + 1) % ring.length], dx = c[0] - a[0], dy = c[1] - a[1], l = Math.hypot(dx, dy);
      if (l < 1e-9) continue;
      const n = [dy / l, -dx / l], o = edge.pos.length / 3;
      for (const [p, z] of [[a, -h], [c, -h], [c, h], [a, h]]) { edge.pos.push(p[0], p[1], z); edge.nor.push(n[0], n[1], 0); edge.uv.push(...uv(p)); edge.mm.push(p[0], p[1]); }
      edge.idx.push(o, o + 1, o + 2, o, o + 2, o + 3);
    }
  }
  return P.front > 0 ? { front: top, back: bottom, edge } : { front: bottom, back: top, edge };
}

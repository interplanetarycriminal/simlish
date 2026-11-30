// popup checks: measure a compiled spec (or externally baked poses) and return PASS, FAIL, UNKNOWN or N/A per check.
import { solve, solveAnchored, moveTabs, at, toLocal, len, sub, dot, cross, norm, mad, SpecError, DEG } from './core.mjs';
import { stageAt, filmOf, project } from './stage.mjs';

// ---------------------------------------------------------------- polygon helpers (2D)
export function inside(p, poly) {
  let hit = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const a = poly[i], b = poly[j];
    if ((a[1] > p[1]) !== (b[1] > p[1]) && p[0] < ((b[0] - a[0]) * (p[1] - a[1])) / (b[1] - a[1]) + a[0]) hit = !hit;
  }
  return hit;
}
export function segDist(p, a, b) {
  const dx = b[0] - a[0], dy = b[1] - a[1], l2 = dx * dx + dy * dy;
  const t = l2 ? Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2)) : 0;
  return Math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy);
}
const edgeDist = (p, poly) => { let m = Infinity; for (let i = 0; i < poly.length; i++) m = Math.min(m, segDist(p, poly[i], poly[(i + 1) % poly.length])); return m; };
const inPanel = (p, P) => inside(p, P.outline) && !P.holes.some((h) => inside(p, h));
const panelEdgeDist = (p, P) => Math.min(edgeDist(p, P.outline), ...P.holes.map((h) => edgeDist(p, h)));
export const area = (poly) => { let s = 0; for (let i = 0; i < poly.length; i++) { const a = poly[i], b = poly[(i + 1) % poly.length]; s += a[0] * b[1] - b[0] * a[1]; } return s / 2; };
/** Distance in the plane from p to the filled region of a panel (0 inside). */
const regionDist = (p, P) => (inPanel(p, P) ? 0 : panelEdgeDist(p, P));

/** Proper self-intersections of an outline (count). */
export function selfCrossings(poly) {
  const o = (a, b, c) => (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
  let n = 0;
  for (let i = 0; i < poly.length; i++) for (let j = i + 2; j < poly.length; j++) {
    if (i === 0 && j === poly.length - 1) continue;
    const a = poly[i], b = poly[i + 1], c = poly[j], d = poly[(j + 1) % poly.length];
    if (o(a, b, c) * o(a, b, d) < -1e-12 && o(c, d, a) * o(c, d, b) < -1e-12) n++;
  }
  return n;
}

/** Densified boundary plus vertices, for distance sampling. */
function samples(P, step) {
  const pts = [];
  for (const ring of [P.outline, ...P.holes]) for (let i = 0; i < ring.length; i++) {
    const a = ring[i], b = ring[(i + 1) % ring.length], n = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / step));
    for (let k = 0; k < n; k++) pts.push([a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n]);
  }
  return pts;
}

/** Intervals of the line o + t*d (2D) inside the panel (outline minus holes), as sorted [t0, t1] pairs. */
function lineIntervals(P, o, d) {
  const ts = [];
  for (const ring of [P.outline, ...P.holes]) for (let i = 0; i < ring.length; i++) {
    const a = ring[i], b = ring[(i + 1) % ring.length];
    const sa = d[0] * (a[1] - o[1]) - d[1] * (a[0] - o[0]), sb = d[0] * (b[1] - o[1]) - d[1] * (b[0] - o[0]);
    if ((sa > 0) === (sb > 0)) continue;
    const k = sa / (sa - sb), x = a[0] + (b[0] - a[0]) * k, y = a[1] + (b[1] - a[1]) * k;
    ts.push((x - o[0]) * d[0] + (y - o[1]) * d[1]);
  }
  ts.sort((x, y) => x - y);
  const iv = [];
  for (let i = 0; i + 1 < ts.length; i += 2) iv.push([ts[i], ts[i + 1]]);
  return iv;
}

/** Outline edges of a panel, each with the panel it continues into across a ridge (or null for a free edge). */
export function edgeList(P, hinges) {
  const rings = [P.outline, ...P.holes], out = [];
  const mine = hinges.filter((h) => h.kind === 'ridge' && h.panels.includes(P.id)).map((h) => { const k = h.panels.indexOf(P.id); return { seg: h.local[k], other: h.panels[1 - k] }; });
  rings.forEach((ring, r) => ring.forEach((p, i) => {
    const q = ring[(i + 1) % ring.length];
    const on = r === 0 && mine.find(({ seg: [u, v] }) => {
      const dx = v[0] - u[0], dy = v[1] - u[1], l = Math.hypot(dx, dy) || 1, off = (w) => Math.abs(dx * (w[1] - u[1]) - dy * (w[0] - u[0])) / l, t = (w) => (dx * (w[0] - u[0]) + dy * (w[1] - u[1])) / l;
      const lo = Math.min(t(p), t(q)), hi = Math.max(t(p), t(q));
      return off(p) < 0.05 && off(q) < 0.05 && Math.min(hi, l) - Math.max(lo, 0) > 0.5 * (hi - lo);
    });
    out.push({ p, q, other: on ? on.other : null });
  }));
  return out;
}

/**
 * Interpenetration of two flat panels: { depth, point }. depth is how far inside both sheets their common segment
 * reaches, measured to free edges. A ridge where the sheet continues as another panel is not a free edge, so a
 * part poking through someone else's crease counts. Panels that only share an edge, such as a hinge, have depth 0.
 */
export function crossing(P, fP, Q, fQ, eP, eQ) {
  const dir = cross(fP.z, fQ.z), s = len(dir);
  if (s < 1e-5) return { depth: 0 };
  const d = mad([0, 0, 0], dir, 1 / s);
  const hP = dot(fP.z, fP.o), hQ = dot(fQ.z, fQ.o), c = dot(fP.z, fQ.z), det = 1 - c * c;
  const p0 = [0, 1, 2].map((i) => ((hP - hQ * c) * fP.z[i] + (hQ - hP * c) * fQ.z[i]) / det);
  const a = toLocal(fP, p0), b = toLocal(fQ, p0);
  const dP = [dot(d, fP.x), dot(d, fP.y)], dQ = [dot(d, fQ.x), dot(d, fQ.y)];
  const iP = lineIntervals(P, a, dP);
  if (!iP.length) return { depth: 0 };
  const iQ = lineIntervals(Q, b, dQ);
  const inside2 = (x, edges, other) => {
    let free = Infinity, ridge = Infinity;
    for (const e of edges) { const v = segDist(x, e.p, e.q); if (e.other && e.other !== other) ridge = Math.min(ridge, v); else free = Math.min(free, v); }
    return ridge < 0.03 ? Math.min(free, ridge) : free;
  };
  let best = { depth: 0 };
  for (const u of iP) for (const v of iQ) {
    const lo = Math.max(u[0], v[0]), hi = Math.min(u[1], v[1]);
    if (hi - lo < 1e-6) continue;
    for (let k = 1; k < 12; k++) {
      const t = lo + (hi - lo) * k / 12;
      const m = Math.min(inside2([a[0] + dP[0] * t, a[1] + dP[1] * t], eP, Q.id), inside2([b[0] + dQ[0] * t, b[1] + dQ[1] * t], eQ, P.id));
      if (m > best.depth) best = { depth: m, point: mad(p0, d, t) };
    }
  }
  return best;
}

// ---------------------------------------------------------------- probe points: outline vertices and hinge ends in panel coordinates
function probes(K) {
  const ref = solve(K, K.spec.open * 0.5);
  const pr = {};
  for (const P of Object.values(K.panels)) pr[P.id] = { outline: P.outline, hinge: [] };
  const hinges = [];
  for (const h of ref.hinges) {
    const pt = (line, s) => [line[0][0] + (line[1][0] - line[0][0]) * s, line[0][1] + (line[1][1] - line[0][1]) * s];
    const [a, b] = h.panels, ends = h.range;
    const rec = { id: h.id, kind: h.kind, panels: [a, b], local: [[], []], angleAtRef: h.angle, zIn: h.zIn, seat: h.seat };
    for (const s of ends) {
      if (h.kind === 'ridge') { rec.local[0].push(pt(h.line, s)); rec.local[1].push(pt(h.lineB, s)); }
      else {
        const lb = pt(h.line, s);
        rec.local[1].push(lb);
        const w = toLocal(ref.frames[a], at(ref.frames[b], lb[0], lb[1]));
        rec.local[0].push([w[0], w[1]]);
        rec.offPlane = Math.max(rec.offPlane || 0, Math.abs(w[2]));
      }
    }
    hinges.push(rec);
  }
  return { hinges, ref };
}

/** Default pose source: solved frames. Returns (panel, [x, y]) => world point, in the book frame. */
export function solvedPoses(K) {
  const cache = new Map();
  const get = (deg) => { if (!cache.has(deg)) cache.set(deg, solve(K, deg)); return cache.get(deg); };
  return { at: (deg, id, p) => at(get(deg).frames[id], p[0], p[1]), frames: (deg) => get(deg).frames, solve: get };
}

const st = (status, detail, numbers = {}) => ({ status, detail, ...numbers });
const f3 = (v) => (Math.abs(v) < 1e-3 && v !== 0 ? v.toExponential(2) : Number(v.toFixed(3)).toString());

/**
 * Run every check. opts: { step, clearFrom, poses } where poses(deg, panelId, [x, y]) overrides the solver so that
 * externally baked animation can be audited against the same flat pattern.
 */
export function check(K, opts = {}) {
  const { spec, panels } = K, T = spec.paper.thickness, res = {};
  const step = opts.step || 1, degs = [];
  for (let d = 0; d < spec.open - 1e-9; d += step) degs.push(d);
  degs.push(spec.open);
  const src = solvedPoses(K);
  const pos = opts.poses || ((deg, id, p) => src.at(deg, id, p));

  // 1. solvable at every angle
  let lock = null, bad = null;
  for (const d of degs) {
    try { const s = src.solve(d); for (const [id, f] of Object.entries(s.frames)) if (![...f.o, ...f.x, ...f.y, ...f.z].every(Number.isFinite)) bad = `${id} at ${d}`; }
    catch (e) { if (e instanceof SpecError) throw e; lock = e; break; }
  }
  res.solvable = lock ? st('FAIL', lock.message, { lockDeg: lock.theta / DEG }) : bad ? st('FAIL', `non-finite frame: ${bad}`) : st('PASS', `${degs.length} angles from 0 to ${spec.open} deg have a real solution`, { angles: degs.length });
  if (lock || bad) {
    for (const k of ['rigid', 'hinges', 'flatWhenClosed', 'insidePage', 'foldDirection', 'intersections', 'clearance', 'smooth', 'lifts', 'straps', 'cameraSafe', 'closedStack', 'outlines', 'tabs']) res[k] = st('UNKNOWN', 'not measured: the linkage has no solution over the full range');
    return finish(K, res);
  }
  const { hinges } = probes(K);

  // 2. rigidity: distances between outline points against the flat pattern
  let rig = { v: 0 };
  for (const P of Object.values(panels)) {
    const n = P.outline.length, idx = n <= 14 ? [...Array(n).keys()] : Array.from({ length: 14 }, (_, i) => Math.floor(i * n / 14));
    const pts = idx.map((i) => P.outline[i]);
    for (const d of degs) {
      const w = pts.map((p) => pos(d, P.id, p));
      for (let i = 0; i < pts.length; i++) for (let j = i + 1; j < pts.length; j++) {
        const e = Math.abs(len(sub(w[i], w[j])) - Math.hypot(pts[i][0] - pts[j][0], pts[i][1] - pts[j][1]));
        if (!(e <= rig.v)) rig = { v: e, panel: P.id, deg: d };
      }
    }
  }
  const tolR = opts.tol ?? 1e-5;
  res.rigid = st(rig.v <= tolR ? 'PASS' : 'FAIL', `worst edge-length change ${f3(rig.v)} mm${rig.panel ? ` (${rig.panel} at ${rig.deg} deg)` : ''}, limit ${tolR} mm`, { residual: rig.v });

  // 3. hinges and glue lines coincide, and stay put on the panel they are glued to
  let hg = { v: 0 };
  for (const h of hinges) for (const d of degs) for (let k = 0; k < 2; k++) {
    const e = len(sub(pos(d, h.panels[0], h.local[0][k]), pos(d, h.panels[1], h.local[1][k])));
    if (!(e <= hg.v)) hg = { v: e, id: h.id, deg: d };
  }
  const tolH = opts.tolHinge ?? 1e-5;
  res.hinges = st(hg.v <= tolH ? 'PASS' : 'FAIL', `${hinges.length} hinges, worst gap ${f3(hg.v)} mm${hg.id ? ` (${hg.id} at ${hg.deg} deg)` : ''}, limit ${tolH} mm`, { residual: hg.v, count: hinges.length });

  // 4. flat when closed
  const closedAxis = (p) => Math.abs(p[0]);
  let fl = { v: 0 };
  for (const P of Object.values(panels)) for (const p of P.outline) {
    const e = closedAxis(pos(0, P.id, p)) - Math.abs(P.lift);
    if (!(e <= fl.v)) fl = { v: e, panel: P.id };
  }
  const tolF = 1e-4;
  res.flatWhenClosed = st(fl.v <= tolF ? 'PASS' : 'FAIL', `farthest point from the closed page plane ${f3(fl.v)} mm${fl.panel && fl.v > 0 ? ` (${fl.panel})` : ''}, limit ${tolF} mm`, { residual: fl.v });

  // 5. inside the page rectangle when closed
  const W = spec.page.width, D = spec.page.depth, margin = spec.page.margin ?? 1;
  let out = { v: -Infinity };
  for (const P of Object.values(panels)) {
    if (P.kind === 'page') continue;
    for (const p of P.outline) {
      const w = pos(0, P.id, p), e = Math.max(w[2] - W, -w[2] - margin, Math.abs(w[1]) - D / 2) + margin;
      if (e > out.v) out = { v: e, panel: P.id, at: [w[2], w[1]] };
    }
  }
  res.insidePage = out.panel === undefined ? st('N/A', 'no folded panels') : st(out.v <= 1e-6 ? 'PASS' : 'FAIL', out.v <= 1e-6 ? `closest approach to the page edge leaves ${f3(margin - out.v)} mm (margin ${margin} mm), ${out.panel}` : `${out.panel} reaches ${f3(out.v)} mm past the ${margin} mm margin at (${f3(out.at[0])}, ${f3(out.at[1])})`, { overshoot: out.v });

  // 6. fold direction: the signed fold never reverses, and matches any declared mountain or valley
  const foldBad = [], foldList = [];
  const normalOf = (d, id) => { const a = pos(d, id, [0, 0]), b = pos(d, id, [1, 0]), c = pos(d, id, [0, 1]); return norm(cross(sub(b, a), sub(c, a))); };
  for (const h of hinges) {
    if (h.kind !== 'ridge') continue;
    const [a, b] = h.panels;
    let sign = 0, flips = 0, flipDeg = null;
    for (const d of degs) {
      const l0 = pos(d, a, h.local[0][0]), l1 = pos(d, a, h.local[0][1]), x = norm(sub(l1, l0));
      const na = normalOf(d, a), nb = norm(mad([0, 0, 0], normalOf(d, b), -1));
      const ang = Math.atan2(dot(cross(na, nb), x), dot(na, nb)) / DEG;
      if (Math.abs(ang) < 0.5 || Math.abs(ang) > 179.5) continue;
      const s = Math.sign(ang);
      if (sign && s !== sign) { flips++; flipDeg = flipDeg ?? d; }
      sign = s;
    }
    // zIn > 0 means the A panel's local z faces the interior side of the crease.
    const interiorShown = panels[a].front * (h.zIn ?? 1) > 0;
    const type = interiorShown ? 'valley' : 'mountain';
    const mech = spec.mechanisms.find((m) => h.id === `${m.id}.ridge`);
    foldList.push({ id: h.id, fold: type });
    if (flips) foldBad.push(`${h.id} reverses ${flips}x near ${flipDeg} deg`);
    if (mech && mech.fold && mech.fold !== type) foldBad.push(`${h.id} is declared ${mech.fold} but folds as a ${type} seen from its printed face`);
  }
  res.foldDirection = st(foldBad.length ? 'FAIL' : 'PASS', foldBad.length ? foldBad.join('; ') : `${foldList.length} creases keep one direction over the whole range`, { folds: foldList });

  // 7 and 8. interpenetration and clearance
  const ids = Object.keys(panels).filter((id) => panels[id].outline.length);
  const touching = new Map();
  for (const h of hinges) { const k = [...h.panels].sort().join('|'); touching.set(k, [...(touching.get(k) || []), h]); }
  const declared = new Map((spec.contacts || []).map((c) => [[c.a, c.b].sort().join('|'), c]));
  for (const c of spec.contacts || []) for (const id of [c.a, c.b]) if (!panels[id]) throw new SpecError(`contact names an unknown panel ${id}`);
  const body = (id) => panels[id].body;
  const pairs = [];
  for (let i = 0; i < ids.length; i++) for (let j = i + 1; j < ids.length; j++) {
    const a = ids[i], b = ids[j];
    if (body(a) === body(b) || (panels[a].kind === 'page' && panels[b].kind === 'page')) continue;
    pairs.push([a, b]);
  }
  const nbr = new Map();
  for (const h of hinges) for (const [x, y] of [[0, 1], [1, 0]]) { const k = body(h.panels[x]); nbr.set(k, [...(nbr.get(k) || []), { to: body(h.panels[y]), h, side: x }]); }
  const crossTol = opts.crossTol ?? T;
  const clearFrom = opts.clearFrom ?? spec.clearFrom ?? Math.min(30, spec.open / 3);
  const samp = Object.fromEntries(ids.map((id) => [id, samples(panels[id], 3)]));
  const edges = Object.fromEntries(ids.map((id) => [id, edgeList(panels[id], hinges)]));
  const crossHits = new Map(), clearHits = new Map(), usedContacts = new Set();
  const iStep = opts.pairStep || Math.max(step, 2);
  const iDegs = degs.filter((d, i) => d >= 2 && (i % Math.max(1, Math.round(iStep / step)) === 0 || d === spec.open));
  const bbox = (id, f) => { const lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9]; for (const p of panels[id].outline) { const w = at(f, p[0], p[1]); for (let k = 0; k < 3; k++) { lo[k] = Math.min(lo[k], w[k]); hi[k] = Math.max(hi[k], w[k]); } } return [lo, hi]; };
  let minClear = { v: Infinity };
  // Below clearFrom the layers are closing into a stack: fold the ideal mid-planes there, without layer offsets.
  const stacked = (fr) => { const o = {}; for (const id of ids) { const f = fr[id], L = panels[id].lift; o[id] = L ? { ...f, o: mad(f.o, f.z, -L) } : f; } return o; };
  for (const d of iDegs) {
    const F = d < clearFrom ? stacked(src.frames(d)) : src.frames(d), B = Object.fromEntries(ids.map((id) => [id, bbox(id, F[id])]));
    for (const [a, b] of pairs) {
      const A0 = B[a], B0 = B[b], pad = T;
      if (A0[0].some((v, k) => v > B0[1][k] + pad) || B0[0].some((v, k) => v > A0[1][k] + pad)) continue;
      const key = [a, b].sort().join('|');
      const c = crossing(panels[a], F[a], panels[b], F[b], edges[a], edges[b]);
      if (c.depth > crossTol) {
        if (declared.has(key)) usedContacts.add(key);
        else { const h = crossHits.get(key) || { pair: [a, b], from: d, to: d, depth: 0 }; h.to = d; if (c.depth > h.depth) { h.depth = c.depth; h.at = d; h.point = c.point; } crossHits.set(key, h); }
        continue;
      }
      if (d < clearFrom || touching.has([body(a), body(b)].sort().join('|')) || touching.has(key)) continue;
      const rHinge = Math.max(2.5, 10 * T); // panels that share a corner converge there; a gap under T within about 10 T of it is expected
      const dist = panelGap(panels, samp, F, a, b, T, (w) => sharedHingeContact(nbr, hinges, panels, F, a, b, w, rHinge));
      if (dist.v < minClear.v && !declared.has(key)) minClear = { v: dist.v, pair: [a, b], deg: d };
      if (dist.v < T) {
        if (declared.has(key)) { usedContacts.add(key); continue; }
        const h = clearHits.get(key) || { pair: [a, b], gap: Infinity, from: d, to: d };
        h.to = d; if (dist.v < h.gap) { h.gap = dist.v; h.at = d; }
        clearHits.set(key, h);
      }
    }
  }
  const round = (v) => Math.round(v * 1000) / 1000;
  const list = [...crossHits.values()].map((h) => ({ pair: h.pair, fromDeg: h.from, toDeg: h.to, worstDeg: h.at, depth: round(h.depth) }));
  res.intersections = st(list.length ? 'FAIL' : 'PASS', list.length ? list.slice(0, 6).map((h) => `${h.pair.join(' x ')} ${f3(h.depth)} mm deep, ${h.fromDeg} to ${h.toDeg} deg`).join('; ') : `${pairs.length} panel pairs at ${iDegs.length} angles, none deeper than the ${T} mm paper`, { pairs: pairs.length, angles: iDegs.length, hits: list });
  const cl = [...clearHits.values()].map((h) => ({ pair: h.pair, fromDeg: h.from, toDeg: h.to, gap: round(h.gap) }));
  res.clearance = st(cl.length ? 'FAIL' : 'PASS', cl.length ? cl.slice(0, 6).map((h) => `${h.pair.join(' / ')} gap ${f3(h.gap)} mm, ${h.fromDeg} to ${h.toDeg} deg`).join('; ') : `from ${clearFrom} deg every unhinged pair keeps at least ${T} mm${minClear.pair ? `; tightest measured ${f3(minClear.v)} mm (${minClear.pair.join(' / ')} at ${minClear.deg} deg)` : ''}`, { from: clearFrom, tightest: Number.isFinite(minClear.v) ? minClear.v : null, hits: cl, declared: declared.size, declaredUsed: usedContacts.size, unused: [...declared.keys()].filter((k) => !usedContacts.has(k)) });

  // 9. smooth motion: no snapping through a singular pose
  let sm = { v: 0 };
  for (const P of Object.values(panels)) {
    const reach = Math.max(...P.outline.map((p) => Math.hypot(...pos(spec.open, P.id, p))), 1);
    const some = P.outline.filter((_, i) => i % Math.ceil(P.outline.length / 8) === 0);
    for (let i = 1; i < degs.length; i++) for (const p of some) {
      const dd = (degs[i] - degs[i - 1]) * DEG, v = len(sub(pos(degs[i], P.id, p), pos(degs[i - 1], P.id, p))) / (reach * dd);
      if (v > sm.v) sm = { v, panel: P.id, deg: degs[i] };
    }
  }
  const snapLimit = 8;
  res.smooth = st(sm.v <= snapLimit ? 'PASS' : 'FAIL', `fastest panel moves ${f3(sm.v)} times as fast as a rigid swing of the same reach${sm.panel ? ` (${sm.panel} at ${sm.deg} deg)` : ''}, limit ${snapLimit}`, { ratio: sm.v });

  // 10. every mechanism actually rises
  const flatOnes = [];
  for (const m of spec.mechanisms) {
    if (m.type === 'arm' || m.type === 'rotor') continue;
    const mine = Object.values(panels).filter((P) => P.mech === m.id);
    let best = 0;
    for (const d of [spec.open * 0.25, spec.open * 0.5, spec.open * 0.75, spec.open]) {
      const F = src.frames(d), nA = F['page.A'].z, nB = mad([0, 0, 0], F['page.B'].z, -1);
      for (const P of mine) for (const p of P.outline) { const w = at(F[P.id], p[0], p[1]); best = Math.max(best, Math.min(dot(w, nA), dot(w, nB))); }
    }
    if (best < 1) flatOnes.push(`${m.id} rises only ${f3(best)} mm`);
  }
  res.lifts = !spec.mechanisms.length ? st('N/A', 'no mechanisms') : st(flatOnes.length ? 'FAIL' : 'PASS', flatOnes.length ? flatOnes.join('; ') : 'every fold mechanism rises off both pages');

  // 11. pull strips
  const strapIds = src.solve(spec.open).straps.map((s) => s.id);
  if (!strapIds.length) res.straps = st('N/A', 'no pull strips');
  else {
    let e = 0, badS = [], ranges = {};
    for (const d of degs) for (const s of src.solve(d).straps) {
      e = Math.max(e, Math.abs(s.measured - s.length));
      const r = ranges[s.id] = ranges[s.id] || { turn: [Infinity, -Infinity], pin: [Infinity, -Infinity], slide: [Infinity, -Infinity], chord: [Infinity, -Infinity] };
      for (const [k, v] of [['turn', s.turn / DEG], ['pin', s.pinRadius], ['slide', s.slide], ['chord', s.chord]]) { r[k][0] = Math.min(r[k][0], v); r[k][1] = Math.max(r[k][1], v); }
      const loc = toLocal(src.frames(d)[s.carrier], s.pin);
      if (!inPanel([loc[0], loc[1]], panels[s.carrier])) badS.push(`${s.id} pin leaves ${s.carrier} at ${d} deg`);
      if (s.slide < 0) badS.push(`${s.id} strip is too short at ${d} deg`);
      if (s.pinRadius < s.limits[0] || s.pinRadius > s.limits[1]) badS.push(`${s.id} pin radius ${f3(s.pinRadius)} mm is outside its slot at ${d} deg`);
    }
    for (const [k, r] of Object.entries(ranges)) if (r.turn[1] - r.turn[0] > 179) badS.push(`${k} turns through the atan2 branch cut`);
    badS = [...new Set(badS.map((x) => x))];
    if (e > 1e-6) badS.unshift(`strip length changes by ${f3(e)} mm`);
    res.straps = st(badS.length ? 'FAIL' : 'PASS', badS.length ? badS.slice(0, 4).join('; ') : `strip length constant within ${f3(e)} mm; ${Object.entries(ranges).map(([k, r]) => `${k} turns ${f3(r.turn[1] - r.turn[0])} deg`).join(', ')}`, { residual: e, ranges });
  }

  // 12. camera safe area
  const film = filmOf(spec);
  if (!spec.film || !spec.film.camera) res.cameraSafe = st('N/A', 'no camera in the spec');
  else {
    const aspect = film.size[0] / film.size[1], safe = film.safe, lim = 1 - 2 * safe;
    let worst = { v: 0 };
    // `subject` names mechanisms that must stay in frame at every time; without it the whole book must.
    const subj = film.subject ? new Set(film.subject) : null;
    if (subj) for (const id of subj) if (!spec.mechanisms.some((m) => m.id === id)) throw new SpecError(`film.subject names an unknown mechanism ${id}`);
    const watched = Object.values(panels).filter((P) => !subj || subj.has(P.mech));
    const times = []; for (let t = 0; t <= film.duration + 1e-9; t += film.duration / 24) times.push(t);
    times.push(film.still);
    for (const t of times) {
      const stage = stageAt(spec, t), F = moveTabs(K, solveAnchored(K, stage.deg).frames, stage.tabs);
      // While the book is less than half open the whole book is the subject.
      const list = stage.deg < spec.open * 0.5 ? Object.values(panels) : watched;
      for (const P of list) for (const p of P.outline) {
        const q = project(stage, aspect, at(F[P.id], p[0], p[1]));
        const v = q[2] <= 0 ? Infinity : Math.max(Math.abs(q[0]), Math.abs(q[1]));
        if (v > worst.v) worst = { v, panel: P.id, t };
      }
    }
    res.cameraSafe = st(worst.v <= lim ? 'PASS' : 'FAIL', `farthest subject point at ${Number.isFinite(worst.v) ? f3(worst.v) : 'behind the camera'} of the half frame (${worst.panel} at ${f3(worst.t)} s), safe limit ${f3(lim)}`, { extent: Number.isFinite(worst.v) ? worst.v : null, limit: lim, subject: subj ? [...subj] : 'all' });
  }

  // 13. closed thickness
  let stack = 0;
  const F0 = src.frames(0);
  const cells = new Map(), g = 2;
  for (const P of Object.values(panels)) {
    if (P.kind === 'page') continue;
    const f = F0[P.id];
    for (let y = -D / 2; y <= D / 2; y += g) for (let z = 0; z <= W; z += g) {
      const l = toLocal(f, [0, y, z]);
      if (inPanel([l[0], l[1]], P)) { const k = `${y}|${z}`; const n = (cells.get(k) || 0) + 1; cells.set(k, n); stack = Math.max(stack, n); }
    }
  }
  const thick = stack * T;
  res.closedStack = spec.maxStack === undefined ? st('N/A', `closed stack is ${stack} layers, ${f3(thick)} mm of paper; no limit declared`, { layers: stack, mm: thick })
    : st(thick <= spec.maxStack ? 'PASS' : 'FAIL', `closed stack is ${stack} layers, ${f3(thick)} mm, limit ${spec.maxStack} mm`, { layers: stack, mm: thick });

  // 14. outlines: simple polygons that reach the hinges they claim
  const bo = [];
  for (const P of Object.values(panels)) { const n = selfCrossings(P.outline); if (n) bo.push(`${P.id} outline crosses itself ${n}x`); for (const h of P.holes) if (selfCrossings(h)) bo.push(`${P.id} hole crosses itself`); if (Math.abs(area(P.outline)) < 0.01) bo.push(`${P.id} has no area`); }
  for (const h of hinges) {
    if (h.id === 'spine') continue;
    for (let s = 0; s < 2; s++) {
      if (h.kind === 'glue' && s === 0) continue; // checked below: glue line must lie on the host
      const P = panels[h.panels[s]], [p, q] = h.local[s];
      let cov = 0; const N = 40;
      for (let i = 0; i < N; i++) { const k = (i + 0.5) / N, x = [p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k]; if (edgeDist(x, P.outline) < 0.06 || inPanel(x, P)) cov++; }
      const L = Math.hypot(q[0] - p[0], q[1] - p[1]) * cov / N;
      if (L < Math.min(3, 0.2 * Math.hypot(q[0] - p[0], q[1] - p[1]))) bo.push(`${P.id} touches its hinge ${h.id} along only ${f3(L)} mm`);
    }
    if (h.kind === 'glue' && !h.seat) {
      const P = panels[h.panels[0]], [p, q] = h.local[0]; let miss = 0; const N = 40;
      for (let i = 0; i < N; i++) { const k = (i + 0.5) / N, x = [p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k]; if (regionDist(x, P) > 0.06) miss++; }
      if (miss) bo.push(`${h.id}: ${f3(100 * miss / N)}% of the glue line is off ${P.id}`);
      if (h.offPlane > 1e-6) bo.push(`${h.id}: glue line is ${f3(h.offPlane)} mm off its panel`);
    }
  }
  res.outlines = st(bo.length ? 'FAIL' : 'PASS', bo.length ? bo.slice(0, 6).join('; ') : `${Object.keys(panels).length} outlines are simple and reach every hinge`);

  // 15. hand-pulled tabs: they wait until the book stands open, the pin stays on its panel and nothing is hit on the way
  const pulled = Object.values(panels).filter((P) => P.tab && film.tabs && film.tabs[P.mech]);
  if (!pulled.length) res.tabs = st('N/A', 'no tab is pulled in the film');
  else {
    const wrong = new Set(), near = { v: Infinity }, seen = {}, last = Math.round(film.duration * film.fps);
    for (let i = 0; i <= last; i++) {
      const t = i / film.fps, stage = stageAt(spec, t);
      const moved = pulled.filter((P) => { const q = stage.tabs[P.mech]; return Math.abs(q.dx) + Math.abs(q.dy) + Math.abs(q.deg) > 1e-9; });
      if (!moved.length) continue;
      const F = moveTabs(K, { ...src.frames(stage.deg) }, stage.tabs), B = Object.fromEntries(ids.map((id) => [id, bbox(id, F[id])]));
      const close = (v, P, b) => { if (v < near.v) Object.assign(near, { v, pair: [P.id, b], t }); if (v < T) wrong.add(`${P.mech} comes within ${f3(Math.max(0, v))} mm of ${b}`); };
      for (const P of moved) {
        const q = stage.tabs[P.mech], r = seen[P.mech] = seen[P.mech] || { first: t, slide: [0, 0], turn: [0, 0] }, host = panels[P.rides];
        r.slide = [Math.min(r.slide[0], q.dx), Math.max(r.slide[1], q.dx)]; r.turn = [Math.min(r.turn[0], q.deg), Math.max(r.turn[1], q.deg)];
        if (stage.deg < P.tab.from - 1e-9) wrong.add(`${P.mech} is pulled while the book is still opening, before ${P.tab.from} deg`);
        const pin = [P.tab.pin[0] + q.dx, P.tab.pin[1] + q.dy];
        if (!inPanel(pin, host) || panelEdgeDist(pin, host) < 1) wrong.add(`${P.mech} pin leaves ${P.rides}`);
        for (const b of ids) {
          if (b === P.id || b === P.rides) continue;
          if (body(b) === body(P.id)) { // another sheet in the same layer of the same panel
            if (panels[b].layer === P.layer && samp[P.id].some((p) => { const w = toLocal(F[b], at(F[P.id], p[0], p[1])); return inPanel([w[0], w[1]], panels[b]); })) wrong.add(`${P.mech} slides into ${b}`);
            continue;
          }
          if (panels[b].kind === 'page') { // the sheet stays above both pages
            const up = F[b].z.map((v) => v * panels[b].front);
            close(Math.min(...P.outline.map((p) => dot(sub(at(F[P.id], p[0], p[1]), F[b].o), up))), P, b);
            continue;
          }
          if (B[P.id][0].some((v, k) => v > B[b][1][k] + T) || B[b][0].some((v, k) => v > B[P.id][1][k] + T)) continue;
          if (crossing(P, F[P.id], panels[b], F[b], edges[P.id], edges[b]).depth > crossTol) { wrong.add(`${P.mech} cuts through ${b}`); continue; }
          close(panelGap(panels, samp, F, P.id, b, T, (w) => sharedHingeContact(nbr, hinges, panels, F, P.id, b, w, Math.max(2.5, 10 * T))).v, P, b);
        }
      }
    }
    const what = Object.entries(seen).map(([k, r]) => `${k} slides ${f3(r.slide[1] - r.slide[0])} mm and turns ${f3(r.turn[1] - r.turn[0])} deg from ${f3(r.first)} s`).join(', ');
    res.tabs = st(wrong.size ? 'FAIL' : 'PASS', wrong.size ? [...wrong].slice(0, 4).join('; ') : `${what || 'no tab moves'}${near.pair ? `; tightest gap ${f3(near.v)} mm (${near.pair.join(' / ')} at ${f3(near.t)} s)` : ''}`, { tightest: Number.isFinite(near.v) ? near.v : null, ranges: seen });
  }

  // 16. fabrication is never certified here
  return finish(K, res);
}

function finish(K, res) {
  res.fabrication = st('N/A', 'the printable pattern is a visual aid; folding it in real paper is not verified');
  const s = Object.values(res).map((r) => r.status);
  const verdict = s.includes('FAIL') ? 'FAIL' : s.includes('UNKNOWN') ? 'UNKNOWN' : 'PASS';
  return { tool: 'popup', spec: K.spec.name || null, verdict, checks: res };
}

/** Smallest sampled distance between two panels that are closer than 8 paper thicknesses, ignoring excused points. */
function panelGap(panels, samp, F, a, b, T, excused) {
  let best = { v: Infinity };
  for (const [p, q] of [[a, b], [b, a]]) {
    if (panels[p].kind === 'page') continue;
    const fp = F[p], fq = F[q], Q = panels[q];
    for (const s of samp[p]) {
      const w = at(fp, s[0], s[1]), l = toLocal(fq, w), h = Math.abs(l[2]);
      if (h >= best.v || h > 8 * T) continue;
      const r = regionDist([l[0], l[1]], Q), v = Math.hypot(h, r);
      if (v < best.v && v <= 8 * T && !excused(w)) best = { v, point: w };
    }
  }
  return best;
}

/** True when the contact point lies at a corner where both panels are hinged to one common neighbour. */
function sharedHingeContact(nbr, hinges, panels, F, a, b, point, r) {
  const A = panels[a].body, B = panels[b].body;
  const near = (rec) => {
    const id = rec.h.panels[rec.side], f = F[id];
    const l = toLocal(f, point), [p, q] = rec.h.local[rec.side];
    return Math.hypot(segDist([l[0], l[1]], p, q), l[2]) <= r;
  };
  const mine = (nbr.get(A) || []), theirs = (nbr.get(B) || []);
  // Same mechanism loop: a common neighbour R with both hinge lines passing the contact point.
  for (const x of mine) for (const y of theirs) if (x.to === y.to && near(x) && near(y)) return true;
  // Two steps away on one side (a page and the far panel of a V-fold meet only at the apex).
  for (const x of mine) if (near(x)) for (const z of nbr.get(x.to) || []) if (near(z)) for (const y of theirs) if (z.to === y.to && near(y)) return true;
  return false;
}

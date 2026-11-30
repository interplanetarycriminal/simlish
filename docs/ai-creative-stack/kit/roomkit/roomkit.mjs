#!/usr/bin/env node
// roomkit: a measured room spec (JSON, metres) to an editable Three.js scene, measured back from the
// generated geometry and checked against reference images from named, matched cameras.
//
//   node roomkit.mjs validate <spec.json>
//   node roomkit.mjs build    <spec.json> [--out dir]            room.glb, viewer.html, measure.json, measure.md
//   node roomkit.mjs measure  <spec.json|room.glb> [--spec spec.json] [--out dir]
//   node roomkit.mjs render   <spec.json> [--out dir] [--cameras a,b] [--ids]
//   node roomkit.mjs compare  <spec.json> --refs <dir> [--out dir] [--cameras a,b] [--cell 40] [--tau 20]
//   node roomkit.mjs import   <house-capture folder or json> [--out spec.json]
//
// Node 22+, no npm dependencies. Headless Chrome through fixtures/lib/cdp.mjs for rendering only.
import { existsSync, mkdirSync, readFileSync, writeFileSync, statSync, readdirSync } from 'node:fs';
import { basename, dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { deflateSync, inflateSync } from 'node:zlib';

const HERE = dirname(fileURLToPath(import.meta.url));
export const VERSION = 'roomkit/1';
const THREE_URL = 'https://cdn.jsdelivr.net/npm/three@0.187.0/build/three.module.js';
const THREE_ADDONS = 'https://cdn.jsdelivr.net/npm/three@0.187.0/examples/jsm/';

// ---------------------------------------------------------------- vector helpers
const sub2 = (a, b) => [a[0] - b[0], a[1] - b[1]];
const add2 = (a, b) => [a[0] + b[0], a[1] + b[1]];
const mul2 = (a, s) => [a[0] * s, a[1] * s];
const dot2 = (a, b) => a[0] * b[0] + a[1] * b[1];
const cross2 = (a, b) => a[0] * b[1] - a[1] * b[0];
const len2 = (a) => Math.hypot(a[0], a[1]);
const sub3 = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const dot3 = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross3 = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const len3 = (a) => Math.hypot(a[0], a[1], a[2]);
const norm3 = (a) => { const l = len3(a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
const fin = (v) => typeof v === 'number' && Number.isFinite(v);
const r3 = (v) => Math.round(v * 1000) / 1000;
const r6 = (v) => Math.round(v * 1e6) / 1e6;
const fmt = (v, d = 3) => Number(v).toFixed(d);

// ---------------------------------------------------------------- 2D polygon tools (plan coordinates [x, z])
/** Shoelace area in the (x, z) plane. Positive means counter-clockwise in (x, z). */
export function signedArea(poly) {
  let s = 0;
  for (let i = 0; i < poly.length; i++) { const a = poly[i], b = poly[(i + 1) % poly.length]; s += a[0] * b[1] - b[0] * a[1]; }
  return s / 2;
}
const orient = (a, b, c) => cross2(sub2(b, a), sub2(c, a));
const onSegment = (a, b, p, tol = 1e-9) => Math.min(a[0], b[0]) - tol <= p[0] && p[0] <= Math.max(a[0], b[0]) + tol && Math.min(a[1], b[1]) - tol <= p[1] && p[1] <= Math.max(a[1], b[1]) + tol;

/** Segment test. 'proper' = the interiors cross; 'touch' = they meet at an end point or overlap collinearly. */
export function segmentHit(a, b, c, d, tol = 1e-10) {
  const o1 = orient(a, b, c), o2 = orient(a, b, d), o3 = orient(c, d, a), o4 = orient(c, d, b);
  const s = (v) => (v > tol ? 1 : v < -tol ? -1 : 0);
  const s1 = s(o1), s2 = s(o2), s3 = s(o3), s4 = s(o4);
  if (s1 * s2 < 0 && s3 * s4 < 0) {
    const t = o3 / (o3 - o4);
    return { kind: 'proper', point: add2(a, mul2(sub2(b, a), t)) };
  }
  if (s1 === 0 && onSegment(a, b, c)) return { kind: 'touch', point: c };
  if (s2 === 0 && onSegment(a, b, d)) return { kind: 'touch', point: d };
  if (s3 === 0 && onSegment(c, d, a)) return { kind: 'touch', point: a };
  if (s4 === 0 && onSegment(c, d, b)) return { kind: 'touch', point: b };
  return null;
}

export function pointInPolygon(p, poly) {
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const a = poly[i], b = poly[j];
    if ((a[1] > p[1]) !== (b[1] > p[1]) && p[0] < ((b[0] - a[0]) * (p[1] - a[1])) / (b[1] - a[1]) + a[0]) inside = !inside;
  }
  return inside;
}

export function distPointSegment(p, a, b) {
  const ab = sub2(b, a), l2 = dot2(ab, ab);
  const t = l2 > 0 ? Math.max(0, Math.min(1, dot2(sub2(p, a), ab) / l2)) : 0;
  return len2(sub2(p, add2(a, mul2(ab, t))));
}
const distToBoundary = (p, poly) => Math.min(...poly.map((a, i) => distPointSegment(p, a, poly[(i + 1) % poly.length])));

/** Self-intersections of a closed polygon: [{i, j, point}] for edges i and j that cross, touch or fold back. */
export function polygonSelfIntersections(poly) {
  const n = poly.length, hits = [];
  for (let i = 0; i < n; i++) {
    const a = poly[i], b = poly[(i + 1) % n];
    for (let j = i + 1; j < n; j++) {
      const c = poly[j], d = poly[(j + 1) % n];
      const adjacent = j === i + 1 || (i === 0 && j === n - 1);
      if (adjacent) {
        // Adjacent edges share one point; they only intersect if they fold back over each other.
        const shared = j === i + 1 ? b : a, ea = j === i + 1 ? a : b, eb = j === i + 1 ? d : c;
        const u = sub2(ea, shared), v = sub2(eb, shared);
        if (Math.abs(cross2(u, v)) <= 1e-12 * Math.max(1, len2(u) * len2(v)) && dot2(u, v) > 0) hits.push({ i, j, point: shared });
        continue;
      }
      const h = segmentHit(a, b, c, d);
      if (h) hits.push({ i, j, point: h.point });
    }
  }
  return hits;
}

/** Ear-clipping triangulation of a simple polygon. Returns index triples, counter-clockwise in (x, z). */
export function triangulate(poly) {
  const n = poly.length;
  if (n < 3) return [];
  let idx = [...Array(n).keys()];
  if (signedArea(poly) < 0) idx.reverse();
  const tris = [];
  const inTri = (p, a, b, c) => orient(a, b, p) >= -1e-12 && orient(b, c, p) >= -1e-12 && orient(c, a, p) >= -1e-12;
  const same = (p, q) => p[0] === q[0] && p[1] === q[1];
  while (idx.length > 3) {
    let clipped = false;
    for (let k = 0; k < idx.length; k++) {
      const m = idx.length;
      const i0 = idx[(k + m - 1) % m], i1 = idx[k], i2 = idx[(k + 1) % m];
      const a = poly[i0], b = poly[i1], c = poly[i2];
      const turn = orient(a, b, c);
      if (Math.abs(turn) <= 1e-12) { idx.splice(k, 1); clipped = true; break; } // collinear vertex adds nothing
      if (turn < 0) continue; // reflex
      let blocked = false;
      for (const j of idx) {
        if (j === i0 || j === i1 || j === i2) continue;
        const p = poly[j];
        if (same(p, a) || same(p, b) || same(p, c)) continue;
        if (inTri(p, a, b, c)) { blocked = true; break; }
      }
      if (blocked) continue;
      tris.push([i0, i1, i2]); idx.splice(k, 1); clipped = true; break;
    }
    if (!clipped) throw new Error('Triangulation failed: the polygon is not simple.');
  }
  if (idx.length === 3 && Math.abs(orient(poly[idx[0]], poly[idx[1]], poly[idx[2]])) > 1e-12) tris.push(idx.slice());
  return tris;
}

export function convexHull(points) {
  const p = points.map((q) => [q[0], q[1]]).sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  if (p.length < 3) return p;
  const lower = [], upper = [];
  for (const q of p) { while (lower.length >= 2 && orient(lower[lower.length - 2], lower[lower.length - 1], q) <= 1e-12) lower.pop(); lower.push(q); }
  for (const q of p.slice().reverse()) { while (upper.length >= 2 && orient(upper[upper.length - 2], upper[upper.length - 1], q) <= 1e-12) upper.pop(); upper.push(q); }
  return lower.slice(0, -1).concat(upper.slice(0, -1));
}

// ---------------------------------------------------------------- spec: defaults, derived geometry, validation
const DEFAULT_MATERIALS = {
  wall: { color: '#e6e1d8', roughness: 0.9 },
  floor: { color: '#a98a64', roughness: 0.7 },
  ceiling: { color: '#f3f1ec', roughness: 0.95 },
  object: { color: '#7d8590', roughness: 0.6 },
};
const ID_RE = /^[A-Za-z0-9_-]+$/;

/** Rotate a plan vector about the vertical axis (degrees, counter-clockwise seen from above, same as Three's rotation.y). */
function rotY([x, z], deg) {
  const t = (deg * Math.PI) / 180, c = Math.cos(t), s = Math.sin(t);
  return [x * c + z * s, -x * s + z * c];
}

/** World footprint polygon of an object, in plan coordinates. */
export function objectFootprint(o) {
  const [px, , pz] = o.position;
  const rot = o.rotation || 0;
  let local;
  if (o.kind === 'box') { const [w, , d] = o.size; local = [[-w / 2, -d / 2], [w / 2, -d / 2], [w / 2, d / 2], [-w / 2, d / 2]]; }
  else if (o.kind === 'cylinder') { const n = o.segments || 32; local = [...Array(n)].map((_, i) => { const a = (2 * Math.PI * i) / n; return [o.radius * Math.cos(a), o.radius * Math.sin(a)]; }); }
  else local = o.footprint;
  return local.map((q) => { const r = rotY(q, rot); return [r[0] + px, r[1] + pz]; });
}
const objectHeight = (o) => (o.kind === 'box' ? o.size[1] : o.height);

function normaliseSpec(spec) {
  const floor = spec.floor.map((p) => [Number(p[0]), Number(p[1])]);
  const n = floor.length;
  const thick = Array.isArray(spec.wallThickness) ? spec.wallThickness.map(Number) : Array(n).fill(spec.wallThickness ?? 0.12);
  const materials = { ...DEFAULT_MATERIALS, ...(spec.materials || {}) };
  const surfaces = { floor: 'floor', walls: 'wall', ceiling: 'ceiling', ...(spec.surfaces || {}) };
  const openings = (spec.openings || []).map((o, k) => ({ id: o.id ?? `opening-${k}`, type: o.type || 'window', wall: o.wall, offset: o.offset, width: o.width, height: o.height,
    sill: o.sill ?? (o.type === 'door' ? 0 : undefined) }));
  const objects = (spec.objects || []).map((o, k) => ({ ...o, id: o.id ?? `object-${k}`, rotation: o.rotation ?? 0, material: o.material || 'object', segments: o.kind === 'cylinder' ? (o.segments ?? 32) : undefined }));
  const cameras = {};
  for (const [name, c] of Object.entries(spec.cameras || {})) cameras[name] = { position: c.position, target: c.target, fov: c.fov ?? 60, size: c.size || [480, 320] };
  return { name: spec.name || 'room', floor, ceilingHeight: spec.ceilingHeight, thickness: thick, materials, surfaces, openings, objects, cameras };
}

/** Walls derived from the floor polygon: inner line on the polygon edge, thickness outward, mitred outer corners. */
function deriveWalls(S) {
  const P = S.floor, n = P.length, sgn = signedArea(P) > 0 ? 1 : -1;
  const edges = P.map((p, i) => {
    const pe = P[(i + 1) % n], v = sub2(pe, p), L = len2(v), d = mul2(v, 1 / L);
    const nIn = mul2([-d[1], d[0]], sgn);
    return { index: i, p, pe, d, L, nIn, nOut: mul2(nIn, -1), t: S.thickness[i] };
  });
  // Outer corner i joins the outer lines of edge i-1 and edge i.
  const outer = P.map((p, i) => {
    const e0 = edges[(i + n - 1) % n], e1 = edges[i];
    const A = add2(e0.p, mul2(e0.nOut, e0.t)), B = add2(e1.p, mul2(e1.nOut, e1.t));
    const den = cross2(e0.d, e1.d);
    if (Math.abs(den) < 1e-9) return add2(p, mul2(e1.nOut, e1.t));
    const s = cross2(sub2(B, A), e1.d) / den;
    return add2(A, mul2(e0.d, s));
  });
  for (const e of edges) {
    e.q0 = outer[e.index]; e.q1 = outer[(e.index + 1) % n];
    e.a = dot2(sub2(e.q0, e.p), e.d); e.b = dot2(sub2(e.q1, e.p), e.d); // outer face span along the wall
    e.lo = Math.max(0, e.a); e.hi = Math.min(e.L, e.b); // where an opening can cut both faces
  }
  return { edges, sgn };
}

/**
 * Validate a spec. Returns { ok, errors: [{code, path, message}], warnings: [...] }.
 * Error codes: spec-shape, floor-shape, floor-duplicate-point, floor-self-intersects, floor-degenerate, ceiling-height,
 * wall-thickness, wall-too-short, opening-field, opening-wall, opening-outside-wall, openings-overlap, duplicate-id,
 * object-field, object-through-wall, object-through-ceiling, object-below-floor, object-floating, unknown-material,
 * material-field, camera-field.
 */
export function validateSpec(spec) {
  const errors = [], warnings = [];
  const err = (code, path, message) => errors.push({ code, path, message });
  const warn = (code, path, message) => warnings.push({ code, path, message });
  const done = () => ({ ok: errors.length === 0, errors, warnings });
  if (!spec || typeof spec !== 'object') { err('spec-shape', '', 'The spec must be a JSON object.'); return done(); }
  const P = spec.floor;
  if (!Array.isArray(P) || P.length < 3 || !P.every((p) => Array.isArray(p) && p.length === 2 && fin(p[0]) && fin(p[1]))) {
    err('floor-shape', 'floor', 'floor must be an array of at least 3 [x, z] points in metres.'); return done();
  }
  const n = P.length;
  for (let i = 0; i < n; i++) if (len2(sub2(P[(i + 1) % n], P[i])) < 1e-6) err('floor-duplicate-point', `floor[${(i + 1) % n}]`, `Floor points ${i} and ${(i + 1) % n} are the same point, so wall ${i} has no length.`);
  if (errors.length) return done();
  const crossings = polygonSelfIntersections(P);
  for (const h of crossings) err('floor-self-intersects', 'floor', `Floor edge ${h.i} (wall ${h.i}) meets edge ${h.j} (wall ${h.j}) at (${fmt(h.point[0])}, ${fmt(h.point[1])}); the floor outline must not cross itself.`);
  if (crossings.length) return done(); // area, walls and placement mean nothing for a crossed outline
  if (Math.abs(signedArea(P)) < 0.01) err('floor-degenerate', 'floor', `Floor area is ${fmt(Math.abs(signedArea(P)), 4)} m², too small for a room.`);
  if (!fin(spec.ceilingHeight) || spec.ceilingHeight <= 0 || spec.ceilingHeight > 20) err('ceiling-height', 'ceilingHeight', 'ceilingHeight must be a number of metres between 0 and 20.');
  const th = spec.wallThickness;
  if (th !== undefined && !(fin(th) && th > 0 && th <= 1) && !(Array.isArray(th) && th.length === n && th.every((t) => fin(t) && t > 0 && t <= 1)))
    err('wall-thickness', 'wallThickness', `wallThickness must be a number of metres in (0, 1], or an array of ${n} such numbers (one per wall).`);
  // Materials and surfaces.
  for (const [name, m] of Object.entries(spec.materials || {})) {
    if (!ID_RE.test(name)) err('material-field', `materials.${name}`, `Material name '${name}' may only use letters, digits, '-' and '_'.`);
    if (!m || typeof m.color !== 'string' || !/^#[0-9a-fA-F]{6}$/.test(m.color)) err('material-field', `materials.${name}.color`, `Material '${name}' needs a color like "#d8d2c4".`);
    if (m && m.roughness !== undefined && !(fin(m.roughness) && m.roughness >= 0 && m.roughness <= 1)) err('material-field', `materials.${name}.roughness`, `Material '${name}' roughness must be between 0 and 1.`);
  }
  if (errors.length) return done();
  const S = normaliseSpec(spec);
  for (const [k, v] of Object.entries(S.surfaces)) if (!S.materials[v]) err('unknown-material', `surfaces.${k}`, `Surface '${k}' uses material '${v}', which is not defined.`);
  const H = S.ceilingHeight;
  const { edges, sgn } = deriveWalls(S);
  const floorCCW = sgn > 0 ? P : P.slice().reverse();
  for (const e of edges) if (!(e.b - e.a > 0.01)) err('wall-too-short', `floor[${e.index}]`, `Wall ${e.index} is ${fmt(e.L)} m long, too short for its ${fmt(e.t)} m thickness at these corner angles (its outer face would vanish).`);
  for (let i = 0; i < n; i++) {
    const e0 = edges[(i + n - 1) % n], e1 = edges[i];
    const ang = Math.acos(Math.max(-1, Math.min(1, dot2(mul2(e0.d, -1), e1.d)))) * 180 / Math.PI;
    if (ang < 20) warn('sharp-corner', `floor[${i}]`, `Corner ${i} is ${fmt(ang, 1)} degrees; the mitred wall corner will be long and thin.`);
  }
  // Openings.
  const ids = new Set();
  const byWall = new Map();
  S.openings.forEach((o, k) => {
    const path = `openings[${k}]`;
    if (typeof o.id !== 'string' || !ID_RE.test(o.id)) { err('opening-field', `${path}.id`, `Opening ${k} id must use letters, digits, '-' and '_'.`); return; }
    if (ids.has(o.id)) err('duplicate-id', `${path}.id`, `Id '${o.id}' is used twice.`); ids.add(o.id);
    if (!['door', 'window', 'opening'].includes(o.type)) err('opening-field', `${path}.type`, `Opening '${o.id}' type must be door, window or opening.`);
    if (!Number.isInteger(o.wall) || o.wall < 0 || o.wall >= n) { err('opening-wall', `${path}.wall`, `Opening '${o.id}' wall must be an integer from 0 to ${n - 1} (wall i runs from floor point i to point i+1).`); return; }
    const bad = ['offset', 'width', 'height', 'sill'].filter((f) => !fin(o[f]));
    if (bad.length) { err('opening-field', path, `Opening '${o.id}' needs numeric ${bad.join(', ')} in metres${bad.includes('sill') ? ' (windows have no default sill)' : ''}.`); return; }
    if (o.width <= 0 || o.height <= 0 || o.sill < 0 || o.offset < 0) { err('opening-field', path, `Opening '${o.id}' needs width and height above 0, and offset and sill of 0 or more.`); return; }
    const e = edges[o.wall];
    if (o.offset < e.lo - 1e-9 || o.offset + o.width > e.hi + 1e-9)
      err('opening-outside-wall', path, `Opening '${o.id}' spans ${fmt(o.offset)} to ${fmt(o.offset + o.width)} m along wall ${o.wall}, but the wall can only take openings between ${fmt(e.lo)} and ${fmt(e.hi)} m (inner length ${fmt(e.L)} m, measured from floor point ${o.wall}).`);
    if (o.sill + o.height > H + 1e-9) err('opening-outside-wall', path, `Opening '${o.id}' reaches ${fmt(o.sill + o.height)} m, above the ${fmt(H)} m ceiling.`);
    if (o.type === 'door' && o.sill > 1e-9) warn('door-sill', path, `Door '${o.id}' starts ${fmt(o.sill)} m above the floor.`);
    if (!byWall.has(o.wall)) byWall.set(o.wall, []);
    byWall.get(o.wall).push(o);
  });
  for (const [w, list] of byWall) for (let i = 0; i < list.length; i++) for (let j = i + 1; j < list.length; j++) {
    const A = list[i], B = list[j];
    const du = Math.min(A.offset + A.width, B.offset + B.width) - Math.max(A.offset, B.offset);
    const dv = Math.min(A.sill + A.height, B.sill + B.height) - Math.max(A.sill, B.sill);
    if (du > 1e-6 && dv > 1e-6) err('openings-overlap', 'openings', `Openings '${A.id}' and '${B.id}' overlap on wall ${w} by ${fmt(du)} m along the wall.`);
  }
  // Objects.
  const placed = [];
  S.objects.forEach((o, k) => {
    const path = `objects[${k}]`;
    if (typeof o.id !== 'string' || !ID_RE.test(o.id)) { err('object-field', `${path}.id`, `Object ${k} id must use letters, digits, '-' and '_'.`); return; }
    if (ids.has(o.id)) err('duplicate-id', `${path}.id`, `Id '${o.id}' is used twice.`); ids.add(o.id);
    if (!Array.isArray(o.position) || o.position.length !== 3 || !o.position.every(fin) || !fin(o.rotation)) { err('object-field', path, `Object '${o.id}' needs position [x, y, z] (y = bottom) and rotation in degrees.`); return; }
    if (o.kind === 'box') { if (!Array.isArray(o.size) || o.size.length !== 3 || !o.size.every((v) => fin(v) && v > 0)) { err('object-field', `${path}.size`, `Box '${o.id}' needs size [width, height, depth] above 0.`); return; } }
    else if (o.kind === 'cylinder') { if (!(fin(o.radius) && o.radius > 0 && fin(o.height) && o.height > 0 && Number.isInteger(o.segments) && o.segments >= 8)) { err('object-field', path, `Cylinder '${o.id}' needs radius and height above 0 and at least 8 segments.`); return; } }
    else if (o.kind === 'extrude') {
      if (!Array.isArray(o.footprint) || o.footprint.length < 3 || !o.footprint.every((p) => Array.isArray(p) && p.length === 2 && p.every(fin)) || !(fin(o.height) && o.height > 0)) { err('object-field', path, `Extrusion '${o.id}' needs footprint [[x, z], ...] (3 points or more, relative to position) and height above 0.`); return; }
      if (polygonSelfIntersections(o.footprint).length || Math.abs(signedArea(o.footprint)) < 1e-6) { err('object-field', `${path}.footprint`, `Extrusion '${o.id}' footprint crosses itself or has no area.`); return; }
    } else { err('object-field', `${path}.kind`, `Object '${o.id}' kind must be box, cylinder or extrude.`); return; }
    if (!S.materials[o.material]) err('unknown-material', `${path}.material`, `Object '${o.id}' uses material '${o.material}', which is not defined.`);
    const fp = objectFootprint(o), y0 = o.position[1], y1 = y0 + objectHeight(o);
    // Through a wall: any footprint corner beyond a wall's inner face, or an edge crossing one.
    const crossed = new Set(); let depth = 0;
    for (const q of fp) {
      if (!pointInPolygon(q, floorCCW) && distToBoundary(q, P) > 1e-6) {
        let best = 0; for (let i = 1; i < n; i++) if (distPointSegment(q, P[i], P[(i + 1) % n]) < distPointSegment(q, P[best], P[(best + 1) % n])) best = i;
        crossed.add(best); depth = Math.max(depth, distToBoundary(q, P));
      }
    }
    for (let a = 0; a < fp.length; a++) for (let i = 0; i < n; i++) { const h = segmentHit(fp[a], fp[(a + 1) % fp.length], P[i], P[(i + 1) % n]); if (h && h.kind === 'proper') crossed.add(i); }
    if (crossed.size) err('object-through-wall', path, `Object '${o.id}' passes through wall ${[...crossed].sort((a, b) => a - b).join(' and wall ')}${depth ? `: up to ${fmt(depth)} m of its footprint lies beyond the wall's inner face` : ''}.`);
    if (y1 > H + 1e-6) err('object-through-ceiling', path, `Object '${o.id}' top is at ${fmt(y1)} m, above the ${fmt(H)} m ceiling.`);
    placed.push({ o, fp, y0, y1, path });
  });
  for (const it of placed) {
    const { o, fp, y0, y1, path } = it;
    if (y0 < -0.005) { err('object-below-floor', path, `Object '${o.id}' bottom is ${fmt(-y0)} m below the floor.`); continue; }
    if (y0 <= 0.005) continue;
    const centre = fp.reduce((s, q) => add2(s, mul2(q, 1 / fp.length)), [0, 0]);
    const support = placed.find((b) => b !== it && Math.abs(b.y1 - y0) <= 0.01 && (pointInPolygon(centre, b.fp) || fp.some((q) => pointInPolygon(q, b.fp))));
    const onWall = o.mount === 'wall' && Math.min(...fp.map((q) => distToBoundary(q, P))) <= 0.02;
    const onCeiling = o.mount === 'ceiling' && Math.abs(y1 - H) <= 0.01;
    if (!support && !onWall && !onCeiling) err('object-floating', path, `Object '${o.id}' bottom is ${fmt(y0)} m above the floor and nothing holds it: set position y to 0, rest it on another object's top, or set mount to "wall" (within 2 cm of a wall) or "ceiling" (top at the ceiling).`);
  }
  for (let i = 0; i < placed.length; i++) for (let j = i + 1; j < placed.length; j++) {
    const A = placed[i], B = placed[j];
    if (Math.min(A.y1, B.y1) - Math.max(A.y0, B.y0) <= 1e-6) continue;
    const touch = A.fp.some((q) => pointInPolygon(q, B.fp)) || B.fp.some((q) => pointInPolygon(q, A.fp)) ||
      A.fp.some((q, a) => B.fp.some((r, b) => segmentHit(q, A.fp[(a + 1) % A.fp.length], r, B.fp[(b + 1) % B.fp.length])?.kind === 'proper'));
    if (touch) warn('objects-overlap', 'objects', `Objects '${A.o.id}' and '${B.o.id}' overlap.`);
  }
  // Cameras.
  for (const [name, c] of Object.entries(spec.cameras || {})) {
    const path = `cameras.${name}`;
    if (!ID_RE.test(name)) err('camera-field', path, `Camera name '${name}' may only use letters, digits, '-' and '_'.`);
    const v3 = (a) => Array.isArray(a) && a.length === 3 && a.every(fin);
    if (!v3(c.position) || !v3(c.target) || len3(sub3(c.position, c.target)) < 1e-6) { err('camera-field', path, `Camera '${name}' needs distinct position and target [x, y, z].`); continue; }
    const fov = c.fov ?? 60, size = c.size || [480, 320];
    if (!(fin(fov) && fov > 1 && fov < 170)) err('camera-field', `${path}.fov`, `Camera '${name}' fov is the vertical field of view in degrees, between 1 and 170.`);
    if (!Array.isArray(size) || size.length !== 2 || !size.every((v) => Number.isInteger(v) && v >= 16 && v <= 4096)) err('camera-field', `${path}.size`, `Camera '${name}' size must be [width, height] in pixels.`);
    const horiz = len2([c.target[0] - c.position[0], c.target[2] - c.position[2]]);
    if (horiz < 1e-9) err('camera-field', path, `Camera '${name}' looks straight up or down; give the target a small horizontal offset.`);
    if (!pointInPolygon([c.position[0], c.position[2]], floorCCW) || c.position[1] <= 0 || c.position[1] >= H) warn('camera-outside', path, `Camera '${name}' is outside the room volume.`);
  }
  return done();
}

// ---------------------------------------------------------------- geometry
class MeshBuilder {
  constructor(name, material) { this.name = name; this.material = material; this.p = []; this.n = []; this.i = []; }
  /** Polygon (3+ points, loop order, planar) facing normal nrm; fan-split, so pass convex loops only. */
  poly(pts, nrm) {
    let nw = [0, 0, 0];
    for (let k = 0; k < pts.length; k++) { const a = pts[k], b = pts[(k + 1) % pts.length]; nw = [nw[0] + (a[1] - b[1]) * (a[2] + b[2]), nw[1] + (a[2] - b[2]) * (a[0] + b[0]), nw[2] + (a[0] - b[0]) * (a[1] + b[1])]; }
    if (len3(nw) < 1e-12) return;
    const loop = dot3(nw, nrm) < 0 ? pts.slice().reverse() : pts;
    const base = this.p.length / 3;
    for (const v of loop) { this.p.push(v[0], v[1], v[2]); this.n.push(nrm[0], nrm[1], nrm[2]); }
    for (let k = 1; k < loop.length - 1; k++) this.i.push(base, base + k, base + k + 1);
  }
  /** Simple polygon in plan coordinates at height y, ear-clipped. */
  planPolygon(plan, y, nrm) {
    for (const [a, b, c] of triangulate(plan)) this.poly([[plan[a][0], y, plan[a][1]], [plan[b][0], y, plan[b][1]], [plan[c][0], y, plan[c][1]]], nrm);
  }
  get triangles() { return this.i.length / 3; }
}

/** Cells of a rectangle face [u0,u1] x [0,H] that are not inside any hole, merged along rows. */
function faceCells(u0, u1, H, holes) {
  const uniq = (vals) => { const s = vals.slice().sort((a, b) => a - b), out = []; for (const v of s) if (!out.length || v - out[out.length - 1] > 1e-9) out.push(v); return out; };
  const us = uniq([u0, u1, ...holes.flatMap((h) => [h.u0, h.u1])].map((u) => Math.min(u1, Math.max(u0, u))));
  const vs = uniq([0, H, ...holes.flatMap((h) => [h.v0, h.v1])].map((v) => Math.min(H, Math.max(0, v))));
  const cells = [];
  for (let r = 0; r < vs.length - 1; r++) {
    let run = null;
    for (let c = 0; c < us.length - 1; c++) {
      const uc = (us[c] + us[c + 1]) / 2, vc = (vs[r] + vs[r + 1]) / 2;
      const hole = holes.some((h) => uc > h.u0 && uc < h.u1 && vc > h.v0 && vc < h.v1);
      if (!hole) { if (run) run.u1 = us[c + 1]; else run = { u0: us[c], u1: us[c + 1], v0: vs[r], v1: vs[r + 1] }; }
      else if (run) { cells.push(run); run = null; }
    }
    if (run) cells.push(run);
  }
  return cells;
}

/** Build the room: a scene description ready for writeGLB, plus the derived walls. Throws on an invalid spec. */
export function buildRoom(spec) {
  const v = validateSpec(spec);
  if (!v.ok) { const e = new Error('Invalid room spec:\n' + v.errors.map((x) => `  [${x.code}] ${x.path}: ${x.message}`).join('\n')); e.validation = v; throw e; }
  const S = normaliseSpec(spec), H = S.ceilingHeight;
  const { edges, sgn } = deriveWalls(S);
  const matNames = Object.keys(S.materials), matIndex = (name) => matNames.indexOf(name);
  const nodes = [], roots = [];
  const addMeshNode = (mb, extras) => { nodes.push({ name: mb.name, mesh: mb, extras }); return nodes.length - 1; };
  const floorCCW = sgn > 0 ? S.floor : S.floor.slice().reverse();
  const floor = new MeshBuilder('floor', matIndex(S.surfaces.floor)); floor.planPolygon(floorCCW, 0, [0, 1, 0]);
  const ceiling = new MeshBuilder('ceiling', matIndex(S.surfaces.ceiling)); ceiling.planPolygon(floorCCW, H, [0, -1, 0]);
  roots.push(addMeshNode(floor, { roomkit: { kind: 'floor' } }), addMeshNode(ceiling, { roomkit: { kind: 'ceiling' } }));
  const wm = matIndex(S.surfaces.walls);
  for (const e of edges) {
    const at = (u, y, outer = false) => { const b = outer ? add2(e.p, mul2(e.nOut, e.t)) : e.p; return [b[0] + e.d[0] * u, y, b[1] + e.d[1] * u]; };
    const nIn3 = [e.nIn[0], 0, e.nIn[1]], nOut3 = [e.nOut[0], 0, e.nOut[1]], d3 = [e.d[0], 0, e.d[1]];
    const ops = S.openings.filter((o) => o.wall === e.index);
    const holes = ops.map((o) => ({ u0: o.offset, u1: o.offset + o.width, v0: o.sill, v1: o.sill + o.height }));
    const inner = new MeshBuilder(`wall_${e.index}_inner`, wm);
    for (const c of faceCells(0, e.L, H, holes)) inner.poly([at(c.u0, c.v0), at(c.u1, c.v0), at(c.u1, c.v1), at(c.u0, c.v1)], nIn3);
    const outer = new MeshBuilder(`wall_${e.index}_outer`, wm);
    for (const c of faceCells(e.a, e.b, H, holes)) outer.poly([at(c.u0, c.v0, true), at(c.u1, c.v0, true), at(c.u1, c.v1, true), at(c.u0, c.v1, true)], nOut3);
    const cap = new MeshBuilder(`wall_${e.index}_cap`, wm);
    cap.poly([[e.p[0], H, e.p[1]], [e.pe[0], H, e.pe[1]], [e.q1[0], H, e.q1[1]], [e.q0[0], H, e.q0[1]]], [0, 1, 0]);
    const children = [addMeshNode(inner), addMeshNode(outer), addMeshNode(cap)];
    for (const o of ops) {
      const rv = new MeshBuilder(`opening_${o.id}`, wm), u0 = o.offset, u1 = o.offset + o.width, v0 = o.sill, v1 = o.sill + o.height;
      rv.poly([at(u0, v0), at(u0, v1), at(u0, v1, true), at(u0, v0, true)], d3);
      rv.poly([at(u1, v0), at(u1, v1), at(u1, v1, true), at(u1, v0, true)], d3.map((x) => -x));
      if (v1 < H - 1e-9) rv.poly([at(u0, v1), at(u1, v1), at(u1, v1, true), at(u0, v1, true)], [0, -1, 0]);
      if (v0 > 1e-9) rv.poly([at(u0, v0), at(u1, v0), at(u1, v0, true), at(u0, v0, true)], [0, 1, 0]);
      children.push(addMeshNode(rv, { roomkit: { kind: 'opening', id: o.id, type: o.type, wall: e.index } }));
    }
    const mid = add2(e.p, mul2(e.d, e.L / 2));
    nodes.push({ name: `wall_${e.index}`, children, extras: { roomkit: { kind: 'wall', index: e.index, normal: [r6(e.nIn[0]), 0, r6(e.nIn[1])], centre: [r6(mid[0]), r6(H / 2), r6(mid[1])] } } });
    roots.push(nodes.length - 1);
  }
  for (const o of S.objects) {
    const fp = objectFootprint(o), ccw = signedArea(fp) > 0 ? fp : fp.slice().reverse();
    const y0 = o.position[1], y1 = y0 + objectHeight(o);
    const mb = new MeshBuilder(`object_${o.id}`, matIndex(o.material));
    mb.planPolygon(ccw, y1, [0, 1, 0]); mb.planPolygon(ccw, y0, [0, -1, 0]);
    for (let k = 0; k < ccw.length; k++) {
      const a = ccw[k], b = ccw[(k + 1) % ccw.length], d = sub2(b, a), l = len2(d);
      if (l < 1e-12) continue;
      const out = [d[1] / l, 0, -d[0] / l]; // right of the edge = outside for a counter-clockwise loop
      mb.poly([[a[0], y0, a[1]], [b[0], y0, b[1]], [b[0], y1, b[1]], [a[0], y1, a[1]]], out);
    }
    roots.push(addMeshNode(mb, { roomkit: { kind: 'object', id: o.id, shape: o.kind } }));
  }
  const cameras = [];
  for (const [name, c] of Object.entries(S.cameras)) {
    cameras.push({ name, type: 'perspective', perspective: { yfov: (c.fov * Math.PI) / 180, aspectRatio: c.size[0] / c.size[1], znear: 0.02, zfar: 200 } });
    nodes.push({ name: `camera_${name}`, camera: cameras.length - 1, translation: c.position, rotation: lookQuaternion(c.position, c.target), extras: { roomkit: { kind: 'camera', name, target: c.target, size: c.size } } });
    roots.push(nodes.length - 1);
  }
  const materials = matNames.map((name) => ({ name, color: hexToLinear(S.materials[name].color), roughness: S.materials[name].roughness ?? 0.8, metalness: S.materials[name].metalness ?? 0 }));
  return { name: S.name, nodes, roots, materials, cameras, spec: S, walls: edges, warnings: v.warnings };
}

function hexToLinear(hex) {
  return [1, 3, 5].map((i) => { const c = parseInt(hex.slice(i, i + 2), 16) / 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; });
}

/** Quaternion [x, y, z, w] that turns a glTF camera (looking down -Z, +Y up) to look from pos at target. */
export function lookQuaternion(pos, target) {
  const z = norm3(sub3(pos, target));
  let x = cross3([0, 1, 0], z); x = len3(x) < 1e-9 ? [1, 0, 0] : norm3(x);
  const y = cross3(z, x);
  const m00 = x[0], m01 = y[0], m02 = z[0], m10 = x[1], m11 = y[1], m12 = z[1], m20 = x[2], m21 = y[2], m22 = z[2];
  const tr = m00 + m11 + m22;
  let q;
  if (tr > 0) { const s = 0.5 / Math.sqrt(tr + 1); q = [(m21 - m12) * s, (m02 - m20) * s, (m10 - m01) * s, 0.25 / s]; }
  else if (m00 > m11 && m00 > m22) { const s = 2 * Math.sqrt(1 + m00 - m11 - m22); q = [0.25 * s, (m01 + m10) / s, (m02 + m20) / s, (m21 - m12) / s]; }
  else if (m11 > m22) { const s = 2 * Math.sqrt(1 + m11 - m00 - m22); q = [(m01 + m10) / s, 0.25 * s, (m12 + m21) / s, (m02 - m20) / s]; }
  else { const s = 2 * Math.sqrt(1 + m22 - m00 - m11); q = [(m02 + m20) / s, (m12 + m21) / s, 0.25 * s, (m10 - m01) / s]; }
  const l = Math.hypot(...q); return q.map((v) => v / l);
}

// ---------------------------------------------------------------- glTF 2.0 binary writer and reader
/** Minimal GLB writer: one buffer, POSITION + NORMAL + indices per mesh, metallic-roughness materials, perspective cameras. */
export function writeGLB(room) {
  const json = { asset: { version: '2.0', generator: 'kit/roomkit' }, scene: 0, scenes: [{ name: room.name, nodes: room.roots }],
    nodes: [], meshes: [], materials: room.materials.map((m) => ({ name: m.name, pbrMetallicRoughness: { baseColorFactor: [...m.color, 1], metallicFactor: m.metalness, roughnessFactor: m.roughness } })),
    accessors: [], bufferViews: [], buffers: [] };
  if (room.cameras.length) json.cameras = room.cameras.map((c) => ({ name: c.name, type: c.type, perspective: c.perspective }));
  const parts = []; let offset = 0;
  const view = (typed, target) => {
    const pad = (4 - (offset % 4)) % 4; if (pad) { parts.push(Buffer.alloc(pad)); offset += pad; }
    const b = Buffer.from(typed.buffer, typed.byteOffset, typed.byteLength);
    json.bufferViews.push({ buffer: 0, byteOffset: offset, byteLength: b.length, target }); parts.push(b); offset += b.length;
    return json.bufferViews.length - 1;
  };
  for (const node of room.nodes) {
    const out = { name: node.name };
    if (node.children?.length) out.children = node.children;
    if (node.translation) out.translation = node.translation;
    if (node.rotation) out.rotation = node.rotation;
    if (node.camera !== undefined) out.camera = node.camera;
    if (node.extras) out.extras = node.extras;
    if (node.mesh && node.mesh.i.length) {
      const pos = new Float32Array(node.mesh.p), nrm = new Float32Array(node.mesh.n), count = pos.length / 3;
      const idx = count > 65535 ? new Uint32Array(node.mesh.i) : new Uint16Array(node.mesh.i);
      const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
      for (let k = 0; k < pos.length; k++) { min[k % 3] = Math.min(min[k % 3], pos[k]); max[k % 3] = Math.max(max[k % 3], pos[k]); }
      json.accessors.push({ bufferView: view(pos, 34962), componentType: 5126, count, type: 'VEC3', min, max });
      json.accessors.push({ bufferView: view(nrm, 34962), componentType: 5126, count, type: 'VEC3' });
      json.accessors.push({ bufferView: view(idx, 34963), componentType: idx instanceof Uint32Array ? 5125 : 5123, count: idx.length, type: 'SCALAR' });
      const a = json.accessors.length;
      json.meshes.push({ name: node.name, primitives: [{ attributes: { POSITION: a - 3, NORMAL: a - 2 }, indices: a - 1, material: node.mesh.material, mode: 4 }] });
      out.mesh = json.meshes.length - 1;
    }
    json.nodes.push(out);
  }
  const pad = (4 - (offset % 4)) % 4; if (pad) { parts.push(Buffer.alloc(pad)); offset += pad; }
  json.buffers.push({ byteLength: offset });
  let js = Buffer.from(JSON.stringify(json), 'utf8');
  if (js.length % 4) js = Buffer.concat([js, Buffer.alloc(4 - (js.length % 4), 0x20)]);
  const bin = Buffer.concat(parts);
  const header = Buffer.alloc(12); header.writeUInt32LE(0x46546c67, 0); header.writeUInt32LE(2, 4); header.writeUInt32LE(12 + 8 + js.length + 8 + bin.length, 8);
  const ch = (len, type) => { const b = Buffer.alloc(8); b.writeUInt32LE(len, 0); b.writeUInt32LE(type, 4); return b; };
  return Buffer.concat([header, ch(js.length, 0x4e4f534a), js, ch(bin.length, 0x004e4942), bin]);
}

const COMP = { 5120: [Int8Array, 1], 5121: [Uint8Array, 1], 5122: [Int16Array, 2], 5123: [Uint16Array, 2], 5125: [Uint32Array, 4], 5126: [Float32Array, 4] };
const NCOMP = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 };

/** Parse a GLB. Returns { json, bin, accessor(i), primitives() } where primitives are in world space with node names. */
export function readGLB(buf) {
  if (buf.length < 20 || buf.readUInt32LE(0) !== 0x46546c67) throw new Error('Not a GLB file (bad magic).');
  if (buf.readUInt32LE(4) !== 2) throw new Error('GLB version is not 2.');
  if (buf.readUInt32LE(8) !== buf.length) throw new Error(`GLB length field ${buf.readUInt32LE(8)} does not match the file size ${buf.length}.`);
  let off = 12, json = null, bin = null;
  while (off < buf.length) {
    const len = buf.readUInt32LE(off), type = buf.readUInt32LE(off + 4);
    if (len % 4) throw new Error('GLB chunk length is not a multiple of 4.');
    const data = buf.subarray(off + 8, off + 8 + len);
    if (type === 0x4e4f534a) json = JSON.parse(data.toString('utf8')); else if (type === 0x004e4942) bin = data;
    off += 8 + len;
  }
  if (!json) throw new Error('GLB has no JSON chunk.');
  const accessor = (i) => {
    const a = json.accessors[i], bv = json.bufferViews[a.bufferView], [T, size] = COMP[a.componentType], nc = NCOMP[a.type];
    const stride = bv.byteStride || size * nc, start = (bv.byteOffset || 0) + (a.byteOffset || 0);
    if (start + stride * (a.count - 1) + size * nc > (bv.byteOffset || 0) + bv.byteLength || (bv.byteOffset || 0) + bv.byteLength > bin.length) throw new Error(`Accessor ${i} runs past its buffer view.`);
    const out = new T(a.count * nc), dv = new DataView(bin.buffer, bin.byteOffset, bin.byteLength);
    const get = { 5120: 'getInt8', 5121: 'getUint8', 5122: 'getInt16', 5123: 'getUint16', 5125: 'getUint32', 5126: 'getFloat32' }[a.componentType];
    for (let k = 0; k < a.count; k++) for (let c = 0; c < nc; c++) out[k * nc + c] = dv[get](start + k * stride + c * size, true);
    return out;
  };
  const primitives = () => {
    const list = [];
    const visit = (ni, parent) => {
      const node = json.nodes[ni], m = nodeMatrix(node), world = parent ? mat4mul(parent, m) : m;
      if (node.mesh !== undefined) for (const prim of json.meshes[node.mesh].primitives) {
        const pos = accessor(prim.attributes.POSITION), nrm = prim.attributes.NORMAL !== undefined ? accessor(prim.attributes.NORMAL) : null;
        const idx = prim.indices !== undefined ? accessor(prim.indices) : Uint32Array.from({ length: pos.length / 3 }, (_, k) => k);
        const wp = new Float64Array(pos.length), wn = nrm ? new Float64Array(nrm.length) : null;
        for (let k = 0; k < pos.length; k += 3) {
          const p = applyMat(world, [pos[k], pos[k + 1], pos[k + 2]], 1); wp[k] = p[0]; wp[k + 1] = p[1]; wp[k + 2] = p[2];
          if (wn) { const q = norm3(applyMat(world, [nrm[k], nrm[k + 1], nrm[k + 2]], 0)); wn[k] = q[0]; wn[k + 1] = q[1]; wn[k + 2] = q[2]; }
        }
        list.push({ name: node.name, extras: node.extras, parent: parentName(ni), positions: wp, normals: wn, indices: idx, material: json.materials?.[prim.material]?.name });
      }
      for (const c of node.children || []) visit(c, world);
    };
    const parentOf = new Map(); json.nodes.forEach((nd, i) => (nd.children || []).forEach((c) => parentOf.set(c, i)));
    const parentName = (ni) => (parentOf.has(ni) ? json.nodes[parentOf.get(ni)].name : null);
    for (const r of json.scenes[json.scene ?? 0].nodes) visit(r, null);
    return list;
  };
  return { json, bin, accessor, primitives };
}
function nodeMatrix(node) {
  if (node.matrix) return node.matrix.slice();
  const [tx, ty, tz] = node.translation || [0, 0, 0], [x, y, z, w] = node.rotation || [0, 0, 0, 1], [sx, sy, sz] = node.scale || [1, 1, 1];
  return [(1 - 2 * (y * y + z * z)) * sx, 2 * (x * y + z * w) * sx, 2 * (x * z - y * w) * sx, 0,
    2 * (x * y - z * w) * sy, (1 - 2 * (x * x + z * z)) * sy, 2 * (y * z + x * w) * sy, 0,
    2 * (x * z + y * w) * sz, 2 * (y * z - x * w) * sz, (1 - 2 * (x * x + y * y)) * sz, 0, tx, ty, tz, 1];
}
function mat4mul(a, b) { const o = Array(16).fill(0); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) for (let k = 0; k < 4; k++) o[c * 4 + r] += a[k * 4 + r] * b[c * 4 + k]; return o; }
const applyMat = (m, v, w) => [0, 1, 2].map((r) => m[r] * v[0] + m[4 + r] * v[1] + m[8 + r] * v[2] + m[12 + r] * w);

// ---------------------------------------------------------------- measurement from geometry
function triArea3(P, a, b, c) {
  const A = [P[3 * a], P[3 * a + 1], P[3 * a + 2]], B = [P[3 * b], P[3 * b + 1], P[3 * b + 2]], C = [P[3 * c], P[3 * c + 1], P[3 * c + 2]];
  return len3(cross3(sub3(B, A), sub3(C, A))) / 2;
}

/** Holes in a planar wall face, found as grid cells of the face's own vertex lines that no triangle covers. */
function faceHoles(uv, idx) {
  const uniq = (vals) => { const s = vals.slice().sort((a, b) => a - b), out = []; for (const v of s) if (!out.length || v - out[out.length - 1] > 1e-7) out.push(v); return out; };
  const us = uniq(uv.map((q) => q[0])), vs = uniq(uv.map((q) => q[1]));
  const tris = []; for (let k = 0; k < idx.length; k += 3) tris.push([uv[idx[k]], uv[idx[k + 1]], uv[idx[k + 2]]]);
  const covered = (p) => tris.some(([a, b, c]) => { const o1 = orient(a, b, p), o2 = orient(b, c, p), o3 = orient(c, a, p); return (o1 >= -1e-12 && o2 >= -1e-12 && o3 >= -1e-12) || (o1 <= 1e-12 && o2 <= 1e-12 && o3 <= 1e-12); });
  const C = us.length - 1, R = vs.length - 1, open = new Uint8Array(C * R);
  for (let r = 0; r < R; r++) for (let c = 0; c < C; c++) open[r * C + c] = covered([(us[c] + us[c + 1]) / 2, (vs[r] + vs[r + 1]) / 2]) ? 0 : 1;
  const seen = new Uint8Array(C * R), holes = [];
  for (let s = 0; s < C * R; s++) {
    if (!open[s] || seen[s]) continue;
    const stack = [s]; seen[s] = 1; let c0 = C, c1 = -1, r0 = R, r1 = -1, cells = 0;
    while (stack.length) {
      const k = stack.pop(), r = Math.floor(k / C), c = k % C; cells++;
      c0 = Math.min(c0, c); c1 = Math.max(c1, c); r0 = Math.min(r0, r); r1 = Math.max(r1, r);
      for (const [dr, dc] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { const rr = r + dr, cc = c + dc; if (rr >= 0 && rr < R && cc >= 0 && cc < C && open[rr * C + cc] && !seen[rr * C + cc]) { seen[rr * C + cc] = 1; stack.push(rr * C + cc); } }
    }
    holes.push({ u0: us[c0], u1: us[c1 + 1], v0: vs[r0], v1: vs[r1 + 1], rectangular: cells === (c1 - c0 + 1) * (r1 - r0 + 1) });
  }
  return holes.sort((a, b) => a.u0 - b.u0);
}

/**
 * Measure a built room from its GLB geometry alone. If a spec is given, the report also lists spec values and
 * differences, and the spec only decides which end of each wall is its start. Tolerance in metres (and m² for areas).
 */
export function measureGLB(glbBuf, spec = null, tol = 0.001) {
  const prims = readGLB(glbBuf).primitives();
  const byName = new Map(prims.map((p) => [p.name, p]));
  const S = spec ? normaliseSpec(spec) : null, derived = S ? deriveWalls(S).edges : null;
  const rep = { tolerance: tol, items: [], floor: {}, walls: [], openings: [], objects: [] };
  const item = (name, specV, measured) => { const delta = specV === null || specV === undefined ? null : measured - specV; const ok = delta === null ? null : Math.abs(delta) <= tol; rep.items.push({ name, spec: specV === null || specV === undefined ? null : r6(specV), measured: r6(measured), delta: delta === null ? null : r6(delta), ok }); return r6(measured); };
  // Floor: area from triangles, perimeter from edges used by exactly one triangle.
  const fl = byName.get('floor');
  if (!fl) throw new Error('No floor mesh in the GLB.');
  let area = 0; const edgeUse = new Map(), key = (k) => `${fl.positions[3 * k].toFixed(6)},${fl.positions[3 * k + 2].toFixed(6)}`;
  for (let k = 0; k < fl.indices.length; k += 3) {
    const t = [fl.indices[k], fl.indices[k + 1], fl.indices[k + 2]];
    area += triArea3(fl.positions, ...t);
    for (let e = 0; e < 3; e++) { const a = key(t[e]), b = key(t[(e + 1) % 3]); const kk = a < b ? `${a}|${b}` : `${b}|${a}`; edgeUse.set(kk, (edgeUse.get(kk) || 0) + 1); }
  }
  let perimeter = 0; for (const [kk, c] of edgeUse) if (c === 1) { const [a, b] = kk.split('|').map((s) => s.split(',').map(Number)); perimeter += len2(sub2(a, b)); }
  rep.floor = { area: item('floor area (m²)', S ? Math.abs(signedArea(S.floor)) : null, area), perimeter: item('floor perimeter', S ? derived.reduce((s, e) => s + e.L, 0) : null, perimeter) };
  const ce = byName.get('ceiling');
  if (ce) { let ys = 0; for (let k = 1; k < ce.positions.length; k += 3) ys += ce.positions[k]; rep.floor.ceilingHeight = item('ceiling height', S ? S.ceilingHeight : null, ys / (ce.positions.length / 3)); }
  // Walls.
  for (let i = 0; byName.has(`wall_${i}_inner`); i++) {
    const inner = byName.get(`wall_${i}_inner`), outer = byName.get(`wall_${i}_outer`);
    let nx = 0, nz = 0; for (let k = 0; k < inner.normals.length; k += 3) { nx += inner.normals[k]; nz += inner.normals[k + 2]; }
    const nIn = mul2([nx, nz], 1 / len2([nx, nz]));
    let d = [nIn[1], -nIn[0]]; // walking along the wall with the room on the left
    const ref = derived?.[i]; if (ref && dot2(d, ref.d) < 0) d = mul2(d, -1);
    const P = inner.positions, nv = P.length / 3;
    const proj = []; let ymin = Infinity, ymax = -Infinity;
    for (let k = 0; k < nv; k++) { proj.push(P[3 * k] * d[0] + P[3 * k + 2] * d[1]); ymin = Math.min(ymin, P[3 * k + 1]); ymax = Math.max(ymax, P[3 * k + 1]); }
    const umin = Math.min(...proj), umax = Math.max(...proj), k0 = proj.indexOf(umin), k1 = proj.indexOf(umax);
    const start = [P[3 * k0], P[3 * k0 + 2]], end = [P[3 * k1], P[3 * k1 + 2]];
    const plane = P[3 * k0] * nIn[0] + P[3 * k0 + 2] * nIn[1];
    let thickness = null; if (outer) thickness = plane - (outer.positions[0] * nIn[0] + outer.positions[2] * nIn[1]);
    const w = { index: i, start: start.map(r6), end: end.map(r6), inwardNormal: nIn.map(r6), length: item(`wall ${i} length`, ref?.L, umax - umin), height: r6(ymax - ymin), thickness: thickness === null ? null : item(`wall ${i} thickness`, ref?.t, thickness) };
    rep.walls.push(w);
    // Openings: holes in the inner face, in (along-wall from start, height) coordinates.
    const uv = []; for (let k = 0; k < nv; k++) uv.push([proj[k] - umin, P[3 * k + 1]]);
    const holes = faceHoles(uv, inner.indices);
    const want = S ? S.openings.filter((o) => o.wall === i).sort((a, b) => a.offset - b.offset) : [];
    holes.forEach((h, k) => {
      const o = want[k] || null, tag = o ? `opening ${o.id}` : `wall ${i} hole ${k}`;
      const ctr = add2(start, mul2(d, (h.u0 + h.u1) / 2));
      rep.openings.push({ wall: i, id: o?.id ?? null, rectangular: h.rectangular, centre: [r6(ctr[0]), r6((h.v0 + h.v1) / 2), r6(ctr[1])],
        offset: item(`${tag} offset`, o?.offset, h.u0), width: item(`${tag} width`, o?.width, h.u1 - h.u0), height: item(`${tag} height`, o?.height, h.v1 - h.v0), sill: item(`${tag} sill`, o?.sill, h.v0) });
    });
    if (S && holes.length !== want.length) rep.items.push({ name: `wall ${i} opening count`, spec: want.length, measured: holes.length, delta: holes.length - want.length, ok: false });
  }
  if (S) rep.items.push({ name: 'wall count', spec: S.floor.length, measured: rep.walls.length, delta: rep.walls.length - S.floor.length, ok: rep.walls.length === S.floor.length });
  // Objects: footprint = top-face triangles (normal up at the highest level), centre = area-weighted centroid.
  for (const p of prims.filter((q) => q.name.startsWith('object_'))) {
    const id = p.name.slice(7), o = S?.objects.find((x) => x.id === id);
    let ymin = Infinity, ymax = -Infinity; for (let k = 1; k < p.positions.length; k += 3) { ymin = Math.min(ymin, p.positions[k]); ymax = Math.max(ymax, p.positions[k]); }
    let fa = 0, cx = 0, cz = 0;
    for (let k = 0; k < p.indices.length; k += 3) {
      const t = [p.indices[k], p.indices[k + 1], p.indices[k + 2]];
      if (!t.every((v) => Math.abs(p.positions[3 * v + 1] - ymax) < 1e-6 && p.normals[3 * v + 1] > 0.99)) continue;
      const a = triArea3(p.positions, ...t); fa += a;
      cx += (a * t.reduce((s, v) => s + p.positions[3 * v], 0)) / 3; cz += (a * t.reduce((s, v) => s + p.positions[3 * v + 2], 0)) / 3;
    }
    const expArea = o ? Math.abs(signedArea(objectFootprint(o))) : null;
    const expC = o ? polygonCentroid(objectFootprint(o)) : null;
    rep.objects.push({ id, footprintArea: item(`object ${id} footprint area (m²)`, expArea, fa), centreX: item(`object ${id} centre x`, expC?.[0], cx / fa), centreZ: item(`object ${id} centre z`, expC?.[1], cz / fa),
      bottom: item(`object ${id} bottom`, o?.position[1], ymin), height: item(`object ${id} height`, o ? objectHeight(o) : null, ymax - ymin) });
  }
  rep.compared = rep.items.filter((x) => x.ok !== null).length;
  rep.withinTolerance = rep.items.filter((x) => x.ok === true).length;
  rep.pass = S ? rep.items.every((x) => x.ok !== false) : null;
  rep.maxAbsDelta = r6(Math.max(0, ...rep.items.filter((x) => x.delta !== null).map((x) => Math.abs(x.delta))));
  return rep;
}
function polygonCentroid(poly) {
  let a = 0, cx = 0, cz = 0;
  for (let i = 0; i < poly.length; i++) { const p = poly[i], q = poly[(i + 1) % poly.length], c = p[0] * q[1] - q[0] * p[1]; a += c; cx += (p[0] + q[0]) * c; cz += (p[1] + q[1]) * c; }
  return [cx / (3 * a), cz / (3 * a)];
}

function measureMarkdown(rep, name) {
  const lines = [`# Measured from geometry: ${name}`, '', `Compared ${rep.compared} values; ${rep.withinTolerance} within ${rep.tolerance} m (m² for areas). Largest difference ${rep.maxAbsDelta}.`, '',
    '| Item | Spec | Measured | Difference | Within tolerance |', '| --- | --- | --- | --- | --- |'];
  for (const x of rep.items) lines.push(`| ${x.name} | ${x.spec ?? ''} | ${x.measured} | ${x.delta ?? ''} | ${x.ok === null ? '' : x.ok ? 'yes' : 'NO'} |`);
  return lines.join('\n') + '\n';
}

// ---------------------------------------------------------------- viewer page
/** Labels for the plan view, from the measured geometry. */
function planLabels(rep, walls) {
  const labels = [];
  for (const w of rep.walls) {
    const t = walls[w.index]?.t ?? 0.12, mid = mul2(add2(w.start, w.end), 0.5), out = mul2(w.inwardNormal, -(t + 0.28));
    labels.push({ text: `${fmt(w.length, 2)} m`, x: mid[0] + out[0], z: mid[1] + out[1], kind: 'wall' });
  }
  for (const o of rep.openings) {
    const w = rep.walls[o.wall], inn = mul2(w.inwardNormal, 0.3);
    labels.push({ text: `${o.id ?? 'opening'} ${fmt(o.width, 2)}`, x: o.centre[0] + inn[0], z: o.centre[2] + inn[1], kind: 'opening' });
  }
  return labels;
}

/** Plan symbols for openings, from the measured geometry: a span across the wall, and a swing arc for doors. */
function planMarks(rep, walls) {
  return rep.openings.map((o) => {
    const w = rep.walls[o.wall], t = walls[o.wall]?.t ?? 0.12, d = (() => { const v = sub2(w.end, w.start); return mul2(v, 1 / len2(v)); })();
    const mid = add2([o.centre[0], o.centre[2]], mul2(w.inwardNormal, -t / 2)), hinge = add2(w.start, mul2(d, o.offset));
    const type = (o.id && rep.openingTypes?.[o.id]) || (o.sill < 1e-6 ? 'door' : 'window');
    return { type, x: r6(mid[0]), z: r6(mid[1]), along: d.map(r6), inward: w.inwardNormal, width: o.width, depth: r6(t), hinge: hinge.map(r6) };
  });
}

export function viewerHTML(glb, data) {
  const safe = JSON.stringify(data).replace(/</g, '\\u003c');
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" href="data:,">
<title>${String(data.name).replace(/[<&]/g, '')} · roomkit</title>
<script type="importmap">{ "imports": { "three": "${THREE_URL}", "three/addons/": "${THREE_ADDONS}" } }</script>
<style>
html,body{margin:0;height:100%;overflow:hidden;background:#eceee9;font:13px/1.4 system-ui,sans-serif;color:#1c2321}
canvas{display:block}
#ui{position:absolute;left:12px;top:12px;display:flex;gap:6px;align-items:center;flex-wrap:wrap;background:rgba(255,255,255,.88);padding:6px 8px;border-radius:6px}
#ui button,#ui select{font:inherit;padding:4px 10px;border:1px solid #b9c0bc;border-radius:4px;background:#fff;cursor:pointer}
#ui button[aria-pressed=true]{background:#1c2321;color:#fff;border-color:#1c2321}
#info{position:absolute;left:12px;bottom:10px;background:rgba(255,255,255,.88);padding:4px 8px;border-radius:4px}
.lbl{position:absolute;transform:translate(-50%,-50%);font:12px system-ui,sans-serif;background:#fff;border:1px solid #9aa39e;border-radius:3px;padding:1px 4px;white-space:nowrap;pointer-events:none}
.lbl.opening{color:#2b5a8a;border-color:#8fb0cf}
body.shot #ui,body.shot #info,body.shot .lbl{display:none}
</style>
</head>
<body>
<canvas id="c"></canvas>
<div id="ui"><button data-mode="dollhouse">Dollhouse</button><button data-mode="plan">Plan</button><button data-mode="walk">Walk</button><select id="cams" aria-label="Named camera"><option value="">Named camera…</option></select></div>
<div id="info"></div><div id="labels"></div>
<script type="application/json" id="room-data">${safe}</script>
<script type="text/plain" id="room-glb">${glb.toString('base64')}</script>
<script type="module">
${VIEWER_SCRIPT}
</script>
</body>
</html>
`;
}

const VIEWER_SCRIPT = String.raw`import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

const data = JSON.parse(document.getElementById('room-data').textContent);
const params = new URLSearchParams(location.search);
const shotName = params.get('camera');
const idPass = params.get('ids') === '1';
window.__room = { name: data.name };
main().catch((e) => { window.__error = String((e && e.stack) || e); document.getElementById('info').textContent = 'Error: ' + e; });

async function main() {
  if (idPass) THREE.ColorManagement.enabled = false;
  const canvas = document.getElementById('c');
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: !idPass, preserveDrawingBuffer: true });
  renderer.setPixelRatio(1);
  if (idPass) { renderer.outputColorSpace = THREE.LinearSRGBColorSpace; renderer.toneMapping = THREE.NoToneMapping; }
  const bin = Uint8Array.from(atob(document.getElementById('room-glb').textContent.trim()), (c) => c.charCodeAt(0));
  const gltf = await new GLTFLoader().parseAsync(bin.buffer, '');
  const room = gltf.scene, scene = new THREE.Scene();
  scene.add(room);
  let meshes = 0, triangles = 0; const names = [];
  room.traverse((o) => { if (o.isMesh) { meshes++; triangles += (o.geometry.index ? o.geometry.index.count : o.geometry.attributes.position.count) / 3; names.push(o.name); } });
  const box = new THREE.Box3(); room.traverse((o) => { if (o.isMesh) box.expandByObject(o); });
  const centre = box.getCenter(new THREE.Vector3()), size = box.getSize(new THREE.Vector3());
  Object.assign(window.__room, { meshes, triangles, names, gltfCameras: gltf.cameras.length, bounds: [box.min.toArray(), box.max.toArray()] });
  scene.add(new THREE.HemisphereLight(0xffffff, 0xa9a090, 1.7));
  const sun = new THREE.DirectionalLight(0xffffff, 1.9); sun.position.set(4, 10, 6); sun.target.position.set(0, 0, 0); scene.add(sun, sun.target);
  const ceiling = room.getObjectByName('ceiling');
  const walls = []; room.traverse((o) => { if (o.userData && o.userData.roomkit && o.userData.roomkit.kind === 'wall') walls.push(o); });

  if (shotName) { // exactly one named camera pose, for matched-camera comparison
    document.body.classList.add('shot');
    const c = data.cameras[shotName];
    if (!c) throw new Error('No camera named ' + shotName);
    const [w, h] = c.size;
    renderer.setSize(w, h, false); canvas.style.width = w + 'px'; canvas.style.height = h + 'px';
    const cam = new THREE.PerspectiveCamera(c.fov, w / h, 0.02, 200);
    cam.position.fromArray(c.position); cam.up.set(0, 1, 0); cam.lookAt(new THREE.Vector3().fromArray(c.target));
    if (idPass) {
      const ids = [];
      room.traverse((o) => { if (!o.isMesh) return; const k = ids.length + 1; const rgb = [k & 7, (k >> 3) & 7, (k >> 6) & 7].map((v) => v * 32 + 16); ids.push({ id: k, name: o.name, rgb }); o.material = new THREE.MeshBasicMaterial({ color: new THREE.Color(rgb[0] / 255, rgb[1] / 255, rgb[2] / 255), side: THREE.DoubleSide }); });
      scene.background = new THREE.Color(0, 0, 0);
      window.__room.ids = ids;
    } else scene.background = new THREE.Color(0xd5e3ee);
    renderer.render(scene, cam);
    window.__png = () => canvas.toDataURL('image/png').split(',')[1];
    window.__ready = true;
    return;
  }

  scene.background = new THREE.Color(0xeceee9);
  const persp = new THREE.PerspectiveCamera(45, 1, 0.02, 500);
  const ortho = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 500);
  const walkCam = new THREE.PerspectiveCamera(70, 1, 0.02, 500);
  const poseCam = new THREE.PerspectiveCamera(60, 1, 0.02, 500);
  const span = Math.max(size.x, size.z);
  persp.position.set(centre.x + span * 0.9, span * 1.1, centre.z + span * 1.1);
  const controls = new OrbitControls(persp, canvas); controls.target.copy(centre).setY(0.8); controls.update();
  let mode = params.get('mode') || 'dollhouse', camera = persp;
  const labelsEl = document.getElementById('labels');
  const labelEls = data.labels.map((l) => { const d = document.createElement('div'); d.className = 'lbl ' + l.kind; d.textContent = l.text; labelsEl.appendChild(d); return d; });
  // Walk: WASD or arrow keys move at eye height, drag to look; stays inside the floor outline.
  const walk = { x: data.walkStart[0], z: data.walkStart[1], yaw: data.walkStart[2], pitch: 0, keys: new Set() };
  const inside = (x, z) => { let ins = false; const P = data.floor; for (let i = 0, j = P.length - 1; i < P.length; j = i++) { const a = P[i], b = P[j]; if ((a[1] > z) !== (b[1] > z) && x < ((b[0] - a[0]) * (z - a[1])) / (b[1] - a[1]) + a[0]) ins = !ins; } return ins; };
  const clear = (x, z) => inside(x, z) && data.floor.every((a, i) => { const b = data.floor[(i + 1) % data.floor.length]; const abx = b[0] - a[0], abz = b[1] - a[1], l = abx * abx + abz * abz; const t = Math.max(0, Math.min(1, ((x - a[0]) * abx + (z - a[1]) * abz) / l)); return Math.hypot(x - a[0] - abx * t, z - a[1] - abz * t) > 0.25; });
  const marks = new THREE.Group(); scene.add(marks);
  const markY = data.stats.ceilingHeight + 0.01;
  for (const m of data.planMarks) {
    const g = new THREE.Group(); g.position.set(m.x, markY, m.z); g.rotation.y = Math.atan2(-m.along[1], m.along[0]);
    const geo = new THREE.PlaneGeometry(m.width, m.depth + 0.02); geo.rotateX(-Math.PI / 2);
    g.add(new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color: m.type === 'window' ? 0x8fc1e6 : 0xffffff })));
    marks.add(g);
    if (m.type === 'door') {
      const pts = [];
      for (let k = 0; k <= 24; k++) { const a = (k / 24) * Math.PI / 2, c = Math.cos(a) * m.width, s = Math.sin(a) * m.width; pts.push(new THREE.Vector3(m.hinge[0] + c * m.along[0] + s * m.inward[0], markY, m.hinge[1] + c * m.along[1] + s * m.inward[1])); }
      pts.push(new THREE.Vector3(m.hinge[0], markY, m.hinge[1]));
      marks.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({ color: 0x1c2321 })));
    }
  }
  addEventListener('keydown', (e) => walk.keys.add(e.key.toLowerCase())); addEventListener('keyup', (e) => walk.keys.delete(e.key.toLowerCase()));
  let drag = null;
  canvas.addEventListener('pointerdown', (e) => { if (mode === 'walk') drag = [e.clientX, e.clientY]; });
  addEventListener('pointerup', () => (drag = null));
  addEventListener('pointermove', (e) => { if (!drag) return; walk.yaw -= (e.clientX - drag[0]) * 0.005; walk.pitch = Math.max(-1.2, Math.min(1.2, walk.pitch - (e.clientY - drag[1]) * 0.005)); drag = [e.clientX, e.clientY]; });
  const camSel = document.getElementById('cams');
  for (const name of Object.keys(data.cameras)) { const o = document.createElement('option'); o.value = o.textContent = name; camSel.appendChild(o); }
  camSel.addEventListener('change', () => { if (camSel.value) setMode('pose:' + camSel.value); });
  document.querySelectorAll('#ui button').forEach((b) => b.addEventListener('click', () => setMode(b.dataset.mode)));
  document.getElementById('info').textContent = data.name + ' · floor ' + data.stats.area.toFixed(2) + ' m² · perimeter ' + data.stats.perimeter.toFixed(2) + ' m · ceiling ' + data.stats.ceilingHeight.toFixed(2) + ' m (measured from the geometry)';
  function setMode(m) {
    mode = m; controls.enabled = m === 'dollhouse';
    document.querySelectorAll('#ui button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.mode === m)));
    if (!m.startsWith('pose:')) camSel.value = '';
    camera = m === 'plan' ? ortho : m === 'walk' ? walkCam : m.startsWith('pose:') ? poseCam : persp;
    if (m.startsWith('pose:')) { const c = data.cameras[m.slice(5)]; poseCam.fov = c.fov; poseCam.position.fromArray(c.position); poseCam.lookAt(new THREE.Vector3().fromArray(c.target)); }
    resize();
  }
  function resize() {
    const w = innerWidth, h = innerHeight; renderer.setSize(w, h, false); canvas.style.width = w + 'px'; canvas.style.height = h + 'px';
    for (const c of [persp, walkCam, poseCam]) { c.aspect = w / h; c.updateProjectionMatrix(); }
    if (mode.startsWith('pose:')) { const c = data.cameras[mode.slice(5)]; poseCam.aspect = c.size[0] / c.size[1]; poseCam.updateProjectionMatrix(); }
    const half = Math.max(size.x / 2 * h / w, size.z / 2) * 1.25 + 0.6;
    Object.assign(ortho, { left: -half * w / h, right: half * w / h, top: half, bottom: -half }); ortho.updateProjectionMatrix();
    ortho.position.set(centre.x, 60, centre.z); ortho.up.set(0, 0, -1); ortho.lookAt(centre.x, 0, centre.z);
  }
  addEventListener('resize', resize);
  setMode(mode);
  let last = performance.now(), frames = 0;
  renderer.setAnimationLoop((now) => {
    const dt = Math.min(0.05, (now - last) / 1000); last = now;
    if (mode === 'walk') {
      const f = (walk.keys.has('w') || walk.keys.has('arrowup') ? 1 : 0) - (walk.keys.has('s') || walk.keys.has('arrowdown') ? 1 : 0);
      const s = (walk.keys.has('d') || walk.keys.has('arrowright') ? 1 : 0) - (walk.keys.has('a') || walk.keys.has('arrowleft') ? 1 : 0);
      const nx = walk.x + (-Math.sin(walk.yaw) * f + Math.cos(walk.yaw) * s) * 1.4 * dt, nz = walk.z + (-Math.cos(walk.yaw) * f - Math.sin(walk.yaw) * s) * 1.4 * dt;
      if (clear(nx, nz)) { walk.x = nx; walk.z = nz; }
      walkCam.position.set(walk.x, 1.6, walk.z); walkCam.rotation.set(walk.pitch, walk.yaw, 0, 'YXZ');
    }
    if (mode === 'dollhouse') controls.update();
    const cutaway = mode === 'dollhouse' || mode === 'plan';
    ceiling.visible = !cutaway; marks.visible = mode === 'plan';
    for (const w of walls) {
      const r = w.userData.roomkit, toCam = camera.position.clone().sub(new THREE.Vector3().fromArray(r.centre));
      w.visible = mode !== 'dollhouse' || toCam.x * r.normal[0] + toCam.z * r.normal[2] > 0; // hide walls between the orbit camera and the room
    }
    renderer.render(scene, camera);
    const showLabels = mode === 'plan';
    data.labels.forEach((l, i) => {
      const el = labelEls[i]; el.style.display = showLabels ? '' : 'none'; if (!showLabels) return;
      const v = new THREE.Vector3(l.x, 2.7, l.z).project(camera);
      el.style.left = ((v.x + 1) / 2 * innerWidth) + 'px'; el.style.top = ((1 - v.y) / 2 * innerHeight) + 'px';
    });
    if (++frames === 2) {
      window.__room.mode = mode;
      window.__room.labels = showLabels ? labelEls.map((el) => { const b = el.getBoundingClientRect(); return { text: el.textContent, x: b.x + b.width / 2, y: b.y + b.height / 2 }; }) : [];
      window.__png = () => canvas.toDataURL('image/png').split(',')[1];
      window.__ready = true;
    }
  });
}
`;

// ---------------------------------------------------------------- PNG codec (node:zlib only)
const CRC = (() => { const t = new Uint32Array(256); for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
function crc32(buf) { let c = 0xffffffff; for (const b of buf) c = CRC[(c ^ b) & 255] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; }

/** Decode an 8-bit, non-interlaced PNG (grey, grey+alpha, RGB, RGBA or palette) to RGBA. */
export function decodePNG(buf) {
  if (buf.readUInt32BE(0) !== 0x89504e47) throw new Error('Not a PNG.');
  let off = 8, w = 0, h = 0, depth = 0, ctype = 0, interlace = 0, palette = null, trns = null; const idat = [];
  while (off < buf.length) {
    const len = buf.readUInt32BE(off), type = buf.toString('ascii', off + 4, off + 8), data = buf.subarray(off + 8, off + 8 + len);
    if (type === 'IHDR') { w = data.readUInt32BE(0); h = data.readUInt32BE(4); depth = data[8]; ctype = data[9]; interlace = data[12]; }
    else if (type === 'PLTE') palette = data; else if (type === 'tRNS') trns = data; else if (type === 'IDAT') idat.push(data); else if (type === 'IEND') break;
    off += 12 + len;
  }
  if (depth !== 8 || interlace) throw new Error(`Unsupported PNG (bit depth ${depth}, interlace ${interlace}); 8-bit non-interlaced only.`);
  const ch = { 0: 1, 2: 3, 3: 1, 4: 2, 6: 4 }[ctype];
  if (!ch) throw new Error(`Unsupported PNG color type ${ctype}.`);
  const raw = inflateSync(Buffer.concat(idat)), stride = w * ch, px = new Uint8Array(h * stride);
  for (let y = 0; y < h; y++) {
    const f = raw[y * (stride + 1)], src = y * (stride + 1) + 1, row = y * stride, prev = row - stride;
    for (let x = 0; x < stride; x++) {
      const a = x >= ch ? px[row + x - ch] : 0, b = y ? px[prev + x] : 0, c = x >= ch && y ? px[prev + x - ch] : 0, v = raw[src + x];
      let p;
      if (f === 0) p = v; else if (f === 1) p = v + a; else if (f === 2) p = v + b; else if (f === 3) p = v + ((a + b) >> 1);
      else { const pa = Math.abs(b - c), pb = Math.abs(a - c), pc = Math.abs(a + b - 2 * c); p = v + (pa <= pb && pa <= pc ? a : pb <= pc ? b : c); }
      px[row + x] = p & 255;
    }
  }
  const out = new Uint8Array(w * h * 4);
  for (let i = 0; i < w * h; i++) {
    const s = i * ch;
    if (ctype === 6) out.set(px.subarray(s, s + 4), i * 4);
    else if (ctype === 2) { out[i * 4] = px[s]; out[i * 4 + 1] = px[s + 1]; out[i * 4 + 2] = px[s + 2]; out[i * 4 + 3] = 255; }
    else if (ctype === 0 || ctype === 4) { out[i * 4] = out[i * 4 + 1] = out[i * 4 + 2] = px[s]; out[i * 4 + 3] = ctype === 4 ? px[s + 1] : 255; }
    else { const k = px[s]; out[i * 4] = palette[3 * k]; out[i * 4 + 1] = palette[3 * k + 1]; out[i * 4 + 2] = palette[3 * k + 2]; out[i * 4 + 3] = trns && k < trns.length ? trns[k] : 255; }
  }
  return { width: w, height: h, data: out };
}

/** Encode RGBA to PNG with a per-row filter choice. */
export function encodePNG({ width: w, height: h, data }) {
  const stride = w * 4, raw = Buffer.alloc(h * (stride + 1)), cand = [0, 1, 2, 3, 4].map(() => Buffer.alloc(stride));
  for (let y = 0; y < h; y++) {
    const row = y * stride; let best = 0, bestSum = Infinity;
    for (let f = 0; f < 5; f++) {
      let sum = 0;
      for (let x = 0; x < stride; x++) {
        const v = data[row + x], a = x >= 4 ? data[row + x - 4] : 0, b = y ? data[row - stride + x] : 0, c = x >= 4 && y ? data[row - stride + x - 4] : 0;
        let p = 0; if (f === 1) p = a; else if (f === 2) p = b; else if (f === 3) p = (a + b) >> 1; else if (f === 4) { const pa = Math.abs(b - c), pb = Math.abs(a - c), pc = Math.abs(a + b - 2 * c); p = pa <= pb && pa <= pc ? a : pb <= pc ? b : c; }
        const o = (v - p) & 255; cand[f][x] = o; sum += o < 128 ? o : 256 - o;
      }
      if (sum < bestSum) { bestSum = sum; best = f; }
    }
    raw[y * (stride + 1)] = best; cand[best].copy(raw, y * (stride + 1) + 1);
  }
  const chunk = (type, d) => { const b = Buffer.alloc(12 + d.length); b.writeUInt32BE(d.length, 0); b.write(type, 4, 'ascii'); d.copy(b, 8); b.writeUInt32BE(crc32(b.subarray(4, 8 + d.length)), 8 + d.length); return b; };
  const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(w, 0); ihdr.writeUInt32BE(h, 4); ihdr[8] = 8; ihdr[9] = 6;
  return Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), chunk('IHDR', ihdr), chunk('IDAT', deflateSync(raw, { level: 9 })), chunk('IEND', Buffer.alloc(0))]);
}

// ---------------------------------------------------------------- image comparison
function toGray({ width: w, height: h, data }) { const g = new Float32Array(w * h); for (let i = 0; i < w * h; i++) g[i] = 0.2126 * data[4 * i] + 0.7152 * data[4 * i + 1] + 0.0722 * data[4 * i + 2]; return g; }

function resizeBilinear(img, W, H) {
  const out = new Uint8Array(W * H * 4), sx = img.width / W, sy = img.height / H;
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const fx = Math.max(0, (x + 0.5) * sx - 0.5), fy = Math.max(0, (y + 0.5) * sy - 0.5), x0 = Math.min(img.width - 1, Math.floor(fx)), y0 = Math.min(img.height - 1, Math.floor(fy));
    const x1 = Math.min(img.width - 1, x0 + 1), y1 = Math.min(img.height - 1, y0 + 1), ax = fx - x0, ay = fy - y0;
    for (let c = 0; c < 4; c++) {
      const v = (1 - ay) * ((1 - ax) * img.data[(y0 * img.width + x0) * 4 + c] + ax * img.data[(y0 * img.width + x1) * 4 + c]) + ay * ((1 - ax) * img.data[(y1 * img.width + x0) * 4 + c] + ax * img.data[(y1 * img.width + x1) * 4 + c]);
      out[(y * W + x) * 4 + c] = Math.round(v);
    }
  }
  return { width: W, height: H, data: out };
}

/** Sobel edges on a lightly blurred grey image, thinned by non-maximum suppression. Threshold adapts per image. */
export function sobelEdges(g, w, h, { minThreshold = 30, relative = 0.2 } = {}) {
  const b = new Float32Array(w * h), at = (x, y) => g[Math.min(h - 1, Math.max(0, y)) * w + Math.min(w - 1, Math.max(0, x))];
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    let s = 0; for (let j = -1; j <= 1; j++) for (let i = -1; i <= 1; i++) s += at(x + i, y + j) * (2 - Math.abs(i)) * (2 - Math.abs(j));
    b[y * w + x] = s / 16;
  }
  const B = (x, y) => b[Math.min(h - 1, Math.max(0, y)) * w + Math.min(w - 1, Math.max(0, x))];
  const mag = new Float32Array(w * h), gx = new Float32Array(w * h), gy = new Float32Array(w * h);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const X = B(x + 1, y - 1) + 2 * B(x + 1, y) + B(x + 1, y + 1) - B(x - 1, y - 1) - 2 * B(x - 1, y) - B(x - 1, y + 1);
    const Y = B(x - 1, y + 1) + 2 * B(x, y + 1) + B(x + 1, y + 1) - B(x - 1, y - 1) - 2 * B(x, y - 1) - B(x + 1, y - 1);
    const k = y * w + x; gx[k] = X; gy[k] = Y; mag[k] = Math.hypot(X, Y);
  }
  const sorted = Float32Array.from(mag).sort(), p995 = sorted[Math.floor(0.995 * (sorted.length - 1))];
  const t = Math.max(minThreshold, relative * p995);
  const edges = new Uint8Array(w * h);
  for (let y = 1; y < h - 1; y++) for (let x = 1; x < w - 1; x++) {
    const k = y * w + x, m = mag[k]; if (m < t) continue;
    const ang = Math.atan2(gy[k], gx[k]), dx = Math.round(Math.cos(ang)), dy = Math.round(Math.sin(ang));
    if (m >= mag[k + dy * w + dx] && m >= mag[k - dy * w - dx]) edges[k] = 1;
  }
  return { edges, threshold: t };
}

/** Exact Euclidean distance transform (Felzenszwalb and Huttenlocher): distance to the nearest set pixel. */
export function distanceTransform(mask, w, h) {
  const INF = 1e12, n = Math.max(w, h), f = new Float64Array(n), d = new Float64Array(n), v = new Int32Array(n), z = new Float64Array(n + 1), g = new Float64Array(w * h);
  const pass = (len) => {
    let k = 0; v[0] = 0; z[0] = -Infinity; z[1] = Infinity;
    for (let q = 1; q < len; q++) {
      let s = ((f[q] + q * q) - (f[v[k]] + v[k] * v[k])) / (2 * q - 2 * v[k]);
      while (s <= z[k]) { k--; s = ((f[q] + q * q) - (f[v[k]] + v[k] * v[k])) / (2 * q - 2 * v[k]); }
      k++; v[k] = q; z[k] = s; z[k + 1] = Infinity;
    }
    k = 0; for (let q = 0; q < len; q++) { while (z[k + 1] < q) k++; d[q] = (q - v[k]) ** 2 + f[v[k]]; }
  };
  for (let x = 0; x < w; x++) { for (let y = 0; y < h; y++) f[y] = mask[y * w + x] ? 0 : INF; pass(h); for (let y = 0; y < h; y++) g[y * w + x] = d[y]; }
  const out = new Float32Array(w * h);
  for (let y = 0; y < h; y++) { for (let x = 0; x < w; x++) f[x] = g[y * w + x]; pass(w); for (let x = 0; x < w; x++) out[y * w + x] = Math.sqrt(d[x]); }
  return out;
}

/** SSIM map with a (2r+1)² box window, on grey values 0..255. */
export function ssimMap(a, b, w, h, r = 3) {
  const W = w + 1, I = [0, 1, 2, 3, 4].map(() => new Float64Array(W * (h + 1)));
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const k = y * w + x, p = a[k], q = b[k], vals = [p, q, p * p, q * q, p * q], o = (y + 1) * W + x + 1;
    for (let c = 0; c < 5; c++) I[c][o] = vals[c] + I[c][o - 1] + I[c][o - W] - I[c][o - W - 1];
  }
  const C1 = (0.01 * 255) ** 2, C2 = (0.03 * 255) ** 2, out = new Float32Array(w * h);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const x0 = Math.max(0, x - r), x1 = Math.min(w, x + r + 1), y0 = Math.max(0, y - r), y1 = Math.min(h, y + r + 1), n = (x1 - x0) * (y1 - y0);
    const s = I.map((T) => (T[y1 * W + x1] - T[y0 * W + x1] - T[y1 * W + x0] + T[y0 * W + x0]) / n);
    const mx = s[0], my = s[1], vx = s[2] - mx * mx, vy = s[3] - my * my, cxy = s[4] - mx * my;
    out[y * w + x] = ((2 * mx * my + C1) * (2 * cxy + C2)) / ((mx * mx + my * my + C1) * (vx + vy + C2));
  }
  return out;
}

/** Element label for an ID-pass mesh name. */
export function elementOf(name) {
  if (!name) return 'outside';
  let m;
  if ((m = name.match(/^wall_(\d+)_/))) return `wall ${m[1]}`;
  if ((m = name.match(/^opening_(.+)$/))) return `opening ${m[1]}`;
  if ((m = name.match(/^object_(.+)$/))) return `object ${m[1]}`;
  return name;
}

/** Decode an ID-pass image into per-pixel element labels. */
export function decodeIds(img, ids) {
  const byCode = new Map(ids.map((e) => [e.rgb.map((v) => (v - 16) / 32).reduce((s, v, i) => s + v * 8 ** i, 0), elementOf(e.name)]));
  const labels = new Array(img.width * img.height);
  for (let i = 0; i < labels.length; i++) {
    const code = [0, 1, 2].map((c) => Math.round((img.data[4 * i + c] - 16) / 32)).reduce((s, v, k) => s + Math.max(0, v) * 8 ** k, 0);
    labels[i] = img.data[4 * i] < 8 && img.data[4 * i + 1] < 8 && img.data[4 * i + 2] < 8 ? 'outside' : byCode.get(code) || 'unknown';
  }
  return labels;
}

const RAMP = [[0, [20, 10, 40]], [0.35, [120, 20, 140]], [0.7, [235, 80, 40]], [1, [255, 235, 90]]];
function ramp(s) { s = Math.max(0, Math.min(1, s)); for (let k = 1; k < RAMP.length; k++) if (s <= RAMP[k][0]) { const [a, ca] = RAMP[k - 1], [b, cb] = RAMP[k], t = (s - a) / (b - a); return ca.map((v, i) => v + (cb[i] - v) * t); } return RAMP[RAMP.length - 1][1]; }

/**
 * Compare a model render with a reference image of the same camera.
 * Scores: edge chamfer distance (px, symmetric, truncated at tau), edge precision, recall and F1 within 2 px, mean SSIM,
 * and agreement = (F1 + SSIM) / 2. Per-region discrepancy on a grid of cell-sized squares:
 *   cell = 0.5 * min(1, sum of edge mismatch / cell width) + 0.5 * min(1, 2 * mean((1 - SSIM) / 2)).
 * Edge mismatch per edge pixel = min(distance to the other image's nearest edge, tau) / tau.
 * Hot cells (at least half the hottest, and above 0.05) join into regions; labels name the model elements under them.
 */
export function compareImages(model, ref, { tau = 20, cell = 40, labels = null } = {}) {
  const resized = model.width !== ref.width || model.height !== ref.height;
  if (resized) ref = resizeBilinear(ref, model.width, model.height);
  const w = model.width, h = model.height, gM = toGray(model), gR = toGray(ref);
  const eM = sobelEdges(gM, w, h), eR = sobelEdges(gR, w, h);
  const dM = distanceTransform(eM.edges, w, h), dR = distanceTransform(eR.edges, w, h);
  let nM = 0, nR = 0, sM = 0, sR = 0, hitM = 0, hitR = 0;
  const E = new Float32Array(w * h);
  for (let k = 0; k < w * h; k++) {
    if (eM.edges[k]) { const c = Math.min(dR[k], tau); nM++; sM += c; if (dR[k] <= 2) hitM++; E[k] = Math.max(E[k], c / tau); }
    if (eR.edges[k]) { const c = Math.min(dM[k], tau); nR++; sR += c; if (dM[k] <= 2) hitR++; E[k] = Math.max(E[k], c / tau); }
  }
  const chamfer = nM && nR ? 0.5 * (sM / nM + sR / nR) : tau;
  const precision = nM ? hitM / nM : 0, recall = nR ? hitR / nR : 0, f1 = precision + recall ? (2 * precision * recall) / (precision + recall) : 0;
  const S = ssimMap(gM, gR, w, h);
  let ssum = 0; for (const v of S) ssum += v;
  const ssim = ssum / (w * h);
  const cols = Math.ceil(w / cell), rows = Math.ceil(h / cell), cells = [];
  for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
    const x0 = c * cell, y0 = r * cell, x1 = Math.min(w, x0 + cell), y1 = Math.min(h, y0 + cell);
    let es = 0, ss = 0, n = 0;
    for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) { const k = y * w + x; es += E[k]; ss += Math.max(0, Math.min(1, (1 - S[k]) / 2)); n++; }
    const edge = Math.min(1, es / (x1 - x0)), struct = Math.min(1, (2 * ss) / n);
    cells.push({ row: r, col: c, box: [x0, y0, x1, y1], edge: r3(edge), structure: r3(struct), score: 0.5 * edge + 0.5 * struct });
  }
  const maxScore = Math.max(...cells.map((q) => q.score));
  const hotLevel = Math.max(0.05, 0.5 * maxScore), hot = new Set(cells.filter((q) => q.score >= hotLevel).map((q) => q.row * cols + q.col)), seen = new Set(), regions = [];
  for (const start of hot) {
    if (seen.has(start)) continue;
    const stack = [start], members = []; seen.add(start);
    while (stack.length) {
      const k = stack.pop(); members.push(cells[k]); const r = Math.floor(k / cols), c = k % cols;
      for (let dr = -1; dr <= 1; dr++) for (let dc = -1; dc <= 1; dc++) { const rr = r + dr, cc = c + dc, kk = rr * cols + cc; if (rr >= 0 && rr < rows && cc >= 0 && cc < cols && hot.has(kk) && !seen.has(kk)) { seen.add(kk); stack.push(kk); } }
    }
    const box = [Math.min(...members.map((m) => m.box[0])), Math.min(...members.map((m) => m.box[1])), Math.max(...members.map((m) => m.box[2])), Math.max(...members.map((m) => m.box[3]))];
    regions.push({ box, cells: members.map((m) => [m.row, m.col]), heat: r3(members.reduce((s, m) => s + m.score, 0)), peak: r3(Math.max(...members.map((m) => m.score))) });
  }
  regions.sort((a, b) => b.heat - a.heat || b.peak - a.peak);
  const elements = [];
  if (labels) {
    for (const rg of regions) {
      const count = new Map(); let n = 0;
      for (const [r, c] of rg.cells) { const [x0, y0, x1, y1] = cells[r * cols + c].box; for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) { const l = labels[y * w + x]; count.set(l, (count.get(l) || 0) + 1); n++; } }
      rg.elements = [...count].sort((a, b) => b[1] - a[1]).slice(0, 4).map(([name, k]) => ({ name, share: r3(k / n) }));
    }
    const per = new Map();
    for (let k = 0; k < w * h; k++) { const l = labels[k]; const e = per.get(l) || per.set(l, { px: 0, edge: 0, struct: 0 }).get(l); e.px++; e.edge += E[k]; e.struct += Math.max(0, Math.min(1, (1 - S[k]) / 2)); }
    for (const [name, e] of per) if (e.px >= 150) elements.push({ name, pixels: e.px, edgeMismatchPerPx: r3(e.edge / e.px), structure: r3(e.struct / e.px), score: r3((e.edge + e.struct) / e.px) });
    elements.sort((a, b) => b.score - a.score);
  }
  for (const q of cells) q.score = r3(q.score);
  // Heatmap image: left, edges (reference cyan, model magenta, both white); right, region heat with the top regions outlined.
  const heatScale = Math.max(0.15, maxScore); // heat colours run from 0 to the hottest cell (or 0.15 when everything is quiet)
  const out = new Uint8Array(2 * w * h * 4), put = (x, y, rgb) => { const k = (y * 2 * w + x) * 4; out[k] = rgb[0]; out[k + 1] = rgb[1]; out[k + 2] = rgb[2]; out[k + 3] = 255; };
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const k = y * w + x, base = gM[k] * 0.3;
    const em = eM.edges[k], er = eR.edges[k];
    put(x, y, em && er ? [255, 255, 255] : em ? (dR[k] <= 1 ? [255, 255, 255] : [255, 60, 200]) : er ? (dM[k] <= 1 ? [255, 255, 255] : [40, 210, 255]) : [base, base, base]);
    const q = cells[Math.floor(y / cell) * cols + Math.floor(x / cell)], s = q.score / heatScale, col = ramp(s), a = 0.15 + 0.7 * Math.min(1, s);
    put(w + x, y, col.map((v) => v * a + (40 + gM[k] * 0.7) * (1 - a)));
  }
  regions.slice(0, 3).forEach((rg, i) => {
    const c = [[255, 255, 255], [255, 220, 0], [120, 230, 255]][i], [x0, y0, x1, y1] = rg.box;
    for (let t = 0; t < 2; t++) { for (let x = x0; x < x1; x++) { put(w + x, Math.min(h - 1, y0 + t), c); put(w + x, Math.max(0, y1 - 1 - t), c); } for (let y = y0; y < y1; y++) { put(w + Math.min(w - 1, x0 + t), y, c); put(w + Math.max(0, x1 - 1 - t), y, c); } }
  });
  return {
    size: [w, h], referenceResized: resized,
    scores: { chamferPx: r3(chamfer), edgePrecision: r3(precision), edgeRecall: r3(recall), edgeF1: r3(f1), ssim: r3(ssim), agreement: r3((f1 + ssim) / 2), modelEdgePx: nM, referenceEdgePx: nR },
    grid: { cell, cols, rows, maxScore: r3(maxScore), hotLevel: r3(hotLevel), heatScale: r3(heatScale) }, cells, regions, elements,
    heatmap: { width: 2 * w, height: h, data: out },
  };
}

// ---------------------------------------------------------------- rendering through headless Chrome
async function cdpLib() { return import(pathToFileURL(join(HERE, '..', '..', 'fixtures', 'lib', 'cdp.mjs')).href); }

/** Render named cameras from a built viewer.html. Returns { name: { png, ids? } } and the Chrome version. */
export async function renderViews(viewerPath, names, { ids = false } = {}) {
  const { launch, evaluate, open, serve, findChrome } = await cdpLib();
  const server = await serve(dirname(resolve(viewerPath)));
  const cdp = await launch(findChrome(), { width: 800, height: 600 });
  const out = {};
  try {
    for (const name of names) {
      for (const pass of ids ? [false, true] : [false]) {
        await open(cdp, `http://127.0.0.1:${server.address().port}/${encodeURIComponent(basename(viewerPath))}?camera=${encodeURIComponent(name)}${pass ? '&ids=1' : ''}`, 'window.__ready === true || !!window.__error');
        const e = await evaluate(cdp, 'window.__error || null');
        if (e) throw new Error(`Viewer failed for camera ${name}: ${e}`);
        const png = Buffer.from(await evaluate(cdp, 'window.__png()'), 'base64');
        out[name] = out[name] || {};
        if (pass) { out[name].idsPng = png; out[name].ids = await evaluate(cdp, 'window.__room.ids'); } else out[name].png = png;
      }
    }
    out.__chrome = cdp.version;
  } finally { await cdp.close(); server.close(); }
  return out;
}

// ---------------------------------------------------------------- house-capture importer (see README)
export { importHouseCapture } from './capture.mjs';

// ---------------------------------------------------------------- build and CLI
function loadSpec(path) { return JSON.parse(readFileSync(path, 'utf8')); }

/** Build GLB, viewer and measurement report into dir. Returns paths and the report. */
export function buildToDir(spec, dir) {
  mkdirSync(dir, { recursive: true });
  const room = buildRoom(spec), glb = writeGLB(room);
  writeFileSync(join(dir, 'room.glb'), glb);
  const rep = measureGLB(readFileSync(join(dir, 'room.glb')), spec);
  writeFileSync(join(dir, 'measure.json'), JSON.stringify(rep, null, 2));
  writeFileSync(join(dir, 'measure.md'), measureMarkdown(rep, room.name));
  const S = room.spec, cams = Object.values(S.cameras);
  const cen = polygonCentroid(S.floor);
  rep.openingTypes = Object.fromEntries(S.openings.map((o) => [o.id, o.type]));
  const marks = planMarks(rep, room.walls);
  delete rep.openingTypes;
  const data = { name: room.name, cameras: S.cameras, floor: S.floor, labels: planLabels(rep, room.walls), planMarks: marks,
    stats: { area: rep.floor.area, perimeter: rep.floor.perimeter, ceilingHeight: rep.floor.ceilingHeight },
    walkStart: cams.length ? [cams[0].position[0], cams[0].position[2], Math.atan2(-(cams[0].target[0] - cams[0].position[0]), -(cams[0].target[2] - cams[0].position[2]))] : [cen[0], cen[1], 0] };
  writeFileSync(join(dir, 'viewer.html'), viewerHTML(glb, data));
  return { glb: join(dir, 'room.glb'), viewer: join(dir, 'viewer.html'), report: rep, room };
}

/** Matched-camera loop: build, render the named cameras, compare with refs/<camera>.png, write heatmaps and a report. */
export async function compareToDir(spec, refsDir, dir, { cameras = null, cell = 40, tau = 20 } = {}) {
  const built = buildToDir(spec, dir);
  const names = (cameras || Object.keys(built.room.spec.cameras)).filter((n) => existsSync(join(refsDir, `${n}.png`)));
  if (!names.length) throw new Error(`No reference images named <camera>.png in ${refsDir} for cameras ${Object.keys(built.room.spec.cameras).join(', ')}.`);
  const views = await renderViews(built.viewer, names, { ids: true });
  mkdirSync(join(dir, 'renders'), { recursive: true }); mkdirSync(join(dir, 'heatmaps'), { recursive: true });
  const report = { spec: built.room.name, chrome: views.__chrome, cell, tau, cameras: {} };
  for (const name of names) {
    writeFileSync(join(dir, 'renders', `${name}.png`), views[name].png);
    writeFileSync(join(dir, 'renders', `${name}.ids.png`), views[name].idsPng);
    writeFileSync(join(dir, 'renders', `${name}.ids.json`), JSON.stringify(views[name].ids));
    const model = decodePNG(views[name].png), ref = decodePNG(readFileSync(join(refsDir, `${name}.png`)));
    const labels = decodeIds(decodePNG(views[name].idsPng), views[name].ids);
    const c = compareImages(model, ref, { cell, tau, labels });
    writeFileSync(join(dir, 'heatmaps', `${name}.png`), encodePNG(c.heatmap));
    delete c.heatmap;
    report.cameras[name] = { ...c, heatmapPath: `heatmaps/${name}.png`, renderPath: `renders/${name}.png` };
  }
  const list = Object.values(report.cameras);
  report.summary = { cameras: list.length, meanAgreement: r3(list.reduce((s, c) => s + c.scores.agreement, 0) / list.length), worstCamera: Object.entries(report.cameras).sort((a, b) => a[1].scores.agreement - b[1].scores.agreement)[0][0] };
  writeFileSync(join(dir, 'compare.json'), JSON.stringify(report, null, 2));
  const md = [`# Matched-camera comparison: ${built.room.name}`, '', `Mean agreement ${report.summary.meanAgreement}; worst camera ${report.summary.worstCamera}.`, '',
    '| Camera | Chamfer px | Edge F1 | SSIM | Agreement | Hottest region (x0, y0, x1, y1) | Elements there | Worst elements |', '| --- | --- | --- | --- | --- | --- | --- | --- |'];
  for (const [name, c] of Object.entries(report.cameras)) {
    const rg = c.regions[0];
    md.push(`| ${name} | ${c.scores.chamferPx} | ${c.scores.edgeF1} | ${c.scores.ssim} | ${c.scores.agreement} | ${rg ? rg.box.join(', ') : 'none'} | ${rg?.elements?.map((e) => `${e.name} ${Math.round(e.share * 100)}%`).join(', ') || ''} | ${c.elements.slice(0, 3).map((e) => `${e.name} ${e.score}`).join(', ')} |`);
  }
  writeFileSync(join(dir, 'compare.md'), md.join('\n') + '\n');
  return report;
}

function args(argv) {
  const pos = [], opt = {};
  for (let i = 0; i < argv.length; i++) { if (argv[i].startsWith('--')) { const k = argv[i].slice(2); opt[k] = argv[i + 1] && !argv[i + 1].startsWith('--') ? argv[++i] : true; } else pos.push(argv[i]); }
  return { pos, opt };
}

async function cli() {
  const [cmd, ...rest] = process.argv.slice(2), { pos, opt } = args(rest);
  const out = opt.out || 'out';
  if (cmd === 'validate') {
    const v = validateSpec(loadSpec(pos[0]));
    for (const e of v.errors) console.log(`ERROR [${e.code}] ${e.path}: ${e.message}`);
    for (const e of v.warnings) console.log(`warning [${e.code}] ${e.path}: ${e.message}`);
    console.log(v.ok ? 'valid' : `${v.errors.length} error(s)`);
    process.exit(v.ok ? 0 : 1);
  } else if (cmd === 'build') {
    const r = buildToDir(loadSpec(pos[0]), out);
    for (const w of r.room.warnings) console.log(`warning [${w.code}] ${w.path}: ${w.message}`);
    console.log(`wrote ${r.glb}, ${r.viewer}; measured ${r.report.withinTolerance}/${r.report.compared} values within ${r.report.tolerance} (largest difference ${r.report.maxAbsDelta})`);
    process.exit(r.report.pass ? 0 : 1);
  } else if (cmd === 'measure') {
    let rep;
    if (pos[0].toLowerCase().endsWith('.glb')) rep = measureGLB(readFileSync(pos[0]), opt.spec ? loadSpec(opt.spec) : null);
    else rep = buildToDir(loadSpec(pos[0]), out).report;
    if (opt.out) { mkdirSync(out, { recursive: true }); writeFileSync(join(out, 'measure.json'), JSON.stringify(rep, null, 2)); }
    console.log(measureMarkdown(rep, pos[0]));
    process.exit(rep.pass === false ? 1 : 0);
  } else if (cmd === 'render') {
    const b = buildToDir(loadSpec(pos[0]), out), names = opt.cameras ? String(opt.cameras).split(',') : Object.keys(b.room.spec.cameras);
    const views = await renderViews(b.viewer, names, { ids: !!opt.ids });
    mkdirSync(join(out, 'renders'), { recursive: true });
    for (const n of names) { writeFileSync(join(out, 'renders', `${n}.png`), views[n].png); if (views[n].idsPng) { writeFileSync(join(out, 'renders', `${n}.ids.png`), views[n].idsPng); writeFileSync(join(out, 'renders', `${n}.ids.json`), JSON.stringify(views[n].ids)); } }
    console.log(`rendered ${names.join(', ')} into ${join(out, 'renders')} (${views.__chrome})`);
  } else if (cmd === 'compare') {
    if (!opt.refs) throw new Error('compare needs --refs <dir> with <camera>.png reference images.');
    const r = await compareToDir(loadSpec(pos[0]), opt.refs, out, { cameras: opt.cameras ? String(opt.cameras).split(',') : null, cell: Number(opt.cell || 40), tau: Number(opt.tau || 20) });
    for (const [n, c] of Object.entries(r.cameras)) console.log(`${n}: agreement ${c.scores.agreement} (chamfer ${c.scores.chamferPx} px, edge F1 ${c.scores.edgeF1}, SSIM ${c.scores.ssim}); hottest region ${c.regions[0] ? c.regions[0].box.join(',') + ' on ' + (c.regions[0].elements || []).map((e) => e.name).join(', ') : 'none'}`);
    console.log(`wrote ${join(out, 'compare.json')}, compare.md and heatmaps/`);
  } else if (cmd === 'import') {
    const { importHouseCapture } = await import('./capture.mjs');
    const r = importHouseCapture(pos[0]);
    const dest = opt.out && opt.out !== true ? opt.out : 'room.json';
    writeFileSync(dest, JSON.stringify(r.spec, null, 2));
    for (const n of r.notes) console.log(`note: ${n}`);
    const v = validateSpec(r.spec);
    for (const e of v.errors) console.log(`ERROR [${e.code}] ${e.path}: ${e.message}`);
    console.log(`wrote ${dest} (${v.ok ? 'valid' : 'needs fixes'})`);
  } else {
    console.log(readFileSync(fileURLToPath(import.meta.url), 'utf8').split('\n').slice(1, 11).map((l) => l.replace(/^\/\/ ?/, '')).join('\n'));
    process.exit(cmd ? 1 : 0);
  }
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) cli().catch((e) => { console.error(e.message || e); process.exit(1); });

// roomkit importer: map a house-capture/5 session export (as documented upstream in
// .agents/skills/scan-to-threejs/references/house-capture.md) into a roomkit spec.
// Written from the prose description of the format only; tested on a synthetic file, never on a real capture.
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';

const col = (m, c) => [m[4 * c], m[4 * c + 1], m[4 * c + 2]]; // column-major 4x4
const plan = (v) => [v[0], v[2]];
const sub = (a, b) => [a[0] - b[0], a[1] - b[1]];
const add = (a, b) => [a[0] + b[0], a[1] + b[1]];
const mul = (a, s) => [a[0] * s, a[1] * s];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1];
const cross = (a, b) => a[0] * b[1] - a[1] * b[0];
const len = (a) => Math.hypot(a[0], a[1]);
const unit = (a) => mul(a, 1 / (len(a) || 1));
const r4 = (v) => Math.round(v * 1e4) / 1e4;
const catOf = (e) => (e.category && typeof e.category === 'object' ? Object.keys(e.category)[0] : String(e.category || 'object'));

function readJSON(p) { return JSON.parse(readFileSync(p, 'utf8')); }

/** Load the room structure from a session folder, a room JSON file, or an already-parsed object. */
function loadStructure(input, room) {
  const notes = [];
  if (typeof input === 'object') return { structure: input, photos: null, notes };
  if (statSync(input).isFile()) return { structure: readJSON(input), photos: null, notes };
  const manifestPath = join(input, 'manifest.json');
  if (existsSync(manifestPath)) {
    const m = readJSON(manifestPath);
    if (typeof m.format === 'string' && m.format.startsWith('house-project/')) throw new Error('This is a whole-house export (house-project); point the importer at one session folder under sessions/.');
    if (typeof m.format === 'string' && !m.format.startsWith('house-capture/')) throw new Error(`manifest.json format is '${m.format}', not house-capture/N.`);
    if (m.format && m.format !== 'house-capture/5') notes.push(`manifest format is ${m.format}; the importer follows the house-capture/5 description.`);
  } else notes.push('No manifest.json found; reading room geometry without a format check.');
  const roomsDir = join(input, 'rooms');
  let file = null;
  if (existsSync(roomsDir)) {
    const rooms = readdirSync(roomsDir).filter((f) => /^room-\d+\.json$/.test(f)).sort((a, b) => parseInt(a.slice(5)) - parseInt(b.slice(5)));
    if (rooms.length) { file = join(roomsDir, rooms.find((f) => parseInt(f.slice(5)) === room) || rooms[0]); if (rooms.length > 1) notes.push(`Session has ${rooms.length} rooms; imported ${file.split(/[\\/]/).pop()} (use --room N for another).`); }
  }
  if (!file && existsSync(join(input, 'structure.json'))) file = join(input, 'structure.json');
  if (!file) throw new Error('No rooms/room-N.json or structure.json in the session folder.');
  const photosPath = join(input, 'photos', 'photos.json');
  return { structure: readJSON(file), photos: existsSync(photosPath) ? readJSON(photosPath) : null, notes, file };
}

/** Chain wall segments end to end into a closed floor outline. Returns the polygon and the wall order. */
function chainWalls(segs, notes) {
  const order = [0], flipped = new Set(), used = new Set([0]);
  let end = segs[0].b;
  while (order.length < segs.length) {
    let best = -1, bestD = Infinity, flip = false;
    segs.forEach((s, i) => { if (used.has(i)) return; const da = len(sub(s.a, end)), db = len(sub(s.b, end)); if (da < bestD) { bestD = da; best = i; flip = false; } if (db < bestD) { bestD = db; best = i; flip = true; } });
    if (bestD > 0.3) notes.push(`Gap of ${bestD.toFixed(2)} m between walls; the outline is closed by extending wall lines.`);
    used.add(best); order.push(best); if (flip) flipped.add(best);
    end = flip ? segs[best].a : segs[best].b;
  }
  const ordered = order.map((i) => (flipped.has(i) ? { ...segs[i], a: segs[i].b, b: segs[i].a } : segs[i]));
  const closeGap = len(sub(ordered[ordered.length - 1].b, ordered[0].a));
  if (closeGap > 0.3) notes.push(`The wall chain does not close (gap ${closeGap.toFixed(2)} m); check for missing walls.`);
  const n = ordered.length, poly = [];
  for (let k = 0; k < n; k++) { // corner k joins wall k-1 and wall k
    const p = ordered[(k + n - 1) % n], q = ordered[k], dp = sub(p.b, p.a), dq = sub(q.b, q.a), den = cross(dp, dq);
    if (Math.abs(den) < 1e-9 * len(dp) * len(dq)) poly.push(mul(add(p.b, q.a), 0.5));
    else { const t = cross(sub(q.a, p.a), dq) / den; poly.push(add(p.a, mul(dp, t))); }
  }
  return { poly, ordered };
}

/**
 * Import a house-capture session (folder), a room JSON (rooms/room-N.json or structure.json), or a parsed object.
 * Returns { spec, notes }. Coordinates: metres, +Y up; the floor is moved to y = 0; plan x and z are kept.
 */
export function importHouseCapture(input, { room = 0, maxImageSide = 640 } = {}) {
  const { structure: st, photos, notes } = loadStructure(input, room);
  const walls = (st.walls || []).filter((w) => Array.isArray(w.transform) && w.transform.length === 16 && Array.isArray(w.dimensions));
  if (walls.length < 3) throw new Error(`Need at least 3 walls with transform and dimensions; found ${walls.length}.`);
  const floorEl = (st.floors || []).find((f) => Array.isArray(f.transform) && f.transform.length === 16);
  const wallBottom = Math.min(...walls.map((w) => w.transform[13] - w.dimensions[1] / 2));
  const floorY = floorEl ? floorEl.transform[13] : wallBottom;
  if (!floorEl) notes.push('No floor element; floor height taken from the lowest wall bottom.');
  const segs = walls.map((w) => {
    const c = col(w.transform, 3), x = unit(plan(col(w.transform, 0))), half = w.dimensions[0] / 2;
    return { id: w.identifier, c: plan(c), a: sub(plan(c), mul(x, half)), b: add(plan(c), mul(x, half)), h: w.dimensions[1] };
  });
  const { poly, ordered } = chainWalls(segs, notes);
  const wallIndex = new Map(ordered.map((s, k) => [s.id, k]));
  const heights = segs.map((s) => s.h).sort((a, b) => a - b), ceiling = heights[Math.floor(heights.length / 2)];
  if (heights[heights.length - 1] - heights[0] > 0.05) notes.push(`Wall heights range ${heights[0].toFixed(2)} to ${heights[heights.length - 1].toFixed(2)} m; used the median ${ceiling.toFixed(2)} m as one flat ceiling. Sloped or stepped ceilings need photos or the mesh.`);
  notes.push('RoomPlan walls have no thickness; the walls are given the spec default of 0.12 m outward from the scanned wall planes.');
  // Openings.
  const openings = [];
  const groups = [['doors', 'door'], ['windows', 'window'], ['openings', 'opening']];
  for (const [key, type] of groups) (st[key] || []).forEach((e, k) => {
    if (!Array.isArray(e.transform) || !Array.isArray(e.dimensions)) return;
    const c3 = col(e.transform, 3), c = plan(c3);
    let wi = e.parentIdentifier !== undefined && wallIndex.has(e.parentIdentifier) ? wallIndex.get(e.parentIdentifier) : -1;
    if (wi < 0) { // nearest wall line
      let best = Infinity; poly.forEach((p, i) => { const q = poly[(i + 1) % poly.length], d = unit(sub(q, p)); const dist = Math.abs(cross(d, sub(c, p))); if (dist < best) { best = dist; wi = i; } });
      notes.push(`${type} ${k} has no parent wall; placed on the nearest wall (${wi}).`);
    }
    const p = poly[wi], d = unit(sub(poly[(wi + 1) % poly.length], p)), u = dot(sub(c, p), d), w = e.dimensions[0], h = e.dimensions[1];
    let v0 = c3[1] - floorY - h / 2, v1 = c3[1] - floorY + h / 2;
    if (v0 < 0.05) v0 = 0;
    openings.push({ id: `${type}-${k}`, type, wall: wi, offset: r4(u - w / 2), width: r4(w), height: r4(v1 - v0), sill: r4(v0) });
  });
  // Objects: RoomPlan boxes become roomkit boxes (bounds, not finished furniture).
  const objects = (st.objects || []).filter((o) => Array.isArray(o.transform) && Array.isArray(o.dimensions)).map((o, k) => {
    const c3 = col(o.transform, 3), x = unit(plan(col(o.transform, 0))), [w, h, dp] = o.dimensions;
    let bottom = c3[1] - floorY - h / 2;
    if (Math.abs(bottom) < 0.03) bottom = 0;
    return { id: `${catOf(o)}-${k}`, kind: 'box', size: [r4(w), r4(h), r4(dp)], position: [r4(c3[0]), r4(bottom), r4(c3[2])], rotation: r4((Math.atan2(-x[1], x[0]) * 180) / Math.PI), material: 'object' };
  });
  if (objects.length) notes.push('Objects are RoomPlan bounding boxes; model the furniture inside them from photos.');
  // Photo poses become named cameras. Key names for photos.json are not listed upstream, so several are tried.
  const cameras = {};
  const list = Array.isArray(photos) ? photos : photos?.photos || photos?.frames || [];
  let skipped = 0;
  for (const ph of list) {
    const T = ph.transform || ph.pose || ph.cameraTransform, K = ph.intrinsics;
    const W = ph.width ?? ph.dimensions?.[0] ?? ph.imageResolution?.[0], H = ph.height ?? ph.dimensions?.[1] ?? ph.imageResolution?.[1];
    if (!Array.isArray(T) || T.length !== 16 || !Array.isArray(K) || K.length !== 9 || !W || !H) { skipped++; continue; }
    const pos = col(T, 3), fwd = col(T, 2).map((v) => -v);
    if (Math.hypot(fwd[0], fwd[2]) < 0.05) { skipped++; continue; }
    // Sensor frames are landscape; viewed upright (rotated 90 degrees) the vertical axis is the sensor's x axis.
    const fx = K[0], upright = [H, W], scale = Math.min(1, maxImageSide / Math.max(...upright));
    const name = 'photo-' + String(ph.filename || ph.file || Object.keys(cameras).length).replace(/\.[^.]+$/, '').replace(/[^A-Za-z0-9_-]/g, '_');
    cameras[name] = { position: [r4(pos[0]), r4(pos[1] - floorY), r4(pos[2])], target: [r4(pos[0] + 2 * fwd[0]), r4(pos[1] - floorY + 2 * fwd[1]), r4(pos[2] + 2 * fwd[2])],
      fov: r4((2 * Math.atan(W / 2 / fx) * 180) / Math.PI), size: upright.map((v) => Math.round(v * scale)) };
  }
  if (list.length) notes.push(`Imported ${Object.keys(cameras).length} photo poses as cameras (camera roll is dropped: roomkit cameras keep world up); skipped ${skipped}. Rotate each photo upright and resize it to the camera size before comparing.`);
  const spec = { format: 'roomkit/1', name: st.name || 'imported-room', source: 'house-capture import (check every value against photos)', floor: poly.map((p) => [r4(p[0]), r4(p[1])]),
    ceilingHeight: r4(ceiling), wallThickness: 0.12, openings, objects, cameras };
  return { spec, notes, wallOrder: ordered.map((s) => s.id), floorY };
}

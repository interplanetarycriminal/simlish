// Play rules as a pure, fixed-step simulation over the manifest. No Three.js and no clock: step(state, input) advances
// 1/60 s and returns nothing, act(state, id) does one interaction. Node checks run exactly what the page runs.
import { readRoom, shellBoxes, sampler } from './plan.mjs';

export const DT = 1 / 60;
const RAD = Math.PI / 180;
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));

/** Oriented footprints of everything solid, from the manifest alone: { c, half, yaw, id, z0, z1 }. */
export function solids(m) {
  const room = readRoom(m), out = [];
  for (const b of shellBoxes(room)) if (b.tag === 'wall' && b.lo[2] < 1.2) out.push({ id: 'wall', c: [(b.lo[0] + b.hi[0]) / 2, (b.lo[1] + b.hi[1]) / 2], half: [(b.hi[0] - b.lo[0]) / 2, (b.hi[1] - b.lo[1]) / 2], yaw: 0, z0: b.lo[2], z1: b.hi[2] });
  const at = (p) => { if (p.parent === 'world') return { x: p.position[0], y: p.position[1], yaw: (p.rotation_deg || 0) * RAD }; if (p.parent === room.id) return { x: room.origin[0] + p.position[0], y: room.origin[1] + p.position[1], yaw: (p.rotation_deg || 0) * RAD }; const q = at(m.placements.find((o) => o.id === p.parent)), c = Math.cos(q.yaw), s = Math.sin(q.yaw); return { x: q.x + c * p.position[0] - s * p.position[1], y: q.y + s * p.position[0] + c * p.position[1], yaw: q.yaw + (p.rotation_deg || 0) * RAD }; };
  for (const p of m.placements) {
    const a = m.assets.find((q) => q.id === p.asset), e = a.extras || {}, d = e.params || {};
    if (p.collides === false || a.collider?.kind === 'none' || p.support === 'none') continue;
    let half = null;
    if (e.generator === 'treeforge') half = [0.24, 0.24]; else if (d.size) half = [d.size[0] / 2, d.size[1] / 2]; else if (d.radius) half = [d.radius, d.radius]; else half = [0.09, 0.09];
    if (p.id === 'doorstep') continue; // walked on, not into
    const q = at(p); out.push({ id: p.id, c: [q.x, q.y], half, yaw: q.yaw, z0: 0, z1: d.size?.[2] ?? d.height ?? 1 });
  }
  return out;
}

export function makeGame(m) {
  const room = readRoom(m), ground = sampler(m.terrain), walls = solids(m), door = room.openings.find((o) => o.kind === 'door'), R = 0.2, maxSlope = Math.tan(m.agent.max_slope_deg * RAD);
  const leaf = { id: 'front-door', c: [door.mid[0], (room.iy0 + room.y0) / 2], half: [door.width / 2, 0.04], yaw: 0 };
  const step0 = m.placements.find((p) => p.id === 'doorstep'), stepSize = m.assets.find((a) => a.id === 'doorstep').extras.params.size;
  const inRoom = (x, y) => x > room.ix0 && x < room.ix1 && y > room.iy0 && y < room.iy1;
  /** Height of whatever is underfoot: floor, sill, doorstep or hill. */
  const floorAt = (x, y) => { if (inRoom(x, y) || (x > door.p0[0] && x < door.p1[0] && y >= room.y0 && y <= room.iy0)) return room.z0; if (Math.abs(x - step0.position[0]) < stepSize[0] / 2 && Math.abs(y - step0.position[1]) < stepSize[1] / 2) return step0.position[2] + stepSize[2]; return ground(x, y); };
  const anchors = Object.fromEntries(m.extras.interactions.flatMap((i) => [[i.id, i], ...(i.then ? [[`${i.id}-then`, { ...i.then, id: `${i.id}-then`, reach_m: i.reach_m }]] : [])]));
  const start = m.paths.find((p) => p.id === 'garden-path').points;
  const initial = () => ({ t: 0, visitor: { x: start[0][0], y: start[0][1], yaw: Math.atan2(start[1][0] - start[0][0], -(start[1][1] - start[0][1])), walk: 0, speed: 0 }, door: { open: false, at: -9 }, lamp: { on: false, at: -9 }, chimes: [], gusts: [], kite: { where: 'bench', at: -9 }, tilly: { mode: 'bench', at: -9 }, route: null, log: [] });

  const pushOut = (p, o) => {
    const c = Math.cos(o.yaw), s = Math.sin(o.yaw), dx = p.x - o.c[0], dy = p.y - o.c[1], lx = c * dx + s * dy, ly = -s * dx + c * dy, qx = clamp(lx, -o.half[0], o.half[0]), qy = clamp(ly, -o.half[1], o.half[1]), ex = lx - qx, ey = ly - qy, d = Math.hypot(ex, ey);
    if (d >= R) return false;
    let nx, ny;
    if (d > 1e-9) { const k = (R - d) / d; nx = ex * k; ny = ey * k; } else { const gx = o.half[0] + R - Math.abs(lx), gy = o.half[1] + R - Math.abs(ly); if (gx < gy) { nx = Math.sign(lx || 1) * gx; ny = 0; } else { nx = 0; ny = Math.sign(ly || 1) * gy; } }
    p.x += c * nx - s * ny; p.y += s * nx + c * ny; return true;
  };
  const blockers = (s) => (s.door.open ? walls : [...walls, leaf]);
  /** Move one step. input: { x: east, y: north } of length 0..1 in manifest axes. */
  const step = (s, input = { x: 0, y: 0 }) => {
    s.t += DT;
    const v = s.visitor; let ix = input.x || 0, iy = input.y || 0;
    if (s.route) {
      if (Math.hypot(ix, iy) > 0.05) s.route = null; else {
        const [tx, ty] = s.route.points[0], dx = tx - v.x, dy = ty - v.y, d = Math.hypot(dx, dy);
        if (d < 0.13) { s.route.points.shift(); if (!s.route.points.length) { const done = s.route; s.route = null; s.log.push({ t: s.t, event: 'arrived', id: done.id }); } } else { ix = dx / d; iy = dy / d; }
        if (s.route && s.t - s.route.started > 60) { s.log.push({ t: s.t, event: 'gave-up', id: s.route.id }); s.route = null; }
        if (s.route && !s.door.open && needsDoor(s)) act(s, 'door');
      }
    }
    const len = Math.hypot(ix, iy), k = len > 1 ? 1 / len : 1, want = 2.0; v.speed += (Math.min(1, len) * want - v.speed) * 0.18;
    if (len > 0.05) {
      const ox = v.x, oy = v.y, z0 = floorAt(ox, oy), sp = v.speed * DT; v.x += ix * k * sp; v.y += iy * k * sp;
      for (let it = 0; it < 3; it++) for (const o of blockers(s)) pushOut(v, o);
      const z1 = floorAt(v.x, v.y), moved = Math.hypot(v.x - ox, v.y - oy);
      if (z1 === null || Math.hypot(v.x - 0.2, v.y + 1) > 15.6 || Math.abs(z1 - z0) > m.agent.max_step_m || (moved > 1e-6 && Math.abs(z1 - z0) > 0.02 && Math.abs(z1 - z0) / moved > maxSlope && Math.abs(z1 - z0) > m.agent.max_step_m)) { v.x = ox; v.y = oy; }
      v.walk += Math.hypot(v.x - ox, v.y - oy);
      const ty = Math.atan2(ix, -iy); let d = ty - v.yaw; d = ((d + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI; v.yaw += d * 0.18;
    } else v.speed *= 0.8;
    if (s.kite.where === 'flying' && s.tilly.mode === 'bench' && s.t - s.kite.at > 1.2) { s.tilly = { mode: 'out', at: s.t }; if (!s.door.open) { s.door = { open: true, at: s.t }; s.log.push({ t: s.t, event: 'door-open', by: 'tilly' }); } }
  };
  const needsDoor = (s) => Math.hypot(s.visitor.x - door.mid[0], s.visitor.y - door.mid[1]) < 1.15 && s.route.points.some(([x, y]) => inRoom(x, y) !== inRoom(s.visitor.x, s.visitor.y));
  const place = (id) => { const a = anchors[id]; return a.stand; };
  const near = (s) => { let best = null, bd = 9; for (const a of Object.values(anchors)) { if (a.id === 'kite' && s.kite.where !== 'bench') continue; if (a.id === 'kite-then' && s.kite.where !== 'carried') continue; const side = a.side === 'in' ? inRoom(s.visitor.x, s.visitor.y) : a.side === 'out' ? !inRoom(s.visitor.x, s.visitor.y) : true; if (!side) continue; const d = Math.min(...[a.stand, ...(a.also || [])].map((q) => Math.hypot(q[0] - s.visitor.x, q[1] - s.visitor.y))); if (d < (a.reach_m ?? 1.2) && d < bd) { bd = d; best = a; } } return best; };
  const label = (s, id) => (id === 'door' ? (s.door.open ? 'Close the door' : 'Open the door') : id === 'lamp' ? (s.lamp.on ? 'Put out the lamp' : 'Light the lamp') : anchors[id].label);
  /** One interaction. Returns what happened, or null when it is not possible now. */
  const act = (s, id) => {
    const note = (event, more = {}) => { s.log.push({ t: s.t, event, ...more }); return event; };
    if (id === 'door') { if (s.door.open && Math.hypot(s.visitor.x - leaf.c[0], s.visitor.y - leaf.c[1]) < 0.45) return null; s.door = { open: !s.door.open, at: s.t }; return note(s.door.open ? 'door-open' : 'door-close'); }
    if (id === 'lamp') { s.lamp = { on: !s.lamp.on, at: s.t }; return note(s.lamp.on ? 'lamp-on' : 'lamp-off'); }
    if (id === 'chime') { s.chimes = [...s.chimes.slice(-3), s.t]; s.gusts = [...s.gusts.slice(-1), { at: s.t + 0.5, rise: 0.9, hold: 1.2, fall: 2.4, gain: 0.62, leaves: true }]; return note('chime'); }
    if (id === 'kite' && s.kite.where === 'bench') { s.kite = { where: 'carried', at: s.t }; return note('kite-taken'); }
    if (id === 'kite-then' && s.kite.where === 'carried') { s.kite = { where: 'flying', at: s.t }; s.gusts = [...s.gusts.slice(-1), { at: s.t - 0.1, rise: 0.8, hold: 400, fall: 2, gain: 0.5, leaves: true }]; return note('kite-flying'); }
    return null;
  };
  // Walk-to routes over the manifest's own graph.
  const G = m.extras.walk_graph;
  const path = (from, to) => { const seen = new Map([[from, null]]), q = [from]; while (q.length) { const n = q.shift(); if (n === to) break; for (const [a, b] of G.edges) { const o = a === n ? b : b === n ? a : null; if (o && !seen.has(o)) { seen.set(o, n); q.push(o); } } } if (!seen.has(to)) return null; const out = []; for (let n = to; n; n = seen.get(n)) out.unshift(n); return out; };
  const clear = (s, a, b) => { const n = Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / 0.1); for (let i = 1; i < n; i++) { const p = { x: a[0] + ((b[0] - a[0]) * i) / n, y: a[1] + ((b[1] - a[1]) * i) / n }; for (const o of walls) { const q = { ...p }; if (pushOut(q, o)) return false; } } return true; };
  const goTo = (s, id) => {
    const target = place(id), p = [s.visitor.x, s.visitor.y]; let best = null;
    for (const [n, q] of Object.entries(G.nodes)) { if (!clear(s, p, q)) continue; const d = Math.hypot(q[0] - p[0], q[1] - p[1]); const route = path(n, anchors[id].node); if (!route) continue; let L = d; for (let i = 1; i < route.length; i++) L += Math.hypot(G.nodes[route[i]][0] - G.nodes[route[i - 1]][0], G.nodes[route[i]][1] - G.nodes[route[i - 1]][1]); if (!best || L < best.L) best = { L, route }; }
    if (!best) return false;
    s.route = { id, started: s.t, points: [...best.route.map((n) => G.nodes[n]), target] };
    return true;
  };
  return { initial, step, act, near, label, goTo, floorAt, inRoom, room, anchors, solids: walls, path, clear, R };
}
/** Stable text of a state, for comparing runs. */
export const digestState = (s) => JSON.stringify(s, (k, v) => (typeof v === 'number' ? Math.round(v * 1e6) / 1e6 : v));

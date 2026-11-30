// Assemble a tree: skeleton, three levels of detail, textures. Browser safe: no Node imports.
import { SPECIES, SEASONS, BUDGET } from './species.mjs';
import { grow } from './grow.mjs';
import { buildWood, LODS } from './wood.mjs';
import { buildLeaves } from './leaves.mjs';
import { paintLeaves, paintBark } from './paint.mjs';

export { SPECIES, SEASONS, BUDGET, LODS };

/** Merge an override object into a preset (one level of nesting for crown, leaf and bark). */
export function speciesWith(name, overrides = {}) {
  const base = SPECIES[name];
  if (!base) throw new Error(`Unknown species ${name}. Known: ${Object.keys(SPECIES).join(', ')}`);
  const sp = { ...base, ...overrides };
  for (const k of ['crown', 'leaf', 'bark']) sp[k] = { ...base[k], ...(overrides[k] || {}) };
  sp.seasons = base.seasons;
  return sp;
}

export function makeTree({ species = 'oak', seed = 1, season = 'summer', overrides = {}, textures = true, lods = [0, 1, 2] } = {}) {
  const sp = speciesWith(species, overrides);
  if (!sp.seasons[season]) throw new Error(`Unknown season ${season}. Known: ${SEASONS.join(', ')}`);
  const id = `${species}/${seed}`;
  const skel = grow(sp, id), frost = sp.seasons[season].frost || 0;
  const wood0 = buildWood(skel, sp, 0, { frost });
  const levels = lods.map((i) => {
    const wood = i === 0 ? wood0 : buildWood(skel, sp, i, { frost });
    const leaves = buildLeaves(sp, season, skel, wood0, wood, i, id);
    return { lod: i, wood, leaves, triangles: wood.mesh.index.length / 3 + leaves.index.length / 3 };
  });
  return { sp, species, seed, season, skel, levels, leafTexture: textures ? paintLeaves(sp, season, id) : null, barkTexture: textures ? paintBark(sp, id, frost) : null };
}

/** Axis-aligned bounds of a level, and the frame used for impostors. */
export function boundsOf(level) {
  const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
  for (const m of [level.wood.mesh, level.leaves]) for (let i = 0; i < m.position.length; i++) { const k = i % 3; lo[k] = Math.min(lo[k], m.position[i]); hi[k] = Math.max(hi[k], m.position[i]); }
  return { lo, hi };
}

/**
 * Forest scatter: seeded dart throwing with a minimum spacing, optional density and height functions and exclusion
 * circles. Returns plain instance data, so one tree's geometry can be drawn many times.
 */
export function scatter({ seed = 1, count = 100, area = [-20, -20, 20, 20], spacing = 2.2, exclude = [], density = null, ground = null, maxSlope = null, scale = [0.8, 1.2] }, stream) {
  const rnd = stream(seed, 'scatter'), out = [], cell = spacing, grid = new Map(), key = (x, z) => `${Math.floor(x / cell)},${Math.floor(z / cell)}`;
  for (let tries = 0; tries < count * 60 && out.length < count; tries++) {
    const x = area[0] + (area[2] - area[0]) * rnd(), z = area[1] + (area[3] - area[1]) * rnd(), roll = rnd(), yaw = rnd() * Math.PI * 2, s = scale[0] + (scale[1] - scale[0]) * rnd();
    if (exclude.some((e) => Math.hypot(x - e.x, z - e.z) < e.r)) continue;
    if (density && roll > density(x, z)) continue;
    let near = false; const gx = Math.floor(x / cell), gz = Math.floor(z / cell);
    for (let a = -1; a <= 1 && !near; a++) for (let b = -1; b <= 1 && !near; b++) for (const o of grid.get(`${gx + a},${gz + b}`) || []) if (Math.hypot(o.x - x, o.z - z) < spacing) { near = true; break; }
    if (near) continue;
    const y = ground ? ground(x, z) : 0;
    if (ground && maxSlope !== null) { const e = 0.25, sl = Math.hypot(ground(x + e, z) - ground(x - e, z), ground(x, z + e) - ground(x, z - e)) / (2 * e); if (sl > maxSlope) continue; }
    const q = { x, y, z, yaw, scale: s }; out.push(q);
    const k = key(x, z); if (!grid.has(k)) grid.set(k, []); grid.get(k).push(q);
  }
  return out;
}

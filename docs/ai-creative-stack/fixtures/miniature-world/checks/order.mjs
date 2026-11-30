// Room first or terrain first, on this world: what has to be changed after it was first set?
// The final manifest is the same either way. The question is which values move when the other half arrives.
//
// Natural hill: the same hill, ungraded, with a rounded top 0.45 m higher than the level one and its bumps left in. That
// is what a terrain-first author would have fixed before knowing the house. It is an assumption, and the counts depend on it.
import { readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { heightFunction, hill, along } from '../world/terrain.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
const r3 = (x) => Math.round(x * 1000) / 1000;

export function compare(m) {
  const recipe = m.terrain.extras.recipe, H = heightFunction(m), bumpy = { ...recipe, plateau_radius: recipe.plateau_radius, drop: 0 }, EPS = 0.01;
  const N = (x, y) => { const d = Math.hypot((x - recipe.center[0]) / recipe.stretch, y - recipe.center[1]) / recipe.plateau_radius, far = { ...bumpy, plateau_z: 0, knolls: [], plateau_radius: -9 }; return hill(recipe, m.seed, x, y) + (d < 1 ? 0.45 * (1 - d * d) ** 2 + hill(far, m.seed, x, y) * (1 - d * d) : 0); };
  // Posts: every tile post once (shared edge posts count once).
  const seen = new Set(); let posts = 0, moved = 0, cut = 0, fill = 0, worst = 0;
  for (const t of m.terrain.tiles) for (let j = 0; j < t.size[1]; j++) for (let i = 0; i < t.size[0]; i++) { const x = t.origin[0] + i * t.spacing[0], y = t.origin[1] + j * t.spacing[1], k = `${x},${y}`; if (seen.has(k)) continue; seen.add(k); posts++; const d = H(x, y) - N(x, y); if (Math.abs(d) > EPS) { moved++; if (d < 0) cut++; else fill++; worst = Math.max(worst, Math.abs(d)); } }
  // Outdoor placements whose ground moves under them.
  const outdoor = m.placements.filter((p) => p.parent === 'world' && p.support === 'terrain'), shifted = outdoor.map((p) => ({ id: p.id, by: r3(H(p.position[0], p.position[1]) - N(p.position[0], p.position[1])) })).filter((q) => Math.abs(q.by) > EPS);
  // The room on the natural hill, untouched: relief under its walls, and the step at its door.
  const R = m.rooms[0], o = R.origin, t = R.wall_thickness, xs = R.polygon.map((p) => p[0] + o[0]), ys = R.polygon.map((p) => p[1] + o[1]), x0 = Math.min(...xs) - t, x1 = Math.max(...xs) + t, y0 = Math.min(...ys) - t, y1 = Math.max(...ys) + t;
  const relief = (f) => { let lo = Infinity, hi = -Infinity; for (let x = x0; x <= x1; x += 0.1) for (let y = y0; y <= y1; y += 0.1) { const h = f(x, y); lo = Math.min(lo, h); hi = Math.max(hi, h); } return { lo: r3(lo), hi: r3(hi), range: r3(hi - lo) }; };
  const door = R.openings.find((q) => q.kind === 'door'), dx = o[0] + R.polygon[0][0] + door.offset + door.width / 2, step = (f) => r3((R.floor_z ?? 0) - f(dx, y0 - 0.35));
  const P = m.paths.find((p) => p.id === 'garden-path'), slope = (f) => { const L = along(P.points, 0, 0).length; let top = 0; for (let s = 0; s < L; s += 0.1) { let a = s, q = null; for (let k = 0; k + 1 < P.points.length; k++) { const [u, v] = [P.points[k], P.points[k + 1]], d = Math.hypot(v[0] - u[0], v[1] - u[1]); if (a <= d) { q = [u[0] + (a / d) * (v[0] - u[0]), u[1] + (a / d) * (v[1] - u[1])]; break; } a -= d; } if (!q || q[1] > y0 - 0.2) continue; const e = 0.15, gx = (f(q[0] + e, q[1]) - f(q[0] - e, q[1])) / (2 * e), gy = (f(q[0], q[1] + e) - f(q[0], q[1] - e)) / (2 * e); top = Math.max(top, (Math.atan(Math.hypot(gx, gy)) * 180) / Math.PI); } return r3(top); };
  const indoor = m.placements.filter((p) => p.parent === R.id).length;
  return {
    assumption: 'the natural hill is the same hill with a rounded top 0.45 m higher, its bumps left in, and no graded path',
    terrain_first: { posts_total: posts, posts_rewritten: moved, share: r3(moved / posts), raised: fill, lowered: cut, largest_change_m: r3(worst), outdoor_placements: outdoor.length, outdoor_placements_moved: shifted.length, moved: shifted, room_values_changed: 0, or_else: { relief_under_room_m: relief(N).range, door_step_m: step(N), path_steepest_deg: slope(N) } },
    room_first: { posts_rewritten: 0, outdoor_placements_moved: 0, indoor_placements_moved: 0, indoor_placements: indoor, needs: 'the hill to be authored after the house, with a level top and a graded path in its recipe', result: { relief_under_room_m: relief(H).range, door_step_m: step(H), path_steepest_deg: slope(H) } },
    limits: { door_step_m: m.agent.max_step_m, path_slope_deg: P.max_slope_deg },
  };
}
if (process.argv[1] && pathToFileURL(resolve(process.argv[1])).href === import.meta.url) console.log(JSON.stringify(compare(JSON.parse(readFileSync(join(HERE, '../world/manifest.json'), 'utf8'))), null, 1));

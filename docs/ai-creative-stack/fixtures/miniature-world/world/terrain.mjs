// The hill as a pure function of the manifest's recipe. Used by heights.mjs in Node and by the browser for paths.
const S = (a, b, x) => { const t = Math.max(0, Math.min(1, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
const hash = (x, y, s) => { let h = Math.imul(x | 0, 374761393) ^ Math.imul(y | 0, 668265263) ^ Math.imul(s | 0, 1274126177); h = Math.imul(h ^ (h >>> 13), 1103515245); return ((h ^ (h >>> 16)) >>> 0) / 4294967295; };
function noise(x, y, s) {
  const xi = Math.floor(x), yi = Math.floor(y), fx = x - xi, fy = y - yi, u = fx * fx * (3 - 2 * fx), v = fy * fy * (3 - 2 * fy);
  const a = hash(xi, yi, s), b = hash(xi + 1, yi, s), c = hash(xi, yi + 1, s), d = hash(xi + 1, yi + 1, s);
  return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
}

/** Height of the natural hill at (east, north), before the path is graded into it. */
export function hill(r, seed, x, y) {
  const cx = (x - r.center[0]) / r.stretch, cy = y - r.center[1], d = Math.hypot(cx, cy);
  const wobble = (noise(x * 0.16 + 9, y * 0.16 + 4, seed) - 0.5) * 2.2;
  const fall = S(r.plateau_radius, r.plateau_radius + r.fall_width, d + wobble * S(r.plateau_radius, r.plateau_radius + 3, d));
  const bumps = ((noise(x * 0.35, y * 0.35, seed + 1) - 0.5) * 0.34 + (noise(x * 0.9, y * 0.9, seed + 2) - 0.5) * 0.10) * S(r.plateau_radius - 0.4, r.plateau_radius + 2.4, d);
  let h = r.plateau_z - r.drop * fall + bumps;
  for (const k of r.knolls || []) h += k.height * Math.exp(-((x - k.at[0]) ** 2 + (y - k.at[1]) ** 2) / (2 * k.sigma ** 2));
  return h;
}

/** Distance to a polyline and how far along it the nearest point is. */
export function along(points, x, y) {
  let best = { d: Infinity, s: 0 }, s = 0;
  for (let i = 0; i + 1 < points.length; i++) {
    const [ax, ay] = points[i], [bx, by] = points[i + 1], L = Math.hypot(bx - ax, by - ay), f = Math.max(0, Math.min(1, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / (L * L)));
    const d = Math.hypot(x - ax - f * (bx - ax), y - ay - f * (by - ay));
    if (d < best.d) best = { d, s: s + f * L };
    s += L;
  }
  return { ...best, length: s };
}

export function heightFunction(manifest) {
  const r = manifest.terrain.extras.recipe, seed = manifest.seed;
  const graded = manifest.paths.filter((p) => (r.grade || []).includes(p.id)).map((p) => {
    const pts = p.points, n = 40, len = along(pts, 0, 0).length, zs = [];
    // An even climb from the natural ground at the start to the plateau, level for the last stretch.
    const len0 = len, z0 = hill(r, seed, pts[0][0], pts[0][1]), z1 = hill(r, seed, pts[pts.length - 1][0], pts[pts.length - 1][1]), rise = len0 - (r.grade_level ?? 2.4);
    for (let i = 0; i <= n; i++) zs.push(z0 + (z1 - z0) * Math.min(1, (len0 * i) / n / rise));
    for (let it = 0; it < 6; it++) for (let i = 1; i < n; i++) zs[i] = zs[i] * 0.4 + (zs[i - 1] + zs[i + 1]) * 0.3;
    return { pts, zs, n, len };
  });
  return (x, y) => {
    let h = hill(r, seed, x, y);
    for (const g of graded) {
      const { d, s } = along(g.pts, x, y);
      const k = (s / g.len) * g.n, i = Math.min(g.n - 1, Math.floor(k)), z = g.zs[i] + (g.zs[i + 1] - g.zs[i]) * (k - i);
      h += (z - h) * (1 - S(r.grade_inner, r.grade_outer, d));
    }
    return h;
  };
}

export function fill(manifest) {
  const h = heightFunction(manifest);
  for (const t of manifest.terrain.tiles) {
    const rows = [];
    for (let j = 0; j < t.size[1]; j++) { const row = []; for (let i = 0; i < t.size[0]; i++) row.push(Math.round(h(t.origin[0] + i * t.spacing[0], t.origin[1] + j * t.spacing[1]) * 1000) / 1000); rows.push(row); }
    t.heights = rows;
  }
  return manifest;
}

// The manifest as plain geometry: rooms, openings, walls, ground. No Three.js, so Node and the browser share it.

/** Room facts every other module needs: world polygon, outer box, openings with their world spans. */
export function readRoom(m, id = 'workroom') {
  const r = m.rooms.find((q) => q.id === id), o = r.origin || [0, 0], poly = r.polygon.map(([x, y]) => [x + o[0], y + o[1]]), t = r.wall_thickness;
  const edges = poly.map((a, i) => { const b = poly[(i + 1) % poly.length], L = Math.hypot(b[0] - a[0], b[1] - a[1]), d = [(b[0] - a[0]) / L, (b[1] - a[1]) / L]; return { i, a, b, L, d, n: [d[1], -d[0]] }; });
  const openings = r.openings.map((q) => { const e = edges[q.edge], at = (s) => [e.a[0] + e.d[0] * s, e.a[1] + e.d[1] * s]; return { ...q, sill: q.sill || 0, e, p0: at(q.offset), p1: at(q.offset + q.width), mid: at(q.offset + q.width / 2) }; });
  const xs = poly.map((p) => p[0]), ys = poly.map((p) => p[1]);
  return { ...r, poly, edges, openings, t, z0: r.floor_z ?? 0, x0: Math.min(...xs) - t, x1: Math.max(...xs) + t, y0: Math.min(...ys) - t, y1: Math.max(...ys) + t, ix0: Math.min(...xs), ix1: Math.max(...xs), iy0: Math.min(...ys), iy1: Math.max(...ys) };
}
export function roofOf(room) {
  const R = room.extras.roof, tan = Math.tan((R.pitch_deg * Math.PI) / 180), wallTop = room.z0 + room.height;
  const z = (y) => wallTop + 0.06 + (room.y1 - Math.abs(y)) * tan;
  const X0 = room.x0 - R.gable_overhang, X1 = room.x1 + R.gable_overhang, Y = room.y1 + R.overhang;
  const sag = (x, y) => -R.sag * (1 - Math.pow((2 * (x - X0)) / (X1 - X0) - 1, 2)) * (1 - 0.35 * Math.abs(y) / Y);
  return { ...R, tan, z, X0, X1, Y, sag, at: (x, y) => z(y) + sag(x, y), ridge: z(0) };
}

/** Axis-aligned solids of the shell, for light baking and for play collisions. */
export function shellBoxes(room) {
  const out = [], H = room.height;
  const box = (x0, x1, y0, y1, z0, z1, tag) => out.push({ lo: [x0, y0, z0], hi: [x1, y1, z1], tag });
  for (const e of room.edges) {
    const horiz = Math.abs(e.d[0]) > 0.5, ops = room.openings.filter((o) => o.edge === e.i).sort((a, b) => a.offset - b.offset);
    const put = (s0, s1, z0, z1, tag) => { if (s1 - s0 < 1e-4 || z1 - z0 < 1e-4) return; const p = [e.a[0] + e.d[0] * s0, e.a[1] + e.d[1] * s0], q = [e.a[0] + e.d[0] * s1, e.a[1] + e.d[1] * s1], x = [p[0], q[0], p[0] + e.n[0] * room.t, q[0] + e.n[0] * room.t], y = [p[1], q[1], p[1] + e.n[1] * room.t, q[1] + e.n[1] * room.t]; box(Math.min(...x), Math.max(...x), Math.min(...y), Math.max(...y), z0, z1, tag); };
    let s = horiz ? -room.t : 0; const end = e.L + (horiz ? room.t : 0);
    for (const o of ops) { put(s, o.offset, 0, H, 'wall'); if (o.sill > 0) put(o.offset, o.offset + o.width, 0, o.sill, 'wall'); put(o.offset, o.offset + o.width, o.sill + o.height, H, 'wall'); s = o.offset + o.width; }
    put(s, end, 0, H, 'wall');
  }
  box(room.x0, room.x1, room.y0, room.y1, -0.5, -0.001, 'floor');
  return out;
}

/** Height of the built ground at (east, north): the same two triangles per cell that the mesh draws. */
export function sampler(terrain) {
  const tiles = terrain.tiles.map((t) => ({ ...t, x1: t.origin[0] + (t.size[0] - 1) * t.spacing[0], y1: t.origin[1] + (t.size[1] - 1) * t.spacing[1] }));
  const k = terrain.vertical_exaggeration ?? 1, zr = terrain.z_reference ?? 0;
  return (x, y) => {
    const t = tiles.find((q) => x >= q.origin[0] - 1e-9 && x <= q.x1 + 1e-9 && y >= q.origin[1] - 1e-9 && y <= q.y1 + 1e-9);
    if (!t) return null;
    const fx = (x - t.origin[0]) / t.spacing[0], fy = (y - t.origin[1]) / t.spacing[1];
    const i = Math.min(t.size[0] - 2, Math.max(0, Math.floor(fx))), j = Math.min(t.size[1] - 2, Math.max(0, Math.floor(fy))), u = fx - i, v = fy - j;
    const a = t.heights[j][i], b = t.heights[j][i + 1], c = t.heights[j + 1][i], d = t.heights[j + 1][i + 1];
    const h = u + v <= 1 ? a + (b - a) * u + (c - a) * v : d + (c - d) * (1 - u) + (b - d) * (1 - v);
    return (h - zr) * k;
  };
}

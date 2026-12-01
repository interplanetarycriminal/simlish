// The house, from the manifest's room: walls with real openings, boards, beams, roof, door leaf, shutters, chimney.
// Plan coordinates are manifest meters (east, north, up); enu() turns them into the runtime frame.
import { THREE, Parts, enu, col, clamp, mix, stream, surface, xf, tint, grainUV } from './kit.js';
import { readRoom, roofOf, shellBoxes } from './plan.mjs';

export { readRoom, roofOf, shellBoxes };

/** Cosine-weighted openness to the sky per point, against boxes and the two roof planes. */
export function bakeOpenness(points, normals, boxes, roof, room, rays = 44) {
  const dirs = [], g = 2.399963; for (let i = 0; i < rays; i++) { const r = Math.sqrt((i + 0.5) / rays), a = i * g; dirs.push([Math.cos(a) * r, Math.sin(a) * r, Math.sqrt(1 - r * r)]); }
  const out = new Float32Array(points.length / 3);
  const V0 = new THREE.Vector3(), T = new THREE.Vector3(), B = new THREE.Vector3();
  for (let i = 0; i < out.length; i++) {
    const nx = normals[i * 3], ny = normals[i * 3 + 1], nz = normals[i * 3 + 2];
    const px = points[i * 3] + nx * 0.03, py = points[i * 3 + 1] + ny * 0.03, pz = points[i * 3 + 2] + nz * 0.03;
    V0.set(nx, ny, nz); T.set(Math.abs(ny) < 0.9 ? 0 : 1, Math.abs(ny) < 0.9 ? 1 : 0, 0).cross(V0).normalize(); B.crossVectors(V0, T);
    let sum = 0;
    for (const d of dirs) {
      const dx = T.x * d[0] + B.x * d[1] + nx * d[2], dy = T.y * d[0] + B.y * d[1] + ny * d[2], dz = T.z * d[0] + B.z * d[1] + nz * d[2];
      let hit = false;
      for (const b of boxes) {
        let t0 = 0, t1 = 30;
        for (let k = 0; k < 3 && t0 <= t1; k++) { const o = k === 0 ? px : k === 1 ? py : pz, v = k === 0 ? dx : k === 1 ? dy : dz, inv = 1 / (Math.abs(v) < 1e-9 ? 1e-9 : v); let a = (b.lo[k] - o) * inv, c = (b.hi[k] - o) * inv; if (a > c) { const s = a; a = c; c = s; } if (a > t0) t0 = a; if (c < t1) t1 = c; }
        if (t0 <= t1 && t1 > 0.001) { hit = true; break; }
      }
      if (!hit) for (const s of [1, -1]) { // roof planes: z = Z0 + (y1 - s y) tan
        const num = roof.z(0) - s * 0 - pz - (s * py) * roof.tan * 1, den = dz + s * dy * roof.tan; if (Math.abs(den) < 1e-6) continue;
        const t = num / den; if (t < 0.01) continue;
        const x = px + dx * t, y = py + dy * t; if (x > roof.X0 && x < roof.X1 && s * y >= -0.001 && s * y < roof.Y) { hit = true; break; }
      }
      if (!hit && (px > room.ix0 - 0.3 && px < room.ix1 + 0.3 && py > room.iy0 - 0.3 && py < room.iy1 + 0.3) && pz < 4.7) { // gable ends
        for (const gx of [room.x0, room.x1]) { const t = (gx - px) / (Math.abs(dx) < 1e-9 ? 1e-9 : dx); if (t < 0.01) continue; const y = py + dy * t, z = pz + dz * t; if (z > room.height && z < roof.z(y) && Math.abs(y) < room.y1) { hit = true; break; } }
      }
      if (!hit) sum += dz > 0 ? 1 : 0.5;
    }
    out[i] = Math.pow(sum / rays, 0.62);
  }
  return out;
}

export function buildHouse(ctx) {
  const { manifest: m, room, tex, seed } = ctx, roof = roofOf(room), pal = (k) => col(m.palette[k]), rnd = stream(seed, 'house');
  const group = new THREE.Group(); group.name = 'house';
  const shell = new THREE.Group(); shell.name = 'shell'; const lid = new THREE.Group(); lid.name = 'roof';
  group.add(shell, lid);
  const boxes = shellBoxes(room), doorBox = { lo: [room.openings[0].p0[0], room.y0, 0], hi: [room.openings[0].p1[0], room.iy0, 2.05] };
  const closed = [...boxes, doorBox];
  const bake = (g) => { // g is in runtime coordinates; convert to plan for the ray test
    const p = g.attributes.position, n = g.attributes.normal, P = [], N = [];
    // Light changes slowly across a room, so points 8 cm apart that face the same way share one answer.
    const slot = new Map(), ref = new Int32Array(p.count);
    for (let i = 0; i < p.count; i++) {
      const X = p.getX(i), Y = -p.getZ(i), Z = p.getY(i), A = n.getX(i), B = -n.getZ(i), C = n.getY(i), key = `${Math.round(X * 12)},${Math.round(Y * 12)},${Math.round(Z * 12)},${Math.round(A * 2)},${Math.round(B * 2)},${Math.round(C * 2)}`;
      if (!slot.has(key)) { slot.set(key, P.length / 3); P.push(X, Y, Z); N.push(A, B, C); }
      ref[i] = slot.get(key);
    }
    const c = bakeOpenness(P, N, closed, roof, room), o = bakeOpenness(P, N, boxes, roof, room), a = new Float32Array(p.count * 2);
    for (let i = 0; i < p.count; i++) { a[i * 2] = c[ref[i]]; a[i * 2 + 1] = o[ref[i]]; }
    g.setAttribute('aBake', new THREE.BufferAttribute(a, 2));
    return g;
  };
  ctx.bake = bake;
  // ---- wall faces on a grid that respects every opening
  const faces = { in: [], out: [], reveal: [] };
  const lines = (from, to, cuts, step) => { const s = new Set([from, to, ...cuts.filter((c) => c > from && c < to)]); const base = [...s].sort((a, b) => a - b), out = [base[0]]; for (let i = 0; i + 1 < base.length; i++) { const n = Math.max(1, Math.ceil((base[i + 1] - base[i]) / step)); for (let k = 1; k <= n; k++) out.push(base[i] + ((base[i + 1] - base[i]) * k) / n); } return out; };
  const quad = (list, a, b, c, d) => list.push(a, b, c, a, c, d); // a, b, c, d counter-clockwise from the visible side
  const H = room.height;
  for (const e of room.edges) {
    const ops = room.openings.filter((o) => o.edge === e.i), inside = (s, z) => ops.some((o) => s > o.offset + 1e-6 && s < o.offset + o.width - 1e-6 && z > o.sill + 1e-6 && z < o.sill + o.height - 1e-6);
    const cutsS = ops.flatMap((o) => [o.offset, o.offset + o.width]), cutsZ = ops.flatMap((o) => [o.sill, o.sill + o.height]);
    const P = (s, off, z) => enu(e.a[0] + e.d[0] * s + e.n[0] * off, e.a[1] + e.d[1] * s + e.n[1] * off, z);
    for (const [off, z0, S0, S1, list, flip] of [[0, 0, 0, e.L, faces.in, true], [room.t, -room.foundation_depth, -room.t, e.L + room.t, faces.out, false]]) {
      const S = lines(S0, S1, cutsS, 0.25), Z = lines(z0, H, cutsZ.concat([0]), 0.25);
      for (let i = 0; i + 1 < S.length; i++) for (let j = 0; j + 1 < Z.length; j++) {
        if (inside((S[i] + S[i + 1]) / 2, (Z[j] + Z[j + 1]) / 2)) continue;
        const a = P(S[i], off, Z[j]), b = P(S[i + 1], off, Z[j]), c = P(S[i + 1], off, Z[j + 1]), d = P(S[i], off, Z[j + 1]);
        if (flip) quad(list, b, a, d, c); else quad(list, a, b, c, d);
      }
    }
    for (const o of ops) { // reveals
      const s0 = o.offset, s1 = s0 + o.width, z0 = o.sill, z1 = z0 + o.height, t = room.t;
      quad(faces.reveal, P(s0, 0, z0), P(s0, t, z0), P(s0, t, z1), P(s0, 0, z1));
      quad(faces.reveal, P(s1, t, z0), P(s1, 0, z0), P(s1, 0, z1), P(s1, t, z1));
      quad(faces.reveal, P(s0, 0, z1), P(s0, t, z1), P(s1, t, z1), P(s1, 0, z1));
      quad(faces.reveal, P(s0, t, z0), P(s0, 0, z0), P(s1, 0, z0), P(s1, t, z0));
    }
  }
  // Gable triangles above the wall plate.
  for (const [x, s] of [[room.x0, -1], [room.x1, 1]]) {
    const n = 14, Ys = Array.from({ length: n + 1 }, (_, i) => room.y0 + ((room.y1 - room.y0) * i) / n);
    for (let i = 0; i < n; i++) { const a = enu(x, Ys[i], H), b = enu(x, Ys[i + 1], H), c = enu(x, Ys[i + 1], Math.max(H, roof.at(x, Ys[i + 1]) - 0.06)), d = enu(x, Ys[i], Math.max(H, roof.at(x, Ys[i]) - 0.06)); if (s > 0) quad(faces.out, a, b, c, d); else quad(faces.out, b, a, d, c); const ix = x - s * room.t; const a2 = enu(ix, Ys[i], H), b2 = enu(ix, Ys[i + 1], H), c2 = enu(ix, Ys[i + 1], Math.max(H, roof.at(x, Ys[i + 1]) - 0.06)), d2 = enu(ix, Ys[i], Math.max(H, roof.at(x, Ys[i]) - 0.06)); if (s > 0) quad(faces.in, b2, a2, d2, c2); else quad(faces.in, a2, b2, c2, d2); }
  }
  const mesh = (list, color, mat, name, doBake, paint = null) => {
    const g = new THREE.BufferGeometry().setFromPoints(list); g.computeVertexNormals();
    const p = g.attributes.position, uv = new Float32Array(p.count * 2), nn = g.attributes.normal;
    for (let i = 0; i < p.count; i++) { const ax = Math.abs(nn.getX(i)) > 0.5; uv[i * 2] = (ax ? p.getZ(i) : p.getX(i)) * 0.4; uv[i * 2 + 1] = p.getY(i) * 0.4; }
    g.setAttribute('uv', new THREE.BufferAttribute(uv, 2)); tint(g, color);
    if (paint) { const c = g.attributes.color; for (let i = 0; i < p.count; i++) { const k = paint(p.getX(i), p.getY(i), p.getZ(i)); c.setXYZ(i, c.getX(i) * k[0], c.getY(i) * k[1], c.getZ(i) * k[2]); } }
    if (doBake) bake(g);
    const o = new THREE.Mesh(g, mat); o.name = name; o.castShadow = o.receiveShadow = true; shell.add(o); return o;
  };
  const inPl = surface({ map: tex.plaster, roughness: 0.95, inside: 1, bake: true }), outPl = surface({ map: tex.plaster, roughness: 0.95, bake: true });
  mesh(faces.in, pal('cream').lerp(pal('apricot'), 0.18), inPl, 'walls:inside', true);
  // Weather: damp earth color climbs the first half meter, rain shade under the eaves comes from the bake.
  mesh(faces.out, pal('ivory'), outPl, 'walls:outside', true, (x, y, z) => { const damp = 1 - clamp((y + 0.1) / 0.75), n = tex.soft(x * 0.3 + 5, z * 0.3 + y * 0.2 + 5), k = damp * (0.35 + 0.65 * n); return [1 - 0.22 * k, 1 - 0.24 * k, 1 - 0.34 * k]; });
  mesh(faces.reveal, pal('ivory'), outPl, 'walls:reveals', true);

  // ---- carpentry
  const W = new Parts({ ...ctx, material: ctx.materialIn }, 'joinery-inside'), X = new Parts({ ...ctx, material: ctx.materialOut }, 'joinery-outside');
  const oak = pal('oak'), walnut = pal('walnut'), honey = pal('honey'), teal = pal('teal');
  // floor boards
  for (let y = room.iy0, i = 0; y < room.iy1 - 1e-6; i++) { const w = Math.min(0.175, room.iy1 - y); let x = room.ix0 - (i % 2) * 0.9; while (x < room.ix1) { const a = Math.max(x, room.ix0), b = Math.min(x + 1.8 + 0.5 * rnd(), room.ix1); if (b - a > 0.05) { const g = new THREE.BoxGeometry(b - a - 0.004, 0.03, w - 0.005, Math.max(1, Math.round((b - a) / 0.3)), 1, 1); W.add('wood', grainUV(g.toNonIndexed(), [b - a, 0.03, w], 0.6, rnd()), honey.clone().lerp(oak, 0.25 + 0.35 * rnd()), xf({ x: (a + b) / 2, y: -0.015, z: -(y + w / 2) }), 0.05); } x = b; } y += w; }
  // wainscot and rail
  for (const e of room.edges) {
    const ops = room.openings.filter((o) => o.edge === e.i && o.sill < 0.9), yaw = Math.atan2(e.d[1], e.d[0]);
    const blocked = (s) => ops.some((o) => s > o.offset - 0.06 && s < o.offset + o.width + 0.06);
    const n = Math.round(e.L / 0.145), w = e.L / n;
    for (let i = 0; i < n; i++) { const s = (i + 0.5) * w; if (blocked(s)) continue; const q = [e.a[0] + e.d[0] * s - e.n[0] * 0.012, e.a[1] + e.d[1] * s - e.n[1] * 0.012]; W.box('wood', honey.clone().lerp(oak, 0.15 + 0.2 * rnd()), w - 0.008, 0.86, 0.024, { x: q[0], y: 0.43, z: -q[1], ry: yaw }, { r: 0.006 }); }
    let run = null; const flush = (s1) => { if (run === null) return; const s = (run + s1) / 2, L = s1 - run, q = [e.a[0] + e.d[0] * s - e.n[0] * 0.02, e.a[1] + e.d[1] * s - e.n[1] * 0.02]; W.box('wood', oak, L, 0.05, 0.05, { x: q[0], y: 0.885, z: -q[1], ry: yaw }); W.box('wood', walnut, L, 0.11, 0.032, { x: q[0], y: 0.055, z: -q[1], ry: yaw }); run = null; };
    for (let i = 0; i <= 60; i++) { const s = (e.L * i) / 60; if (blocked(s) || i === 60) flush(s); else if (run === null) run = s; }
  }
  // corner posts, plates, lintels, sills
  for (const [x, y] of [[room.x0, room.y0], [room.x1, room.y0], [room.x0, room.y1], [room.x1, room.y1]]) X.box('wood', walnut, 0.2, H + 0.28, 0.2, { x: x - Math.sign(x) * 0.07, y: H / 2 - 0.1, z: -(y - Math.sign(y) * 0.07) }, { r: 0.02 });
  for (const y of [room.y0, room.y1]) X.box('wood', walnut, room.x1 - room.x0 + 0.24, 0.16, 0.14, { x: 0, y: H - 0.12, z: -(y - Math.sign(y) * 0.02) }, { r: 0.015 });
  for (const x of [room.x0, room.x1]) { X.box('wood', walnut, 0.14, 0.16, room.y1 - room.y0 + 0.1, { x: x - Math.sign(x) * 0.02, y: H - 0.10, z: 0 }, { r: 0.015 }); X.box('wood', walnut, 0.12, 1.75, 0.14, { x: x + Math.sign(x) * 0.0, y: H + 0.82, z: 0 }, { r: 0.015 }); for (const s of [-1, 1]) X.box('wood', walnut, 0.10, 1.35, 0.11, { x, y: H + 0.60, z: s * 0.86, rx: -s * 0.62 }, { r: 0.012 }); }
  for (const o of room.openings) {
    const e = o.e, yaw = Math.atan2(e.d[1], e.d[0]), top = o.sill + o.height, at = (s, off) => [e.a[0] + e.d[0] * s + e.n[0] * off, e.a[1] + e.d[1] * s + e.n[1] * off], mid = o.offset + o.width / 2;
    const put = (B, kind, c, w, h, d, s, off, z, extra = {}, opt = {}) => { const q = at(s, off); B.box(kind, c, w, h, d, { x: q[0], y: z, z: -q[1], ry: yaw, ...extra }, opt); };
    put(X, 'wood', oak, o.width + 0.34, 0.15, 0.10, mid, room.t + 0.02, top + 0.075); put(W, 'wood', oak, o.width + 0.24, 0.11, 0.05, mid, -0.02, top + 0.055);
    for (const s of [-1, 1]) { put(X, 'wood', oak, 0.11, o.height, 0.07, mid + s * (o.width / 2 + 0.055), room.t + 0.012, o.sill + o.height / 2); put(W, 'wood', oak, 0.09, o.height, 0.04, mid + s * (o.width / 2 + 0.045), -0.016, o.sill + o.height / 2); }
    if (o.kind === 'window') {
      put(X, 'wood', oak, o.width + 0.30, 0.07, 0.20, mid, room.t + 0.05, o.sill - 0.03); put(W, 'wood', oak, o.width + 0.22, 0.05, 0.16, mid, -0.06, o.sill - 0.02);
      const open = o.id === 'east-window';
      // Frame and panes. The east window stands open: that is where the wind comes in.
      const leaves = o.width > 1 ? 2 : 1, lw = o.width / leaves;
      for (let k = 0; k < leaves; k++) {
        const hingeS = o.offset + (k === 0 ? 0.02 : o.width - 0.02), dir = k === 0 ? 1 : -1, hinge = at(hingeS, open ? room.t * 0.95 : room.t * 0.55), swing = open ? -dir * (k === 0 ? 2.9 : 2.2) : 0;
        const F = new Parts({ ...ctx, material: ctx.materialOut }, `${o.id}-leaf${k}`), hw = lw - 0.03;
        for (const [a, b, w, h] of [[hw / 2, 0.03, hw, 0.06], [hw / 2, o.height - 0.03, hw, 0.06], [0.03, o.height / 2, 0.06, o.height], [hw - 0.03, o.height / 2, 0.06, o.height], [hw / 2, o.height / 2, 0.03, o.height], [hw / 2, o.height * 0.55, hw, 0.03]]) F.box('wood', teal, w, h, 0.035, { x: dir * a, y: b, z: 0 }, { r: 0.006 });
        F.box('glass', '#bcd3dc', hw - 0.08, o.height - 0.08, 0.006, { x: (dir * hw) / 2, y: o.height / 2, z: 0 }, { r: 0 });
        const leaf = F.build(); leaf.position.copy(enu(hinge[0], hinge[1], o.sill)); leaf.rotation.y = yaw + swing; leaf.name = `${o.id}-leaf${k}`; shell.add(leaf);
      }
      if (o.id === 'south-window') for (const s of [-1, 1]) { // shutters with a kite cut
        const sw = 0.5, cx = mid + s * (o.width / 2 + 0.13 + sw / 2), k = 0.07;
        const q = at(cx, room.t + 0.035); X.slab('wood', teal, [[-sw / 2, 0], [sw / 2, 0], [sw / 2, o.height], [-sw / 2, o.height]], 0.03, { x: q[0], y: o.sill, z: -q[1], ry: yaw }, { holes: [[[0, o.height * 0.62], [k, o.height * 0.72], [0, o.height * 0.86], [-k, o.height * 0.72]]] });
        for (const zz of [0.16, o.height - 0.14]) put(X, 'wood', pal('deep_teal'), sw, 0.07, 0.02, cx, room.t + 0.06, o.sill + zz);
      }
    }
  }
  // plinth stones
  for (const e of room.edges) { const horiz = Math.abs(e.d[0]) > 0.5; let s = -room.t - 0.02; const end = e.L + room.t + 0.02, yaw = Math.atan2(e.d[1], e.d[0]); while (s < end - 0.02) { const L = Math.min(0.26 + 0.24 * rnd(), end - s), mids = s + L / 2, door = room.openings.find((o) => o.edge === e.i && o.sill === 0 && mids > o.offset - 0.04 && mids < o.offset + o.width + 0.04); if (!door) { const h = 0.46 + 0.10 * rnd(), q = [e.a[0] + e.d[0] * mids + e.n[0] * (room.t + 0.01), e.a[1] + e.d[1] * mids + e.n[1] * (room.t + 0.01)]; X.box('stone', pal('stone').lerp(pal('stone_dark'), 0.5 * rnd()).lerp(pal('apricot'), 0.15 * rnd()), L - 0.014, h, 0.12 + 0.03 * rnd(), { x: q[0], y: h / 2 - 0.26, z: -q[1], ry: yaw }, { r: 0.03, jitter: 0.07 }); } s += L; void horiz; } }
  // rafters, collar beams, ridge
  for (const x of [-1.8, 0, 1.8]) { W.box('wood', walnut, 0.13, 0.15, room.iy1 - room.iy0, { x, y: H + 0.02, z: 0 }, { r: 0.015 }); for (const s of [-1, 1]) { const L = Math.hypot(room.y1, room.y1 * roof.tan); W.box('wood', walnut, 0.11, 0.13, L, { x, y: (roof.z(0) + roof.z(room.y1)) / 2 - 0.27 + roof.sag(x, 0.5), z: (s * room.y1) / 2, rx: s * Math.atan(roof.tan) }, { r: 0.012 }); } W.box('wood', walnut, 0.10, roof.z(0) - H - 0.45, 0.10, { x, y: (roof.z(0) + H) / 2 - 0.16, z: 0 }); }
  W.box('wood', walnut, room.ix1 - room.ix0, 0.15, 0.12, { x: 0, y: roof.z(0) - 0.40, z: 0 });
  // roof underside: sarking boards
  for (const s of [-1, 1]) { const rows = 14; for (let i = 0; i < rows; i++) { const y0 = (room.y1 * i) / rows, y1 = (room.y1 * (i + 1)) / rows, ym = (y0 + y1) / 2, L = Math.hypot(y1 - y0, (y1 - y0) * roof.tan); const g = new THREE.BoxGeometry(room.ix1 - room.ix0 + 0.1, 0.02, L - 0.006, 10, 1, 1); { const p = g.attributes.position; for (let q = 0; q < p.count; q++) p.setY(q, p.getY(q) + roof.sag(p.getX(q), ym)); } W.add('wood', grainUV(g.toNonIndexed(), [5, 0.02, L], 0.6, rnd()), honey.clone().lerp(oak, 0.5 + 0.3 * rnd()), xf({ x: 0, y: roof.z(ym) - 0.12, z: -s * ym, rx: -s * Math.atan(roof.tan) }), 0.05); } }
  const inside = W.build(); inside.traverse((o) => { if (o.isMesh) bake(o.geometry); }); shell.add(inside);
  shell.add(X.build());

  // ---- roof
  const deck = new Parts({ ...ctx, material: ctx.materialOut }, 'roof-deck');
  const slope = Math.hypot(roof.Y, roof.Y * roof.tan), ang = Math.atan(roof.tan);
  for (const s of [-1, 1]) {
    const g = new THREE.BoxGeometry(roof.X1 - roof.X0, 0.07, slope, 20, 1, 8); g.applyMatrix4(xf({ x: (roof.X0 + roof.X1) / 2, y: 0, z: 0 }));
    const p = g.attributes.position; for (let i = 0; i < p.count; i++) { const yy = roof.Y * (0.5 + p.getZ(i) / slope), x = p.getX(i); p.setXYZ(i, x, roof.at(x, yy) - 0.02 + p.getY(i) * Math.cos(ang), s * yy + s * p.getY(i) * Math.sin(ang)); }
    if (s < 0) { const id = g.index; for (let i = 0; i < id.count; i += 3) { const a = id.getX(i); id.setX(i, id.getX(i + 1)); id.setX(i + 1, a); } }
    g.computeVertexNormals(); deck.add('wood', g, walnut);
    for (const x of [roof.X0 + 0.04, roof.X1 - 0.04]) for (let k = 0; k < 6; k++) { const y0 = (roof.Y * k) / 6, y1 = (roof.Y * (k + 1)) / 6, ym = (y0 + y1) / 2; deck.box('wood', oak, 0.075, 0.26, (slope / 6) * 1.02, { x, y: roof.at(x, ym) - 0.02, z: s * ym, rx: s * ang }, { r: 0.012, jitter: 0.02 }); }
    const n = 12; for (let k = 0; k < n; k++) { const x0 = mix(roof.X0, roof.X1, k / n), x1 = mix(roof.X0, roof.X1, (k + 1) / n), xm = (x0 + x1) / 2; deck.box('wood', oak, x1 - x0 + 0.02, 0.13, 0.05, { x: xm, y: roof.at(xm, roof.Y) - 0.06, z: s * (roof.Y - 0.01) }, { r: 0.008, jitter: 0.02 }); }
  }
  lid.add(deck.build());
  // Shingles: one instanced draw.
  const sh = (() => { const s = new THREE.Shape(); s.moveTo(-0.15, 0); s.lineTo(-0.15, -0.26); s.quadraticCurveTo(-0.13, -0.36, 0, -0.375); s.quadraticCurveTo(0.13, -0.36, 0.15, -0.26); s.lineTo(0.15, 0); s.closePath(); const g = new THREE.ExtrudeGeometry(s, { depth: 0.032, bevelEnabled: false, curveSegments: 3 }); tint(g, '#ffffff'); return g; })();
  const list = [], rows = Math.ceil(slope / 0.235), r2 = stream(seed, 'shingles');
  for (const s of [-1, 1]) for (let j = 0; j < rows; j++) { const f = (j + 0.0) / rows, yy = roof.Y * (1 - f), cols = Math.round((roof.X1 - roof.X0) / 0.275); for (let i = -1; i <= cols; i++) { const x = roof.X0 + (i + (j % 2 ? 0.5 : 0)) * 0.275 + 0.14 + (r2() - 0.5) * 0.02; if (x < roof.X0 + 0.02 || x > roof.X1 - 0.02) continue; list.push({ x, yy: yy - 0.02, s, f, k: r2(), t: r2(), m: r2() }); } }
  const shm = new THREE.InstancedMesh(sh, surface({ map: tex.wood, roughness: 0.82 }), list.length), M = new THREE.Matrix4(), E = new THREE.Euler(0, 0, 0, 'YXZ'), Q = new THREE.Quaternion(), base = pal('slate'), dark = pal('slate_dark'), moss = pal('moss'), pale = col('#8d94ac');
  list.forEach((o, i) => {
    // Shape lies in x, y with the tip at -y: tip points down the slope.
    const topY = o.yy - 0.0, zc = roof.at(o.x, Math.max(0, topY - 0.235)) + 0.035;
    E.set(-Math.PI / 2 + ang + 0.055 + (o.t - 0.5) * 0.03, o.s > 0 ? 0 : Math.PI, (o.k - 0.5) * 0.05, 'YXZ'); Q.setFromEuler(E);
    M.compose(new THREE.Vector3(o.x, zc, o.s * Math.max(0, topY - 0.235)), Q, new THREE.Vector3(0.96 + 0.08 * o.k, 1, 1)); shm.setMatrixAt(i, M);
    const c = base.clone().lerp(dark, 0.75 * o.k).lerp(pale, 0.35 * o.t * o.t); const mo = Math.max(0, 1 - o.f * 2.4) * 0.5 + (o.s < 0 ? 0.25 : 0); if (o.m < mo) c.lerp(moss, 0.35 + 0.3 * o.k); shm.setColorAt(i, c);
  });
  shm.name = 'shingles'; shm.castShadow = shm.receiveShadow = true; lid.add(shm);
  const cap = new Parts({ ...ctx, material: ctx.materialOut }, 'ridge'); for (let i = 0; i < 18; i++) { const x = mix(roof.X0 + 0.1, roof.X1 - 0.1, (i + 0.5) / 18); cap.cyl('wood', base.clone().lerp(dark, 0.5 * rnd()), 0.12, 0.12, (roof.X1 - roof.X0) / 18 + 0.03, { x, y: roof.at(x, 0) + 0.015, z: 0, rz: Math.PI / 2 }, { seg: 8 }); }
  // Chimney: courses of stone, a lip, two pots.
  const [cx, cy] = room.extras.chimney, baseZ = roof.at(cx, cy) - 0.35, topZ = roof.ridge + 0.62, courses = Math.round((topZ - baseZ) / 0.17);
  for (let k = 0; k < courses; k++) for (let i = 0; i < 4; i++) { const a = (i * Math.PI) / 2 + (k % 2) * 0.0, w = 0.36 + 0.03 * rnd(); cap.box('stone', pal('stone').lerp(pal('apricot'), 0.35 * rnd()).lerp(pal('stone_dark'), 0.35 * rnd()), w, 0.16, 0.2, { x: cx + Math.sin(a) * 0.19, y: baseZ + 0.085 + k * 0.17, z: -cy + Math.cos(a) * 0.19, ry: a }, { r: 0.025, jitter: 0.06 }); }
  cap.box('stone', pal('stone_dark'), 0.74, 0.09, 0.74, { x: cx, y: topZ + 0.03, z: -cy }, { r: 0.025 });
  cap.cyl('stone', pal('apricot').lerp(pal('oak'), 0.3), 0.10, 0.14, 0.30, { x: cx, y: topZ + 0.22, z: -cy });
  lid.add(cap.build());
  ctx.chimneyTop = enu(cx, cy, topZ + 0.4);

  // ---- door leaf
  const od = room.openings.find((o) => o.kind === 'door'), D = new Parts({ ...ctx, material: ctx.materialMove }, 'door'), w = od.width - 0.02, h = od.height - 0.02, planks = 6;
  for (let i = 0; i < planks; i++) D.box('wood', teal.clone().lerp(pal('deep_teal'), 0.25 * rnd()), w / planks - 0.006, h, 0.045, { x: (i + 0.5) * (w / planks), y: h / 2, z: 0 }, { r: 0.008 });
  for (const y of [0.28, h - 0.36]) for (const s of [-1, 1]) D.box('wood', pal('deep_teal'), w - 0.06, 0.14, 0.03, { x: w / 2, y, z: s * 0.032 }, { r: 0.008 });
  for (const s of [-1, 1]) { D.slab('wood', pal('mustard'), [[0, -0.21], [0.16, 0], [0, 0.21], [-0.16, 0]], 0.02, { x: w / 2, y: 1.42, z: s * 0.03 }, { holes: [[[0, -0.165], [0.125, 0], [0, 0.165], [-0.125, 0]]] }); D.ball('metal', pal('mustard'), 0.035, { x: w - 0.11, y: 0.98, z: s * 0.07 }); D.cyl('metal', pal('mustard'), 0.012, 0.012, 0.05, { x: w - 0.11, y: 0.98, z: s * 0.045, rx: Math.PI / 2 }); for (const y of [0.28, h - 0.36]) D.box('metal', pal('iron'), 0.34, 0.05, 0.012, { x: 0.18, y, z: s * 0.052 }, { r: 0.003 }); }
  for (const [c, pts] of [['mustard', [[0, 0], [0.125, 0], [0, 0.165]]], ['ivory', [[0, 0], [0, 0.165], [-0.125, 0]]], ['teal', [[0, 0], [-0.125, 0], [0, -0.165]]], ['apricot', [[0, 0], [0, -0.165], [0.125, 0]]]]) D.slab('glow', pal(c).lerp(col('#ffffff'), 0.2), pts, 0.052, { x: w / 2, y: 1.42, z: 0 }, { bevel: 0 });
  const door = D.build(); door.name = 'front-door'; door.position.copy(enu(od.p0[0] + 0.01, (room.iy0 + room.y0) / 2, 0.012)); shell.add(door);
  // Frame stop and threshold
  const th = new Parts({ ...ctx, material: ctx.materialOut }, 'threshold'); th.box('wood', oak, od.width + 0.06, 0.03, room.t + 0.06, { x: od.mid[0], y: -0.012, z: -(room.iy0 + room.y0) / 2 }); shell.add(th.build());
  return { group, shell, lid, roof, door, swing: (od.swing_deg * Math.PI) / 180, boxes };
}

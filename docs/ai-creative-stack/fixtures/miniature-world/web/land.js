// The ground, from the manifest's tiles: one height function for the mesh, the walkers and every snapped object.
import { THREE, enu, clamp, mix, smooth, stream, col, surface } from './kit.js';
import { mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js';
import { along } from '../world/terrain.mjs';
import { sampler } from './plan.mjs';

export { sampler };
import { applyWind } from '../../../kit/treeforge/lib/three-tree.mjs';

export function buildLand(ctx) {
  const { manifest: m, tex, seed } = ctx, T = m.terrain, ground = sampler(T);
  const pal = (k) => col(m.palette[k]);
  const painted = m.paths.filter((p) => p.extras?.painted !== false && p.points);
  const room = ctx.room;
  const n2 = (x, y, f, o = 0) => tex.soft((x * f + o) % 1 + 1, (y * f + o * 1.7) % 1 + 1);
  const pathDist = (x, y) => Math.min(...painted.map((p) => along(p.points, x, y).d - p.width / 2));
  const houseDist = (x, y) => { const dx = Math.max(room.x0 - x, 0, x - room.x1), dy = Math.max(room.y0 - y, 0, y - room.y1); return Math.hypot(dx, dy); };
  const sage = pal('sage'), moss = pal('moss'), straw = pal('straw'), dirt = pal('path'), rock = pal('stone');
  /** Grass color without the path: what blades and ground share. */
  const grassColor = (x, y) => {
    const a = n2(x, y, 0.043), b = n2(x, y, 0.13, 0.31), e = 0.5, gx = ((ground(x + e, y) ?? 0) - (ground(x - e, y) ?? 0)) / (2 * e), gy = ((ground(x, y + e) ?? 0) - (ground(x, y - e) ?? 0)) / (2 * e);
    const steep = smooth(0.24, 0.55, Math.hypot(gx, gy));
    const c = sage.clone().lerp(moss, clamp(0.15 + 0.65 * smooth(0.45, 0.8, b) + 0.25 * steep)).lerp(straw, 0.75 * smooth(0.52, 0.82, a) * (1 - 0.5 * steep));
    return c;
  };
  const groundColor = (x, y) => {
    const c = grassColor(x, y), d = pathDist(x, y) + 0.30 * (n2(x, y, 0.19, 0.6) - 0.5);
    c.multiplyScalar(0.80);
    c.lerp(dirt.clone().multiplyScalar(0.92), 0.95 * (1 - smooth(-0.18, 0.22, d)));
    const h = houseDist(x, y);
    c.lerp(dirt.clone().multiplyScalar(0.78), 0.55 * (1 - smooth(0.05, 0.55, h)));
    const occl = 1 - 0.32 * (1 - smooth(0.0, 0.8, h));
    return c.multiplyScalar(occl);
  };
  const group = new THREE.Group(); group.name = 'hill';
  const mat = surface({ map: tex.ground, roughness: 1 });
  for (const t of T.tiles) {
    const [nx, ny] = t.size, pos = [], nor = [], uv = [], colr = [], idx = [];
    for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
      const x = t.origin[0] + i * t.spacing[0], y = t.origin[1] + j * t.spacing[1], z = (t.heights[j][i] - (T.z_reference ?? 0)) * (T.vertical_exaggeration ?? 1);
      pos.push(x, z, -y);
      const e = t.spacing[0], g = (a, b) => ground(a, b) ?? z, nv = new THREE.Vector3(-(g(x + e, y) - g(x - e, y)) / (2 * e), 1, (g(x, y + e) - g(x, y - e)) / (2 * e)).normalize();
      nor.push(nv.x, nv.y, nv.z); uv.push(x * 0.32, y * 0.32);
      const c = groundColor(x, y); colr.push(c.r, c.g, c.b);
    }
    for (let j = 0; j + 1 < ny; j++) for (let i = 0; i + 1 < nx; i++) { const a = j * nx + i, b = a + 1, c = a + nx, d = c + 1; idx.push(a, b, c, b, d, c); }
    const g = new THREE.BufferGeometry();
    for (const [k, v, n] of [['position', pos, 3], ['normal', nor, 3], ['uv', uv, 2], ['color', colr, 3]]) g.setAttribute(k, new THREE.Float32BufferAttribute(v, n));
    g.setIndex(idx);
    const mesh = new THREE.Mesh(g, mat); mesh.name = `terrain:${t.id}`; mesh.receiveShadow = true; mesh.castShadow = true; group.add(mesh);
  }
  // A dark earth skirt under the outer edge, so the hill reads as a solid from any orbit height.
  {
    const x0 = Math.min(...T.tiles.map((t) => t.origin[0])), y0 = Math.min(...T.tiles.map((t) => t.origin[1])), x1 = Math.max(...T.tiles.map((t) => t.origin[0] + (t.size[0] - 1) * t.spacing[0])), y1 = Math.max(...T.tiles.map((t) => t.origin[1] + (t.size[1] - 1) * t.spacing[1]));
    const ring = [], step = T.tiles[0].spacing[0];
    for (let x = x0; x < x1; x += step) ring.push([x, y0]); for (let y = y0; y < y1; y += step) ring.push([x1, y]); for (let x = x1; x > x0; x -= step) ring.push([x, y1]); for (let y = y1; y > y0; y -= step) ring.push([x0, y]);
    const pos = [], cl = [], idx = [], d = col('#6f6250'), d2 = col('#4b4550');
    ring.forEach(([x, y]) => { const z = ground(clamp(x, x0, x1), clamp(y, y0, y1)); pos.push(x, z, -y, x, z - 5, -y); cl.push(d.r, d.g, d.b, d2.r, d2.g, d2.b); });
    const n = ring.length; for (let i = 0; i < n; i++) { const a = i * 2, b = ((i + 1) % n) * 2; idx.push(a, a + 1, b, b, a + 1, b + 1); }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(cl, 3)); g.setIndex(idx); g.computeVertexNormals(); g.setAttribute('uv', new THREE.Float32BufferAttribute(new Float32Array(pos.length / 3 * 2), 2));
    const skirt = new THREE.Mesh(g, surface({ roughness: 1, side: THREE.DoubleSide })); skirt.name = 'terrain:skirt'; group.add(skirt);
  }
  return { group, ground, pathDist, houseDist, grassColor, groundColor };
}

/** Instanced grass, flowers, pebbles and stepping stones. Each is one draw call. */
export function buildMeadow(ctx, land) {
  const { manifest: m, seed, wind, quality } = ctx, group = new THREE.Group(); group.name = 'meadow';
  const rnd = stream(seed, 'meadow'), P = m.paths.find((p) => p.id === 'garden-path');
  const blocked = (x, y, pad = 0.12) => land.pathDist(x, y) < pad * 0.4 || land.houseDist(x, y) < pad || (Math.abs(x + 1.55) < 0.95 && y < -2.2 && y > -3.2);
  // Grass: a tuft of tapered blades with normals up, so it shades like the ground it grows from.
  const tuft = (blades, hMax, spread) => {
    const pos = [], nor = [], cl = [], wd = [], uv = [], idx = [], r = stream(seed, `tuft${blades}`);
    for (let b = 0; b < blades; b++) {
      const a = r() * 6.283, q = spread * Math.sqrt(r()), bx = Math.cos(a) * q, bz = Math.sin(a) * q, yaw = r() * 6.283, h = hMax * (0.55 + 0.45 * r()), w = 0.012 + 0.010 * r(), lean = 0.10 + 0.22 * r(), ph = r();
      const cx = Math.cos(yaw), sz = Math.sin(yaw), lx = -sz * lean * h, lz = cx * lean * h, base = pos.length / 3;
      pos.push(bx - cx * w, 0, bz - sz * w, bx + cx * w, 0, bz + sz * w, bx - cx * w * 0.6 + lx * 0.35, h * 0.55, bz - sz * w * 0.6 + lz * 0.35, bx + cx * w * 0.6 + lx * 0.35, h * 0.55, bz + sz * w * 0.6 + lz * 0.35, bx + lx, h, bz + lz);
      for (let k = 0; k < 5; k++) { nor.push(0, 1, 0); uv.push(0, 0); const f = [0, 0, 0.55, 0.55, 1][k], v = 0.62 + 0.52 * f; cl.push(v, v, v * (1 - 0.06 * f), 1); wd.push(0, 0, f * f * 1.3, ph); }
      idx.push(base, base + 1, base + 3, base, base + 3, base + 2, base + 2, base + 3, base + 4);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
    g.setAttribute('color', new THREE.Float32BufferAttribute(cl, 4)); g.setAttribute('_wind', new THREE.Float32BufferAttribute(wd, 4)); g.setIndex(idx);
    return g;
  };
  const dummy = new THREE.Object3D();
  const scatter = (name, geo, mat, count, place, cast = false) => {
    const list = [];
    for (let tries = 0; tries < count * 12 && list.length < count; tries++) { const q = place(); if (q) list.push(q); }
    const im = new THREE.InstancedMesh(geo, mat, list.length); im.name = name;
    list.forEach((q, i) => { dummy.position.copy(q.p); dummy.rotation.set(q.rx || 0, q.ry || 0, q.rz || 0); dummy.scale.set(q.s, q.sy || q.s, q.sz || q.s); dummy.updateMatrix(); im.setMatrixAt(i, dummy.matrix); if (q.c) im.setColorAt(i, q.c); });
    im.receiveShadow = true; im.castShadow = cast; im.frustumCulled = false; group.add(im);
    return im;
  };
  const grassMat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 1, side: THREE.DoubleSide });
  applyWind(grassMat, wind, { height: 0.42, gain: 1, flipBack: false });
  const disc = () => { const a = rnd() * 6.283, r = 17.2 * Math.sqrt(rnd()); return [Math.cos(a) * r + 0.1, Math.sin(a) * r - 1]; };
  const Q = quality.grass;
  scatter('grass', tuft(6, 0.27, 0.16), grassMat, Math.round(10500 * Q), () => {
    const [x, y] = disc(), z = land.ground(x, y); if (z === null || blocked(x, y)) return null;
    const near = Math.min(1, smooth(0.1, 1.2, land.houseDist(x, y)) * 0.6 + 0.4) * Math.min(1, smooth(0, 0.7, land.pathDist(x, y)) * 0.6 + 0.4);
    const s = (0.62 + 0.65 * rnd()) * near, k = 0.92 + 0.22 * rnd();
    return { p: enu(x, y, z - 0.015), ry: rnd() * 6.283, s, c: land.grassColor(x, y).multiplyScalar(k * 1.08) };
  });
  scatter('tall-grass', tuft(5, 0.62, 0.10), grassMat, Math.round(620 * Q), () => {
    const [x, y] = disc(), z = land.ground(x, y); if (z === null || blocked(x, y, 0.6) || land.houseDist(x, y) < 1.1) return null;
    if (rnd() > 0.25 + 0.75 * smooth(5, 11, Math.hypot(x, y + 0.5))) return null;
    return { p: enu(x, y, z - 0.02), ry: rnd() * 6.283, s: 0.7 + 0.5 * rnd(), c: land.grassColor(x, y).lerp(col(m.palette.straw), 0.45).multiplyScalar(1.05) };
  });
  // Flowers: a stem, five petals and a heart. White and pale gold only: red is spoken for.
  const flower = (() => {
    const pos = [], nor = [], cl = [], wd = [], uv = [], idx = [], H = 0.24;
    const put = (x, y, z, c, f) => { pos.push(x, y, z); nor.push(0, 1, 0); uv.push(0, 0); cl.push(c[0], c[1], c[2], 1); wd.push(0, 0, f * f, 0.3); return pos.length / 3 - 1; };
    const g = [0.28, 0.36, 0.16]; const a = put(-0.006, 0, 0, g, 0), b = put(0.006, 0, 0, g, 0), c = put(0, H, 0, g, 1); idx.push(a, b, c);
    for (let k = 0; k < 6; k++) { const t = (k / 6) * 6.283, r = 0.044, w = 0.36; const o = put(0, H, 0, [1, 1, 1], 1), p = put(Math.cos(t - w) * r, H + 0.012, Math.sin(t - w) * r, [1, 1, 1], 1), q = put(Math.cos(t) * r * 1.25, H + 0.016, Math.sin(t) * r * 1.25, [1, 1, 1], 1), s = put(Math.cos(t + w) * r, H + 0.012, Math.sin(t + w) * r, [1, 1, 1], 1); idx.push(o, q, p, o, s, q); }
    const y = [0.92, 0.66, 0.16], cc = put(0, H + 0.02, 0, y, 1); for (let k = 0; k < 5; k++) { const t = (k / 5) * 6.283, u = ((k + 1) / 5) * 6.283; idx.push(cc, put(Math.cos(u) * 0.016, H + 0.012, Math.sin(u) * 0.016, y, 1), put(Math.cos(t) * 0.016, H + 0.012, Math.sin(t) * 0.016, y, 1)); }
    const G = new THREE.BufferGeometry(); for (const [k, v, n] of [['position', pos, 3], ['normal', nor, 3], ['uv', uv, 2], ['color', cl, 4], ['_wind', wd, 4]]) G.setAttribute(k, new THREE.Float32BufferAttribute(v, n)); G.setIndex(idx); return G;
  })();
  const tones = ['#fbf6ea', '#f7e3b0', '#cfd3ee', '#f4efe4'].map(col);
  const clumps = Array.from({ length: 26 }, () => disc());
  scatter('flowers', flower, grassMat, Math.round(300 * Q), () => {
    const c = clumps[Math.floor(rnd() * clumps.length)], x = c[0] + (rnd() - 0.5) * 1.7, y = c[1] + (rnd() - 0.5) * 1.7, z = land.ground(x, y); if (z === null || blocked(x, y, 0.3)) return null;
    return { p: enu(x, y, z - 0.01), ry: rnd() * 6.283, rx: (rnd() - 0.5) * 0.3, s: 0.8 + 0.6 * rnd(), c: tones[Math.floor(rnd() * tones.length)] };
  });
  // Stepping stones along the path: flattened, slightly sunk, never two alike.
  const stone = new THREE.IcosahedronGeometry(1, 1); { const p = stone.attributes.position, r = stream(seed, 'stone'); const key = new Map(); for (let i = 0; i < p.count; i++) { const k = [p.getX(i), p.getY(i), p.getZ(i)].map((v) => v.toFixed(3)).join(); if (!key.has(k)) key.set(k, 0.86 + 0.24 * r()); const f = key.get(k); p.setXYZ(i, p.getX(i) * f, p.getY(i) * f, p.getZ(i) * f); } stone.computeVertexNormals(); const c = new Float32Array(p.count * 3).fill(1); stone.setAttribute('color', new THREE.BufferAttribute(c, 3)); }
  const stoneMat = surface({ map: ctx.tex.stone, roughness: 0.95, flat: true });
  const rock = new THREE.IcosahedronGeometry(1, 3); { const p = rock.attributes.position, N3 = (x, y, z) => Math.sin(x * 2.1 + 1.3) * Math.cos(y * 2.7 + 0.4) + 0.6 * Math.sin(z * 3.3 + x * 1.9) + 0.35 * Math.sin(y * 5.1 + z * 4.2); for (let i = 0; i < p.count; i++) { const x = p.getX(i), y = p.getY(i), z = p.getZ(i), f = 1 + 0.11 * N3(x, y, z); p.setXYZ(i, x * f, y * f, z * f); } rock.deleteAttribute('normal'); rock.deleteAttribute('uv'); }
  const L = along(P.points, 0, 0).length, steps = Math.floor(L / 0.62), place = [];
  for (let i = 1; i < steps - 1; i++) { let s = (L * i) / steps, q = null; for (let k = 0; k + 1 < P.points.length; k++) { const [a, b] = [P.points[k], P.points[k + 1]], d = Math.hypot(b[0] - a[0], b[1] - a[1]); if (s <= d) { const f = s / d; q = [a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1]), Math.atan2(b[1] - a[1], b[0] - a[0])]; break; } s -= d; } if (q && !(q[1] > -3.2)) place.push(q); }
  let si = 0;
  scatter('stepping-stones', stone, stoneMat, place.length, () => {
    const q = place[si++]; if (!q) return null;
    const off = (si % 2 ? 1 : -1) * 0.10, x = q[0] - Math.sin(q[2]) * off + (rnd() - 0.5) * 0.08, y = q[1] + Math.cos(q[2]) * off + (rnd() - 0.5) * 0.08;
    const e = 0.25, gx = (land.ground(x + e, y) - land.ground(x - e, y)) / (2 * e), gy = (land.ground(x, y + e) - land.ground(x, y - e)) / (2 * e);
    return { p: enu(x, y, land.ground(x, y) - 0.012), ry: rnd() * 6.283, rx: -Math.atan(gy) * -1, rz: Math.atan(gx), s: 0.31 + 0.09 * rnd(), sy: 0.05, sz: 0.25 + 0.07 * rnd(), c: col(m.palette.stone).lerp(col(m.palette.apricot), 0.2 * rnd()).multiplyScalar(0.98 + 0.2 * rnd()) };
  });
  scatter('pebbles', stone, stoneMat, 46, () => {
    const s = P.points[Math.floor(rnd() * (P.points.length - 1))], x = s[0] + (rnd() - 0.5) * 3.2, y = s[1] + (rnd() - 0.5) * 3.2, z = land.ground(x, y); if (z === null || land.houseDist(x, y) < 0.2 || Math.abs(land.pathDist(x, y)) > 0.4) return null;
    const k = 0.03 + 0.05 * rnd(); return { p: enu(x, y, z), ry: rnd() * 6, s: k, sy: k * 0.6, c: col(m.palette.stone_dark).multiplyScalar(0.9 + 0.35 * rnd()) };
  });
  const rockG = mergeVertices(rock, 1e-3); rockG.computeVertexNormals(); { const c = col(m.palette.stone), mo = col(m.palette.moss), nr = rockG.attributes.normal, a = new Float32Array(nr.count * 3), uv = new Float32Array(nr.count * 2); for (let i = 0; i < nr.count; i++) { const k = c.clone().lerp(mo, 0.55 * smooth(0.55, 0.95, nr.getY(i) + 0.12 * Math.sin(i * 2.3))).multiplyScalar(0.78 + 0.22 * (nr.getY(i) * 0.5 + 0.5)); a[i * 3] = k.r; a[i * 3 + 1] = k.g; a[i * 3 + 2] = k.b; uv[i * 2] = nr.getX(i); uv[i * 2 + 1] = nr.getZ(i); } rockG.setAttribute('color', new THREE.BufferAttribute(a, 3)); rockG.setAttribute('uv', new THREE.BufferAttribute(uv, 2)); } const rockMat = surface({ map: ctx.tex.stone, roughness: 0.95 });
  for (const [x, y, s] of [[-7.4, -5.2, 0.34], [5.8, -4.6, 0.62], [6.5, -4.1, 0.34], [-5.6, -11.9, 0.4], [8.4, 1.0, 0.5], [-9.2, -1.6, 0.5], [2.6, -9.6, 0.5], [3.1, -9.2, 0.26], [-12.4, -5.2, 0.6]]) {
    const z = land.ground(x, y), b = new THREE.Mesh(rockG, rockMat);
    b.name = 'boulder'; b.position.copy(enu(x, y, z + s * 0.18)); b.scale.set(s * 1.15, s * 0.72, s); b.rotation.set(0.1, x * 3.1, 0.12); b.castShadow = b.receiveShadow = true; group.add(b);
  }
  return group;
}

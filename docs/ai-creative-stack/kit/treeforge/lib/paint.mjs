// Procedural textures: a 2x2 atlas of leaf sprigs with alpha, and a tileable bark with a normal map.
import { stream, hash32 } from './grow.mjs';

const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const mix = (a, b, f) => a + (b - a) * f;
const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };

function halfWidth(shape, t, serrate) {
  if (t <= 0 || t >= 1) return 0;
  let w;
  if (shape === 'lobed') w = 0.30 * Math.pow(Math.sin(Math.PI * Math.pow(t, 0.8)), 0.75) * (1 + 0.34 * Math.sin(t * 22 + 0.5));
  else if (shape === 'birch') w = 0.40 * Math.pow(Math.sin(Math.PI * Math.pow(t, 0.62)), 0.95) * (1 - 0.15 * t);
  else if (shape === 'needle') w = 0.030 * Math.pow(Math.sin(Math.PI * Math.pow(t, 0.7)), 0.5);
  else w = 0.34 * Math.pow(Math.sin(Math.PI * Math.pow(t, 0.78)), 0.9);
  if (serrate) w *= 1 + serrate * (((t * 11) % 1) - 0.5);
  return w;
}

/** Draw one leaf into float RGBA with 3x3 supersampling. */
function leaf(img, size, clip, base, dir, len, shape, serrate, pal, rnd) {
  const [bx, by] = base, nx = -dir[1], ny = dir[0];
  const tone = rnd(), curl = (rnd() - 0.5) * 0.35;
  const lit = rnd() < 0.5 ? 1 : -1;
  const x0 = Math.max(clip[0], Math.floor(bx - len)), x1 = Math.min(clip[2] - 1, Math.ceil(bx + len));
  const y0 = Math.max(clip[1], Math.floor(by - len)), y1 = Math.min(clip[3] - 1, Math.ceil(by + len));
  for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
    let hit = 0, r = 0, g = 0, b = 0;
    for (let sy = 0; sy < 3; sy++) for (let sx = 0; sx < 3; sx++) {
      const px = x + (sx + 0.5) / 3 - bx, py = y + (sy + 0.5) / 3 - by;
      const t = (px * dir[0] + py * dir[1]) / len; if (t <= 0 || t >= 1) continue;
      const q = (px * nx + py * ny) / len - curl * t * (1 - t), w = halfWidth(shape, t, serrate);
      if (Math.abs(q) > w) continue;
      const side = q * lit > 0 ? 0.16 : -0.08;
      const k = clamp(0.30 + 0.55 * tone + side + 0.22 * (t - 0.5));
      const c = k < 0.5 ? [0, 1, 2].map((i) => mix(pal.deep[i], pal.mid[i], k * 2)) : [0, 1, 2].map((i) => mix(pal.mid[i], pal.bright[i], k * 2 - 1));
      const rib = shape === 'needle' ? 0 : (1 - smooth(0.012, 0.030, Math.abs(q))) * (1 - t) * 0.75;
      r += mix(c[0], pal.rib[0], rib); g += mix(c[1], pal.rib[1], rib); b += mix(c[2], pal.rib[2], rib); hit++;
    }
    if (!hit) continue;
    const a = hit / 9, i = (y * size + x) * 4;
    img[i] = mix(img[i], r / hit, a); img[i + 1] = mix(img[i + 1], g / hit, a); img[i + 2] = mix(img[i + 2], b / hit, a);
    img[i + 3] = img[i + 3] + a * (1 - img[i + 3]);
  }
}

function stroke(img, size, clip, pts, w0, w1, color) {
  for (let k = 0; k + 1 < pts.length; k++) {
    const [ax, ay] = pts[k], [bx, by] = pts[k + 1], L = Math.hypot(bx - ax, by - ay) || 1;
    const n = Math.ceil(L * 2);
    for (let i = 0; i <= n; i++) {
      const f = i / n, x = mix(ax, bx, f), y = mix(ay, by, f), w = mix(w0, w1, (k + f) / (pts.length - 1));
      for (let yy = Math.floor(y - w - 1); yy <= y + w + 1; yy++) for (let xx = Math.floor(x - w - 1); xx <= x + w + 1; xx++) {
        if (xx < clip[0] || yy < clip[1] || xx >= clip[2] || yy >= clip[3]) continue;
        const a = clamp(w + 0.5 - Math.hypot(xx + 0.5 - x, yy + 0.5 - y)); if (a <= 0) continue;
        const j = (yy * size + xx) * 4;
        for (let c = 0; c < 3; c++) img[j + c] = mix(img[j + c], color[c], a);
        img[j + 3] = Math.max(img[j + 3], a);
      }
    }
  }
}

function blossom(img, size, clip, cx, cy, r, cols, rnd) {
  const spin = rnd() * 6.283, col = rnd() < 0.6 ? cols[0] : cols[1];
  for (let y = Math.floor(cy - r - 1); y <= cy + r + 1; y++) for (let x = Math.floor(cx - r - 1); x <= cx + r + 1; x++) {
    if (x < clip[0] || y < clip[1] || x >= clip[2] || y >= clip[3]) continue;
    const dx = x + 0.5 - cx, dy = y + 0.5 - cy, d = Math.hypot(dx, dy) / r, an = Math.atan2(dy, dx) + spin;
    const edge = 0.72 + 0.28 * Math.abs(Math.cos(an * 2.5)), a = clamp((edge - d) * r * 0.8); if (a <= 0) continue;
    const j = (y * size + x) * 4, core = 1 - smooth(0.12, 0.26, d), sh = 0.90 + 0.10 * d;
    for (let c = 0; c < 3; c++) img[j + c] = mix(img[j + c], mix(col[c] * sh, [232, 196, 92][c], core), a);
    img[j + 3] = Math.max(img[j + 3], a);
  }
}

export function paintLeaves(sp, seasonName, seed, size = 256) {
  const season = sp.seasons[seasonName], L = sp.leaf, pal = season.leaf;
  const img = new Float64Array(size * size * 4);
  if (!pal) return null;
  const rnd = stream(seed, 'leaf-atlas');
  const half = size / 2;
  for (let cell = 0; cell < 4; cell++) {
    const ox = (cell % 2) * half, oy = (cell >> 1) * half;
    const clip = [ox + 1, oy + 1, ox + half - 1, oy + half - 1];
    // Stem from the bottom center, gently curved.
    const bend = (rnd() - 0.5) * 0.35, pts = [];
    for (let i = 0; i <= 10; i++) { const f = i / 10; pts.push([ox + half * (0.5 + bend * f * f * 0.5), oy + half * (1 - 0.74 * f)]); }
    const needle = L.shape === 'needle';
    stroke(img, size, clip, pts, needle ? 1.5 : 1.3, 0.6, pal.deep.map((c, i) => mix(c, sp.bark.dark[i], 0.5)));
    const n = L.perSprig, flowers = cell === 3 && season.blossom;
    const at = (path, f) => { const k = Math.min(path.length - 2, Math.floor(f * (path.length - 1))), q = f * (path.length - 1) - k; return [mix(path[k][0], path[k + 1][0], q), mix(path[k][1], path[k + 1][1], q)]; };
    const place = (pos, ang, len, i) => {
      if (flowers && i % 5 > 1) { const r = half * (0.060 + 0.022 * rnd()); blossom(img, size, clip, pos[0] + Math.cos(ang) * len * 0.5, pos[1] + Math.sin(ang) * len * 0.5, r, season.blossom, rnd); } else leaf(img, size, clip, pos, [Math.cos(ang), Math.sin(ang)], len, L.shape, L.serrate, pal, rnd);
    };
    if (needle) {
      for (let i = 0; i < n; i++) for (const s of [1, -1]) { const f = 0.02 + 0.98 * (i / (n - 1)); place(at(pts, f), -Math.PI / 2 + s * (0.62 + rnd() * 0.35), half * (0.34 + 0.10 * rnd()), i); }
    } else {
      // Side shoots give the sprig a rounded outline with gaps of sky between the leaves.
      const shoots = [{ path: pts, from: 0.34, n: Math.round(n * 0.44) }];
      for (let k = 0; k < 4; k++) {
        const f = 0.16 + 0.17 * k + 0.05 * rnd(), o = at(pts, f), s = k % 2 ? 1 : -1, ang = -Math.PI / 2 + s * (0.75 + 0.35 * rnd()), len = half * (0.43 - 0.05 * k + 0.05 * rnd());
        const path = []; for (let i = 0; i <= 5; i++) { const g = i / 5, a2 = ang - s * 0.45 * g; path.push([o[0] + Math.cos(a2) * len * g, o[1] + Math.sin(a2) * len * g]); }
        stroke(img, size, clip, path, 0.9, 0.5, pal.deep.map((c, i) => mix(c, sp.bark.dark[i], 0.5)));
        shoots.push({ path, from: 0.30, n: Math.round(n * 0.16) + (k % 2) });
      }
      let i = 0;
      for (const sh of shoots) for (let j = 0; j < sh.n; j++) {
        const f = sh.n < 2 ? 1 : sh.from + (1 - sh.from) * (j / (sh.n - 1)), p = at(sh.path, Math.min(0.999, f)), q = at(sh.path, Math.max(0, f - 0.12));
        const dir = Math.atan2(p[1] - q[1], p[0] - q[0]), last = j === sh.n - 1;
        const ang = dir + (last ? (rnd() - 0.5) * 0.5 : (j % 2 ? 1 : -1) * (0.65 + 0.5 * rnd()));
        place(p, ang, half * L.size * (0.82 + 0.36 * rnd()), i++);
      }
    }
  }
  return finishAlpha(img, size, pal.mid);
}

/** Bleed color into transparent texels so mipmaps have no dark fringe; return RGBA bytes. */
function finishAlpha(img, size, fill) {
  const out = new Uint8Array(size * size * 4);
  let rgb = new Float64Array(size * size * 3), has = new Uint8Array(size * size);
  for (let i = 0; i < size * size; i++) { const a = img[i * 4 + 3]; if (a > 0) { has[i] = 1; for (let c = 0; c < 3; c++) rgb[i * 3 + c] = img[i * 4 + c]; } out[i * 4 + 3] = Math.round(a * 255); }
  // Partially covered texels were blended against black: use the neighbors' full color instead.
  const solid = new Uint8Array(size * size); for (let i = 0; i < size * size; i++) solid[i] = img[i * 4 + 3] > 0.98 ? 1 : 0;
  for (let pass = 0; pass < 10; pass++) {
    const add = [];
    for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
      const i = y * size + x; if (solid[i]) continue;
      let n = 0, r = 0, g = 0, b = 0;
      for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) { const xx = x + dx, yy = y + dy; if (xx < 0 || yy < 0 || xx >= size || yy >= size) continue; const j = yy * size + xx; if (solid[j]) { n++; r += rgb[j * 3]; g += rgb[j * 3 + 1]; b += rgb[j * 3 + 2]; } }
      if (n) add.push([i, r / n, g / n, b / n]);
    }
    if (!add.length) break;
    for (const [i, r, g, b] of add) { rgb[i * 3] = r; rgb[i * 3 + 1] = g; rgb[i * 3 + 2] = b; solid[i] = 1; }
  }
  for (let i = 0; i < size * size; i++) for (let c = 0; c < 3; c++) out[i * 4 + c] = Math.round(clamp(solid[i] ? rgb[i * 3 + c] : has[i] ? rgb[i * 3 + c] : fill[c], 0, 255));
  return { width: size, height: size, channels: 4, data: out };
}

// Tileable value noise on an integer lattice.
function lattice(seed, px, py) { return (x, y) => hash32(`${seed},${((x % px) + px) % px},${((y % py) + py) % py}`) / 4294967295; }
function noise(seed, px, py) {
  const cell = new Float64Array(px * py), l = lattice(seed, px, py);
  for (let y = 0; y < py; y++) for (let x = 0; x < px; x++) cell[y * px + x] = l(x, y);
  return (u, v) => {
    const x = u * px, y = v * py, xi = Math.floor(x), yi = Math.floor(y), fx = x - xi, fy = y - yi;
    const sx = fx * fx * (3 - 2 * fx), sy = fy * fy * (3 - 2 * fy);
    const g = (a, b) => cell[(((yi + b) % py) + py) % py * px + (((xi + a) % px) + px) % px];
    return mix(mix(g(0, 0), g(1, 0), sx), mix(g(0, 1), g(1, 1), sx), sy);
  };
}

export const SNOW = [232, 238, 246];
export function paintBark(sp, seed, frost = 0, w = 128, h = 256) {
  const s = `${seed}|bark`;
  const height = new Float64Array(w * h), color = new Uint8Array(w * h * 3);
  const n1 = noise(s + 1, 7, 5), n2 = noise(s + 2, 16, 10), n3 = noise(s + 3, 40, 24), warp = noise(s + 4, 4, 8), n4 = noise(s + 5, 6, 40), n5 = noise(s + 6, 3, 3);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const u = x / w, v = y / h, i = y * w + x;
    let k, c;
    if (sp.bark.style === 'birch') {
      const band = smooth(0.60, 0.74, n4(u + 0.05 * warp(u, v), v)) * smooth(0.35, 0.62, n1(u, v));
      const patch = smooth(0.74, 0.84, n5(u, v) * 0.6 + n2(u, v) * 0.4);
      k = clamp(0.92 - 0.10 * n3(u, v) - 0.08 * n5(u, v) - 0.85 * Math.max(band, patch * 0.9));
      c = [0, 1, 2].map((q) => mix(sp.bark.dark[q], sp.bark.light[q], k));
      c[0] += 10 * (n5(u, v) - 0.5); c[2] -= 8 * (n5(u, v) - 0.5);
      height[i] = 0.5 * k;
    } else if (sp.bark.style === 'plates') {
      // Scales: distance to the nearest of a jittered lattice of plate centers.
      let d1 = 9, d2 = 9; const gx = 5, gy = 9, l = lattice(s + 7, gx, gy), l2 = lattice(s + 8, gx, gy);
      const ux = u * gx, vy = v * gy, xi = Math.floor(ux), yi = Math.floor(vy);
      for (let b = -1; b <= 1; b++) for (let a = -1; a <= 1; a++) { const dx = xi + a + 0.15 + 0.7 * l(xi + a, yi + b) - ux, dy = yi + b + 0.15 + 0.7 * l2(xi + a, yi + b) - vy, d = Math.hypot(dx, dy); if (d < d1) { d2 = d1; d1 = d; } else if (d < d2) d2 = d; }
      const crack = smooth(0.02, 0.20, d2 - d1);
      k = clamp(0.10 + 0.62 * crack + 0.28 * n3(u, v) * crack);
      c = [0, 1, 2].map((q) => mix(sp.bark.dark[q], sp.bark.light[q], k)); height[i] = crack * 0.9 + 0.1 * n3(u, v);
    } else {
      const wu = u + 0.06 * (warp(u, v) - 0.5);
      const a = Math.abs(Math.sin(Math.PI * (wu * 6 + 0.9 * (n1(u, v) - 0.5) * 2)));
      const b = n2(wu, v), f = n3(u, v);
      k = clamp(0.12 + 0.62 * Math.pow(a, 0.7) * (0.55 + 0.45 * b) + 0.24 * f);
      c = [0, 1, 2].map((q) => mix(sp.bark.dark[q], sp.bark.light[q], k)); height[i] = k;
    }
    // Winter bark is painted snowy; vertex colors darken every face that does not look up.
    for (let q = 0; q < 3; q++) color[i * 3 + q] = Math.round(clamp(mix(c[q], SNOW[q], frost), 0, 255));
  }
  const normal = new Uint8Array(w * h * 3), st = 2.2;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const H = (a, b) => height[(((y + b) % h) + h) % h * w + (((x + a) % w) + w) % w];
    let nx = (H(-1, 0) - H(1, 0)) * st, ny = (H(0, -1) - H(0, 1)) * -st, nz = 1; const l = Math.hypot(nx, ny, nz);
    const i = (y * w + x) * 3; normal[i] = Math.round((nx / l * 0.5 + 0.5) * 255); normal[i + 1] = Math.round((ny / l * 0.5 + 0.5) * 255); normal[i + 2] = Math.round((nz / l * 0.5 + 0.5) * 255);
  }
  return { color: { width: w, height: h, channels: 3, data: color }, normal: { width: w, height: h, channels: 3, data: normal } };
}

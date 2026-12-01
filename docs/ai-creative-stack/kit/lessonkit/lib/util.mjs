// Small shared pieces: seeded randomness, polygon geometry, a PNG reader.
import { inflateSync } from 'node:zlib';

/** Seeded generator (mulberry32). */
export function rng(seed) {
  let a = seed >>> 0;
  return () => { a = (a + 0x6d2b79f5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}

export function shuffle(list, random) {
  const a = [...list];
  for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; }
  return a;
}

/** Decode an 8-bit, non-interlaced PNG to { width, height, data (RGB, 3 bytes per pixel) }. Chrome writes these. */
export function decodePng(buf) {
  let at = 8, width = 0, height = 0, type = 0;
  const idat = [];
  while (at < buf.length) {
    const len = buf.readUInt32BE(at), kind = buf.toString('latin1', at + 4, at + 8), body = buf.subarray(at + 8, at + 8 + len);
    if (kind === 'IHDR') { width = body.readUInt32BE(0); height = body.readUInt32BE(4); if (body[8] !== 8 || body[12] !== 0) throw new Error('unsupported PNG'); type = body[9]; }
    if (kind === 'IDAT') idat.push(body);
    at += 12 + len;
  }
  const bpp = { 2: 3, 6: 4, 0: 1 }[type];
  if (!bpp) throw new Error(`unsupported PNG color type ${type}`);
  const raw = inflateSync(Buffer.concat(idat)), stride = width * bpp;
  const out = new Uint8Array(width * height * 3);
  let prev = new Uint8Array(stride), line = new Uint8Array(stride);
  for (let y = 0; y < height; y++) {
    const f = raw[y * (stride + 1)], src = y * (stride + 1) + 1;
    for (let x = 0; x < stride; x++) {
      const a = x >= bpp ? line[x - bpp] : 0, b = prev[x], c = x >= bpp ? prev[x - bpp] : 0;
      let p = 0;
      if (f === 1) p = a; else if (f === 2) p = b; else if (f === 3) p = (a + b) >> 1;
      else if (f === 4) { const q = a + b - c, pa = Math.abs(q - a), pb = Math.abs(q - b), pc = Math.abs(q - c); p = pa <= pb && pa <= pc ? a : pb <= pc ? b : c; }
      line[x] = (raw[src + x] + p) & 255;
    }
    for (let x = 0; x < width; x++) for (let k = 0; k < 3; k++) out[(y * width + x) * 3 + k] = line[x * bpp + (bpp >= 3 ? k : 0)];
    [prev, line] = [line, prev];
  }
  return { width, height, data: out };
}

/** Pixels that differ between two equal-size images: count and centroid. */
export function diffImages(a, b, threshold = 24) {
  let count = 0, sx = 0, sy = 0;
  for (let i = 0, n = a.width * a.height; i < n; i++) {
    const d = Math.abs(a.data[i * 3] - b.data[i * 3]) + Math.abs(a.data[i * 3 + 1] - b.data[i * 3 + 1]) + Math.abs(a.data[i * 3 + 2] - b.data[i * 3 + 2]);
    if (d >= threshold) { count++; sx += (i % a.width) + 0.5; sy += Math.floor(i / a.width) + 0.5; }
  }
  return { count, x: sx / count, y: sy / count };
}

// ---- polygons ----
export const transform = (pts, { angle = 0, x = 0, y = 0 }) => {
  const c = Math.cos((angle * Math.PI) / 180), s = Math.sin((angle * Math.PI) / 180);
  return pts.map(([px, py]) => [x + c * px - s * py, y + s * px + c * py]);
};

export function pointInPolygon([x, y], poly) {
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, yi] = poly[i], [xj, yj] = poly[j];
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

/** Nearest point on a polyline's segments. */
export function nearest([x, y], segs) {
  let best = { d: Infinity };
  for (const [ax, ay, bx, by] of segs) {
    if (Math.abs(ax - x) > best.d + 1 && Math.abs(bx - x) > best.d + 1 && (ax - x) * (bx - x) > 0) continue;
    const dx = bx - ax, dy = by - ay, t = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy || 1)));
    const px = ax + t * dx, py = ay + t * dy, d = Math.hypot(x - px, y - py);
    if (d < best.d) best = { d, x: px, y: py, dx, dy };
  }
  return best;
}

const segmentsNear = (poly, r) => {
  const out = [];
  for (let i = 0; i < poly.length; i++) { const a = poly[i], b = poly[(i + 1) % poly.length]; if (Math.min(Math.hypot(...a), Math.hypot(...b)) < r) out.push([...a, ...b]); }
  return out;
};

/**
 * How two closed outlines meet near the origin: the deepest penetration of either into the other, and the smallest gap
 * with where it is. Vertices and edge midpoints of both outlines within `reach` of the origin are tested.
 */
export function mesh(a, b, centerA, centerB, reach = 9) {
  let depth = 0, gap = { d: Infinity };
  let tested = 0;
  // Only the sector of each outline around the origin matters: the vertices near it, closed through the center.
  const sector = (poly, center) => [center, ...poly.filter(([x, y]) => Math.hypot(x, y) < reach + 8)];
  const start = (poly) => { const i = poly.findIndex((v, k) => Math.hypot(...v) >= reach + 8 && Math.hypot(...poly[(k + 1) % poly.length]) < reach + 8); return [...poly.slice(i + 1), ...poly.slice(0, i + 1)]; };
  for (const [p, other_, center] of [[a, b, centerB], [b, a, centerA]]) {
    const q = sector(start(other_), center);
    const near = segmentsNear(p, reach), other = segmentsNear(other_, reach + 3);
    for (const [ax, ay, bx, by] of near) for (const pt of [[ax, ay], [(ax + bx) / 2, (ay + by) / 2]]) {
      tested++;
      const n = nearest(pt, other);
      if (pointInPolygon(pt, q)) { if (n.d > depth) depth = n.d; } else if (n.d < gap.d) gap = { d: n.d, x: pt[0], y: pt[1], tx: n.dx, ty: n.dy };
    }
  }
  return { depth, gap, tested };
}

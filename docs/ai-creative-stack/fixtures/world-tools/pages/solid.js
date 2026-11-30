// Geometry measurements on raw glTF triangles, with our own math (no three.js). Runs in the page and in Node.
import { readAccessor, trs } from './shared.js';

const mul = (a, b) => {
  const o = new Array(16).fill(0);
  for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) for (let k = 0; k < 4; k++) o[c * 4 + r] += a[k * 4 + r] * b[c * 4 + k];
  return o;
};
/** World-space triangles of the default scene: p = 3 points, uv = 6 numbers, area, ny = geometric normal's y. */
export function meshTriangles(raw) {
  const { json } = raw, out = [];
  const visit = (i, parent) => {
    const n = json.nodes[i], m = mul(parent, trs(n));
    if (n.mesh !== undefined) {
      for (const p of json.meshes[n.mesh].primitives) {
        const pos = readAccessor(raw, p.attributes.POSITION);
        const uv = p.attributes.TEXCOORD_0 !== undefined ? readAccessor(raw, p.attributes.TEXCOORD_0) : new Float64Array((pos.length / 3) * 2);
        const idx = p.indices !== undefined ? readAccessor(raw, p.indices) : Float64Array.from({ length: pos.length / 3 }, (_, k) => k);
        const at = (v) => { const x = pos[3 * v], y = pos[3 * v + 1], z = pos[3 * v + 2]; return [m[0] * x + m[4] * y + m[8] * z + m[12], m[1] * x + m[5] * y + m[9] * z + m[13], m[2] * x + m[6] * y + m[10] * z + m[14]]; };
        for (let t = 0; t < idx.length; t += 3) {
          const v = [idx[t], idx[t + 1], idx[t + 2]], q = v.map(at);
          const u = [0, 1, 2].map((k) => q[1][k] - q[0][k]), w = [0, 1, 2].map((k) => q[2][k] - q[0][k]);
          const c = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]], len = Math.hypot(...c);
          out.push({ p: q, uv: v.flatMap((k) => [uv[2 * k], uv[2 * k + 1]]), area: len / 2, ny: len ? c[1] / len : 0 });
        }
      }
    }
    for (const c of n.children || []) visit(c, m);
  };
  for (const r of json.scenes[json.scene || 0].nodes) visit(r, [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]);
  return out;
}
export function boundsOf(tris) {
  const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
  for (const t of tris) for (const p of t.p) for (let k = 0; k < 3; k++) { if (p[k] < min[k]) min[k] = p[k]; if (p[k] > max[k]) max[k] = p[k]; }
  return { min, max, size: max.map((v, k) => v - min[k]) };
}
/** First surface under a vertical ray at each [x, z]: {y, uv} or null. */
export function profileAlong(tris, points) {
  return points.map(([x, z]) => {
    let best = null;
    for (const t of tris) {
      const [a, b, c] = t.p;
      const d = (b[2] - c[2]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[2] - c[2]);
      if (Math.abs(d) < 1e-14) continue;
      const l0 = ((b[2] - c[2]) * (x - c[0]) + (c[0] - b[0]) * (z - c[2])) / d;
      const l1 = ((c[2] - a[2]) * (x - c[0]) + (a[0] - c[0]) * (z - c[2])) / d;
      const l2 = 1 - l0 - l1;
      if (l0 < -1e-9 || l1 < -1e-9 || l2 < -1e-9) continue;
      const y = l0 * a[1] + l1 * b[1] + l2 * c[1];
      if (!best || y > best.y) best = { y, uv: [l0 * t.uv[0] + l1 * t.uv[2] + l2 * t.uv[4], l0 * t.uv[1] + l1 * t.uv[3] + l2 * t.uv[5]] };
    }
    return best;
  });
}
/** Nearly horizontal, upward-facing area grouped by height. Returns the biggest levels first. */
export function upFacing(tris, { minNy = 0.9, bin = 0.02, keep = 4 } = {}) {
  const bins = new Map();
  for (const t of tris) {
    if (t.ny < minNy) continue;
    const y = (t.p[0][1] + t.p[1][1] + t.p[2][1]) / 3, k = Math.round(y / bin), e = bins.get(k) || { area: 0, sum: 0, x: 0, z: 0 };
    e.area += t.area; e.sum += y * t.area;
    e.x += (t.area * (t.p[0][0] + t.p[1][0] + t.p[2][0])) / 3; e.z += (t.area * (t.p[0][2] + t.p[1][2] + t.p[2][2])) / 3;
    bins.set(k, e);
  }
  return [...bins.values()].map((e) => ({ y: e.sum / e.area, area: e.area, cx: e.x / e.area, cz: e.z / e.area })).sort((a, b) => b.area - a.area).slice(0, keep);
}
/** Do vertices land exactly on the four side planes of the module? Max distance from the plane among the outermost vertices. */
export function vertexTouch(tris, half) {
  const b = boundsOf(tris);
  return { E: b.max[0] - half, W: b.min[0] + half, S: b.max[2] - half, N: b.min[2] + half, top: b.max[1], bottom: b.min[1] };
}

// A small orthographic software rasterizer: bakes impostor views and counts canopy overdraw. Deterministic, no GPU.
const toLin = (() => { const t = new Float64Array(256); for (let i = 0; i < 256; i++) { const s = i / 255; t[i] = s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4; } return t; })();
export const toSrgb = (l) => { const c = Math.max(0, Math.min(1, l)); return Math.round((c <= 0.0031308 ? c * 12.92 : 1.055 * c ** (1 / 2.4) - 0.055) * 255); };

/**
 * parts: [{ mesh, texture, cutoff }] (cutoff null means opaque). Looks along -Z after turning the tree by yaw (and pitch).
 * frame: { w, h } in metres, centered at x = cx, from y0 up. Returns linear color, coverage, depth and fragment counts.
 */
export function rasterize(parts, { yaw = 0, pitch = 0, width, height, frame }) {
  const N = width * height, depth = new Float64Array(N).fill(-Infinity), color = new Float64Array(N * 3), cover = new Uint8Array(N);
  const layers = new Uint16Array(N), shaded = new Uint16Array(N), normal = new Float64Array(N * 3);
  const cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch);
  const sx = width / frame.w, sv = height / frame.h;
  let triangles = 0;
  for (const { mesh: m, texture: t, cutoff } of parts) {
    const nv = m.position.length / 3, X = new Float64Array(nv), Y = new Float64Array(nv), Z = new Float64Array(nv);
    for (let i = 0; i < nv; i++) {
      const x = m.position[i * 3] - (frame.cx || 0), y = m.position[i * 3 + 1], z = m.position[i * 3 + 2] - (frame.cz || 0);
      const rx = x * cy - z * sy, rz = x * sy + z * cy;
      const ry = y * cp - rz * sp, rzz = y * sp + rz * cp;
      X[i] = (rx + frame.w / 2) * sx; Y[i] = height - (ry - frame.y0) * sv; Z[i] = rzz;
    }
    for (let k = 0; k < m.index.length; k += 3) {
      const a = m.index[k], b = m.index[k + 1], c = m.index[k + 2];
      const area = (X[b] - X[a]) * (Y[c] - Y[a]) - (X[c] - X[a]) * (Y[b] - Y[a]);
      triangles++;
      if (Math.abs(area) < 1e-9) continue;
      // Fill rule: a pixel exactly on an edge belongs to one of the two triangles that share it, never to both.
      const sg = area > 0 ? 1 : -1, own = (i, j) => { const dx = (X[j] - X[i]) * sg, dy = (Y[j] - Y[i]) * sg; return dy > 0 || (dy === 0 && dx < 0); }, o0 = own(b, c), o1 = own(c, a), o2 = own(a, b);
      const x0 = Math.max(0, Math.floor(Math.min(X[a], X[b], X[c]))), x1 = Math.min(width - 1, Math.ceil(Math.max(X[a], X[b], X[c])));
      const y0 = Math.max(0, Math.floor(Math.min(Y[a], Y[b], Y[c]))), y1 = Math.min(height - 1, Math.ceil(Math.max(Y[a], Y[b], Y[c])));
      for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
        const px = x + 0.5, py = y + 0.5;
        const w0 = ((X[b] - px) * (Y[c] - py) - (X[c] - px) * (Y[b] - py)) / area;
        const w1 = ((X[c] - px) * (Y[a] - py) - (X[a] - px) * (Y[c] - py)) / area;
        const w2 = ((X[a] - px) * (Y[b] - py) - (X[b] - px) * (Y[a] - py)) / area;
        if (w0 < 0 || w1 < 0 || w2 < 0 || (w0 === 0 && !o0) || (w1 === 0 && !o1) || (w2 === 0 && !o2)) continue;
        const i = y * width + x;
        const u = w0 * m.uv[a * 2] + w1 * m.uv[b * 2] + w2 * m.uv[c * 2], v = w0 * m.uv[a * 2 + 1] + w1 * m.uv[b * 2 + 1] + w2 * m.uv[c * 2 + 1];
        const tx = Math.min(t.width - 1, Math.floor((u - Math.floor(u)) * t.width)), ty = Math.min(t.height - 1, Math.floor((v - Math.floor(v)) * t.height)), j = (ty * t.width + tx) * t.channels;
        if (cutoff !== null && cutoff !== undefined) { shaded[i]++; if (t.data[j + 3] < cutoff * 255) continue; layers[i]++; }
        const z = w0 * Z[a] + w1 * Z[b] + w2 * Z[c];
        if (z <= depth[i]) continue;
        depth[i] = z; cover[i] = 1;
        for (let q = 0; q < 3; q++) color[i * 3 + q] = toLin[t.data[j + q]] * (w0 * m.color[a * 4 + q] + w1 * m.color[b * 4 + q] + w2 * m.color[c * 4 + q]);
        for (let q = 0; q < 3; q++) normal[i * 3 + q] = w0 * m.normal[a * 3 + q] + w1 * m.normal[b * 3 + q] + w2 * m.normal[c * 3 + q];
      }
    }
  }
  return { width, height, color, cover, depth, layers, shaded, normal, triangles };
}

/** Mean and peak alpha-tested layers over the pixels the canopy covers. shaded also counts discarded fragments. */
export function overdraw(r) {
  let n = 0, sum = 0, peak = 0, sh = 0;
  for (let i = 0; i < r.layers.length; i++) if (r.layers[i]) { n++; sum += r.layers[i]; sh += r.shaded[i]; peak = Math.max(peak, r.layers[i]); }
  return { pixels: n, meanLayers: n ? +(sum / n).toFixed(3) : 0, peakLayers: peak, meanShaded: n ? +(sh / n).toFixed(3) : 0 };
}

/** Bake N yaw views into one RGBA atlas, 2x supersampled, with color bled into empty texels. */
export function bakeImpostor(parts, frame, { views = 8, columns = 4, cell = 128 } = {}) {
  const rows = Math.ceil(views / columns), W = columns * cell, H = rows * cell, data = new Uint8Array(W * H * 4);
  for (let k = 0; k < views; k++) {
    const r = rasterize(parts, { yaw: (2 * Math.PI * k) / views, width: cell * 2, height: cell * 2, frame });
    const lin = new Float64Array(cell * cell * 3), al = new Float64Array(cell * cell);
    for (let y = 0; y < cell; y++) for (let x = 0; x < cell; x++) {
      let n = 0; const o = [0, 0, 0];
      for (let b = 0; b < 2; b++) for (let a = 0; a < 2; a++) { const i = (y * 2 + b) * cell * 2 + x * 2 + a; if (r.cover[i]) { n++; for (let q = 0; q < 3; q++) o[q] += r.color[i * 3 + q]; } }
      al[y * cell + x] = n / 4; if (n) for (let q = 0; q < 3; q++) lin[(y * cell + x) * 3 + q] = o[q] / n;
    }
    const solid = Uint8Array.from(al, (a) => (a > 0 ? 1 : 0));
    for (let pass = 0; pass < 6; pass++) {
      const add = [];
      for (let y = 0; y < cell; y++) for (let x = 0; x < cell; x++) { const i = y * cell + x; if (solid[i]) continue; let n = 0; const o = [0, 0, 0]; for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) { const xx = x + dx, yy = y + dy; if (xx < 0 || yy < 0 || xx >= cell || yy >= cell) continue; const j = yy * cell + xx; if (solid[j]) { n++; for (let q = 0; q < 3; q++) o[q] += lin[j * 3 + q]; } } if (n) add.push([i, o.map((v) => v / n)]); }
      for (const [i, o] of add) { solid[i] = 1; for (let q = 0; q < 3; q++) lin[i * 3 + q] = o[q]; }
    }
    const ox = (k % columns) * cell, oy = Math.floor(k / columns) * cell;
    for (let y = 0; y < cell; y++) for (let x = 0; x < cell; x++) { const i = y * cell + x, j = ((oy + y) * W + ox + x) * 4; for (let q = 0; q < 3; q++) data[j + q] = toSrgb(lin[i * 3 + q]); data[j + 3] = Math.round(al[i] * 255); }
  }
  return { width: W, height: H, channels: 4, data, views, columns, rows, cell };
}

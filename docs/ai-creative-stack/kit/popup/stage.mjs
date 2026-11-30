// popup stage: the film clock. Opening angle, camera and light level as pure functions of story time.
// Shared by the browser scene and by the Node checks, so both see the same camera.
import { DEG } from './core.mjs';

const clamp01 = (v) => Math.min(1, Math.max(0, v));
export const EASES = {
  linear: (x) => x,
  smooth: (x) => x * x * x * (x * (x * 6 - 15) + 10),
  sine: (x) => (1 - Math.cos(Math.PI * x)) / 2, // a swing from one end to the other
  inOut: (x) => (x < 0.5 ? 4 * x * x * x : 1 - (-2 * x + 2) ** 3 / 2),
  out: (x) => 1 - (1 - x) ** 3,
  // A hand opening a book: quick start, long soft landing.
  hand: (x) => { const a = x * x * (3 - 2 * x); return a * 0.45 + (1 - (1 - x) ** 2.6) * 0.55 * (x * x * (3 - 2 * x)) ** 0.35; },
};

/** Value of a keyframe track [[t, v, ease?], ...] at time t. v is a number or a list of numbers. */
export function track(keys, t) {
  if (!Array.isArray(keys)) return keys;
  if (t <= keys[0][0]) return keys[0][1];
  for (let i = 0; i + 1 < keys.length; i++) {
    const [t0, v0] = keys[i], [t1, v1, ease] = keys[i + 1];
    if (t > t1) continue;
    const k = (EASES[ease] || EASES.smooth)(clamp01((t - t0) / (t1 - t0)));
    return Array.isArray(v0) ? v0.map((v, j) => v + (v1[j] - v) * k) : v0 + (v1 - v0) * k;
  }
  return keys[keys.length - 1][1];
}

export const DEFAULT_FILM = {
  duration: 6, fps: 24, size: [1280, 720], still: 5.6, safe: 0.05,
  open: [[0, 0], [0.6, 0], [4.4, 1, 'inOut'], [6, 1]],
  camera: { eye: [[0, [0, -430, 210]]], target: [[0, [0, 0, 25]]], fov: [[0, 32]] },
  lamp: [[0, 0]],
};
export const filmOf = (spec) => { const f = spec.film || {}; return { ...DEFAULT_FILM, ...f, camera: { ...DEFAULT_FILM.camera, ...(f.camera || {}) } }; };

/** Where each hand-pulled tab stands at time t: { id: { dx, dy, deg } } in mm and degrees. */
export function tabsAt(film, t) {
  const out = {};
  for (const [id, q] of Object.entries(film.tabs || {})) out[id] = Object.fromEntries(['dx', 'dy', 'deg'].map((k) => [k, q[k] === undefined ? 0 : track(q[k], t)]));
  return out;
}

/** Everything time-dependent at story time t: opening angle in degrees, camera, lamp level, tabs. */
export function stageAt(spec, t) {
  const f = filmOf(spec);
  const open = (spec.open ?? 180) * clamp01(track(f.open, t));
  return { t, deg: open, eye: track(f.camera.eye, t), target: track(f.camera.target, t), fov: track(f.camera.fov, t), lamp: clamp01(track(f.lamp, t)), dim: f.dim ? clamp01(track(f.dim, t)) : 1, tabs: tabsAt(f, t) };
}

/** Project a book-frame point (mm, z up) to normalized device coordinates [-1, 1] plus depth. */
export function project(st, aspect, p) {
  const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const nrm = (a) => { const l = Math.hypot(...a); return a.map((v) => v / l); };
  const f = nrm(sub(st.target, st.eye)), r = nrm(cross(f, [0, 0, 1])), u = cross(r, f);
  const v = sub(p, st.eye), depth = dot(v, f), k = 1 / Math.tan(st.fov * DEG / 2);
  return [dot(v, r) * k / (depth * aspect), dot(v, u) * k / depth, depth];
}

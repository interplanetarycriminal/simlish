// Wind as a pure function of time (docs/contracts/time-contract.md): no stored phase, no per-frame integration.
//
// wind = {
//   dir: [x, z],            unit direction the wind blows toward
//   base: 0..1,             steady breeze
//   gusts: [{ at, rise, hold, fall, gain }]   up to 4, seconds; at is when the front reaches the origin
//   speed: m/s,             how fast a gust front crosses the ground, so near trees move before far ones
//   loop: seconds or 0,     when set, every oscillation completes whole cycles in that time
// }
// Per vertex: _WIND = (flex, limb phase, flutter, leaf phase). Wood has flutter 0. A branch takes its parent's flex where
// it starts, so shared vertices always move together.
const TAU = Math.PI * 2;
const ramp = (x) => { const t = Math.max(0, Math.min(1, x)); return t * t * (3 - 2 * t); };

export const FREQ = { trunk: 0.42, trunk2: 0.83, limb: 0.71, limb2: 1.13, flutter: 2.35, flutter2: 3.1 }; // Hz

/** Frequencies in radians per second, snapped to whole cycles when the wind loops. */
export function omegas(loop = 0) {
  const o = {};
  for (const [k, f] of Object.entries(FREQ)) o[k] = TAU * (loop ? Math.max(1, Math.round(f * loop)) / loop : f);
  return o;
}

/** Wind strength 0..~1.6 at ground position (x, z) and time t. */
export function strength(wind, t, x = 0, z = 0) {
  const local = t - (x * wind.dir[0] + z * wind.dir[1]) / (wind.speed || 9);
  let s = wind.base;
  for (const g of wind.gusts || []) s += g.gain * ramp((local - g.at) / g.rise) * (1 - ramp((local - g.at - g.rise - g.hold) / g.fall));
  return s;
}

/**
 * Displacement of one vertex. p is in tree space, root is the tree's ground position, w is _WIND.
 * height is the tree's height and gain scales the whole response.
 */
export function displace(p, w, wind, t, root = [0, 0], height = 6, gain = 1) {
  const o = omegas(wind.loop), s = strength(wind, t, root[0], root[1]) * gain, [dx, dz] = wind.dir;
  const ph = (root[0] * 0.73 + root[1] * 1.31), lp = w[1] * TAU, fp = w[3] * TAU;
  const h = Math.max(0, p[1]) / height;
  const lean = s * h * h * (0.20 + 0.10 * Math.sin(o.trunk * t + ph) + 0.04 * Math.sin(o.trunk2 * t + ph * 1.7));
  const sway = s * w[0] * (0.16 + 0.24 * Math.sin(o.limb * t + lp + ph) + 0.10 * Math.sin(o.limb2 * t + lp * 1.9));
  const heave = s * w[0] * 0.15 * Math.sin(o.limb * t + lp * 1.3 + ph + 1.1);
  const f = (0.12 + s) * w[2] * 0.055;
  const fx = f * Math.sin(o.flutter * t + fp), fy = f * Math.sin(o.flutter2 * t + fp * 1.7 + 0.6), fz = f * Math.sin(o.flutter * t + fp * 2.3 + 1.9);
  const push = lean + sway + s * w[2] * 0.07;
  return [dx * push + fx, heave - lean * lean * 0.35 / Math.max(0.5, height) - s * w[2] * 0.02 + fy, dz * push + fz];
}

/** The same function in GLSL. Uniforms are plain numbers, so a renderer sets them from time alone. */
export const GLSL = `
uniform float uWindT, uWindBase, uWindSpeed, uWindHeight, uWindGain;
uniform vec2 uWindDir;
uniform vec4 uGustA[4];   // at, rise, hold, fall
uniform float uGustG[4];
uniform float uOm[6];     // trunk, trunk2, limb, limb2, flutter, flutter2
float tfRamp(float x) { float t = clamp(x, 0., 1.); return t * t * (3. - 2. * t); }
float tfStrength(vec2 root) {
  float l = uWindT - dot(root, uWindDir) / uWindSpeed, s = uWindBase;
  for (int i = 0; i < 4; i++) { vec4 g = uGustA[i]; s += uGustG[i] * tfRamp((l - g.x) / g.y) * (1. - tfRamp((l - g.x - g.y - g.z) / g.w)); }
  return s;
}
vec3 treeWind(vec3 p, vec4 w, vec2 root) {
  float s = tfStrength(root) * uWindGain, ph = root.x * 0.73 + root.y * 1.31, lp = w.y * 6.283185307179586, fp = w.w * 6.283185307179586;
  float h = max(0., p.y) / uWindHeight, t = uWindT;
  float lean = s * h * h * (0.20 + 0.10 * sin(uOm[0] * t + ph) + 0.04 * sin(uOm[1] * t + ph * 1.7));
  float sway = s * w.x * (0.16 + 0.24 * sin(uOm[2] * t + lp + ph) + 0.10 * sin(uOm[3] * t + lp * 1.9));
  float heave = s * w.x * 0.15 * sin(uOm[2] * t + lp * 1.3 + ph + 1.1);
  float f = (0.12 + s) * w.z * 0.055;
  vec3 fl = f * vec3(sin(uOm[4] * t + fp), sin(uOm[5] * t + fp * 1.7 + 0.6), sin(uOm[4] * t + fp * 2.3 + 1.9));
  float push = lean + sway + s * w.z * 0.07;
  return vec3(uWindDir.x * push, heave - lean * lean * 0.35 / max(0.5, uWindHeight) - s * w.z * 0.02, uWindDir.y * push) + fl;
}`;

/** Uniform values for GLSL, from the same wind object and time. */
export function uniformsFor(wind, t, height = 6, gain = 1) {
  const o = omegas(wind.loop), g = [0, 1, 2, 3].map((i) => (wind.gusts || [])[i] || { at: 1e6, rise: 1, hold: 0, fall: 1, gain: 0 });
  return {
    uWindT: t, uWindBase: wind.base, uWindSpeed: wind.speed || 9, uWindHeight: height, uWindGain: gain, uWindDir: wind.dir,
    uGustA: g.map((q) => [q.at, q.rise, q.hold, q.fall]), uGustG: g.map((q) => q.gain),
    uOm: [o.trunk, o.trunk2, o.limb, o.limb2, o.flutter, o.flutter2],
  };
}

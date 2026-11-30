// The Ninth Light: a 19.25 second teaser. Every value is a function of story time t in seconds.
import * as THREE from 'three';
import { WORLD } from './world.js';

export const DURATION = 19.25;
/** Shots change on whole frames of the delivered 24 fps film, so the cut list and the picture cannot disagree. */
const F = (n) => n / 24;
const S = THREE.MathUtils.smoothstep;
const mix = (a, b, f) => a + (b - a) * f;
const ease = (f) => f * f * f * (f * (f * 6 - 15) + 10);
const V = (x, y, z) => new THREE.Vector3(x, y, z);
const lerpV = (a, b, f) => a.clone().lerp(b, f);
/** A point relative to a heading: fwd along it, side to the character's left. */
const polar = (h, fwd, side, y) => V(Math.sin(h) * fwd + Math.cos(h) * side, y, Math.cos(h) * fwd - Math.sin(h) * side);

const AIM = WORLD.beacons.map((b) => Math.atan2(b.x, b.z)); // headings to each beacon
/** Shot 5 heading: sweep past the three beacons. */
const heading5 = (t) => {
  const k = [[7.4, AIM[0] + 0.55], [8.4, AIM[0] + 0.05], [9.4, AIM[1]], [10.4, AIM[2]], [11.9, AIM[2] - 0.5]];
  if (t <= k[0][0]) return k[0][1];
  for (let i = 1; i < k.length; i++) if (t <= k[i][0]) return mix(k[i - 1][1], k[i][1], ease((t - k[i - 1][0]) / (k[i][0] - k[i - 1][0])));
  return k[k.length - 1][1];
};
export const LIT_AT = [8.45, 9.45, 10.45];
export const TOWER_AT = 16.0;
export const LENS_TICKS = [2.0, 2.42];

const G = { action: 'grounded', start: -20 };
export const SHOTS = [
  { id: 'S1', t0: 0.0, t1: 3.0, track: [G], note: 'wide, dark tower, lens wakes', cues: ['sea', 'lens-tick'] },
  { id: 'S2', t0: 3.0, t1: 4.0, track: [G, { action: 'liftoff', start: 3.0 }], note: 'close, wake and unfold', cues: ['unfold', 'ignite'] },
  { id: 'S3', t0: 4.0, t1: F(135), track: [G, { action: 'liftoff', start: 3.38 }], note: 'low wide, crouch, hold and launch', cues: ['spool', 'launch'] },
  { id: 'S4', t0: F(135), t1: F(185), track: [{ action: 'liftoff', start: 3.55 }, { action: 'hover', start: 6.55 }], note: 'rising arc, overshoot and settle', cues: ['hover'] },
  { id: 'S5', t0: F(185), t1: F(267), track: [{ action: 'hover', start: 3.85 }], note: 'behind and to the side, beam sweep, beacons answer', cues: ['hover', 'answer-1', 'answer-2', 'answer-3'] },
  { id: 'S6', t0: F(267), t1: F(298), track: [{ action: 'hover', start: 9.25 }], note: 'close, blink', cues: ['hover', 'blink'] },
  { id: 'S7', t0: F(298), t1: 14.75, track: [{ action: 'hover', start: 8.0 }, { action: 'landing', start: 12.0 }], note: 'low, touchdown, absorb, fold', cues: ['flare', 'touchdown', 'stow'] },
  { id: 'S8', t0: 14.75, t1: DURATION, track: [G], note: 'final wide, the tower lights', cues: ['tower', 'sea'] },
];

export const BEATS = [
  { t: 1.4, id: 'dark', caption: 'The Ninth Light is dark.' }, { t: 3.8, id: 'wake', caption: 'Pods unfold' }, { t: 4.5, id: 'crouch', caption: 'Anticipation' },
  { t: 5.0, id: 'launch', caption: 'Launch' }, { t: 7.5, id: 'hover', caption: 'Hover' }, { t: 10.9, id: 'answered', caption: 'Three beacons answer' },
  { t: 13.6, id: 'touchdown', caption: 'Touchdown' }, { t: 17.6, id: 'title', caption: 'Skerry Vane, Keeper of the Ninth Light' }];

export const shotAt = (t) => SHOTS.find((s) => t < s.t1) || SHOTS[SHOTS.length - 1];

export function actorAtFor(shot) {
  return (t) => {
    switch (shot.id) {
      case 'S1': return { x: 0, z: 0, h: 0.55, p: 0, r: 0 };
      case 'S2': case 'S3': return { x: 0, z: 0, h: 0.15, p: 0, r: 0 };
      case 'S4': return { x: 0, z: 0, h: 0.15 + 0.25 * S(t, 6.3, 7.7), p: 0, r: 0 };
      case 'S5': return { x: -1.6, z: -0.6, h: heading5(t), p: 0.03, r: -0.05 * Math.sin((t - 7.7) * 1.1) };
      case 'S6': return { x: 1.2, z: 0.6, h: 0.55 + 0.04 * Math.sin(t * 1.3), p: 0, r: 0 };
      case 'S7': return { x: 0, z: 0, h: -0.30, p: 0, r: 0 };
      default: return { x: 0, z: 0, h: -0.20, p: 0, r: 0 };
    }
  };
}

/**
 * Acting for the two grounded shots, which have no clip of their own: { bone: [x, y, z] } in radians on top of the pose.
 * x nods and leans forward, y turns to her left, z tilts to her right. Feet, legs and root stay with the clip, so nothing slides.
 * S1: she waits with her head down, lifts it, looks along the water, and starts when her own lens ticks.
 * S8: she turns to the tower behind her right shoulder, opens up when it lights, and comes back to us.
 */
const wave = (hz, t, ph = 0) => Math.sin(2 * Math.PI * hz * t + ph);
const jolt = (t, at, tau) => (t < at ? 0 : (1 - Math.exp(-(t - at) / 0.05)) * Math.exp(-(t - at) / tau));
export function actAt(shotId, t) {
  if (shotId !== 'S1' && shotId !== 'S8') return null;
  const breath = wave(0.62, t, 0.3), late = wave(0.62, t, -0.5), sway = wave(0.37, t, 1.1), arm = wave(0.5, t, 2.0);
  let k = 1, nod = 0, turn = 0, open = 0, body = 0;
  if (shotId === 'S1') {
    k = 1 - 0.85 * S(t, 2.72, 3.0); // settle into the pose the next shot opens on
    const j = jolt(t, LENS_TICKS[0], 0.34) + 0.6 * jolt(t, LENS_TICKS[1], 0.30);
    nod = 0.34 * (1 - S(t, 0.30, 1.15)) + 0.10 * S(t, 1.35, 1.95) * (1 - S(t, 1.98, 2.1)) - 0.24 * j;
    turn = -0.30 + 0.62 * S(t, 0.45, 1.35) - 0.42 * S(t, 1.45, 2.05) + 0.10 * S(t, 2.0, 2.2);
    body = turn * 0.30;
    open = j;
  } else {
    k = S(t, 14.75, 15.2);
    const look = S(t, 15.0, 15.8) * (1 - 0.82 * S(t, 17.45, 18.35)), glad = S(t, TOWER_AT + 0.05, TOWER_AT + 0.55) * (1 - 0.55 * S(t, 17.2, 18.4));
    turn = -0.72 * look;
    body = -0.30 * look;
    nod = 0.10 * (1 - S(t, 15.0, 15.6)) - 0.22 * look - 0.10 * glad + 0.16 * S(t, 18.35, 18.65) * (1 - S(t, 18.65, 19.05));
    open = 0.75 * glad + 0.35 * jolt(t, TOWER_AT + 0.02, 0.5);
  }
  const a = {
    spine: [0.026 * breath - 0.03 * open, 0.5 * body + 0.03 * sway, 0.040 * sway],
    chest: [0.040 * late - 0.06 * open, 0.6 * body, -0.016 * sway],
    neck: [0.35 * nod, 0.25 * turn, 0.03 * sway],
    head: [0.65 * nod + 0.015 * breath, 0.75 * turn, -0.035 * sway],
    clavicle_L: [0, 0, 0.060 * late + 0.06 * open], clavicle_R: [0, 0, -0.060 * late - 0.06 * open],
    upper_arm_L: [0.10 * arm, 0, 0.05 * breath + 0.20 * open], upper_arm_R: [-0.09 * arm, 0, -0.05 * breath - 0.20 * open],
    forearm_L: [0.10 + 0.10 * arm + 0.16 * open, 0, 0], forearm_R: [0.10 - 0.09 * arm + 0.16 * open, 0, 0],
    yoke_UL: [0.03 * late, 0, -0.03 * breath], yoke_UR: [0.03 * late, 0, 0.03 * breath], yoke_LL: [0.02 * breath, 0, 0], yoke_LR: [0.02 * breath, 0, 0],
  };
  for (const r of Object.values(a)) for (let i = 0; i < 3; i++) r[i] *= k;
  return a;
}

/** Full film state. rootYAt(track, t) is the baked height of the root bone on a track. */
export function filmState(time, rootYAt) {
  const t = Math.min(Math.max(time, 0), DURATION);
  const shot = shotAt(t), f = (t - shot.t0) / (shot.t1 - shot.t0), actorAt = actorAtFor(shot);
  const rootY = (q) => rootYAt(shot.track, q);
  const a = actorAt(t), y = rootY(t);
  let pos, tgt, fov = 35, roll = 0, beam = 0, lensGain = 1, exposure = 1.12, idle = 0;
  const shake = (amp, at, dur) => {
    const q = t - at;
    return q < 0 || q > dur ? V(0, 0, 0) : V(Math.sin(q * 83), Math.sin(q * 71 + 1), Math.sin(q * 97 + 2)).multiplyScalar(amp * Math.pow(1 - q / dur, 2));
  };
  switch (shot.id) {
    case 'S1': {
      const e = ease(Math.min(1, f * 0.9 + 0.05));
      pos = lerpV(V(1.2, 0.05, 14.4), V(0.7, 0.30, 10.6), e); tgt = lerpV(V(-2.7, 3.75, 0), V(-1.9, 3.05, 0), e); fov = 43;
      lensGain = 0.35 + 0.75 * S(t, 2.0, 2.15) * (1 - 0.55 * S(t, 2.2, 2.3)) + 0.5 * S(t, 2.42, 2.6);
      idle = 1; exposure = 1.18;
      break;
    }
    case 'S2': {
      const e = ease(f);
      pos = lerpV(V(1.15, 1.42, 3.05), V(0.95, 1.52, 2.55), e); tgt = lerpV(V(0, 1.46, 0.05), V(0, 1.55, 0.05), e); fov = 32;
      break;
    }
    case 'S3': { // Low and wide. The camera holds through the crouch, then tips up late, so she outruns the frame.
      const yl = rootY(t - 0.10), back = S(t, 4.71, 5.35);
      pos = V(1.35 + 0.35 * back, 0.26 + 0.10 * back, 3.05 + 0.55 * back).add(shake(0.030, 4.713, 0.7));
      tgt = V(0.02, 0.98 + yl * 0.86 - 0.13 * S(t, 4.02, 4.34) * (1 - S(t, 4.66, 4.80)), 0);
      fov = 43 + 5 * S(t, 4.68, 4.92) - 2 * S(t, 5.1, 5.6);
      roll = -0.02;
      break;
    }
    case 'S4': {
      const e = ease(f), ang = mix(-0.85, 0.22, e);
      pos = V(Math.sin(ang) * mix(4.4, 4.9, e), mix(2.1, 3.75, e), Math.cos(ang) * mix(4.4, 4.9, e));
      tgt = V(0, rootY(t - 0.06) + 1.02, 0); fov = 33; roll = mix(0.045, -0.01, e);
      break;
    }
    case 'S5': { // Behind and to the side, looking out to sea, so the beam sweeps across the frame from beacon to beacon.
      const e = ease(f), pan = S(t, 7.9, 10.9);
      pos = V(mix(-8.6, -7.9, e), mix(3.35, 3.75, e), mix(1.2, 2.4, e));
      tgt = V(12, mix(2.6, 2.4, e), mix(-3.4, 1.6, pan)); fov = 41;
      beam = S(t, 7.7, 8.1); roll = mix(0.012, -0.012, e); exposure = 1.16;
      break;
    }
    case 'S6': {
      const e = ease(f);
      pos = polar(a.h + 0.42 - 0.22 * e, mix(1.95, 1.72, e), 0, y + 1.66).add(V(a.x, 0, a.z));
      tgt = V(a.x, y + 1.60, a.z).add(polar(a.h, 0.02, -0.02, 0)); fov = 28; beam = 0.16;
      break;
    }
    case 'S7': {
      const e = S(t, 13.75, 14.75);
      pos = V(mix(-1.85, -2.35, e), mix(0.24, 0.80, e), mix(2.85, 3.75, e)).add(shake(0.034, 13.375, 0.75));
      const whip = S(t, 13.30, 13.55) * (1 - S(t, 14.05, 14.75)); // the pennant snaps up at touchdown: give it headroom
      tgt = V(0.05, 0.84 + rootY(t - 0.03) * 0.72 + 0.18 * e + 0.20 * whip, 0); fov = 41 + 1.5 * whip;
      break;
    }
    default: {
      const e = ease(Math.min(1, f));
      pos = lerpV(V(1.5, 0.70, 6.3), V(1.35, 0.85, 7.2), e); tgt = lerpV(V(-1.9, 2.95, -1.5), V(-1.75, 3.2, -1.5), e); fov = 48.5; idle = S(t, 14.75, 15.2);
      exposure = 1.14;
    }
  }
  const lit = LIT_AT.map((q) => S(t, q, q + 0.35) * (1 - 0.35 * S(t, q + 0.35, q + 0.6) + 0.35 * S(t, q + 0.6, q + 0.8)));
  const tower = S(t, TOWER_AT, TOWER_AT + 0.5) * (0.45 + 0.55 * S(t, TOWER_AT + 0.35, TOWER_AT + 0.7));
  const towerBeam = S(t, TOWER_AT + 0.35, TOWER_AT + 1.0);
  const fade = S(t, 0, 0.7) * (1 - S(t, DURATION - 0.28, DURATION));
  const captions = [];
  if (t < 3.0) captions.push({ id: 'cap', a: S(t, 0.30, 0.70) * (1 - S(t, 2.70, 2.95)) });
  if (t > 14.75) captions.push({ id: 'title', a: S(t, 16.1, 16.6) * (1 - S(t, DURATION - 0.25, DURATION)) });
  return { t, shot, track: shot.track, actorAt, actor: a, rootY: y, camera: { pos, tgt, fov, roll }, beam, lensGain, exposure, idle, act: actAt(shot.id, t), lit, tower, towerBeam, fade, captions };
}

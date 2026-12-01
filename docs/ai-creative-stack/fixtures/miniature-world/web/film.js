// A Good Wind: five shots, twelve seconds. Every value is a function of story time; beats come from film/timing.json.
import { THREE, enu, clamp, mix, smooth, ease, spring } from './kit.js';
import { strength } from '../../../kit/treeforge/lib/wind.mjs';

const V = (x, y, z) => new THREE.Vector3(x, y, z);
const lerp = (a, b, f) => a.clone().lerp(b, f);

/** Film over a built world. timing is the compiled event list, direction holds the cameras. The world is only posed. */
export function makeFilm(world, timing, direction) {
  const fps = Number(timing.fps), dur = timing.frames / fps, T = Object.fromEntries(timing.events.map((e) => [e.id, e.frame / fps])), beat = (Number(timing.frames) / fps) / 18;
  const shots = timing.shots.map((s) => ({ ...s, t0: s.start / fps, t1: s.end / fps }));
  const shotAt = (t) => shots.find((s) => t < s.t1 - 1e-9) || shots[shots.length - 1];
  const m = world.manifest, g = world.ground, K = world.kite;
  const seat = world.manifest.placements.find((p) => p.id === 'tilly-stool').position, room = world.room, stool = [room.origin[0] + seat[0], room.origin[1] + seat[1]];
  const E = Math.PI / 2; // facing east

  // ------------------------------------------------------------------ feet
  const floorAt = (x, y) => (y > -2.31 ? 0.002 : y > -3.03 ? -0.02 : g(x, y));
  /**
   * Footfalls on the beat grid. path(t) gives where the body is ({ x, y, yaw } in plan) at any time; a foot comes down at
   * t0, t0 + dt, ... (left first), stays exactly where it landed until just after the next one lands, then swings on.
   */
  function walker(path, t0, dt, n) {
    const over = dt * 0.16, tEnd = t0 + (n + 3) * dt, spot = (k) => {
      const q = path(k < 0 ? t0 - 4 * dt : k >= n - 1 ? tEnd : t0 + (k + 0.5) * dt + over / 2), side = (k & 1) ? -1 : 1, x = q.x + Math.cos(q.yaw) * 0.078 * side, y0 = q.y + Math.sin(q.yaw) * 0.078 * side, y = y0 < -2.90 && y0 > -3.15 ? (y0 > -3.0 ? -2.90 : -3.15) : y0; // never across the edge of the step; plan: figure's left is +x at yaw 0, and yaw turns south toward east
      return { x, y, yaw: q.yaw, z: floorAt(x, y) };
    };
    const slope = (p) => { const d = 0.09, fx = Math.sin(p.yaw) * d, fy = -Math.cos(p.yaw) * d; return Math.atan2(floorAt(p.x - fx, p.y - fy) - floorAt(p.x + fx, p.y + fy), 2 * d); };
    const flat = (p) => (p.y > -3.15 && p.y < -2.2 ? 0 : slope(p)); // boards and stone are level
    const foot = (j, t) => {
      let k = -2 + j; while (k + 2 < n && t >= t0 + (k + 1) * dt + over) k += 2; // the plant it stands on, or swings to
      const lift = t0 + (k - 1) * dt + over, down = t0 + k * dt, b = spot(k);
      if (k < 0 || t >= down) return { at: enu(b.x, b.y, b.z), pitch: flat(b), yaw: b.yaw };
      const a = spot(k - 2), u = clamp((t - lift) / (down - lift)), e = ease(u), roll = 0.34 * smooth(0, 0.3, u) * (1 - smooth(0.3, 0.7, u)) - 0.20 * smooth(0.6, 0.85, u) * (1 - smooth(0.85, 1, u));
      return { at: enu(mix(a.x, b.x, e), mix(a.y, b.y, e), mix(a.z, b.z, smooth(0.55, 1, u)) + 0.052 * Math.sin(Math.PI * u) + (roll > 0 ? 0.13 : -0.07) * Math.sin(roll)), pitch: mix(flat(a), flat(b), u) + roll, yaw: mix(a.yaw, b.yaw, u) };
    };
    return (t) => ({ feet: [foot(0, t), foot(1, t)], step: clamp((t - t0) / dt, -1, n), walkAmount: smooth(t0 - 1.2 * dt, t0, t) * (1 - smooth(t0 + (n - 1.6) * dt, t0 + (n - 0.2) * dt, t)) });
  }
  const step = beat / 4, outT = (t) => stride((t - shots[3].t0 - 0.06) / 1.74), runT = (t) => stride((t - shots[4].t0 + 0.04) / 0.92);
  const outPath = (t) => { const w = outT(t); return { x: mix(-1.22, -1.52, smooth(0.05, 0.55, w)) - 0.10 * smooth(0.72, 1, w), y: mix(-0.56, -3.30, w), yaw: mix(-0.14, -0.26, w), w }; };
  const runPath = (t) => { const w = runT(t), a = outPath(1e3), x = mix(a.x, -2.5, w), y = mix(a.y, -4.55, w); return { x, y, yaw: mix(mix(a.yaw, -0.61, smooth(0, 0.35, w)), -1.05, smooth(0.72, 1, w)), w }; };
  const outFeet = walker(outPath, T.latch + step, step, 9), runFeet = walker(runPath, T.rise - step, step, 5);
  const bodyAt = (q) => { const p = enu(q.x, q.y, 0); p.y = q.y > -2.6 ? -0.02 * smooth(-2.2, -2.45, q.y) : mix(-0.02, g(q.x, Math.min(q.y, -3.1)), smooth(-2.85, -3.25, q.y)); return p; };

  // ------------------------------------------------------------------ the wind's own story
  const windAt = (t) => ({ base: 0.035 + 0.05 * smooth(T.chime - 0.1, T.chime + 0.8, t), gusts: [
    { at: T.chime - 0.16, rise: 0.45, hold: 0.55, fall: 1.1, gain: 0.34 },
    { at: T.wind - 0.30, rise: 0.60, hold: 30, fall: 1, gain: 0.46, leaves: true },
    { at: T.rise - 0.10, rise: 0.55, hold: 0.45, fall: 1.7, gain: 0.42 },
  ] });
  const hourAt = (t) => 0.03 + 0.17 * smooth(0, shots[0].t1, t) + 0.30 * smooth(shots[1].t0, shots[2].t0, t) + 0.14 * smooth(shots[2].t0, shots[3].t0, t) + 0.36 * smooth(shots[3].t0, shots[4].t0 + 0.6, t);

  // ------------------------------------------------------------------ sewing
  const sew = ['stitch-1', 'stitch-2', 'stitch-3'].map((k) => T[k]);
  const liftAt = (t) => { let l = 1; for (const [i, s] of sew.entries()) l += ([0.55, 0.18, 0][i] - [1, 0.55, 0.18][i]) * spring(t - s + 0.03, 2.4, 0.62); return clamp(l, 0, 1.15); };
  const doneAt = (t) => (14 + sew.reduce((n, s) => n + 2 * ease((t - s) / 0.24), 0)) / 20;
  /** Needle in the kite frame, with a phase that dips before each beat and pulls on it. Between two stitches the hand travels. */
  const SPOTS = [[-0.42, -0.52], [0.34, -0.60], [0.02, -0.90]];
  const stitch = (k, ph) => {
    const base = K.patchAt(SPOTS[k][0] * 0.92, SPOTS[k][1] * 0.92);
    const down = smooth(-0.5, -0.16, ph) * (1 - smooth(-0.06, 0.10, ph)), pull = ph < 0 ? 0 : spring(ph * beat, 1.9, 0.72) * (1 - 0.35 * smooth(0.42, 0.62, ph)), dip = smooth(-0.16, -0.04, ph) * (1 - smooth(0, 0.08, ph));
    const rest = V(-0.06, -0.05, 0.05), tip = base.clone().add(rest.multiplyScalar(1 - down)).add(V(-0.135, -0.075, 0.085).multiplyScalar(pull)).add(V(0, 0, -0.016 * dip));
    return { tip, dir: V(-0.55, -0.65, 0.8).lerp(V(-0.65, -0.75, 0.55), pull * 0.7).normalize(), from: base.add(V(0, 0, 0.004)), pull, down };
  };
  const needleAt = (t) => {
    let k = 0; for (let i = 1; i < 3; i++) if (t > sew[i] - beat * 0.5) k = i;
    const ph = (t - sew[k]) / beat, a = stitch(k, ph), other = ph > 0 ? k + 1 : k - 1, W = 0.30;
    if (other < 0 || other > 2 || Math.abs(ph) < 0.5 - W) return a;
    const b = stitch(other, ph > 0 ? ph - 1 : ph + 1), f = ph > 0 ? 0.5 * ease((ph - 0.5 + W) / W) : 0.5 + 0.5 * (1 - ease((-ph - 0.5 + W) / W)), [p, q, w] = ph > 0 ? [a, b, f] : [b, a, f]; // w runs 0 to 1 across the half beat
    return { tip: p.tip.lerp(q.tip, w), dir: p.dir.lerp(q.dir, w).normalize(), from: p.from.lerp(q.from, w), pull: mix(p.pull, q.pull, w), down: mix(p.down, q.down, w) };
  };
  const toWorld = (p) => world.kiteToWorld(p);
  K.root.matrixAutoUpdate = true;

  // ------------------------------------------------------------------ shots
  const state = (t) => {
    const sh = shotAt(t), f = clamp((t - sh.t0) / (sh.t1 - sh.t0)), wind = windAt(t), W = { ...world.windBase, ...wind }, hour = hourAt(t);
    const s = { t, shot: sh.id, hour, wind, door: 0, lamp: smooth(-0.034, 0.022, t - T.lamp) * (1 + 0.08 * Math.exp(-Math.max(0, t - T.lamp) * 5) * Math.sin(Math.max(0, t - T.lamp) * 30)), chimes: [T.chime, T.chime + 1.3], shadow: { center: [0, -1, 1], radius: 11 }, people: {}, kite: { mode: 'hidden' }, focus: 12, aperture: 0, exposure: 1 };
    const C = direction.shots[sh.id].camera, D = direction.shots[sh.id], q = D.ease === 'linear' ? f : ease((f - (D.hold || 0)) / (1 - (D.hold || 0))), mixv = (a, b) => a.map((v, i) => v + (b[i] - v) * q); s.cam = { pos: enu(...mixv(C.from.position, C.to.position)), target: enu(...mixv(C.from.target, C.to.target)), fov: mix(C.from.fov, C.to.fov, q), roll: 0 };
    const sit = { at: enu(stool[0], stool[1], 0), yaw: E, sit: 1, seat: 0.46 };
    const lift = liftAt(t), bench = { mode: 'bench', lift, done: doneAt(t), tail: benchTail(t), tailFace: V(0, 1, 0) };
    if (sh.id === 'S1') {
      s.kite = { ...bench, lift: 1, done: 0.7 }; s.focus = 15; s.exposure = 0.86; s.shadow = { center: [0, 0, 1], radius: 14 };
    } else if (sh.id === 'S2') {
      K.setBelly(0.012); K.setPatch(lift, doneAt(t)); // the needle is placed on this frame's patch, never on the last one drawn
      const n = needleAt(t), snip = t - T.snip, cut = smooth(0, 0.10, snip), press = smooth(-0.30, -0.06, snip) * (1 - 0.0 * cut);
      s.kite = { ...bench, needle: { tip: n.tip, dir: n.dir, from: cut > 0.5 ? n.tip.clone().add(V(-0.03, -0.02, -0.06 - 0.05 * spring(snip, 2, 0.4))) : n.from } };
      s.pending = (w) => { // hands follow the needle and the cloth, which are only placed once the kite is
        const hand = toWorld(n.tip.clone().add(n.dir.clone().multiplyScalar(0.075))).add(V(0, 0.005, 0)), left = toWorld(V(-0.235, -0.10, 0.04)), leftPress = toWorld(K.patchAt(-0.55, 0.30).add(V(-0.03, 0.02, 0.05)));
        return { ...sit, lean: 0.345 + 0.015 * Math.sin(t * 2.2) - 0.06 * n.pull + 0.03 * n.down, twist: 0.07 - 0.12 * n.pull, headPitch: 0.18 - 0.10 * n.pull + 0.05 * n.down - 0.10 * smooth(0.0, 0.3, snip), headYaw: -0.34 + 0.08 * n.pull, headRoll: 0.05, look: [-0.1, -0.7], blink: blink(t, [3.05, 4.55]), smile: 0.26 + 0.35 * smooth(0.05, 0.35, snip), brow: -0.35 + 0.5 * smooth(0.05, 0.35, snip), right: hand, left: left.lerp(leftPress, press), wind: 0.02, w };
      };
      s.focus = 1.55; s.aperture = 5.0; s.exposure = 1.10; s.shadow = { center: [1.4, 0, 1], radius: 3.6 };
    } else if (sh.id === 'S3') {
      const up = spring(t - T['look-up'] + 0.06, 1.7, 0.66), sm = ease((t - T.smile + 0.10) / 0.35), w = strength(W, t, 2.4, 0);
      s.kite = { ...bench, lift: 0, done: 1 };
      s.people.tilly = { ...sit, lean: mix(0.20, 0.02, up) , twist: 0, headPitch: mix(0.32, -0.07, up) - 0.03 * sm, headYaw: mix(-0.05, 0.16, up), headRoll: mix(0.04, -0.07, sm), look: [mix(0, 0.35, up), mix(-0.9, 0.45, up)], blink: Math.max(blink(t, [T['look-up'] + 0.02]), blink(t, [T.smile + 0.36])), smile: 0.22 + 0.78 * sm, brow: -0.25 + 1.1 * up - 0.25 * sm, wind: 0.10 + 0.9 * w, left: enu(1.90, 0.24, 0.925), right: enu(1.92 + 0.02 * Math.sin(t * 3), -0.10 - 0.05 * Math.sin(t * 2.6), 0.945) };
      s.focus = 3.3; s.aperture = 6.0; s.exposure = 0.94; s.shadow = { center: [1.8, 0, 1.2], radius: 3.2 };
    } else if (sh.id === 'S4') {
      s.door = clamp(spring(t - T.latch, 1.15, 0.62), 0, 1.12); s.lamp = 1;
      const q0 = outPath(t), pos = bodyAt(q0), hd = q0.yaw, w2 = strength(W, t, -1.7, 3.3), take = spring(t - T.wind, 1.35, 0.55), pull = clamp(take);
      const kp = carry(pos, hd, t), kl = flight(t, pos); const k = lerp(kp.at, kl.at, pull), quat = kp.quat.clone().slerp(kl.quat, clamp(pull));
      s.kite = { mode: 'free', at: k, quat, lift: 0, done: 1, belly: mix(0.02, 0.09, pull), flutter: 0.3 + 1.4 * w2 * (1 - 0.5 * pull), tail: freeTail(t, (u) => (u < T.wind ? carry(pos, hd, u) : kitePath(u, pos, hd))), tailFace: V(0.3, 0.2, 1) };
      const handR = lerp(kp.hand, pos.clone().add(V(-0.30, 0.98, 0.12)), pull), gaze = clamp((t - T.wind + 0.1) / 0.35);
      s.people.tilly = { at: pos, yaw: hd, ...outFeet(t), lean: 0.03 - 0.10 * pull, twist: -0.20 * pull, headYaw: -0.38 * gaze, headPitch: 0.02 - 0.30 * gaze, smile: 0.55 + 0.45 * gaze, brow: 0.15 + 0.6 * gaze, blink: blink(t, [T.latch + 0.45]), wind: clamp(0.06 + 1.05 * w2), right: handR, left: pull > 0.02 ? lerp(pos.clone().add(V(0.22, 0.52, 0.06)), pos.clone().add(V(0.02, 0.80, 0.26)), pull) : null, look: [-0.5 * gaze, 0.4 * gaze] };
      if (pull > 0.05) { s.kite.string = [handR.clone(), k.clone()]; s.kite.sag = 0.06; s.kite.stringR = 0.004; }
      s.focus = 4.3; s.aperture = 2.2; s.exposure = 1.0; s.shadow = { center: [-1.7, -3, 1], radius: 6.0 };
    } else {
      const q0 = runPath(t), pos = bodyAt(q0), w2 = strength(W, t, pos.x, pos.z), kq = flight(t, pos), yaw = q0.yaw, run = runFeet(t), turn = (v) => v.applyAxisAngle(V(0, 1, 0), yaw + 1.05);
      s.door = 1; s.lamp = 0.6;
      const hand = pos.clone().add(turn(V(-0.19, 0.99 + 0.025 * Math.sin(t * 2.4), 0.15))), hand2 = pos.clone().add(turn(V(-0.20, 0.86 + 0.025 * Math.sin(t * 2.4 + 0.6), 0.06))), tug = spring(t - T.rise, 1.4, 0.5);
      s.kite = { mode: 'free', at: kq.at, quat: kq.quat, lift: 0, done: 1, belly: 0.10 + 0.02 * Math.sin(t * 3.1), flutter: 0.45 + 0.8 * w2, tail: freeTail(t, (u) => flight(u, bodyAt(runPath(u)))), tailFace: V(0.2, 0.3, 1), string: [hand.clone(), kq.at.clone().add(V(0.02, -0.10, 0.02))], sag: 0.30 - 0.12 * tug, stringR: 0.0075 };
      s.people.tilly = { at: pos, yaw, ...run, lean: -0.08 - 0.06 * tug + 0.16 * run.walkAmount, twist: 0.05, headYaw: -0.25, headPitch: -0.34 - 0.06 * tug, smile: 1, brow: 0.8, wind: clamp(0.15 + 0.95 * w2), right: hand2, left: hand, blink: blink(t, [10.4, 11.5]) };
      s.focus = 9; s.aperture = 0.6; s.exposure = 1.0; s.shadow = { center: [-3, -2, 1], radius: 11 };
    }
    return s;
  };
  const blink = (t, at0) => { let b = 0; for (const q of at0) b = Math.max(b, smooth(-0.07, 0, t - q) * (1 - smooth(0.03, 0.12, t - q))); return b; };
  // Tail on the bench: it runs off the edge toward her lap and hangs.
  function benchTail(t) { const o = world.anchors.benchTop, foot = toWorldBench(V(0, -K.D, 0)), q = [[-0.02, 0.06], [-0.10, 0.10], [-0.19, 0.16], [-0.15, 0.24], [-0.02, 0.27], [0.08, 0.31], [0.04, 0.37]]; const p = [foot]; q.forEach(([x, z], i) => p.push(V(o.x + x, o.y + 0.012 + (i === 0 ? 0.004 : 0), o.z + 0.62 + z))); void t; return p; }
  function toWorldBench(p) { return p.clone().applyMatrix4(world.anchors.kiteBench()); }
  // Carried at her right side, face outward.
  function carry(pos, yaw, t) {
    const out = ease((-2.78 - toY(pos)) / 0.48);
    const c = Math.cos(yaw), n = Math.sin(yaw), R = (x, y, z) => pos.clone().add(V(x * c + z * n, y, -x * n + z * c)); const bob = 0.012 * Math.sin(t * 9.5);
    const at0 = R(mix(-0.345, -0.46, out), 0.72 + bob, mix(0.02, 0.12, out)), e = new THREE.Euler(mix(0, -0.10, out), mix(-Math.PI / 2, yaw - 0.42, out), mix(0.30, 0.42, out), 'YXZ'); return { at: at0, quat: new THREE.Quaternion().setFromEuler(e), hand: R(mix(-0.315, -0.30, out), 0.60 + bob, mix(0.06, 0.14, out)) };
  }
  // Free flight: downwind and up, with a spring at the top and a slow figure-eight.
  /** Distance walked, 0 to 1: up to speed in a quarter of the time, slowing over the last third. */
  function stride(f) { const u = clamp(f), a = 0.22, b = 0.34, v = 1 / (1 - a / 2 - b / 2); return u < a ? (v * u * u) / (2 * a) : u < 1 - b ? v * (u - a / 2) : 1 - (v * (1 - u) * (1 - u)) / (2 * b); }
  function toY(pos) { return -pos.z; }
  function flight(t, from) {
    const a = t - T.wind, up = 1 - Math.exp(-Math.max(0, a) * 1.0), go = spring(Math.max(0, t - T.rise + 0.5), 0.36, 0.72), w = world.windDir3;
    const reach = 0.95 * up + 2.2 * go, h = 0.95 + 0.62 * up + 2.28 * go, sway = 0.10 * up + 0.22 * go;
    const p = from.clone().addScaledVector(w, reach).add(V(0, h, 0)).add(V(0.10 * Math.sin(a * 1.9), 0.16 * Math.sin(a * 2.6 + 0.8) * go, sway * Math.sin(a * 1.55)));
    // Faces the hand that holds it, leaning back into the wind; rolls with its sway.
    const look = from.clone().add(V(0, 0.9, 0)).sub(p).normalize(), nose = V(0, 1, 0).addScaledVector(w, 0.40).normalize(), z = look.clone().lerp(V(-0.14, -0.22, 1), 0.80).normalize(), x = new THREE.Vector3().crossVectors(nose, z).normalize(), y = new THREE.Vector3().crossVectors(z, x).normalize();
    const q = new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(x, y, z)).multiply(new THREE.Quaternion().setFromAxisAngle(V(0, 0, 1), 0.15 * Math.cos(a * 1.55 + 0.5) * Math.min(1, up + go) + 0.07 * Math.sin(a * 2.9)));
    return { at: p, quat: q };
  }
  function kitePath(u, pos, hd) { const kp = carry(pos, hd, u), kl = flight(u, pos), p = clamp(spring(u - T.wind, 1.35, 0.55)); return { at: lerp(kp.at, kl.at, p), quat: kp.quat.clone().slerp(kl.quat, p) }; }
  // The tail follows where the kite's foot was a moment ago, falls a little and streams downwind.
  function freeTail(t, poseAt) {
    const pts = [], w = world.windDir3, W = { ...world.windBase, ...windAt(t) };
    for (let i = 0; i <= 10; i++) { const f = i / 10, u = t - f * 0.42, q = poseAt(u), foot = V(0, -K.D, 0).applyQuaternion(q.quat).add(q.at), s = clamp(strength(W, u, foot.x, foot.z)); pts.push(foot.add(V(0, -f * mix(1.02, 0.52, s), 0)).addScaledVector(w, f * mix(0.05, 0.86, s)).add(V(0.05 * Math.sin(t * 5.2 - f * 6.5) * f, 0.05 * Math.sin(t * 6.1 - f * 7) * f, 0.09 * Math.sin(t * 4.4 - f * 5.5) * f))); }
    return pts;
  }

  const setTime = (t) => {
    const u = clamp(t, 0, dur - 1 / fps / 2), s = state(u);
    if (s.pending) { world.apply({ ...s, people: {} }); s.people.tilly = s.pending(); }
    world.apply(s);
    return s;
  };
  return { duration: dur, fps, frames: timing.frames, shots, events: T, state, setTime, shotAt, beats: timing.events.map((e) => ({ t: e.frame / fps, id: e.id, caption: e.id })) };
}

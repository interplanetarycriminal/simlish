// State machine, event schedule and fixed-step game simulation. No Three.js, no wall clock, no randomness.
// The same code runs in the page and in Node checks.

export const STATES = ['grounded', 'liftoff', 'hover', 'landing'];
export const INPUTS = ['lift', 'land', 'move', 'end'];

// The only legal moves. `end` is sent by the clock when a one-shot action finishes.
const TABLE = {
  grounded: { lift: 'liftoff' },
  liftoff: { end: 'hover' },
  hover: { land: 'landing', move: 'hover' },
  landing: { end: 'grounded' },
};

export function transition(state, input, ctx = {}) {
  if (!STATES.includes(state)) return { ok: false, state, reason: `unknown state ${state}` };
  if (!INPUTS.includes(input)) return { ok: false, state, reason: `unknown input ${input}` };
  const next = TABLE[state][input];
  if (!next) return { ok: false, state, reason: `${input} is not valid while ${state}` };
  if (state === 'hover' && input === 'land' && ctx.overGround === false) return { ok: false, state, reason: 'no ground below' };
  if (input === 'end' && ctx.clockOwned !== true) return { ok: false, state, reason: 'end belongs to the clock' };
  return { ok: true, state: next, reason: null };
}

/** Action clock: which baked clip plays in a state. Grounded holds the last frame of landing, which equals lift-off frame 0. */
export const CLIP_OF = { grounded: null, liftoff: 'liftoff', hover: 'hover', landing: 'landing' };

/** Every event of one action instance that falls in (from, to] on the action's own clock. Loops repeat every cycle. */
export function eventsBetween(manifest, action, from, to, duration, loop) {
  const list = manifest.events.filter((e) => e.action === action);
  const out = [];
  if (!loop) {
    for (const e of list) if (e.time > from && e.time <= to) out.push({ ...e, cycle: 0, at: e.time });
  } else {
    const first = Math.max(0, Math.floor(from / duration)), last = Math.floor(to / duration);
    for (let c = first; c <= last; c++) for (const e of list) {
      const at = c * duration + e.time;
      if (at > from && at <= to) out.push({ ...e, cycle: c, at });
    }
  }
  return out.sort((a, b) => a.at - b.at || a.id.localeCompare(b.id));
}

export const STEP = 1 / 120;

/**
 * Fixed-step simulation. Inputs are data: { t, type, x?, z? }. seek(t) replays from the nearest checkpoint, so the state
 * at t depends only on the input log. Lift, height and contact come from the clips; only horizontal motion is integrated.
 */
export class Sim {
  constructor({ durations, manifest, world }) {
    this.durations = durations;
    this.manifest = manifest;
    this.world = world;
    this.inputs = [];
    this.reset();
  }

  initial() {
    return { n: 0, state: 'grounded', since: 0, x: 0, z: 0, vx: 0, vz: 0, heading: 0, leanP: 0, leanR: 0, mx: 0, mz: 0, next: 0, fired: 0,
      lit: this.world.beacons.map(() => 0), track: [], rejected: 0 };
  }

  reset() {
    this.s = this.initial();
    this.log = [];        // every accepted and rejected input
    this.events = [];     // every fired event
    this.path = [];       // actor samples for particles
    this.checkpoints = [];
    this.transitions = [];
    this.record();
  }

  get t() { return this.s.n * STEP; }

  push(type, data = {}) { this.inputs.push({ t: this.t, type, ...data }); }

  overGround() { const w = this.world; return Math.hypot(this.s.x - w.pad.x, this.s.z - w.pad.z) <= w.pad.r; }

  apply(input) {
    const s = this.s;
    if (input.type === 'move') { // a stick position is remembered; it only acts while hovering
      const x = input.x || 0, z = input.z || 0, len = Math.max(1, Math.hypot(x, z));
      s.mx = x / len; s.mz = z / len;
      if (s.mx === 0 && s.mz === 0) return;
    }
    const r = transition(s.state, input.type, { overGround: this.overGround(), clockOwned: false });
    this.log.push({ t: this.t, input: input.type, from: s.state, ok: r.ok, reason: r.reason });
    if (!r.ok) { s.rejected++; return; }
    if (r.state !== s.state) this.enter(r.state);
  }

  enter(state) {
    const s = this.s;
    this.transitions.push({ t: this.t, from: s.state, to: state });
    s.state = state;
    s.since = s.n;
    const clip = CLIP_OF[state];
    s.track = [...s.track.filter((a) => this.t - a.start < 12), { action: clip || 'grounded', start: this.t }];
    if (clip) this.fire(clip, -1e-9, 0);
  }

  fire(clip, from, to) {
    for (const e of eventsBetween(this.manifest, clip, from, to, this.durations[clip], clip === 'hover')) {
      this.events.push({ t: this.t, id: e.id, action: clip, event: e.event, at: e.at, cycle: e.cycle });
      this.s.fired++;
    }
  }

  step() {
    const s = this.s;
    while (s.next < this.inputs.length && this.inputs[s.next].t <= this.t + 1e-9) this.apply(this.inputs[s.next++]);
    s.n++;
    const clip = CLIP_OF[s.state], local = (s.n - s.since) * STEP;
    if (clip) {
      this.fire(clip, (s.n - 1 - s.since) * STEP, local);
      if (clip !== 'hover' && local >= this.durations[clip] - 1e-9) {
        const r = transition(s.state, 'end', { clockOwned: true });
        this.enter(r.state);
      }
    }
    // Horizontal flight: critically damped toward the stick, gentle pull back inside the bay.
    const fly = s.state === 'hover';
    const tx = fly ? s.mx * 5.2 : 0, tz = fly ? s.mz * 5.2 : 0;
    const k = 1 - Math.exp(-STEP * (fly ? 2.2 : 5));
    s.vx += (tx - s.vx) * k; s.vz += (tz - s.vz) * k;
    if (s.state === 'grounded' || s.state === 'landing') { const h = Math.exp(-STEP * 6); s.vx *= h; s.vz *= h; }
    if (s.state === 'grounded') { s.vx = 0; s.vz = 0; }
    s.x += s.vx * STEP; s.z += s.vz * STEP;
    const d = Math.hypot(s.x, s.z), R = this.world.radius;
    if (d > R) { s.x *= R / d; s.z *= R / d; }
    const sp = Math.hypot(s.vx, s.vz);
    if (fly && sp > 0.4) {
      const want = Math.atan2(s.vx, s.vz);
      const diff = Math.atan2(Math.sin(want - s.heading), Math.cos(want - s.heading));
      s.heading += diff * (1 - Math.exp(-STEP * 3.0));
    }
    const c = Math.cos(s.heading), q = Math.sin(s.heading);
    const fwd = s.vx * q + s.vz * c, side = s.vx * c - s.vz * q;
    const lk = 1 - Math.exp(-STEP * 4);
    s.leanP += ((fly ? fwd * 0.062 : 0) - s.leanP) * lk;
    s.leanR += ((fly ? -side * 0.055 : 0) - s.leanR) * lk;
    this.world.beacons.forEach((b, i) => {
      if (fly && !s.lit[i] && Math.hypot(s.x - b.x, s.z - b.z) < 3.2) s.lit[i] = this.t;
    });
    this.record();
  }

  record() {
    const s = this.s;
    if (s.n % 4 === 0) this.path.push({ t: this.t, x: s.x, z: s.z, h: s.heading, p: s.leanP, r: s.leanR });
    if (s.n % 120 === 0) this.checkpoints.push({ n: s.n, s: structuredClone(s), log: this.log.length, ev: this.events.length, path: this.path.length, tr: this.transitions.length });
  }

  advance(t) { while (this.t + STEP <= t + 1e-9) this.step(); }

  /** Rebuild the state at t from the input log. */
  seek(t) {
    if (t < this.t) {
      const cp = [...this.checkpoints].reverse().find((c) => c.n * STEP <= t + 1e-9);
      this.s = structuredClone(cp.s);
      this.log.length = cp.log; this.events.length = cp.ev; this.path.length = Math.min(this.path.length, cp.path); this.transitions.length = cp.tr;
      this.checkpoints = this.checkpoints.filter((c) => c.n <= cp.n);
    }
    this.advance(t);
  }

  actorAt(t) {
    const P = this.path;
    if (!P.length || t <= P[0].t) return P[0] || { x: 0, z: 0, h: 0, p: 0, r: 0 };
    const last = P[P.length - 1];
    if (t >= last.t) return { x: this.s.x, z: this.s.z, h: this.s.heading, p: this.s.leanP, r: this.s.leanR };
    const i = Math.min(P.length - 2, Math.floor((t - P[0].t) / (STEP * 4)));
    const a = P[i], b = P[i + 1], f = (t - a.t) / (b.t - a.t);
    return { x: a.x + (b.x - a.x) * f, z: a.z + (b.z - a.z) * f, h: a.h + (b.h - a.h) * f, p: a.p + (b.p - a.p) * f, r: a.r + (b.r - a.r) * f };
  }

  digest() {
    const s = this.s, f = (v) => v.toFixed(5);
    return [s.n, s.state, f(s.x), f(s.z), f(s.heading), f(s.leanP), s.fired, s.rejected, s.lit.map((v) => v.toFixed(3)).join('/')].join('|');
  }
}

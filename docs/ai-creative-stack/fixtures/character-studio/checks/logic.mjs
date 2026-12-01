// State machine, event schedule and replay checks. No browser. Expectations are written out here by hand or recomputed
// from the manifest and the animator's clip lengths; they never come from the code under test.
import * as M from '../web/machine.js';

const WORLD = { pad: { x: 0, z: 0, r: 3.6 }, radius: 30, beacons: [{ x: 15, z: -13 }, { x: 22, z: 4 }, { x: 13, z: 19 }] };

/** The contract as a table: every state and input, who sends it, and what must happen. */
const EXPECT = [
  ['grounded', 'lift', {}, 'liftoff'], ['grounded', 'land', {}, null], ['grounded', 'move', {}, null], ['grounded', 'end', { clockOwned: true }, null],
  ['liftoff', 'lift', {}, null], ['liftoff', 'land', {}, null], ['liftoff', 'move', {}, null], ['liftoff', 'end', { clockOwned: true }, 'hover'], ['liftoff', 'end', { clockOwned: false }, null],
  ['hover', 'lift', {}, null], ['hover', 'land', { overGround: true }, 'landing'], ['hover', 'land', { overGround: false }, null], ['hover', 'move', {}, 'hover'], ['hover', 'end', { clockOwned: true }, null],
  ['landing', 'lift', {}, null], ['landing', 'land', {}, null], ['landing', 'move', {}, null], ['landing', 'end', { clockOwned: true }, 'grounded'], ['landing', 'end', { clockOwned: false }, null],
  ['grounded', 'jump', {}, null], ['swimming', 'lift', {}, null],
];

export function tableCheck(transition) {
  const bad = [];
  for (const [state, input, ctx, want] of EXPECT) {
    const r = transition(state, input, ctx);
    const ok = want === null ? r.ok === false && r.state === state && !!r.reason : r.ok === true && r.state === want;
    if (!ok) bad.push(`${state}+${input}: wanted ${want}, got ${r.ok ? r.state : 'rejected'}`);
  }
  return { pass: bad.length === 0, bad, cases: EXPECT.length };
}

/** Event schedule under many ways of cutting the same clock. Expected list and counts come from the manifest alone. */
export function scheduleCheck(eventsBetween, manifest, durations) {
  const bad = [];
  let runs = 0;
  let seed = 12345;
  const rnd = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
  for (const [action, D] of Object.entries(durations)) {
    const loop = action === 'hover', total = loop ? D * 3 : D;
    const list = manifest.events.filter((e) => e.action === action);
    const expect = new Map(list.map((e) => [e.id, loop ? [0, 1, 2].map((c) => c * D + e.time).filter((x) => x <= total) : [e.time]]));
    if (loop) for (const e of list) if (e.time === 0) expect.get(e.id).push(3 * D); // the cycle that begins exactly at the end
    const cuts = [];
    for (const hz of [120, 60, 24, 7]) cuts.push(Array.from({ length: Math.ceil(total * hz) }, (_, i) => Math.min(total, (i + 1) / hz)));
    cuts.push([total]);
    cuts.push([...new Set(list.map((e) => e.time).filter((x) => x > 0)), total].sort((a, b) => a - b)); // cuts exactly on event times
    for (let k = 0; k < 40; k++) { const c = Array.from({ length: 3 + Math.floor(rnd() * 40) }, () => rnd() * total).sort((a, b) => a - b); cuts.push([...c, total]); }
    for (const c of cuts) {
      runs++;
      const got = new Map();
      let from = -1e-9;
      for (const to of [0, ...c]) { if (to < from) continue; for (const e of eventsBetween(manifest, action, from, to, D, loop)) got.set(e.id, [...(got.get(e.id) || []), e.at]); from = to; }
      for (const [id, want] of expect) {
        const g = (got.get(id) || []).sort((a, b) => a - b);
        if (g.length !== want.length || g.some((x, i) => Math.abs(x - want[i]) > 1e-9)) bad.push(`${id}: wanted ${want.length} at ${want.map((x) => x.toFixed(3))}, got ${g.length}`);
      }
    }
  }
  return { pass: bad.length === 0, bad: bad.slice(0, 5), failures: bad.length, runs };
}

const newSim = (manifest, durations) => new M.Sim({ durations, manifest, world: WORLD });

/** Play a scripted session and a long random one. */
export function simCheck(manifest, durations) {
  const out = {};
  const script = [[0.5, 'land'], [0.6, 'move', { x: 1 }], [1.0, 'lift'], [1.5, 'lift'], [2.0, 'land'], [2.5, 'move', { x: 0.3, z: 0 }],
    [4.5, 'move', { x: 1, z: 0.1 }], [5.5, 'lift'], [9.0, 'land'], [9.2, 'move', { x: -1, z: -0.12 }], [13.6, 'move', { x: 0, z: 0 }], [15.2, 'land'], [15.6, 'lift'], [15.8, 'move', { x: 1 }], [19.0, 'land']];
  const sim = newSim(manifest, durations);
  for (const [t, type, d] of script) { sim.advance(t); sim.push(type, d); }
  sim.advance(22);
  const reached = new Set(['grounded', ...sim.transitions.map((x) => x.to)]);
  out.reaches_every_state = M.STATES.every((s) => reached.has(s));
  const path = sim.transitions.map((x) => `${x.from}>${x.to}`).join(' ');
  out.path = path;
  out.expected_path = path === 'grounded>liftoff liftoff>hover hover>landing landing>grounded';
  const rej = sim.log.filter((x) => !x.ok).map((x) => `${x.from}+${x.input}`);
  out.rejected = rej;
  out.rejects_invalid = ['grounded+land', 'grounded+move', 'liftoff+lift', 'liftoff+land', 'liftoff+move', 'hover+lift', 'hover+land', 'landing+lift', 'landing+move'].every((k) => rej.includes(k));
  out.off_pad_reason = sim.log.find((x) => x.from === 'hover' && x.input === 'land' && !x.ok)?.reason === 'no ground below';

  // Every event instance in the session, exactly once, at start + event time (one step of 1/120 s at most).
  const spans = sim.transitions.map((x, i) => ({ action: x.to, start: x.t, end: sim.transitions[i + 1]?.t ?? sim.t }));
  let wrong = 0, n = 0;
  for (const s of spans) {
    if (s.action === 'grounded') continue;
    const D = durations[s.action];
    for (const e of manifest.events.filter((q) => q.action === s.action)) {
      const want = [];
      if (s.action === 'hover') { for (let c = 0; s.start + c * D + e.time <= s.end + 1e-9; c++) want.push(s.start + c * D + e.time); } else want.push(s.start + e.time);
      const got = sim.events.filter((x) => x.id === e.id && x.t >= s.start - 1e-9 && x.t <= s.end + M.STEP + 1e-9);
      n += want.length;
      if (got.length !== want.length || got.some((g, i) => g.t < want[i] - 1e-6 || g.t > want[i] + M.STEP + 1e-6)) wrong++;
    }
  }
  out.session_events = sim.events.length;
  out.events_exactly_once = wrong === 0 && n === sim.events.length;

  // Replay: rebuilding from the input log, and seeking backwards and forwards, gives the same digest.
  const d22 = sim.digest();
  const again = newSim(manifest, durations);
  again.inputs = sim.inputs.map((x) => ({ ...x }));
  again.advance(22);
  out.replay_same = again.digest() === d22 && again.events.length === sim.events.length;
  const probes = [3.1, 7.77, 14.2, 18.5], order = [14.2, 3.1, 18.5, 7.77], ref = {};
  for (const t of probes) { const f = newSim(manifest, durations); f.inputs = sim.inputs.map((x) => ({ ...x })); f.advance(t); ref[t] = f.digest(); }
  out.seek_same = order.every((t) => { again.seek(t); return again.digest() === ref[t]; });
  again.seek(22);
  out.seek_back_to_end = again.digest() === d22 && again.events.length === sim.events.length;

  // Random sessions: the machine never leaves its four states, height-owning states never move sideways, and the clock alone ends actions.
  let seed = 7, badFuzz = 0, presses = 0;
  const rnd = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
  const legal = new Set(['grounded>liftoff', 'liftoff>hover', 'hover>landing', 'landing>grounded']);
  for (let k = 0; k < 60; k++) {
    const s = newSim(manifest, durations);
    while (s.t < 25) {
      const r = rnd();
      s.push(r < 0.4 ? 'lift' : r < 0.7 ? 'land' : r < 0.95 ? 'move' : 'end', { x: rnd() * 2 - 1, z: rnd() * 2 - 1 });
      presses++;
      const before = { state: s.s.state, x: s.s.x, z: s.s.z };
      s.advance(s.t + rnd() * 0.8);
      if (before.state === 'grounded' && s.s.state === 'grounded' && (Math.abs(before.x - s.s.x) > 1e-9 || Math.abs(before.z - s.s.z) > 1e-9)) badFuzz++;
    }
    if (s.transitions.some((x) => !legal.has(`${x.from}>${x.to}`))) badFuzz++;
    if (s.log.some((x) => x.input === 'end' && x.ok)) badFuzz++;
    const g = s.transitions.filter((x) => x.to === 'hover');
    for (const x of g) { const l = s.transitions.filter((y) => y.to === 'liftoff' && y.t < x.t).pop(); if (Math.abs(x.t - l.t - durations.liftoff) > M.STEP + 1e-6) badFuzz++; }
  }
  out.fuzz = { sessions: 60, presses, bad: badFuzz };
  out.fuzz_ok = badFuzz === 0;
  const keys = ['reaches_every_state', 'expected_path', 'rejects_invalid', 'off_pad_reason', 'events_exactly_once', 'replay_same', 'seek_same', 'seek_back_to_end', 'fuzz_ok'];
  out.pass = keys.every((k) => out[k] === true);
  return out;
}

/** Planted defects for the checkers above. Each must be caught. */
export function planted(manifest, durations) {
  const lax = (s, i, c) => (s === 'liftoff' && i === 'land' ? { ok: true, state: 'landing', reason: null } : M.transition(s, i, c));
  const noGround = (s, i, c) => M.transition(s, i, { ...c, overGround: true });
  const closed = (man, a, f, t, D, loop) => { // both ends closed: fires twice on a boundary
    const r = M.eventsBetween(man, a, f, t, D, loop), extra = man.events.filter((e) => e.action === a && Math.abs(e.time - f) < 1e-12).map((e) => ({ ...e, at: e.time }));
    return [...r, ...extra];
  };
  const skip = (man, a, f, t, D, loop) => M.eventsBetween(man, a, f, t, D, loop).filter((e) => e.cycle === 0); // forgets later loop cycles
  return {
    machine_allows_land_during_liftoff: !tableCheck(lax).pass,
    machine_ignores_ground: !tableCheck(noGround).pass,
    schedule_fires_twice_on_boundaries: !scheduleCheck(closed, manifest, durations).pass,
    schedule_forgets_loops: !scheduleCheck(skip, manifest, durations).pass,
  };
}
export { M };

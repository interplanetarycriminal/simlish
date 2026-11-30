// Story time to lesson state, as a pure function of (T, learner events). See docs/contracts/time-contract.md.
//
// Presentation time T and model time are different clocks. Each stage declares `rate`, model seconds per story
// second. Rate changes are eased over EASE story seconds so wheels speed up and slow down instead of snapping. The
// integral is closed form, so any T can be reached directly, in any order.
//
// A stage's beat is a settled moment. Its transition (caption, input changes, camera, layers, rate) runs during the
// LEAD seconds before the beat, and the caption changes first, so no caption is ever shown over numbers it is not about.
//
// Events are data at story times: scripted input changes at stage starts, and whatever the learner did. The last
// event before T wins. A model may export rephase(from, seconds, to): the model time at which the new inputs show
// the same pose, so changing a speed does not make the picture jump.
export const EASE = 0.6;
export const LEAD = 1.2;
export const LAYER_FADE = 0.7;

const clamp01 = (x) => (x < 0 ? 0 : x > 1 ? 1 : x);
const smooth = (x) => { const u = clamp01(x); return u * u * (3 - 2 * u); };
const smoothIntegral = (x) => { const u = clamp01(x); return u * u * u - (u * u * u * u) / 2; };

export function buildTimeline(lesson, rephase) {
  const defaults = Object.fromEntries(lesson.inputs.map((i) => [i.name, i.default]));
  let clock = 0;
  const stages = lesson.story.stages.map((s, index) => {
    const start = clock;
    clock += s.seconds;
    return { ...s, index, start, enter: index ? start - LEAD : 0, end: clock, gate: s.predict ? start + s.predict.after : null };
  });
  const duration = clock;

  // Rate change points.
  const changes = [];
  let previous = null;
  const change = (t, to) => { changes.push({ t, from: previous ?? to, to }); previous = to; };
  for (const s of stages) {
    change(s.enter, s.predict ? (s.predict.rate_before ?? 0) : s.rate);
    if (s.predict) change(s.gate, s.rate);
  }
  const baseSim = (T) => {
    let sim = changes[0].to * T;
    for (const c of changes.slice(1)) if (T > c.t) {
      const u = T - c.t;
      sim += (c.to - c.from) * (EASE * smoothIntegral(u / EASE) + Math.max(0, u - EASE));
    }
    return sim;
  };

  // Scripted events run inside the transition, so a stage's beat is settled.
  const scripted = [];
  for (const s of stages) for (const [input, v] of Object.entries(s.set || {})) {
    const to = typeof v === 'object' ? v.to : v;
    const over = typeof v === 'object' ? v.over || 0 : 0;
    scripted.push({ t: s.enter + over, start: s.enter, input, to, over });
  }
  const spec = Object.fromEntries(lesson.inputs.map((i) => [i.name, i]));
  const snap = (name, v) => {
    const { min, max, step } = spec[name];
    return Math.min(max, Math.max(min, Number((Math.round((v - min) / step) * step + min).toFixed(9))));
  };

  /** Inputs at T. Events at or before T apply in time order; at the same T a learner event outranks the script. */
  function inputsAt(T, events = []) {
    const list = [
      ...scripted.filter((e) => e.start <= T).map((e) => ({ ...e, order: e.start, rank: 0 })),
      ...events.filter((e) => e.input && e.t <= T).map((e) => ({ ...e, order: e.t, rank: 1 })),
    ].sort((a, b) => a.order - b.order || a.rank - b.rank);
    const v = { ...defaults };
    for (const e of list) v[e.input] = e.over && T < e.t ? snap(e.input, v[e.input] + (e.to - v[e.input]) * smooth((T - e.start) / e.over)) : e.to;
    return v;
  }

  /** Model seconds at T: replay the events that change the pose, keeping the pose continuous across each. */
  function simAt(T, events = []) {
    if (!rephase) return baseSim(T);
    const times = [...new Set([...scripted, ...events.filter((e) => e.input)].map((e) => e.t))].filter((t) => t <= T).sort((a, b) => a - b);
    let offset = 0;
    for (const t of times) {
      // Inputs just before t: everything strictly earlier. (A learner event replaces the value in place.)
      const before = inputsAt(t - 1e-7, events), after = inputsAt(t, events);
      if (Object.keys(after).every((k) => after[k] === before[k])) continue;
      const s = baseSim(t) + offset;
      offset += rephase(before, s, after) - s;
    }
    return baseSim(T) + offset;
  }

  const stageAt = (T) => stages.findLast((s) => T >= s.enter - 1e-9) || stages[0];

  /** Everything the page needs at story time T. */
  function at(T, events = []) {
    const stage = stageAt(T);
    const layers = {};
    for (const name of lesson.story.layers || []) {
      let v = 0;
      for (const s of stages) {
        const shown = (s.show || []).includes(name) ? 1 : 0;
        if (s.index === 0) v = shown;
        else if (T >= s.enter) v += (shown - v) * smooth((T - s.enter) / LAYER_FADE);
        // Layers that belong to the answer appear only after the question.
        if (s.predict && (s.predict.show || []).includes(name) && T > s.gate) v += (1 - v) * smooth((T - s.gate) / LAYER_FADE);
      }
      layers[name] = Math.round(v * 1e6) / 1e6;
    }
    const home = { x: 0, y: 0, zoom: 1, pull: 0 };   // pull 0 keeps the lesson's own framing, 1 centers (x, y)
    let camera = home;
    for (const s of stages) {
      const to = { ...home, ...(s.camera || {}) };
      if (s.index === 0) camera = to;
      else if (T >= s.enter) {
        const u = smooth((T - s.enter) / LEAD);
        // Zoom moves on a log scale so the move feels even.
        camera = { x: camera.x + (to.x - camera.x) * u, y: camera.y + (to.y - camera.y) * u, pull: camera.pull + (to.pull - camera.pull) * u, zoom: camera.zoom * (to.zoom / camera.zoom) ** u };
      }
    }
    const answered = stage.predict ? events.findLast((e) => e.predict === stage.id && e.t <= T + 1e-9) || null : null;
    const beforeGate = !!stage.predict && T <= stage.gate + 1e-9;
    const revealed = !stage.predict || !beforeGate || !!answered;
    return { T, stage, inputs: inputsAt(T, events), sim: simAt(T, events), layers, camera, beforeGate, answered, revealed, hidden: revealed ? [] : stage.predict.hide || [] };
  }

  const beats = stages.map((s) => ({ t: s.start, id: s.id, caption: s.caption, waits: s.predict ? 'prediction' : null }));
  return { stages, duration, beats, baseSim, inputsAt, simAt, stageAt, at, snap, defaults };
}

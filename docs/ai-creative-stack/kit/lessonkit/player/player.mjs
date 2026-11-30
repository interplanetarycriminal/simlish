// The shared lesson player. One model, one sampled state, every output.
//
//   mount({ root, lesson, model, view })
//
// The player keeps three things: the story time T, a log of what the learner did (data at story times) and whether the
// clock runs. Everything on screen is computed from them: inputs and model time from the timeline, state from
// model.sample, then the figure, the readouts, the words and the captions from that one state. Views get state and draw.
//
// window.__scene follows docs/contracts/time-contract.md: setTime, seek, setBeat, beats, duration, digest.
import { buildTimeline } from './timeline.mjs';
import { getPath, compile } from './expr.mjs';
import { formatNumber, fillTemplate } from './format.mjs';

const SVG = 'http://www.w3.org/2000/svg';
const el = (tag, attrs = {}, ...children) => {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === 'text') node.textContent = v;
    else if (k.startsWith('on')) node.addEventListener(k.slice(2), v);
    else if (v === true) node.setAttribute(k, '');
    else if (v !== false && v != null) node.setAttribute(k, v);
  }
  node.append(...children.filter((c) => c != null));
  return node;
};
/** Make an SVG element under `parent`. */
export const s = (parent, tag, attrs = {}) => {
  const node = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs)) if (k === 'text') node.textContent = v; else node.setAttribute(k, v);
  parent?.append(node);
  return node;
};
const clock = (t) => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`;

export async function mount({ root, lesson, model, view }) {
  const params = new URLSearchParams(location.search);
  const film = params.has('film');
  const timeline = buildTimeline(lesson, model.rephase);
  const { stages, duration, beats } = timeline;
  const open_ = !!stages.at(-1).open;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const spec = Object.fromEntries(lesson.inputs.map((i) => [i.name, i]));

  // ---- the whole of the player's state ----
  let T = 0;
  let events = [];
  let playing = null;                                // { from: T, at: performance.now() } while the clock runs
  let sampleModel = model.sample;                    // replaced only by the checker's hook

  // ---- page ----
  document.title = `${lesson.title}: ${lesson.question}`;
  document.documentElement.classList.toggle('film', film);
  const uid = (n) => `lk-${n}`;

  const svg = s(null, 'svg', { class: 'lk-svg', role: 'img', 'aria-labelledby': uid('figname'), 'aria-describedby': uid('words'), 'data-figure': '' });
  s(svg, 'title', { id: uid('figname'), text: lesson.figure.name });
  const defs = s(svg, 'defs');
  const world = s(svg, 'g', { 'data-world': '' });
  const grid = s(world, 'path', { class: 'lk-grid', 'data-grid': '' });
  const gridMajor = s(world, 'path', { class: 'lk-grid lk-grid-major' });
  const overlay = s(svg, 'g', { 'data-overlay': '' });
  const drawing = view.mount({ world: s(world, 'g'), overlay, defs, s, lesson });

  const words = el('p', { id: uid('words'), class: 'lk-words' });
  const readoutCells = lesson.readouts.map((r) => {
    const out = el('output', { 'data-readout': r.value, 'data-digits': r.digits });
    return { r, out, cell: el('div', { class: `lk-cell ink-${r.ink || 'plain'}` }, el('dt', { text: r.label }), el('dd', {}, out, el('span', { class: 'lk-unit', text: r.unit ? `\u2009${r.unit}` : '' }))) };
  });
  const problem = el('p', { class: 'lk-problem', role: 'alert', hidden: true });
  const plate = el('section', { class: 'lk-plate', 'aria-label': 'Figure and readouts' },
    el('figure', { class: 'lk-figure' }, el('div', { class: 'lk-stagebox' }, svg, problem)),
    el('dl', { class: 'lk-block' }, ...readoutCells.map((c) => c.cell)),
    el('p', { class: 'lk-scale' }, el('span', { text: lesson.figure.scale_note }), el('span', { text: `${lesson.id} ${model.version}` })));

  const stageButtons = stages.map((st) => {
    const b = el('button', { type: 'button', 'data-stage': st.id, onclick: () => userSeek(st.start) }, el('span', { class: 'lk-n', text: String(st.index + 1) }), el('span', { class: 'lk-t', text: st.title }));
    return b;
  });
  const nav = el('nav', { class: 'lk-stages', 'aria-label': 'Stages' }, el('ol', {}, ...stageButtons.map((b) => el('li', {}, b))));
  const capTitle = el('h2', { class: 'lk-captitle' });
  const capText = el('p', { class: 'lk-captext' });
  const caption = el('div', { class: 'lk-caption' }, capTitle, capText);
  // Captions hold live numbers, so the caption itself is not a live region: it would speak on every change. A stage is
  // announced once, when it begins.
  const announce = el('p', { class: 'lk-sr', 'aria-live': 'polite', 'data-announce': '' });

  // Prediction.
  const legend = el('legend');
  const optionBox = el('div', { class: 'lk-options' });
  const commit = el('button', { type: 'submit', class: 'lk-primary', text: 'Lock in my answer' });
  const skip = el('button', { type: 'button', text: 'Show me', onclick: () => answer(null) });
  const verdict = el('p', { class: 'lk-verdict', role: 'status' });
  const predictFields = el('fieldset', {}, legend, optionBox, el('div', { class: 'lk-row' }, commit, skip));
  const predict = el('form', { class: 'lk-predict', hidden: true, onsubmit: (e) => { e.preventDefault(); const v = optionBox.querySelector('input:checked'); if (v) answer(Number(v.value)); else verdict.textContent = 'Pick one first, or choose Show me.'; } }, predictFields, verdict);

  // Transport.
  const button = (text, onclick, attrs = {}) => el('button', { type: 'button', onclick, text, ...attrs });
  const bRestart = button('Restart', () => restart(), { 'data-act': 'restart' });
  const bBack = button('Back', () => step(-1), { 'data-act': 'back' });
  const bPlay = button('Play', () => (playing ? pause() : play()), { 'data-act': 'play', class: 'lk-primary' });
  const bNext = button('Next', () => step(1), { 'data-act': 'next' });
  const scrub = el('input', { type: 'range', min: 0, max: duration, step: 0.1, value: 0, id: uid('scrub'), 'data-scrub': '', oninput: () => userSeek(Number(scrub.value)) });
  const timeText = el('span', { class: 'lk-time' });
  const marks = el('div', { class: 'lk-marks', 'aria-hidden': 'true' }, ...stages.map((st) => el('i', { style: `left:${(st.start / duration) * 100}%` })));
  const status = el('p', { class: 'lk-status', role: 'status' });
  const transport = el('div', { class: 'lk-transport', role: 'group', 'aria-label': 'Playback' },
    el('div', { class: 'lk-buttons' }, bRestart, bBack, bPlay, bNext),
    el('div', { class: 'lk-scrubrow' }, el('label', { for: uid('scrub'), text: 'Story time' }), el('div', { class: 'lk-scrubwrap' }, marks, scrub), timeText),
    status);

  // Inputs: a slider and an exact field per model input. Both are native; both write the same event log.
  const controls = lesson.inputs.map((i) => {
    const id = uid(`in-${i.name}`);
    const range = el('input', { type: 'range', id, min: i.min, max: i.max, step: i.step, 'data-input': i.name, oninput: () => userInput(i.name, Number(range.value)) });
    const exact = el('input', { type: 'number', id: `${id}-exact`, min: i.min, max: i.max, step: i.step, 'data-exact': i.name, inputmode: 'decimal', 'aria-label': `${i.label}, exact value${i.unit !== 'count' ? ` in ${i.unit_name || i.unit}` : ''}`, 'aria-describedby': `${id}-note`, onchange: () => userExact(i.name) });
    const note = el('p', { class: 'lk-note', id: `${id}-note`, role: 'status', text: rangeNote(i) });
    return { i, range, exact, note, box: el('div', { class: 'lk-control' }, el('label', { for: id, text: i.label }), el('div', { class: 'lk-pair' }, range, el('span', { class: 'lk-exact' }, exact, i.unit && i.unit !== 'count' ? el('span', { class: 'lk-unit', text: i.unit }) : null)), note) };
  });
  function rangeNote(i) { return `${formatNumber(i.min, digitsOf(i))} to ${formatNumber(i.max, digitsOf(i))}${i.unit && i.unit !== 'count' ? ` ${i.unit}` : ''}`; }
  function digitsOf(i) { return (String(i.step).split('.')[1] || '').length; }
  const inputFields = el('fieldset', { class: 'lk-inputs' }, el('legend', { text: 'Change it' }), ...controls.map((c) => c.box));

  const list = (items) => el('ul', {}, ...items.map((text) => el('li', { text })));
  const notes = el('section', { class: 'lk-notes', 'aria-label': 'About the model' },
    el('div', {}, el('h2', { text: 'Taken as given' }), list(lesson.assumptions)),
    el('div', {}, el('h2', { text: 'Left out' }), list(lesson.omissions)),
    el('div', {}, el('h2', { text: 'Where it comes from' }), list(lesson.source_notes)));

  if (lesson.figure.compact_aspect) root.style.setProperty('--compact-aspect', lesson.figure.compact_aspect);
  const key = el('ul', { class: 'lk-key', 'aria-label': 'Ink colors' }, ...lesson.inks.map((k) => el('li', { class: `ink-${k.ink}` }, el('i', { 'aria-hidden': 'true' }), el('span', { text: k.label }))));
  root.replaceChildren(el('div', { class: 'lk', 'data-lesson': lesson.id },
    el('header', { class: 'lk-head' }, el('h1', { text: lesson.question }), key),
    el('div', { class: 'lk-body' },
      plate,
      el('div', { class: 'lk-rail' }, nav, caption, predict, announce),
      transport, inputFields,
      el('section', { class: 'lk-inwords', 'aria-label': 'The picture in words' }, el('h2', { text: 'In words' }), words)),
    notes));

  // ---- sampling and drawing ----
  function now() {
    const moment = timeline.at(T, events);
    const state = sampleModel({ ...moment.inputs }, moment.sim);
    return { ...moment, state, scope: { ...state, in: moment.inputs, clock: moment.sim } };
  }

  let lastStage = null, lastPredictKey = null;
  function draw() {
    let m;
    try { m = now(); problem.hidden = true; } catch (e) {
      // A state the model refuses is shown as a refusal. Nothing is drawn in its place.
      problem.textContent = `The model cannot show this: ${e.message}`;
      problem.hidden = false;
      return;
    }
    const { state, scope, stage } = m;
    const hidden = new Set(m.hidden);

    // Figure: the world frame first, then the view.
    const box = svg.getBoundingClientRect();
    const w = Math.max(1, Math.round(box.width)), h = Math.max(1, Math.round(box.height));
    svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
    const f = lesson.figure.frame, ev = (x) => compile(x)(scope);
    const fw = ev(f.w), fh = ev(f.h), fx = ev(f.cx), fy = ev(f.cy);
    const pad = Math.min(16, w * 0.03);
    const scale = Math.min((w - 2 * pad) / fw, (h - 2 * pad) / fh) * m.camera.zoom;
    const cx = fx + (m.camera.x - fx) * m.camera.pull, cy = fy + (m.camera.y - fy) * m.camera.pull;
    const tx = w / 2 - cx * scale, ty = h / 2 + cy * scale;
    world.setAttribute('transform', `matrix(${scale} 0 0 ${-scale} ${tx} ${ty})`);
    drawGrid(scale, tx, ty, w, h);
    const screen = (x, y) => [tx + x * scale, ty - y * scale];
    drawing.render(state, { scale, screen, w, h, layers: m.layers, compact: w < 560, film, inputs: m.inputs, masked: (path) => hiddenPath(path, hidden) });
    for (const t of svg.querySelectorAll('[data-value]')) {
      const path = t.getAttribute('data-value');
      t.textContent = hiddenPath(path, hidden) ? '?' : (t.getAttribute('data-prefix') || '') + valueText(getPath(scope, path), Number(t.getAttribute('data-digits') || 0)) + (t.getAttribute('data-suffix') || '');
    }

    // Readouts, words, caption.
    for (const { r, out } of readoutCells) {
      const masked = hiddenPath(r.value, hidden);
      out.textContent = masked ? '?' : valueText(getPath(scope, r.value), r.digits);
      if (masked) out.setAttribute('aria-label', 'hidden until you answer'); else out.removeAttribute('aria-label');
    }
    words.textContent = fillTemplate(lesson.words, scope, hidden);
    const capKey = `${stage.id}`;
    // A film cannot be paused, so it shows the stage's shorter caption where the lesson has one, filled from the same state.
    const capBody = fillTemplate((film && stage.film_caption) || stage.caption, scope, hidden);
    if (capTitle.textContent !== stage.title) capTitle.textContent = stage.title;
    if (capText.textContent !== capBody) capText.textContent = capBody;
    if (lastStage !== capKey) {
      if (lastStage !== null) announce.textContent = `Stage ${stage.index + 1}, ${stage.title}. ${capBody}`;
      lastStage = capKey;
      stageButtons.forEach((b, k) => { if (k === stage.index) b.setAttribute('aria-current', 'step'); else b.removeAttribute('aria-current'); });
    }
    drawPredict(m);

    // Controls mirror the state; they never hold it.
    for (const c of controls) {
      const v = m.inputs[c.i.name];
      c.range.value = v;
      if (document.activeElement !== c.exact) c.exact.value = v;
      c.range.style.setProperty('--fill', `${((v - c.i.min) / (c.i.max - c.i.min)) * 100}%`);
    }
    inputFields.disabled = film || !m.revealed;
    scrub.value = Math.min(T, duration);
    scrub.style.setProperty('--fill', `${(Math.min(T, duration) / duration) * 100}%`);
    scrub.setAttribute('aria-valuetext', `${clock(T)} of ${clock(duration)}, stage ${stage.index + 1} of ${stages.length}: ${stage.title}`);
    timeText.textContent = `${clock(T)}\u2009/\u2009${clock(duration)}`;
    bPlay.textContent = playing ? 'Pause' : 'Play';
    bBack.disabled = T <= 0;
    bNext.disabled = !nextTarget();
  }

  const hiddenPath = (path, hidden) => [...hidden].some((p) => path === p || path.startsWith(`${p}.`));
  const valueText = (v, digits) => (typeof v === 'string' ? v : formatNumber(v, digits));

  function drawGrid(scale, tx, ty, w, h) {
    // The grid is part of the drawing: one square is a fixed length in the model's units.
    const unit = lesson.figure.grid;
    const line = (u) => {
      const x0 = Math.floor(-tx / scale / u) * u, x1 = (w - tx) / scale, y0 = Math.floor((ty - h) / scale / u) * u, y1 = ty / scale;
      let d = '';
      for (let x = x0; x <= x1; x += u) d += `M${x} ${y0}V${y1}`;
      for (let y = y0; y <= y1; y += u) d += `M${x0} ${y}H${x1}`;
      return d;
    };
    grid.setAttribute('d', unit * scale >= 4 ? line(unit) : '');
    gridMajor.setAttribute('d', line(unit * 5));
  }

  function drawPredict(m) {
    const p = m.stage.predict;
    predict.hidden = !p;
    if (!p) { if (lastPredictKey !== null) { lastPredictKey = null; legend.textContent = verdict.textContent = ''; optionBox.replaceChildren(); delete optionBox.dataset.for; } return; }
    const truth = compile(p.answer)(m.scope);
    const right = p.options.findIndex((o) => (typeof o.value === 'number' ? Math.abs(o.value - truth) < (p.tolerance ?? 1e-6) : o.value === truth));
    const keyNow = `${m.stage.id}|${m.revealed}|${m.answered ? m.answered.choice : ''}`;
    if (keyNow === lastPredictKey) return;
    const draft = optionBox.querySelector('input:checked')?.value;
    lastPredictKey = keyNow;
    legend.textContent = p.question;
    if (optionBox.dataset.for !== m.stage.id) {
      optionBox.dataset.for = m.stage.id;
      optionBox.replaceChildren(...p.options.map((o, k) => el('label', { class: 'lk-option' }, el('input', { type: 'radio', name: uid('choice'), value: k }), el('span', { text: o.label }))));
    }
    const picked = m.answered ? m.answered.choice : m.revealed ? null : draft != null ? Number(draft) : null;
    [...optionBox.children].forEach((label, k) => {
      label.firstChild.checked = picked === k;
      label.classList.toggle('is-right', m.revealed && k === right);
      label.classList.toggle('is-wrong', m.revealed && picked === k && k !== right);
    });
    predictFields.disabled = film || m.revealed;
    commit.hidden = skip.hidden = film || m.revealed;
    if (!m.revealed) verdict.textContent = '';
    else {
      const said = m.answered && m.answered.choice !== null && m.answered.choice !== undefined;
      const lead = said ? (m.answered.choice === right ? 'You had it. ' : `You said ${p.options[m.answered.choice].label}. `) : '';
      verdict.textContent = lead + fillTemplate((film && p.film_reveal) || p.reveal, m.scope);
    }
  }

  // ---- gates: the clock and the learner's seeks stop at an unanswered prediction ----
  const pendingGate = () => stages.find((st) => st.gate !== null && !events.some((e) => e.predict === st.id));
  const bound = (t) => { const g = film ? null : pendingGate(); const top = open_ ? Math.max(t, 0) : Math.min(duration, t); return g ? Math.min(top, g.gate) : top; };

  function set(t) { T = Math.max(0, t); draw(); if (film) paintWhole(); }
  // Chrome repaints only what changed, and antialiased edges then depend on the frame before. A film frame is painted whole.
  function paintWhole() { const page = root.firstElementChild; page.style.display = 'none'; void page.offsetHeight; page.style.display = ''; }
  function userSeek(t) {
    const wasPlaying = !!playing;
    const to = bound(Math.min(t, duration));
    if (to < t - 1e-9) say(`Stopped at the question in stage ${timeline.stageAt(to).index + 1}. Answer it, or choose Show me, to go on.`); else say('');
    if (wasPlaying) playing = { from: to, at: performance.now() };
    set(to);
    if (!wasPlaying) link();
  }
  function nextTarget() {
    const st = stages.find((x) => x.start > T + 1e-9);
    const g = pendingGate();
    if (g && T < g.gate - 1e-9 && (!st || st.start > g.gate)) return { t: g.gate };
    if (g && T >= g.gate - 1e-9) return { t: T, blocked: true };
    return st ? { t: st.start } : null;
  }
  function step(dir) {
    if (dir > 0) {
      const n = nextTarget();
      if (!n) return;
      if (n.blocked) return say('Answer the question, or choose Show me, to go on.');
      return userSeek(n.t);
    }
    const st = timeline.stageAt(T);
    userSeek(T > st.start + 0.4 ? st.start : stages[Math.max(0, st.index - 1)].start);
  }
  function answer(choice) {
    const g = pendingGate();
    if (!g) return;
    // Recorded as data at the gate's story time, so a replay of the log shows the same thing.
    events = [...events, { t: g.gate, predict: g.id, choice }];
    say('');
    if (T < g.gate) T = g.gate;
    // The answer buttons are about to go: hand their focus to Play instead of dropping it.
    const held = predict.contains(document.activeElement);
    draw();
    play();
    if (held) bPlay.focus({ preventScroll: true });
  }

  // ---- inputs ----
  /** Throws RangeError and changes nothing if the model refuses the values. */
  function setInputs(values) {
    const m = timeline.at(T, events);
    if (!m.revealed) throw new RangeError('inputs are locked until the question is answered');
    const next = { ...m.inputs, ...values };
    sampleModel({ ...next }, 0);                     // the model is the judge of what is valid
    for (const [input, to] of Object.entries(values)) {
      // Writing at T replaces this input's later history: the learner is at T now.
      events = [...events.filter((e) => !(e.input === input && e.t >= T)), { t: T, input, to }];
    }
    draw();
  }
  function tell(name, text, bad) {
    const c = controls.find((x) => x.i.name === name);
    c.note.textContent = text || rangeNote(c.i);
    c.note.classList.toggle('is-bad', !!bad);
    if (bad) c.exact.setAttribute('aria-invalid', 'true'); else c.exact.removeAttribute('aria-invalid');
  }
  function userInput(name, value) { setInputs({ [name]: value }); tell(name); }
  function userExact(name) {
    const c = controls.find((x) => x.i.name === name), i = c.i;
    const raw = c.exact.value.trim(), v = Number(raw);
    const current = timeline.inputsAt(T, events)[name];
    const digits = digitsOf(i);
    if (raw === '' || !Number.isFinite(v)) {
      c.exact.value = current;
      return tell(name, `That is not a number. Kept ${formatNumber(current, digits)}.`, true);
    }
    const to = timeline.snap(name, v);
    setInputs({ [name]: to });
    c.exact.value = to;
    if (v < i.min || v > i.max) tell(name, `${formatNumber(v, digits)} is outside ${rangeNote(i)}. Using ${formatNumber(to, digits)}.`, true);
    else if (Math.abs(v - to) > 1e-9) tell(name, `Rounded to ${formatNumber(to, digits)}.`, true);
    else tell(name);
  }

  // ---- clock ----
  function play() {
    if (playing) return;
    if (!open_ && T >= duration - 1e-9) T = 0;
    if (bound(T + 0.01) <= T) { say('Answer the question, or choose Show me, to go on.'); draw(); return; }
    playing = { from: T, at: performance.now() };
    requestAnimationFrame(tick);
    draw();
  }
  function pause() { if (playing) { playing = null; draw(); link(); } }
  function restart() { playing = null; events = []; optionBox.dataset.for = ''; lastPredictKey = null; say(''); controls.forEach((c) => tell(c.i.name)); set(0); link(); }
  function tick(stamp) {
    if (!playing) return;
    const elapsed = Math.max(0, (stamp - playing.at) / 1000);
    let t = playing.from + elapsed;
    // With reduced motion the story is a series of stills: the start, middle and end of each stage, two seconds each.
    if (reduced.matches) t = stillAfter(playing.from, Math.floor(elapsed / 2));
    const to = bound(t);
    if (to !== T) set(to);
    if (to < t - 1e-9 || (!open_ && to >= duration)) {
      playing = null;
      if (to < t - 1e-9 && pendingGate()) say('Your turn: what do you expect?');
      draw(); link();
      return;
    }
    if (reduced.matches && open_ && to >= duration) { playing = null; draw(); link(); return; }
    requestAnimationFrame(tick);
  }
  const stills = [...new Set(stages.flatMap((st) => [st.start, ...(st.gate !== null ? [st.gate] : []), (st.start + st.end) / 2]))].sort((a, b) => a - b).concat(duration);
  function stillAfter(from, n) { if (n === 0) return from; const later = stills.filter((x) => x > from + 1e-6); return later[Math.min(n, later.length) - 1] ?? duration; }
  function say(text) { if (status.textContent !== text) status.textContent = text; }
  function link() { if (!film) try { history.replaceState(null, '', `#t=${T.toFixed(2)}`); } catch { /* file pages may refuse */ } }

  // ---- contract ----
  const finite = (t) => { if (typeof t !== 'number' || !Number.isFinite(t) || t < 0) throw new RangeError('time must be a finite number, 0 or more'); return t; };
  const round = (x) => (typeof x === 'number' ? Math.round(x * 1e6) / 1e6 : x);
  const scene = {
    duration, beats, stages: stages.map((st) => ({ id: st.id, enter: st.enter, start: st.start, end: st.end, gate: st.gate, rate: st.rate, rate_before: st.predict ? st.predict.rate_before ?? 0 : null })),
    setTime(t) { playing = null; set(Math.min(finite(t), open_ ? Infinity : duration)); },
    seek(t) { scene.setTime(t); },
    setBeat(n) { if (!beats[n]) throw new RangeError(`no beat ${n}`); scene.setTime(beats[n].t); },
    digest() {
      const m = now();
      return JSON.stringify({ T: round(m.T), stage: m.stage.id, inputs: m.inputs, sim: round(m.sim), layers: m.layers, camera: m.camera, revealed: m.revealed,
        readouts: readoutCells.map((c) => c.out.textContent), words: words.textContent }, (k, v) => round(v));
    },
    state() { const m = now(); return { T: m.T, stage: m.stage.id, inputs: m.inputs, sim: m.sim, state: m.state, revealed: m.revealed, hidden: m.hidden, playing: !!playing, events }; },
    setInputs, play, pause, restart,
    predict(choice) { answer(choice); pause(); },
  };
  // The checker's hook: swap the model under the page and see whether everything on screen follows.
  if (params.has('test')) scene.setModel = (fn) => { sampleModel = fn ? (i, t) => fn(model.sample(i, t), i, t) : model.sample; draw(); };
  window.__scene = scene;

  const hash = new URLSearchParams(location.hash.slice(1));
  if (hash.has('t')) {
    const t = Number(hash.get('t'));
    // A deep link past a question opens it as shown, recorded like any other choice not to answer.
    if (Number.isFinite(t) && t >= 0) {
      for (const st of stages) if (st.gate !== null && t > st.gate) events.push({ t: st.gate, predict: st.id, choice: null });
      T = open_ ? t : Math.min(t, duration);
    }
  }
  new ResizeObserver(() => draw()).observe(svg);
  draw();
  if (document.fonts?.ready) await document.fonts.ready;
  draw();
  window.__ready = true;
}

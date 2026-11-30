// Load a lesson folder and check its files without a browser: the lesson contract, then the model.
import { existsSync, readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { compile, getPath } from '../player/expr.mjs';
import { fillTemplate, templateParts } from '../player/format.mjs';
import { buildTimeline, LEAD, EASE } from '../player/timeline.mjs';
import { rng, shuffle } from './util.mjs';
import { KIT } from './page.mjs';

export class BadInput extends Error {}

let imports = 0;
export async function loadLesson(dir, { modelText } = {}) {
  dir = resolve(dir);
  const file = join(dir, 'lesson.json');
  if (!existsSync(file)) throw new BadInput('no lesson.json in the folder');
  let lesson;
  try { lesson = JSON.parse(readFileSync(file, 'utf8')); } catch (e) { throw new BadInput(`lesson.json is not valid JSON: ${e.message}`); }
  for (const f of ['model.mjs', 'view.mjs', 'index.html']) if (!existsSync(join(dir, f))) throw new BadInput(`no ${f} in the folder`);
  // A fresh import each time, so a test can load a changed model. `modelText` stands in for the file.
  const url = modelText !== undefined ? `data:text/javascript;base64,${Buffer.from(`${modelText}\n// ${++imports}`).toString('base64')}` : `${pathToFileURL(join(dir, 'model.mjs')).href}?v=${++imports}`;
  let model;
  try { model = await import(url); } catch (e) { throw new BadInput(`model.mjs does not load: ${e.message}`); }
  const checks = existsSync(join(dir, 'checks.mjs')) ? await import(`${pathToFileURL(join(dir, 'checks.mjs')).href}?v=${++imports}`) : { model: [], drawn: [] };
  return { dir, lesson, model, checks };
}

// ---- a small JSON Schema reader: the keywords lesson.schema.json and the package's schema use ----
const typeOf = (v) => (v === null ? 'null' : Array.isArray(v) ? 'array' : typeof v);
export function schemaErrors(schema, value, at = '') {
  const errors = [];
  const fail = (m) => errors.push(`${at || '(root)'}: ${m}`);
  if (schema.const !== undefined && value !== schema.const) fail(`must be ${JSON.stringify(schema.const)}`);
  if (schema.enum && !schema.enum.includes(value)) fail(`must be one of ${schema.enum.join(', ')}`);
  if (schema.type) {
    const types = [].concat(schema.type);
    if (!types.some((t) => (t === 'integer' ? Number.isInteger(value) : t === typeOf(value)))) { fail(`must be ${types.join(' or ')}`); return errors; }
  }
  if (typeof value === 'string') {
    if (schema.minLength && value.length < schema.minLength) fail(`shorter than ${schema.minLength}`);
    if (schema.pattern && !new RegExp(schema.pattern).test(value)) fail(`does not match ${schema.pattern}`);
  }
  if (typeof value === 'number') {
    if (schema.minimum !== undefined && value < schema.minimum) fail(`below ${schema.minimum}`);
    if (schema.exclusiveMinimum !== undefined && value <= schema.exclusiveMinimum) fail(`must be above ${schema.exclusiveMinimum}`);
  }
  if (Array.isArray(value)) {
    if (schema.minItems && value.length < schema.minItems) fail(`needs at least ${schema.minItems} items`);
    if (schema.items) value.forEach((v, i) => errors.push(...schemaErrors(schema.items, v, `${at}[${i}]`)));
  } else if (typeOf(value) === 'object') {
    for (const k of schema.required || []) if (!Object.hasOwn(value, k)) fail(`missing "${k}"`);
    if (schema.minProperties && Object.keys(value).length < schema.minProperties) fail('is empty');
    for (const [k, v] of Object.entries(value)) {
      if (schema.properties?.[k]) errors.push(...schemaErrors(schema.properties[k], v, at ? `${at}.${k}` : k));
      else if (schema.additionalProperties === false) fail(`unknown field "${k}"`);
      else if (typeOf(schema.additionalProperties) === 'object') errors.push(...schemaErrors(schema.additionalProperties, v, `${at}.${k}`));
    }
  }
  return errors;
}

// ---- results ----
export class Report {
  constructor() { this.results = []; }
  add(group, name, status, detail = '') { this.results.push({ group, name, status, detail: String(detail) }); return status === 'PASS'; }
  test(group, name, ok, detail) { return this.add(group, name, ok ? 'PASS' : 'FAIL', detail); }
  /** Run a check; an exception is a FAIL with the reason, never a silent skip. */
  async run(group, name, fn) {
    try {
      const r = await fn();
      if (!r) return this.add(group, name, 'UNKNOWN', 'the check returned nothing');
      return this.add(group, name, r.status || (r.pass ? 'PASS' : 'FAIL'), r.detail);
    } catch (e) { return this.add(group, name, 'FAIL', `the check could not finish: ${e.message.split('\n')[0]}`); }
  }
  get counts() { return this.results.reduce((c, r) => ({ ...c, [r.status]: (c[r.status] || 0) + 1 }), { PASS: 0, FAIL: 0, UNKNOWN: 0, 'N/A': 0 }); }
  get exit() { const c = this.counts; return c.FAIL ? 1 : c.UNKNOWN ? 2 : 0; }
  get failed() { return this.results.filter((r) => r.status === 'FAIL').map((r) => r.name); }
}

// ---- helpers over inputs ----
const READ_WORD = 0.3, READ_BASE = 0.5; // seconds, the reading rule of kit/filmgate
export const defaultsOf = (lesson) => Object.fromEntries(lesson.inputs.map((i) => [i.name, i.default]));
const onGrid = (i, u) => Number((i.min + Math.round((u * (i.max - i.min)) / i.step) * i.step).toFixed(9));
export const randomInputs = (lesson, random) => Object.fromEntries(lesson.inputs.map((i) => [i.name, Math.min(i.max, onGrid(i, random()))]));
export const scopeOf = (state, inputs, seconds) => ({ ...state, in: inputs, clock: seconds });
export const corners = (lesson) => lesson.inputs.reduce((list, i) => list.flatMap((c) => [i.min, i.max].map((v) => ({ ...c, [i.name]: v }))), [{}]);

/** Model seconds at story time T, by stepping the declared rates. Deliberately not the timeline's closed form. */
export function steppedSim(lesson, T, dt = 0.0005) {
  let clock = 0;
  const marks = [];
  lesson.story.stages.forEach((s, k) => {
    const enter = k ? clock - LEAD : 0;
    marks.push({ t: enter, rate: s.predict ? s.predict.rate_before ?? 0 : s.rate });
    if (s.predict) marks.push({ t: clock + s.predict.after, rate: s.rate });
    clock += s.seconds;
  });
  // The rate curve: each change eases as 3u^2 - 2u^3 over EASE seconds, and changes add.
  const rate = (t) => marks.reduce((r, m, k) => { if (!k) return m.rate; const u = Math.min(1, Math.max(0, (t - m.t) / EASE)); return r + (m.rate - marks[k - 1].rate) * u * u * (3 - 2 * u); }, 0);
  let sim = 0;
  const n = Math.round(T / dt);
  for (let i = 0; i < n; i++) sim += rate((i + 0.5) * dt) * dt;
  return sim + rate(T) * (T - n * dt);
}

// ---- validate: the contract ----
export function validateLesson({ dir, lesson, model }, report, { modelSource, viewSource } = {}) {
  const schema = JSON.parse(readFileSync(join(KIT, 'lesson.schema.json'), 'utf8'));
  const g = 'contract';
  const errors = schemaErrors(schema, lesson);
  if (!report.test(g, 'lesson.json matches the schema', errors.length === 0, errors.length ? errors.slice(0, 6).join('; ') : 'all required fields, known fields only')) return false;

  const problems = [];
  const names = lesson.inputs.map((i) => i.name);
  const start = defaultsOf(lesson);
  for (const i of lesson.inputs) {
    if (i.min >= i.max) problems.push(`${i.name}: min is not below max`);
    if (i.default < i.min || i.default > i.max) problems.push(`${i.name}: default outside range`);
    for (const v of [i.default, i.max]) if (Math.abs((v - i.min) / i.step - Math.round((v - i.min) / i.step)) > 1e-9) problems.push(`${i.name}: ${v} is not on the step grid`);
  }
  if (new Set(names).size !== names.length) problems.push('input names repeat');
  for (const st of lesson.story.stages) {
    for (const [k, v] of Object.entries(st.set || {})) {
      const i = lesson.inputs.find((x) => x.name === k), to = typeof v === 'object' ? v.to : v;
      if (!i) problems.push(`stage ${st.id} sets unknown input ${k}`);
      else if (to < i.min || to > i.max) problems.push(`stage ${st.id} sets ${k} outside its range`);
      if (typeof v === 'object' && (v.over || 0) > LEAD) problems.push(`stage ${st.id}: ramp longer than the ${LEAD} s transition`);
      if (typeof v === 'object' && v.over && model.rephase) {
        const a = { ...start }, b = { ...start, [k]: i.min === start[k] ? i.max : i.min };
        if (Math.abs(model.rephase(a, 7, b) - 7) > 1e-9) problems.push(`stage ${st.id}: ${k} changes the pose, so it cannot ramp`);
      }
    }
    for (const layer of [...(st.show || []), ...(st.predict?.show || [])]) if (!(lesson.story.layers || []).includes(layer)) problems.push(`stage ${st.id} shows unknown layer ${layer}`);
    if (st.predict && st.predict.after >= st.seconds - LEAD) problems.push(`stage ${st.id}: no time left to see the answer`);
    if (st.open && st !== lesson.story.stages.at(-1)) problems.push(`stage ${st.id}: only the last stage may be open ended`);
  }
  if (new Set(lesson.story.stages.map((s) => s.id)).size !== lesson.story.stages.length) problems.push('stage ids repeat');
  if (!lesson.story.stages.some((s) => s.predict)) problems.push('no stage asks for a prediction');
  report.test(g, 'ranges, steps, stages and layers are consistent', problems.length === 0, problems.length ? problems.join('; ') : `${names.length} inputs, ${lesson.story.stages.length} stages`);

  // Every path a lesson names must exist in the state.
  const missing = [];
  let state = null;
  try { state = scopeOf(model.sample(start, 1.234), start, 1.234); } catch (e) { missing.push(`sample at the defaults: ${e.message}`); }
  const need = (what, expr) => { try { compile(expr)(state); } catch (e) { missing.push(`${what}: ${e.message}`); } };
  if (state) {
    for (const r of lesson.readouts) need(`readout "${r.label}"`, r.value);
    for (const d of lesson.drawn) for (const e of [].concat(d.expect)) need(`drawn "${d.name}"`, e);
    for (const text of [lesson.words, ...lesson.story.stages.flatMap((s) => [s.caption, s.film_caption, s.predict?.reveal, s.predict?.film_reveal, s.predict?.question].filter(Boolean))]) for (const p of templateParts(text)) need('caption', p.path);
    for (const s of lesson.story.stages) if (s.predict) { need(`answer in ${s.id}`, s.predict.answer); for (const h of s.predict.hide) need(`hidden ${h}`, h); }
    for (const v of Object.values(lesson.figure.frame)) need('figure frame', v);
    for (const p of lesson.properties) for (const e of [p.expr, p.left, p.right, p.when, p.time, ...(p.map ? Object.values(p.map) : [])].filter((x) => typeof x === 'string')) need(`property "${p.name}"`, e);
  }
  report.test(g, 'every state path exists', missing.length === 0, missing.length ? missing.slice(0, 5).join('; ') : 'readouts, drawn parts, captions, answers, properties');

  // A caption with a typed number goes stale the moment an input changes.
  const typed = [];
  for (const [where, text] of [['words', lesson.words], ...lesson.story.stages.flatMap((s) => [[s.id, s.caption], [`${s.id} film caption`, s.film_caption || ''], ...(s.predict ? [[`${s.id} reveal`, s.predict.reveal], [`${s.id} film reveal`, s.predict.film_reveal || ''], [`${s.id} question`, s.predict.question]] : [])])]) {
    let bare = text.replace(/\{[^}]*\}/g, '');
    for (const ok of lesson.allow_numbers || []) bare = bare.replaceAll(ok, '');
    if (/\d/.test(bare)) typed.push(`${where}: "${bare.match(/\S*\d\S*/)[0]}"`);
  }
  report.test(g, 'no typed numbers in captions', typed.length === 0, typed.length ? typed.join('; ') : 'every number comes from state');

  // Each answer must be one of the options, worked out by the model at that stage.
  if (state) {
    const answers = [];
    let bad = 0;
    const tl = buildTimeline(lesson, model.rephase);
    for (const s of tl.stages.filter((x) => x.predict)) {
      const m = tl.at(s.gate, []);
      const truth = compile(s.predict.answer)(scopeOf(model.sample(m.inputs, m.sim), m.inputs, m.sim));
      const hits = s.predict.options.filter((o) => (typeof o.value === 'number' ? Math.abs(o.value - truth) < (s.predict.tolerance ?? 1e-6) : o.value === truth));
      if (hits.length !== 1) bad++;
      answers.push(`${s.id}: model says ${truth}, ${hits.length} option${hits.length === 1 ? '' : 's'} match`);
    }
    report.test(g, 'each question has exactly one option the model agrees with', bad === 0, answers.join('; '));
  }

  // The film cannot be paused: the words it shows must be readable while they are up, title, question and options included.
  if (state && !missing.length) {
    const tl = buildTimeline(lesson, model.rephase), slow = [];
    let tight = Infinity;
    const words = (text) => text.split(/[ \u00a0]+/).filter(Boolean).length;
    const shown = (text, T) => { const m = tl.at(T, []); return words(fillTemplate(text, scopeOf(model.sample(m.inputs, m.sim), m.inputs, m.sim))); };
    const room = (what, n, seconds) => {
      const need = READ_WORD * n + READ_BASE;
      tight = Math.min(tight, seconds - need);
      if (seconds < need - 1e-6) slow.push(`${what}: ${n} words need ${need.toFixed(1)} s and get ${seconds.toFixed(1)} s`);
    };
    tl.stages.forEach((s, k) => {
      const until = tl.stages[k + 1]?.enter ?? tl.duration, p = s.predict;
      const first = words(s.title) + shown(s.film_caption || s.caption, s.enter) + (p ? words(p.question) : 0);
      if (!p) return room(s.id, first, until - s.enter);
      const reveal = shown(p.film_reveal || p.reveal, s.gate);
      room(`${s.id} before the answer`, first, s.gate - s.enter);
      room(`${s.id} reveal`, reveal, until - s.gate);
      room(`${s.id} with its options`, first + p.options.reduce((n, o) => n + words(o.label), 0) + reveal, until - s.enter);
    });
    report.test(g, 'the film shows its words long enough to read', slow.length === 0, slow.length ? slow.join('; ') : `${READ_WORD} s a word plus ${READ_BASE} s, tightest margin ${Math.max(0, tight).toFixed(1)} s`);
  }

  // Hidden clocks and chance break repeatability.
  const hidden = [];
  for (const [f, text] of [['model.mjs', modelSource ?? readFileSync(join(dir, 'model.mjs'), 'utf8')], ['view.mjs', viewSource ?? readFileSync(join(dir, 'view.mjs'), 'utf8')]]) {
    const code = text.replace(/\/\*[\s\S]*?\*\//g, '').replace(/(^|\s)\/\/.*$/gm, '');
    for (const m of code.matchAll(/Math\.random|Date\.now|new Date\b|performance\.now|requestAnimationFrame|setTimeout|setInterval|\bfetch\(|localStorage|XMLHttpRequest/g)) hidden.push(`${f}: ${m[0]}`);
  }
  report.test(g, 'no clocks, chance or requests in the model or view', hidden.length === 0, hidden.length ? [...new Set(hidden)].join('; ') : 'source scan');
  return missing.length === 0;
}

// ---- model checks ----
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

export async function checkModel({ lesson, model, checks }, report) {
  const g = 'model';
  const { sample } = model;
  const random = rng(20141);

  await report.run(g, 'independent expected cases', () => {
    const bad = [];
    let n = 0;
    for (const c of lesson.expected_cases) {
      const st = scopeOf(sample({ ...c.inputs }, c.seconds), c.inputs, c.seconds);
      for (const [path, want] of Object.entries(c.expect)) {
        const got = getPath(st, path);
        n++;
        if (typeof want === 'number' ? !(Math.abs(got - want) <= (c.tolerance ?? 1e-9)) : got !== want) bad.push(`${path} is ${got}, expected ${want} (${c.note})`);
      }
    }
    return { pass: bad.length === 0 && n > 0, detail: bad.length ? bad.slice(0, 3).join('; ') : `${n} values in ${lesson.expected_cases.length} cases` };
  });

  await report.run(g, 'pure: equal inputs and time give equal state, in any order', () => {
    const list = Array.from({ length: 40 }, () => ({ i: randomInputs(lesson, random), t: random() * 60 }));
    const first = list.map(({ i, t }) => JSON.stringify(sample(Object.freeze({ ...i }), t)));
    const bad = shuffle(list.map((x, k) => [x, k]), random).filter(([{ i, t }, k]) => JSON.stringify(sample({ ...i }, t)) !== first[k]);
    // Changing a returned state must not reach later samples.
    const probe = sample(list[0].i, list[0].t);
    JSON.stringify(probe, function wreck(k, v) { if (typeof v === 'number') this[k] = -999; return v; });
    const again = JSON.stringify(sample(list[0].i, list[0].t)) === first[0];
    return { pass: bad.length === 0 && again, detail: `${list.length} states resampled in shuffled order, ${bad.length} differ; ${again ? 'no shared mutable state' : 'a returned state leaks into the next sample'}` };
  });

  await report.run(g, 'every state is finite over the whole range', () => {
    let n = 0, where = null;
    const walk = (v, p) => { if (typeof v === 'number') { n++; if (!Number.isFinite(v)) where ??= p; } else if (v && typeof v === 'object') for (const k of Object.keys(v)) walk(v[k], p ? `${p}.${k}` : k); };
    for (const c of [...corners(lesson), ...Array.from({ length: 60 }, () => randomInputs(lesson, random))]) for (const t of [0, 0.5, 2, 7.77, 60, 600]) walk(sample(c, t), '');
    return { pass: !where, detail: where ? `${where} is not finite` : `${n} numbers` };
  });

  await report.run(g, 'invalid inputs are refused', () => {
    const start = defaultsOf(lesson);
    const tries = [['no inputs', null, 0], ['missing input', {}, 0], ['unknown input', { ...start, zzz: 1 }, 0], ['negative time', start, -0.001], ['time NaN', start, NaN], ['time infinite', start, Infinity], ['time text', start, '1']];
    for (const i of lesson.inputs) {
      for (const [w, v] of [['below', i.min - i.step], ['above', i.max + i.step], ['NaN', NaN], ['infinite', Infinity], ['text', String(i.default)], ['null', null]]) tries.push([`${i.name} ${w}`, { ...start, [i.name]: v }, 0]);
      if (Number.isInteger(i.step) && i.unit === 'count') tries.push([`${i.name} fraction`, { ...start, [i.name]: i.default + 0.5 }, 0]);
    }
    const accepted = tries.filter(([, i, t]) => { try { sample(i, t); return true; } catch (e) { return !(e instanceof RangeError); } }).map(([n]) => n);
    // And the declared ends must be accepted, so the declared range and the model's range are the same.
    const refused = lesson.inputs.flatMap((i) => [i.min, i.max].filter((v) => { try { sample({ ...start, [i.name]: v }, 0); return false; } catch { return true; } }).map((v) => `${i.name} = ${v}`));
    return { pass: !accepted.length && !refused.length, detail: accepted.length ? `accepted or wrong error: ${accepted.join(', ')}` : refused.length ? `refused inside the range: ${refused.join(', ')}` : `${tries.length} invalid calls all threw RangeError` };
  });

  if (model.rephase) {
    await report.run(g, 'rephase keeps the pose', () => {
      let worst = 0;
      for (let k = 0; k < 60; k++) {
        const from = randomInputs(lesson, random), to = { ...randomInputs(lesson, random) }, t = random() * 40;
        // Only inputs that change the pose: find what stays equal by comparing the first drawn rotation.
        const d = lesson.drawn.find((x) => x.measure === 'rotation');
        if (!d) return { status: 'UNKNOWN', detail: 'no drawn rotation to compare' };
        const a = compile(d.expect)(scopeOf(sample(from, t), from, t)), t2 = model.rephase(from, t, to), b = compile(d.expect)(scopeOf(sample(to, t2), to, t2));
        worst = Math.max(worst, Math.abs(a - b));
      }
      return { pass: worst < 1e-8, detail: `60 random input changes, worst jump ${worst.toExponential(1)} degrees` };
    });
  }

  if (lesson.story) await report.run(g, 'motion is continuous between transitions', () => continuity(lesson, model));
  for (const p of lesson.properties) await report.run(g, p.name, () => property(p, lesson, sample, random));
  for (const c of checks.model || []) await report.run(g, c.name, () => c.run({ model, sample, lesson }));
  if (!(checks.model || []).length) report.add(g, 'independent check of the model', 'UNKNOWN', 'the lesson has no checks.mjs with an independent method');
}

/** Step through every stage at 30 fps and look for parts that jump. A part that should jump says why in `jumps`. */
function continuity(lesson, model) {
  const tl = buildTimeline(lesson, model.rephase);
  const leads = [];
  let frames = 0;
  for (const st of tl.stages) {
    const end = tl.stages[st.index + 1]?.enter ?? st.end;
    const series = new Map();
    for (let t = st.start; t <= end - 1e-9; t += 1 / 30) {
      frames++;
      const m = tl.at(t, []), scope = scopeOf(model.sample(m.inputs, m.sim), m.inputs, m.sim);
      for (const d of lesson.drawn) if (!['centers', 'vertices'].includes(d.measure)) (series.get(d) || series.set(d, []).get(d)).push([].concat(d.expect).map((e) => compile(e)(scope)));
    }
    for (const [d, v] of series) {
      const steps = v.slice(1).map((x, i) => Math.hypot(...x.map((a, k) => (d.measure === 'rotation' ? (((a - v[i][k]) % 360) + 540) % 360 - 180 : a - v[i][k]))));
      const p90 = [...steps].sort((a, b) => a - b)[Math.floor(steps.length * 0.9)] || 0, worst = Math.max(0, ...steps);
      if (worst > 4 * p90 + 1e-6 && !d.jumps) leads.push(`${d.name} moves ${worst.toFixed(2)} in one frame in stage ${st.id} (usually under ${p90.toFixed(2)})`);
    }
  }
  return leads.length ? { status: 'UNKNOWN', detail: `for review: ${leads.slice(0, 3).join('; ')}` } : { pass: true, detail: `${frames} frames at 30 fps, no part jumps without a stated reason` };
}

function property(p, lesson, sample, random) {
  const at = (inputs, t) => scopeOf(sample(inputs, t), inputs, t);
  const tol = p.tolerance ?? 1e-9;
  const when = p.when ? compile(p.when) : () => true;
  const draw = () => { const t = random() * 30; let i = randomInputs(lesson, random); if (p.inputs) i = { ...i, ...p.inputs }; return [i, t]; };
  let n = 0, worst = 0;
  const done = (pass, extra = '') => ({ pass: pass && n > 0, detail: n ? `${n} samples${extra}` : 'no sample matched, so nothing was tested' });
  if (p.kind === 'monotonic') {
    const input = lesson.inputs.find((i) => i.name === p.input), f = compile(p.expr), sign = p.direction === 'increasing' ? 1 : -1;
    const steps = Math.min(40, Math.round((input.max - input.min) / input.step));
    for (let k = 0; k < 8; k++) {
      const [i, t] = draw();
      let last = null;
      for (let j = 0; j <= steps; j++) {
        const v = Number((input.min + Math.round((j * (input.max - input.min)) / steps / input.step) * input.step).toFixed(9));
        const y = f(at({ ...i, [p.input]: v }, t));
        if (last !== null && v > last.v) { n++; if (!(sign * (y - last.y) > 0)) return { pass: false, detail: `${p.expr} goes from ${last.y} to ${y} when ${p.input} goes from ${last.v} to ${v}` }; }
        last = { v, y };
      }
    }
    return done(true, ', strictly ' + p.direction);
  }
  for (let k = 0; k < 200; k++) {
    const [i, t] = draw();
    const s = at(i, t);
    if (!when(s)) continue;
    if (p.kind === 'equal') { n++; worst = Math.max(worst, Math.abs(compile(p.left)(s) - compile(p.right)(s))); }
    else if (p.kind === 'limit') { n++; worst = Math.max(worst, Math.abs(compile(p.expr)(s) - p.value)); }
    else if (p.kind === 'bounds') {
      n++;
      const v = compile(p.expr)(s), lo = compile(p.min)(s), hi = compile(p.max)(s);
      if (!(v >= lo - 1e-9 && v <= hi + 1e-9)) return { pass: false, detail: `${p.expr} is ${v}, outside ${lo} to ${hi}, at ${JSON.stringify(i)}` };
    } else if (p.kind === 'conserved') {
      const f = compile(p.expr), v0 = f(s);
      for (let j = 0; j < 12; j++) { n++; worst = Math.max(worst, Math.abs(f(at(i, random() * 60)) - v0)); }
      if (k > 30) break;
    } else if (p.kind === 'symmetry') {
      const i2 = { ...i, ...Object.fromEntries(Object.entries(p.map || {}).map(([key, e]) => [key, compile(e)(s)])) };
      const t2 = p.time ? compile(p.time)(s) : t;
      n++;
      worst = Math.max(worst, Math.abs(compile(p.left)(at(i2, t2)) - compile(p.right)(s)));
    }
  }
  return done(worst <= tol, p.kind === 'bounds' ? '' : `, worst error ${worst.toExponential(1)} (tolerance ${tol})`);
}

export { same };

// Test for lessonkit. Checks the parts against independent expectations, both lessons in headless Chrome, two harmless
// variants that must stay clean, planted defects that must each be caught, a film against live seeks, a packed page
// from disk, the command line, and the V14 package's own example when its folder is given.
//
//   node test.mjs [--v14 <folder with index.html and model.js>] [--quick]
//
// V14_GEARS in the environment also names the folder. Without it the V14 run is listed as not run, never as a pass.
import { execFileSync, spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync, readdirSync, cpSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { deflateSync } from 'node:zlib';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { compile } from './player/expr.mjs';
import { formatNumber, parseNumbers, fillTemplate } from './player/format.mjs';
import { buildTimeline, LEAD } from './player/timeline.mjs';
import { Report, loadLesson, schemaErrors, steppedSim, validateLesson, checkModel } from './lib/lesson.mjs';
import { Page, serveLesson } from './lib/page.mjs';
import { decodePng, diffImages, mesh, pointInPolygon, rng, transform } from './lib/util.mjs';
import { check } from './lessonkit.mjs';
import { film } from './lib/film.mjs';
import { pack } from './lib/pack.mjs';
import { checkV14, findV14 } from './adapters/v14-gears.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
const OUT = join(HERE, 'out'), SCRATCH = join(OUT, 'scratch');
const GEARS = join(HERE, 'lessons', 'gears'), LINE = join(HERE, 'lessons', 'straightline');
const args = process.argv.slice(2);
const quick = args.includes('--quick');
rmSync(SCRATCH, { recursive: true, force: true });
mkdirSync(SCRATCH, { recursive: true });

const checks = [], metrics = {}, notRun = [];
const ok = (name, pass, detail = '') => { checks.push({ name, pass: !!pass, detail: String(detail) }); console.log(`${pass ? 'PASS' : 'FAIL'}  ${name}${detail !== '' ? `  -- ${detail}` : ''}`.replace(/[^ -~]/g, '?')); };
const throws = (fn, kind = Error) => { try { fn(); return false; } catch (e) { return e instanceof kind; } };
const started = Date.now();

// ---------- parts ----------
{
  const s = { a: 3, b: { c: -2, list: [{ x: 5 }] }, word: 'up' };
  const cases = [['1 + 2 * 3', 7], ['-2 ^ 2', -4], ['(1 + 2) * 3', 9], ['a - b.c', 5], ['b.list.0.x / 2', 2.5], ['max(a, abs(b.c), 1)', 3], ['sin(rad(30))', 0.5], ['a >= 3', true], ['word == "up"', true], ['angdiff(350, 10)', -20], ['2 * -a', -6]];
  const bad = cases.filter(([e, w]) => { const v = compile(e)(s); return typeof w === 'number' ? Math.abs(v - w) > 1e-12 : v !== w; });
  const refuses = ['constructor', 'a.constructor', 'b.list.length', 'Math.max(1)', 'process', 'a(1)', '1 +', 'a = 2', 'b["c"]'].filter((e) => !throws(() => compile(e)(s)));
  ok('expressions: values worked by hand, and nothing outside the state is reachable', !bad.length && !refuses.length, bad.length ? bad[0][0] : refuses.length ? `accepted ${refuses}` : `${cases.length} values, 9 refusals`);
  const fm = [[formatNumber(-0.04, 1), '0.0'], [formatNumber(-3, 1), '\u22123.0'], [formatNumber(6400, 0), '6\u2009400'], [formatNumber(NaN, 1), 'no value'], [fillTemplate('{a|1} and {word}', s), '3.0 and up'], [fillTemplate('{a|1}', s, new Set(['a'])), '?']];
  ok('numbers: real minus sign, no negative zero, read back exactly', fm.every(([a, b]) => a === b) && parseNumbers('x \u22126\u2009400.5 and 3')[0] === -6400.5, JSON.stringify(parseNumbers('x \u22126\u2009400.5 and 3')));
}
{
  // The PNG reader against bytes written here, one scanline per filter type.
  const w = 4, h = 5, px = Array.from({ length: h }, (_, y) => Array.from({ length: w }, (_, x) => [(x * 60 + y * 7) & 255, (200 - x * 31 + y) & 255, (x * y * 13) & 255]));
  const paeth = (a, b, c) => { const p = a + b - c, pa = Math.abs(p - a), pb = Math.abs(p - b), pc = Math.abs(p - c); return pa <= pb && pa <= pc ? a : pb <= pc ? b : c; };
  const rows = px.map((row, y) => {
    const cur = row.flat(), up = y ? px[y - 1].flat() : cur.map(() => 0);
    return Buffer.from([y, ...cur.map((v, i) => { const a = i >= 3 ? cur[i - 3] : 0, b = up[i], c = i >= 3 ? up[i - 3] : 0; return (v - [0, a, b, (a + b) >> 1, paeth(a, b, c)][y]) & 255; })]);
  });
  const chunk = (kind, body) => { const b = Buffer.alloc(12 + body.length); b.writeUInt32BE(body.length); b.write(kind, 4, 'latin1'); body.copy(b, 8); return b; };
  const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(w); ihdr.writeUInt32BE(h, 4); ihdr[8] = 8; ihdr[9] = 2;
  const png = Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', ihdr), chunk('IDAT', deflateSync(Buffer.concat(rows))), chunk('IEND', Buffer.alloc(0))]);
  const d = decodePng(png);
  ok('the PNG reader decodes all five filters', d.width === w && d.height === h && px.flat(2).every((v, i) => d.data[i] === v), `${w} x ${h}`);
  const b = { ...d, data: Uint8Array.from(d.data) };
  b.data[(2 * w + 1) * 3] ^= 128;
  const diff = diffImages(d, b);
  ok('image difference finds the one changed pixel', diff.count === 1 && diff.x === 1.5 && diff.y === 2.5, JSON.stringify(diff));
}
{
  // The mesh measure must see overlap: two gears set wrong by a known amount.
  const { model } = await loadLesson(GEARS);
  const pose = (mount, gap = 0) => { const s = model.sample({ driver_teeth: 20, driven_teeth: 40, driver_rpm: 6 }, 0.21); return mesh(transform(model.outline(20), { angle: s.driver.orient, x: s.driver.x }), transform(model.outline(40), { angle: s.driven.orient + mount, x: s.driven.x + gap }), [s.driver.x, 0], [s.driven.x, 0]); };
  const right = pose(0), into = pose(0.5), back = pose(-0.5), close = pose(0, -0.3), apart = pose(0, 0.3);
  // Turning the driven gear 0.5 degrees moves its rim by 40 mm x 0.5 degrees = 0.349 mm. One way that is all overlap with
  // the driving flank; the other way it first uses up the 0.06 mm of backlash. Along the normal, times cos 20.
  const rim = 40 * ((0.5 * Math.PI) / 180), cos = Math.cos((20 * Math.PI) / 180), wantInto = rim * cos, wantBack = (rim - 0.06) * cos;
  ok('mesh measure: right pose touches, wrong poses overlap or part by the expected amount', right.depth === 0 && right.gap.d < 0.004 && Math.abs(into.depth - wantInto) < 0.01 && Math.abs(back.depth - wantBack) < 0.01 && close.depth > 0.05 && apart.gap.d > 0.05,
    `right: overlap ${right.depth}, gap ${right.gap.d.toFixed(4)}; turned 0.5 degrees into the drive flank: ${into.depth.toFixed(3)} mm (expected ${wantInto.toFixed(3)}); the other way: ${back.depth.toFixed(3)} (expected ${wantBack.toFixed(3)}); 0.3 mm too close: ${close.depth.toFixed(3)}; 0.3 mm apart: gap ${apart.gap.d.toFixed(3)}`);
  ok('point in polygon', pointInPolygon([0.5, 0.5], [[0, 0], [1, 0], [1, 1], [0, 1]]) && !pointInPolygon([1.5, 0.5], [[0, 0], [1, 0], [1, 1], [0, 1]]), '');
}
{
  const { lesson, model } = await loadLesson(GEARS);
  const tl = buildTimeline(lesson, model.rephase);
  const random = rng(5);
  let worst = 0;
  for (let i = 0; i < 40; i++) { const t = random() * tl.duration; worst = Math.max(worst, Math.abs(tl.baseSim(t) - steppedSim(lesson, t))); }
  ok('timeline: closed-form clock against stepped integration', worst < 1e-6, `worst ${worst.toExponential(1)} s at 40 times`);
  // Learner events: last one wins, a later stage's script overrides, and a speed change keeps the pose.
  const ev = [{ t: 3, input: 'driver_rpm', to: 12 }, { t: 3.5, input: 'driven_teeth', to: 30 }];
  const turn = (t, e) => model.sample(tl.inputsAt(t, e), tl.simAt(t, e)).driver.turn;
  const jump = Math.abs(turn(3, ev) - turn(3 - 1e-6, [])), after = turn(3.4, ev) - turn(3, ev);
  ok('timeline: events are data, replayed in any order', tl.inputsAt(2, ev).driven_teeth === 40 && tl.inputsAt(4, ev).driven_teeth === 30 && tl.inputsAt(tl.stages[3].start, ev).driven_teeth === 18 && jump < 1e-3 && Math.abs(after - 12 * 6 * 0.4) < 1e-6,
    `speed change at 3 s: jump ${jump.toExponential(1)} degrees, then ${after.toFixed(3)} degrees in 0.4 s at 12 rpm`);
  const early = tl.stages.filter((s) => s.index && tl.at(s.enter + 1e-6, []).stage.id !== s.id);
  const settled = tl.stages.filter((s) => { const a = tl.at(s.start, []), b = tl.at(s.start + 0.4, []); return JSON.stringify([a.inputs, a.layers, a.camera]) !== JSON.stringify([b.inputs, b.layers, b.camera]); });
  ok('timeline: captions change before their numbers do, and every beat is settled', !early.length && !settled.length && LEAD > 0.7, settled.map((s) => s.id).join(', ') || `${tl.stages.length} beats`);
}
{
  const { lesson } = await loadLesson(GEARS);
  const schema = JSON.parse(readFileSync(join(HERE, 'lesson.schema.json'), 'utf8'));
  const breakIt = (fn) => { const c = structuredClone(lesson); fn(c); return schemaErrors(schema, c); };
  const cases = { missing: (c) => delete c.omissions, unknown: (c) => { c.extra = 1; }, type: (c) => { c.inputs[0].min = '18'; }, empty: (c) => { c.expected_cases = []; }, question: (c) => { c.question = 'Gears turn.'; }, measure: (c) => { c.drawn[0].measure = 'vibes'; } };
  const missed = Object.entries(cases).filter(([, fn]) => breakIt(fn).length === 0).map(([k]) => k);
  ok('schema: clean lessons pass, six broken ones do not', !schemaErrors(schema, lesson).length && !missed.length, missed.join(', ') || Object.keys(cases).join(', '));
  // Contract rules the schema cannot say.
  const rules = {
    'no typed numbers in captions': (c) => { c.story.stages[0].caption = 'Red has 20 teeth.'; },
    'the film shows its words long enough to read': (c) => { c.story.stages[0].film_caption = c.story.stages[0].caption; },
    'ranges, steps, stages and layers are consistent': (c) => { c.story.stages[1].show = ['nothing']; },
    'every state path exists': (c) => { c.readouts[0].value = 'driver.speed_of_light'; },
    'each question has exactly one option the model agrees with': (c) => { c.story.stages[3].predict.options[2].value = 11; },
    'independent expected cases': (c) => { c.expected_cases[0].expect['driven.rpm'] = 3; },
    'more blue teeth, slower blue wheel': (c) => { c.properties[0].direction = 'increasing'; },
  };
  const slipped = [];
  for (const [name, fn] of Object.entries(rules)) {
    const loaded = await loadLesson(GEARS);
    fn(loaded.lesson);
    const r = new Report();
    if (validateLesson(loaded, r)) await checkModel({ ...loaded, checks: {} }, r);
    if (!r.failed.includes(name)) slipped.push(`${name} (failed instead: ${r.failed})`);
  }
  const jumpy = await loadLesson(GEARS);
  for (const d of jumpy.lesson.drawn) delete d.jumps;
  const jr = new Report();
  if (validateLesson(jumpy, jr)) await checkModel({ ...jumpy, checks: {} }, jr);
  const lead = jr.results.find((x) => x.name === 'motion is continuous between transitions');
  ok('continuity: an unexplained jump is a review lead, not a pass', lead.status === 'UNKNOWN' && /rim arc/.test(lead.detail), lead.detail);
  ok('contract: each broken lesson file fails the check written for it', !slipped.length, slipped.join('; ') || `${Object.keys(rules).length} rules`);
}

// ---------- the two lessons and the defects ----------
const page = await Page.start();
metrics.chrome = page.version;
const list = (r, status) => r.results.filter((x) => x.status === status).map((x) => `${x.name} (${x.detail})`);

for (const [id, dir] of [['gears', GEARS], ['straightline', LINE]]) {
  const r = await check(dir, { page });
  metrics[id] = r.counts;
  writeFileSync(join(OUT, `${id}.report.json`), JSON.stringify({ lesson: id, counts: r.counts, results: r.results }, null, 2) + '\n');
  ok(`${id}: every check passes, none unknown`, r.exit === 0 && r.counts.PASS > 45, r.exit ? [...list(r, 'FAIL'), ...list(r, 'UNKNOWN')].slice(0, 3).join(' | ') : `${r.counts.PASS} pass`);
}

const V = '/lessons/lesson/view.mjs', M = '/lessons/lesson/model.mjs', P = '/player/player.mjs', C = '/player/player.css', J = '/lessons/lesson/lesson.json';
/** A patch that must really change the file, so a plant can never be empty. */
const sub = (from, to) => (text) => { const next = text.replace(from, to); if (next === text) throw new Error(`plant did not apply: ${from}`); return next; };
const both = (...fns) => (text) => fns.reduce((t, f) => f(t), text);

// Harmless variants: other ink colors, long captions, an offset beat. They must not be flagged.
{
  const recolor = both(sub('--cause: #c2351a;', '--cause: #8a4b00;'), sub('--effect: #17589c;', '--effect: #0b6a4a;'));
  const r = await check(GEARS, { page, skipModel: true, only: ['readouts', 'geometry', 'layout'], patches: { [C]: recolor }, states: 5 });
  ok('clean variant not flagged: another palette', r.exit === 0, list(r, 'FAIL').join(' | ') || `${r.counts.PASS} pass`);
  const wordy = (text) => { const l = JSON.parse(text); l.story.stages[0].caption += ' Watch the painted tooth on each wheel and follow it all the way round, then look again at the other one and compare where they are.'; return JSON.stringify(l); };
  const r2 = await check(LINE, { page, skipModel: true, only: ['layout', 'names', 'clock'], patches: { [J]: wordy } });
  ok('clean variant not flagged: a much longer caption', r2.exit === 0, list(r2, 'FAIL').join(' | ') || `${r2.counts.PASS} pass`);
}

// Planted defects. Each names the check that must fail. `quiet` names checks that must still pass, so the report
// points at the defect and not everywhere.
const plants = [
  { name: 'a figure label works out its own speed (right by luck, not from the model)', only: ['readouts', 'geometry', 'state'], expect: ['no number in the figure is typed or worked out by the view'], quiet: ['every readout equals the model', 'the drawing agrees with the model'],
    patches: { [V]: both(sub("text: 'middle point' });", "text: 'middle point' });\n  const own = s(overlay, 'text', { x: 40, y: 40, 'font-size': 16 });"), sub('touch.setAttribute(', "own.textContent = `${(ui.inputs.driver_rpm * ui.inputs.driver_teeth / ui.inputs.driven_teeth).toFixed(1)} rpm`;\n    touch.setAttribute(")) } },
  { name: 'a readout is computed apart from the model, with the same formula', only: ['readouts', 'state'], expect: ['one state store: change the model, and readouts, words and picture all follow'], quiet: ['every readout equals the model'],
    patches: { [P]: sub('out.textContent = masked ? \'?\' : valueText(getPath(scope, r.value), r.digits);', "out.textContent = masked ? '?' : r.value === 'driven.rpm' ? valueText(-m.inputs.driver_rpm * m.inputs.driver_teeth / m.inputs.driven_teeth, 1) : valueText(getPath(scope, r.value), r.digits);") } },
  { name: 'a readout rounds an already rounded number', only: ['readouts'], expect: ['every readout equals the model'], quiet: ['the drawing agrees with the model'],
    patches: { [P]: sub("valueText(getPath(scope, r.value), r.digits);\n      if (masked)", "valueText(typeof getPath(scope, r.value) === 'number' ? Math.round(getPath(scope, r.value)) : getPath(scope, r.value), r.digits);\n      if (masked)") } },
  { name: 'the view ignores an input (the arrow never hears about speed)', only: ['readouts', 'geometry'], expect: ['every input changes the picture and a readout', 'the drawing agrees with the model'], quiet: ['every readout equals the model', 'pixels: marks are painted where the model says'],
    patches: { [V]: both(sub('const end = 90 + 6 * w.rpm;', 'const end = 90 + 36 * Math.sign(w.rpm);'), sub('arc(w.x, w.y, r, 90, 6 * w.rpm)', 'arc(w.x, w.y, r, 90, 36 * Math.sign(w.rpm))')) } },
  { name: 'the view ignores an input (blue always has 40 teeth)', only: ['readouts', 'geometry'], expect: ['the drawing agrees with the model', 'drawn teeth mesh on the page: no overlap beyond 0.004 mm'], alt: ['pixels: marks are painted where the model says'], quiet: ['every readout equals the model'],
    patches: { [V]: sub('      wheel(part, w);', "      wheel(part, part === 'driven' ? { ...w, teeth: 40, pitch: 40, root: 37.5, tip: 42 } : w);") } },
  { name: 'sign error in the picture (blue turns the same way as red)', only: ['readouts', 'geometry'], expect: ['the drawing agrees with the model'], quiet: ['every readout equals the model', 'the text description says what the model says'],
    patches: { [V]: sub('rotate(${w.orient})`', "rotate(${part === 'driven' ? 180 - (w.orient - 180) : w.orient})`") } },
  { name: 'the drawing is upside down (world frame not flipped)', only: ['geometry'], expect: ['the frame of the drawing is true: uniform scale, right way up'], quiet: ['no script errors, nothing fetched from elsewhere'],
    patches: { [P]: sub('`matrix(${scale} 0 0 ${-scale} ${tx} ${ty})`', '`matrix(${scale} 0 0 ${scale} ${tx} ${ty})`') } },
  { name: 'paint and transform disagree (a mark is drawn off its own center)', only: ['geometry'], expect: ['pixels: marks are painted where the model says'], quiet: ['the drawing agrees with the model'],
    patches: { [V]: sub("'data-dot': '', r: 1.15 }) };", "'data-dot': '', r: 1.15, style: 'transform: translate(1.2px, 0px)' }) };\n    wheels[part].dot.getScreenCTM = () => wheels[part].g.getScreenCTM();") } },
  { name: 'seek-order dependence (the blue wheel eases toward its angle)', only: ['seek', 'geometry'], expect: ['seek order does not matter'], alt: ['the drawing agrees with the model'], quiet: ['bad times are refused'],
    patches: { [V]: both(sub('export function mount(', 'let last = 0;\nexport function mount('), sub('      wheel(part, w);', "      if (part === 'driven') last += (w.orient - last) * 0.6;\n      wheel(part, part === 'driven' ? { ...w, orient: last } : w);")) } },
  { name: 'the clock adds up frame steps, so live play and seeking part', only: ['seek', 'clock'], expect: ['stopping live play shows the same as seeking there'], quiet: ['seek order does not matter'],
    patches: { [P]: both(sub('let playing = null; ', 'let drift = 0; let playing = null; '), sub('sampleModel({ ...moment.inputs }, moment.sim)', 'sampleModel({ ...moment.inputs }, moment.sim + drift)'), sub('    if (to !== T) set(to);', '    if (to !== T) { drift += 0.002; set(to); }'), sub('setTime(t) { playing = null;', 'setTime(t) { playing = null; drift = 0;')) } },
  { name: 'an unlabeled control', only: ['names'], expect: ['every control and the figure have a name a screen reader can say'], quiet: ['the figure description changes with the state'],
    patches: { [P]: sub("el('label', { for: id, text: i.label })", "el('span', { class: 'fake-label', text: i.label })") } },
  { name: 'the description never changes', only: ['names', 'readouts'], expect: ['the figure description changes with the state'], alt: ['the text description says what the model says'], quiet: ['every readout equals the model'],
    patches: { [P]: sub('words.textContent = fillTemplate(lesson.words, scope, hidden);', "words.textContent ||= fillTemplate(lesson.words, scope, hidden);") } },
  { name: 'the caption is a live region and talks on every change', only: ['names'], expect: ['live regions stay quiet while the story plays'], quiet: ['every control and the figure have a name a screen reader can say'],
    patches: { [P]: sub("const caption = el('div', { class: 'lk-caption' }", "const caption = el('div', { class: 'lk-caption', 'aria-live': 'polite' }") } },
  { name: 'overflow at phone width', only: ['layout'], expect: ['readable at 390 px: nothing overflows, overlaps or shrinks'], quiet: ['readable at 1280 px: nothing overflows, overlaps or shrinks'],
    patches: { [C]: (t) => t + '\n.lk-block { min-width: 480px; }\n' } },
  { name: 'labels overlap', only: ['layout'], expect: ['readable at 390 px: nothing overflows, overlaps or shrinks'], lesson: LINE, quiet: ['text contrast, measured in pixels, is at least 4.5 to 1'],
    patches: { [V]: sub("place('P', c, n);", "place('P', -c, -n); letters.P.setAttribute('x', letters.M.getAttribute('x')); letters.P.setAttribute('y', letters.M.getAttribute('y'));") } },
  { name: 'labels too small on a phone', only: ['layout'], expect: ['readable at 390 px: nothing overflows, overlaps or shrinks'], quiet: ['readable at 1280 px: nothing overflows, overlaps or shrinks'],
    patches: { [V]: sub('const fs = compact ? 15 : 18;', 'const fs = compact ? 9 : 18;') } },
  { name: 'text too faint', only: ['layout'], expect: ['text contrast, measured in pixels, is at least 4.5 to 1'], quiet: ['readable at 1280 px: nothing overflows, overlaps or shrinks'],
    patches: { [C]: sub('--ink-2: #48564d;', '--ink-2: #9aa69d;') } },
  { name: 'the focus ring is removed', only: ['keyboard'], expect: ['every control can be focused, and the focus can be seen'], quiet: ['every stage is reachable with the keyboard alone'],
    patches: { [C]: (t) => t + '\n* { outline: none !important; }\n.lk input[type="range"]::-webkit-slider-thumb { outline: none !important; }\n' } },
  { name: 'Next is a picture of a button', only: ['keyboard'], expect: ['every stage is reachable with the keyboard alone'], quiet: ['no script errors, nothing fetched from elsewhere'],
    patches: { [P]: sub("const bNext = button('Next', () => step(1), { 'data-act': 'next' });", "const bNext = el('div', { class: 'fake', 'data-act': 'next', text: 'Next', onclick: () => step(1) });") } },
  { name: 'reduced motion is ignored', only: ['motion'], expect: ['reduced motion is honored'], quiet: ['no script errors, nothing fetched from elsewhere'],
    patches: { [P]: sub('if (reduced.matches) t =', 'if (false) t =') } },
  { name: 'an invalid entry is silently clamped', only: ['inputs'], expect: ['invalid entries are rejected or visibly clamped'], quiet: ['no script errors, nothing fetched from elsewhere'],
    patches: { [P]: sub("function tell(name, text, bad) {", "function tell(name, text, bad) { text = ''; bad = false;") } },
  { name: 'the answer is readable before the question is answered', only: ['predict'], expect: ['question in "Swap the wheels" comes before its answer'], quiet: ['no script errors, nothing fetched from elsewhere'],
    patches: { [P]: sub("out.textContent = masked ? '?' :", "out.textContent =") } },
  { name: 'the picture gives the answer away', only: ['predict'], expect: ['question in "Swap the wheels" comes before its answer'], quiet: ['no script errors, nothing fetched from elsewhere'],
    patches: { [V]: sub('const shown = masked(`${part}.rpm`) ? 0 : layers.speed;', 'const shown = layers.speed;') } },
  { name: 'the time slider walks past the question', only: ['predict'], expect: ['question in "Swap the wheels" comes before its answer'], quiet: ['no script errors, nothing fetched from elsewhere'],
    patches: { [P]: sub('return g ? Math.min(top, g.gate) : top;', 'return playing && g ? Math.min(top, g.gate) : top;') } },
  { name: 'restart keeps the learner\'s changes', only: ['transport'], expect: ['play moves, pause holds, restart returns to the start'], quiet: ['no script errors, nothing fetched from elsewhere'],
    patches: { [P]: sub('function restart() { playing = null; events = [];', 'function restart() { playing = null;') } },
  { name: 'a wheel is mounted half a degree out, so the teeth overlap', only: ['geometry', 'readouts'], lesson: GEARS, expect: ['drawn teeth mesh on the page: no overlap beyond 0.004 mm'], quiet: ['every readout equals the model'],
    patches: { [V]: sub('rotate(${w.orient})`', "rotate(${w.orient - (part === 'driven' ? 0.5 : 0)})`") } },
  { name: 'a script error', only: ['seek'], expect: ['no script errors, nothing fetched from elsewhere'], quiet: ['bad times are refused'],
    patches: { [V]: sub('export function mount(', "setTimeout(() => { throw new Error('late'); }, 0);\nexport function mount(") } },
];
const modelPlants = [
  { name: 'sign error in the model', lesson: GEARS, from: 'const turn2 = -turn1 * ratio;', to: 'const turn2 = turn1 * ratio;', expect: ['independent expected cases', 'the same length of rim passes on both wheels', 'teeth mesh over a full tooth cycle: no overlap beyond 0.004 mm, always in contact'] },
  { name: 'ratio upside down', lesson: GEARS, from: 'const ratio = z1 / z2;', to: 'const ratio = z2 / z1;', expect: ['independent expected cases', 'more blue teeth, slower blue wheel'] },
  { name: 'wrong pressure angle in the tooth cutter', lesson: GEARS, from: 'const depth = DEDENDUM * MODULE, rho', to: 'const ALPHA = 14.5 / DEG; const depth = DEDENDUM * MODULE, rho', expect: ['tooth flanks are involutes, against the closed form', 'teeth mesh over a full tooth cycle: no overlap beyond 0.004 mm, always in contact'] },
  { name: 'hidden state in the model', lesson: GEARS, from: 'const ratio = z1 / z2;', to: 'globalThis.__n = (globalThis.__n || 0) + 1e-6; const ratio = z1 / z2 + globalThis.__n;', expect: ['pure: equal inputs and time give equal state, in any order'] },
  { name: 'bad inputs silently clamped in the model', lesson: GEARS, from: 'if (v < l.min || v > l.max) throw new RangeError(`${key} must be from ${l.min} to ${l.max}`);', to: 'if (v < l.min || v > l.max) inputs = { ...inputs, [key]: Math.min(l.max, Math.max(l.min, v)) };', expect: ['invalid inputs are refused'] },
  { name: 'a clock in the model', lesson: GEARS, from: 'const ratio = z1 / z2;', to: 'const ratio = z1 / z2 + 0 * Date.now();', expect: ['no clocks, chance or requests in the model or view'] },
  { name: 'inversion with the wrong power', lesson: LINE, from: 'const power = LONG * LONG - short * short;\n  const oq', to: 'const power = LONG * LONG - short * short * 1.01;\n  const oq', expect: ['independent expected cases', 'closed form against a numeric solve of the rod lengths', 'every rod keeps its length'] },
  { name: 'a product that is only nearly constant', lesson: LINE, from: 'const oq = power / op;', to: 'const oq = power / op + 0.02 * Math.sin(swing);', expect: ['OP times OQ never changes during a swing', 'closed form against a numeric solve of the rod lengths'] },
];

for (const d of modelPlants) {
  const text = readFileSync(join(d.lesson, 'model.mjs'), 'utf8').replaceAll('\r\n', '\n');
  const broken = sub(d.from, d.to)(text);
  const loaded = await loadLesson(d.lesson, { modelText: broken });
  const r = new Report();
  if (validateLesson(loaded, r, { modelSource: broken })) await checkModel(loaded, r);
  const missed = d.expect.filter((n) => !r.failed.includes(n));
  ok(`caught in the model: ${d.name}`, !missed.length, missed.length ? `not caught by: ${missed.join('; ')} (failed: ${r.failed.join('; ')})` : d.expect.join('; '));
}
delete globalThis.__n;

for (const d of quick ? plants.slice(0, 6) : plants) {
  const r = await check(d.lesson || GEARS, { page, skipModel: true, only: [...d.only, 'page'], patches: d.patches, states: 4 });
  // A check that crashed proves nothing, so it does not count as a catch.
  const missed = d.expect.filter((n) => !r.results.some((x) => x.name === n && x.status === 'FAIL' && !/could not finish/.test(x.detail))), noisy = (d.quiet || []).filter((n) => !r.results.some((x) => x.name === n && x.status === 'PASS') && r.results.some((x) => x.name === n));
  const unexpected = r.failed.filter((n) => !d.expect.includes(n) && !(d.alt || []).includes(n) && n !== 'still no script errors after all of it');
  d.also = unexpected;
  ok(`caught: ${d.name}`, !missed.length && !noisy.length, missed.length ? `not caught by: ${missed.join('; ')} (failed: ${r.failed.join('; ') || 'nothing'})` : noisy.length ? `also blamed: ${noisy.join('; ')}` : `${d.expect[0]}: ${r.results.find((x) => x.name === d.expect[0]).detail.slice(0, 150)}`);
}

// ---------- film ----------
{
  const f = await film(GEARS, { out: join(SCRATCH, 'gears.mp4'), fps: 1, seconds: 36, crf: 20, probes: 4 });
  ok('film: frames match live seeks, digests match, the file shows those frames', f.pass, f.checks.map((c) => c.detail).join(' | '));
  metrics.film = { frames: f.frames, seconds: f.seconds };
  // A view that reads the wall clock must not pass.
  const clock = sub('      wheel(part, w);', "      wheel(part, part === 'driver' ? { ...w, orient: w.orient + (performance.now() % 1000) / 100 } : w);");
  const bad = await film(GEARS, { out: join(SCRATCH, 'clock.mp4'), fps: 1, seconds: 6, patches: { [V]: clock }, probes: 2 });
  const c = bad.checks.find((x) => x.name === 'film frames match live seeks');
  ok('caught: a view that reads the wall clock, in the film', c && !c.pass, c?.detail);
}

// The films kept in out/films must still be films of these lessons: decode frames and compare with live seeks now.
for (const [id, dir] of [['gears', GEARS], ['straightline', LINE]]) {
  const file = join(OUT, 'films', `${id}.mp4`);
  if (!existsSync(file)) { notRun.push(`film of ${id}: out/films/${id}.mp4 is not there`); continue; }
  const run = (...a) => execFileSync('ffmpeg', ['-v', 'error', ...a, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], { maxBuffer: 1 << 28 });
  const psnr = (a, b) => { let se = 0; for (let i = 0; i < a.length; i++) se += (a[i] - b[i]) ** 2; return 10 * Math.log10((255 * 255) / (se / a.length)); };
  const probe = JSON.parse(execFileSync('ffprobe', ['-v', 'error', '-count_frames', '-show_entries', 'stream=width,height,r_frame_rate,nb_read_frames,color_space,color_primaries,color_transfer,color_range', '-of', 'json', file])).streams[0];
  const server = await serveLesson(dir);
  await page.size(960, 540);
  await page.open(`${server.url}?film`);
  const due = Math.round(await page.run('window.__scene.duration') * 24);
  const stream = probe.width === 960 && probe.height === 540 && probe.r_frame_rate === '24/1' && Number(probe.nb_read_frames) === due && [probe.color_space, probe.color_primaries, probe.color_transfer, probe.color_range].join() === 'bt709,bt709,bt709,tv';
  const live = async (t) => { await page.run(`window.__scene.seek(${t}), true`); const f = join(SCRATCH, 'live.png'); writeFileSync(f, await page.shot()); return run('-i', f); };
  let low = 99, margin = 99;
  for (const t of [2.5, 8, 13.5, 32.5]) {
    const frame = run('-ss', String(t), '-i', file, '-frames:v', '1');
    const right = psnr(frame, await live(t)), wrong = psnr(frame, await live(t + 0.7));
    low = Math.min(low, right);
    margin = Math.min(margin, right - wrong);
  }
  await server.close();
  ok(`the kept film of ${id} still shows the lesson`, stream && low > 27 && margin > 1.5, `${probe.nb_read_frames} of ${due} frames at ${probe.r_frame_rate}, ${probe.width}x${probe.height}, tagged ${probe.color_space}; 4 frames, lowest PSNR ${low.toFixed(1)} dB, at least ${margin.toFixed(1)} dB better than 0.7 s later`);
}

// ---------- packed page ----------
{
  for (const [id, dir] of [['gears', GEARS], ['straightline', LINE]]) {
    const file = join(SCRATCH, `${id}.html`);
    const html = await pack(dir);
    writeFileSync(file, html);
    const server = await serveLesson(dir);
    await page.size(1280, 860);
    const same = [];
    for (const t of [2.3, 19.4, 30]) {
      const opened = await page.open(`${pathToFileURL(file).href}#t=${t}`);
      const a = opened ? await page.run('window.__scene.digest()') : 'not ready', errors = opened ? await page.errors() : ['not ready'];
      await page.open(`${server.url}#t=${t}`);
      same.push(a === (await page.run('window.__scene.digest()')) && !errors.length);
    }
    await server.close();
    ok(`packed ${id} opens from disk and shows the same`, same.every(Boolean) && !/https?:\/\/(?!www\.w3\.org)/.test(html.replace(/base64,[A-Za-z0-9+/=]+/g, '')), `${same.filter(Boolean).length} of 3 digests equal, ${Math.round(html.length / 1024)} KB`);
  }
}

// ---------- command line ----------
{
  const cli = (...a) => spawnSync(process.execPath, ['lessonkit.mjs', ...a], { cwd: HERE, encoding: 'utf8' });
  const bad = join(SCRATCH, 'bad'), unproved = join(SCRATCH, 'unproved'), empty = join(SCRATCH, 'empty');
  mkdirSync(empty, { recursive: true });
  for (const d of [bad, unproved]) { mkdirSync(d, { recursive: true }); for (const f of ['lesson.json', 'model.mjs', 'view.mjs', 'index.html']) cpSync(join(LINE, f), join(d, f)); }
  writeFileSync(join(bad, 'model.mjs'), readFileSync(join(LINE, 'model.mjs'), 'utf8').replace('const oq = power / op;', 'const oq = power / op + 1;'));
  const codes = { 'good lesson': [cli('validate', LINE).status, 0], 'wrong model': [cli('validate', bad).status, 1], 'no independent check': [cli('validate', unproved).status, 2], 'empty folder': [cli('validate', empty).status, 3], 'no such command': [cli('praise', LINE).status, 3] };
  const wrong = Object.entries(codes).filter(([, [a, b]]) => a !== b);
  ok('exit codes: 0 pass, 1 fail, 2 needs review, 3 bad input', !wrong.length, wrong.map(([k, [a]]) => `${k} gave ${a}`).join(', ') || Object.keys(codes).join(', '));
}

// ---------- the package's own example ----------
{
  const at = args.indexOf('--v14');
  const source = findV14(at >= 0 ? args[at + 1] : null);
  if (!source) notRun.push('V14 package example: no folder given (--v14 or V14_GEARS)');
  else {
    const theirs = join(source, '..', '..', 'templates', 'interactive-lesson.schema.json');
    if (existsSync(theirs)) {
      const schema = JSON.parse(readFileSync(theirs, 'utf8')), template = JSON.parse(readFileSync(join(theirs, '..', 'interactive-lesson.json'), 'utf8'));
      const errors = [];
      for (const d of [GEARS, LINE]) errors.push(...schemaErrors(schema, (await loadLesson(d)).lesson));
      ok('both lessons also satisfy the schema of the V14 package', !errors.length && !schemaErrors(schema, template).length && schemaErrors(schema, { ...template, inputs: [] }).length > 0, errors.join('; ') || 'and so does its template; an empty input list does not');
    } else notRun.push('the package schema: not found beside the example');
    const r = await checkV14(source, { page });
    metrics.v14 = r.counts;
    writeFileSync(join(OUT, 'v14-gears.report.json'), JSON.stringify({ what: 'The V14 package example, checked unmodified through adapters/v14-gears.mjs', counts: r.counts, results: r.results }, null, 2) + '\n');
    const pass = (n) => r.results.some((x) => x.name === n && x.status === 'PASS'), fail = (n) => r.failed.includes(n);
    ok('V14 example: what it claims holds (model, readouts, drawing, seeking)', pass('independent expected cases') && pass('every readout equals the model') && pass('the drawing agrees with the model') && pass('seek order does not matter'), `${r.counts.PASS} pass, ${r.counts.FAIL} fail, ${r.counts.UNKNOWN} unknown, ${r.counts['N/A']} n/a`);
    ok('V14 example: its known gaps are reported, not excused', ['follows the time contract', 'a prediction comes before the reveal', 'reduced motion is honored', 'the figure description changes with the state'].every(fail), r.failed.join('; '));
  }
}

await page.close();
rmSync(SCRATCH, { recursive: true, force: true });
const pass = checks.every((c) => c.pass);
metrics.seconds = Math.round((Date.now() - started) / 1000);
const size = (d) => readdirSync(d, { withFileTypes: true }).reduce((n, e) => n + (e.isDirectory() ? size(join(d, e.name)) : readFileSync(join(d, e.name)).length), 0);
metrics.out_kb = Math.round(size(OUT) / 1024);
writeFileSync(join(OUT, 'result.json'), JSON.stringify({ pass, quick, checks, metrics, not_run: notRun }, null, 2) + '\n');
for (const n of notRun) console.log(`NOT RUN  ${n}`);
console.log(`${checks.filter((c) => c.pass).length}/${checks.length} checks passed in ${metrics.seconds} s${existsSync(join(OUT, 'films')) ? '' : ' (no films rendered)'}`);
process.exit(pass ? 0 : 1);

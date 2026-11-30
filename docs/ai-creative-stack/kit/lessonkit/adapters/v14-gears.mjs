// Drives the V14 package's own gears example (index.html + model.js), which is not a lessonkit lesson, so that the same
// checks can run on it. Nothing from the package is included here; the example is read from a folder at run time.
//
//   node adapters/v14-gears.mjs <folder with index.html and model.js> [--report out.json]
import { cpSync, existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import vm from 'node:vm';
import { MEASURE } from '../lib/driver.mjs';
import { BadInput, Report, checkModel } from '../lib/lesson.mjs';
import { checkBrowser } from '../lib/browsercheck.mjs';
import { KIT, Page } from '../lib/page.mjs';

/** The package's template (templates/interactive-lesson.json), with what the checker needs to know added by us. */
export function v14Lesson() {
  return {
    id: 'v14-gears',
    inputs: [
      { name: 'input_teeth', label: 'Input teeth', unit: 'count', min: 10, max: 60, step: 1, default: 20 },
      { name: 'output_teeth', label: 'Driven teeth', unit: 'count', min: 10, max: 60, step: 1, default: 40 },
      { name: 'input_rpm', label: 'Input speed', unit: 'rpm', min: 0, max: 120, step: 1, default: 60 },
    ],
    expected_cases: [
      { note: 'The template\'s own case.', inputs: { input_teeth: 20, output_teeth: 40, input_rpm: 60 }, seconds: 1, expect: { outputRpm: -30, outputAngle: -180 } },
      { note: 'Speed up, worked by hand.', inputs: { input_teeth: 60, output_teeth: 10, input_rpm: 10 }, seconds: 3, expect: { outputRpm: -60, inputAngle: 180, outputAngle: -1080 } },
    ],
    properties: [
      { name: 'more driven teeth, slower output', kind: 'monotonic', input: 'output_teeth', expr: 'ratio', direction: 'decreasing' },
      { name: 'teeth per minute are the same on both wheels', kind: 'equal', left: 'inputRpm * in.input_teeth', right: '-outputRpm * in.output_teeth', tolerance: 1e-9 },
      { name: 'swapping the wheels inverts the ratio', kind: 'symmetry', map: { input_teeth: 'in.output_teeth', output_teeth: 'in.input_teeth' }, left: 'ratio', right: '1 / ratio', tolerance: 1e-12 },
      { name: 'equal wheels turn at equal speed', kind: 'limit', inputs: { input_teeth: 30, output_teeth: 30 }, expr: 'inputRpm + outputRpm', value: 0 },
    ],
  };
}

const R = 1.1;                                     // the example draws 1.1 units of radius per tooth
const markCenter = (x, teeth, angle) => [`${x} + (${R} * ${teeth} - 7) / 2 * sin(rad(${angle}))`, `110 - (${R} * ${teeth} - 7) / 2 * cos(rad(${angle}))`];

export function v14Driver(dir) {
  // The model runs in an empty context: it gets no Node APIs.
  const sandbox = { module: { exports: {} } };
  vm.runInNewContext(readFileSync(join(dir, 'model.js'), 'utf8'), sandbox, { timeout: 2000 });
  const api = sandbox.module.exports;
  const sample = (inputs, seconds) => {
    const extra = Object.keys(inputs || {}).find((k) => !['input_teeth', 'output_teeth', 'input_rpm'].includes(k));
    if (extra) throw new RangeError(`unknown input ${extra}`);   // its function takes positions, so it cannot see one
    // Errors cross from another context, so they are rebuilt here by name.
    try { return { ...api.sample(inputs?.input_teeth, inputs?.output_teeth, inputs?.input_rpm, seconds) }; } catch (e) { throw e.name === 'RangeError' ? new RangeError(e.message) : e; }
  };
  const lesson = v14Lesson();
  const xa = `200 - ${R} * in.output_teeth`, xb = `200 + ${R} * in.input_teeth`;
  const driver = {
    kind: 'foreign',
    lesson, sample,
    frame: 'svg', yUp: false, figure: 'svg',
    readouts: [{ label: 'Input speed', value: 'inputRpm', digits: 0 }, { label: 'Output speed', value: 'outputRpm', digits: 1 }, { label: 'Ratio', value: 'ratio', digits: 2 }],
    drawn: [
      { name: 'input wheel angle', selector: '#a', measure: 'rotation', expect: 'inputAngle', tolerance: 0.05 },
      { name: 'driven wheel angle', selector: '#b', measure: 'rotation', expect: 'outputAngle', tolerance: 0.05 },
      { name: 'input wheel center', selector: '#a', measure: 'origin', expect: [xa, '110'], tolerance: 0.02 },
      { name: 'driven wheel center', selector: '#b', measure: 'origin', expect: [xb, '110'], tolerance: 0.02 },
      { name: 'input wheel radius', selector: '#ac', measure: 'radius', expect: `${R} * in.input_teeth`, tolerance: 0.05 },
      { name: 'driven wheel radius', selector: '#bc', measure: 'radius', expect: `${R} * in.output_teeth`, tolerance: 0.05 },
      { name: 'input mark', selector: '#am', measure: 'center', expect: markCenter(xa, 'in.input_teeth', 'inputAngle'), tolerance: 0.05, pixels: true },
      { name: 'driven mark', selector: '#bm', measure: 'center', expect: markCenter(xb, 'in.output_teeth', 'outputAngle'), tolerance: 0.05, pixels: true },
    ],
    words: null,
    controls: [{ ...lesson.inputs[0], selector: '#ta' }, { ...lesson.inputs[1], selector: '#tb' }],
    buttons: { play: '#play', restart: '#reset', next: null, back: null },
    scrub: null, stages: null, openEnded: true, hasHook: true,
    seekExpr: 'window.seek',
    open: (page, url) => page.open(url, 'typeof GearModel === "object" && typeof window.seek === "function"'),
    setTime: (page, t) => page.run(`window.seek(${t}), true`),
    setInputs: (page, inputs) => page.call((v) => {
      for (const [id, name] of [['ta', 'input_teeth'], ['tb', 'output_teeth']]) if (v[name] !== undefined) { const e = document.getElementById(id); e.value = v[name]; e.dispatchEvent(new Event('input', { bubbles: true })); }
      return true;
    }, inputs),
    clear: async (page) => { await driver.setInputs(page, { input_teeth: 20, output_teeth: 40 }); await page.run('window.seek(0), true'); },
    read: (page) => page.call(() => {
      const num = (id) => Number(document.getElementById(id).value);
      const shown = { input_teeth: num('ta'), output_teeth: num('tb') };
      const text = (id) => document.getElementById(id).textContent;
      /* global time, playing */
      return { T: time, sim: time, playing, revealed: true, hidden: [], events: [], inputs: { ...shown, input_rpm: 60 }, shown, readouts: { inputRpm: text('ir'), outputRpm: text('or'), ratio: text('ratio') }, inFigure: [], looseNumbers: [...document.querySelectorAll('svg text')].map((e) => e.textContent).filter((t) => /\d/.test(t)), words: '' };
    }),
    measure: (page, list) => page.call(MEASURE, list, 'svg'),
    snapshot: (page) => page.call(() => [document.querySelector('svg').outerHTML, document.querySelector('.read').textContent, ...[...document.querySelectorAll('input, output')].map((e) => e.value)].join('\n')),
    patch: (page, list) => page.call((edits) => {
      window.__orig ??= GearModel.sample;
      GearModel.sample = (...a) => { const s = window.__orig(...a); for (const e of edits || []) s[e.path] = s[e.path] * e.mul + e.add; return s; };
      draw();
      return true;
    }, list),
  };
  return driver;
}

/** Find the example: an argument, the V14_GEARS folder, or a copy kept with the catalogue's evidence. */
export function findV14(given) {
  return [given, process.env.V14_GEARS, join(KIT, '..', '..', 'augur', 'data', 'v14', 'examples', 'v14-gears')].filter(Boolean).map((p) => resolve(p)).find((p) => existsSync(join(p, 'index.html')) && existsSync(join(p, 'model.js')));
}

export async function checkV14(source, { page } = {}) {
  const dir = join(KIT, 'out', 'scratch-v14');
  rmSync(dir, { recursive: true, force: true });
  mkdirSync(dir, { recursive: true });
  for (const f of ['index.html', 'model.js']) cpSync(join(source, f), join(dir, f));
  const report = new Report();
  const own = page ? null : await Page.start();
  try {
    const driver = v14Driver(dir);
    await checkModel({ lesson: driver.lesson, model: { sample: driver.sample }, checks: {} }, report);
    await checkBrowser({ dir, driver, page: page || own, report });
  } finally { await own?.close(); rmSync(dir, { recursive: true, force: true }); }
  return report;
}

if (process.argv[1] && pathToFileURL(resolve(process.argv[1])).href === import.meta.url) {
  const { print } = await import('../lessonkit.mjs');
  const source = findV14(process.argv[2]);
  if (!source) { console.error(new BadInput('give the folder that holds the example\'s index.html and model.js').message); process.exit(3); }
  const report = await checkV14(source);
  print(report);
  const at = process.argv.indexOf('--report');
  if (at > 0) { mkdirSync(dirname(resolve(process.argv[at + 1])), { recursive: true }); writeFileSync(resolve(process.argv[at + 1]), JSON.stringify({ counts: report.counts, results: report.results }, null, 2) + '\n'); }
  process.exit(report.exit);
}

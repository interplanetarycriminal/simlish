// What the page must prove in a real browser. Every expectation is computed here in Node from the model and the lesson
// file, then compared with what the page shows: its text, its transforms, its pixels, its focus and its names.
import { compile } from '../player/expr.mjs';
import { parseNumbers, templateParts } from '../player/format.mjs';
import { buildTimeline, LEAD } from '../player/timeline.mjs';
import { serveLesson, sleep } from './page.mjs';
import { corners, defaultsOf, randomInputs, scopeOf, steppedSim } from './lesson.mjs';
import { rng, shuffle, decodePng, diffImages } from './util.mjs';

// Chrome repaints only what changed, and the antialiasing at the edge of a repainted area depends on what was there
// before. Two visits to one state have differed by 2 to 5 pixels with identical DOM. More than this is a real change.
export const REPAINT_NOISE = 25;
const exprOf = (d) => (Array.isArray(d.expect) ? d.expect : [d.expect]);

/** Wait for live play to reach T (a busy machine may give the page no frames for a while). Gives up after 12 s. */
async function playedTo(page, driver, T, done = (r) => r.T >= T) {
  const end = Date.now() + 12000;
  for (;;) { const r = await driver.read(page); if (done(r) || Date.now() > end) return r; await sleep(40); }
}

/** Expected value of a drawn part in a scope. */
function expected(d, scope) {
  if (Array.isArray(d.expect)) return d.expect.map((e) => compile(e)(scope));
  const v = compile(d.expect)(scope);
  if (d.measure === 'centers' || d.measure === 'vertices') return v.map((p) => [p.x, p.y]);
  return v;
}
/** Distance between what was measured and what the model says. */
function gapOf(d, got, want) {
  if (d.measure === 'rotation') return Math.abs((((got - want) % 360) + 540) % 360 - 180);
  if (d.measure === 'centers' || d.measure === 'vertices') {
    if (got.length !== want.length) return Infinity;
    const key = (p) => p[1] * 1e6 + p[0];
    const a = d.measure === 'centers' ? [...got].sort((p, q) => key(p) - key(q)) : got, b = d.measure === 'centers' ? [...want].sort((p, q) => key(p) - key(q)) : want;
    return a.reduce((m, p, i) => Math.max(m, Math.hypot(p[0] - b[i][0], p[1] - b[i][1])), 0);
  }
  if (Array.isArray(want)) return Math.hypot(...want.map((w, i) => got[i] - w));
  return Math.abs(got - want);
}

/** Does a piece of on-screen text show `value` to the declared number of digits? */
function showsNumber(text, value, digits) {
  const n = parseNumbers(text);
  return n.length === 1 && Math.abs(n[0] - value) <= 0.5 * 10 ** -digits + 1e-9 && (Math.abs(value) < 0.5 * 10 ** -digits || Math.sign(n[0]) === Math.sign(value) || n[0] === 0);
}
const showsValue = (text, v, digits) => (typeof v === 'string' ? text.includes(v) : showsNumber(text, v, digits));

/** The numbers a words template must show, in order, against the numbers the page shows. */
function wordsError(text, template, scope) {
  const parts = templateParts(template).map((p) => ({ ...p, v: compile(p.path)(scope) })).filter((p) => typeof p.v === 'number');
  const got = parseNumbers(text);
  if (got.length !== parts.length) return `${got.length} numbers on screen, ${parts.length} expected`;
  for (const [i, p] of parts.entries()) if (Math.abs(got[i] - p.v) > 0.5 * 10 ** -p.digits + 1e-9) return `"${p.path}" shows ${got[i]}, the model says ${p.v}`;
  for (const p of templateParts(template)) { const v = compile(p.path)(scope); if (typeof v === 'string' && !text.includes(v)) return `does not say "${v}"`; }
  return null;
}

export async function checkBrowser({ dir, driver, checks = {}, patches = {}, page, report, only = null, seed = 7, states = 14 }) {
  const server = await serveLesson(dir, patches);
  const { url } = server;
  const lesson = driver.lesson;
  const random = rng(seed);
  const want = (group) => !only || only.includes(group);
  const run = (group, name, fn) => (want(group) ? report.run(group, name, fn) : null);
  const sampleAt = (inputs, sim) => scopeOf(driver.sample(inputs, sim), inputs, sim);
  const tl = driver.stages ? buildTimeline(lesson, null) : null;
  // Story times where nothing is hidden.
  const free = (t) => !tl || !tl.stages.some((s) => s.predict && t >= s.enter - 0.05 && t <= s.gate + 0.05);
  const span = tl ? tl.duration : 20;
  const someTime = () => { for (;;) { const t = Math.round(random() * span * 1000) / 1000; if (free(t)) return t; } };

  try {
    await page.media({ 'prefers-reduced-motion': 'no-preference' });
    await page.size(1280, 900);
    if (!(await report.run('page', 'page opens and becomes ready', async () => { const ok = await driver.open(page, url); const e = await page.errors(); return { pass: ok, detail: ok ? page.version : `never ready: ${e.join('; ') || 'no error reported'}` }; }))) return;

    await run('page', 'no script errors, nothing fetched from elsewhere', async () => {
      const errors = await page.errors();
      const away = await page.call(() => performance.getEntriesByType('resource').map((r) => r.name).filter((n) => !n.startsWith(location.origin) && !n.startsWith('data:')));
      return { pass: !errors.length && !away.length, detail: [...errors, ...away].join('; ') || 'offline and clean' };
    });

    // ---- clock ----
    await run('clock', 'model time follows the declared rates', async () => {
      if (!tl) return { status: 'N/A', detail: 'the page has no story clock' };
      let worst = 0;
      const times = [0, 0.3, tl.duration, ...tl.stages.flatMap((s) => [s.enter + 0.2, s.start, s.start + 1, ...(s.gate ? [s.gate, s.gate + 0.31] : [])])];
      await driver.clear(page);
      for (const t of times) { await driver.setTime(page, t); worst = Math.max(worst, Math.abs((await driver.read(page)).sim - steppedSim(lesson, Math.min(t, tl.duration + (driver.openEnded ? 1e9 : 0))))); }
      return { pass: worst < 2e-4, detail: `${times.length} story times against stepped integration, worst ${worst.toExponential(1)} s` };
    });

    // ---- readouts, words and geometry at random states ----
    const probes = Array.from({ length: states }, () => ({ t: someTime(), inputs: randomInputs(lesson, random) }));
    probes.push(...corners(lesson).slice(0, 8).map((inputs) => ({ t: someTime(), inputs })));
    if (want('readouts') || want('geometry')) {
      const bad = { read: [], words: [], drawn: [], ctl: [], loose: [] };
      let nRead = 0, nDrawn = 0, worstDrawn = 0;
      const ok = await report.run('readouts', 'every state can be reached through the page controls', async () => {
        for (const p of probes) {
          await driver.clear(page);
          await driver.setTime(page, p.t);
          await driver.setInputs(page, p.inputs);
          const r = await driver.read(page);
          for (const i of lesson.inputs) if (Object.hasOwn(r.shown, i.name) && (r.shown[i.name] !== p.inputs[i.name] || r.inputs[i.name] !== p.inputs[i.name])) bad.ctl.push(`${i.name}: set ${p.inputs[i.name]}, control shows ${r.shown[i.name]}, page uses ${r.inputs[i.name]}`);
          const scope = sampleAt({ ...r.inputs, ...r.shown }, r.sim);
          for (const q of driver.readouts) { nRead++; const v = compile(q.value)(scope); if (!showsValue(r.readouts[q.value] ?? '', v, q.digits)) bad.read.push(`${q.label} shows "${r.readouts[q.value]}", the model says ${typeof v === 'number' ? v.toFixed(q.digits) : v}`); }
          for (const f of r.inFigure) { nRead++; const v = compile(f.path)(scope); if (!showsValue(f.text, v, f.digits)) bad.read.push(`figure label ${f.path} shows "${f.text}", the model says ${v}`); }
          bad.loose.push(...r.looseNumbers);
          if (driver.words) { const e = wordsError(r.words, driver.words.template, scope); if (e) bad.words.push(e); }
          const got = await driver.measure(page, driver.drawn);
          driver.drawn.forEach((d, k) => {
            nDrawn++;
            if (got[k].missing) { const w = expected(d, scope); if (!(Array.isArray(w) && !w.length)) bad.drawn.push(`${d.name}: nothing matches ${d.selector}`); return; }
            const g = gapOf(d, got[k].value, expected(d, scope));
            worstDrawn = Math.max(worstDrawn, g / d.tolerance);
            if (!(g <= d.tolerance)) bad.drawn.push(`${d.name} is off by ${Number.isFinite(g) ? g.toFixed(3) : 'a different number of parts'} (tolerance ${d.tolerance})`);
          });
        }
        return { pass: !bad.ctl.length, detail: bad.ctl.length ? bad.ctl.slice(0, 3).join('; ') : `${probes.length} random seeks with random inputs, set on the controls` };
      });
      if (ok || bad.ctl.length) {
        const uniq = (a) => [...new Set(a)].slice(0, 3).join('; ');
        if (want('readouts')) {
          report.test('readouts', 'every readout equals the model', !bad.read.length, bad.read.length ? uniq(bad.read) : `${nRead} readings, within displayed rounding`);
          report.test('readouts', 'no number in the figure is typed or worked out by the view', !bad.loose.length, bad.loose.length ? `not tied to a state value: ${uniq(bad.loose)}` : 'every figure label with digits names its state path');
          if (driver.words) report.test('readouts', 'the text description says what the model says', !bad.words.length, bad.words.length ? uniq(bad.words) : `${probes.length} descriptions, every number checked`);
          else report.add('readouts', 'the text description says what the model says', 'FAIL', 'the page has no description made from state');
        }
        if (want('geometry')) report.test('geometry', 'the drawing agrees with the model', !bad.drawn.length, bad.drawn.length ? uniq(bad.drawn) : `${nDrawn} transforms and outlines read back, worst ${(worstDrawn * 100).toFixed(0)}% of tolerance`);
      }
    }

    await run('geometry', 'the frame of the drawing is true: uniform scale, right way up', async () => {
      const m = await page.call((q) => { const c = document.querySelector(q).getScreenCTM(); return [c.a, c.b, c.c, c.d]; }, driver.frame);
      const [a, b, c, d] = m;
      const up = driver.yUp ? -1 : 1;
      const pass = a > 0 && Math.abs(b) < 1e-9 && Math.abs(c) < 1e-9 && Math.abs(d - up * a) < 1e-6 * a;
      return { pass, detail: `screen matrix ${m.map((x) => x.toFixed(3)).join(' ')}` };
    });

    // Pixels: hide one marked element, see which pixels change, and compare their center with the model.
    await run('geometry', 'pixels: marks are painted where the model says', async () => {
      const list = driver.drawn.filter((d) => d.pixels);
      if (!list.length) return { status: 'UNKNOWN', detail: 'no drawn part is marked for pixel checking' };
      await page.size(1280, 900, 2);
      let worst = 0, n = 0;
      const notes = [];
      for (const p of probes.slice(0, 4)) {
        await driver.clear(page);
        await driver.setTime(page, p.t);
        await driver.setInputs(page, p.inputs);
        await page.run('scrollTo(0, 0)');
        const r = await driver.read(page), scope = sampleAt({ ...r.inputs, ...r.shown }, r.sim);
        const geo = await page.call((frame, fig) => { const c = document.querySelector(frame).getScreenCTM(), b = document.querySelector(fig).getBoundingClientRect(); return { c: [c.a, c.b, c.c, c.d, c.e, c.f], b: { x: b.x, y: b.y, width: b.width, height: b.height } }; }, driver.frame, driver.figure);
        const clip = { x: Math.floor(geo.b.x), y: Math.floor(geo.b.y), width: Math.ceil(geo.b.width), height: Math.ceil(geo.b.height) };
        const base = decodePng(await page.shot(clip));
        for (const d of list) {
          const [wx, wy] = expected(d, scope);
          const sx = geo.c[0] * wx + geo.c[2] * wy + geo.c[4] - clip.x, sy = geo.c[1] * wx + geo.c[3] * wy + geo.c[5] - clip.y;
          if (sx < 8 || sy < 8 || sx > clip.width - 8 || sy > clip.height - 8) continue;   // outside the frame of a close-up
          // In the finished picture it must be seen; alone on the sheet its center must be the model's point.
          const set = (fig, mine) => page.call((q, f, a, b) => { document.querySelector(f).style.visibility = a; document.querySelector(q).style.visibility = b; return true; }, d.selector, driver.figure, fig, mine);
          await set('', 'hidden');
          const without = decodePng(await page.shot(clip));
          await set('hidden', 'visible');
          const alone = decodePng(await page.shot(clip));
          await set('hidden', 'hidden');
          const blank = decodePng(await page.shot(clip));
          await set('', '');
          const seen = diffImages(base, without).count, diff = diffImages(blank, alone), k = base.width / clip.width;
          const off = Math.hypot(diff.x / k - sx, diff.y / k - sy);
          n++;
          if (seen < 30) notes.push(`${d.name}: hidden behind other parts (${seen} pixels show)`);
          if (!(off <= 0.75)) notes.push(`${d.name}: painted ${off.toFixed(2)} px from the model's place`);
          else worst = Math.max(worst, off);
        }
      }
      await page.size(1280, 900);
      return { pass: !notes.length && n >= list.length, detail: notes.length ? [...new Set(notes)].slice(0, 3).join('; ') : `${n} marks found in pixels, worst ${worst.toFixed(2)} px` };
    });

    await run('geometry', 'every input changes the picture and a readout', async () => {
      const t = tl ? tl.stages.at(-1).start + 2.3 : 2.3;
      const weak = [];
      const start = defaultsOf(lesson);
      for (const i of lesson.inputs) {
        if (!driver.controls.some((c) => c.name === i.name)) { weak.push(`${i.name}: declared, but the page has no control for it`); continue; }
        const shots = [];
        for (const v of [i.min, i.max]) {
          await driver.clear(page);
          await driver.setTime(page, t);
          await driver.setInputs(page, { ...start, [i.name]: v });
          const r = await driver.read(page), scope = sampleAt({ ...r.inputs, ...r.shown }, r.sim);
          shots.push({ r, want: driver.drawn.map((d) => expected(d, scope)), got: await driver.measure(page, driver.drawn), png: decodePng(await page.shot(await page.call((q) => { const b = document.querySelector(q).getBoundingClientRect(); return { x: b.x + scrollX, y: b.y + scrollY, width: b.width, height: b.height }; }, driver.figure))) });
        }
        const [a, b] = shots;
        const moved = driver.drawn.filter((d, k) => !a.got[k].missing && !b.got[k].missing && gapOf(d, a.want[k], b.want[k]) > 3 * d.tolerance);
        if (!moved.length) weak.push(`${i.name}: no declared part of the drawing depends on it`);
        const still = moved.filter((d) => { const k = driver.drawn.indexOf(d); return gapOf(d, a.got[k].value, b.got[k].value) <= d.tolerance; });
        if (still.length) weak.push(`${i.name}: ${still[0].name} should change and does not`);
        if (Object.keys(a.r.readouts).every((k) => a.r.readouts[k] === b.r.readouts[k])) weak.push(`${i.name}: no readout changes`);
        const px = a.png.width === b.png.width && a.png.height === b.png.height ? diffImages(a.png, b.png).count / (a.png.width * a.png.height) : 1;
        if (px < 0.002) weak.push(`${i.name}: only ${(px * 100).toFixed(2)}% of the picture changes`);
      }
      return { pass: !weak.length, detail: weak.length ? weak.join('; ') : `${lesson.inputs.length} inputs swept end to end` };
    });

    // ---- one source of state ----
    await run('state', 'one state store: change the model, and readouts, words and picture all follow', async () => {
      if (!driver.hasHook) return { status: 'UNKNOWN', detail: 'the page gives no way to swap its model' };
      const t = tl ? tl.stages.at(-1).start + 1.7 : 2.7;
      await driver.clear(page);
      await driver.setTime(page, t);
      const r0 = await driver.read(page);
      const bad = [];
      let n = 0;
      // Every state path that a readout, a label, the words or a drawn part uses, bent one at a time.
      const paths = new Set();
      const whole = driver.sample(r0.inputs, r0.sim);
      const inState = (p) => { try { compile(p)(whole); return true; } catch { return false; } };
      const collect = (e) => { for (const m of String(e).matchAll(/(?<![\w.])[A-Za-z_]\w*(?:\.\w+)*(?![\w.(])/g)) if (m[0] !== 'pi' && inState(m[0])) paths.add(m[0]); };
      driver.readouts.forEach((q) => collect(q.value));
      r0.inFigure.forEach((f) => collect(f.path));
      if (driver.words) templateParts(driver.words.template).forEach((p) => collect(p.path));
      driver.drawn.forEach((d) => exprOf(d).forEach(collect));
      for (const path of paths) {
        const st = driver.sample(r0.inputs, r0.sim);
        const value = compile(path)({ ...st, in: r0.inputs });
        if (typeof value === 'string') continue;
        const edit = { path, mul: 1.021, add: 0.73 };
        const bend = (v) => { if (typeof v === 'number') return v * edit.mul + edit.add; if (v && typeof v === 'object') for (const k of Object.keys(v)) v[k] = bend(v[k]); return v; };
        const keys = path.split('.');
        let o = st;
        for (const k of keys.slice(0, -1)) o = o[k];
        o[keys.at(-1)] = bend(o[keys.at(-1)]);
        const scope = scopeOf(st, r0.inputs, r0.sim);
        await driver.patch(page, [edit]);
        const r = await driver.read(page);
        const uses = (e) => new RegExp(String.raw`(?<![\w.])${path.replaceAll('.', '[.]')}(?![\w(])`).test(String(e));
        for (const q of driver.readouts.filter((x) => uses(x.value))) { n++; if (!showsValue(r.readouts[q.value], compile(q.value)(scope), q.digits)) bad.push(`readout ${q.value} did not follow the model`); }
        for (const f of r.inFigure.filter((x) => uses(x.path))) { n++; if (!showsValue(f.text, compile(f.path)(scope), f.digits)) bad.push(`figure label ${f.path} did not follow the model`); }
        if (driver.words && uses(driver.words.template)) { n++; const e = wordsError(r.words, driver.words.template, scope); if (e) bad.push(`words: ${e}`); }
        const list = driver.drawn.filter((d) => exprOf(d).some(uses));
        if (list.length) {
          const got = await driver.measure(page, list);
          list.forEach((d, k) => { n++; const g = got[k].missing ? Infinity : gapOf(d, got[k].value, expected(d, scope)); if (!(g <= d.tolerance * 1.5)) bad.push(`${d.name} did not follow the model's ${path}`); });
        }
      }
      await driver.patch(page, null);
      return { pass: !bad.length && n > 5, detail: bad.length ? [...new Set(bad)].slice(0, 4).join('; ') : `${paths.size} state values bent one at a time, ${n} followers checked` };
    });

    // ---- seeking ----
    await run('seek', 'seek order does not matter', async () => {
      await driver.open(page, url);
      const times = tl ? [0, 1.1, ...tl.stages.flatMap((s) => [s.start, s.start + 1.37, s.end - LEAD - 0.1]), tl.duration - 0.01].filter((t) => t >= 0 && t <= span) : [0, 0.4, 1.3, 2.7, 5.1, 9.9, 14.2];
      const first = new Map(), shots = new Map();
      const pixelTimes = new Set([times[2], times[5], times[times.length - 3]]);
      for (const t of times) { await driver.setTime(page, t); first.set(t, await driver.snapshot(page)); if (pixelTimes.has(t)) shots.set(t, decodePng(await page.shot())); }
      const bad = [];
      let repaint = 0;
      for (const t of [...shuffle(times, random), ...shuffle(times, random)]) { await driver.setTime(page, t); if ((await driver.snapshot(page)) !== first.get(t)) bad.push(t); else if (shots.has(t)) { const n = diffImages(decodePng(await page.shot()), shots.get(t), 3).count; repaint = Math.max(repaint, n); if (n > REPAINT_NOISE) bad.push(t); } }
      await driver.open(page, url);
      for (const t of shuffle(times, random).slice(0, 6)) { await driver.setTime(page, t); if ((await driver.snapshot(page)) !== first.get(t)) bad.push(t); }
      return { pass: !bad.length, detail: bad.length ? `differs on a second visit to ${[...new Set(bad)].slice(0, 5).join(', ')} s` : `${times.length} times, twice shuffled and on a fresh page; ${pixelTimes.size} compared as pixels (at most ${repaint} antialiasing pixels differ)` };
    });

    await run('seek', 'stopping live play shows the same as seeking there', async () => {
      await driver.clear(page);
      const from = tl ? 1.2 : 0.5;
      await driver.setTime(page, from);
      await page.call((q) => { document.querySelector(q).click(); return true; }, driver.buttons.play);
      await playedTo(page, driver, from + 0.6);
      await page.call((q) => { document.querySelector(q).click(); return true; }, driver.buttons.play);
      const r = await driver.read(page);
      const live = await driver.snapshot(page);
      if (!(r.T > from + 0.2)) return { pass: false, detail: `play moved the clock from ${from} to ${r.T}` };
      await driver.setTime(page, Math.max(0, span - 1));
      await driver.setTime(page, r.T);
      const back = await driver.snapshot(page);
      return { pass: live === back, detail: live === back ? `paused at ${r.T.toFixed(3)} s of live play` : `the live picture at ${r.T.toFixed(3)} s differs from a seek to it` };
    });

    await run('seek', 'bad times are refused', async () => {
      await driver.setTime(page, 1);
      const before = await driver.snapshot(page);
      const ok = await page.call((expr) => ['NaN', 'Infinity', '-1', '"2"'].filter((v) => { try { (0, eval)(`${expr}(${v})`); return true; } catch { return false; } }), driver.seekExpr || 'window.__scene.seek');
      return { pass: !ok.length && (await driver.snapshot(page)) === before, detail: ok.length ? `accepted ${ok.join(', ')}` : 'NaN, Infinity, negative and text all throw and change nothing' };
    });

    await run('seek', 'follows the time contract', async () => {
      const r = await page.call(() => { const s = window.__scene; return s ? { m: ['setTime', 'seek', 'setBeat', 'digest'].filter((k) => typeof s[k] !== 'function'), beats: Array.isArray(s.beats) && s.beats.length, duration: s.duration } : null; });
      if (!r) return { pass: false, detail: 'no window.__scene, so kit/framecap and other drivers cannot seek this page' };
      return { pass: !r.m.length && r.beats > 1 && r.duration > 0, detail: r.m.length ? `missing ${r.m.join(', ')}` : `${r.beats} beats, ${r.duration} s` };
    });

    // ---- transport ----
    await run('transport', 'play moves, pause holds, restart returns to the start', async () => {
      const b = driver.buttons;
      if (!b.play || !b.restart) return { pass: false, detail: 'no play or restart control' };
      const click = (q) => page.call((s) => { document.querySelector(s).click(); return true; }, q);
      await driver.clear(page);
      await driver.setTime(page, 0.6);
      const first = defaultsOf(lesson), moved = { ...first, [driver.controls[0].name]: driver.controls[0].max };
      await driver.setInputs(page, moved);
      const a = await driver.read(page);
      await click(b.play);
      const p = await playedTo(page, driver, a.T + 0.2);
      await click(b.play);
      const q = await driver.read(page); await sleep(300);
      const h = await driver.read(page);
      await click(b.restart);
      const z = await driver.read(page);
      const notes = [];
      if (!(p.T > a.T + 0.1)) notes.push('play does not move the clock');
      if (h.T !== q.T) notes.push('pause does not hold');
      if (z.T !== 0) notes.push(`restart leaves the clock at ${z.T}`);
      for (const c of driver.controls) if (z.shown[c.name] !== first[c.name]) notes.push(`restart leaves ${c.name} at ${z.shown[c.name]}`);
      // A change that was kept for later would come back when the story passes the moment it was made.
      await driver.setTime(page, 1.9);
      const y = await driver.read(page);
      for (const c of driver.controls) if (!notes.length && y.shown[c.name] !== first[c.name]) notes.push(`after restart ${c.name} turns back to ${y.shown[c.name]} later on`);
      return { pass: !notes.length, detail: notes.join('; ') || 'clicked on the page' };
    });

    // ---- prediction ----
    for (const s of tl ? tl.stages.filter((x) => x.predict) : []) {
      await run('predict', `question in "${s.title}" comes before its answer`, async () => {
        await driver.open(page, url);
        const notes = [];
        const gateText = async () => page.call(() => ({ form: !document.querySelector('.lk-predict').hidden, options: document.querySelectorAll('.lk-option input').length, locked: document.querySelector('.lk-inputs').disabled, verdict: document.querySelector('.lk-verdict').textContent, right: document.querySelectorAll('.lk-option.is-right').length }));
        for (const t of [s.enter + 0.02, s.start, s.gate]) {
          await driver.setTime(page, t);
          const r = await driver.read(page), f = await gateText();
          const hidden = (p) => s.predict.hide.some((h) => p === h || p.startsWith(`${h}.`));
          for (const q of driver.readouts) if (hidden(q.value) && r.readouts[q.value] !== '?') notes.push(`${q.label} is readable before the answer`);
          for (const l of r.inFigure) if (hidden(l.path) && l.text !== '?') notes.push(`figure label ${l.path} gives it away`);
          const asked = templateParts(lesson.words).filter((p) => s.predict.hide.some((h) => p.path.includes(h))).length;
          if ((r.words.match(/\?/g) || []).length !== asked) notes.push('the description gives it away');
          const parts = driver.drawn.filter((d) => exprOf(d).some((e) => s.predict.hide.some((h) => new RegExp(`(^|[^\\w.])${h.replace('.', '\\.')}($|[^\\w])`).test(e))));
          (await driver.measure(page, parts)).forEach((m, k) => { if (!m.missing && m.visible) notes.push(`the drawing shows ${parts[k].name} before the answer`); });
          if (!f.form) notes.push('the question is not shown');
          if (f.right || f.verdict) notes.push('the right option is marked early');
          if (!f.locked) notes.push('inputs are open before the answer');
        }
        // The clock, the slider, the stage list and Next must all stop at the question.
        await driver.setTime(page, s.gate - 0.4);
        await page.call((q) => { document.querySelector(q).click(); return true; }, driver.buttons.play);
        let r = await playedTo(page, driver, Infinity, (x) => !x.playing || x.T > s.gate + 0.2);
        if (Math.abs(r.T - s.gate) > 1e-6 || r.playing) notes.push(`play runs past the question to ${r.T.toFixed(2)} s`);
        await page.call((q) => { const e = document.querySelector(q); e.value = e.max; e.dispatchEvent(new Event('input', { bubbles: true })); return true; }, driver.scrub);
        r = await driver.read(page); if (r.T > s.gate + 1e-6) notes.push('the time slider skips the question');
        await page.call(() => { [...document.querySelectorAll('[data-stage]')].at(-1).click(); return true; });
        r = await driver.read(page); if (r.T > s.gate + 1e-6) notes.push('the stage list skips the question');
        await page.call((q) => { document.querySelector(q).click(); return true; }, driver.buttons.next);
        r = await driver.read(page); if (r.T > s.gate + 1e-6) notes.push('Next skips the question');
        if (notes.length) return { pass: false, detail: [...new Set(notes)].slice(0, 4).join('; ') };
        // Answer: right, wrong and Show me. Each must reveal what the model says now.
        const m = tl.at(s.gate + 1, []);
        const truth = compile(s.predict.answer)(sampleAt(m.inputs, steppedSim(lesson, s.gate + 1)));
        const right = s.predict.options.findIndex((o) => (typeof o.value === 'number' ? Math.abs(o.value - truth) < (s.predict.tolerance ?? 1e-6) : o.value === truth));
        const wrong = s.predict.options.findIndex((o, k) => k !== right);
        for (const choice of [right, wrong, null]) {
          await driver.open(page, url);
          await driver.setTime(page, s.gate);
          await page.call((k) => {
            if (k === null) { [...document.querySelectorAll('.lk-predict button')].find((x) => x.type === 'button').click(); return true; }
            document.querySelectorAll('.lk-option input')[k].click();
            document.querySelector('.lk-predict button[type=submit]').click();
            return true;
          }, choice);
          await sleep(250);
          const after = await driver.read(page), f = await gateText();
          const marked = await page.call(() => [...document.querySelectorAll('.lk-option')].map((l) => l.classList.contains('is-right')));
          if (!after.revealed) notes.push('answering does not reveal');
          if (marked.findIndex(Boolean) !== right || marked.filter(Boolean).length !== 1) notes.push('the marked option is not the one the model gives');
          const scope = sampleAt(after.inputs, after.sim);
          for (const q of driver.readouts) if (!showsValue(after.readouts[q.value], compile(q.value)(scope), q.digits)) notes.push(`${q.label} does not show the model after the reveal`);
          const tail = f.verdict, e = wordsError(choice === wrong ? tail.slice(tail.indexOf('. ') + 2) : tail.replace(/^You had it\. /, ''), s.predict.reveal, scope);
          if (e) notes.push(`reveal text: ${e}`);
          if (choice === right && !/You had it/.test(tail)) notes.push('a right answer is not recognized');
          if (choice === wrong && !/You said/.test(tail)) notes.push('a wrong answer is not answered');
          if (!after.events.some((x) => x.predict === s.id && x.choice === choice)) notes.push('the answer is not recorded as data');
        }
        return { pass: !notes.length, detail: notes.length ? [...new Set(notes)].slice(0, 4).join('; ') : `hidden at 3 times, stops play, slider, stage list and Next; right, wrong and Show me all reveal ${typeof truth === 'number' ? Number(truth.toFixed(6)) : `"${truth}"`}` };
      });
    }
    if (tl && !tl.stages.some((s) => s.predict)) report.add('predict', 'a prediction comes before the reveal', 'FAIL', 'no stage asks');
    if (!tl && want('predict')) report.add('predict', 'a prediction comes before the reveal', 'FAIL', 'the page never asks the learner to predict');

    // ---- invalid inputs ----
    await run('inputs', 'invalid entries are rejected or visibly clamped', async () => {
      const fields = driver.controls.filter((c) => c.exact);
      if (!fields.length) return { status: 'N/A', detail: 'range sliders only: nothing invalid can be typed' };
      await driver.open(page, url);
      const t = tl ? tl.stages.at(-1).start + 1 : 1;
      await driver.clear(page);
      await driver.setTime(page, t);
      const notes = [];
      for (const c of fields) {
        const half = c.unit === 'count' ? String(c.default) + '.4' : null;
        const cases = [[String(c.max + 1000), c.max, true], [String(c.min - 1000), c.min, true], ['e', null, true], ['', null, true], ...(half ? [[half, c.default, true]] : []), [String(c.max), c.max, false]];
        for (const [text, want_, warn] of cases) {
          const before = (await driver.read(page)).inputs[c.name];
          await page.call((q) => { const e = document.querySelector(q); e.focus(); e.select(); return true; }, c.exact);
          await page.press('Delete', 'Delete', 46);
          await page.typeText(text);
          await page.key('Tab');
          const r = await driver.read(page);
          const seen = await page.call((e, n) => ({ v: document.querySelector(e).value, invalid: document.querySelector(e).getAttribute('aria-invalid'), note: document.querySelector(n).textContent }), c.exact, c.note);
          const should = want_ === null ? before : want_;
          if (r.inputs[c.name] !== should) notes.push(`${c.name}: typed "${text}", model got ${r.inputs[c.name]}, expected ${should}`);
          if (Number(seen.v) !== should) notes.push(`${c.name}: field still says "${seen.v}" after "${text}"`);
          if (warn && (seen.invalid !== 'true' || !parseNumbers(seen.note).includes(should))) notes.push(`${c.name}: "${text}" was changed without saying so`);
          if (!warn && seen.invalid) notes.push(`${c.name}: a good value is still marked invalid`);
        }
      }
      const api = await page.call((inputs) => {
        const out = [];
        for (const i of inputs) for (const v of [i.max + i.step, i.min - i.step, NaN, '3']) { const before = JSON.stringify(window.__scene.state().inputs); try { window.__scene.setInputs({ [i.name]: v }); out.push(`${i.name}=${v}`); } catch (e) { if (!(e instanceof RangeError)) out.push(`${i.name}=${v}: ${e.name}`); } if (JSON.stringify(window.__scene.state().inputs) !== before) out.push(`${i.name} changed`); }
        try { window.__scene.setInputs({ nonsense: 1 }); out.push('nonsense'); } catch { /* good */ }
        return out;
      }, lesson.inputs);
      if (api.length) notes.push(`setInputs accepted ${api.join(', ')}`);
      return { pass: !notes.length, detail: notes.length ? notes.slice(0, 3).join('; ') : `${fields.length} fields typed into with too big, too small, not a number, empty${fields.some((c) => c.unit === 'count') ? ', fraction' : ''} and good values` };
    });

    // ---- keyboard ----
    const focused = () => page.call(() => { const e = document.activeElement; if (!e || e === document.body) return null; const b = (e.type === 'radio' && e.closest('label') || e).getBoundingClientRect(); return { id: (window.__ids ??= new WeakMap()).get(e) ?? (window.__ids.set(e, (window.__n = (window.__n || 0) + 1)), window.__n), tag: e.tagName, act: e.dataset.act || e.dataset.stage || e.dataset.input || e.dataset.exact || e.id || e.type, text: (e.textContent || '').trim().slice(0, 24), submit: e.type === 'submit', radio: e.type === 'radio', fv: e.matches(':focus-visible'), x: b.x + scrollX, y: b.y + scrollY, w: b.width, h: b.height }; });
    const tabTo = async (test, max = 60) => { for (let i = 0; i < max; i++) { await page.key('Tab'); const f = await focused(); if (f && test(f)) return f; } return null; };

    await run('keyboard', 'every stage is reachable with the keyboard alone', async () => {
      if (!driver.stages) return { pass: false, detail: 'the page has no stages' };
      await driver.open(page, url);
      const seen = new Set([(await driver.read(page)).stage]);
      const trail = [];
      for (let guard = 0; guard < driver.stages.length * 3 && seen.size < driver.stages.length; guard++) {
        const f = await tabTo((x) => x.act === 'next');
        if (!f) return { pass: false, detail: `Tab never reaches Next after ${[...seen].join(', ')}` };
        await page.key('Enter');
        let r = await driver.read(page);
        seen.add(r.stage);
        const st = tl.stages.find((s) => s.id === r.stage);
        if (st.predict && !r.revealed && Math.abs(r.T - st.gate) < 1e-6) {
          if (!(await tabTo((x) => x.radio))) return { pass: false, detail: 'Tab never reaches the answer options' };
          await page.key(' ');
          if (!(await tabTo((x) => x.submit, 8))) return { pass: false, detail: 'Tab never reaches the answer button' };
          await page.key('Enter');
          await sleep(60);
          if (!(await tabTo((x) => x.act === 'play'))) return { pass: false, detail: 'Tab never reaches Play' };
          await page.key(' ');                                    // the reveal starts playing; stop it
          r = await driver.read(page);
          if (!r.revealed) return { pass: false, detail: 'answering with the keyboard does not reveal' };
          trail.push('answered');
        }
      }
      const missing = driver.stages.filter((s) => !seen.has(s));
      if (missing.length) return { pass: false, detail: `not reached: ${missing.join(', ')}` };
      // The stage list and the sliders answer keys too.
      const first = await tabTo((x) => x.act === driver.stages[0]);
      if (first) await page.key('Enter');
      const back = await driver.read(page);
      if (!first || back.T !== 0) return { pass: false, detail: 'the stage list does not answer the keyboard' };
      await tabTo((x) => x.act === driver.controls[0].name);
      const a = await driver.read(page);
      await page.key('ArrowRight');
      const b = await driver.read(page);
      if (!(b.inputs[driver.controls[0].name] > a.inputs[driver.controls[0].name])) return { pass: false, detail: 'an arrow key does not move an input slider' };
      return { pass: true, detail: `${seen.size} stages with Tab, Enter and Space only, ${trail.length} question answered; stage list and slider keys work` };
    });

    await run('keyboard', 'every control can be focused, and the focus can be seen', async () => {
      await driver.open(page, url);
      if (tl) { const st = tl.stages.find((s) => s.predict); if (st) await driver.setTime(page, st.start + 0.5); }
      const all = await page.call(() => [...document.querySelectorAll('button, input, select, textarea, a[href], [tabindex]')].filter((e) => !e.disabled && !e.closest('fieldset:disabled') && e.tabIndex >= 0 && e.getClientRects().length).map((e) => e.type === 'radio' ? `radio:${e.name}` : (window.__ids ??= new WeakMap()).get(e) ?? (window.__ids.set(e, (window.__n = (window.__n || 0) + 1)), window.__n)));
      await page.run('document.activeElement && document.activeElement.blur(), scrollTo(0, 0), true');
      const stops = [];
      for (let i = 0; i < 70; i++) {
        await page.key('Tab');
        const f = await focused();
        if (!f) break;
        if (stops.some((s) => s.id === f.id)) break;
        const clip = { x: Math.max(0, f.x - 10), y: Math.max(0, f.y - 10), width: f.w + 20, height: f.h + 20 };
        stops.push({ ...f, clip, png: decodePng(await page.shot(clip)) });
      }
      await page.run('document.activeElement && document.activeElement.blur(), true');
      const faint = [];
      for (const s of stops) {
        const d = diffImages(s.png, decodePng(await page.shot(s.clip)));
        // A 2 px ring around the control is the least that counts as visible.
        if (!s.fv || d.count < Math.min(160, (s.w + s.h) * 2)) faint.push(`${s.act || s.text} (${d.count} px change)`);
      }
      const reached = new Set(stops.map((s) => s.id)), radios = all.filter((x) => String(x).startsWith('radio')).length > 0;
      const missed = all.filter((x) => typeof x === 'number' && !reached.has(x)).length + (radios && !stops.some((s) => s.radio) ? 1 : 0);
      return { pass: !faint.length && !missed && stops.length > 3, detail: missed ? `${missed} controls never get focus` : faint.length ? `focus hard to see on: ${faint.slice(0, 4).join(', ')}` : `${stops.length} stops, each compared as pixels with and without focus` };
    });

    // ---- names ----
    await run('names', 'every control and the figure have a name a screen reader can say', async () => {
      await driver.open(page, url);
      const notes = [];
      let count = 0;
      for (const t of tl ? [0, ...tl.stages.filter((s) => s.predict).map((s) => s.start + 0.5)] : [0]) {
        await driver.setTime(page, t);
        const { nodes } = await page.cdp.send('Accessibility.getFullAXTree');
        const prop = (n, k) => n.properties?.find((p) => p.name === k)?.value?.value;
        const live = nodes.filter((n) => !n.ignored);
        const seen = new Map();
        for (const n of live) {
          const role = n.role?.value, name = (n.name?.value || '').trim();
          if (['button', 'slider', 'spinbutton', 'radio', 'textbox', 'checkbox', 'combobox', 'link'].includes(role)) {
            count++;
            if (!/[A-Za-z]{2}/.test(name)) notes.push(`a ${role} is named "${name}"`);
            const key = `${role}:${name}`;
            if (name && seen.has(key)) notes.push(`two ${role}s are both named "${name}"`);
            seen.set(key, true);
          }
          if (['image', 'img', 'graphics-document'].includes(role) && !prop(n, 'hidden')) { if (name.length < 8) notes.push('the figure has no name'); if (!(n.description?.value || '').trim() && driver.kind === 'lessonkit') notes.push('the figure has no description'); }
        }
        if (!live.some((n) => ['image', 'img'].includes(n.role?.value))) notes.push('the figure is not exposed as an image');
      }
      return { pass: !notes.length && count > 0, detail: notes.length ? [...new Set(notes)].slice(0, 4).join('; ') : `${count} controls in the accessibility tree` };
    });

    await run('names', 'the figure description changes with the state', async () => {
      const described = () => page.call((q) => { const s = document.querySelector(q); const ids = `${s.getAttribute('aria-describedby') || ''}`.split(/\s+/).filter(Boolean); return ids.map((i) => document.getElementById(i)?.textContent || '').join(' ') || s.querySelector('desc')?.textContent || s.getAttribute('aria-label') || ''; }, driver.figure);
      await driver.open(page, url);
      await driver.clear(page);
      const t = tl ? tl.stages.at(-1).start + 1 : 1;
      await driver.setTime(page, t);
      const a = await described();
      await driver.setInputs(page, { ...defaultsOf(lesson), [driver.controls[0].name]: driver.controls[0].max });
      const b = await described();
      await driver.setTime(page, t + 0.8);
      const c = await described();
      return { pass: a.length > 40 && a !== b && b !== c, detail: a === b ? 'it stays the same when an input changes' : b === c ? 'it stays the same when time passes' : 'follows inputs and time' };
    });

    await run('names', 'live regions stay quiet while the story plays', async () => {
      await driver.open(page, url);
      const worst = [];
      for (const s of tl ? tl.stages.slice(0, 3) : [{ start: 0 }]) {
        await driver.setTime(page, s.start + 0.1);
        worst.push(await page.call((q) => new Promise((done) => {
          let n = 0;
          const seen = new MutationObserver((list) => { n += list.length; });
          for (const e of document.querySelectorAll('[aria-live]:not([aria-live=off]), [role=status], [role=alert], [role=log]')) seen.observe(e, { subtree: true, childList: true, characterData: true });
          document.querySelector(q).click();
          setTimeout(() => { document.querySelector(q).click(); seen.disconnect(); done(n); }, 1600);
        }), driver.buttons.play));
      }
      const most = Math.max(...worst);
      return { pass: most === 0, detail: most ? `${most} announcements in 1.6 s of play inside one stage` : `nothing announced in 1.6 s of play in ${worst.length} stages` };
    });

    // ---- reduced motion ----
    await run('motion', 'reduced motion is honored', async () => {
      // Different pictures in `ms`; waits longer, up to 12 s, for at least `least` of them when the machine is busy.
      const count = async (ms, least = 0) => page.call((dur, want_, snap) => new Promise((done) => {
        const fig = document.querySelector(snap), seen = new Set(), t0 = performance.now();
        const f = () => { seen.add(fig.innerHTML); const t = performance.now() - t0; if (t < dur || (seen.size < want_ && t < 12000)) requestAnimationFrame(f); else done({ n: seen.size, s: t / 1000 }); };
        f();
      }), ms, least, driver.figure);
      const start = tl ? Math.max(0, tl.stages[0].start) + 0.2 : 0.2;
      const visit = async (value) => {
        await page.media({ 'prefers-reduced-motion': value });
        await driver.open(page, url);
        const idle = await count(700);
        await driver.setTime(page, start);
        await page.call((q) => { document.querySelector(q).click(); return true; }, driver.buttons.play);
        const play = await count(2600, value === 'reduce' ? 2 : 12);
        const anim = await page.call(() => document.getAnimations().filter((a) => a.playState === 'running').length);
        return { idle, play, anim };
      };
      const full = await visit('no-preference');
      const less = await visit('reduce');
      await page.media({ 'prefers-reduced-motion': 'no-preference' });
      const notes = [];
      if (full.play.n < 12) notes.push(`normal play shows only ${full.play.n} pictures`);
      if (less.idle.n > 1) notes.push('moves on its own');
      if (less.play.n > 2 + less.play.s / 2) notes.push(`play still animates (${less.play.n} different pictures in ${less.play.s.toFixed(1)} s)`);
      if (less.play.n < 2) notes.push('play shows nothing at all');
      if (less.anim) notes.push(`${less.anim} CSS animations run`);
      return { pass: !notes.length, detail: notes.join('; ') || `${full.play.n} pictures in ${full.play.s.toFixed(1)} s of play normally, ${less.play.n} stills in ${less.play.s.toFixed(1)} s with reduced motion` };
    });

    // ---- layout ----
    for (const [w, h] of [[390, 844], [1280, 860]]) {
      await run('layout', `readable at ${w} px: nothing overflows, overlaps or shrinks`, async () => {
        await page.size(w, h);
        await driver.open(page, url);
        const notes = [];
        let texts = 0;
        const visits = tl
          ? [...tl.stages.flatMap((s) => [{ t: s.start }, { t: s.gate ? s.gate + 0.9 : s.start + 1.3 }]), ...corners(lesson).map((inputs) => ({ t: tl.stages.at(-1).start + 1.9, inputs }))]
          : [{ t: 0 }, { t: 1.3 }, ...corners(lesson).map((inputs) => ({ t: 1.9, inputs }))];
        for (const v of visits) {
          await driver.clear(page);
          await driver.setTime(page, v.t);
          if (v.inputs) await driver.setInputs(page, Object.fromEntries(Object.entries(v.inputs).filter(([k]) => driver.controls.some((c) => c.name === k))));
          const r = await page.call(LAYOUT, driver.figure);
          texts += r.texts;
          const where = `${v.inputs ? 'inputs ' + JSON.stringify(v.inputs) : ''} t=${v.t.toFixed(1)}`;
          for (const n of r.notes) notes.push(`${n} (${where})`);
        }
        return { pass: !notes.length && texts > 50, detail: notes.length ? `${notes.length} problems: ${[...new Set(notes.map((n) => n))].slice(0, 3).join('; ')}` : `${texts} text boxes in ${visits.length} states` };
      });
    }
    await run('layout', 'text contrast, measured in pixels, is at least 4.5 to 1', async () => {
      const notes = [];
      let n = 0, worst = 99;
      for (const [w, h] of [[390, 844], [1280, 860]]) {
        await page.size(w, h, 2);
        await driver.open(page, url);
        for (const t of tl ? [tl.stages[1].start + 1, ...tl.stages.filter((s) => s.predict).flatMap((s) => [s.start + 0.2, s.gate + 1.5])] : [1]) {
          await driver.setTime(page, t);
          const boxes = await page.call(TEXTBOXES, driver.figure);
          const img = decodePng(await page.full());
          for (const b of boxes) {
            const c = contrast(img, b, 2);
            if (c === null) continue;
            n++;
            worst = Math.min(worst, c / b.need);
            if (c < b.need) notes.push(`"${b.text}" ${c.toFixed(1)}:1 at ${w} px`);
          }
        }
      }
      await page.size(1280, 900);
      return { pass: !notes.length && n > 20, detail: notes.length ? [...new Set(notes)].slice(0, 4).join('; ') : `${n} pieces of text, the closest is ${worst.toFixed(2)} times what it needs` };
    });

    // ---- the lesson's own checks on the drawn page ----
    if (want('geometry') && driver.kind === 'lessonkit') for (const c of checks.drawn || []) {
      await report.run('geometry', c.name, async () => {
        await page.size(1280, 900);
        await driver.open(page, url);
        return c.run({
          at: async (t, inputs) => { await driver.clear(page); await driver.setTime(page, t); await driver.setInputs(page, { ...defaultsOf(lesson), ...inputs }); },
          measure: (list) => driver.measure(page, list),
          vertices: async (selectors) => (await driver.measure(page, selectors.map((selector) => ({ selector, measure: 'vertices' })))).map((m) => m.value),
          origins: async (selectors) => (await driver.measure(page, selectors.map((selector) => ({ selector, measure: 'origin' })))).map((m) => m.value),
          read: () => driver.read(page),
        });
      });
    }
    await run('page', 'still no script errors after all of it', async () => { const e = await page.errors(); return { pass: !e.length, detail: e.join('; ') || 'clean' }; });
  } finally { await server.close(); }
}

// ---- in the page ----
const LAYOUT = function layout(figure) {
  const notes = [], boxes = [];
  const root = document.documentElement;
  if (root.scrollWidth > innerWidth + 0.5) {
    const wide = [...document.querySelectorAll('body *')].filter((e) => e.getBoundingClientRect().right > innerWidth + 1 && !e.closest('svg')).at(-1);
    notes.push(`page is ${root.scrollWidth} px wide in a ${innerWidth} px window${wide ? ` (${wide.className || wide.tagName})` : ''}`);
  }
  const fig = document.querySelector(figure).getBoundingClientRect();
  const visible = (e) => { for (let n = e; n && n.nodeType === 1; n = n.parentElement) { const c = getComputedStyle(n); if (c.display === 'none' || c.visibility === 'hidden' || Number(c.opacity) < 0.05 || (c.clipPath !== 'none' && n.clientWidth <= 1)) return false; } return true; };
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const node = walker.currentNode, e = node.parentElement;
    if (!node.textContent.trim() || ['SCRIPT', 'STYLE', 'NOSCRIPT', 'title', 'style'].includes(e.tagName) || !visible(e)) continue;
    const inSvg = e instanceof SVGElement;
    const range = document.createRange();
    range.selectNodeContents(node);
    const rects = inSvg ? [e.getBoundingClientRect()] : [...range.getClientRects()];
    let size = parseFloat(getComputedStyle(e).fontSize);
    if (inSvg) { const m = e.getScreenCTM(); size *= Math.hypot(m.a, m.b); }
    const text = node.textContent.trim().slice(0, 22);
    for (const r of rects) {
      if (r.width < 1.5) continue;
      boxes.push({ l: r.left, t: r.top + r.height * 0.14, r: r.right, b: r.bottom - r.height * 0.14, text, e, inSvg });
      if (r.left < -0.5 || r.right > innerWidth + 0.5) notes.push(`"${text}" runs off the page`);
      if (inSvg && (r.left < fig.left - 0.5 || r.right > fig.right + 0.5 || r.top < fig.top - 2 || r.bottom > fig.bottom + 2)) notes.push(`"${text}" is cut by the figure's edge`);
    }
    if (size < 11.5) notes.push(`"${text}" is ${size.toFixed(1)} px`);
    for (let n = e; n && n !== document.body && !inSvg; n = n.parentElement) { const c = getComputedStyle(n); if (c.overflowX !== 'visible' && n.scrollWidth > n.clientWidth + 1 && n.clientWidth > 2) notes.push(`"${text}" is clipped`); }
  }
  for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
    const a = boxes[i], b = boxes[j];
    if (a.e === b.e) continue;
    const w = Math.min(a.r, b.r) - Math.max(a.l, b.l), h = Math.min(a.b, b.b) - Math.max(a.t, b.t);
    if (w > 1 && h > 1) notes.push(`"${a.text}" overlaps "${b.text}"`);
  }
  for (const e of document.querySelectorAll('button, input:not([type=radio]), select')) {
    const r = e.getBoundingClientRect();
    if (!r.width || !visible(e)) continue;
    if (e.type === 'range' && getComputedStyle(e).appearance === 'auto') continue;   // sized by the browser, exempt
    if (r.height < 24 || r.width < 24) notes.push(`${e.dataset.act || e.id || e.textContent.trim().slice(0, 16)} is a ${Math.round(r.width)} x ${Math.round(r.height)} px target`);
    if (r.right > innerWidth + 0.5) notes.push(`${e.dataset.act || e.id} runs off the page`);
  }
  return { notes, texts: boxes.length };
};

const TEXTBOXES = function boxes() {
  const out = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const visible = (e) => { for (let n = e; n && n.nodeType === 1; n = n.parentElement) { const c = getComputedStyle(n); if (c.display === 'none' || c.visibility === 'hidden' || Number(c.opacity) < 0.98 || (c.clipPath !== 'none' && n.clientWidth <= 1)) return false; } return true; };
  while (walker.nextNode()) {
    const node = walker.currentNode, e = node.parentElement;
    if (!node.textContent.trim() || ['SCRIPT', 'STYLE', 'NOSCRIPT', 'title', 'style'].includes(e.tagName) || !visible(e)) continue;
    if (e.closest(':disabled') && !e.closest('legend, label')) continue;         // inactive controls are exempt
    const range = document.createRange();
    range.selectNodeContents(node);
    const r = (e instanceof SVGElement ? [e.getBoundingClientRect()] : [...range.getClientRects()])[0];
    if (!r || r.width < 4) continue;
    const c = getComputedStyle(e), size = parseFloat(c.fontSize), large = size >= 24 || (size >= 18.66 && Number(c.fontWeight) >= 700);
    out.push({ text: node.textContent.trim().slice(0, 22), x: r.left + scrollX, y: r.top + scrollY, w: r.width, h: r.height, need: large ? 3 : 4.5 });
  }
  return out;
};

const lum = (r, g, b) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
/** Contrast of the ink against the most common color inside a text box. */
function contrast(img, b, scale) {
  const x0 = Math.max(0, Math.floor(b.x * scale)), x1 = Math.min(img.width, Math.ceil((b.x + b.w) * scale)), y0 = Math.max(0, Math.floor(b.y * scale)), y1 = Math.min(img.height, Math.ceil((b.y + b.h) * scale));
  if (x1 - x0 < 4 || y1 - y0 < 4) return null;
  const bins = new Map();
  for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) { const i = (y * img.width + x) * 3, k = ((img.data[i] >> 3) << 10) | ((img.data[i + 1] >> 3) << 5) | (img.data[i + 2] >> 3); const e = bins.get(k); if (e) e.n++; else bins.set(k, { n: 1, l: lum(img.data[i], img.data[i + 1], img.data[i + 2]) }); }
  const all = [...bins.values()], bg = all.reduce((m, e) => (e.n > m.n ? e : m));
  // The ink is the strongest color that covers at least a few pixels.
  let best = 1;
  for (const e of all) if (e.n >= 3) best = Math.max(best, (Math.max(e.l, bg.l) + 0.05) / (Math.min(e.l, bg.l) + 0.05));
  return best;
}

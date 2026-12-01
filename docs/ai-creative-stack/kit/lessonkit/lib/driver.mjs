// How the checker operates a page. The default driver is for lessonkit lessons; an adapter for another page supplies
// the same members (adapters/v14-gears.mjs). A member that is null means the page does not have that feature.

/** In the page: read how drawn elements really sit, as transforms from their own frame to the frame of reference. */
export const MEASURE = function measure(list, frameSelector) {
  const frame = document.querySelector(frameSelector).getScreenCTM().inverse();
  const numbers = (d) => {
    // Absolute M, L, H, V and Z only, which is all a measured outline may use.
    const pts = [];
    let x = 0, y = 0;
    for (const [, cmd, body] of d.matchAll(/([MLHVZ])([^MLHVZ]*)/g)) {
      const v = (body.match(/-?\d*\.?\d+(?:e[-+]?\d+)?/gi) || []).map(Number);
      if (cmd === 'H') for (const a of v) pts.push([(x = a), y]);
      else if (cmd === 'V') for (const a of v) pts.push([x, (y = a)]);
      else for (let i = 0; i + 1 < v.length; i += 2) pts.push([(x = v[i]), (y = v[i + 1])]);
    }
    return pts;
  };
  const shown = (el) => {
    if (!el.getClientRects().length && !(el instanceof SVGElement)) return false;
    for (let n = el; n && n.nodeType === 1; n = n.parentElement) { const c = getComputedStyle(n); if (c.display === 'none' || c.visibility === 'hidden' || Number(c.opacity) < 0.02) return false; }
    return true;
  };
  return list.map(({ selector, measure }) => {
    const els = [...document.querySelectorAll(selector)];
    if (!els.length) return { missing: true };
    const el = els[0];
    const m = frame.multiply(el.getScreenCTM());
    const map = (a, [x, y]) => [a.a * x + a.c * y + a.e, a.b * x + a.d * y + a.f];
    const center = (e) => { const b = e.getBBox(); return map(frame.multiply(e.getScreenCTM()), [b.x + b.width / 2, b.y + b.height / 2]); };
    const out = { visible: shown(el), count: els.length };
    if (measure === 'rotation') out.value = (Math.atan2(m.b, m.a) * 180) / Math.PI;
    else if (measure === 'scale') out.value = Math.hypot(m.a, m.b);
    else if (measure === 'origin') out.value = [m.e, m.f];
    else if (measure === 'center') out.value = center(el);
    else if (measure === 'centers') out.value = els.filter((e) => e.getBBox().width > 0).map(center);
    else if (measure === 'vertices' || measure === 'area') {
      const pts = numbers(el.getAttribute('d') || '').map((p) => map(m, p));
      if (measure === 'vertices') out.value = pts;
      else { let a = 0; for (let i = 0; i < pts.length; i++) { const p = pts[i], q = pts[(i + 1) % pts.length]; a += p[0] * q[1] - q[0] * p[1]; } out.value = Math.abs(a / 2); }
    } else if (measure === 'length') out.value = el.getTotalLength() * Math.hypot(m.a, m.b);
    else if (measure === 'radius') { const b = el.getBBox(); out.value = (b.width / 2) * Math.hypot(m.a, m.b); }
    return out;
  });
};

/** In the page: everything that is drawn and said, as one string, for comparing two visits to the same state. */
const SNAPSHOT = function snapshot() {
  const svg = document.querySelector('svg[data-figure]');
  const text = (q) => [...document.querySelectorAll(q)].map((e) => e.textContent).join('|');
  const values = [...document.querySelectorAll('input')].map((e) => `${e.value}${e.checked ? '*' : ''}${e.disabled ? '!' : ''}`).join('|');
  const predict = document.querySelector('.lk-predict');
  return [svg.outerHTML, text('output'), text('.lk-words'), text('.lk-caption'), text('.lk-verdict'), predict ? predict.hidden : '', text('[aria-current]'), document.querySelector('[data-scrub]').getAttribute('aria-valuetext'), values].join('\n');
};

export function lessonDriver(lesson, model) {
  const open_ = !!lesson.story.stages.at(-1).open;
  return {
    kind: 'lessonkit',
    lesson,
    sample: (inputs, seconds) => model.sample(inputs, seconds),
    frame: '[data-world]',
    yUp: true,
    figure: 'svg[data-figure]',
    readouts: lesson.readouts.map((r) => ({ ...r, selector: `[data-readout="${r.value}"]` })),
    drawn: lesson.drawn,
    words: { selector: '.lk-words', template: lesson.words },
    controls: lesson.inputs.map((i) => ({ ...i, selector: `[data-input=${i.name}]`, exact: `[data-exact=${i.name}]`, note: `[id="lk-in-${i.name}-note"]` })),
    buttons: { play: '[data-act=play]', restart: '[data-act=restart]', next: '[data-act=next]', back: '[data-act=back]' },
    scrub: '[data-scrub]',
    stages: lesson.story.stages.map((s) => s.id),
    openEnded: open_,
    hasHook: true,
    open: (page, url, query = '?test', hash = '') => page.open(url + query + hash),
    clear: (page) => page.run('window.__scene.restart(), true'),
    setTime: (page, t) => page.run(`window.__scene.setTime(${t}), true`),
    /** Through the page's own controls, the way a learner's drag arrives. */
    setInputs: (page, inputs) => page.call((values) => {
      for (const [name, v] of Object.entries(values)) {
        const el = document.querySelector(`[data-input=${name}]`);
        if (el.disabled || el.closest('fieldset').disabled) throw new Error(`${name} is locked`);
        el.value = v;
        el.dispatchEvent(new Event('input', { bubbles: true }));
      }
      return true;
    }, inputs),
    read: async (page) => page.call(() => {
      const s = window.__scene.state();
      return {
        T: s.T, sim: s.sim, stage: s.stage, revealed: s.revealed, hidden: s.hidden, playing: s.playing, events: s.events, inputs: s.inputs,
        shown: Object.fromEntries([...document.querySelectorAll('[data-input]')].map((e) => [e.dataset.input, Number(e.value)])),
        readouts: Object.fromEntries([...document.querySelectorAll('[data-readout]')].map((e) => [e.dataset.readout, e.textContent])),
        inFigure: [...document.querySelectorAll('svg[data-figure] [data-value]')].map((e) => ({ path: e.dataset.value, digits: Number(e.dataset.digits || 0), text: e.textContent })),
        looseNumbers: [...document.querySelectorAll('svg[data-figure] text:not([data-value])')].map((e) => e.textContent).filter((t) => /\d/.test(t)),
        words: document.querySelector('.lk-words').textContent,
      };
    }),
    measure: (page, list) => page.call(MEASURE, list, '[data-world]'),
    snapshot: (page) => page.call(SNAPSHOT),
    digest: (page) => page.run('window.__scene.digest()'),
    /** Change values inside the model's result: [{ path, mul, add }] (arrays of points shift every entry). */
    patch: (page, list) => page.call((edits) => {
      window.__scene.setModel(edits && ((state) => {
        const bend = (v, e) => { if (typeof v === 'number') return v * e.mul + e.add; if (v && typeof v === 'object') for (const k of Object.keys(v)) v[k] = bend(v[k], e); return v; };
        for (const e of edits) {
          const keys = e.path.split('.');
          let o = state;
          for (const k of keys.slice(0, -1)) o = o[k];
          o[keys.at(-1)] = bend(o[keys.at(-1)], e);
        }
        return state;
      }));
      return true;
    }, list),
  };
}

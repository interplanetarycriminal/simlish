// tunepanel.js: a compact, accessible live parameter pane bound to a plain object.
// Zero dependencies, browser ES module. The frozen-preset contract lives in preset.mjs.
//
//   import { mount } from './tunepanel.js';
//   const params = {};
//   const pane = mount(document.body, spec, { object: params, float: true });
//   pane.on('change', () => render(params));
//   const preset = await pane.exportPreset({ name: 'hero shot' });
//   pane.dispose();
import { assertSpec, params as listParams, defaultsOf, coerce, canonical, freeze, validate, optionsOf, axesOf, boundsOf, serialise, snap, PresetError, FORMAT } from './preset.mjs';

export { FORMAT, PresetError };

const STYLE_ID = 'tunepanel-style';
let styleUsers = 0;
let paneCount = 0;
const LOG_STEPS = 1000;

const CSS = `
.tp-pane{--tp-bg:#f6f7f9;--tp-fg:#1b1e24;--tp-muted:#4f5663;--tp-border:#c3c8d1;--tp-field:#ffffff;--tp-hover:#e9ecf1;--tp-accent:#2c5cc5;--tp-focus:#1d4fb8;--tp-graph:#2c5cc5;
  color-scheme:light;box-sizing:border-box;width:var(--tp-width,320px);font:12px/1.4 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:var(--tp-fg);background:var(--tp-bg);border:1px solid var(--tp-border);border-radius:8px;padding:0 8px 8px}
.tp-pane[data-theme="dark"]{--tp-bg:#1b1d22;--tp-fg:#e8eaee;--tp-muted:#aab0bb;--tp-border:#40454f;--tp-field:#262a31;--tp-hover:#30343c;--tp-accent:#7ea6ff;--tp-focus:#9dbcff;--tp-graph:#7ea6ff;color-scheme:dark}
@media (prefers-color-scheme: dark){.tp-pane[data-theme="auto"]{--tp-bg:#1b1d22;--tp-fg:#e8eaee;--tp-muted:#aab0bb;--tp-border:#40454f;--tp-field:#262a31;--tp-hover:#30343c;--tp-accent:#7ea6ff;--tp-focus:#9dbcff;--tp-graph:#7ea6ff;color-scheme:dark}}
.tp-pane *,.tp-pane *::before,.tp-pane *::after{box-sizing:border-box}
.tp-pane.tp-float{position:fixed;top:12px;right:12px;z-index:2147483000;max-height:calc(100vh - 24px);overflow:auto;box-shadow:0 4px 16px rgba(0,0,0,.18)}
.tp-pane summary{cursor:pointer;font-weight:600;padding:8px 0;border-radius:4px;transition:color .15s ease}
.tp-pane summary:hover{color:var(--tp-accent)}
.tp-pane .tp-folder{border-top:1px solid var(--tp-border);margin-top:4px}
.tp-pane .tp-folder>summary{font-weight:500;color:var(--tp-muted)}
.tp-pane .tp-row{display:grid;grid-template-columns:88px minmax(0,1fr);align-items:center;gap:8px;min-height:28px;margin:2px 0}
.tp-pane .tp-label{color:var(--tp-muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.tp-pane .tp-ctl{display:flex;gap:4px;align-items:center;min-width:0}
.tp-pane input[type="range"]{flex:1 1 auto;min-width:0;height:24px;margin:0;accent-color:var(--tp-accent);background:transparent}
.tp-pane input[type="number"],.tp-pane input[type="text"],.tp-pane select{font:inherit;color:var(--tp-fg);background:var(--tp-field);border:1px solid var(--tp-border);border-radius:4px;height:24px;padding:0 4px;min-width:0}
.tp-pane input[type="number"]{width:60px;flex:0 0 auto;font-variant-numeric:tabular-nums}
.tp-pane .tp-vec input[type="number"]{flex:1 1 0;width:auto}
.tp-pane .tp-axis{color:var(--tp-muted);width:1ch;text-align:center}
.tp-pane select,.tp-pane input[type="text"]{flex:1 1 auto}
.tp-pane input[type="checkbox"]{width:16px;height:16px;margin:4px 0;accent-color:var(--tp-accent)}
.tp-pane input[type="color"]{width:32px;height:24px;padding:1px 2px;border:1px solid var(--tp-border);border-radius:4px;background:var(--tp-field);flex:0 0 auto}
.tp-pane .tp-unit{color:var(--tp-muted);flex:0 0 var(--tp-unit,0);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tp-pane button{font:inherit;color:var(--tp-fg);background:var(--tp-field);border:1px solid var(--tp-border);border-radius:4px;min-height:28px;padding:0 12px;cursor:pointer;transition:background-color .15s ease}
.tp-pane button:hover{background:var(--tp-hover)}
.tp-pane .tp-buttons{display:flex;flex-wrap:wrap;gap:4px;margin:4px 0}
.tp-pane .tp-buttons button{flex:1 1 auto}
.tp-pane :focus-visible{outline:2px solid var(--tp-focus);outline-offset:2px}
.tp-pane output{font-variant-numeric:tabular-nums}
.tp-pane .tp-monitor{grid-template-rows:auto auto}
.tp-pane .tp-spark{grid-column:1/-1;display:block;width:100%;height:28px;background:var(--tp-field);border:1px solid var(--tp-border);border-radius:4px}
.tp-pane .tp-spark polyline{fill:none;stroke:var(--tp-graph);stroke-width:1.5;vector-effect:non-scaling-stroke}
.tp-pane hr{border:0;border-top:1px solid var(--tp-border);margin:6px 0}
.tp-pane .tp-status{color:var(--tp-muted);min-height:1.4em}
.tp-pane .tp-hidden{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
@media (prefers-reduced-motion: reduce){.tp-pane *,.tp-pane *::before,.tp-pane *::after{transition:none!important;animation:none!important;scroll-behavior:auto!important}}
`;

function h(tag, attrs = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === undefined || v === null || v === false) continue;
    if (k === 'text') el.textContent = v;
    else if (k === 'class') el.className = v;
    else el.setAttribute(k, v === true ? '' : String(v));
  }
  for (const kid of kids) if (kid) el.append(kid);
  return el;
}
const svg = (tag, attrs = {}) => { const el = document.createElementNS('http://www.w3.org/2000/svg', tag); for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v); return el; };
const clone = (v) => JSON.parse(JSON.stringify(v));
const same = (a, b) => canonical(a) === canonical(b);

export function mount(target, spec, options = {}) {
  assertSpec(spec);
  if (!target || typeof target.append !== 'function') throw new TypeError('mount: target must be a DOM element');
  const uid = `tp${++paneCount}`;
  const ac = new AbortController();
  const listen = (el, type, fn) => el.addEventListener(type, fn, { signal: ac.signal });
  const handlers = { change: new Set(), button: new Set() };
  const views = new Map();
  const monitors = new Map();
  const defs = listParams(spec);
  const byKey = new Map(defs.map((p) => [p.key, p]));
  const object = options.object || {};
  let disposed = false;
  let timer = null;

  // Bring the bound object into the legal range before anything reads it.
  const defaults = defaultsOf(spec);
  for (const p of defs) {
    const r = p.key in object ? coerce(p, object[p.key]) : { value: defaults[p.key] };
    object[p.key] = r.error ? defaults[p.key] : r.value;
  }

  if (!document.getElementById(STYLE_ID)) document.head.append(h('style', { id: STYLE_ID, text: CSS }));
  styleUsers++;

  const emit = (type, payload) => {
    for (const fn of [...handlers[type]]) {
      try { fn(payload); } catch (e) { setTimeout(() => { throw e; }); }
    }
  };
  const live = () => { if (disposed) throw new Error('tunepanel: this pane has been disposed'); };

  function commit(key, raw, source) {
    if (disposed) return false;
    const p = byKey.get(key);
    const r = coerce(p, raw);
    if (r.error) { views.get(key)?.update(object[key]); return false; }
    const previous = object[key];
    object[key] = r.value;
    views.get(key)?.update(r.value);
    if (!same(previous, r.value)) emit('change', { key, value: clone(r.value), previous: clone(previous), source, values: clone(object) });
    return true;
  }

  const title = options.title ?? spec.title ?? 'Parameters';
  const root = h('section', { class: `tp-pane${options.float ? ' tp-float' : ''}`, 'data-theme': options.theme || 'auto', 'aria-label': title, 'data-tunepanel': uid });
  // One unit column for every number row, as wide as the longest unit, so sliders line up and nothing overflows.
  const unitChars = Math.max(0, ...defs.filter((p) => p.type === 'number' && p.unit).map((p) => String(p.unit).length));
  if (unitChars) root.style.setProperty('--tp-unit', `${unitChars + 0.5}ch`);
  const top = h('details', { open: options.expanded !== false });
  top.append(h('summary', { text: title }));
  root.append(top);

  const fmt = (p, v) => `${v}${p.unit ? ` ${p.unit}` : ''}`;
  const labelRow = (p, extraClass = '') => {
    const id = `${uid}-${p.key}`;
    const row = h('div', { class: `tp-row${extraClass}`, 'data-key': p.key });
    return { id, row, labelId: `${id}-label` };
  };

  const builders = {
    number(p) {
      const { id, row, labelId } = labelRow(p);
      const b = boundsOf(p);
      const toPos = (v) => Math.round(LOG_STEPS * Math.log(v / b.min) / Math.log(b.max / b.min));
      const fromPos = (pos) => b.min * Math.pow(b.max / b.min, pos / LOG_STEPS);
      const range = h('input', b.log
        ? { type: 'range', id, min: 0, max: LOG_STEPS, step: 1 }
        : { type: 'range', id, min: b.min, max: b.max, step: b.step > 0 ? b.step : 'any' });
      const num = h('input', { type: 'number', min: b.min, max: b.max, step: b.step > 0 ? b.step : 'any', inputmode: 'decimal', 'aria-label': `${p.label ?? p.key} value` });
      row.append(h('label', { class: 'tp-label', for: id, id: labelId, text: p.label ?? p.key }),
        h('div', { class: 'tp-ctl' }, range, num, h('span', { class: 'tp-unit', 'aria-hidden': 'true', text: p.unit ?? '' })));
      listen(range, 'input', () => {
        if (!b.log) return commit(p.key, Number(range.value), 'ui');
        // A log slider has 1000 positions; near the bottom of the range one position can be smaller than
        // the value step, so the snapped value would not move and the slider would stick under arrow keys.
        // When the position moved but the snapped value did not, move one whole step in that direction.
        const pos = Number(range.value);
        const cur = object[p.key];
        let v = snap(fromPos(pos), b);
        if (v === cur && b.step > 0 && pos !== toPos(cur)) v = snap(cur + Math.sign(pos - toPos(cur)) * b.step, b);
        return commit(p.key, v, 'ui');
      });
      listen(num, 'change', () => commit(p.key, num.value.trim() === '' ? NaN : Number(num.value), 'ui'));
      return { row, update(v) {
        range.value = String(b.log ? toPos(v) : v);
        range.setAttribute('aria-valuetext', fmt(p, v));
        num.value = String(v);
      } };
    },
    boolean(p) {
      const { id, row, labelId } = labelRow(p);
      const box = h('input', { type: 'checkbox', id });
      row.append(h('label', { class: 'tp-label', for: id, id: labelId, text: p.label ?? p.key }), h('div', { class: 'tp-ctl' }, box));
      listen(box, 'change', () => commit(p.key, box.checked, 'ui'));
      return { row, update(v) { box.checked = v; } };
    },
    color(p) {
      const { id, row, labelId } = labelRow(p);
      const swatch = h('input', { type: 'color', id });
      const hex = h('input', { type: 'text', maxlength: 7, spellcheck: 'false', autocomplete: 'off', 'aria-label': `${p.label ?? p.key} hex` });
      row.append(h('label', { class: 'tp-label', for: id, id: labelId, text: p.label ?? p.key }), h('div', { class: 'tp-ctl' }, swatch, hex));
      listen(swatch, 'input', () => commit(p.key, swatch.value, 'ui'));
      listen(hex, 'change', () => commit(p.key, hex.value, 'ui'));
      return { row, update(v) { swatch.value = v; hex.value = v; } };
    },
    select(p) {
      const { id, row, labelId } = labelRow(p);
      const opts = optionsOf(p);
      const sel = h('select', { id });
      opts.forEach((o, i) => sel.append(h('option', { value: String(i), text: o.label })));
      row.append(h('label', { class: 'tp-label', for: id, id: labelId, text: p.label ?? p.key }), h('div', { class: 'tp-ctl' }, sel));
      listen(sel, 'change', () => commit(p.key, opts[Number(sel.value)]?.value, 'ui'));
      return { row, update(v) { sel.value = String(opts.findIndex((o) => o.value === v)); } };
    },
    text(p) {
      const { id, row, labelId } = labelRow(p);
      const input = h('input', { type: 'text', id, maxlength: p.maxLength, autocomplete: 'off' });
      row.append(h('label', { class: 'tp-label', for: id, id: labelId, text: p.label ?? p.key }), h('div', { class: 'tp-ctl' }, input));
      listen(input, 'input', () => commit(p.key, input.value, 'ui'));
      return { row, update(v) { if (input.value !== v) input.value = v; } };
    },
    vec(p) {
      const { id, row, labelId } = labelRow(p, ' tp-vec');
      row.setAttribute('role', 'group');
      row.setAttribute('aria-labelledby', labelId);
      const ctl = h('div', { class: 'tp-ctl' });
      const inputs = axesOf(p).map((a) => {
        const input = h('input', { type: 'number', id: `${id}-${a.name}`, min: a.min, max: a.max, step: a.step > 0 ? a.step : 'any', inputmode: 'decimal', 'aria-label': `${p.label ?? p.key} ${a.name}` });
        ctl.append(h('span', { class: 'tp-axis', 'aria-hidden': 'true', text: a.name }), input);
        listen(input, 'change', () => commit(p.key, { ...object[p.key], [a.name]: input.value.trim() === '' ? NaN : Number(input.value) }, 'ui'));
        return [a.name, input];
      });
      row.append(h('span', { class: 'tp-label', id: labelId, text: p.label ?? p.key }), ctl);
      return { row, update(v) { for (const [name, input] of inputs) input.value = String(v[name]); } };
    },
  };
  builders.vec2 = builders.vec3 = builders.vec;

  function monitorRow(it) {
    const id = `${uid}-m-${it.key}`;
    const label = it.label ?? it.key;
    const row = h('div', { class: `tp-row${it.graph ? ' tp-monitor' : ''}`, 'data-monitor': it.key });
    const out = h('output', { id, 'aria-labelledby': `${id}-label`, text: '-' });
    row.append(h('span', { class: 'tp-label', id: `${id}-label`, text: label }), out);
    const size = Math.max(2, it.history ?? 64);
    const history = [];
    let line = null;
    if (it.graph) {
      const g = svg('svg', { class: 'tp-spark', viewBox: `0 0 ${size - 1} 28`, preserveAspectRatio: 'none', role: 'img', 'aria-label': `${label} history` });
      line = svg('polyline', { points: '' });
      g.append(line);
      row.append(g);
    }
    const digits = it.digits ?? 2;
    return { row, history, push(v) {
      const x = Number(v);
      out.textContent = Number.isFinite(x) ? `${Number(x.toFixed(digits))}${it.unit ? ` ${it.unit}` : ''}` : String(v);
      if (!line || !Number.isFinite(x)) return;
      history.push(x);
      if (history.length > size) history.shift();
      const lo = it.min ?? Math.min(...history); const hi = it.max ?? Math.max(...history);
      const span = hi - lo || 1;
      const off = size - history.length;
      line.setAttribute('points', history.map((y, i) => `${off + i},${(26 - 24 * (Math.min(hi, Math.max(lo, y)) - lo) / span).toFixed(2)}`).join(' '));
    } };
  }

  function build(items, parent) {
    let buttons = null;
    for (const it of items) {
      if (it.type !== 'button') buttons = null;
      if (it.type === 'folder') {
        const d = h('details', { class: 'tp-folder', open: it.expanded !== false });
        d.append(h('summary', { text: it.label ?? 'Folder' }));
        build(it.items, d);
        parent.append(d);
      } else if (it.type === 'separator') parent.append(h('hr'));
      else if (it.type === 'button') {
        if (!buttons) { buttons = h('div', { class: 'tp-buttons' }); parent.append(buttons); }
        const btn = h('button', { type: 'button', 'data-button': it.id ?? it.label, text: it.label ?? it.id });
        listen(btn, 'click', () => { if (!disposed) emit('button', { id: it.id ?? it.label, label: it.label }); });
        buttons.append(btn);
      } else if (it.type === 'monitor') {
        const m = monitorRow(it);
        monitors.set(it.key, m);
        parent.append(m.row);
      } else {
        const view = builders[it.type](it);
        views.set(it.key, view);
        view.update(object[it.key]);
        parent.append(view.row);
      }
    }
  }
  build(spec.items, top);

  // Optional preset tools: export (download), import (file) and a status line.
  if (options.presetTools) {
    const status = h('output', { class: 'tp-status', 'aria-live': 'polite' });
    const exportBtn = h('button', { type: 'button', text: 'Export preset' });
    const importBtn = h('button', { type: 'button', text: 'Import preset' });
    const file = h('input', { type: 'file', accept: 'application/json,.json', class: 'tp-hidden', tabindex: '-1', 'aria-hidden': 'true' });
    top.append(h('hr'), h('div', { class: 'tp-buttons' }, exportBtn, importBtn), file, status);
    listen(exportBtn, 'click', async () => {
      const preset = await api.exportPreset({ name: options.presetName ?? title });
      const url = URL.createObjectURL(new Blob([serialise(preset)], { type: 'application/json' }));
      const a = h('a', { href: url, download: `${(options.presetName ?? title).replace(/[^\w.-]+/g, '-').toLowerCase()}.preset.json` });
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      status.textContent = `Exported ${preset.sha256.slice(0, 12)}`;
    });
    listen(importBtn, 'click', () => file.click());
    listen(file, 'change', async () => {
      const f = file.files?.[0];
      if (!f) return;
      try { const p = await api.importPreset(JSON.parse(await f.text())); status.textContent = `Imported ${Object.keys(p).length} values`; }
      catch (e) { status.textContent = e.errors ? `Rejected: ${e.errors.map((x) => x.code).join(', ')}` : `Rejected: ${e.message}`; }
      file.value = '';
    });
  }

  target.append(root);

  if (options.monitors && monitors.size) {
    const poll = () => { if (!disposed) for (const [key, m] of monitors) if (key in options.monitors) m.push(options.monitors[key]); };
    timer = setInterval(poll, options.monitorInterval ?? 250);
  }

  const api = {
    element: root,
    object,
    spec,
    get() { live(); return clone(object); },
    set(partial, source = 'api') {
      live();
      const staged = [];
      for (const [key, raw] of Object.entries(partial || {})) {
        const p = byKey.get(key);
        if (!p) throw new PresetError([{ code: 'unknown-key', key, message: `${key} is not in the spec` }]);
        const r = coerce(p, raw);
        if (r.error) throw new PresetError([r.error]);
        staged.push([key, r.value]);
      }
      for (const [key, value] of staged) commit(key, value, source);
      return clone(object);
    },
    // Re-read the bound object after scene code changed it directly.
    refresh() { live(); for (const p of defs) commit(p.key, object[p.key], 'refresh'); },
    on(type, fn) {
      live();
      if (!handlers[type]) throw new Error(`tunepanel: unknown event ${type}`);
      handlers[type].add(fn);
      return () => handlers[type].delete(fn);
    },
    off(type, fn) { handlers[type]?.delete(fn); },
    monitor(key, value) { if (!disposed) monitors.get(key)?.push(value); },
    async exportPreset(meta = {}) { live(); return freeze(spec, object, meta); },
    async importPreset(preset) {
      live();
      const r = await validate(spec, preset);
      if (!r.ok) throw new PresetError(r.errors);
      return api.set(preset.values, 'preset');
    },
    get disposed() { return disposed; },
    dispose() {
      if (disposed) return;
      disposed = true;
      ac.abort();
      if (timer) clearInterval(timer);
      handlers.change.clear();
      handlers.button.clear();
      views.clear();
      monitors.clear();
      root.remove();
      if (--styleUsers === 0) document.getElementById(STYLE_ID)?.remove();
    },
  };
  if (typeof options.onChange === 'function') api.on('change', options.onChange);
  return api;
}

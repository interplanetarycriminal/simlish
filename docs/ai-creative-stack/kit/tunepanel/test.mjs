// Test for tunepanel: builds a canvas scene driven by a parameter spec, tunes it through the pane with real
// input events, freezes presets in Node and the browser, plants bad presets, and checks deterministic renders.
// Run: node kit/tunepanel/test.mjs
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, writeFileSync, rmSync, readdirSync, statSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { canonical, serialise, freeze, validate, applyPreset, sha256Js, sha256Hex, hashBackend, checkSpec, specHash, snap, defaultsOf, params as listParams } from './preset.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
const OUT = join(HERE, 'out');
const FIX = join(OUT, 'fixtures');
const PRE = join(OUT, 'presets');
rmSync(OUT, { recursive: true, force: true });
for (const d of [FIX, PRE]) mkdirSync(d, { recursive: true });
const { launch, evaluate, open, serve } = await import(pathToFileURL(join(HERE, '..', '..', 'fixtures', 'lib', 'cdp.mjs')).href);

const checks = [];
const metrics = {};
const check = (name, ok, detail = '') => { checks.push({ name, ok: !!ok, detail: String(detail) }); console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail !== '' ? '  -- ' + detail : ''}`); };
const cli = (...args) => spawnSync(process.execPath, ['tunepanel.mjs', ...args], { cwd: HERE, encoding: 'utf8' });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// ---------- fixtures ----------
const SPEC = {
  id: 'fixture-scene',
  title: 'Scene',
  items: [
    { key: 'color', type: 'color', label: 'Colour', default: '#e4572e' },
    { key: 'background', type: 'color', label: 'Background', default: '#101820' },
    { type: 'folder', label: 'Shapes', items: [
      { key: 'count', type: 'number', label: 'Count', min: 1, max: 40, step: 1, default: 12 },
      { key: 'size', type: 'number', label: 'Size', min: 4, max: 80, step: 1, unit: 'px', default: 24 },
      { key: 'angle', type: 'number', label: 'Angle', min: 0, max: 360, step: 0.5, unit: 'deg', default: 30 },
      { key: 'spread', type: 'number', label: 'Spread', min: 0.1, max: 10, step: 0.01, log: true, default: 1 },
      { key: 'shape', type: 'select', label: 'Shape', options: ['circle', 'square', 'triangle'], default: 'circle' },
      { key: 'outline', type: 'boolean', label: 'Outline', default: false },
    ] },
    { type: 'folder', label: 'Layout', items: [
      { key: 'offset', type: 'vec2', label: 'Offset', x: { min: -100, max: 100, step: 1 }, y: { min: -50, max: 50, step: 1 }, default: { x: 0, y: 0 } },
      { key: 'caption', type: 'text', label: 'Caption', maxLength: 24, default: 'tunepanel' },
    ] },
    { type: 'separator' },
    { type: 'monitor', key: 'renders', label: 'Renders', digits: 0 },
    { type: 'monitor', key: 'frameMs', label: 'Frame time', unit: 'ms', graph: true, history: 32 },
    { type: 'button', id: 'reset', label: 'Reset to defaults' },
  ],
};
const VALUES_A = { color: '#2a9d8f', background: '#1d1b26', count: 9, size: 30, angle: 42.5, spread: 1.6, shape: 'triangle', outline: true, offset: { x: 12, y: -8 }, caption: 'frozen A' };
const VALUES_B = { ...VALUES_A, angle: 43 }; // one value, one step apart
writeFileSync(join(FIX, 'spec.json'), JSON.stringify(SPEC, null, 2));
writeFileSync(join(FIX, 'values-a.json'), JSON.stringify(VALUES_A, null, 2));
writeFileSync(join(FIX, 'values-b.json'), JSON.stringify(VALUES_B, null, 2));

const SCENE = `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>tunepanel fixture scene</title>
<style>
  body { margin: 0; padding: 16px; background: #e9ebef; display: flex; gap: 16px; align-items: flex-start; font: 14px system-ui, sans-serif; }
  canvas { display: block; width: 480px; height: 300px; flex: 0 0 auto; }
</style></head>
<body>
<canvas id="c" width="480" height="300" aria-label="Fixture scene"></canvas>
<aside id="side"></aside>
<script type="module">
const q = new URLSearchParams(location.search);
const mode = q.get('mode') || 'bare';
const spec = await (await fetch('./spec.json')).json();
const cv = document.getElementById('c');
const ctx = cv.getContext('2d', { willReadFrequently: true });
let params = {};
window.renders = 0;
function render() {
  const t0 = performance.now();
  const p = params, W = cv.width, H = cv.height;
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.fillStyle = p.background; ctx.fillRect(0, 0, W, H);
  const r = 70 + 50 * Math.log10(p.spread);
  for (let i = 0; i < p.count; i++) {
    const a = (p.angle + i * 360 / p.count) * Math.PI / 180;
    ctx.save();
    ctx.translate(W / 2 + p.offset.x + Math.cos(a) * r, H / 2 + p.offset.y + Math.sin(a) * r);
    ctx.rotate(a);
    const s = p.size / 2;
    ctx.beginPath();
    if (p.shape === 'circle') ctx.arc(0, 0, s, 0, Math.PI * 2);
    else if (p.shape === 'square') ctx.rect(-s, -s, 2 * s, 2 * s);
    else { ctx.moveTo(s, 0); ctx.lineTo(-s, -s * 0.87); ctx.lineTo(-s, s * 0.87); ctx.closePath(); }
    ctx.fillStyle = p.color; ctx.fill();
    if (p.outline) { ctx.lineWidth = 2; ctx.strokeStyle = '#ffffff'; ctx.stroke(); }
    ctx.restore();
  }
  ctx.fillStyle = '#ffffff'; ctx.font = '16px sans-serif'; ctx.textAlign = 'center';
  ctx.fillText(p.caption, W / 2, H - 16);
  window.renders++;
  window.lastFrameMs = performance.now() - t0;
}
window.canvasHash = async () => {
  const d = ctx.getImageData(0, 0, cv.width, cv.height).data;
  return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', d)), (b) => b.toString(16).padStart(2, '0')).join('');
};
if (mode === 'pane') {
  const { mount } = await import('../../tunepanel.js');
  const { defaultsOf, hashBackend, canonical, serialise } = await import('../../preset.mjs');
  Object.assign(window, { hashBackend, canonical, serialise, defaultsOf, spec });
  const stats = { renders: 0, frameMs: 0 };
  window.stats = stats;
  const pane = mount(document.getElementById('side'), spec, { object: params, monitors: stats, monitorInterval: 100 });
  window.pane = pane;
  window.changes = 0; window.changeKeys = []; window.buttons = [];
  pane.on('change', (e) => { window.changes++; window.changeKeys.push(e.key); render(); stats.renders = window.renders; stats.frameMs = window.lastFrameMs; });
  pane.on('button', (e) => { window.buttons.push(e.id); if (e.id === 'reset') pane.set(defaultsOf(spec)); });
} else if (mode === 'preset') {
  const { applyPreset } = await import('../../preset.mjs');
  const preset = await (await fetch(q.get('preset'))).json();
  try { params = await applyPreset(spec, preset); window.presetError = null; }
  catch (e) { window.presetError = e.errors.map((x) => x.code); params = await applyPreset(spec, preset, {}, { fallback: true }); }
} else {
  const { defaultsOf } = await import('../../preset.mjs');
  params = defaultsOf(spec);
  window.sceneParams = params;
  window.sceneRender = render;
}
window.params = params;
render();
window.__ready = true;
</script>
</body></html>
`;
writeFileSync(join(FIX, 'scene.html'), SCENE);

// ---------- browser helpers ----------
const KEYS = { ArrowRight: 39, ArrowLeft: 37, ArrowDown: 40, ArrowUp: 38, Tab: 9 };
async function press(cdp, key, times = 1) {
  for (let i = 0; i < times; i++) {
    const k = { key, code: key, windowsVirtualKeyCode: KEYS[key], nativeVirtualKeyCode: KEYS[key] };
    await cdp.send('Input.dispatchKeyEvent', { type: 'rawKeyDown', ...k });
    await cdp.send('Input.dispatchKeyEvent', { type: 'keyUp', ...k });
  }
}
async function click(cdp, selector, fx = 0.5, fy = 0.5) {
  const r = await evaluate(cdp, `(() => { const el = document.querySelector(${JSON.stringify(selector)}); el.scrollIntoView({ block: 'center' }); const b = el.getBoundingClientRect(); return { x: b.left, y: b.top, w: b.width, h: b.height }; })()`);
  const x = r.x + r.w * fx; const y = r.y + r.h * fy;
  await cdp.send('Input.dispatchMouseEvent', { type: 'mouseMoved', x, y });
  await cdp.send('Input.dispatchMouseEvent', { type: 'mousePressed', x, y, button: 'left', clickCount: 1 });
  await cdp.send('Input.dispatchMouseEvent', { type: 'mouseReleased', x, y, button: 'left', clickCount: 1 });
}
// Focus a field, select its text, type with real text input, then Tab away to commit.
async function typeInto(cdp, selector, text) {
  await evaluate(cdp, `(() => { const el = document.querySelector(${JSON.stringify(selector)}); el.scrollIntoView({ block: 'center' }); el.focus(); el.select?.(); })()`);
  await cdp.send('Input.insertText', { text });
  await press(cdp, 'Tab');
}
const val = (cdp, selector) => evaluate(cdp, `document.querySelector(${JSON.stringify(selector)}).value`);
const params = (cdp) => evaluate(cdp, 'JSON.parse(JSON.stringify(window.params))');
const canvasHash = (cdp) => evaluate(cdp, 'window.canvasHash()');
async function canvasShot(cdp) {
  const b = await evaluate(cdp, '(() => { const r = document.getElementById("c").getBoundingClientRect(); return { x: r.left, y: r.top, width: r.width, height: r.height }; })()');
  await evaluate(cdp, 'new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))');
  const { data } = await cdp.send('Page.captureScreenshot', { format: 'png', fromSurface: true, clip: { ...b, scale: 1 } });
  return Buffer.from(data, 'base64');
}
const sha = (buf) => createHash('sha256').update(buf).digest('hex');
const lum = (rgb) => { const [r, g, b] = rgb.match(/[\d.]+/g).slice(0, 3).map(Number).map((c) => { c /= 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; }); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
const contrast = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
const reseal = async (p) => ({ ...p, sha256: await sha256Hex(canonical({ format: p.format, spec_hash: p.spec_hash, values: p.values, meta: p.meta })) });

let server; let cdp;
try {
  // ---------- Node: canonical JSON and hashing ----------
  check('canonical JSON sorts keys and normalises numbers', canonical({ b: 1, a: [0.1 + 0.2, -0, 1e21, 2.50], c: undefined }) === '{"a":[0.3,0,1e+21,2.5],"b":1}', canonical({ b: 1, a: [0.1 + 0.2, -0, 1e21, 2.5] }));
  check('canonical JSON refuses NaN', (() => { try { canonical({ a: NaN }); return false; } catch { return true; } })());
  const samples = ['', 'abc', 'a'.repeat(55), 'a'.repeat(56), 'b'.repeat(63), 'c'.repeat(64), 'd'.repeat(65), 'e'.repeat(1000), 'Färg ° 色 🎨'];
  const jsOk = samples.every((s) => sha256Js(new TextEncoder().encode(s)) === createHash('sha256').update(s, 'utf8').digest('hex'));
  check('pure-JS SHA-256 fallback matches node:crypto on 9 inputs (block edges, Unicode)', jsOk, `backend in Node: ${hashBackend()}`);
  const badSpecs = [
    { items: [{ key: 'a', type: 'number', min: 0, max: 1 }, { key: 'a', type: 'boolean' }] },
    { items: [{ key: 'a', type: 'number' }] },
    { items: [{ key: 'a', type: 'number', min: 0, max: 10, log: true }] },
    { items: [{ key: 'a', type: 'select', options: [] }] },
    { items: [{ key: 'a', type: 'number', min: 0, max: 1, default: 'x' }] },
  ];
  check('checkSpec refuses duplicate keys, unbounded numbers, log from 0, empty selects, bad defaults', badSpecs.every((s) => checkSpec(s).length > 0) && checkSpec(SPEC).length === 0);
  const relabelled = JSON.parse(JSON.stringify(SPEC)); relabelled.items[0].label = 'Fill'; relabelled.items[2].label = 'Forms'; relabelled.items[2].items[1].unit = 'pixels';
  const rebounded = JSON.parse(JSON.stringify(SPEC)); rebounded.items[2].items[1].max = 120;
  const h0 = await specHash(SPEC);
  check('spec hash ignores labels and units but not bounds', h0 === await specHash(relabelled) && h0 !== await specHash(rebounded), h0.slice(0, 16));

  // ---------- CLI: freeze, validate, diff ----------
  let r = cli('freeze', 'out/fixtures/spec.json', 'out/fixtures/values-a.json', '--out', 'out/presets/a.json', '--meta', 'name=A');
  check('CLI freeze A exits 0', r.status === 0, (r.stdout + r.stderr).trim());
  r = cli('freeze', 'out/fixtures/spec.json', 'out/fixtures/values-b.json', '--out', 'out/presets/b.json', '--meta', 'name=A');
  check('CLI freeze B exits 0', r.status === 0, r.stdout.trim());
  const A = JSON.parse(readFileSync(join(PRE, 'a.json'), 'utf8'));
  const B = JSON.parse(readFileSync(join(PRE, 'b.json'), 'utf8'));
  const textA = readFileSync(join(PRE, 'a.json'), 'utf8');
  check('frozen preset has the kit.tunepanel/1 shape', A.format === 'kit.tunepanel/1' && A.spec_hash === h0 && /^[0-9a-f]{64}$/.test(A.sha256) && A.meta.name === 'A' && canonical(A.values) === canonical(VALUES_A), A.sha256.slice(0, 16));
  r = cli('freeze', 'out/fixtures/spec.json', 'out/fixtures/values-a.json', '--meta', 'name=A');
  check('freezing the same values twice is byte-identical', r.stdout === textA);
  r = cli('validate', 'out/fixtures/spec.json', 'out/presets/a.json');
  check('CLI validate accepts the frozen preset (exit 0)', r.status === 0, r.stdout.trim());
  r = cli('diff', 'out/presets/a.json', 'out/presets/b.json', '--json');
  const diff = JSON.parse(r.stdout || '{}');
  check('CLI diff reports exactly one changed value (angle 42.5 -> 43)', r.status === 1 && diff.changes?.length === 1 && diff.changes[0].key === 'angle' && diff.changes[0].from === 42.5 && diff.changes[0].to === 43 && diff.same_spec && diff.integrity.a && diff.integrity.b, JSON.stringify(diff.changes));

  // Out-of-range input to freeze is clamped and snapped, and reported.
  writeFileSync(join(FIX, 'values-wild.json'), JSON.stringify({ size: 500, angle: 12.34, count: -3, color: '#ABC', caption: 'x'.repeat(40) }));
  r = cli('freeze', 'out/fixtures/spec.json', 'out/fixtures/values-wild.json');
  const wild = JSON.parse(r.stdout || '{}').values || {};
  check('freeze clamps, snaps, expands and truncates wild input', wild.size === 80 && wild.angle === 12.5 && wild.count === 1 && wild.color === '#aabbcc' && wild.caption.length === 24 && /adjusted size/.test(r.stderr), JSON.stringify({ size: wild.size, angle: wild.angle, count: wild.count, color: wild.color }));

  // Planted bad presets: each must fail with exactly its own error code.
  const planted = {
    'out-of-bounds': await reseal({ ...A, values: { ...A.values, size: 200 } }),
    'unknown-key': await reseal({ ...A, values: { ...A.values, glow: 0.5 } }),
    type: await reseal({ ...A, values: { ...A.values, outline: 'yes' } }),
    'spec-hash': await freeze(rebounded, VALUES_A, { name: 'A' }),
    sha256: { ...A, values: { ...A.values, angle: 90 } },
    'off-step': await reseal({ ...A, values: { ...A.values, angle: 42.25 } }),
  };
  const nodeCodes = {};
  for (const [want, p] of Object.entries(planted)) {
    writeFileSync(join(PRE, `bad-${want}.json`), serialise(p));
    const v = await validate(SPEC, p);
    nodeCodes[want] = v.errors.map((e) => e.code);
    const rc = cli('validate', 'out/fixtures/spec.json', `out/presets/bad-${want}.json`).status;
    check(`validate catches planted ${want}`, !v.ok && nodeCodes[want].length === 1 && nodeCodes[want][0] === want && rc === 1, `${nodeCodes[want].join(',')}; CLI exit ${rc}`);
  }
  const prod = await applyPreset(SPEC, A, { caption: 'fallback' });
  check('applyPreset in Node returns the frozen values', canonical(prod) === canonical(A.values));
  const fb = await applyPreset(SPEC, planted.sha256, { caption: 'fallback' }, { fallback: true });
  check('applyPreset with fallback returns defaults for a tampered preset', fb.caption === 'fallback' && fb.count === 12);

  // ---------- CLI: live-tuning page ----------
  r = cli('panel', 'out/fixtures/spec.json', '--page', 'out/fixtures/scene.html?mode=bare', '--out', 'out/panel/scene.tune.html');
  check('CLI panel writes a tuning page', r.status === 0, r.stdout.split('\n')[0].replace(/[A-Za-z]:[\\/].*[\\/]/, ''));

  // ---------- browser ----------
  server = await serve(HERE);
  const base = `http://127.0.0.1:${server.address().port}`;
  cdp = await launch(undefined, { width: 1100, height: 900 });
  metrics.chrome = cdp.version;
  await cdp.send('Page.enable');
  await open(cdp, `${base}/out/fixtures/scene.html?mode=pane`);

  const mountInfo = await evaluate(cdp, `(() => {
    const name = (el) => { const lb = el.getAttribute('aria-labelledby'); if (lb) return lb.split(/\\s+/).map((id) => document.getElementById(id)?.textContent || '').join(' ').trim();
      if (el.getAttribute('aria-label')) return el.getAttribute('aria-label'); if (el.labels && el.labels.length) return el.labels[0].textContent.trim(); return (el.textContent || '').trim(); };
    const pane = document.querySelector('.tp-pane');
    const out = { panes: document.querySelectorAll('.tp-pane').length, rows: [], unnamed: [] };
    for (const p of window.pane.spec.items.flatMap((it) => it.items || [it]).filter((it) => it.key && it.type !== 'monitor')) {
      const rows = pane.querySelectorAll('[data-key="' + p.key + '"]');
      const row = rows[0];
      const primary = row && (row.getAttribute('role') === 'group' ? row : row.querySelector('input,select'));
      out.rows.push({ key: p.key, count: rows.length, name: primary ? name(primary) : '', label: p.label, tag: primary ? (primary.tagName + ':' + (primary.type || primary.getAttribute('role'))) : '' });
    }
    for (const el of pane.querySelectorAll('input,select,button,summary,output')) if (!el.closest('[aria-hidden="true"]') && el.getAttribute('aria-hidden') !== 'true' && !name(el) && el.tagName !== 'OUTPUT') out.unnamed.push(el.outerHTML.slice(0, 80));
    out.shapesFolderHasCount = !!pane.querySelector('details.tp-folder [data-key="count"]');
    return out;
  })()`);
  const paramCount = listParams(SPEC).length;
  check(`pane mounts with one labelled control per parameter (${paramCount})`, mountInfo.panes === 1 && mountInfo.rows.length === paramCount && mountInfo.rows.every((x) => x.count === 1 && x.name === x.label),
    mountInfo.rows.map((x) => `${x.key}=${x.tag}`).join(' '));
  check('every form control in the pane has an accessible name', mountInfo.unnamed.length === 0, mountInfo.unnamed.join(' | '));
  check('parameters sit inside their folders', mountInfo.shapesFolderHasCount);
  writeFileSync(join(OUT, 'pane-light.png'), Buffer.from((await cdp.send('Page.captureScreenshot', { format: 'png' })).data, 'base64'));

  // Slider by mouse.
  let hash0 = await canvasHash(cdp);
  let ch0 = await evaluate(cdp, 'window.changes');
  await click(cdp, '[data-key="size"] input[type="range"]', 0.9, 0.5);
  let p = await params(cdp);
  const sizeNum = await val(cdp, '[data-key="size"] input[type="number"]');
  let hash1 = await canvasHash(cdp);
  check('mouse click on the Size slider changes the bound value, the number field and the render', p.size > 60 && p.size <= 80 && Number.isInteger(p.size) && sizeNum === String(p.size) && hash1 !== hash0 && (await evaluate(cdp, 'window.changes')) > ch0, `size ${p.size}`);
  metrics.size_after_click = p.size;

  // Slider by keyboard, reached with Tab, with a visible focus ring.
  await evaluate(cdp, 'document.activeElement && document.activeElement.blur(), document.body.focus(), true');
  let tabs = 0;
  for (; tabs < 60; tabs++) {
    if (await evaluate(cdp, `document.activeElement === document.querySelector('[data-key="angle"] input[type="range"]')`)) break;
    await press(cdp, 'Tab');
  }
  const focus = await evaluate(cdp, `(() => { const el = document.activeElement; const cs = getComputedStyle(el); return { visible: el.matches(':focus-visible'), style: cs.outlineStyle, width: parseFloat(cs.outlineWidth), color: cs.outlineColor }; })()`);
  check('Tab reaches the Angle slider and shows a visible focus outline', tabs < 60 && focus.visible && focus.style === 'solid' && focus.width >= 2, `${tabs} tabs, ${focus.style} ${focus.width}px ${focus.color}`);
  const angle0 = (await params(cdp)).angle;
  await press(cdp, 'ArrowRight', 3);
  const angle1 = (await params(cdp)).angle;
  await press(cdp, 'ArrowLeft', 1);
  const angle2 = (await params(cdp)).angle;
  check('arrow keys step the Angle slider by its 0.5 step', angle1 === angle0 + 1.5 && angle2 === angle0 + 1 && (await val(cdp, '[data-key="angle"] input[type="number"]')) === String(angle2), `${angle0} -> ${angle1} -> ${angle2}`);

  // Log-scale slider: middle position is the geometric middle; an arrow key moves one log step, snapped.
  await evaluate(cdp, 'window.pane.set({ spread: 1 }), true');
  const midPos = await val(cdp, '[data-key="spread"] input[type="range"]');
  await evaluate(cdp, `document.querySelector('[data-key="spread"] input[type="range"]').focus(), true`);
  // One log position from 1 is 1.0046, which snaps back to 1.00; the slider must still move one 0.01 step.
  await press(cdp, 'ArrowRight');
  const spreadAfter = (await params(cdp)).spread;
  const naive = snap(0.1 * Math.pow(100, 501 / 1000), { min: 0.1, max: 10, step: 0.01 });
  const valueText = await evaluate(cdp, `document.querySelector('[data-key="spread"] input[type="range"]').getAttribute('aria-valuetext')`);
  await press(cdp, 'ArrowRight', 99);
  const spreadFar = (await params(cdp)).spread;
  const farPos = await val(cdp, '[data-key="spread"] input[type="range"]');
  check('log slider: position 500 is 1, an arrow key never sticks under step snapping, positions follow the log scale', midPos === '500' && naive === 1 && spreadAfter === 1.01 && valueText === '1.01' && spreadFar > 1.5 && Number(farPos) === Math.round(1000 * Math.log(spreadFar / 0.1) / Math.log(100)),
    `pos ${midPos}; one arrow 1 -> ${spreadAfter} (naive snap ${naive}); 100 arrows -> ${spreadFar} at pos ${farPos}`);
  metrics.log_slider = { one_step: spreadAfter, after_100_steps: spreadFar, position: Number(farPos) };

  // Typed values clamp and snap.
  const typed = [];
  for (const [text, want] of [['999', 40], ['-5', 1], ['7.6', 8]]) {
    await typeInto(cdp, '[data-key="count"] input[type="number"]', text);
    typed.push([text, (await params(cdp)).count, await val(cdp, '[data-key="count"] input[type="number"]'), want]);
  }
  check('typed Count values clamp to [1, 40] and snap to whole numbers', typed.every(([, got, shown, want]) => got === want && shown === String(want)), typed.map(([t, g]) => `${t}->${g}`).join(', '));
  await typeInto(cdp, '[data-key="offset"] input[aria-label="Offset x"]', '500');
  await typeInto(cdp, '[data-key="offset"] input[aria-label="Offset y"]', '500');
  p = await params(cdp);
  check('vec2 axes clamp to their own bounds (x 100, y 50)', p.offset.x === 100 && p.offset.y === 50, JSON.stringify(p.offset));

  // Checkbox, colour, select, text.
  hash0 = await canvasHash(cdp);
  const before = (await params(cdp)).outline;
  await click(cdp, '[data-key="outline"] input[type="checkbox"]');
  check('clicking the Outline checkbox toggles the boolean and the render', (await params(cdp)).outline === !before && (await canvasHash(cdp)) !== hash0);
  hash0 = await canvasHash(cdp);
  await typeInto(cdp, '[data-key="color"] input[aria-label="Colour hex"]', '#1a7f5a');
  p = await params(cdp);
  const swatch = await val(cdp, '[data-key="color"] input[type="color"]');
  hash1 = await canvasHash(cdp);
  await typeInto(cdp, '[data-key="color"] input[aria-label="Colour hex"]', 'not a colour');
  const afterBad = (await params(cdp)).color;
  const shownBad = await val(cdp, '[data-key="color"] input[aria-label="Colour hex"]');
  await typeInto(cdp, '[data-key="background"] input[aria-label="Background hex"]', '#ABC');
  const bg = (await params(cdp)).background;
  check('typed hex colour updates the value, swatch and render; bad text reverts; #ABC expands', p.color === '#1a7f5a' && swatch === '#1a7f5a' && hash1 !== hash0 && afterBad === '#1a7f5a' && shownBad === '#1a7f5a' && bg === '#aabbcc', `${p.color}, after bad ${afterBad}, background ${bg}`);
  await evaluate(cdp, `document.querySelector('[data-key="shape"] select').focus(), true`);
  const shape0 = (await params(cdp)).shape;
  await press(cdp, 'ArrowDown');
  const shape1 = (await params(cdp)).shape;
  check('ArrowDown on the Shape select picks the next option', shape0 === 'circle' && shape1 === 'square', `${shape0} -> ${shape1}`);
  await typeInto(cdp, '[data-key="caption"] input[type="text"]', 'Tuned live');
  check('typing in the Caption field updates the text value', (await params(cdp)).caption === 'Tuned live');

  // API set clamps; bad types are refused.
  const setOut = await evaluate(cdp, `(() => { const v = window.pane.set({ size: 1e6, angle: 12.34 }); let refused = ''; try { window.pane.set({ size: 'big' }); } catch (e) { refused = e.name + ':' + e.errors[0].code; } return { size: v.size, angle: v.angle, refused, shown: document.querySelector('[data-key="size"] input[type="number"]').value }; })()`);
  check('pane.set clamps and snaps (1e6 -> 80, 12.34 -> 12.5) and refuses a wrong type', setOut.size === 80 && setOut.angle === 12.5 && setOut.shown === '80' && setOut.refused === 'PresetError:type', JSON.stringify(setOut));

  // Monitors and buttons.
  await sleep(350);
  const mon = await evaluate(cdp, `(() => ({ renders: document.querySelector('[data-monitor="renders"] output').textContent, points: (document.querySelector('[data-monitor="frameMs"] polyline').getAttribute('points') || '').trim().split(/\\s+/).filter(Boolean).length, actual: window.renders }))()`);
  check('monitors show the latest value and a sparkline', Number(mon.renders) > 1 && mon.points >= 2, `renders shown ${mon.renders} of ${mon.actual}; ${mon.points} graph points`);
  await click(cdp, 'button[data-button="reset"]');
  const afterReset = await params(cdp);
  check('the Reset button emits its event and the handler restores defaults', (await evaluate(cdp, 'window.buttons.join()')) === 'reset' && canonical(afterReset) === canonical(defaultsOf(SPEC)));

  // Themes and reduced motion.
  const look = () => evaluate(cdp, `(() => { const pane = document.querySelector('.tp-pane'); const cs = getComputedStyle(pane); const label = getComputedStyle(pane.querySelector('.tp-label')); const field = getComputedStyle(pane.querySelector('input[type="number"]')); const btn = getComputedStyle(pane.querySelector('button')); return { bg: cs.backgroundColor, fg: cs.color, label: label.color, fieldBg: field.backgroundColor, fieldFg: field.color, transition: btn.transitionDuration }; })()`);
  const light = await look();
  await cdp.send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'dark' }] });
  const dark = await look();
  writeFileSync(join(OUT, 'pane-dark.png'), Buffer.from((await cdp.send('Page.captureScreenshot', { format: 'png' })).data, 'base64'));
  const cr = { light: [contrast(light.label, light.bg), contrast(light.fieldFg, light.fieldBg)], dark: [contrast(dark.label, dark.bg), contrast(dark.fieldFg, dark.fieldBg)] };
  metrics.contrast = Object.fromEntries(Object.entries(cr).map(([k, v]) => [k, v.map((x) => Number(x.toFixed(2)))]));
  check('light and dark themes follow prefers-color-scheme, text contrast at least 4.5:1 in both', light.bg !== dark.bg && [...cr.light, ...cr.dark].every((x) => x >= 4.5), `label ${cr.light[0].toFixed(2)} / ${cr.dark[0].toFixed(2)}; fields ${cr.light[1].toFixed(2)} / ${cr.dark[1].toFixed(2)}`);
  await cdp.send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] });
  const reduced = await look();
  await cdp.send('Emulation.setEmulatedMedia', { features: [] });
  check('prefers-reduced-motion removes transitions', light.transition !== '0s' && reduced.transition === '0s', `${light.transition} -> ${reduced.transition}`);

  // Browser export versus Node freeze: identical bytes and hash.
  const browser = await evaluate(cdp, `(async () => { window.pane.set(${JSON.stringify(VALUES_A)}); const p = await window.pane.exportPreset({ name: 'A' }); return { canon: window.canonical(p), pretty: window.serialise(p), sha: p.sha256, backend: window.hashBackend(), hash: await window.canvasHash() }; })()`);
  const nodePreset = await freeze(SPEC, VALUES_A, { name: 'A' });
  check('exportPreset in the browser (Web Crypto) and freeze in Node give byte-identical canonical JSON and sha256', browser.backend === 'webcrypto' && browser.canon === canonical(nodePreset) && browser.sha === nodePreset.sha256 && browser.pretty === textA, `${browser.backend} vs ${hashBackend()}; sha256 ${browser.sha.slice(0, 16)}`);
  metrics.preset_sha256 = browser.sha;
  const paneHashA = browser.hash;

  // importPreset in the browser: planted presets are refused with their code; a good one applies.
  const imports = await evaluate(cdp, `(async () => { const out = {}; for (const [k, p] of Object.entries(${JSON.stringify(planted)})) { try { await window.pane.importPreset(p); out[k] = 'accepted'; } catch (e) { out[k] = (e.errors || []).map((x) => x.code).join(','); } } const v = await window.pane.importPreset(${JSON.stringify(B)}); out.good = window.canonical(v); return out; })()`);
  check('importPreset in the browser refuses every planted preset with its own code', Object.keys(planted).every((k) => imports[k] === k), JSON.stringify(Object.fromEntries(Object.keys(planted).map((k) => [k, imports[k]]))));
  check('importPreset applies a valid preset', imports.good === canonical(B.values));

  // Dispose: no DOM, no listeners, no more change events.
  const listenerCount = async (expr) => (await cdp.send('Runtime.evaluate', { expression: `getEventListeners(${expr}).input?.length || 0`, includeCommandLineAPI: true, returnByValue: true })).result.value;
  await evaluate(cdp, `window.kept = { range: document.querySelector('[data-key="size"] input[type="range"]'), num: document.querySelector('[data-key="count"] input[type="number"]'), out: document.querySelector('[data-monitor="renders"] output') }, true`);
  const listenersBefore = await listenerCount('window.kept.range');
  const disposed = await evaluate(cdp, `(async () => {
    let fired = 0; window.pane.on('change', () => fired++);
    window.pane.dispose();
    const c0 = window.changes, size0 = window.params.size, shown0 = window.kept.out.textContent;
    window.kept.range.value = '5'; window.kept.range.dispatchEvent(new Event('input', { bubbles: true }));
    window.kept.num.value = '3'; window.kept.num.dispatchEvent(new Event('change', { bubbles: true }));
    window.stats.renders = 999999;
    await new Promise((r) => setTimeout(r, 350));
    let threw = false; try { window.pane.set({ size: 10 }); } catch { threw = true; }
    return { panes: document.querySelectorAll('.tp-pane, [data-tunepanel]').length, style: !!document.getElementById('tunepanel-style'), changes: window.changes - c0, fired, sizeSame: window.params.size === size0, monitorSame: window.kept.out.textContent === shown0, threw };
  })()`);
  const listenersAfter = await listenerCount('window.kept.range');
  check('dispose removes the pane DOM and its stylesheet', disposed.panes === 0 && !disposed.style, JSON.stringify({ panes: disposed.panes, style: disposed.style }));
  check('after dispose, input events on old controls no longer reach onChange or the bound object', disposed.changes === 0 && disposed.fired === 0 && disposed.sizeSame && disposed.threw, JSON.stringify(disposed));
  check('after dispose, control listeners are gone and the monitor timer is stopped', listenersBefore >= 1 && listenersAfter === 0 && disposed.monitorSame, `input listeners on the Size slider ${listenersBefore} -> ${listenersAfter}`);

  // Production path: fresh page loads with no pane, applyPreset only.
  const shots = {};
  for (const [name, file, n] of [['a1', 'a', 1], ['a2', 'a', 2], ['b', 'b', 3]]) {
    await cdp.send('Page.navigate', { url: 'about:blank' });
    await open(cdp, `${base}/out/fixtures/scene.html?mode=preset&preset=../presets/${file}.json&load=${n}`);
    shots[name] = { png: await canvasShot(cdp), params: await params(cdp), hash: await canvasHash(cdp),
      pane: await evaluate(cdp, `document.querySelectorAll('.tp-pane, input, select').length`),
      paneModule: await evaluate(cdp, `performance.getEntriesByType('resource').some((e) => /tunepanel\\.js/.test(e.name))`), error: await evaluate(cdp, 'window.presetError') };
  }
  for (const k of Object.keys(shots)) writeFileSync(join(OUT, `render-${k}.png`), shots[k].png);
  check('applyPreset on a page with no pane yields the frozen values', canonical(shots.a1.params) === canonical(A.values) && shots.a1.pane === 0 && !shots.a1.paneModule && shots.a1.error === null);
  check('the no-pane render matches the pane render of the same values pixel for pixel', shots.a1.hash === paneHashA, shots.a1.hash.slice(0, 16));
  metrics.render_sha256 = { a1: sha(shots.a1.png), a2: sha(shots.a2.png), b: sha(shots.b.png) };
  check('determinism: two fresh loads of preset A give byte-identical screenshots', shots.a1.png.equals(shots.a2.png), `${shots.a1.png.length} bytes, sha256 ${metrics.render_sha256.a1.slice(0, 16)}`);
  const diffPx = await (async () => { const a = shots.a1.png, b = shots.b.png; return !a.equals(b); })();
  check('a preset differing in one value (angle +0.5) gives a different image', diffPx && shots.a1.hash !== shots.b.hash, `sha256 ${metrics.render_sha256.b.slice(0, 16)}`);
  await open(cdp, `${base}/out/fixtures/scene.html?mode=preset&preset=../presets/bad-sha256.json`);
  check('a tampered preset is refused at runtime and the scene falls back to defaults', JSON.stringify(await evaluate(cdp, 'window.presetError')) === '["sha256"]' && (await params(cdp)).count === 12);

  // Live-tuning page from the CLI: pane over an iframe of the scene, bound to its own object.
  await open(cdp, `${base}/out/panel/scene.tune.html`);
  const frameRenders0 = await evaluate(cdp, `document.getElementById('scene').contentWindow.renders`);
  await typeInto(cdp, '.tp-pane [data-key="count"] input[type="number"]', '5');
  const live = await evaluate(cdp, `(() => { const w = document.getElementById('scene').contentWindow; return { count: w.sceneParams.count, renders: w.renders, tools: document.querySelectorAll('.tp-pane .tp-buttons button').length }; })()`);
  writeFileSync(join(OUT, 'panel.png'), Buffer.from((await cdp.send('Page.captureScreenshot', { format: 'png' })).data, 'base64'));
  check('the panel page binds the pane to the scene in its iframe and re-renders it', live.count === 5 && live.renders > frameRenders0 && live.tools >= 3, JSON.stringify(live));
} catch (e) {
  check('run without error', false, e.stack);
} finally {
  if (cdp) await cdp.close();
  if (server) server.close();
}

const size = (d) => readdirSync(d, { withFileTypes: true }).reduce((s, e) => s + (e.isDirectory() ? size(join(d, e.name)) : statSync(join(d, e.name)).size), 0);
const pass = checks.length > 0 && checks.every((c) => c.ok);
writeFileSync(join(OUT, 'result.json'), JSON.stringify({ tool: 'tunepanel', pass, checks, metrics, outBytes: size(OUT) }, null, 2));
console.log(`\n${pass ? 'PASS' : 'FAIL'}: ${checks.filter((c) => c.ok).length}/${checks.length} checks`);
process.exit(pass ? 0 : 1);

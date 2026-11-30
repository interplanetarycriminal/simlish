// A short check of the cabinet in headless Chrome: it loads clean, the filters count right against the
// sources, a live canvas draws and scrubs, nothing overflows, and the keyboard reaches the main controls.
// Two planted failures show that the canvas and overflow measures can fail. Writes out/gallery.json.
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { Browser, serve } from './lib/chrome.mjs';

const KIT = dirname(fileURLToPath(import.meta.url)), ROOT = resolve(KIT, '../..'), UP = join(ROOT, 'library/glsl-studies/upstream');
const checks = [];
const t = (name, pass, detail = '') => { checks.push({ name, pass: !!pass, detail: String(detail).slice(0, 240) }); console.log(`${pass ? 'ok  ' : 'FAIL'} ${name} ${detail}`); };

// Expected counts come from the folders and the raw source text, not from the index.
const files = readdirSync(UP).flatMap((c) => { try { return readdirSync(join(UP, c, 'lib')).filter((f) => /^\d\d_/.test(f) && !f.startsWith('00_')).map((f) => ({ c, text: readFileSync(join(UP, c, 'lib', f), 'utf8') })); } catch { return []; } });
const expect = { all: files.length, drawers: new Set(files.map((f) => f.c)).size, minerals: files.filter((f) => f.c === 'minerals').length, main: files.filter((f) => /void\s+main\s*\(/.test(f.text)).length, open: files.filter((f) => /uniform\s+float\s+uOpen\s*;/.test(f.text)).length };

const server = await serve({ '/': ROOT });
const b = await Browser.launch({ width: 1280, height: 900 });
const errors = [];
b.ws.addEventListener('message', (e) => {
  const m = JSON.parse(e.data);
  if (m.method === 'Runtime.exceptionThrown') errors.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text);
  if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') errors.push(m.params.args.map((a) => a.value || a.description).join(' '));
  if (m.method === 'Log.entryAdded' && m.params.entry.level === 'error') errors.push(`${m.params.entry.text} ${m.params.entry.url || ''}`);
});
const key = async (k, code = k, vk = 0, text) => { for (const type of ['keyDown', 'keyUp']) await b.send('Input.dispatchKeyEvent', { type, key: k, code, windowsVirtualKeyCode: vk, ...(type === 'keyDown' && text ? { text } : {}) }); };
const set = (id, v) => b.evaluate(`(() => { const e = document.getElementById('${id}'); e.value = ${JSON.stringify(v)}; e.dispatchEvent(new Event(${id === 'q' ? "'input'" : "'change'"}, { bubbles: true })); return [__cabinet.visible.length, document.getElementById('count').textContent]; })()`);
const clear = () => b.evaluate("document.getElementById('reset').click()");
// Ink in the live canvas: number of distinct colors, and a short hash of its pixels.
const ink = () => b.evaluate(`(() => { const c = document.getElementById('live'); if (c.hidden) return { colors: 0, hash: 0 }; const d = document.createElement('canvas'); d.width = c.width; d.height = c.height; const x = d.getContext('2d'); x.drawImage(c, 0, 0); const p = x.getImageData(0, 0, d.width, d.height).data; const s = new Set(); let h = 7; for (let i = 0; i < p.length; i += 4) { const v = p[i] << 16 | p[i + 1] << 8 | p[i + 2]; s.add(v); h = (h * 31 + v) | 0; } return { colors: s.size, hash: h, w: c.width, h: c.height }; })()`);
const settle = async (n) => { for (let i = 0; i < 400; i++) { if (await b.evaluate(`__cabinet.settled >= ${n}`)) return true; await new Promise((r) => setTimeout(r, 100)); } return false; };
const wide = async (w) => { await b.size(w, 900); await new Promise((r) => setTimeout(r, 250)); return b.evaluate('document.documentElement.scrollWidth'); };

try {
  await b.send('Runtime.enable'); await b.send('Log.enable');
  await b.open(`${server.url}/kit/shaderkit/gallery.html`);
  let r = await b.evaluate("[__cabinet.visible.length, document.querySelectorAll('.tray').length, document.querySelector('.credit').textContent]");
  t('all studies in all drawers', r[0] === expect.all && expect.all === 327 && r[1] === expect.drawers, `${r[0]} of ${expect.all}, ${r[1]} drawers`);
  t('the author is credited on the page', /Aydo.an/.test(r[2]) && r[2].includes('MIT'));
  r = await set('drawer', 'minerals'); t('drawer filter', r[0] === expect.minerals, `${r[0]}, expected ${expect.minerals}`);
  await clear(); r = await set('kind', 'standalone'); t('kind filter', r[0] === expect.main && r[1].includes(String(expect.main)), `${r[0]}, expected ${expect.main}`);
  await clear(); r = await set('control', 'open'); t('control filter', r[0] === expect.open, `${r[0]}, expected ${expect.open}`);
  await clear(); r = await set('q', 'sunflower'); t('search', r[0] === 1, r[1]);
  r = await set('q', 'zzzz'); t('an empty search says so', r[0] === 0 && r[1].startsWith('No study'), r[1]);
  await clear();

  // Keyboard: Tab from the top, then arrows and Enter in the trays.
  const seen = [];
  await b.evaluate('document.activeElement.blur()');
  for (let i = 0; i < 45; i++) { await key('Tab', 'Tab', 9); seen.push(await b.evaluate("document.activeElement.id || document.activeElement.className || document.activeElement.dataset.drawer || ''")); if (seen.at(-1) === 'slide') break; }
  const need = ['theme', 'q', 'drawer', 'kind', 'control', 'order', 'reset', 'slide'];
  t('Tab reaches search, filters and slides', need.every((n) => seen.includes(n)), `${seen.length} stops, missing ${need.filter((n) => !seen.includes(n))}`);
  await key('ArrowRight', 'ArrowRight', 39); await key('ArrowDown', 'ArrowDown', 40);
  const walked = await b.evaluate('document.activeElement.dataset.id');
  t('arrows walk the slides', walked && !walked.startsWith('animal/01'), walked);
  t('focus is visible', await b.evaluate("getComputedStyle(document.activeElement).outlineStyle !== 'none' && parseFloat(getComputedStyle(document.activeElement).outlineWidth) >= 2"));
  await key('Enter', 'Enter', 13, '\r');
  await new Promise((x) => setTimeout(x, 300));
  t('Enter opens the bench', await b.evaluate(`document.getElementById('bench').open && __cabinet.study.id === ${JSON.stringify(walked)}`));
  await key('Escape', 'Escape', 27);
  await new Promise((x) => setTimeout(x, 200));
  t('Escape closes it and returns focus', await b.evaluate(`!document.getElementById('bench').open && document.activeElement.dataset.id === ${JSON.stringify(walked)}`));

  // Live canvas, on a light study with time.
  await b.evaluate("location.hash = '#/liquids/02_expanding_capillary_wave_packet'");
  await new Promise((x) => setTimeout(x, 800));
  const before = await b.evaluate('__cabinet.contexts');
  t('no context before it is asked for', before === 0);
  const dark = await ink();
  t('planted: an unlit stage is not taken for a picture', dark.colors === 0);
  const notices = await b.evaluate("[[...document.querySelectorAll('[data-notice] h3')].map((e) => e.textContent), __cabinet.study.notices.map((k) => __cabinet.doc.notices[k].title)]");
  t('the notice slips match the index', JSON.stringify(notices[0]) === JSON.stringify(notices[1]), notices[0].join('; '));
  await b.evaluate("document.getElementById('run').click()");
  t('the stage settles', await settle(1), await b.evaluate("document.getElementById('say').textContent"));
  const a = await ink();
  t('the live canvas draws', a.colors > 500, `${a.colors} colors, ${a.w} by ${a.h}`);
  await b.evaluate("(() => { const e = document.querySelector('[data-knob=uTime]'); e.value = 6; e.dispatchEvent(new Event('input', { bubbles: true })); })()");
  await settle(2);
  const c = await ink();
  t('the time scrubber changes the picture', c.hash !== a.hash && c.colors > 500, `${c.colors} colors`);
  await b.evaluate("(() => { const e = document.querySelector('[data-knob=uTime]'); e.value = 0; e.dispatchEvent(new Event('input', { bubbles: true })); })()");
  await settle(3);
  t('scrubbing back gives the first picture again', (await ink()).hash === a.hash);
  t('one context at a time', await b.evaluate('__cabinet.live') === 1);
  await b.evaluate("document.getElementById('bench').close()");
  t('closing ends the context', await b.evaluate('__cabinet.live') === 0);

  const w390 = await wide(390), w1280 = await wide(1280);
  t('no overflow at 390 and 1280', w390 === 390 && w1280 === 1280, `${w390}, ${w1280}`);
  await b.evaluate("(() => { const d = document.createElement('div'); d.id = 'plant'; d.style.width = '900px'; d.textContent = 'x'; document.querySelector('main').append(d); })()");
  t('planted: a 900 px block is caught at 390', await wide(390) > 390);
  await b.evaluate("document.getElementById('plant').remove()");
  t('no console errors', errors.length === 0, errors[0] || '');
} catch (e) { t('the check ran to the end', false, e.message); } finally { b.kill(); server.close(); }
const pass = checks.every((c) => c.pass);
writeFileSync(join(KIT, 'out', 'gallery.json'), JSON.stringify({ pass, checks }, null, 1) + '\n');
console.log(`${checks.filter((c) => c.pass).length} of ${checks.length}`);
process.exit(pass ? 0 : 1);

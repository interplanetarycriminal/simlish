// A browser page under test: a server that maps one lesson folder and the player, Chrome over the DevTools protocol,
// and helpers that read the page the way a person meets it (keys, focus, pixels, the accessibility tree).
import { createServer } from 'node:http';
import { existsSync, readFileSync, statSync } from 'node:fs';
import { extname, join, resolve, dirname, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { findChrome, launch, evaluate } from '../../../fixtures/lib/cdp.mjs';

export const KIT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const TYPES = { '.css': 'text/css', '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.cjs': 'text/javascript', '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png' };

/**
 * Serve a lesson. /player/* comes from this kit and /lessons/lesson/* from `lessonDir`, so a lesson can live anywhere.
 * `patches` maps a served path to a function text -> text. Tests use it to plant defects without copying files.
 */
export async function serveLesson(lessonDir, patches = {}, port = 0) {
  const roots = [['/player/', join(KIT, 'player')], ['/lessons/lesson/', resolve(lessonDir)]];
  const server = createServer((req, res) => {
    const path = decodeURIComponent(new URL(req.url, 'http://x').pathname);
    const hit = roots.find(([prefix]) => path.startsWith(prefix));
    const file = hit && resolve(hit[1], path.slice(hit[0].length) || 'index.html');
    if (!file || !file.startsWith(hit[1] + sep) || !existsSync(file) || !statSync(file).isFile()) { res.writeHead(404); return res.end(); }
    let body = readFileSync(file);
    if (patches[path]) body = patches[path](body.toString('utf8'));
    res.writeHead(200, { 'content-type': TYPES[extname(file)] || 'application/octet-stream', 'cache-control': 'no-store' });
    res.end(body);
  });
  await new Promise((ok) => server.listen(port, '127.0.0.1', ok));
  const origin = `http://127.0.0.1:${server.address().port}`;
  return { origin, url: `${origin}/lessons/lesson/index.html`, close: () => new Promise((ok) => { server.close(ok); server.closeAllConnections?.(); }) };
}

export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// Installed before the page's own scripts: records errors, console errors and anything fetched from elsewhere.
const PRELOAD = `window.__lkErrors = [];
addEventListener('error', (e) => window.__lkErrors.push(String(e.message || 'resource failed: ' + (e.target && (e.target.src || e.target.href)))), true);
addEventListener('unhandledrejection', (e) => window.__lkErrors.push('unhandled: ' + (e.reason && e.reason.message || e.reason)));
{ const ce = console.error; console.error = (...a) => { window.__lkErrors.push('console: ' + a.join(' ')); ce.apply(console, a); }; }`;

const KEYS = { Tab: 9, Enter: 13, ' ': 32, ArrowLeft: 37, ArrowUp: 38, ArrowRight: 39, ArrowDown: 40, Home: 36, End: 35 };

export class Page {
  static async start({ width = 1280, height = 900, scale = 1, chrome } = {}) {
    const p = new Page();
    p.cdp = await launch(findChrome(chrome), { width, height, args: ['--disable-threaded-animation'] });
    p.version = p.cdp.version;
    await p.cdp.send('Page.enable');
    await p.cdp.send('Page.addScriptToEvaluateOnNewDocument', { source: PRELOAD });
    await p.size(width, height, scale);
    return p;
  }
  close() { return this.cdp.close(); }
  run(expression) { return evaluate(this.cdp, expression); }
  /** Call a function in the page with JSON arguments. */
  call(fn, ...args) { return evaluate(this.cdp, `(${fn})(...${JSON.stringify(args)})`); }
  async size(width, height, scale = 1) {
    Object.assign(this, { width, height, scale });
    await this.cdp.send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: scale, mobile: false });
  }
  media(features) { return this.cdp.send('Emulation.setEmulatedMedia', { features: Object.entries(features).map(([name, value]) => ({ name, value })) }); }
  async open(url, ready = 'window.__ready === true') {
    // A blank page first, so moving between #t= links is a real load.
    await this.cdp.send('Page.navigate', { url: 'about:blank' });
    await sleep(20);
    await this.cdp.send('Page.navigate', { url });
    for (let i = 0; i < 150; i++) {
      if (await this.run(`location.href !== 'about:blank' && document.readyState === 'complete' && !!(${ready})`).catch(() => false)) return true;
      await sleep(60);
    }
    return false;
  }
  frames(n = 2) { return this.run(`new Promise((done) => { let n = ${n}; const f = () => (n-- ? requestAnimationFrame(f) : done(true)); f(); })`); }
  async shot(clip) {
    await this.frames(2);
    const { data } = await this.cdp.send('Page.captureScreenshot', { format: 'png', fromSurface: true, ...(clip ? { captureBeyondViewport: true, clip: { ...clip, scale: 1 } } : {}) });
    return Buffer.from(data, 'base64');
  }
  /** The whole page, whatever the scroll position. */
  async full() {
    const h = await this.run('Math.ceil(document.documentElement.getBoundingClientRect().height)');
    return this.shot({ x: 0, y: 0, width: this.width, height: Math.max(h, 1) });
  }
  async press(key, code, vk) { for (const type of ['rawKeyDown', 'keyUp']) await this.cdp.send('Input.dispatchKeyEvent', { type, key, code, windowsVirtualKeyCode: vk }); }
  async key(key, { shift = false } = {}) {
    const base = { key, code: key === ' ' ? 'Space' : key, windowsVirtualKeyCode: KEYS[key], nativeVirtualKeyCode: KEYS[key], modifiers: shift ? 8 : 0 };
    const text = key === 'Enter' ? '\r' : key === ' ' ? ' ' : undefined;
    await this.cdp.send('Input.dispatchKeyEvent', { type: text ? 'keyDown' : 'rawKeyDown', ...base, ...(text ? { text, unmodifiedText: text } : {}) });
    await this.cdp.send('Input.dispatchKeyEvent', { type: 'keyUp', ...base });
  }
  async typeText(text) { if (text) await this.cdp.send('Input.insertText', { text }); }
  errors() { return this.run('window.__lkErrors || []'); }
}

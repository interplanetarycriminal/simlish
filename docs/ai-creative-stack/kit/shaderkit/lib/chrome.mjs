// Headless Chrome for shader work: software WebGL only, a hard time limit on every call, and a kill
// that takes the GPU process with it. A shader that never ends blocks the page, so the only safe
// timeout is one that ends the browser we started (by its own process id) and starts a new one.
import { spawn, spawnSync } from 'node:child_process';
import { createServer } from 'node:http';
import { existsSync, readFileSync, rmSync, statSync } from 'node:fs';
import { extname, join, resolve } from 'node:path';
import { tmpdir } from 'node:os';
import { findChrome } from '../../../fixtures/lib/cdp.mjs';

const TYPES = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css',
  '.json': 'application/json', '.glsl': 'text/plain; charset=utf-8', '.md': 'text/plain; charset=utf-8', '.png': 'image/png',
  '.jpg': 'image/jpeg', '.webp': 'image/webp', '.svg': 'image/svg+xml',
};

/** Serve several folders under fixed prefixes, { '/kit/': folder }, plus pages held in memory. */
export function serve(mounts, memory = {}) {
  const roots = Object.entries(mounts).map(([prefix, dir]) => [prefix, resolve(dir)]).sort((a, b) => b[0].length - a[0].length);
  const server = createServer((req, res) => {
    const path = decodeURIComponent(new URL(req.url, 'http://x').pathname);
    if (path in memory) {
      const m = memory[path];
      res.writeHead(200, { 'content-type': TYPES[extname(path)] || 'text/plain', 'cache-control': 'no-store' });
      return res.end(typeof m === 'function' ? m() : m);
    }
    for (const [prefix, dir] of roots) {
      if (!path.startsWith(prefix)) continue;
      const file = resolve(dir, '.' + path.slice(prefix.length - 1));
      if (file.startsWith(dir) && existsSync(file) && statSync(file).isFile()) {
        res.writeHead(200, { 'content-type': TYPES[extname(file)] || 'application/octet-stream', 'cache-control': 'no-store' });
        return res.end(readFileSync(file));
      }
    }
    res.writeHead(404);
    return res.end();
  });
  return new Promise((ok) => server.listen(0, '127.0.0.1', () => ok({
    server, memory, url: `http://127.0.0.1:${server.address().port}`,
    close: () => new Promise((r) => { server.closeAllConnections?.(); server.close(r); }),
  })));
}

export class Timeout extends Error {}

let launches = 0;
export class Browser {
  static async launch({ width = 800, height = 600, args = [] } = {}) {
    const b = new Browser();
    b.profile = join(tmpdir(), `shaderkit-${process.pid}-${++launches}`);
    b.proc = spawn(findChrome(), ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${b.profile}`,
      '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--disable-gpu-watchdog', '--disable-hang-monitor',
      '--disable-threaded-animation', '--hide-scrollbars', '--mute-audio', '--no-first-run', '--no-default-browser-check',
      '--disable-extensions', '--disable-background-networking', '--disable-component-update', '--disable-sync',
      '--force-color-profile=srgb', `--window-size=${width},${height}`, ...args, 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
    const wsUrl = await new Promise((ok, fail) => {
      let buf = '';
      const t = setTimeout(() => { b.kill(); fail(new Error('Chrome did not start in 60 s')); }, 60000);
      b.proc.stderr.on('data', (d) => {
        buf += d;
        const m = buf.match(/DevTools listening on (ws:\/\/\S+)/);
        if (m) { clearTimeout(t); ok(m[1]); }
      });
      b.proc.once('exit', (c) => { clearTimeout(t); fail(new Error(`Chrome exited (${c}): ${buf.slice(-300)}`)); });
    });
    const port = new URL(wsUrl).port;
    let page;
    for (let i = 0; i < 100 && !page; i++) {
      page = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find((t) => t.type === 'page');
      if (!page) await new Promise((r) => setTimeout(r, 50));
    }
    b.version = (await (await fetch(`http://127.0.0.1:${port}/json/version`)).json()).Browser;
    b.ws = new WebSocket(page.webSocketDebuggerUrl);
    await new Promise((ok, fail) => { b.ws.addEventListener('open', ok, { once: true }); b.ws.addEventListener('error', fail, { once: true }); });
    b.id = 0; b.pending = new Map(); b.dead = false;
    b.ws.addEventListener('message', (e) => {
      const msg = JSON.parse(e.data);
      const p = msg.id && b.pending.get(msg.id);
      if (!p) return;
      b.pending.delete(msg.id);
      if (msg.error) p.fail(new Error(msg.error.message)); else p.ok(msg.result);
    });
    const gone = () => { b.dead = true; for (const p of b.pending.values()) p.fail(new Error('Chrome went away')); b.pending.clear(); };
    b.ws.addEventListener('close', gone); b.proc.once('exit', gone);
    await b.size(width, height);
    return b;
  }

  send(method, params = {}, ms = 120000) {
    if (this.dead) return Promise.reject(new Error('Chrome went away'));
    return new Promise((ok, fail) => {
      const id = ++this.id;
      const t = setTimeout(() => { this.pending.delete(id); fail(new Timeout(`${method} took more than ${ms} ms`)); }, ms);
      this.pending.set(id, { ok: (v) => { clearTimeout(t); ok(v); }, fail: (e) => { clearTimeout(t); fail(e); } });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }

  async evaluate(expression, ms = 120000) {
    const r = await this.send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }, ms);
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
    return r.result.value;
  }

  /** Call a page function given as text with one JSON argument. */
  call(fn, arg, ms) { return this.evaluate(`(${fn})(${JSON.stringify(arg)})`, ms); }

  async open(url, ready = 'window.__ready === true', ms = 60000) {
    await this.evaluate('window.__ready = false').catch(() => {});
    await this.send('Page.navigate', { url });
    const until = Date.now() + ms;
    while (Date.now() < until) {
      const ok = await this.evaluate(ready, ms).catch((e) => { if (e instanceof Timeout) throw e; return false; });
      if (ok) return;
      await new Promise((r) => setTimeout(r, 30));
    }
    throw new Timeout(`page never became ready: ${new URL(url).pathname}`);
  }

  size(width, height, deviceScaleFactor = 1) {
    return this.send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor, mobile: false });
  }

  async screenshot(opts = {}) {
    await this.evaluate('new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))');
    const { data } = await this.send('Page.captureScreenshot', { format: 'png', fromSurface: true, ...opts });
    return Buffer.from(data, 'base64');
  }

  /** End the browser we started, and its children, by process id. Other browsers are never touched. */
  kill() {
    this.dead = true;
    if (this.proc.exitCode === null) {
      if (process.platform === 'win32') spawnSync('taskkill', ['/PID', String(this.proc.pid), '/T', '/F'], { stdio: 'ignore' });
      else this.proc.kill('SIGKILL');
    }
    try { this.ws?.close(); } catch { /* already closed */ }
    try { rmSync(this.profile, { recursive: true, force: true, maxRetries: 8, retryDelay: 150 }); } catch { /* temp folder */ }
  }
}

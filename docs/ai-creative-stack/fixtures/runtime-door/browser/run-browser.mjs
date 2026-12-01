#!/usr/bin/env node
// Runs the contract's scenarios in headless Chrome (software WebGL) and writes telemetry. It records and never judges.
//
//   node run-browser.mjs check --log FILE                       syntax check of every module ("build")
//   node run-browser.mjs run --run run-1 --nonce N --build-id B --out DIR [--variants a,b]
//   node run-browser.mjs frames --out DIR                       presentation frames of the blocked_closing scenario
//   node run-browser.mjs external                               SHA-256 and SHA-384 of the CDN modules the page imports
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { dirname, extname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { evaluate, launch, open, screenshot } from '../../lib/cdp.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
const contract = JSON.parse(readFileSync(join(HERE, '..', 'contract', 'contract.json'), 'utf8'));
const [command, ...rest] = process.argv.slice(2);
const option = (name, fallback) => { const i = rest.indexOf(`--${name}`); return i < 0 ? fallback : rest[i + 1]; };
const PAGE_FILES = ['index.html', 'page.mjs', 'door.mjs', 'scene.mjs', 'probe.mjs', 'variants.mjs'];
const CDN = ['https://cdn.jsdelivr.net/npm/three@0.187.0/build/three.module.js', 'https://cdn.jsdelivr.net/npm/three@0.187.0/build/three.core.js'];
const TYPES = { '.html': 'text/html', '.mjs': 'text/javascript', '.json': 'application/json' };

/** Serves this folder and, under /work/, the output folder. Keeps the hash of every file it sends. */
function serve(work) {
  const sent = new Map();
  const server = createServer((req, res) => {
    const path = decodeURIComponent(new URL(req.url, 'http://x').pathname);
    const [base, relative] = path.startsWith('/work/') ? [resolve(work), path.slice(6)] : [HERE, path.slice(1)];
    const file = resolve(base, relative);
    if (!file.startsWith(base) || !existsSync(file)) { res.writeHead(404); return res.end(); }
    const body = readFileSync(file);
    if (base === HERE) sent.set(relative, createHash('sha256').update(body).digest('hex'));
    res.writeHead(200, { 'content-type': TYPES[extname(file)] || 'application/octet-stream', 'cache-control': 'no-store' });
    res.end(body);
  });
  return new Promise((ok) => server.listen(0, '127.0.0.1', () => ok({ server, sent, base: `http://127.0.0.1:${server.address().port}` })));
}

/** Kills the browser without waiting for its profile to be deleted, which takes up to a minute on a busy machine. run.py points TEMP at its work folder. */
function stop(cdp, server) {
  cdp.close().catch(() => {});
  server.close();
  server.closeAllConnections();
}

const write = (path, text) => writeFileSync(path, text, 'utf8');
const call = (cdp, fn, ...args) => evaluate(cdp, `window.door.${fn}(${args.map((a) => JSON.stringify(a)).join(', ')})`);

/** Scenario arrays on one line each: readable in a diff, small on disk. */
function telemetryText(head, scenarios) {
  const body = scenarios.map((s) => `  {"id": "${s.id}", "samples": ${s.samples},\n${['t', 'angle', 'tip_along', 'tip_swing', 'lever', 'doorway_blocked', 'state', 'events']
    .map((k) => `   "${k}": ${JSON.stringify(s[k])}`).join(',\n')}}`).join(',\n');
  return `{\n${Object.entries(head).map(([k, v]) => ` ${JSON.stringify(k)}: ${JSON.stringify(v)}`).join(',\n')},\n "scenarios": [\n${body}\n ]\n}\n`;
}

if (command === 'check') {
  const modules = readdirSync(HERE).filter((f) => f.endsWith('.mjs')).sort();
  let errors = 0;
  const lines = [`node ${process.version} --check`];
  for (const f of modules) {
    const r = spawnSync(process.execPath, ['--check', f], { cwd: HERE, encoding: 'utf8' });
    if (r.status !== 0) errors++;
    lines.push(`${r.status === 0 ? 'ok' : 'FAIL'} ${f}${r.status === 0 ? '' : `\n${r.stderr.replaceAll(HERE, '.')}`}`);
  }
  lines.push(`checked ${modules.length} modules, ${errors} errors`, '');
  write(option('log'), lines.join('\n'));
  console.log(lines.at(-2));
  process.exitCode = errors ? 1 : 0;
} else if (command === 'external') {
  const { server, base } = await serve(HERE);
  const cdp = await launch(undefined, { width: 320, height: 180 });
  try {
    await cdp.send('Page.navigate', { url: `${base}/index.html?harness` });
    await new Promise((r) => setTimeout(r, 1500));
    const list = await evaluate(cdp, `Promise.all(${JSON.stringify(CDN)}.map(async (url) => { const b = await (await fetch(url)).arrayBuffer(); const d = async (n) => new Uint8Array(await crypto.subtle.digest(n, b)); return { url, bytes: b.byteLength, sha256: [...await d('SHA-256')].map((x) => x.toString(16).padStart(2, '0')).join(''), integrity: 'sha384-' + btoa(String.fromCharCode(...await d('SHA-384'))) }; }))`);
    console.log(JSON.stringify(list, null, 1));
  } finally { stop(cdp, server); }
} else if (command === 'run') {
  const out = resolve(option('out'));
  mkdirSync(out, { recursive: true });
  const { server, sent, base } = await serve(out);
  const cdp = await launch(undefined, { width: 320, height: 180, args: ['--disable-threaded-animation'] });
  const log = [`Chrome ${cdp.version}, software WebGL, run ${option('run')}`];
  let failed = false;
  try {
    const variants = option('variants')?.split(',');
    await open(cdp, `${base}/index.html?harness`);
    for (const variant of variants ?? await evaluate(cdp, 'window.door.variants')) {
      sent.clear();
      const started = new Date().toISOString();
      await open(cdp, `${base}/index.html?harness&v=${variant}`);
      const revision = await evaluate(cdp, 'window.door.revision');
      const head = (from) => ({
        schema: 'runtimegate.telemetry/1', implementation: variant, run_id: option('run'), nonce: option('nonce'), build_id: option('build-id'),
        engine: { name: 'three.js', version: `0.${revision}.0` }, environment: { browser: cdp.version, gl: 'SwiftShader', mode: 'headless, rendered every tick' },
        loaded: PAGE_FILES.map((name) => ({ name, sha256: sent.get(name) ?? '' })), started_at: from, finished_at: new Date().toISOString(),
      });
      // Asset check: save the door group, write it to disk, fetch it back and measure the reloaded copy.
      write(join(out, `scene-${variant}.json`), await call(cdp, 'save', variant));
      const measurements = await call(cdp, 'reopen', `${base}/work/scene-${variant}.json`);
      write(join(out, `asset-${variant}.json`), `${JSON.stringify({ ...head(started), representation: 'three.js scene graph, saved as JSON and reloaded', measurements }, null, 1)}\n`);
      const scenarios = [];
      for (const spec of contract.scenarios) scenarios.push(await call(cdp, 'record', variant, spec));
      const { units, states } = contract;
      write(join(out, `telemetry-${variant}.json`), telemetryText({
        ...head(started), units, states,
        sources: { angle: 'panel matrixWorld X axis in the frame basis', tip: 'panel edge point through matrixWorld', lever: 'lever end through matrixWorld', doorway_blocked: 'ray cast, first hit is the panel', state: 'reported by the implementation' },
      }, scenarios));
      const lines = await evaluate(cdp, 'window.__log');
      const text = [`variant ${variant}`, ...lines, `scenarios finished: ${scenarios.length} of ${contract.scenarios.length}`, ''].join('\n');
      write(join(out, `run-${variant}.log`), `${log[0]}\n${text}`);
      console.log(`${variant}: ${scenarios.length} scenarios, ${((Date.parse(new Date().toISOString()) - Date.parse(started)) / 1000).toFixed(1)} s`);
    }
  } catch (e) {
    failed = true;
    console.error(String(e));
  } finally { stop(cdp, server); }
  process.exitCode = failed ? 1 : 0;
} else if (command === 'frames') {
  const out = resolve(option('out'));
  mkdirSync(out, { recursive: true });
  const { server, base } = await serve(out);
  const [width, height] = [1280, 720];
  const cdp = await launch(undefined, { width, height, args: ['--disable-threaded-animation'] });
  try {
    await open(cdp, `${base}/index.html?harness`);
    const spec = contract.scenarios.find((s) => s.id === 'blocked_closing');
    const shots = [[24, 'Closed'], [60, 'Opening'], [108, 'Open'], [150, 'Closing'], [174, 'Touches the obstacle'], [204, 'Reversed, opening again']];
    for (const [i, [tick, title]] of shots.entries()) {
      const o = await call(cdp, 'show', 'threejs', spec, tick, width, height);
      await evaluate(cdp, `(() => { const h = document.getElementById('hud'); h.className = 'on'; h.innerHTML = ${JSON.stringify(`${title}<span>${o.time.toFixed(2)} s</span><span>measured angle ${o.angle.toFixed(1)}&deg;</span><span>doorway ${o.blocked ? 'blocked' : 'clear'}</span>`)}; })()`);
      writeFileSync(join(out, `frame-${i}.png`), await screenshot(cdp));
      console.log(`${title}: ${JSON.stringify({ t: o.time.toFixed(3), angle: o.angle.toFixed(3), state: o.state })}`);
    }
    await open(cdp, `${base}/index.html`);
    await evaluate(cdp, `document.getElementById('press').click()`);
    await new Promise((r) => setTimeout(r, 2500));
    writeFileSync(join(out, 'live.png'), await screenshot(cdp));
  } finally { stop(cdp, server); }
} else {
  console.error('usage: run-browser.mjs check|run|frames|external');
  process.exitCode = 3;
}
process.exit();

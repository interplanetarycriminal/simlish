// The check runner: a pool of Chrome processes, a time limit per study, one record per study.
import { Browser, Timeout, serve } from './chrome.mjs';
import { KIT, checkHash, checkNotices, sha256 } from './catalog.mjs';
import { assemble, hostSpec } from './assemble.mjs';
import { DEEP, deepChecks, judgePreviews } from './deep.mjs';

export const CHECKS = ['hash', 'assembles', 'notices', 'compiles', 'draws', 'finite', 'repeats'];
export const ALL = [...CHECKS, ...DEEP];
/** Derivatives replaced by constants: what is left of a difference has another cause. */
const NO_DERIVATIVES = '$1#define fwidth(x) (abs(x) * 0. + .003)\n#define dFdx(x) ((x) * 0. + .001)\n#define dFdy(x) ((x) * 0. + .001)\n';

/** Not black, not one flat color. Returns [status, detail]. */
export function drawsSomething(px) {
  let n = 0, sum = 0, sq = 0, max = 0;
  for (let i = 0; i < px.length; i += 4) {
    const l = 0.2126 * px[i] + 0.7152 * px[i + 1] + 0.0722 * px[i + 2];
    n++; sum += l; sq += l * l;
    if (l > max) max = l;
  }
  const mean = sum / n, sd = Math.sqrt(Math.max(0, sq / n - mean * mean));
  const detail = `mean ${mean.toFixed(1)}, spread ${sd.toFixed(1)}`;
  if (max < 4) return ['FAIL', `black: ${detail}`];
  if (sd < 1) return ['FAIL', `flat: ${detail}`];
  return ['PASS', detail];
}

/** How many pixels differ and by how much. */
export function difference(a, b) {
  let n = 0, max = 0;
  for (let i = 0; i < a.length; i += 4) {
    const d = Math.max(Math.abs(a[i] - b[i]), Math.abs(a[i + 1] - b[i + 1]), Math.abs(a[i + 2] - b[i + 2]));
    if (d) n++;
    if (d > max) max = d;
  }
  return `${n} of ${a.length / 4} pixels, at most ${max} of 255`;
}

/** Check one study in a page. `makeBrowser` gives a running browser on the host page. */
async function checkOne(lib, s, ctx, opt) {
  const r = { id: s.id, kind: s.kind, checks: {} };
  const put = (k, v) => { r.checks[k] = { status: v[0], detail: v[1] }; };
  const names = opt.deep ? ALL : CHECKS;
  for (const k of names) put(k, ['NOT RUN', '']);
  put('hash', checkHash(lib, s));
  let built;
  try {
    built = assemble(s, { lib, index: opt.index });
    put('assembles', ['PASS', `${Math.round(built.source.length / 1024)} kB`]);
  } catch (e) { put('assembles', ['FAIL', e.message.slice(0, 160)]); return r; }
  put('notices', checkNotices(s, built.source));
  const spec = hostSpec(built);
  r.hosted = built.hosted;
  const left = () => Math.max(1, opt.timeout - (Date.now() - t0));
  const t0 = Date.now();
  try {
    let b = await ctx.browser();
    const l = await b.call('(s) => sk.load(s)', spec, left());
    r.compileMs = Math.round(l.compileMs);
    if (!l.ok) { put('compiles', ['FAIL', l.log.trim().slice(0, 240)]); return r; }
    put('compiles', ['PASS', l.warn ? `warnings: ${l.warn.slice(0, 120)}` : '']);
    const declared = built.uniforms.map((u) => u.name);
    r.unusedUniforms = declared.filter((n) => !l.active.includes(n));
    if (!built.hosted) {
      for (const k of names.slice(4)) put(k, ['N/A', 'compiles, not hosted']);
      return r;
    }
    const size = { w: opt.w, h: opt.h };
    const draw = async () => {
      const d = await (await ctx.browser()).call('(s) => sk.bytes(s)', size, left());
      if (r.firstMs === undefined) r.firstMs = Math.round(d.ms); else r.renderMs = Math.min(r.renderMs ?? Infinity, Math.round(d.ms));
      return Buffer.from(d.data, 'base64');
    };
    const a = await draw();
    put('draws', drawsSomething(a));
    const c = await draw();
    const f = await b.call('(s) => sk.finite(s)', size, left());
    if (!f) put('finite', ['UNKNOWN', 'no float target']);
    else put('finite', f.nan + f.inf ? ['FAIL', `${f.nan} NaN and ${f.inf} Inf pixels of ${opt.w * opt.h}, at ${JSON.stringify(f.where)}`] : ['PASS', `range ${f.min?.toFixed(3)} to ${f.max?.toFixed(3)}`]);
    if (a.equals(c)) {
      await ctx.reload(left());                       // a fresh page: nothing carried over
      b = await ctx.browser();
      await b.call('(s) => sk.load(s)', spec, left());
      const d = await draw();
      put('repeats', a.equals(d) ? ['PASS', `sha256 ${sha256(a).slice(0, 12)}`] : ['FAIL', `a fresh page differs: ${difference(a, d)}`]);
    } else put('repeats', ['FAIL', `two draws differ: ${difference(a, c)}`]);
    if (r.checks.repeats.status === 'FAIL') {         // is it the derivatives?
      await b.call('(s) => sk.load(s)', { ...spec, frag: spec.frag.replace(/^(#version[^\n]*\n)/, NO_DERIVATIVES) }, left());
      const same = (await draw()).equals(await draw());
      r.checks.repeats.detail += same ? '. Repeats exactly once fwidth, dFdx and dFdy are constants, so a derivative is taken where it is undefined' : '. Still differs without derivatives';
      r.derivativesUndefined = same || undefined;
      await b.call('(s) => sk.load(s)', spec, left());
    }
    if (opt.deep) {
      const t1 = Date.now(), room = () => Math.max(1, opt.deepTimeout - (Date.now() - t1));
      const any = async ({ w, h, uniforms }) => Buffer.from((await (await ctx.browser()).call('(s) => sk.bytes(s)', { w, h, uniforms }, room())).data, 'base64');
      await deepChecks({ study: s, built, active: l.active, repeats: r.checks.repeats.status, draw: any, put, record: r, opt, left: room });
    }
  } catch (e) {
    const slow = e instanceof Timeout;
    const first = names.find((k) => r.checks[k].status === 'NOT RUN');
    r.error = slow ? `over ${Math.round((DEEP.includes(first) ? opt.deepTimeout : opt.timeout) / 1000)} s` : e.message.slice(0, 160);
    if (first) put(first, ['UNKNOWN', r.error]);
    await ctx.restart();
  }
  return r;
}

export async function runChecks(lib, studies, opt = {}) {
  opt = { w: 192, h: 108, timeout: 40000, deepTimeout: 120000, loopMs: 60000, workers: 6, host: '/kit/host/host.html', deadline: Infinity, rivals: (s) => (opt.index || []).filter((x) => x.collection === s.collection && x.id !== s.id), ...opt };
  const names = opt.deep ? ALL : CHECKS;
  const server = await serve({ '/kit/': KIT, ...opt.mounts });
  const queue = [...studies], results = [];
  let env = null;
  const worker = async () => {
    let browser = null;
    const ctx = {
      async browser() {
        if (!browser || browser.dead) { browser = await Browser.launch({ width: 320, height: 240 }); await browser.open(server.url + opt.host); env ??= { chrome: browser.version, ...(await browser.evaluate('sk.env()')) }; }
        return browser;
      },
      reload: (ms) => browser.open(`${server.url}${opt.host}?fresh=${Date.now()}`, 'window.__ready === true', ms),
      async restart() { browser?.kill(); browser = null; },
    };
    while (queue.length && Date.now() < opt.deadline) {
      const s = queue.shift();
      const r = await checkOne(lib, s, ctx, opt).catch((e) => ({ id: s.id, kind: s.kind, checks: {}, error: e.message.slice(0, 160) }));
      results.push(r);
      opt.onResult?.(r, results.length, studies.length);
    }
    await ctx.restart();
  };
  await Promise.all(Array.from({ length: Math.min(opt.workers, studies.length) }, worker));
  await server.close();
  for (const s of queue) results.push({ id: s.id, kind: s.kind, checks: Object.fromEntries(names.map((k) => [k, { status: 'NOT RUN', detail: 'out of time' }])) });
  results.sort((a, b) => (a.id < b.id ? -1 : 1));
  const previews = opt.deep ? judgePreviews(results) : null;
  return { env, results, previews, counts: count(results, names) };
}

export function count(results, names = CHECKS) {
  const out = {};
  for (const k of names) {
    out[k] = { PASS: 0, FAIL: 0, UNKNOWN: 0, 'N/A': 0, 'NOT RUN': 0 };
    for (const r of results) out[k][r.checks[k]?.status || 'NOT RUN']++;
  }
  return out;
}

/** 0 pass, 1 a check failed, 2 something unknown or not run. */
export function verdict(counts) {
  const n = (s) => Object.values(counts).reduce((a, c) => a + c[s], 0);
  return n('FAIL') ? 1 : n('UNKNOWN') + n('NOT RUN') ? 2 : 0;
}

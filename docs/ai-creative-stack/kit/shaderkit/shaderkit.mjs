#!/usr/bin/env node
// shaderkit: index, assemble, render and check the vendored GLSL Studies library.
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { Browser, serve } from './lib/chrome.mjs';
import { KIT, buildIndex, find, openLibrary } from './lib/catalog.mjs';
import { assemble, hostSpec, indexDocument, loadHosts } from './lib/assemble.mjs';
import { ALL, CHECKS, runChecks, verdict } from './lib/check.mjs';
import { png } from './lib/png.mjs';

const [cmd, ...rest] = process.argv.slice(2);
const args = { _: [], set: {} };
for (let i = 0; i < rest.length; i++) {
  const a = rest[i];
  if (!a.startsWith('--')) args._.push(a);
  else if (a === '--set') { const [k, v] = rest[++i].split('='); args.set[k] = v.includes(',') ? v.split(',').map(Number) : Number(v); }
  else args[a.slice(2)] = rest[i + 1] === undefined || rest[i + 1].startsWith('--') ? true : rest[++i];
}
const out = (p) => { const f = p || join(KIT, 'out', 'x'); mkdirSync(dirname(f), { recursive: true }); return f; };
const OPTIONAL = ['selftest', 'bake', 'three', 'film', 'gallery', 'wind', 'thumbs'];
const usage = `shaderkit index | assemble <id> [--out f] | render <id> [--t s] [--open 0..1] [--size 640x360] [--set name=value] [--out f.png]
          | sheet [--size 160x90] | check [id|collection|all] [--workers 6] [--timeout ms] [--minutes m] [--deep] [--previews dir] [--merge] | notices
          | selftest | bake | three | film | gallery | wind (when lib/<name>.mjs is present)`;

/** Valid JSON with one study per line: small, and readable in a diff. */
function document_(top, lines, key = 'results') {
  return JSON.stringify({ ...top, [key]: [] }, null, 1).replace(`"${key}": []`, () => `"${key}": [\n${lines.join(',\n')}\n]`) + '\n';
}

function pick(index, what) {
  if (!what || what === 'all') return index;
  const c = index.filter((s) => s.collection === what);
  return c.length ? c : [find(index, what)];
}

async function withHost(fn) {
  const server = await serve({ '/kit/': KIT });
  const b = await Browser.launch();
  try { await b.open(`${server.url}/kit/host/host.html`); return await fn(b, server); } finally { b.kill(); await server.close(); }
}

async function main() {
  const lib = openLibrary(), index = buildIndex(lib);
  await loadHosts();
  if (cmd === 'index') {
    const { list, ...top } = indexDocument(lib, index);
    const text = document_(top, list.map((x) => JSON.stringify(x)), 'list');
    writeFileSync(out(join(KIT, 'out', 'index.json')), text);
    console.log(`${index.length} studies, ${JSON.stringify(top.kinds)}, ${top.withMain} with main(), ${Math.round(text.length / 1024)} kB`);
    return 0;
  }
  if (cmd === 'notices') {
    for (const s of index) if (s.codeNotListed.length || s.listedNotFound.length || !s.credit) console.log(s.id, s.credit ? '' : '[no credit entry]', s.codeNotListed.length ? `in code, not listed: ${s.codeNotListed}` : '', s.listedNotFound.length ? `listed, not found by pattern: ${s.listedNotFound}` : '');
    return 0;
  }
  if (cmd === 'assemble') {
    const text = assemble(find(index, args._[0]), { lib, index }).source;
    if (args.out) writeFileSync(out(args.out), text); else process.stdout.write(text);
    return 0;
  }
  if (cmd === 'render') {
    const s = find(index, args._[0]);
    const built = assemble(s, { lib, index });
    if (!built.hosted) { console.error(`${s.id} is a function module: compiles, not hosted`); return 3; }
    const [w, h] = (args.size || '640x360').split('x').map(Number);
    const uniforms = { ...built.defaults, ...args.set };
    if (args.t !== undefined) uniforms.uTime = Number(args.t);
    if (args.open !== undefined) uniforms.uOpen = Number(args.open);
    const ms = Number(args.timeout || 120000);
    const file = out(args.out || `${s.id.replace('/', '-')}.png`);
    await withHost(async (b) => {
      const l = await b.call('(s) => sk.load(s)', hostSpec(built, uniforms), ms);
      if (!l.ok) throw new Error(l.log);
      const r = await b.call('(s) => sk.bytes(s)', { w, h }, ms);
      writeFileSync(file, png(Buffer.from(r.data, 'base64'), w, h));
      console.log(`${s.id} ${w}x${h} in ${Math.round(r.ms)} ms`);
    });
    return 0;
  }
  if (cmd === 'sheet') return (await import('./lib/sheet.mjs')).sheet(lib, index, args);
  if (cmd === 'check') {
    const studies = args._.length > 1 ? args._.flatMap((x) => pick(index, x)) : pick(index, args._[0]);
    const deadline = args.minutes ? Date.now() + Number(args.minutes) * 60000 : Infinity;
    const t0 = Date.now();
    const names = args.deep ? ALL : CHECKS;
    const rep = await runChecks(lib, studies, { index, deep: !!args.deep, previews: args.previews || process.env.GLSL_PREVIEWS || null, deepTimeout: Number(args['deep-timeout'] || 120000), workers: Number(args.workers || 6), timeout: Number(args.timeout || 40000), deadline,
      onResult: (r, n, all) => { const bad = names.filter((k) => ['FAIL', 'UNKNOWN'].includes(r.checks[k]?.status) && r.checks[k].detail !== 'not judged'); if (bad.length || n % 25 === 0) console.log(`${n}/${all} ${r.id} ${bad.map((k) => `${k} ${r.checks[k].status}: ${r.checks[k].detail}`).join('; ')}`); } });
    const full = studies.length === index.length;
    const doc = { date: new Date().toISOString().slice(0, 10), commit: lib.pin.commit, env: rep.env, size: '192x108', seconds: Math.round((Date.now() - t0) / 1000), previews: rep.previews || undefined, counts: rep.counts, exit: verdict(rep.counts) };
    const lines = rep.results.map((r) => JSON.stringify({ id: r.id, hosted: r.hosted, firstMs: r.firstMs, renderMs: r.renderMs, unusedUniforms: r.unusedUniforms?.length ? r.unusedUniforms : undefined, timeUnused: r.timeUnused, period: r.period, framing: r.framing, preview: r.preview, derivativesUndefined: r.derivativesUndefined,
      checks: Object.fromEntries(names.map((k) => { const c = r.checks[k] || { status: 'UNKNOWN', detail: r.error }; return [k, c.detail && (c.status !== 'PASS' || ['repeats', 'moves', 'loop', 'aspect'].includes(k)) ? `${c.status}: ${c.detail}` : c.status]; })) }));
    const text = document_(doc, lines);
    if (args.merge) {                                // replace these studies in the recorded run
      const file = join(KIT, 'out', 'check-all.json'), old = JSON.parse(readFileSync(file, 'utf8'));
      const fresh = new Map(lines.map((x) => JSON.parse(x)).map((r) => [r.id, r]));
      old.results = old.results.map((r) => fresh.get(r.id) || r);
      for (const k of Object.keys(old.counts)) { old.counts[k] = { PASS: 0, FAIL: 0, UNKNOWN: 0, 'N/A': 0, 'NOT RUN': 0 }; for (const r of old.results) old.counts[k][(r.checks[k] || 'NOT RUN').split(':')[0]]++; }
      old.exit = verdict(old.counts);
      old.rerun = [...new Set([...(old.rerun || []), ...fresh.keys()])].sort();
      const { results, ...top } = old;
      writeFileSync(file, document_(top, results.map((r) => JSON.stringify(r))));
      console.log(JSON.stringify(old.counts, null, 1));
      return old.exit;
    }
    if (full) writeFileSync(out(join(KIT, 'out', 'check-all.json')), text); else if (args.json) writeFileSync(out(args.json), text);
    console.log(JSON.stringify(rep.counts, null, 1));
    return doc.exit;
  }
  // Optional parts drop in as lib/<command>.mjs and export main(args, context) (run or the command's own name also work).
  // args._ holds plain arguments and args.<name> the options. They return an exit code.
  if (OPTIONAL.includes(cmd)) {
    const file = join(KIT, 'lib', `${cmd}.mjs`);
    if (!existsSync(file)) { console.error(`${cmd} is not part of this copy (lib/${cmd}.mjs is missing)`); return 3; }
    const mod = await import(`./lib/${cmd}.mjs`);
    return (await (mod.main || mod.run || mod[cmd])(args, { lib, index, KIT, assemble, hostSpec, find })) ?? 0;
  }
  console.error(usage);
  return 3;
}
main().then((c) => process.exit(c), (e) => { console.error(e.message); process.exit(3); });

#!/usr/bin/env node
// tunepanel CLI: freeze, validate and diff parameter presets, and write a live-tuning page.
//   node tunepanel.mjs freeze <spec.json> <values.json> [--out preset.json] [--meta key=value ...]
//   node tunepanel.mjs validate <spec.json> <preset.json> [--json]
//   node tunepanel.mjs diff <presetA.json> <presetB.json> [--json]
//   node tunepanel.mjs panel <spec.json> --page <scene.html[?query]> [--out page.html] [--global sceneParams] [--render sceneRender] [--title T]
// Node 22+, no npm dependencies.
import { existsSync, readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { dirname, join, relative, resolve, basename, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { freeze, validate, diffPresets, verifySha, serialise, checkSpec, canonical, normalise, PresetError } from './preset.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
const USAGE = `usage:
  tunepanel freeze <spec.json> <values.json> [--out preset.json] [--meta key=value ...]
  tunepanel validate <spec.json> <preset.json> [--json]
  tunepanel diff <presetA.json> <presetB.json> [--json]
  tunepanel panel <spec.json> --page <scene.html[?query]> [--out page.html] [--global sceneParams] [--render sceneRender] [--title T]`;

function parseArgs(argv) {
  const pos = []; const opt = { meta: [] };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--json') opt.json = true;
    else if (a === '--meta') opt.meta.push(argv[++i]);
    else if (a.startsWith('--')) opt[a.slice(2)] = argv[++i];
    else pos.push(a);
  }
  return { pos, opt };
}
const readJson = (p) => {
  if (!p || !existsSync(p)) throw new Error(`file not found: ${p}`);
  try { return JSON.parse(readFileSync(p, 'utf8')); } catch (e) { throw new Error(`${p} is not valid JSON: ${e.message}`); }
};
const urlPath = (from, to) => { const r = relative(from, to).split(sep).join('/'); return r.startsWith('.') ? r : `./${r}`; };
const metaValue = (s) => { try { return JSON.parse(s); } catch { return s; } };

async function main(argv) {
  const [cmd, ...rest] = argv;
  const { pos, opt } = parseArgs(rest);
  if (cmd === 'freeze') {
    if (pos.length < 2) throw new Error(USAGE);
    const spec = readJson(pos[0]); const values = readJson(pos[1]);
    const meta = {};
    for (const kv of opt.meta) { const at = kv.indexOf('='); if (at < 1) throw new Error(`--meta needs key=value, got ${kv}`); meta[kv.slice(0, at)] = metaValue(kv.slice(at + 1)); }
    const preset = await freeze(spec, values, meta);
    const { adjusted } = normalise(spec, values);
    for (const a of adjusted) console.error(`adjusted ${a.key}: ${canonical(a.from)} -> ${canonical(a.to)}`);
    const text = serialise(preset);
    if (opt.out) { mkdirSync(dirname(resolve(opt.out)), { recursive: true }); writeFileSync(opt.out, text); console.log(`froze ${Object.keys(preset.values).length} values -> ${opt.out}  sha256 ${preset.sha256}`); }
    else process.stdout.write(text);
    return 0;
  }
  if (cmd === 'validate') {
    if (pos.length < 2) throw new Error(USAGE);
    const r = await validate(readJson(pos[0]), readJson(pos[1]));
    if (opt.json) console.log(JSON.stringify(r, null, 2));
    else if (r.ok) console.log(`valid: ${pos[1]} matches spec ${r.spec_hash.slice(0, 12)}`);
    else { console.log(`invalid: ${pos[1]}`); for (const e of r.errors) console.log(`  ${e.code}${e.key ? ` ${e.key}` : ''}: ${e.message}`); }
    return r.ok ? 0 : 1;
  }
  if (cmd === 'diff') {
    if (pos.length < 2) throw new Error(USAGE);
    const a = readJson(pos[0]); const b = readJson(pos[1]);
    const d = diffPresets(a, b);
    d.integrity = { a: await verifySha(a), b: await verifySha(b) };
    if (opt.json) console.log(JSON.stringify(d, null, 2));
    else {
      if (!d.same_spec) console.log('note: the presets were frozen against different specs');
      for (const side of ['a', 'b']) if (!d.integrity[side]) console.log(`note: ${side === 'a' ? pos[0] : pos[1]} fails its sha256 check`);
      if (d.meta_changed) console.log('meta differs');
      if (!d.changes.length) console.log('values identical');
      for (const c of d.changes) console.log(`${c.kind.padEnd(8)} ${c.key}: ${c.kind === 'added' ? '' : canonical(c.from)}${c.kind === 'changed' ? ' -> ' : ''}${c.kind === 'removed' ? '' : canonical(c.to)}`);
    }
    return d.changes.length ? 1 : 0;
  }
  if (cmd === 'panel') {
    if (pos.length < 1 || !opt.page) throw new Error(USAGE);
    const spec = readJson(pos[0]);
    const problems = checkSpec(spec);
    if (problems.length) throw new Error(`invalid spec: ${problems.join('; ')}`);
    const [pagePath, query = ''] = opt.page.split('?');
    const scene = resolve(pagePath);
    if (!existsSync(scene)) throw new Error(`scene page not found: ${pagePath}`);
    const out = resolve(opt.out || join(dirname(scene), `${basename(scene).replace(/\.html?$/i, '')}.tune.html`));
    mkdirSync(dirname(out), { recursive: true });
    const page = panelPage({
      spec, title: opt.title || spec.title || 'Tune',
      sceneUrl: urlPath(dirname(out), scene) + (query ? `?${query}` : ''),
      moduleUrl: urlPath(dirname(out), join(HERE, 'tunepanel.js')),
      globalName: opt.global || 'sceneParams', renderName: opt.render || 'sceneRender',
    });
    writeFileSync(out, page);
    console.log(`wrote ${out}\nserve a folder that contains both the page and ${join(HERE, 'tunepanel.js')}, then open the page over http`);
    return 0;
  }
  console.log(USAGE);
  return cmd ? 2 : 0;
}

// The live-tuning page: the scene in a full-window iframe, the pane floating over it, bound to the
// scene's own parameter object (window[globalName]) and calling window[renderName]() on every change.
export function panelPage({ spec, title, sceneUrl, moduleUrl, globalName, renderName }) {
  const js = (v) => JSON.stringify(v).replace(/</g, '\\u003c');
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Tune: ${esc(title)}</title>
<style>
  html, body { margin: 0; height: 100%; background: #111; }
  #scene { display: block; width: 100%; height: 100%; border: 0; }
  #wait { position: fixed; left: 12px; bottom: 12px; font: 12px system-ui, sans-serif; color: #eee; }
</style>
</head>
<body>
<iframe id="scene" src="${esc(sceneUrl)}" title="${esc(title)} scene"></iframe>
<p id="wait" role="status">Waiting for the scene to expose window.${esc(globalName)}</p>
<script type="module">
import { mount } from ${js(moduleUrl)};
const spec = ${js(spec)};
const frame = document.getElementById('scene');
const params = await new Promise((ok, fail) => {
  const t0 = performance.now();
  const tick = () => {
    let p = null;
    try { p = frame.contentWindow && frame.contentWindow[${js(globalName)}]; } catch (e) { return fail(new Error('the scene page must be same-origin with this page')); }
    if (p && typeof p === 'object') return ok(p);
    if (performance.now() - t0 > 15000) return fail(new Error('the scene never exposed window.' + ${js(globalName)}));
    setTimeout(tick, 50);
  };
  tick();
});
document.getElementById('wait').remove();
const render = () => { const fn = frame.contentWindow[${js(renderName)}]; if (typeof fn === 'function') fn(); };
const pane = mount(document.body, spec, { object: params, float: true, title: ${js(title)}, presetTools: true });
pane.on('change', render);
render();
window.pane = pane;
window.__ready = true;
</script>
</body>
</html>
`;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main(process.argv.slice(2)).then((code) => process.exit(code), (e) => {
    if (e instanceof PresetError) { console.error(e.message); for (const x of e.errors) console.error(`  ${x.code}${x.key ? ` ${x.key}` : ''}: ${x.message}`); }
    else console.error(e.message);
    process.exit(2);
  });
}

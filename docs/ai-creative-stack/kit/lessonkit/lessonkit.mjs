#!/usr/bin/env node
// lessonkit: model-first interactive lessons, and the checker that makes them prove it.
//
//   node lessonkit.mjs validate <lesson>                        the lesson file and the model, no browser
//   node lessonkit.mjs check <lesson> [--report out.json] [--only clock,layout] [--seed 7]
//                                                               validate, then everything in headless Chrome
//   node lessonkit.mjs film <lesson> [--out film.mp4] [--fps 30] [--size 1280x720] [--from 0] [--seconds N] [--crf 18]
//                                                               film through kit/framecap, with frames compared to live seeks
//   node lessonkit.mjs stills <lesson> [--out dir]              every stage at 390 and 1280 px
//   node lessonkit.mjs pack <lesson> [--out lesson.html]        one self-contained page
//   node lessonkit.mjs serve <lesson> [--port 8123]             open it in a browser
//
// <lesson> is a folder with lesson.json, model.mjs, view.mjs and index.html.
// Exit codes: 0 pass, 1 fail, 2 needs review (a required check is UNKNOWN), 3 bad input.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { BadInput, Report, loadLesson, validateLesson, checkModel } from './lib/lesson.mjs';
import { Page, serveLesson } from './lib/page.mjs';
import { lessonDriver } from './lib/driver.mjs';
import { checkBrowser } from './lib/browsercheck.mjs';

/** Validate and check the model only. */
export async function validate(dir, options = {}) {
  const loaded = await loadLesson(dir, options);
  const report = new Report();
  if (validateLesson(loaded, report, { modelSource: options.modelText, viewSource: options.viewText })) await checkModel(loaded, report);
  return { report, loaded };
}

/** The full check. `page` may be shared between calls. `patches` change served files (tests plant defects with it). */
export async function check(dir, { page = null, patches = {}, only = null, seed = 7, states, modelText, viewText, skipModel = false } = {}) {
  const loaded = await loadLesson(dir, { modelText });
  const report = new Report();
  const ok = validateLesson(loaded, report, { modelSource: modelText, viewSource: viewText });
  if (ok && !skipModel) await checkModel(loaded, report);
  if (ok) {
    const own = page ? null : await Page.start();
    try { await checkBrowser({ dir, driver: lessonDriver(loaded.lesson, loaded.model), checks: loaded.checks, patches, page: page || own, report, only, seed, states }); } finally { await own?.close(); }
  }
  return report;
}

export function print(report, log = console.log) {
  let group = '';
  for (const r of report.results) {
    if (r.group !== group) log(`\n${(group = r.group)}`);
    log(`  ${r.status.padEnd(7)} ${r.name}${r.detail ? `  (${r.detail})` : ''}`);
  }
  const c = report.counts;
  log(`\n${c.PASS} pass, ${c.FAIL} fail, ${c.UNKNOWN} unknown, ${c['N/A']} n/a`);
}

function parse(argv) {
  const o = { _: [] };
  for (let i = 0; i < argv.length; i++) {
    const m = /^--(.+)$/.exec(argv[i]);
    if (!m) o._.push(argv[i]);
    else { if (i + 1 >= argv.length) throw new BadInput(`--${m[1]} needs a value`); o[m[1]] = argv[++i]; }
  }
  return o;
}

async function main() {
  const [command, ...rest] = process.argv.slice(2);
  const o = parse(rest);
  const commands = ['validate', 'check', 'film', 'stills', 'pack', 'serve'];
  if (!commands.includes(command) || !o._[0]) {
    const text = readFileSync(new URL(import.meta.url)).toString().split('\n').slice(1);
    console.log(text.slice(0, text.findIndex((l) => !l.startsWith('//'))).map((l) => l.replace(/^\/\/ ?/, '')).join('\n'));
    return command === 'help' ? 0 : 3;
  }
  const dir = resolve(o._[0]);
  if (command === 'validate' || command === 'check') {
    const report = command === 'validate' ? (await validate(dir)).report : await check(dir, { only: o.only ? o.only.split(',') : null, seed: Number(o.seed || 7) });
    print(report);
    if (o.report) { mkdirSync(dirname(resolve(o.report)), { recursive: true }); writeFileSync(resolve(o.report), JSON.stringify({ lesson: (await loadLesson(dir)).lesson.id, counts: report.counts, results: report.results }, null, 2) + '\n'); }
    return report.exit;
  }
  if (command === 'film') {
    const { film } = await import('./lib/film.mjs');
    const r = await film(dir, { out: resolve(o.out || 'film.mp4'), fps: Number(o.fps || 30), size: o.size || '1280x720', seconds: o.seconds ? Number(o.seconds) : undefined, crf: Number(o.crf || 18) });
    for (const c of r.checks) console.log(`${c.pass ? 'PASS' : 'FAIL'}  ${c.name}  (${c.detail})`);
    return r.pass ? 0 : 1;
  }
  if (command === 'stills') {
    const { lesson, model } = await loadLesson(dir);
    const out = resolve(o.out || 'stills');
    mkdirSync(out, { recursive: true });
    const server = await serveLesson(dir), page = await Page.start(), driver = lessonDriver(lesson, model);
    try {
      for (const [w, h] of [[390, 844], [1280, 860]]) {
        await page.size(w, h);
        await driver.open(page, server.url);
        const stages = await page.run('window.__scene.stages');
        for (const s of stages) { await driver.setTime(page, (s.gate ?? s.start) + 1.2); writeFileSync(join(out, `${lesson.id}-${w}-${s.id}.png`), await page.full()); }
      }
    } finally { await page.close(); await server.close(); }
    return 0;
  }
  if (command === 'pack') {
    const { pack } = await import('./lib/pack.mjs');
    const file = resolve(o.out || 'lesson.html');
    mkdirSync(dirname(file), { recursive: true });
    const html = await pack(dir);
    writeFileSync(file, html);
    console.log(`${file} (${Math.round(html.length / 1024)} KB)`);
    return 0;
  }
  const server = await serveLesson(dir, {}, Number(o.port || 0));
  console.log(server.url);
  return new Promise(() => {});
}

if (process.argv[1] && pathToFileURL(resolve(process.argv[1])).href === import.meta.url) {
  main().then((code) => process.exit(code)).catch((e) => { console.error(e instanceof BadInput ? `Bad input: ${e.message}` : e.stack); process.exit(3); });
}

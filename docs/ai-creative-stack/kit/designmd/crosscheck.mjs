// One-off cross-check: lint the test fixtures with the official CLI (pinned) and with ours, and record both in crosscheck.json.
// This is the only script in kit/designmd that uses the network (npm registry, through npx). Run test.mjs first, then:
//   node kit/designmd/crosscheck.mjs              (runs the official CLI once and compares)
//   node kit/designmd/crosscheck.mjs --compare    (recomputes the comparison from the saved crosscheck.json, offline)
// test.mjs copies crosscheck.json into out/result.json when it exists.
import { spawnSync } from 'node:child_process';
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { lint } from './designmd.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
const OUT = join(HERE, 'out');
const PKG = '@google/design.md@0.4.0';
const SAVED = join(HERE, 'crosscheck.json');
const compareOnly = process.argv.includes('--compare');
const rec = compareOnly ? JSON.parse(readFileSync(SAVED, 'utf8')) : { date: new Date().toISOString().slice(0, 10), package: PKG, command: `npx -y -p ${PKG} designmd lint <file>`, runs: {} };

for (const name of compareOnly ? [] : ['clean', 'broken']) {
  const file = join('fixtures', `${name}.md`);
  if (!existsSync(join(OUT, file))) { rec.runs[name] = { error: 'fixture missing; run test.mjs first' }; continue; }
  const r = spawnSync(`npx -y -p ${PKG} designmd lint ${file.split('\\').join('/')}`, { cwd: OUT, encoding: 'utf8', shell: true, timeout: 300000 });
  const ours = lint(readFileSync(join(OUT, file), 'utf8'));
  const run = { exit: r.status, ours: { summary: ours.summary, findings: ours.findings.filter((f) => f.severity !== 'info').map(({ severity, rule, path }) => ({ severity, rule, path })) } };
  try {
    const j = JSON.parse(r.stdout.slice(r.stdout.indexOf('{')));
    run.upstream = { summary: j.summary, findings: (j.findings || []).map(({ severity, path, message }) => ({ severity, path, message })) };
  } catch {
    run.error = `could not read upstream output: ${(r.error?.message || r.stderr || r.stdout || '').slice(-600)}`;
  }
  rec.runs[name] = run;
  console.log(name, run.upstream ? JSON.stringify(run.upstream.summary) : run.error, 'ours', JSON.stringify(ours.summary));
}
// Comparison: an upstream finding agrees with one of ours when it is about the same thing (its message matches the rule's meaning)
// and its path equals ours or is the token or component our path sits in. Path alone is not enough: upstream flags a whole
// group it does not know (motion) and orphaned colours, which would otherwise look like agreement.
const MEANS = { 'broken-ref': /does not resolve/i, 'circular-ref': /circular|cycle/i, 'invalid-color': /not a valid colou?r/i, 'contrast-ratio': /contrast ratio/i,
  'section-order': /out of order/i, 'unknown-key': /did you mean/i, 'near-duplicate-color': /similar|near-duplicate|indistinguishable/i, 'invalid-duration': /duration/i,
  'motion-duration-range': /duration/i, 'reduced-motion': /reduced.motion/i, 'off-scale-spacing': /scale|grid|base unit/i, 'type-scale': /scale|larger|order/i,
  'missing-section': /missing|section/i, 'invalid-material': /material|roughness/i };
for (const [name, run] of Object.entries(rec.runs)) {
  if (!run.upstream) continue;
  const up = run.upstream.findings.filter((f) => f.severity !== 'info');
  const near = (a, b) => !!a && !!b && (a === b || b.startsWith(a + '.') || a.startsWith(b + '.'));
  const same = (o, u) => (MEANS[o.rule] || /^$/).test(u.message) && (o.rule === 'section-order' || near(u.path, o.path));
  run.comparison = {
    bothFlag: run.ours.findings.filter((o) => up.some((u) => same(o, u))).map((o) => `${o.rule}@${o.path} (upstream ${up.find((u) => same(o, u)).severity})`),
    onlyOurs: run.ours.findings.filter((o) => !up.some((u) => same(o, u))).map((o) => `${o.rule}@${o.path}`),
    onlyUpstream: up.filter((u) => !run.ours.findings.some((o) => same(o, u))).map((u) => `${u.severity}@${u.path}: ${u.message}`),
  };
  console.log(name, JSON.stringify(run.comparison, null, 1));
}
writeFileSync(SAVED, JSON.stringify(rec, null, 2));
console.log('wrote crosscheck.json');

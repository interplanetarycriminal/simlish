// Test of shaderkit: a synthetic library with clean studies and planted defects. Each defect names,
// before anything runs, the one check that must catch it. Then the real library is checked by counts
// that were taken from the pinned files another way.
import { mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { KIT, LIBRARY, NOTICES, assemble, buildIndex, checkHash, checkNotices, openLibrary, sha256 } from './lib/catalog.mjs';
import { CHECKS, drawsSomething, runChecks, verdict, count } from './lib/check.mjs';
import { runUpstreamChecks } from './lib/selftest.mjs';
import { spawnSync } from 'node:child_process';

const results = [];
const t = (name, pass, detail = '') => { results.push({ name, pass: !!pass, detail: String(detail).slice(0, 220) }); console.log(`${pass ? 'ok  ' : 'FAIL'} ${name} ${detail}`); };

const top = '#version 300 es\nprecision highp float;\nuniform vec2 uResolution;\nuniform float uTime;\nout vec4 fragColor;\n';
const picture = 'vec2 p = (gl_FragCoord.xy - 0.5 * uResolution) / min(uResolution.x, uResolution.y); float d = length(p) - 0.3; vec3 c = mix(vec3(0.9, 0.5, 0.2), vec3(0.1, 0.15, 0.2), smoothstep(-0.02, 0.02, d));';
const S = {
  // clean
  '01_disc': { src: `${top}void main() { ${picture} fragColor = vec4(c, 1.0); }` },
  '02_timed': { src: `${top}void main() { ${picture} fragColor = vec4(c * (0.6 + 0.4 * sin(uTime)), 1.0); }` },
  '03_hash_named': { src: `${top}float hash(vec2 v) { vec3 q = fract(vec3(v.xyx) * vec3(.1031, .1030, .0973)); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }\nvoid main() { ${picture} fragColor = vec4(c * (0.7 + 0.3 * hash(gl_FragCoord.xy)), 1.0); }` },
  // planted: the check that must catch it
  '11_syntax': { src: `${top}void main() { ${picture} fragColor = vec4(c, 1.0) }`, must: 'compiles' },
  '12_black': { src: `${top}void main() { fragColor = vec4(0.0, 0.0, 0.0, 1.0); }`, must: 'draws' },
  '13_flat': { src: `${top}void main() { fragColor = vec4(0.4, 0.5, 0.6, 1.0); }`, must: 'draws' },
  '14_nan': { src: `${top}void main() { ${picture} c.g += (p.x > 0.4) ? sqrt(-abs(p.y) - uResolution.x) : 0.0; fragColor = vec4(c, 1.0); }`, must: 'finite' },
  '15_altered': { src: `${top}void main() { ${picture} fragColor = vec4(c, 1.0); }`, must: 'hash', alter: true },
  '16_hang': { src: `${top}void main() { ${picture} float s = 0.0; for (int i = 0; i < 2000000000; i++) { s = fract(sin(s * 12.9898 + c.x + float(i)) * 43758.5); if (s > 2.0) break; } fragColor = vec4(c * s, 1.0); }`, must: 'draws', status: 'UNKNOWN' },
};

function fixture(dir) {
  mkdirSync(join(dir, 'upstream/animal/lib'), { recursive: true });
  const files = {};
  for (const [k, v] of Object.entries(S)) {
    const f = `animal/lib/${k}.glsl`;
    files[f] = { bytes: v.src.length, sha256: sha256(Buffer.from(v.src)) };
    writeFileSync(join(dir, 'upstream', f), v.alter ? v.src.replace('0.3', '0.4') : v.src);
  }
  writeFileSync(join(dir, 'upstream/credit.md'), Object.keys(S).map((k) => `#### Shader \`animal-lib-${k.replace(/_/g, '-')}\`\n`).join(''));
  writeFileSync(join(dir, 'PIN.json'), JSON.stringify({ repository: 'synthetic', commit: '0'.repeat(40), commit_date: '2026-11-30T00:00:00Z', license: 'MIT', copyright: 'Copyright (c) 2026 Test', files }));
}

const dir = mkdtempSync(join(tmpdir(), 'shaderkit-test-'));
try {
  fixture(dir);
  const lib = openLibrary(dir), idx = buildIndex(lib);
  const run = await runChecks(lib, idx, { workers: 3, timeout: 40000 });
  for (const [k, v] of Object.entries(S)) {
    const r = run.results.find((x) => x.id === `animal/${k}`);
    const line = CHECKS.map((c) => `${c} ${r.checks[c].status}`).join(', ');
    if (!v.must) t(`clean ${k} passes every check`, CHECKS.every((c) => r.checks[c].status === 'PASS'), line);
    else {
      const want = v.status || 'FAIL', first = CHECKS.find((c) => r.checks[c].status !== 'PASS');
      t(`planted ${k} is caught by ${v.must} as ${want}`, r.checks[v.must].status === want && first === v.must, line);
    }
  }
  t('a hung study does not stop the others', run.results.length === Object.keys(S).length && run.results.every((r) => r.checks.hash.status !== 'NOT RUN'));
  t('exit code is 1 when something fails', verdict(run.counts) === 1);
  t('exit code is 2, not 0, when something did not run', verdict(count([{ checks: Object.fromEntries(CHECKS.map((c, i) => [c, { status: i ? 'PASS' : 'NOT RUN' }])) }])) === 2);

  // A host with its own randomness, and one with a wall clock. Both must be caught by `repeats`.
  const clean = [idx.find((s) => s.id === 'animal/02_timed')];
  const bad = (line) => `<!doctype html><canvas id="c"></canvas><script type="module">
    import { install } from '/kit/host/host.js'; install(document.getElementById('c'));
    const draw = window.sk.bytes; window.sk.bytes = (o) => draw({ ...o, uniforms: { ...o.uniforms, uTime: ${line} } });</script>`;
  for (const [name, line] of [['unseeded randomness', 'Math.random() * 9'], ['a wall clock', 'performance.now() / 300']]) {
    const page = join(dir, `${name.split(' ').pop()}.html`);
    writeFileSync(page, bad(line));
    const r = await runChecks(lib, clean, { workers: 1, timeout: 40000, mounts: { '/bad/': dir }, host: `/bad/${name.split(' ').pop()}.html` });
    t(`a host with ${name} is caught by repeats`, r.results[0].checks.repeats.status === 'FAIL' && r.results[0].checks.draws.status === 'PASS', r.results[0].checks.repeats.detail);
  }

  // Notices: strip the header line from a correct assembly.
  const h = idx.find((s) => s.id === 'animal/03_hash_named'), text = assemble(lib, h);
  t('a hash found in code gets its notice', h.notices.includes('hoskins-hash') && checkNotices(h, text)[0] === 'PASS');
  t('a missing notice is caught', checkNotices(h, text.replace(NOTICES['hoskins-hash'].title, 'someone'))[0] === 'FAIL');
  t('a notice is still required when the index forgets it', checkNotices({ ...h, notices: [] }, text.replace(NOTICES['hoskins-hash'].title, ''))[0] === 'FAIL');

  // The pixel measure, against pixels made by hand.
  const px = (f) => { const a = Buffer.alloc(64 * 4); for (let i = 0; i < 64; i++) { const v = f(i); a.set([v, v, v, 255], i * 4); } return a; };
  t('drawsSomething: black, flat and a ramp', drawsSomething(px(() => 0))[0] === 'FAIL' && drawsSomething(px(() => 128))[0] === 'FAIL' && drawsSomething(px((i) => i * 4))[0] === 'PASS');

  // The slower checks. Expectations are closed-form: the period is written in the shader's own numbers, the
  // previews are drawn here by a second implementation of the same picture in JavaScript.
  const deepDir = join(dir, 'deep');
  const min = 'vec2 p = (gl_FragCoord.xy - 0.5 * uResolution) / min(uResolution.x, uResolution.y);';
  const blob = (px, extra) => `${top}void main() { ${px} float d = length(p - vec2(-0.08, 0.05)) - 0.26; float e = max(abs(p.x - 0.22), abs(p.y + 0.16)) - 0.11; vec3 c = mix(vec3(0.85, 0.35, 0.15), vec3(0.12, 0.2, 0.3), smoothstep(-0.01, 0.01, d)); c = mix(vec3(0.95, 0.9, 0.5), c, smoothstep(-0.01, 0.01, e)); ${extra} fragColor = vec4(c, 1.0); }`;
  const D = {
    '01_period3': blob(min, 'c *= 0.7 + 0.3 * sin(6.2831853 * uTime / 3.0);'),
    '02_period_between': blob(min, 'c *= 0.7 + 0.3 * sin(1.7 * uTime);'),
    '03_two_rates': blob(min, 'c *= 0.6 + 0.2 * sin(uTime * 2.0) + 0.2 * sin(uTime * 2.0 * 1.41421356);'),
    '04_unused_time': blob(min, ''),
    '05_stretched': blob('vec2 p = gl_FragCoord.xy / uResolution - 0.5; p.x *= 4.0 / 3.0;', ''),
    '06_height_rule': blob('vec2 p = (gl_FragCoord.xy - 0.5 * uResolution) / uResolution.y;', ''),
    '08_hidden_time': blob(min, 'c *= 1.0 + 0.0 * uTime;'),
  };
  mkdirSync(join(deepDir, 'upstream/wear/lib'), { recursive: true });
  const files = {};
  for (const [k, src] of Object.entries(D)) { files[`wear/lib/${k}.glsl`] = { sha256: sha256(Buffer.from(src)) }; writeFileSync(join(deepDir, `upstream/wear/lib/${k}.glsl`), src); }
  writeFileSync(join(deepDir, 'PIN.json'), JSON.stringify({ repository: 'synthetic', commit: '1'.repeat(40), commit_date: '2026-11-30T00:00:00Z', license: 'MIT', copyright: 'Copyright (c) 2026 Test', files }));
  // Previews: 01 right, 02 belongs to another picture (swapped), 04 right but with another exposure.
  const pv = join(dir, 'previews');
  mkdirSync(join(pv, 'wear'), { recursive: true });
  const ss = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
  const jpeg = (name, f) => {
    const W = 480, H = 360, raw = Buffer.alloc(W * H * 3);
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) f((x + 0.5 - W / 2) / H, (H / 2 - y - 0.5) / H).forEach((v, c) => { raw[(y * W + x) * 3 + c] = Math.max(0, Math.min(255, Math.round(v * 255))); });
    const r = spawnSync('ffmpeg', ['-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', `${W}x${H}`, '-i', '-', '-q:v', '3', join(pv, 'wear', `${name}.jpg`)], { input: raw });
    if (r.status !== 0) throw new Error('ffmpeg failed');
  };
  const scene = (gain) => (x, y) => {
    const d = Math.hypot(x + 0.08, y - 0.05) - 0.26, e = Math.max(Math.abs(x - 0.22), Math.abs(y + 0.16)) - 0.11, a = ss(-0.01, 0.01, d), b = ss(-0.01, 0.01, e);
    return [0, 1, 2].map((i) => { const c = [0.85, 0.35, 0.15][i] * (1 - a) + [0.12, 0.2, 0.3][i] * a; return gain * ([0.95, 0.9, 0.5][i] * (1 - b) + c * b); });
  };
  const other = (x, y) => [0.5 + 0.4 * Math.sin(14 * x + 9 * y), 0.5 + 0.4 * Math.sin(11 * y), 0.3];
  jpeg('01_period3', scene(0.7)); jpeg('02_period_between', other); jpeg('04_unused_time', scene(1)); jpeg('05_stretched', (x, y) => [0.2 + 0.6 * (x * x + y * y), 0.4, 0.5 + 0.5 * Math.cos(20 * x)]);
  const lib2 = openLibrary(deepDir), idx2 = buildIndex(lib2);
  const deep = await runChecks(lib2, idx2, { workers: 4, timeout: 60000, deepTimeout: 240000, loopMs: 200000, deep: true, previews: pv, index: idx2, rivals: (s) => idx2.filter((x) => ['wear/02_period_between', 'wear/05_stretched'].includes(x.id) && x.id !== s.id) });
  const get = (k) => deep.results.find((r) => r.id === `wear/${k}`), st = (k, c) => get(k).checks[c];
  t('period 3 s is found', Math.abs(get('01_period3').period - 3) < 0.01 && st('01_period3', 'loop').status === 'PASS', st('01_period3', 'loop').detail);
  t('a period between sample times is found (2 pi / 1.7 = 3.696)', Math.abs(get('02_period_between').period - 2 * Math.PI / 1.7) < 0.01, st('02_period_between', 'loop').detail);
  t('two rates with an irrational ratio are not called periodic', get('03_two_rates').period === null, st('03_two_rates', 'loop').detail);
  t('moving studies move and seek', ['01_period3', '02_period_between', '03_two_rates'].every((k) => st(k, 'moves').status === 'PASS' && st(k, 'seek').status === 'PASS'));
  t('time that is declared and unused is reported, not passed', get('04_unused_time').timeUnused === true && st('04_unused_time', 'moves').status === 'N/A');
  t('time that is read and changes nothing is not a pass', ['UNKNOWN', 'N/A'].includes(st('08_hidden_time', 'moves').status), st('08_hidden_time', 'moves').detail);
  t('a stretched picture fails aspect', st('05_stretched', 'aspect').status === 'FAIL', st('05_stretched', 'aspect').detail);
  t('short-side framing passes aspect and keeps the subject at 9:16', st('04_unused_time', 'aspect').status === 'PASS' && get('04_unused_time').framing['9:16'] === 'kept', JSON.stringify(get('04_unused_time').framing));
  t('height framing passes and reports the cut at 9:16', st('06_height_rule', 'aspect').status === 'PASS' && get('06_height_rule').framing['9:16'] === 'cut', JSON.stringify(get('06_height_rule').framing));
  t('its own preview is recognized', st('01_period3', 'preview').status === 'PASS' && st('04_unused_time', 'preview').status === 'PASS', `${st('01_period3', 'preview').detail}`);
  t('a swapped preview is not', st('02_period_between', 'preview').status === 'UNKNOWN' && get('02_period_between').preview.score < deep.previews.bar + 0.01, `${JSON.stringify(get('02_period_between').preview)} bar ${deep.previews.bar}`);

  // A host whose clock only runs forward: equal times repeat, earlier times do not come back.
  writeFileSync(join(dir, 'stepped.html'), `<!doctype html><canvas id="c"></canvas><script type="module">
    import { install } from '/kit/host/host.js'; install(document.getElementById('c'));
    let now = 0; const draw = window.sk.bytes; window.sk.bytes = (o) => { const u = { ...o.uniforms }; if ('uTime' in u) { now = Math.max(now, u.uTime); u.uTime = now; } return draw({ ...o, uniforms: u }); };</script>`);
  const step = await runChecks(lib2, idx2.filter((s) => s.id === 'wear/02_period_between'), { workers: 1, timeout: 60000, deepTimeout: 240000, deep: true, loopMs: 0, mounts: { '/bad/': dir }, host: '/bad/stepped.html' });
  t('a stepped clock is caught by seek and not by repeats', step.results[0].checks.seek.status === 'FAIL' && step.results[0].checks.repeats.status === 'PASS', step.results[0].checks.seek.detail);
  t('no previews folder means UNKNOWN', step.results[0].checks.preview.status === 'UNKNOWN');
} finally { rmSync(dir, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); }

// The real library, with counts derived straight from the folder listing and the raw bytes.
{
  const lib = openLibrary(), idx = buildIndex(lib);
  let files = 0, mains = 0, noCredit = 0;
  const credit = readFileSync(join(LIBRARY, 'upstream/credit.md'), 'utf8');
  for (const c of readdirSync(join(LIBRARY, 'upstream'))) {
    let list = [];
    try { list = readdirSync(join(LIBRARY, 'upstream', c, 'lib')); } catch { continue; }
    for (const f of list.filter((x) => /^\d\d_/.test(x) && !x.startsWith('00_'))) {
      const s = readFileSync(join(LIBRARY, 'upstream', c, 'lib', f), 'utf8');
      files++; if (/void\s+main\s*\(/.test(s)) mains++;
      if (!credit.includes('`' + `${c}-lib-${f.slice(0, -5).replace(/_/g, '-')}` + '`')) noCredit++;
    }
  }
  t('index holds every numbered file', idx.length === files && files === 327, files);
  t('230 files have main(), 97 do not', mains === 230 && idx.filter((s) => s.hasMain).length === 230 && idx.filter((s) => s.kind !== 'standalone').length === 97);
  t('studies without a credit entry agree with credit.md', idx.filter((s) => !s.credit).length === noCredit, noCredit);
  t('every file of every recipe matches PIN.json', idx.every((s) => checkHash(lib, s)[0] === 'PASS'));
  t('every assembly names author, commit, license and its notices', idx.every((s) => { const a = assemble(lib, s); return a.startsWith('#version 300 es') && a.includes('Gokay Aydogan') && a.includes(lib.pin.commit) && a.includes('MIT License') && checkNotices(s, a)[0] === 'PASS'; }));
  const twenty = ['terrain/02', 'fur/04', 'animal/03', 'ceramics/01'].map((p) => idx.find((s) => s.id.startsWith(p)));
  t('four hand-read studies carry the notices that were read by eye', JSON.stringify(twenty.map((s) => [s.notices.includes('hill-aces'), s.notices.includes('quilez-ellipsoid'), s.notices.includes('hoskins-hash')])) === JSON.stringify([[true, false, true], [false, false, true], [false, false, false], [false, false, true]]));
  const sub = [idx.find((s) => s.id.startsWith('construction/01')), idx.find((s) => s.id.startsWith('volumes/05')), idx.find((s) => s.kind === 'module')];
  const r = await runChecks(lib, sub, { workers: 2, timeout: 40000 });
  t('real subset: one standalone, one volume, one module', verdict(r.counts) === 0, r.results.map((x) => `${x.id} ${CHECKS.map((c) => x.checks[c].status).join('/')}`).join('; '));
}

// Upstream's own numerical checks, on this backend, with upstream's negative control.
{
  const out = await runUpstreamChecks(openLibrary());
  t('upstream checks: 12, none fails, 11 or more are strictly clean, the negative control is caught', out.length === 13 && out.every((c) => c.status !== 'FAIL') && out.filter((c) => c.status === 'PASS').length >= 12, out.filter((c) => c.status !== 'PASS').map((c) => `${c.name} ${c.detail}`).join('; '));
}

// The recorded run, if it has the slower checks: periods against the numbers in the sources.
{
  const doc = JSON.parse(readFileSync(join(KIT, 'out', 'check-all.json'), 'utf8'));
  const of = (p) => doc.results.find((r) => r.id.startsWith(p))?.period;
  if (doc.counts.loop) {
    const want = { 'leaves/01': 5, 'volumes/24': 2 * Math.PI / 5, 'liquids/01': 1 / 0.112, 'minerals/11': 2 * Math.PI / 0.91 };
    t('recorded periods match the sources (5 documented, 2 pi / 5, 1 / 0.112, 2 pi / 0.91)', Object.entries(want).every(([k, v]) => Math.abs(of(k) - v) < 0.01), Object.keys(want).map((k) => `${k} ${of(k)}`).join(', '));
  }
  t('the recorded run covers all 327 and agrees with its own counts', doc.results.length === 327 && Object.entries(doc.counts).every(([k, c]) => Object.entries(c).every(([s, n]) => doc.results.filter((r) => (r.checks[k] || 'NOT RUN').split(':')[0] === s).length === n)));
  t('the index covers all 327 under 400 kB and every study has a recipe in the pin', (() => { const raw = readFileSync(join(KIT, 'out', 'index.json')); const i = JSON.parse(raw); return i.list.length === 327 && raw.length < 400 * 1024 && i.list.every((x) => x.recipe.length && x.recipe.every((f) => f in openLibrary().pin.files)); })());
}

const pass = results.every((r) => r.pass);
mkdirSync(join(KIT, 'out'), { recursive: true });
writeFileSync(join(KIT, 'out', 'result.json'), JSON.stringify({ pass, checks: results }, null, 1) + '\n');
console.log(`${results.filter((r) => r.pass).length} of ${results.length} passed`);
process.exit(pass ? 0 : 1);

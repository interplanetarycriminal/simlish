// Test for designmd: writes a clean DESIGN.md, a broken one with planted problems and a v2 of the clean one, then checks
// lint, diff, every export (CSS and Three.js in headless Chrome, Blender headless if found) and the from-tokens round trip.
// Run: node kit/designmd/test.mjs
import { spawnSync } from 'node:child_process';
import { mkdirSync, readFileSync, writeFileSync, rmSync, readdirSync, statSync, existsSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import * as D from './designmd.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
const OUT = join(HERE, 'out');
const FIX = join(OUT, 'fixtures');
rmSync(OUT, { recursive: true, force: true });
mkdirSync(FIX, { recursive: true });
const { launch, evaluate, open, serve, screenshot } = await import(pathToFileURL(join(HERE, '..', '..', 'fixtures', 'lib', 'cdp.mjs')).href);

// ---------------------------------------------------------------- fixtures
const CLEAN = `---
version: alpha
name: Harbour
description: A calm, legible system for a coastal research archive.
colors:
  primary: "#1D6A84"        # deep harbour teal, the one action colour
  on-primary: "#FFFFFF"
  secondary: "rgb(60 74 71)"
  on-secondary: "#FFFFFF"
  tertiary: "hsl(18 65% 42%)"
  on-tertiary: white
  neutral: "#F2F4F1"
  ink: "#17201E"
  accent: "oklch(70% 0.12 160)"
  surface:
    raised: "#FFFFFF"
    sunken: "#DDE3DC"
typography:
  display:
    fontFamily: "Fraunces, Georgia, serif"
    fontSize: 3rem
    fontWeight: 700
    lineHeight: 1.1
    letterSpacing: -0.02em
  h1: { fontFamily: "Fraunces, Georgia, serif", fontSize: 2.25rem, fontWeight: 700, lineHeight: 1.2 }
  h2: { fontFamily: "Fraunces, Georgia, serif", fontSize: 1.75rem, fontWeight: 600, lineHeight: 1.25 }
  h3: { fontFamily: "Fraunces, Georgia, serif", fontSize: 1.375rem, fontWeight: 600, lineHeight: 1.3 }
  body-lg: { fontFamily: "Inter, system-ui, sans-serif", fontSize: 1.125rem, fontWeight: 400, lineHeight: 1.6 }
  body-md: { fontFamily: "Inter, system-ui, sans-serif", fontSize: 1rem, fontWeight: 400, lineHeight: 24px }
  body-sm: { fontFamily: "Inter, system-ui, sans-serif", fontSize: 0.875rem, fontWeight: 400, lineHeight: 1.5 }
  label-md:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: 0.875rem
    fontWeight: 600
    lineHeight: 1.4
    letterSpacing: 0.01em
rounded:
  sm: 4px
  md: 8px
  lg: 16px
  full: 9999px
spacing:
  xs: 4px
  sm: 8px
  md: 12px
  base: 16px
  lg: 24px
  xl: 32px
  2xl: 48px
motion:
  quick:
    duration: 120ms
    timingFunction: ease-out
  standard:
    duration: 240ms
    timingFunction: "cubic-bezier(0.2, 0, 0, 1)"
  emphasised:
    duration: 400ms
    delay: 40ms
    timingFunction: "cubic-bezier(0.3, 0, 0.1, 1)"
  settle: "cubic-bezier(0.34, 1.56, 0.64, 1)"
  pause: 600ms
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
    typography: "{typography.label-md}"
    rounded: "{rounded.md}"
    padding: 8px 16px
  button-primary-hover:
    backgroundColor: "#17566B"
  button-tertiary:
    backgroundColor: "{colors.tertiary}"
    textColor: "{colors.on-tertiary}"
    rounded: "{rounded.md}"
    padding: "{spacing.sm}"
  card:
    backgroundColor: "{colors.surface.raised}"
    textColor: "{colors.ink}"
    rounded: "{rounded.lg}"
    padding: "{spacing.lg}"
  chip:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.ink}"
    rounded: "{rounded.full}"
    padding: 4px 12px
  page:
    backgroundColor: "{colors.neutral}"
    textColor: "{colors.ink}"
---

# Harbour

## Overview

Quiet and exact, like a tide table. Teal carries every action; everything else steps back so the archive's photographs lead.

## Colors

- **Primary (#1D6A84):** harbour teal, used only for the one main action on a screen.
- **Ink (#17201E):** body text on the neutral page.
- **Accent:** sea-glass green for chips and the 3D rim light.

## Typography

Fraunces for display and headings, Inter for body and labels. Headings fall by about 1.25 per level.

## Layout

A 4 px base unit with a 12-column grid and a 1200 px maximum width.

## Elevation & Depth

Depth comes from surface tone (raised, sunken) rather than shadows.

## Shapes

Small radii on controls, 16 px on cards, full pills for chips.

## Motion & Micro-interaction

Short, decisive motion: quick for state changes, standard for surfaces, emphasised for page-level moves.
Under prefers-reduced-motion every duration drops to 0 ms and nothing moves on its own.

## Voice & Content Strategy

Plain, specific, unhurried. Australian English.

## Components

Buttons, cards, chips and the page surface are defined in the tokens above.

## Do's and Don'ts

- Do keep teal for the one main action.
- Don't put body text on the accent green.

## Materials (3D)

Product renders reuse the palette. The extension groups below are read by kit/designmd's three and blender exports.

\`\`\`yaml
materials:
  default:
    roughness: 0.55
    metalness: 0
  primary:            # lacquered teal
    roughness: 0.35
    clearcoat: 0.6
    clearcoatRoughness: 0.15
  accent:
    roughness: 0.3
    metalness: 1
  glow:
    color: "{colors.tertiary}"
    emissive: "{colors.tertiary}"
    emissiveIntensity: 2.5
\`\`\`

## Lighting (3D)

\`\`\`yaml
lighting:
  key: { temperature: 5600K, intensity: 3, azimuth: 40deg, elevation: 35deg }
  fill: { temperature: 7500K, intensity: 0.8, azimuth: -55deg, elevation: 10deg }
  rim: { color: "{colors.accent}", intensity: 2, azimuth: 170deg, elevation: 45deg }
\`\`\`
`;

// v2: exactly one token added, removed and modified in different groups, one component changed, one prose section changed.
const V2 = CLEAN
  .replace('  ink: "#17201E"\n', '  ink: "#17201E"\n  info: "#2F5FA8"\n')
  .replace('  full: 9999px\n', '')
  .replace('    rounded: "{rounded.full}"\n', '    rounded: "{rounded.lg}"\n')
  .replace('  2xl: 48px', '  2xl: 64px')
  .replace('    duration: 240ms', '    duration: 200ms')
  .replace('    padding: "{spacing.lg}"', '    padding: "{spacing.xl}"')
  .replace('Quiet and exact, like a tide table.', 'Quiet, exact and warm, like a well-kept tide table.');
const V2_EXPECT = { colors: { added: ['info'], removed: [], modified: [] }, rounded: { added: [], removed: ['full'], modified: [] }, spacing: { added: [], removed: [], modified: ['2xl'] },
  motion: { added: [], removed: [], modified: ['standard'] }, components: { added: [], removed: [], modified: ['card', 'chip'] }, typography: { added: [], removed: [], modified: [] } };

const BROKEN = `---
version: alpha
name: Harbour (broken)
colors:
  primary: "#1D6A84"
  primary-alt: "#1E6B85"
  on-primary: "#FFFFFF"
  caution: "#777777"
  ink: #17201E
  neutral: "#F2F4F1"
  loop-a: "{colors.loop-b}"
  loop-b: "{colors.loop-a}"
colours:
  brand: "#FF0000"
typography:
  h1: { fontFamily: "Fraunces, serif", fontSize: 2.25rem, fontWeight: 700 }
  h2: { fontFamily: "Fraunces, serif", fontSize: 1.75rem, fontWeight: 600 }
  h3: { fontFamily: "Fraunces, serif", fontSize: 2rem, fontWeight: 600 }
  body-md: { fontFamily: "Inter, sans-serif", fontSize: 1rem, fontWeight: 400, lineHeight: 1.5 }
rounded:
  sm: 4px
  md: 8px
spacing:
  xs: 4px
  sm: 8px
  md: 16px
  lg: 24px
  xl: 32px
  odd: 13px
motion:
  quick:
    duration: fast
    timingFunction: ease-out
  slow:
    duration: 2500ms
    timingFunction: ease-in-out
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
    padding: 8px 16px
  button-caution:
    backgroundColor: "{colors.caution}"
    textColor: "{colors.on-primary}"
  button-secondary:
    backgroundColor: "{colors.brand-blue}"
    textColor: "{colors.on-primary}"
  card:
    backgroundColor: "{colors.neutral}"
    textColor: "{colors.ink}"
materials:
  primary:
    roughness: 1.4
---

## Overview

A copy of Harbour with problems planted for the linter.

## Colors

Teal, a caution grey and an ink that YAML swallowed.

## Shapes

Small radii.

## Motion & Micro-interaction

Quick and slow transitions.

## Components

Buttons and a card.

## Layout

A spacing scale with one stray value.
`;
// Planted problems: [severity, rule, path]. The broken file must produce exactly these errors and warnings.
const PLANTED = [
  ['error', 'broken-ref', 'components.button-secondary.backgroundColor'],
  ['error', 'circular-ref', 'colors.loop-a'],
  ['error', 'circular-ref', 'colors.loop-b'],
  ['error', 'contrast-ratio', 'components.button-caution'],
  ['error', 'invalid-duration', 'motion.quick.duration'],
  ['error', 'invalid-color', 'colors.ink'],
  ['error', 'invalid-material', 'materials.primary.roughness'],
  ['warning', 'off-scale-spacing', 'spacing.odd'],
  ['warning', 'near-duplicate-color', 'colors.primary-alt'],
  ['warning', 'motion-duration-range', 'motion.slow.duration'],
  ['warning', 'type-scale', 'typography.h3'],
  ['warning', 'reduced-motion', 'motion'],
  ['warning', 'missing-section', 'sections.Typography'],
  ['warning', 'unknown-key', 'colours'],
  ['warning', 'section-order', 'sections.Layout'],
];

writeFileSync(join(FIX, 'clean.md'), CLEAN);
writeFileSync(join(FIX, 'broken.md'), BROKEN);
writeFileSync(join(FIX, 'clean-v2.md'), V2);

const checks = [];
const check = (name, ok, detail = '') => { checks.push({ name, ok: !!ok, detail: String(detail) }); console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail !== '' ? '  -- ' + detail : ''}`); };
const cli = (...args) => { const r = spawnSync(process.execPath, ['designmd.mjs', ...args], { cwd: HERE, encoding: 'utf8' }); if (r.error) throw r.error; return r; };
const result = { tool: 'designmd' };

try {
  // ------------------------------------------------------------ unit: colour maths, YAML subset
  const g = D.srgbToLinear(128 / 255);
  check('sRGB to linear: #808080 -> 0.2158605', Math.abs(g - 0.2158605) < 1e-6, g.toFixed(7));
  // The standard's two pieces meet with a gap of about 3e-8 at 0.04045, so the inverse is exact only to 1e-7 there.
  const inv = Math.max(...[0.01, 0.04045, 0.2, 0.5, 0.9].map((v) => Math.abs(D.linearToSrgb(D.srgbToLinear(v)) - v)));
  check('sRGB to linear: 0 -> 0, 1 -> 1, and linear to sRGB inverts it (1e-7)', D.srgbToLinear(0) === 0 && Math.abs(D.srgbToLinear(1) - 1) < 1e-12 && inv < 1e-7, `max inverse error ${inv.toExponential(2)}`);
  const de = D.ciede2000([50, 2.6772, -79.7751], [50, 0, -82.7485]);
  const de2 = D.ciede2000([50, 2.5, 0], [56, -27, -3]); // Sharma et al. pairs 1 and 21 (expected 2.0425 and 31.9030)
  check('CIEDE2000 matches published test pairs', Math.abs(de - 2.0425) < 1e-4 && Math.abs(de2 - 31.903) < 1e-3, `${de.toFixed(4)}, ${de2.toFixed(4)}`);
  const red = D.parseColor('oklch(62.796% 0.25768 29.2339)');
  check('oklch red converts to sRGB (1, 0, 0)', red.srgb.every((v, i) => Math.abs(v - [1, 0, 0][i]) < 2e-3), red.srgb.map((v) => v.toFixed(4)).join(','));
  check('WCAG ratio: white on #777777 is 4.48:1', Math.abs(D.contrastRatio([1, 1, 1], D.parseColor('#777').srgb) - 4.4776) < 1e-3, D.contrastRatio([1, 1, 1], D.parseColor('#777').srgb).toFixed(4));
  const k65 = D.kelvinToLinear(6500), k30 = D.kelvinToLinear(3000), k100 = D.kelvinToLinear(10000);
  check('colour temperature: 6500K near white, 3000K warm, 10000K cool', Math.max(...k65) - Math.min(...k65) < 0.12 && k30[0] === 1 && k30[2] < 0.5 && k100[2] === 1 && k100[0] < 0.9, `6500K ${k65.map((v) => v.toFixed(3))}; 3000K ${k30.map((v) => v.toFixed(3))}`);
  const y = D.parseYaml(`a: 1  # comment\nb: "x # not a comment"\nc:\n  - one\n  - k: v\n    k2: [1, "two", {x: 3}]\nd: |\n  line 1\n  line 2\ne: 'it''s'\nf: #fff\na: 2\n`);
  check('YAML subset: comments, quotes, lists of maps, flow, block scalar, duplicate key', y.value.a === 1 && y.value.b === 'x # not a comment' && y.value.c[0] === 'one' && y.value.c[1].k2[2].x === 3 && y.value.d === 'line 1\nline 2\n' && y.value.e === "it's" && y.value.f === null && y.errors.some((e) => /duplicate key "a"/.test(e.message)), JSON.stringify(y.value).slice(0, 120));
  const bz = D.cubicBezier(0.25, 0.1, 0.25, 1);
  check('cubic Bezier evaluator: endpoints and CSS ease at 0.5', bz(0) === 0 && bz(1) === 1 && Math.abs(bz(0.5) - 0.8024033877399112) < 1e-6, bz(0.5).toFixed(7));

  // ------------------------------------------------------------ lint
  const lintCli = (name) => { const r = cli('lint', `out/fixtures/${name}.md`, '--out', `out/lint-${name}.json`); return { code: r.status, report: JSON.parse(readFileSync(join(OUT, `lint-${name}.json`), 'utf8')), stdout: r.stdout.trim() }; };
  const LC = lintCli('clean'), LB = lintCli('broken');
  console.log('clean:', LC.stdout); console.log('broken:', LB.stdout);
  const problems = (rep) => rep.findings.filter((f) => f.severity !== 'info');
  check('clean: zero errors and zero warnings', LC.report.summary.errors === 0 && LC.report.summary.warnings === 0, problems(LC.report).map((f) => `${f.rule}@${f.path}`).join(', ') || JSON.stringify(LC.report.summary));
  check('clean: exit code 0', LC.code === 0, LC.code);
  check('clean: all 6 component contrast pairs and 3 on-colour pairs measured and passing', LC.report.metrics.contrast.length === 9 && LC.report.metrics.contrast.every((c) => c.pass), LC.report.metrics.contrast.map((c) => `${c.path.replace(/^(components|colors)\./, '')} ${c.ratio}`).join(', '));
  check('clean: spacing base unit inferred as 4px', LC.report.metrics.spacingBase === 4, LC.report.metrics.spacingBase);
  const got = new Set(problems(LB.report).map((f) => `${f.severity}|${f.rule}|${f.path}`));
  for (const [sev, rule, path] of PLANTED) check(`broken: ${rule} at ${path}`, got.has(`${sev}|${rule}|${path}`), LB.report.findings.find((f) => f.rule === rule && f.path === path)?.message || 'not found');
  const extra = [...got].filter((k) => !PLANTED.some((p) => p.join('|') === k));
  check('broken: no errors or warnings beyond the planted ones', extra.length === 0, extra.join(', ') || `${got.size} findings, all planted`);
  const cf = LB.report.findings.find((f) => f.rule === 'contrast-ratio');
  check('broken: contrast finding carries the ratio 4.48', cf && cf.value === 4.48, cf?.message);
  check('broken: exit code 1', LB.code === 1, LB.code);
  // The format's own small example (the Heritage file in the upstream README, tokens only) parses with no errors.
  const HERITAGE = '---\nname: Heritage\ncolors:\n  primary: "#1A1C1E"\n  secondary: "#6C7278"\n  tertiary: "#B8422E"\n  neutral: "#F7F5F2"\ntypography:\n  h1:\n    fontFamily: Public Sans\n    fontSize: 3rem\n  body-md:\n    fontFamily: Public Sans\n    fontSize: 1rem\n  label-caps:\n    fontFamily: Space Grotesk\n    fontSize: 0.75rem\nrounded:\n  sm: 4px\n  md: 8px\nspacing:\n  sm: 8px\n  md: 16px\n---\n\n## Overview\n\nArchitectural Minimalism.\n\n## Colors\n\nHigh-contrast neutrals.\n';
  const LH = D.lint(HERITAGE);
  check('spec example (Heritage) lints with zero errors; 4 colours, 3 type styles read', LH.summary.errors === 0 && LH.metrics.tokens.colors === 4 && LH.metrics.tokens.typography === 3, JSON.stringify(LH.summary));
  const dup = D.lint('---\nname: Dup\ncolors:\n  primary: "#000000"\n---\n\n## Colors\n\n```yaml\ncolors:\n  secondary: "#ffffff"\n```\n');
  check('a top-level key defined in front matter and again in a yaml block is an error (spec rule)', dup.findings.some((f) => f.rule === 'duplicate-key' && f.path === 'colors' && f.severity === 'error'), dup.findings.find((f) => f.rule === 'duplicate-key')?.message);
  result.lint = { clean: LC.report.summary, broken: LB.report.summary, contrast: LC.report.metrics.contrast, brokenFindings: problems(LB.report).map(({ severity, rule, path, value }) => ({ severity, rule, path, value })) };

  // ------------------------------------------------------------ diff
  const dr = cli('diff', 'out/fixtures/clean.md', 'out/fixtures/clean-v2.md', '--out', 'out/diff-v2.json');
  const DF = JSON.parse(readFileSync(join(OUT, 'diff-v2.json'), 'utf8'));
  const tokOk = Object.entries(V2_EXPECT).every(([gname, e]) => JSON.stringify(DF.tokens[gname]) === JSON.stringify(e));
  const otherEmpty = Object.entries(DF.tokens).filter(([gname]) => !V2_EXPECT[gname]).every(([, v]) => !v.added.length && !v.removed.length && !v.modified.length);
  check('diff v2: token changes are exactly the planted ones', tokOk && otherEmpty, JSON.stringify(DF.tokens));
  check('diff v2: prose change only in Overview', JSON.stringify(DF.prose) === JSON.stringify({ added: [], removed: [], changed: ['Overview'] }), JSON.stringify(DF.prose));
  check('diff v2: no regression, exit 0', DF.regression === false && dr.status === 0, `${JSON.stringify(DF.findings.delta)}, exit ${dr.status}`);
  const db = cli('diff', 'out/fixtures/clean.md', 'out/fixtures/broken.md', '--out', 'out/diff-broken.json');
  const DB = JSON.parse(readFileSync(join(OUT, 'diff-broken.json'), 'utf8'));
  check('diff clean -> broken: regression flagged, exit 1', DB.regression === true && db.status === 1, JSON.stringify(DB.findings.delta));
  result.diff = { v2: { tokens: DF.tokens, prose: DF.prose, regression: DF.regression }, broken: DB.findings };

  // ------------------------------------------------------------ exports
  mkdirSync(join(OUT, 'exports'), { recursive: true });
  const ex = (fmt, out) => { const r = cli('export', 'out/fixtures/clean.md', '--format', fmt, '--out', out); if (r.status !== 0) throw new Error(`export ${fmt}: ${r.stderr}`); return r; };
  ex('css', 'out/exports/design.css'); ex('tailwind3', 'out/exports/tailwind.theme.json'); ex('tailwind4', 'out/exports/theme.css');
  ex('dtcg', 'out/exports/tokens.json'); ex('three', 'out/exports/three'); ex('blender', 'out/exports/design_blender.py'); ex('gsap', 'out/exports/motion.mjs');
  const badFmt = cli('export', 'out/fixtures/clean.md', '--format', 'sketch');
  check('export: unknown format exits 1', badFmt.status === 1, badFmt.status);
  const model = D.buildModel(CLEAN);
  const tw3 = JSON.parse(readFileSync(join(OUT, 'exports', 'tailwind.theme.json'), 'utf8')).theme.extend;
  check('tailwind3: theme.extend has colours, nested surface, font sizes, spacing and easings', tw3.colors.primary === '#1D6A84' && tw3.colors.surface.raised === '#FFFFFF' && tw3.fontSize.h1[0] === '2.25rem' && tw3.spacing['2xl'] === '48px' && tw3.transitionTimingFunction.standard === 'cubic-bezier(0.2, 0, 0, 1)', Object.keys(tw3).join(', '));
  const tw4 = readFileSync(join(OUT, 'exports', 'theme.css'), 'utf8');
  check('tailwind4: @theme block with v4 namespaces', /@theme \{/.test(tw4) && ['--color-primary: #1D6A84;', '--font-h1: Fraunces, Georgia, serif;', '--text-h1: 2.25rem;', '--text-display--letter-spacing: -0.02em;', '--radius-md: 8px;', '--spacing-lg: 24px;', '--ease-standard: cubic-bezier(0.2, 0, 0, 1);'].every((n) => tw4.includes(n)));
  const DT = JSON.parse(readFileSync(join(OUT, 'exports', 'tokens.json'), 'utf8'));
  const bad = [];
  const walk = (node, type, path) => { for (const [k, v] of Object.entries(node)) { if (k.startsWith('$')) continue; const t = v.$type || type; if (v.$value !== undefined) { if (!t) bad.push(path.concat(k).join('.')); } else walk(v, t, path.concat(k)); } };
  walk(DT, undefined, []);
  check('dtcg: every token has $value and a $type', bad.length === 0, bad.join(','));
  check('dtcg: tokenextract shape (colour objects, { value, unit } dimensions and durations, cubicBezier arrays)', DT.color.primary.$value.hex === '#1d6a84' && DT.color.primary.$value.colorSpace === 'srgb' && DT.color.surface.raised.$value.hex === '#ffffff' && DT.space.lg.$value.value === 24 && DT.space.lg.$value.unit === 'px' && DT.duration.pause.$value.value === 600 && JSON.stringify(DT.easing.settle.$value) === '[0.34,1.56,0.64,1]' && DT.transition.emphasised.$value.delay.value === 40 && DT.typography['label-md'].$value.letterSpacing.unit === 'px');

  // ------------------------------------------------------------ headless Chrome: CSS custom properties, colours, Three.js, easing
  const vars = D.cssVariables(model);
  const byName = new Map(vars.map((v) => [v.name, v.value]));
  const want = (v) => { let x = v.value; for (let i = 0; i < 5; i++) { const m = x.match(/^var\((--[\w-]+)\)$/); if (!m) break; x = byName.get(m[1]); } return x; };
  const EXPECT = {
    vars: vars.map((v) => ({ name: v.name, want: want(v) })),
    colors: model.colors.map((c) => ({ name: c.name, prop: `--color-${c.name.replace(/\./g, '-')}`, hex: c.hex, rgb255: c.srgb.map((v) => Math.round(v * 255)) })),
    named: D.NAMED_COLORS,
    easings: model.motion.filter((m) => m.bezier).map((m) => [m.name, `cubic-bezier(${m.bezier.join(', ')})`]),
  };
  const spot = { '--color-primary': '#1D6A84', '--spacing-lg': '24px', '--rounded-full': '9999px', '--component-button-primary-background-color': '#1D6A84', '--component-card-padding': '24px', '--motion-standard-easing': 'cubic-bezier(0.2, 0, 0, 1)', '--motion-emphasised-delay': '40ms', '--typography-display-letter-spacing': '-0.02em' };
  writeFileSync(join(OUT, 'page.html'), `<!doctype html><html lang="en"><head><meta charset="utf-8"><title>designmd export check</title>
<link rel="stylesheet" href="exports/design.css">
<script type="importmap">{"imports":{"three":"https://cdn.jsdelivr.net/npm/three@0.187.0/build/three.module.js","three/addons/":"https://cdn.jsdelivr.net/npm/three@0.187.0/examples/jsm/"}}</script>
<style>body{margin:0;background:var(--color-neutral)} #probe{width:10px;height:10px}</style></head>
<body><div id="probe"></div><canvas id="c" width="480" height="240"></canvas>
<script type="module">
const EXPECT = ${JSON.stringify(EXPECT)};
try {
  const THREE = await import('three');
  const T3 = await import('./exports/three/three-materials.mjs');
  const G = await import('./exports/motion.mjs');
  const res = { three: THREE.REVISION };
  const cs = getComputedStyle(document.documentElement);
  res.vars = EXPECT.vars.map((v) => ({ name: v.name, got: cs.getPropertyValue(v.name).trim(), want: v.want }));
  const cx = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
  const px = (c) => { cx.clearRect(0, 0, 1, 1); cx.fillStyle = '#000'; cx.fillStyle = c; cx.fillRect(0, 0, 1, 1); return [...cx.getImageData(0, 0, 1, 1).data].slice(0, 3); };
  res.colors = EXPECT.colors.map((c) => ({ name: c.name, css: cs.getPropertyValue(c.prop).trim(), chrome: px(cs.getPropertyValue(c.prop).trim()), ours: c.rgb255 }));
  res.named = Object.entries(EXPECT.named).filter(([n, h]) => px(n).map((v) => v.toString(16).padStart(2, '0')).join('') !== h).map(([n]) => n);
  const mats = T3.createMaterials(THREE);
  res.mats = Object.entries(mats).map(([k, m]) => ({ name: k, type: m.type, rgb: [m.color.r, m.color.g, m.color.b], roughness: m.roughness, metalness: m.metalness, clearcoat: m.clearcoat ?? null, emissiveIntensity: m.emissiveIntensity }));
  res.threeOwn = EXPECT.colors.map((c) => { const col = new THREE.Color(c.hex); return [col.r, col.g, col.b]; });
  const rig = T3.createLightRig(THREE);
  res.lights = rig.children.map((l) => ({ name: l.name, type: l.type, intensity: l.intensity, pos: l.position.toArray(), color: [l.color.r, l.color.g, l.color.b] }));
  const el = document.getElementById('probe');
  res.ease = [];
  for (const [name, css] of EXPECT.easings) for (const t of [0.1, 0.25, 0.5, 0.75, 0.9]) {
    const a = el.animate([{ transform: 'translateX(0px)' }, { transform: 'translateX(1000px)' }], { duration: 1000, easing: css, fill: 'both' });
    a.pause(); a.currentTime = t * 1000;
    const chrome = new DOMMatrix(getComputedStyle(el).transform).m41 / 1000; a.cancel();
    res.ease.push({ name, t, chrome, three: T3.ease[name](t), gsap: G.ease[name](t) });
  }
  res.progress = [T3.progress('emphasised', 0.02, { reduced: false }), T3.progress('emphasised', 0.44, { reduced: false }), T3.progress('emphasised', 0.1, { reduced: true })];
  // Render the materials under the rig (software WebGL) to see that they shade.
  const canvas = document.getElementById('c');
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
  renderer.setClearColor(0x202326);
  const scene = new THREE.Scene(); scene.add(rig);
  const cam = new THREE.PerspectiveCamera(30, 2, 0.1, 100); cam.position.set(0, 0, 14); cam.lookAt(0, 0, 0);
  const names = Object.keys(mats); const geo = new THREE.SphereGeometry(0.8, 48, 24);
  const meshes = names.map((n, i) => { const m = new THREE.Mesh(geo, mats[n]); m.position.set((i % 6 - 2.5) * 1.8, i < 6 ? 0.95 : -0.95, 0); scene.add(m); return m; });
  renderer.render(scene, cam);
  const gl = renderer.getContext(); const buf = new Uint8Array(4);
  res.render = meshes.map((m, i) => { const v = m.position.clone().project(cam); gl.readPixels(Math.round((v.x + 1) / 2 * 480), Math.round((v.y + 1) / 2 * 240), 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, buf); return { name: names[i], rgb: [...buf].slice(0, 3) }; });
  window.__res = res;
} catch (e) { window.__err = String(e && e.stack || e); }
window.__ready = true;
</script></body></html>`);
  const server = await serve(OUT);
  const port = server.address().port;
  const cdp = await launch(undefined, { width: 480, height: 260 });
  let R, reduced;
  try {
    await open(cdp, `http://127.0.0.1:${port}/page.html`);
    const err = await evaluate(cdp, 'window.__err || null');
    if (err) throw new Error('page: ' + err);
    R = await evaluate(cdp, 'window.__res');
    writeFileSync(join(OUT, 'render.png'), await screenshot(cdp));
    await cdp.send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] });
    reduced = await evaluate(cdp, `(async () => { const cs = getComputedStyle(document.documentElement); const G = await import('./exports/motion.mjs'); return { quick: cs.getPropertyValue('--motion-quick-duration').trim(), pause: cs.getPropertyValue('--motion-pause').trim(), color: cs.getPropertyValue('--color-primary').trim(), prefers: G.prefersReducedMotion(), progress: G.progress('quick', 0) }; })()`);
    result.chrome = cdp.version;
  } finally { await cdp.close(); server.close(); }
  result.three = R.three;
  const varBad = R.vars.filter((v) => v.got !== v.want);
  check(`css: all ${R.vars.length} custom properties compute to the token values in Chrome`, varBad.length === 0 && R.vars.length > 60, varBad.slice(0, 4).map((v) => `${v.name} got "${v.got}" want "${v.want}"`).join('; ') || `${R.vars.length} properties`);
  check('css: spot values (primary, spacing, component references, easing, delay)', Object.entries(spot).every(([n, v]) => R.vars.find((x) => x.name === n)?.got === v), Object.entries(spot).map(([n]) => `${n}=${R.vars.find((x) => x.name === n)?.got}`).join(' '));
  const colBad = R.colors.filter((c) => c.chrome.some((v, i) => Math.abs(v - c.ours[i]) > 1));
  check(`colour parsing agrees with Chrome for all ${R.colors.length} colour tokens (hex, rgb, hsl, named, oklch) within 1/255`, colBad.length === 0, colBad.map((c) => `${c.name} ${c.css}: chrome ${c.chrome} ours ${c.ours}`).join('; ') || R.colors.map((c) => c.css).join(', '));
  check(`all ${Object.keys(D.NAMED_COLORS).length} CSS named colours match Chrome`, R.named.length === 0 && Object.keys(D.NAMED_COLORS).length === 148, R.named.join(', '));
  check('css: reduced-motion media query sets durations to 0ms, colours unchanged', reduced.quick === '0ms' && reduced.pause === '0ms' && reduced.color === '#1D6A84' && reduced.prefers === true && reduced.progress === 1, JSON.stringify(reduced));
  check('three: module imports in Chrome with Three.js r187', R.three === '187', R.three);
  const expMat = new Map(model.materials.map((m) => [m.name, m]));
  const matBad = R.mats.filter((m) => { const e = expMat.get(m.name); return !e || m.type !== e.type || m.rgb.some((v, i) => Math.abs(v - e.color[i]) > 1e-6) || Math.abs(m.roughness - e.roughness) > 1e-9 || Math.abs(m.metalness - e.metalness) > 1e-9; });
  check(`three: ${R.mats.length} materials have the expected linear colours (1e-6), roughness and metalness`, R.mats.length === model.materials.length && R.mats.length === 12 && matBad.length === 0, matBad.map((m) => m.name).join(',') || R.mats.map((m) => m.name).join(', '));
  const prim = R.mats.find((m) => m.name === 'primary'), acc = R.mats.find((m) => m.name === 'accent'), glow = R.mats.find((m) => m.name === 'glow'), ink = R.mats.find((m) => m.name === 'ink');
  check('three: material extension applied (primary physical with clearcoat 0.6, accent metal, glow emissive 2.5, others default 0.55 rough)', prim.type === 'MeshPhysicalMaterial' && prim.clearcoat === 0.6 && acc.metalness === 1 && glow.emissiveIntensity === 2.5 && ink.type === 'MeshStandardMaterial' && ink.roughness === 0.55, `primary ${prim.type}, ink ${ink.type} ${ink.roughness}`);
  const ownBad = R.threeOwn.filter((rgb, i) => rgb.some((v, j) => Math.abs(v - D.srgbToLinear(EXPECT.colors[i].rgb255[j] / 255)) > 1e-6));
  check("three: Three.js's own sRGB decode of each hex agrees with our transfer function (1e-6)", ownBad.length === 0, `${R.threeOwn.length} colours`);
  const k = R.lights.find((l) => l.name === 'key'), rim = R.lights.find((l) => l.name === 'rim');
  const accLin = model.colors.find((c) => c.name === 'accent').linear;
  check('three: light rig key/fill/rim with temperature colours, rim in the accent colour, positions on the azimuth/elevation sphere', R.lights.length === 3 && k.intensity === 3 && Math.abs(k.pos[1] - 10 * Math.sin(35 * Math.PI / 180)) < 1e-5 && k.color[0] === 1 && k.color[2] < 1 && rim.color.every((v, i) => Math.abs(v - accLin[i]) < 1e-6), JSON.stringify(R.lights.map((l) => [l.name, l.intensity, l.color.map((v) => +v.toFixed(3))])));
  const eBad = R.ease.filter((e) => Math.abs(e.chrome - e.three) > 1e-3 || e.three !== e.gsap);
  const maxE = Math.max(...R.ease.map((e) => Math.abs(e.chrome - e.three)));
  check(`easing: our cubic Bezier matches Chrome's own (Web Animations) at ${R.ease.length} points, and gsap = three`, eBad.length === 0 && R.ease.length === 5 * EXPECT.easings.length && R.ease.length >= 20, `max difference ${maxE.toExponential(2)}`);
  check('motion: progress() honours delay, duration and reduced motion', R.progress[0] === 0 && R.progress[1] === 1 && R.progress[2] === 1, R.progress.join(','));
  const lit = R.render.filter((p) => Math.max(...p.rgb) > 40);
  check('three: every material renders lit under the rig (software WebGL)', lit.length === R.render.length, R.render.map((p) => `${p.name}:${p.rgb}`).join(' '));
  result.measured = { maxEaseDiff: maxE, contrastBrokenCaution: cf?.value };

  // ------------------------------------------------------------ Blender (headless, CPU)
  const BLENDER = process.env.BLENDER || 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe';
  if (existsSync(BLENDER)) {
    mkdirSync(join(OUT, 'blender'), { recursive: true });
    const blendPath = join(OUT, 'blender', 'design.blend');
    const b1 = spawnSync(BLENDER, ['-b', '--factory-startup', '--python-exit-code', '1', '--python', join(OUT, 'exports', 'design_blender.py'), '--', '--save', blendPath], { encoding: 'utf8', timeout: 180000 });
    check('blender: export script runs headless and saves', b1.status === 0 && existsSync(blendPath), (b1.stdout.match(/designmd: .*/) || [b1.stderr.slice(-300)])[0]);
    const rb = `import bpy, json\nfrom mathutils import Vector\nout = {"version": bpy.app.version_string, "materials": [], "lights": []}\nfor m in bpy.data.materials:\n    if "designmd_role" not in m:\n        continue\n    n = next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED")\n    i = n.inputs\n    out["materials"].append({"name": m.name, "base": list(i["Base Color"].default_value)[:3], "roughness": i["Roughness"].default_value, "metallic": i["Metallic"].default_value, "coat": i["Coat Weight"].default_value if "Coat Weight" in i else None, "emission": i["Emission Strength"].default_value})\nfor o in bpy.data.objects:\n    if "designmd_light" in o:\n        d = o.matrix_world.to_3x3() @ Vector((0, 0, -1))\n        out["lights"].append({"name": o["designmd_light"], "type": o.data.type, "energy": o.data.energy, "color": list(o.data.color), "toOrigin": d.dot(-o.location.normalized())})\nprint("READBACK " + json.dumps(out))\n`;
    writeFileSync(join(OUT, 'blender', 'readback.py'), rb);
    const b2 = spawnSync(BLENDER, ['-b', '--factory-startup', blendPath, '--python-exit-code', '1', '--python', join(OUT, 'blender', 'readback.py')], { encoding: 'utf8', timeout: 180000 });
    const line = (b2.stdout.match(/READBACK (.*)/) || [])[1];
    const RB = line ? JSON.parse(line) : null;
    rmSync(blendPath, { force: true }); // a saved .blend records the user's folders
    result.blender = RB ? { version: RB.version, materials: RB.materials.length, lights: RB.lights.length } : { error: b2.stderr.slice(-400) };
    if (RB) {
      const names = RB.materials.map((m) => m.name).sort();
      check(`blender: ${model.materials.length} Principled materials named by role read back from the saved .blend`, JSON.stringify(names) === JSON.stringify(model.materials.map((m) => m.name).sort()), names.join(', '));
      const mb = RB.materials.filter((m) => { const e = expMat.get(m.name); return m.base.some((v, i) => Math.abs(v - e.color[i]) > 1e-6) || Math.abs(m.roughness - e.roughness) > 1e-6 || Math.abs(m.metallic - e.metalness) > 1e-6; });
      const maxB = Math.max(...RB.materials.flatMap((m) => m.base.map((v, i) => Math.abs(v - expMat.get(m.name).color[i]))));
      check('blender: base colours are the linear values (1e-6), roughness and metallic match', mb.length === 0, `max base colour difference ${maxB.toExponential(2)}`);
      const bp = RB.materials.find((m) => m.name === 'primary'), bg = RB.materials.find((m) => m.name === 'glow');
      check('blender: coat on primary 0.6, emission 2.5 on glow', Math.abs(bp.coat - 0.6) < 1e-6 && Math.abs(bg.emission - 2.5) < 1e-6, `coat ${bp.coat}, emission ${bg.emission}`);
      check('blender: three Sun lamps with rig intensities, each aimed at the origin', RB.lights.length === 3 && RB.lights.every((l) => l.type === 'SUN' && l.toOrigin > 0.9999) && RB.lights.find((l) => l.name === 'key').energy === 3, RB.lights.map((l) => `${l.name} ${l.energy} aim ${l.toOrigin.toFixed(5)}`).join(', '));
      result.measured.blenderMaxBaseDiff = maxB;
    } else check('blender: readback', false, b2.stderr.slice(-400));
  } else {
    result.blender = { skipped: `Blender not found at ${BLENDER}; set BLENDER` };
    console.log('SKIP  blender checks:', result.blender.skipped);
  }

  // ------------------------------------------------------------ from-tokens round trip (tokenextract's tokens.json shape)
  const c = (hex, roles) => ({ $value: { colorSpace: 'srgb', components: [1, 3, 5].map((i) => +(parseInt(hex.slice(i, i + 2), 16) / 255).toFixed(4)), hex }, $extensions: { 'kit.tokenextract': { count: 3, roles } } });
  const px = (v) => ({ value: v, unit: 'px' });
  const TOK = {
    $description: 'Small hand-written tokens.json in kit/tokenextract shape',
    color: { $type: 'color', brand: { 'brand-1': c('#2363cf', { background: 3 }), 'brand-2': c('#bf315c', { text: 2 }) }, neutral: { 'neutral-1': c('#152137', { text: 12 }), 'neutral-2': c('#fbfcff', { background: 4 }), 'neutral-3': c('#d0d9e7', { border: 4 }) } },
    font: { family: { $type: 'fontFamily', 'family-1': { $value: ['Verdana', 'sans-serif'] } } },
    typography: { $type: 'typography', 'text-1': { $value: { fontFamily: ['Verdana', 'sans-serif'], fontSize: px(16), fontWeight: 400, lineHeight: 1.5, letterSpacing: px(0) } }, 'text-2': { $value: { fontFamily: ['Georgia', 'serif'], fontSize: px(32), fontWeight: 700, lineHeight: 1.25, letterSpacing: px(0) } } },
    space: { $type: 'dimension', $description: 'Base unit 4px (100% of spacing values are multiples)', 'space-1': { $value: px(4) }, 'space-2': { $value: px(8) }, 'space-3': { $value: px(16) }, 'space-4': { $value: px(24) } },
    radius: { $type: 'dimension', 'radius-1': { $value: px(4) }, 'radius-2': { $value: px(8) } },
    shadow: { $type: 'shadow', 'shadow-1': { $value: { color: { colorSpace: 'srgb', components: [0.08, 0.13, 0.22], hex: '#152137', alpha: 0.12 }, offsetX: px(0), offsetY: px(1), blur: px(2), spread: px(0), inset: false }, $extensions: { 'kit.tokenextract': { css: 'rgba(21, 33, 55, 0.12) 0px 1px 2px 0px' } } } },
    breakpoint: { $type: 'dimension', 'breakpoint-1': { $value: px(768) } },
    duration: { $type: 'duration', 'duration-1': { $value: { value: 200, unit: 'ms' } } },
    easing: { $type: 'cubicBezier', 'easing-1': { $value: [0, 0, 0.58, 1] } },
    transition: { $type: 'transition', 'transition-1': { $value: { duration: { value: 200, unit: 'ms' }, delay: { value: 0, unit: 'ms' }, timingFunction: [0, 0, 0.58, 1] } } },
  };
  mkdirSync(join(OUT, 'roundtrip'), { recursive: true });
  writeFileSync(join(OUT, 'roundtrip', 'tokens.json'), JSON.stringify(TOK, null, 2));
  const ft = cli('from-tokens', 'out/roundtrip/tokens.json', '--out', 'out/roundtrip/DESIGN.md', '--name', 'Round trip');
  check('from-tokens: exits 0', ft.status === 0, ft.stderr.trim());
  const md1 = readFileSync(join(OUT, 'roundtrip', 'DESIGN.md'), 'utf8');
  const L1 = D.lint(md1);
  check('from-tokens: the generated DESIGN.md lints with zero errors and zero warnings', L1.summary.errors === 0 && L1.summary.warnings === 0, L1.findings.filter((f) => f.severity !== 'info').map((f) => `${f.rule}@${f.path}`).join(', ') || JSON.stringify(L1.summary));
  cli('export', 'out/roundtrip/DESIGN.md', '--format', 'dtcg', '--out', 'out/roundtrip/tokens-back.json');
  const BK = JSON.parse(readFileSync(join(OUT, 'roundtrip', 'tokens-back.json'), 'utf8'));
  const diffs = [];
  const eq = (a, b, what) => { if (JSON.stringify(a) !== JSON.stringify(b)) diffs.push(`${what}: ${JSON.stringify(a)} vs ${JSON.stringify(b)}`); };
  for (const grp of ['brand', 'neutral']) for (const [k2, v] of Object.entries(TOK.color[grp])) eq(BK.color?.[grp]?.[k2]?.$value?.hex, v.$value.hex, `color.${grp}.${k2}`);
  for (const [k2, v] of Object.entries(TOK.typography).filter(([x]) => !x.startsWith('$'))) eq(BK.typography?.[k2]?.$value, v.$value, `typography.${k2}`);
  for (const grp of ['space', 'radius', 'duration', 'easing', 'transition']) for (const [k2, v] of Object.entries(TOK[grp]).filter(([x]) => !x.startsWith('$'))) eq(BK[grp]?.[k2]?.$value, v.$value, `${grp}.${k2}`);
  check('from-tokens round trip: tokens.json -> DESIGN.md -> dtcg gives back every colour, typography, space, radius, duration, easing and transition token at the same path', diffs.length === 0, diffs.join('; ') || 'all equal');
  writeFileSync(join(OUT, 'roundtrip', 'tokens-back.json'), JSON.stringify(BK, null, 2));
  const md2 = D.fromTokens(BK, { name: 'Round trip', source: 'out/roundtrip/tokens.json' });
  writeFileSync(join(OUT, 'roundtrip', 'DESIGN-2.md'), md2);
  const t1 = D.parseDesignMd(md1).tokens, t2 = D.parseDesignMd(md2).tokens;
  check('from-tokens: a second pass through dtcg is a fixed point (same token tree, aliases and components kept)', JSON.stringify(t1) === JSON.stringify(t2), JSON.stringify(t1).length + ' chars');
  check('from-tokens: semantic aliases point at the measured colours', t1.colors.primary === '{colors.brand.brand-1}' && t1.colors.background === '{colors.neutral.neutral-2}' && t1.colors['on-background'] === '{colors.neutral.neutral-1}', `primary ${t1.colors.primary}, on-primary ${t1.colors['on-primary']}`);

  // ------------------------------------------------------------ the whole chain on a real page: tokenextract -> from-tokens -> lint -> css
  const TE = join(HERE, '..', 'tokenextract', 'tokenextract.mjs');
  if (existsSync(TE)) {
    mkdirSync(join(OUT, 'chain'), { recursive: true });
    writeFileSync(join(OUT, 'chain', 'page.html'), `<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Chain</title><style>
* { margin: 0; padding: 0; box-sizing: border-box; } body { font-family: Verdana, sans-serif; font-size: 16px; line-height: 1.5; color: #152137; background: #fbfcff; padding: 32px; }
h1 { font-family: Georgia, serif; font-size: 32px; line-height: 1.25; margin-bottom: 24px; } .card { background: #ffffff; border: 1px solid #d0d9e7; border-radius: 8px; padding: 16px; margin-bottom: 16px; }
button { font: inherit; border: 0; border-radius: 4px; padding: 8px 16px; background: #2363cf; color: #ffffff; transition: background-color 200ms ease-out; }
@media (prefers-reduced-motion: reduce) { button { transition: none; } }
</style></head><body><h1>Chain page</h1><div class="card"><p>Some body copy.</p><button>Go</button></div><div class="card"><p>More copy.</p><button>Again</button></div></body></html>`);
    const te = spawnSync(process.execPath, [TE, 'out/chain/page.html', '--out', 'out/chain/extract'], { cwd: HERE, encoding: 'utf8' });
    const ok1 = te.status === 0 && existsSync(join(OUT, 'chain', 'extract', 'tokens.json'));
    if (ok1) {
      cli('from-tokens', 'out/chain/extract/tokens.json', '--out', 'out/chain/DESIGN.md', '--name', 'Chain');
      const lc = cli('lint', 'out/chain/DESIGN.md', '--out', 'out/chain/lint.json');
      const LR = JSON.parse(readFileSync(join(OUT, 'chain', 'lint.json'), 'utf8'));
      const ce = cli('export', 'out/chain/DESIGN.md', '--format', 'css', '--out', 'out/chain/design.css');
      const css = readFileSync(join(OUT, 'chain', 'design.css'), 'utf8');
      const m2 = D.buildModel(readFileSync(join(OUT, 'chain', 'DESIGN.md'), 'utf8'));
      check('chain: page -> tokenextract -> from-tokens -> lint (0 errors) -> css, primary is the page\'s button blue', lc.status === 0 && LR.summary.errors === 0 && ce.status === 0 && m2.colors.find((x) => x.name === 'primary')?.hex === '#2363cf' && /--color-primary: #2363cf;/.test(css), `lint ${JSON.stringify(LR.summary)}; warnings: ${LR.findings.filter((f) => f.severity === 'warning').map((f) => f.rule + '@' + f.path).join(', ') || 'none'}`);
      result.chain = { lint: LR.summary, contrast: LR.metrics.contrast };
    } else check('chain: tokenextract ran', false, te.stderr.slice(-300));
  } else result.chain = { skipped: 'kit/tokenextract not found' };
} catch (e) {
  check('run without error', false, e.stack);
}

// The one-off cross-check against the official CLI is recorded by crosscheck.mjs (network); include it when present.
const CC = join(HERE, 'crosscheck.json');
if (existsSync(CC)) result.crossCheck = JSON.parse(readFileSync(CC, 'utf8'));
const size = (d) => readdirSync(d, { withFileTypes: true }).reduce((s, e) => s + (e.isDirectory() ? size(join(d, e.name)) : statSync(join(d, e.name)).size), 0);
const pass = checks.length > 0 && checks.every((c) => c.ok);
Object.assign(result, { pass, checks, outBytes: size(OUT) });
writeFileSync(join(OUT, 'result.json'), JSON.stringify(result, null, 2));
console.log(`\n${pass ? 'PASS' : 'FAIL'}: ${checks.filter((c) => c.ok).length}/${checks.length} checks; out/ is ${(result.outBytes / 1024).toFixed(0)} KB`);
process.exit(pass ? 0 : 1);

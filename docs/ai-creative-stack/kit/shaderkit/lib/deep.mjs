// The slower questions about one study: does time seek, move and loop, does the framing survive another
// aspect ratio, and does the picture agree with upstream's preview. Pure image math on small frames.
import { spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { join } from 'node:path';

export const DEEP = ['seek', 'moves', 'loop', 'aspect', 'preview'];

/** Bytes as they come from WebGL (bottom row first) to a top-row-first RGB float image. */
export function image(rgba, w, h) {
  const d = new Float32Array(w * h * 3);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const i = ((h - 1 - y) * w + x) * 4, o = (y * w + x) * 3;
    d[o] = rgba[i]; d[o + 1] = rgba[i + 1]; d[o + 2] = rgba[i + 2];
  }
  return { d, w, h };
}
export function luma({ d, w, h }) {
  const g = new Float32Array(w * h);
  for (let i = 0; i < g.length; i++) g[i] = 0.2126 * d[3 * i] + 0.7152 * d[3 * i + 1] + 0.0722 * d[3 * i + 2];
  return { g, w, h };
}
export function blur({ g, w, h }, sigma) {
  const r = Math.ceil(sigma * 3), k = [];
  let s = 0;
  for (let i = -r; i <= r; i++) { const v = Math.exp(-i * i / (2 * sigma * sigma)); k.push(v); s += v; }
  const t = new Float32Array(g.length), o = new Float32Array(g.length);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    let a = 0;
    for (let i = -r; i <= r; i++) a += k[i + r] * g[y * w + Math.min(w - 1, Math.max(0, x + i))];
    t[y * w + x] = a / s;
  }
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    let a = 0;
    for (let i = -r; i <= r; i++) a += k[i + r] * t[Math.min(h - 1, Math.max(0, y + i)) * w + x];
    o[y * w + x] = a / s;
  }
  return { g: o, w, h };
}
/** Correlation of two lists of numbers, with means removed. */
export function correlation(a, b) {
  let ma = 0, mb = 0;
  for (let i = 0; i < a.length; i++) { ma += a[i]; mb += b[i]; }
  ma /= a.length; mb /= a.length;
  let ab = 0, aa = 0, bb = 0;
  for (let i = 0; i < a.length; i++) { const x = a[i] - ma, y = b[i] - mb; ab += x * y; aa += x * x; bb += y * y; }
  return aa * bb > 1e-9 ? ab / Math.sqrt(aa * bb) : 0;
}
export function difference(a, b) {
  let n = 0, max = 0, sum = 0;
  for (let i = 0; i < a.length; i += 4) {
    const d = Math.max(Math.abs(a[i] - b[i]), Math.abs(a[i + 1] - b[i + 1]), Math.abs(a[i + 2] - b[i + 2]));
    if (d) n++;
    if (d > max) max = d;
    sum += d;
  }
  return { pixels: n, of: a.length / 4, max, mean: sum / (a.length / 4) };
}

const sample = ({ g, w, h }, x, y) => {
  const x0 = Math.min(w - 1, Math.max(0, Math.floor(x))), y0 = Math.min(h - 1, Math.max(0, Math.floor(y)));
  const x1 = Math.min(w - 1, x0 + 1), y1 = Math.min(h - 1, y0 + 1), fx = Math.min(1, Math.max(0, x - x0)), fy = Math.min(1, Math.max(0, y - y0));
  return (g[y0 * w + x0] * (1 - fx) + g[y0 * w + x1] * fx) * (1 - fy) + (g[y1 * w + x0] * (1 - fx) + g[y1 * w + x1] * fx) * fy;
};
/** Correlation of `b` with `a` when one pixel of a covers (sx, sy) pixels of b, both about their centers. */
export function matchAt(a, b, sx, sy) {
  const va = [], vb = [], step = 2;
  for (let y = 0; y < a.h; y += step) for (let x = 0; x < a.w; x += step) {
    const u = (x + 0.5 - a.w / 2) * sx + b.w / 2 - 0.5, v = (y + 0.5 - a.h / 2) * sy + b.h / 2 - 0.5;
    if (u < 0 || v < 0 || u > b.w - 1 || v > b.h - 1) continue;
    va.push(a.g[y * a.w + x]); vb.push(sample(b, u, v));
  }
  const share = va.length / ((a.w / step) * (a.h / step));
  return share < 0.12 ? -1 : correlation(va, vb);
}

/** Where the drawing is: the box that holds the middle 94% of the edge energy on each axis, centered units. */
export function subjectBox({ g, w, h }) {
  const cols = new Float64Array(w), rows = new Float64Array(h);
  let total = 0;
  for (let y = 1; y < h - 1; y++) for (let x = 1; x < w - 1; x++) {
    const i = y * w + x, e = Math.hypot(g[i + 1] - g[i - 1], g[i + w] - g[i - w]);
    const v = e > 10 ? e : 0;
    cols[x] += v; rows[y] += v; total += v;
  }
  if (total < 1) return null;
  const span = (p) => {
    let a = 0, lo = 0, hi = p.length - 1;
    for (let i = 0; i < p.length; i++) { a += p[i]; if (a > 0.03 * total) { lo = i; break; } }
    a = 0;
    for (let i = p.length - 1; i >= 0; i--) { a += p[i]; if (a > 0.03 * total) { hi = i; break; } }
    return [lo + 0.5 - p.length / 2, hi + 0.5 - p.length / 2];
  };
  const x = span(cols), y = span(rows);
  // Detail that reaches the left and right edges belongs to a scene or a pattern, not to one subject.
  const rim = Math.round(w * 0.08);
  let edge = 0;
  for (let i = 0; i < rim; i++) edge += cols[i] + cols[w - 1 - i];
  return { x, y, fillsWidth: (x[1] - x[0]) / w > 0.9 || edge > 0.05 * total };
}

/** Framing of `alt` compared with the reference: isotropic or stretched, and whether the subject is cut. */
export function framing(ref, alt) {
  const a = blur(luma(ref), 1.2), b = blur(luma(alt), 1.2);
  let best = { s: 1, c: -2 };
  for (let s = 0.4; s < 2.2; s *= 1.025) { const c = matchAt(a, b, s, s); if (c > best.c) best = { s, c }; }
  const stretch = matchAt(a, b, b.w / a.w, b.h / a.h);
  const box = subjectBox(a);
  let cut = null;
  if (box && !box.fillsWidth) {
    const over = Math.max(-box.x[0] * best.s - b.w / 2, box.x[1] * best.s - b.w / 2) / b.w;
    cut = over > 0.02;
  }
  const isotropicAnyway = Math.abs(b.w / a.w / (b.h / a.h) - 1) < 0.02;
  const stretched = !isotropicAnyway && stretch > 0.6 && stretch > best.c + 0.04;
  return { scale: best.s, score: best.c, stretch, stretched, cut, fills: !box || box.fillsWidth, known: Math.max(best.c, stretch) > 0.5 };
}

/** Structure of a picture against a preview, both at the same size: blurred luminance and color. */
export function similarity(a, b) {
  const A = blur(luma(a), 1.6), B = blur(luma(b), 1.6);
  const ch = (im, c) => { const g = new Float32Array(im.w * im.h); for (let i = 0; i < g.length; i++) g[i] = im.d[3 * i + c]; return blur({ g, w: im.w, h: im.h }, 4).g; };
  let gap = 0;
  for (let c = 0; c < 3; c++) { const x = ch(a, c), y = ch(b, c); for (let i = 0; i < x.length; i++) gap += Math.abs(x[i] - y[i]); }
  gap /= a.w * a.h * 3;
  const structure = correlation(A.g, B.g);
  return { structure, gap, score: structure - gap / 64 };
}

export function readPreview(dir, study, w, h) {
  const file = join(dir, study.collection, `${study.file.split('/').pop().slice(0, -5)}.jpg`);
  if (!existsSync(file)) return null;
  const r = spawnSync('ffmpeg', ['-v', 'error', '-i', file, '-vf', `scale=${w}:${h}:flags=area`, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], { maxBuffer: 1 << 26 });
  if (r.status !== 0 || r.stdout.length !== w * h * 3) return null;
  return { d: Float32Array.from(r.stdout), w, h };
}

/**
 * The shortest period of a picture as a function of time, or null. `frames` are equally spaced small
 * RGBA frames, `at(t)` draws one more. A candidate from the grid is refined between grid points, because
 * a period such as 2*pi/1.7 falls between them, and must then hold at three unrelated times.
 */
export async function findPeriod(frames, dt, at, { tol = 3, tries = 4 } = {}) {
  const n = frames.length, mean = (a, b) => difference(a, b).mean;
  const D = [];
  for (let k = 1; k <= Math.floor(n * 0.6); k++) {
    let s = 0, c = 0;
    for (let i = 0; i + k < n; i += 3) { s += mean(frames[i], frames[i + k]); c++; }
    D[k] = s / c;
  }
  const typical = [...D].slice(1).sort((a, b) => a - b)[Math.floor((D.length - 1) / 2)];
  if (!(typical > 0.02)) return { period: null, still: true, typical };
  const longest = (D.length - 1) * dt;
  const anchors = [0.37, 2.91, 5.23], base = [];
  for (const t of anchors) base.push(await at(t));
  const cost = async (p) => { let s = 0; for (let i = 0; i < 2; i++) s += mean(base[i], await at(anchors[i] + p)); return s / 2; };
  let used = 0;
  for (let k = 2; k < D.length - 1 && used < tries; k++) {
    if (!(D[k] <= D[k - 1] && D[k] <= D[k + 1] && D[k] < 0.45 * typical)) continue;
    used++;
    let lo = (k - 1) * dt, hi = (k + 1) * dt;
    const q = (Math.sqrt(5) - 1) / 2;
    let a = hi - q * (hi - lo), b = lo + q * (hi - lo), fa = await cost(a), fb = await cost(b);
    for (let i = 0; i < 14; i++) {
      if (fa < fb) { hi = b; b = a; fb = fa; a = hi - q * (hi - lo); fa = await cost(a); } else { lo = a; a = b; fa = fb; b = lo + q * (hi - lo); fb = await cost(b); }
    }
    for (const p of [k * dt, (lo + hi) / 2]) {
      let worst = 0, m = 0;
      for (let i = 0; i < 3; i++) { const d = difference(base[i], await at(anchors[i] + p)); worst = Math.max(worst, d.max); m = Math.max(m, d.mean); }
      if (m < 0.05 * typical && (worst <= tol || m < 0.02 * typical)) return { period: p, max: worst, mean: m, typical };
    }
  }
  return { period: null, typical, longest };
}

/** All deep checks for one study. `draw({w,h,uniforms})` returns RGBA bytes. */
export async function deepChecks({ study, built, active, repeats, draw, put, record, opt, left }) {
  const N = (k, why) => put(k, ['N/A', why]);
  const has = (u) => built.uniforms.some((x) => x.name === u);
  const extra = has('uWindStrength') ? { uWindStrength: 1 } : {};
  const at = (t, w = opt.w, h = opt.h) => draw({ w, h, uniforms: { ...extra, uTime: t } });

  if (!has('uTime')) { N('seek', 'no uTime'); N('moves', 'no uTime'); N('loop', 'no uTime'); }
  else if (!active.includes('uTime')) { N('seek', 'uTime is declared and unused'); N('moves', 'uTime is declared and unused'); N('loop', 'uTime is declared and unused'); record.timeUnused = true; }
  else {
    const t1 = await at(0.8), t2 = await at(3.1), t3 = await at(7.45), again = await at(0.8);
    const d = [difference(t1, t2), difference(t1, t3)], most = Math.max(d[0].max, d[1].max);
    if (repeats !== 'PASS') put('seek', ['UNKNOWN', 'the picture is not repeatable']);
    else { const x = difference(t1, again); put('seek', x.max === 0 ? ['PASS', 'same bytes after visiting 3.1 and 7.45 s'] : ['FAIL', `${x.pixels} pixels differ after visiting other times, at most ${x.max}`]); }
    if (most <= 2) put('moves', ['UNKNOWN', `uTime is read but nothing visible changed at 0.8, 3.1 and 7.45 s (at most ${most} of 255)`]);
    else put('moves', ['PASS', `${Math.round(100 * Math.max(d[0].pixels, d[1].pixels) / d[0].of)}% of pixels change${extra.uWindStrength ? ', with uWindStrength 1' : ''}`]);
    const per = (record.renderMs || 1) * (64 * 36) / (opt.w * opt.h);
    if (most <= 2) N('loop', 'nothing moves');
    else if (per * 170 > Math.min(opt.loopMs, left())) put('loop', ['UNKNOWN', 'too slow under software WebGL for a period search']);
    else {
      const frames = [];
      for (let i = 0; i < 97; i++) frames.push(await at(i * 0.25, 64, 36));
      const p = await findPeriod(frames, 0.25, (t) => at(t, 64, 36));
      record.period = p.period === null ? null : Number(p.period.toFixed(3));
      put('loop', p.still ? ['N/A', 'no visible motion at 64x36'] : ['PASS', p.period === null ? `no period under ${p.longest.toFixed(0)} s` : `period ${p.period.toFixed(3)} s`]);
    }
  }

  // Aspect: upstream's own shape (16:9 for terrain, 4:3 for the rest) against other shapes.
  if (repeats === 'UNKNOWN') put('aspect', ['UNKNOWN', 'not drawn']);
  else {
    const wide = study.collection === 'terrain', home = wide ? [192, 108] : [144, 108];
    const ref = image(await draw({ w: home[0], h: home[1], uniforms: {} }), ...home);
    const shapes = [wide ? ['4:3', 144, 108] : ['16:9', 192, 108], ['1:1', 108, 108], ['9:16', 108, 192]], out = {};
    for (const [name, w, h] of shapes) out[name] = framing(ref, image(await draw({ w, h, uniforms: {} }), w, h));
    const names = shapes.map((x) => x[0]), land = names[0];
    const word = (v) => (!v.known ? 'unknown' : v.stretched ? 'stretched' : v.fills ? 'fills the frame' : v.cut ? 'cut' : 'kept');
    record.framing = Object.fromEntries(names.map((k) => [k, word(out[k])]));
    const stretched = names.filter((k) => out[k].known && out[k].stretched), dim = names.filter((k) => !out[k].known);
    const cut = names.slice(1).filter((k) => record.framing[k] === 'cut');
    if (stretched.length) put('aspect', ['FAIL', `stretched at ${stretched.join(' and ')}`]);
    else if (record.framing[land] === 'cut') put('aspect', ['FAIL', `the subject is cut at ${land}`]);
    else if (dim.includes(land)) put('aspect', ['UNKNOWN', `no match between ${wide ? '16:9' : '4:3'} and ${land} (${out[land].score.toFixed(2)})`]);
    else put('aspect', ['PASS', `not stretched${cut.length ? `; the subject is cut at ${cut.join(' and ')}` : ''}${dim.length ? `; no match at ${dim.join(' and ')}` : ''}`]);
  }

  // Preview: our picture at the default controls against upstream's JPEG.
  if (!opt.previews) put('preview', ['UNKNOWN', 'no previews folder given']);
  else if (built.hosted === 'kit') N('preview', 'our own host, not upstream\'s scene');
  else {
    const h = study.collection === 'terrain' ? 108 : 144, pv = readPreview(opt.previews, study, 192, h);
    if (!pv) put('preview', ['UNKNOWN', 'no preview file']);
    else {
      const mine = image(await draw({ w: 192, h, uniforms: {} }), 192, h), s = similarity(mine, pv);
      const rivals = (opt.rivals?.(study) || []).map((r) => ({ id: r.id, im: readPreview(opt.previews, r, 192, h) })).filter((r) => r.im).map((r) => ({ id: r.id, score: similarity(mine, r.im).score }));
      const top = rivals.reduce((m, r) => (r.score > m.score ? r : m), { id: null, score: -9 });
      record.preview = { score: round(s.score), structure: round(s.structure), gap: round(s.gap), bestOther: round(top.score), closer: top.score >= s.score ? top.id : undefined, rank: 1 + rivals.filter((r) => r.score >= s.score).length, of: rivals.length + 1 };
      record.negatives = rivals.map((r) => r.score);
      put('preview', ['UNKNOWN', 'not judged']);
    }
  }
}
/**
 * Judge previews after the run. The bar is measured, not chosen: the score that 99% of the wrong previews
 * (every other preview of the same collection) stay under. A study passes when its own preview is over the
 * bar and closer than every other one. Anything else is UNKNOWN: a hidden camera or time is not a defect.
 */
export function judgePreviews(results) {
  const all = results.flatMap((r) => r.negatives || []).sort((a, b) => a - b);
  if (!all.length) return null;
  const bar = all[Math.min(all.length - 1, Math.floor(all.length * 0.99))];
  let tried = 0, pass = 0, first = 0;
  for (const r of results) {
    const p = r.preview;
    delete r.negatives;
    if (!p) continue;
    tried++;
    if (p.rank === 1) first++;
    const ok = p.score > bar && p.rank === 1;
    if (ok) pass++;
    const what = `structure ${p.structure}, color gap ${p.gap}, rank ${p.rank} of ${p.of}`;
    r.checks.preview = ok ? { status: 'PASS', detail: `${what}, best other ${p.bestOther}` } : { status: 'UNKNOWN', detail: `${what}${p.closer ? `, closer to ${p.closer}` : ''}: not reproduced at the default controls` };
  }
  const scores = results.filter((r) => r.preview).map((r) => r.preview.score).sort((a, b) => a - b);
  const q = (l, f) => round(l[Math.min(l.length - 1, Math.floor(l.length * f))]);
  return { compared: tried, passed: pass, closestToOwnPreview: first, bar: round(bar), wrongPreviews: all.length, wrongMedian: q(all, 0.5), wrongOverBar: all.filter((x) => x > bar).length, ownMedian: q(scores, 0.5), ownLowest5Percent: q(scores, 0.05) };
}
const round = (x) => Number(x.toFixed(3));

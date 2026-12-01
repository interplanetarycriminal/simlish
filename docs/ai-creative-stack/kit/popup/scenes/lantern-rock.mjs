// Lantern Rock: a lighthouse island at dusk. Original scene for the popup tool.
// buildSpec() returns the JSON spec; panelArt(id, spec) returns SVG markup in panel coordinates (mm, y up).
// Book layout: gutter along y, the reader sits at -y. Panel x runs along its hinge, y away from it.

const TAU = Math.PI * 2;
function rng(seed) { let a = seed >>> 0; return () => { a = (a + 0x6d2b79f5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
const r2 = (v) => Math.round(v * 100) / 100;
const pts = (list) => list.map(([x, y]) => [r2(x), r2(y)]);
const lerp = (a, b, k) => a + (b - a) * k;
const path = (list, close = true) => 'M' + list.map(([x, y]) => `${r2(x)} ${r2(y)}`).join('L') + (close ? 'Z' : '');
const range = (n) => Array.from({ length: n }, (_, i) => i);

const C = {
  night: '#1d2a52', dusk: '#33407a', violet: '#62508c', mauve: '#97608f', rose: '#cf6f7f', coral: '#ee8560', apricot: '#f7b06a', butter: '#fcdc9c',
  cream: '#f4ead6', ink: '#17203f', seaDeep: '#12344a', sea: '#1a4c5e', seaMid: '#2a6a74', seaLite: '#5c9c98', foam: '#eef2e2',
  rockDk: '#33293f', rock: '#564358', rockLt: '#8b6a71', rockHi: '#c08d7d', grass: '#51704f', grassLt: '#8a9f5c', grassDk: '#34503f',
  red: '#c9432f', redDk: '#8f2c33', white: '#f8f1e3', shade: '#c9bfc6', hill1: '#4c4779', hill2: '#3a3a6b', gold: '#e7b65c', lamp: '#fff0b8',
};
const W = 150, D = 200;
const MOON = { a: 128 * Math.PI / 180, R: 22.5, r: 9.8 };

// ---------------------------------------------------------------- outlines
/** Silhouette panel hinged on x = 0 (ridge) and y = 0 (base): top(x) sampled from the far end back to the ridge. */
function wing(length, n, top) {
  const out = [[0, 0], [length, 0]];
  for (let i = 0; i <= n; i++) { const x = length * (1 - i / n); out.push([x, top(x)]); }
  return pts(out);
}
/** Bumps of a cloud bank: a fan of circular arcs. */
function scallops(centers) { return (x) => centers.reduce((m, [cx, cy, r]) => { const d = (x - cx) / r; return Math.abs(d) < 1 ? Math.max(m, cy + r * Math.sqrt(1 - d * d)) : m; }, 0); }

const SKY = { phi: 70, len: 126, h: 58 };
const skyTopA = (x) => Math.min(58.5, Math.max(scallops([[0, 46, 12.4], [18, 43, 11], [36, 40, 12], [54, 36, 11], [70, 33, 10], [88, 30, 13], [108, 26, 12], [122, 20, 8]])(x), 24 - Math.max(0, x - 118) * 0.8));
const skyTopB = (x) => Math.min(58.5, Math.max(scallops([[0, 46, 12.4], [16, 42, 10], [33, 42, 13], [53, 39, 12], [72, 37, 13], [92, 32, 11], [109, 27, 11], [123, 20, 7]])(x), 24 - Math.max(0, x - 118) * 0.8));
const bump = (x, c, w, h) => h * Math.exp(-(((x - c) / w) ** 2));
const hillTopA = (x) => 9 + bump(x, 30, 16, 9) + bump(x, 62, 18, 13) + bump(x, 92, 10, 6) - Math.max(0, x - 88) * 0.32 + 0.5 * Math.sin(x * 0.9);
const hillTopB = (x) => 9 + bump(x, 24, 12, 6) + bump(x, 50, 14, 11) + bump(x, 80, 16, 8) - Math.max(0, x - 86) * 0.34 + 0.5 * Math.sin(x * 0.8 + 1);

/** Cliff silhouette: blocky steps that fall away from the ridge. */
function cliffTop(seed) {
  const R = rng(seed), xs = [0, 7, 13, 21, 28, 35, 41, 48, 54, 60], hs = [25, 25.6, 24.2, 25, 23.4, 24, 22.4, 22, 17.5, 4];
  const list = [];
  for (let i = 0; i < xs.length; i++) { const j = i === 0 ? 0 : (R() - 0.5) * 1.6; list.push([xs[i], hs[i] + j]); if (i < xs.length - 1 && i > 0) list.push([lerp(xs[i], xs[i + 1], 0.3 + R() * 0.25), hs[i] - 0.6 - R() * 1.8 + j]); }
  return list;
}
const CLIFF_A = cliffTop(5), CLIFF_B = cliffTop(11);
const cliffOutline = (top) => pts([[0, 0], [60, 0], ...top.slice().reverse()]);

/** Cusped wave crest. */
function crest(length, h, amp, waves, taper, shift = 0) {
  return (x) => { const k = x / length * waves + shift; const s = Math.abs(Math.sin(Math.PI * k)); const fall = 1 - taper * (x / length) ** 1.6; return Math.max(1.2, (h - amp * s ** 0.75) * fall); };
}
const WAVES = {
  wave1: { at: -54, phi: 65, len: 92, h: 11, amp: 4, waves: 7, taper: 0.5 },
  wave2: { at: -69, phi: 67, len: 114, h: 11.5, amp: 4.2, waves: 8, taper: 0.5 },
  wave3: { at: -84, phi: 69, len: 132, h: 10, amp: 4, waves: 9, taper: 0.45 },
};
const waveTop = (k) => { const w = WAVES[k]; return crest(w.len, w.h, w.amp, w.waves, w.taper); };

const TOWER = { h: 64, ridge: 62 };
const towerOutline = pts([[0, 0], [11.5, 0], [11, 1.6], [7.6, 41], [10.4, 42.4], [10.4, 45], [8.2, 45], [6, 45], [6, 54], [7.4, 54], [7.1, 55.4], [5.2, 58.6], [2.6, 60.8], [1, 61.6], [0.9, 64], [0, 64]]);

const DECK = { e: 3, h: 20, span: 42, s0: -30, s1: 24 };
const deckFront = (y) => Math.max(-30, -33 + 0.531 * (y + DECK.e) + 4.6);
const deckBack = (y) => Math.min(24, 28 - 0.404 * (y + DECK.e));
function deckOutline(seed) {
  const R = rng(seed), f = [], b = [];
  for (let i = 0; i <= 12; i++) { const y = DECK.span * i / 12; const j = i === 0 || i === 12 ? 0 : (R() - 0.5) * 1.6; f.push([deckFront(y) + Math.max(0, j), y]); b.push([deckBack(y) - Math.abs(j), y]); }
  return pts([...f, ...b.reverse()]);
}
const legOutline = () => pts([[deckFront(DECK.span), 0], [deckBack(DECK.span), 0], [deckBack(DECK.span), DECK.h], [deckFront(DECK.span), DECK.h]]);

function pines(length) {
  // zigzag conifers, tallest near x = 30
  const trees = [[6, 11], [11.5, 15], [17.5, 13], [24, 20], [30, 24], [36, 17]];
  const top = (x) => { let m = 2.2; for (const [c, h] of trees) { const d = Math.abs(x - c); const w = h * 0.26; if (d < w) { const k = 1 - d / w; m = Math.max(m, 2 + (h - 2) * Math.min(1, k * 0.86 + 0.14 * ((k * 4) % 1))); } } return m; };
  return wing(length, 110, top);
}
const cottages = pts([[0, 0], [39, 0], [39, 1.5], [36, 1.5], [36, 7], [37, 7], [31.5, 13], [29.6, 11], [29.6, 13.6], [27.8, 13.6], [27.8, 9.2], [26, 7.2], [27, 7], [27, 4], [24, 4], [24, 9], [25, 9], [17, 18], [15, 15.8], [15, 18.6], [12.6, 18.6], [12.6, 13.2], [9, 9.2], [9.8, 9], [9.8, 4.4], [6, 4], [3, 3], [0, 3]]);

/** A paper light ray that splits into three points. */
const beam = (x0, x1, yc, w0, w1) => {
  const L = x1 - x0, up = [[0, w0], [0.62, lerp(w0, w1, 0.62)], [0.97, w1 * 1.02], [0.80, w1 * 0.50], [0.79, w1 * 0.42], [1.06, 0]];
  const half = up.map(([k, w]) => [x0 + L * k, yc + w]);
  return pts([...half, ...half.slice(0, -1).reverse().map(([x, y]) => [x, 2 * yc - y])]);
};
const boat = pts([[66, 3], [88, 3], [92.4, 12.2], [78.8, 11.4], [78.8, 13], [91, 14.6], [78.8, 35], [78.8, 37], [77.4, 37], [77.4, 33.4], [68.4, 15.2], [77.4, 13.2], [77.4, 11.4], [61.8, 12]]);
/** Whale tail fluke, mirrored about x = c. */
function fluke(c, base, s) {
  const half = [[4.2, 0], [3, 9], [2.2, 14], [4.6, 17.6], [9.5, 19.6], [14.4, 20], [18.4, 22.8], [15.2, 25.2], [10, 25.4], [5.2, 24], [1.6, 21.4], [0, 20.2]];
  const right = half.map(([x, y]) => [c + x * s, base + y * s]);
  return pts([...right, ...half.slice(0, -1).reverse().map(([x, y]) => [c - x * s, base + y * s])]);
}
function moonRotor() {
  const a = MOON.a, R = MOON.R, r = MOON.r, w = 2.6, out = [];
  const u = [Math.cos(a), Math.sin(a)], v = [-u[1], u[0]];
  out.push(...range(19).map((i) => { const k = a + 0.55 + (TAU - 1.1) * i / 18; return [5 * Math.cos(k), 5 * Math.sin(k)]; }));
  const j = Math.asin(w / r);
  const M = [u[0] * R, u[1] * R];
  out.push([M[0] - u[0] * r * Math.cos(j) - v[0] * w, M[1] - u[1] * r * Math.cos(j) - v[1] * w]);
  for (let i = 1; i < 40; i++) { const k = a + Math.PI + j + (TAU - 2 * j) * i / 40; out.push([M[0] + r * Math.cos(k), M[1] + r * Math.sin(k)]); }
  out.push([M[0] - u[0] * r * Math.cos(j) + v[0] * w, M[1] - u[1] * r * Math.cos(j) + v[1] * w]);
  return pts(out);
}

// ---------------------------------------------------------------- spec
export function buildSpec() {
  const wave = (id) => { const w = WAVES[id]; const o = wing(w.len, w.waves * 8, waveTop(id)); return { id, type: 'vfold', on: 'spine', at: w.at, dir: 1, phi: w.phi, beta: 90, length: w.len, ridgeLength: w.h, face: 'outside', fold: 'mountain', panels: { A: { outline: o }, B: { outline: o } } }; };
  return {
    name: 'lantern-rock', title: 'Lantern Rock', units: 'mm',
    page: { width: W, depth: D, margin: 1 }, open: 180, anchor: 'right', paper: { thickness: 0.45 }, maxStack: 5,
    art: 'lantern-rock.mjs', cover: { board: 2.2, overhang: 3 },
    mechanisms: [
      { id: 'sky', type: 'vfold', on: 'spine', at: 41, dir: -1, phi: SKY.phi, beta: 90, length: SKY.len, ridgeLength: SKY.h, face: 'inside', fold: 'valley', panels: { A: { outline: wing(SKY.len, 100, skyTopA) }, B: { outline: wing(SKY.len, 100, skyTopB) } } },
      { id: 'moon', type: 'rotor', on: 'sky.outerA', carrier: 'B', anchor: 22, slot: 16, length: 31.7, x: 72, pivot: [64, 30], stripWidth: 5, lift: -0.8, pinRange: [6, 16], outline: moonRotor() },
      { id: 'hills', type: 'vfold', on: 'spine', at: 32, dir: -1, phi: 68, beta: 90, length: 100, ridgeLength: 9, face: 'inside', fold: 'valley', panels: { A: { outline: wing(100, 60, hillTopA) }, B: { outline: wing(100, 60, hillTopB) } } },
      { id: 'island', type: 'floating', on: 'spine', e: DECK.e, h: DECK.h, span: DECK.span, s0: DECK.s0, s1: DECK.s1, t0: -24, t1: 20, panels: { topA: { outline: deckOutline(3) }, topB: { outline: deckOutline(8) }, legA: { outline: legOutline() }, legB: { outline: legOutline() } } },
      { id: 'village', type: 'vfold', on: 'island.top', at: 13, dir: -1, phi: 82, beta: 90, length: 39, ridgeLength: 3, face: 'inside', fold: 'valley', panels: { A: { outline: pines(39) }, B: { outline: cottages } } },
      { id: 'tower', type: 'vfold', on: 'island.top', at: -10, dir: 1, phi: 60, beta: 90, length: 11.5, ridgeLength: TOWER.ridge, face: 'outside', fold: 'mountain', panels: { A: { outline: towerOutline }, B: { outline: towerOutline } } },
      { id: 'porch', type: 'parallel', on: 'tower.outerB', a: 7, b: 6, wA: 6, wB: 7, s0: 3.2, s1: 9.2, face: 'outside', fold: 'mountain' },
      { id: 'beamL', type: 'arm', panel: 'tower.A', layer: -1, outline: beam(2, 47, 49.5, 1.5, 5.2) },
      { id: 'beamR', type: 'arm', panel: 'tower.B', layer: -1, outline: beam(2, 47, 49.5, 1.5, 5.2) },
      { id: 'cliff', type: 'vfold', on: 'spine', at: -36, dir: 1, phi: 62, beta: 90, length: 60, ridgeLength: 25, face: 'outside', fold: 'mountain', panels: { A: { outline: cliffOutline(CLIFF_A) }, B: { outline: cliffOutline(CLIFF_B) } } },
      { id: 'jetty', type: 'parallel', on: 'cliff.outerB', a: 5, b: 11, wA: 11, wB: 5, s0: 14, s1: 30, face: 'outside', fold: 'mountain', panels: { } },
      { id: 'skerry', type: 'parallel', on: 'cliff.outerA', a: 10, b: 12, wA: 9, wB: 7, s0: 14, s1: 30, face: 'outside', fold: 'mountain', panels: { A: { outline: pts([[14, 0], [30, 0], [28.6, 9], [22, 9], [16.4, 9]]) }, B: { outline: pts([[12.4, 0], [33, 0], [31.2, 3.4], [28.6, 7], [22, 7], [16.4, 7], [14, 3]]) } } },
      wave('wave1'), wave('wave2'), wave('wave3'),
      { id: 'boat', type: 'arm', panel: 'wave2.B', layer: -1, outline: boat, tab: { pin: [77, 4] } },
      { id: 'whale', type: 'arm', panel: 'wave2.A', layer: -1, outline: fluke(74, 3, 1.02), tab: { pin: [74, 5] } },
    ],
    contacts: [],
    stage: { table: '#2f2937', far: '#120f18' },
    film: {
      duration: 6.5, fps: 24, size: [1200, 800], still: 6.3, safe: 0.04,
      subject: ['tower', 'island', 'village', 'cliff', 'boat', 'whale', 'moon', 'beamL', 'beamR', 'porch', 'jetty', 'skerry'],
      open: [[0, 0], [0.4, 0], [4.2, 1, 'hand'], [6.5, 1]],
      camera: {
        eye: [[0, [75, -250, 300]], [0.4, [75, -252, 300]], [2.1, [8, -418, 292], 'smooth'], [4.2, [-14, -352, 190], 'smooth'], [6.5, [-26, -292, 122], 'smooth']],
        target: [[0, [75, 0, 0]], [0.4, [75, 0, 0]], [2.1, [20, 0, 46], 'smooth'], [4.2, [0, -8, 24], 'smooth'], [6.5, [1, -14, 33], 'smooth']],
        fov: [[0, 36], [0.4, 36], [2.1, 36, 'smooth'], [4.2, 36, 'smooth'], [6.5, 34, 'smooth']],
      },
      lamp: [[0, 0], [4.3, 0], [5.3, 1, 'smooth'], [6.5, 1]],
      dim: [[0, 1], [4.0, 1], [5.5, 0.66, 'smooth'], [6.5, 0.66]],
      // Once the book stands open a hand pulls two tabs: the boat sails home towards the light and the whale waves its tail.
      tabs: {
        boat: { dx: [[4.05, 0], [6.95, -17, 'inOut']], deg: [[4.05, 0], [4.5, 4.5, 'sine'], [5.1, -5, 'sine'], [5.7, 5.5, 'sine'], [6.3, -5, 'sine'], [6.9, 5, 'sine']] },
        whale: { deg: [[4.05, 0], [4.4, -7, 'sine'], [4.95, 11, 'sine'], [5.55, -11, 'sine'], [6.15, 11, 'sine'], [6.75, -9, 'sine']] },
      },
      beats: [{ t: 0, id: 'closed', caption: 'A closed book.' }, { t: 4.2, id: 'open', caption: 'The island stands up.' }, { t: 5.4, id: 'lit', caption: 'The lamp is lit.' }],
    },
  };
}

// ---------------------------------------------------------------- art
const el = (d, fill, extra = '') => `<path d="${d}" fill="${fill}" ${extra}/>`;
const line = (d, stroke, w, extra = '') => `<path d="${d}" fill="none" stroke="${stroke}" stroke-width="${r2(w)}" stroke-linecap="round" stroke-linejoin="round" ${extra}/>`;

/** A hand-inked stroke: slight wobble, broken in places. */
function stroke(R, x0, x1, y, wob, color, w, gap = 0.2) {
  let d = '', x = x0, on = false;
  while (x < x1) {
    const seg = 2 + R() * 7, cut = R() < gap;
    const x2 = Math.min(x1, x + seg), yy = (u) => y + wob * Math.sin(u * 0.21 + y * 1.7);
    if (!cut) { d += `${on ? 'L' : 'M'}${r2(x)} ${r2(yy(x))}L${r2(x2)} ${r2(yy(x2))}`; on = true; } else on = false;
    x = x2;
  }
  return d ? line(d, color, w) : '';
}
function star(x, y, s, fill) { const p = []; for (let i = 0; i < 8; i++) { const r = i % 2 ? s * 0.28 : s, a = i * Math.PI / 4; p.push([x + r * Math.cos(a), y + r * Math.sin(a)]); } return el(path(p), fill); }

function skyArt(side) {
  const R = rng(side === 'A' ? 21 : 22), L = SKY.len + 2;
  const bands = [[70, C.night], [45, C.dusk], [36.5, C.violet], [29, C.mauve], [22.5, C.rose], [16.5, C.coral], [11, C.apricot], [5.5, C.butter]];
  let s = `<rect x="-2" y="-2" width="${L + 4}" height="70" fill="${C.night}"/>`;
  for (const [y, c] of bands.slice(1)) {
    const top = []; for (let x = -2; x <= L; x += 2) top.push([x, y + 1.1 * Math.sin(x * 0.075 + y) * Math.min(1, x / 12) + 0.5 * Math.sin(x * 0.19 + y * 2) * Math.min(1, x / 12) - x * 0.028]);
    s += el(path([...top, [L, -2], [-2, -2]]), c);
  }
  // sun, half per wing, cut by dusk bands
  const SY = 27, SR = 20.5;
  const disc = (r, fill, extra) => { const p = []; for (let i = 0; i <= 48; i++) { const a = -Math.PI / 2 + Math.PI * i / 48; p.push([r * Math.cos(a), SY + r * Math.sin(a)]); } return el(path(p), fill, extra); };
  s += disc(SR + 7, C.coral, 'opacity="0.28"') + disc(SR + 3.4, C.apricot, 'opacity="0.4"') + disc(SR, '#ffcf7d');
  for (const [k, c] of [[0.55, '#fdb963'], [0.2, '#f89c57'], [-0.12, '#f17f52'], [-0.45, '#e9654f']]) { const p = [], a0 = Math.asin(k); for (let i = 0; i <= 30; i++) { const a = -Math.PI / 2 + (a0 + Math.PI / 2) * i / 30; p.push([SR * Math.cos(a), SY + SR * Math.sin(a)]); } p.push([-1, SY + SR * k], [-1, SY - SR]); s += el(path(p), c); }
  for (const [y, h] of [[-13.5, 2.1], [-8.4, 1.6], [-4, 1.1], [0, 0.7]]) s += `<rect x="-1" y="${SY + y}" width="${r2(Math.sqrt(SR * SR - y * y) + 0.6)}" height="${h}" fill="${y < -6 ? C.rose : C.mauve}"/>`;
  // engraved sky lines
  for (let y = 3; y < 57; y += 1.5) s += stroke(R, 0, L, y - 0, 0.5, y < 20 ? '#b8503f' : C.ink, y < 20 ? 0.16 : 0.2, y < 20 ? 0.55 : 0.42).replace('fill="none"', `fill="none" opacity="${y < 20 ? 0.35 : 0.3}"`);
  // cloud bank that follows the cut edge
  const topFn = side === 'A' ? skyTopA : skyTopB;
  const offs = [[7.6, '#4c4a86'], [5.2, '#7b5f97'], [3.1, '#c184a0'], [1.5, '#f0b9a6']];
  for (const [o, c] of offs) { const e = []; for (let x = L - 2; x >= 0; x -= 0.75) e.push([x, topFn(x) - o + 0.35 * Math.sin(x * 1.3 + o)]); s += el(path([[0, 72], [L, 72], [L, 20], ...e]), c); }
  for (let x = 2; x < L - 4; x += 2.2 + R() * 2.4) { const y = topFn(x); s += line(`M${r2(x)} ${r2(y - 1)}q${r2(0.8 + R())} ${r2(-1.6 - R())} ${r2(-0.3 + R() * 0.6)} ${r2(-3.2 - R() * 2)}`, '#fbe3cf', 0.22, 'opacity="0.6"'); }
  // stars in the open night
  for (let i = 0; i < 46; i++) { const x = 6 + R() * (L - 20), y = 24 + R() * 24; if (y > topFn(x) - 9.5 || y < 27 - x * 0.03) continue; s += R() < 0.3 ? star(x, y, 0.7 + R() * 0.7, C.butter) : `<circle cx="${r2(x)}" cy="${r2(y)}" r="${r2(0.16 + R() * 0.22)}" fill="${C.cream}"/>`; }
  // gulls
  for (const [x, y, k] of side === 'A' ? [[40, 25, 1.2], [47, 28, 0.9], [34, 29, 0.8]] : [[44, 23, 1], [52, 26.5, 1.2]]) s += line(`M${x - 2.6 * k} ${y + 0.9 * k}q${1.4 * k} ${1 * k} ${2.6 * k} ${-0.6 * k}q${1.2 * k} ${1.6 * k} ${2.6 * k} ${0.6 * k}`, C.ink, 0.42 * k);
  return s;
}

function hillsArt(side) {
  const R = rng(side === 'A' ? 31 : 32), f = side === 'A' ? hillTopA : hillTopB;
  let s = `<rect x="-2" y="-2" width="106" height="40" fill="${C.hill2}"/>`;
  for (const [k, c] of [[1, '#6b5a90'], [0.82, '#564f86'], [0.62, C.hill1], [0.4, C.hill2], [0.2, '#2c3160']]) { const e = []; for (let x = 0; x <= 102; x += 1.5) e.push([x, f(x) * k - (k < 1 ? 0.6 * Math.sin(x * 0.33 + k * 9) : -1)]); s += el(path([...e, [102, -2], [0, -2]]), c); }
  for (let x = 1; x < 99; x += 1.1) { const y = f(x); s += line(`M${r2(x)} ${r2(y - 0.5)}l${r2(-0.5 - R() * 0.5)} ${r2(-1 - R() * 2.4)}`, '#c98a9a', 0.22, 'opacity="0.55"'); }
  for (const [x, y] of side === 'A' ? [[58, 14], [61, 15.4], [64.4, 13.4]] : [[47, 12], [51.5, 13.6]]) s += `<rect x="${x}" y="${y}" width="0.9" height="0.9" fill="${C.butter}"/>`;
  return s;
}

/** Sea in book coordinates, shared by both pages so marks run across the gutter. */
function seaArt(side) {
  const R = rng(77), m = 6, sgn = side === 'A' ? -1 : 1;
  let s = `<rect x="-160" y="-110" width="320" height="220" fill="${C.cream}"/><g clip-path="inset(0)">`;
  const edge = [];
  for (let i = 0; i <= 60; i++) edge.push([lerp(-W + m, W - m, i / 60), -D / 2 + m + 0.35 * Math.sin(i * 2.3)]);
  for (let i = 0; i <= 40; i++) edge.push([W - m + 0.35 * Math.sin(i * 1.9), lerp(-D / 2 + m, D / 2 - m, i / 40)]);
  for (let i = 0; i <= 60; i++) edge.push([lerp(W - m, -W + m, i / 60), D / 2 - m + 0.35 * Math.sin(i * 2.1)]);
  for (let i = 0; i <= 40; i++) edge.push([-W + m + 0.35 * Math.sin(i * 2.7), lerp(D / 2 - m, -D / 2 + m, i / 40)]);
  s = `<rect x="-160" y="-110" width="320" height="220" fill="${C.cream}"/>` + el(path(edge), C.seaDeep);
  // shoaling rings around the island
  const ring = (k, c, seed) => { const Q = rng(seed), p = [], a0 = Q() * 9; for (let i = 0; i < 90; i++) { const a = TAU * i / 90, w = 1 + 0.05 * Math.sin(5 * a + a0) + 0.03 * Math.sin(11 * a + 2 * a0); p.push([Math.cos(a) * 78 * k * w, -6 + Math.sin(a) * 46 * k * w]); } return el(path(p), c); };
  s += ring(1.62, '#164257', 1) + ring(1.3, C.sea, 2) + ring(1.02, C.seaMid, 3) + ring(0.84, '#3f857f', 4) + ring(0.7, '#86b4a0', 5);
  // linocut wavelets
  const inside = (x, y) => Math.abs(x) < W - m - 1 && Math.abs(y) < D / 2 - m - 1;
  for (let y = -92; y < 93; y += 3.1) {
    for (let x = -144 + R() * 6; x < 144; x += 5.5 + R() * 9) {
      const w = 2.2 + R() * 4.4, jy = y + (R() - 0.5) * 1.6, d = Math.hypot(x / 78, (jy + 6) / 46), hot = R();
      if (d < 0.72 || !inside(x - w, jy) || !inside(x + w, jy)) continue;
      const near = Math.max(0, 1 - Math.abs(d - 1) * 1.4), col = hot < 0.14 ? C.foam : near > 0.4 ? C.seaLite : hot < 0.55 ? '#2d6a7c' : '#3b7f8a';
      const h = 0.7 + R() * 0.8;
      s += el(`M${r2(x - w)} ${r2(jy)}Q${r2(x)} ${r2(jy + h * 2)} ${r2(x + w)} ${r2(jy)}Q${r2(x)} ${r2(jy + h * 0.9)} ${r2(x - w)} ${r2(jy)}Z`, col, `opacity="${r2(0.55 + 0.4 * R())}"`);
    }
  }
  // sun path on the water in front of the island and behind it
  for (let y = -93; y < 40; y += 2.1) {
    const k = y < -30 ? 1 : 0.6, spread = 6 + (y + 93) * 0.10;
    for (let i = 0; i < 3; i++) { const x = (R() - 0.5) * spread * 2.2, w = 1.6 + R() * 5.5 * k; if (!inside(x, y)) continue; s += el(`M${r2(x - w)} ${r2(y)}Q${r2(x)} ${r2(y + 1.1)} ${r2(x + w)} ${r2(y)}Q${r2(x)} ${r2(y - 0.5)} ${r2(x - w)} ${r2(y)}Z`, R() < 0.5 ? C.apricot : '#f28c62', 'opacity="0.85"'); }
  }
  // foam around the island foot
  for (let i = 0; i < 120; i++) { const a = TAU * i / 120 + R() * 0.03, k = 0.66 + R() * 0.1; const x = Math.cos(a) * 78 * k, y = -6 + Math.sin(a) * 46 * k; s += `<ellipse cx="${r2(x)}" cy="${r2(y)}" rx="${r2(1 + R() * 2.2)}" ry="${r2(0.4 + R() * 0.5)}" fill="${C.foam}" opacity="${r2(0.35 + R() * 0.5)}"/>`; }
  // compass rose, lower left; scale bar, lower right
  const cx = -118, cy = -72;
  s += `<circle cx="${cx}" cy="${cy}" r="15" fill="none" stroke="${C.butter}" stroke-width="0.45"/><circle cx="${cx}" cy="${cy}" r="13.4" fill="none" stroke="${C.butter}" stroke-width="0.2"/>`;
  for (let i = 0; i < 16; i++) { const a = i * TAU / 16, l = i % 4 === 0 ? 17.5 : i % 2 === 0 ? 11.5 : 7, b = i % 4 === 0 ? 2.5 : 1.8; const t = [Math.cos(a), Math.sin(a)], n = [-t[1], t[0]]; s += el(path([[cx + t[0] * l, cy + t[1] * l], [cx + n[0] * b, cy + n[1] * b], [cx, cy]]), C.butter) + el(path([[cx + t[0] * l, cy + t[1] * l], [cx - n[0] * b, cy - n[1] * b], [cx, cy]]), i % 4 === 0 ? C.coral : '#c79a62'); }
  for (let i = 0; i < 5; i++) s += `<rect x="${92 + i * 8}" y="-90" width="8" height="1.5" fill="${i % 2 ? C.butter : C.coral}"/>`;
  for (let i = 0; i < 72; i++) { const a = i * TAU / 72; s += line(`M${r2(cx + 15 * Math.cos(a))} ${r2(cy + 15 * Math.sin(a))}L${r2(cx + (i % 6 ? 15.8 : 16.6) * Math.cos(a))} ${r2(cy + (i % 6 ? 15.8 : 16.6) * Math.sin(a))}`, C.butter, 0.2); }
  // thin printed frame
  s += `<rect x="${-W + m + 2.2}" y="${-D / 2 + m + 2.2}" width="${2 * (W - m - 2.2)}" height="${D - 2 * m - 4.4}" fill="none" stroke="${C.butter}" stroke-width="0.35" opacity="0.8"/>`;
  return `<g transform="matrix(0 ${sgn} 1 0 0 0)">${s}</g>`;
}

function rockFacets(R, w, h, top, dark) {
  let s = `<rect x="-2" y="-2" width="${w + 4}" height="${h + 8}" fill="${dark ? C.rock : C.rockLt}"/>`;
  const cols = dark ? ['#4a3a50', '#5f4a5d', '#3e3149', '#6d5362', '#7a5c67'] : [C.rockLt, '#9d7675', '#7a5c67', '#b98879', '#a67d78'];
  let x = -1;
  while (x < w) {
    const dx = 3 + R() * 5, lean = (R() - 0.5) * 3, c = cols[Math.floor(R() * cols.length)];
    s += el(path([[x, -1], [x + dx, -1], [x + dx + lean, h + 4], [x + lean, h + 4]]), c);
    const yb = R() * h * 0.6, yt = yb + 3 + R() * 8;
    s += el(path([[x, yb], [x + dx * 0.9, yb + 1.5], [x + dx * 0.6 + lean * 0.5, yt], [x + lean * 0.4, yt - 1]]), cols[Math.floor(R() * cols.length)]);
    s += line(`M${r2(x)} -1L${r2(x + lean)} ${h + 4}`, C.rockDk, 0.4, 'opacity="0.75"');
    x += dx;
  }
  for (let i = 0; i < w * 1.1; i++) { const px = R() * w, py = R() * h, l = 1.2 + R() * 3; s += line(`M${r2(px)} ${r2(py)}l${r2(0.5 - R())} ${r2(-l)}`, R() < 0.5 ? C.rockDk : '#e2b196', 0.18 + R() * 0.16, 'opacity="0.55"'); }
  // strata
  for (const y of [h * 0.28, h * 0.55, h * 0.78]) s += stroke(R, 0, w, y, 0.9, C.rockDk, 0.36, 0.25);
  if (top) { const g = top.map(([px, py]) => [px, py + 1]); s += el(path([...g, ...top.slice().reverse().map(([px, py]) => [px, py - 2.3 - 1.4 * R()])]), dark ? C.grassDk : C.grass); for (const [px, py] of top) for (let i = 0; i < 4; i++) s += line(`M${r2(px + (R() - 0.2) * 5)} ${r2(py - 2.6)}l${r2((R() - 0.5) * 0.8)} ${r2(1.4 + R())}`, C.grassLt, 0.26); }
  // foam line at the water
  let f = [[-1, -2]]; for (let k = -1; k <= w + 1; k += 1.2) f.push([k, 1.1 + 0.8 * Math.abs(Math.sin(k * 0.8)) + R() * 0.5]); f.push([w + 1, -2]);
  return s + el(path(f), C.foam);
}

function waveArt(id, side) {
  const w = WAVES[id], R = rng(id.charCodeAt(4) * 7 + (side === 'A' ? 1 : 2)), f = waveTop(id), L = w.len;
  const pal = { wave1: ['#3f857f', '#2f7277', '#225f6d', '#1a4c5e'], wave2: ['#2f7277', '#225f6d', '#1a4c5e', '#153f54'], wave3: ['#225f6d', '#1a4c5e', '#153f54', '#12344a'] }[id];
  let s = `<rect x="-2" y="-2" width="${L + 4}" height="22" fill="${pal[0]}"/>`;
  const contour = (o, c) => { const e = []; for (let x = 0; x <= L + 1; x += 0.6) e.push([x, f(Math.min(L, x)) - o]); return el(path([...e, [L + 1, -2], [0, -2]]), c); };
  s += `<rect x="-2" y="-2" width="${L + 4}" height="22" fill="${C.foam}"/>` + contour(0.75, pal[0]) + contour(1.5, '#8fbcae') + contour(1.9, pal[0]) + contour(3.4, pal[1]) + contour(5.2, pal[2]) + contour(7.2, pal[3]);
  for (let o = 2.6; o < 9; o += 1.15) { let d = ''; let on = false; for (let x = 0; x <= L; x += 1) { const y = f(x) - o; if (y < 0.3 || R() < 0.12) { on = false; continue; } d += `${on ? 'L' : 'M'}${r2(x)} ${r2(y)}`; on = true; } s += line(d, '#a9d0c0', 0.2, 'opacity="0.5"'); }
  // curls under each cusp
  const step = L / w.waves;
  for (let i = 0; i <= w.waves; i++) { const x = i * step, y = f(Math.min(L, x)); if (y < 4) continue; s += line(`M${r2(x)} ${r2(y - 0.6)}q${r2(1.8)} ${r2(-0.6)} ${r2(2.2)} ${r2(-2)}q0.1 -1.2 -1 -1.2`, C.foam, 0.38) + line(`M${r2(x)} ${r2(y - 0.6)}q${r2(-1.8)} ${r2(-0.6)} ${r2(-2.2)} ${r2(-2)}q-0.1 -1.2 1 -1.2`, C.foam, 0.38); }
  for (let i = 0; i < L * 0.5; i++) { const x = R() * L, y = f(x) - 1.4 - R() * 1.8; if (y > 0.5) s += `<circle cx="${r2(x)}" cy="${r2(y)}" r="${r2(0.12 + R() * 0.2)}" fill="${C.foam}" opacity="0.8"/>`; }
  const sunk = Math.max(0, 1); void sunk;
  // a little of the sunset on the ridge
  for (let i = 0; i < 9; i++) { const x = R() * 16, y = 0.8 + R() * 6; s += line(`M${r2(x)} ${r2(y)}h${r2(1 + R() * 3)}`, C.apricot, 0.42, 'opacity="0.75"'); }
  return s;
}

function towerArt(side) {
  const lit = side === 'A', R = rng(lit ? 41 : 42);
  let s = `<rect x="-2" y="-2" width="16" height="70" fill="${lit ? C.white : '#d6cbd0'}"/>`;
  const red = lit ? C.red : C.redDk;
  // stripes that climb away from the ridge, like bands around a round tower
  for (const y of [4, 18, 32]) s += el(`M-1 ${y}Q6 ${y + 0.3} 13 ${y + 2.6}L13 ${y + 9.6}Q6 ${y + 7.3} -1 ${y + 7}Z`, red);
  for (let i = 0; i < 90; i++) { const x = lit ? 5 + R() * 7 : R() * 12, y = R() * 41; s += line(`M${r2(x)} ${r2(y)}v${r2(0.8 + R() * 2.2)}`, lit ? '#b9a5a8' : C.ink, 0.16, `opacity="${lit ? 0.5 : 0.35}"`); }
  // windows
  for (const y of lit ? [13.2, 27.4] : [13.2, 27.4]) s += el(`M3.6 ${y}h2.6v2.6q-1.3 1.6 -2.6 0Z`, C.ink) + el(`M4.1 ${y + 0.4}h1.6v2q-0.8 0.9 -1.6 0Z`, C.butter);
  // gallery
  s += `<rect x="-1" y="40.6" width="14" height="1.9" fill="${C.ink}"/><rect x="-1" y="42.4" width="14" height="2.8" fill="${lit ? '#39426f' : '#2a3158'}"/>`;
  for (let x = 0.6; x < 11; x += 1.15) s += line(`M${r2(x)} 42.5v2.5`, C.gold, 0.24);
  s += line('M-1 45H12', C.gold, 0.4);
  // lantern room
  s += `<rect x="-1" y="45" width="8.5" height="9.2" fill="${C.ink}"/>`;
  for (const x of [0.35, 3.3]) for (const y of [46, 50.1]) s += `<rect class="glow" x="${x}" y="${y}" width="2.4" height="3.5" fill="${C.lamp}"/>`;
  s += `<rect x="-1" y="53.8" width="10" height="1.4" fill="${C.gold}"/>`;
  s += `<rect x="-1" y="55.2" width="10" height="9.4" fill="${red}"/>` + line('M4.4 55.4Q3.6 59 0.6 61.4', lit ? '#e88062' : '#5d1f2b', 0.4) + line('M2 55.4Q1.8 59 0.4 61.4', lit ? '#e88062' : '#5d1f2b', 0.3) + `<rect x="-1" y="61.5" width="4" height="4" fill="${C.gold}"/>`;
  s += line('M0 0V62', lit ? '#fffdf6' : '#f1e6e4', 0.3, 'opacity="0.7"');
  return s;
}

function deckArt(side) {
  const R = rng(side === 'A' ? 51 : 52);
  let s = `<rect x="-36" y="-2" width="66" height="50" fill="${C.grass}"/>`;
  for (let i = 0; i < 26; i++) { const x = -30 + R() * 54, y = R() * 42, a = 3 + R() * 6; s += `<ellipse cx="${r2(x)}" cy="${r2(y)}" rx="${r2(a)}" ry="${r2(a * 0.6)}" fill="${[C.grassLt, C.grassDk, '#68864f', '#5d7d54'][Math.floor(R() * 4)]}" opacity="0.7"/>`; }
  for (let i = 0; i < 260; i++) { const x = -30 + R() * 54, y = R() * 44; s += line(`M${r2(x)} ${r2(y)}l${r2(0.8 + R() * 0.8)} ${r2((R() - 0.5) * 0.6)}`, R() < 0.5 ? '#c4c77c' : C.grassDk, 0.24, 'opacity="0.7"'); }
  // path from the tower to the village
  s += `<path d="M-13 -1C-9 4 2 6 8 ${side === 'A' ? 22 : 14}" fill="none" stroke="#d9b98e" stroke-width="3" stroke-linecap="round"/><path d="M-13 -1C-9 4 2 6 8 ${side === 'A' ? 22 : 14}" fill="none" stroke="#f0dcb6" stroke-width="1.4" stroke-dasharray="1.6 1.2"/>`;
  // rocky rim
  const o = deckOutline(side === 'A' ? 3 : 8);
  s += `<path d="${path(o, false)}" fill="none" stroke="${C.rockLt}" stroke-width="4.4"/><path d="${path(o, false)}" fill="none" stroke="${C.rockHi}" stroke-width="1.5"/>`;
  return s;
}

function villageArt(side) {
  const R = rng(side === 'A' ? 61 : 62);
  if (side === 'A') { // pines
    let s = `<rect x="-2" y="-2" width="44" height="30" fill="${C.grassDk}"/>`;
    for (const [c, h, k] of [[6, 11, 0], [11.5, 15, 1], [17.5, 13, 0], [24, 20, 1], [30, 24, 0], [36, 17, 1]]) {
      const w = h * 0.26;
      for (let t = 0; t < 4; t++) { const y0 = 2 + (h - 2) * t / 4.4, y1 = y0 + h * 0.36, ww = w * (1 - t / 5); s += el(path([[c - ww, y0], [c + ww, y0], [c, y1]]), ['#2f5147', '#3c6350', '#48745a', '#5b8763'][t] ); s += el(path([[c, y0], [c + ww, y0], [c, y1]]), '#24433f', `opacity="${k ? 0.55 : 0.4}"`); }
      s += `<rect x="${c - 0.4}" y="0" width="0.8" height="2.6" fill="#5b3d37"/>`;
    }
    s += el(path([[-1, -2], [-1, 2.2], ...range(40).map((i) => [i, 1.6 + 0.7 * Math.abs(Math.sin(i * 1.7))]), [40, -2]]), C.grass);
    for (let i = 0; i < 80; i++) s += line(`M${r2(R() * 39)} ${r2(R() * 1.4)}v${r2(0.8 + R())}`, C.grassLt, 0.22);
    return s;
  }
  let s = `<rect x="-2" y="-2" width="44" height="24" fill="${C.white}"/>`;
  const house = (x0, x1, eave, apex, wall, roof, dark) => { const c = (x0 + x1) / 2; s += `<rect x="${x0}" y="0" width="${x1 - x0}" height="${eave + 0.6}" fill="${wall}"/><rect x="${c}" y="0" width="${x1 - c}" height="${eave + 0.6}" fill="${dark}" opacity="0.4"/>` + el(path([[x0 - 1.4, eave - 0.2], [x1 + 1.4, eave - 0.2], [c, apex + 0.8]]), roof); for (let k = 0; k < 6; k++) { const y = eave + (apex - eave) * k / 6; const hw = (x1 - x0) / 2 * (1 - k / 6); s += line(`M${r2(c - hw)} ${r2(y)}H${r2(c + hw)}`, '#5a2732', 0.2, 'opacity="0.6"'); } };
  s += `<rect x="12" y="10" width="3.4" height="9" fill="#8a4a44"/><rect x="27.4" y="8" width="2.4" height="6" fill="#8a4a44"/>`;
  house(9.8, 24, 9, 18, C.white, '#b5473c', '#8d86a8'); house(27, 36, 7, 13, '#f2dcc0', '#3f4d7d', '#8d86a8');
  for (const [x, y] of [[12.2, 3.4], [19, 3.4], [30.4, 2.6]]) s += `<rect x="${x}" y="${y}" width="2.4" height="3" fill="${C.ink}"/><rect class="glow" x="${x + 0.3}" y="${y + 0.3}" width="0.8" height="2.4" fill="${C.butter}"/><rect class="glow" x="${x + 1.3}" y="${y + 0.3}" width="0.8" height="2.4" fill="${C.butter}"/>`;
  s += `<rect x="15.8" y="0" width="2.2" height="4.6" fill="${C.redDk}"/><rect x="33" y="0" width="1.8" height="4" fill="#3b2f55"/>`;
  s += el(path([[-1, -2], [-1, 3.4], [3, 3.2], [6, 4.2], [9.4, 4.6], [9.4, 1.6], [24.4, 1.2], [24.4, 4.4], [26.8, 4.4], [26.8, 1], [36.2, 1], [36.4, 2], [41, 1.4], [41, -2]]), C.grass);
  for (let i = 0; i < 60; i++) s += line(`M${r2(R() * 39)} ${r2(R() * 1.2)}v${r2(0.8 + R())}`, C.grassLt, 0.24);
  return s;
}

function boatArt() {
  const R = rng(71);
  let s = `<rect x="58" y="0" width="40" height="40" fill="${C.white}"/>`;
  s += el(path([[60, 2], [94, 2], [93.6, 12.6], [78, 11.2], [60.5, 12.4]]), C.red) + el(path([[60, 2], [94, 2], [90, 7], [64, 6.6]]), C.redDk) + line('M61.8 11.2Q77 9.4 92.6 11.4', C.butter, 0.7);
  s += el(path([[78.1, 12.6], [92, 14.2], [78.1, 36]]), '#fdf6e6') + el(path([[78.1, 12.6], [92, 14.2], [78.1, 36]]), C.apricot, 'opacity="0.28"');
  s += el(path([[77.8, 12.6], [67.6, 15], [77.8, 34]]), '#f3c9a2') + el(path([[77.2, 11], [79, 11], [79, 38], [77.2, 38]]), '#4b3140');
  for (let y = 15; y < 32; y += 2.6) s += line(`M78.8 ${y}h${r2((36 - y) * 0.52)}`, '#c99a78', 0.22, 'opacity="0.8"');
  for (const [x, y] of [[81.5, 20], [82.8, 18]]) s += star(x + 1, y + 1, 1.5, C.coral);
  for (let i = 0; i < 24; i++) s += line(`M${r2(64 + R() * 24)} ${r2(4 + R() * 5)}h${r2(1 + R() * 2)}`, '#7a2430', 0.2, 'opacity="0.6"');
  return s;
}
function whaleArt() {
  const R = rng(81); let s = `<rect x="50" y="0" width="50" height="40" fill="#34486f"/>`;
  s += el(path([[74, 0], [100, 0], [100, 40], [74, 40]]), '#27375c');
  for (let i = 0; i < 70; i++) { const x = 56 + R() * 36, y = 5 + R() * 24; s += line(`M${r2(x)} ${r2(y)}q0.5 ${r2(0.8 + R())} ${r2(1 + R())} ${r2(1.2 + R())}`, '#6f86ab', 0.22, 'opacity="0.6"'); }
  s += line('M74 4C74 12 74 18 74 23', '#8fa3c0', 0.5) + line('M74 23C68 25 62 25.4 57 25.6', '#8fa3c0', 0.35) + line('M74 23C80 25 86 25.4 91 25.6', '#8fa3c0', 0.35);
  for (const [x, y] of [[70, 9], [78, 7], [66, 24], [83, 25.4], [72, 15]]) s += `<circle cx="${x}" cy="${y}" r="0.5" fill="#c9d3dc" opacity="0.8"/>`;
  return s;
}
function beamArt() {
  let s = `<rect x="-2" y="40" width="60" height="20" fill="#f9cf7c"/>` + el('M2 49.9L52 51.6L52 47.4L2 49.1Z', '#fde7ae') + el('M2 50.6L47 55L47 52.6Z', '#fbdc95') + el('M2 48.4L47 44L47 46.4Z', '#fbdc95');
  for (let i = 0; i < 9; i++) { const k = (i - 4) / 4; s += line(`M6 ${r2(49.5 + k * 1.5)}L50 ${r2(49.5 + k * 5)}`, '#f0a653', 0.2, 'opacity="0.8"'); }
  return s;
}
function moonArt() {
  const a = MOON.a, M = [MOON.R * Math.cos(a), MOON.R * Math.sin(a)], R = rng(91);
  let s = `<rect x="-40" y="-12" width="56" height="60" fill="#5a4f86"/>`;
  s += `<circle cx="${r2(M[0])}" cy="${r2(M[1])}" r="11" fill="#fbe6b0"/>`;
  for (let i = 0; i < 16; i++) { const q = R() * TAU, d = R() * 7.4, r = 0.4 + R() * 1.5; s += `<circle cx="${r2(M[0] + d * Math.cos(q))}" cy="${r2(M[1] + d * Math.sin(q))}" r="${r2(r)}" fill="#eec98c" opacity="0.75"/>`; }
  s += `<circle cx="${r2(M[0])}" cy="${r2(M[1])}" r="8.9" fill="none" stroke="#e0a860" stroke-width="0.4"/>`;
  // a soft crescent of shade on the far side
  const cres = []; for (let i = 0; i <= 24; i++) { const q = -1.15 + 2.3 * i / 24 - 0.5; cres.push([M[0] + 9 * Math.cos(q), M[1] + 9 * Math.sin(q)]); }
  for (let i = 24; i >= 0; i--) { const q = -1.15 + 2.3 * i / 24 - 0.5; cres.push([M[0] - 2.2 + 8.4 * Math.cos(q), M[1] + 1.2 + 8.4 * Math.sin(q)]); }
  s += el(path(cres), '#e9b26a', 'opacity="0.55"');
  for (let i = 0; i < 26; i++) { const q = -0.5 + (R() - 0.5) * 2, d = 5.5 + R() * 3; s += line(`M${r2(M[0] + d * Math.cos(q))} ${r2(M[1] + d * Math.sin(q))}l${r2(0.4 + R() * 0.8)} ${r2(0.5 + R() * 0.7)}`, '#c98f4e', 0.18, 'opacity="0.6"'); }
  return s;
}

/** SVG markup for one panel, in that panel's own mm coordinates with y up. */
export function panelArt(id) {
  const side = id.endsWith('.A') || id.endsWith('A') ? 'A' : 'B';
  const key = id.split('.')[0];
  switch (key) {
    case 'page': return seaArt(id === 'page.A' ? 'A' : 'B');
    case 'sky': return skyArt(side);
    case 'hills': return hillsArt(side);
    case 'island': {
      if (/top/.test(id)) return deckArt(side);
      return `<g transform="translate(-32 0)">${rockFacets(rng(id.length * 13 + (side === 'A' ? 1 : 2)), 60, DECK.h, null, side === 'B')}</g>`;
    }
    case 'village': return villageArt(side);
    case 'tower': return towerArt(side);
    case 'porch': {
      const roof = side === 'A';
      return roof ? `<rect x="0" y="-1" width="12" height="9" fill="#b5473c"/>${range(6).map((i) => line(`M${3.2 + i * 1.1} -1V8`, '#7a2c33', 0.25)).join('')}` : `<rect x="0" y="-1" width="12" height="9" fill="${C.white}"/><rect x="5" y="0" width="2.6" height="5" fill="${C.redDk}"/><circle cx="7" cy="2.4" r="0.25" fill="${C.gold}"/><rect x="3.4" y="2.4" width="1.1" height="1.6" fill="${C.butter}"/>`;
    }
    case 'beamL': case 'beamR': return beamArt();
    case 'cliff': return rockFacets(rng(side === 'A' ? 101 : 102), 60, 26, side === 'A' ? CLIFF_A : CLIFF_B, side === 'B');
    case 'jetty': {
      const planks = side === 'A';
      let s = `<rect x="10" y="-1" width="24" height="14" fill="${planks ? '#b98a62' : '#4a3340'}"/>`;
      for (let x = 14; x < 31; x += 1.6) s += planks ? line(`M${x} -1V12`, '#7a5544', 0.3) : `<rect x="${x}" y="-1" width="0.7" height="7" fill="#8a6450"/>`;
      return s + (planks ? line('M14 10.6H30', '#e6c091', 0.4) : line('M14 4.6H30', '#caa077', 0.5));
    }
    case 'skerry': return `<g transform="translate(8 ${side === 'B' ? -3 : 0})">${rockFacets(rng(side === 'A' ? 111 : 112), 30, 14, null, false)}</g>`;
    case 'wave1': case 'wave2': case 'wave3': return waveArt(key, side);
    case 'boat': return boatArt();
    case 'whale': return whaleArt();
    case 'moon': return moonArt();
    default: return '';
  }
}

/** Plain colors for reverse sides (the unprinted stock of each piece). */
export function backColor(id) {
  const k = id.split('.')[0];
  return { sky: '#d9cfc4', tower: '#e6dccb', island: '#cfc2b0', moon: '#e9dcc0', wave1: '#cfd6cd', wave2: '#c6d0ca', wave3: '#bccac6' }[k] || '#e2d8c6';
}

// ---------------------------------------------------------------- cover (front board), in page.A coordinates
const GLYPH = {
  L: 'M0 10V0H6', A: 'M0 0L4 10L8 0M1.4 3.4H6.6', N: 'M0 0V10L7 0V10', T: 'M0 10H8M4 10V0', E: 'M6 10H0V0H6M0 5H4.6', R: 'M0 0V10H3.4Q6.4 10 6.4 7.4Q6.4 4.9 3.4 4.9H0M3.4 4.9L6.8 0', O: 'M4.6 10Q9.2 10 9.2 5Q9.2 0 4.6 0Q0 0 0 5Q0 10 4.6 10Z', C: 'M8 8.6Q6.6 10 4.6 10Q0 10 0 5Q0 0 4.6 0Q6.6 0 8 1.4', K: 'M0 0V10M6.4 10L0 4.2M2.2 6.2L6.8 0',
};
const GW = { L: 6, A: 8, N: 7, T: 8, E: 6, R: 6.8, O: 9.2, C: 8, K: 6.8, ' ': 5 };
/** Cover in reader coordinates: x 0..150 from the spine, y -100..100. */
export function coverArt() {
  const R = rng(7), g = C.gold;
  let s = `<rect x="-10" y="-112" width="172" height="224" fill="#20305a"/>`;
  for (let i = 0; i < 900; i++) { const x = R() * 152, y = -103 + R() * 206; s += line(`M${r2(x)} ${r2(y)}${R() < 0.5 ? 'h' : 'v'}${r2(1 + R() * 2.4)}`, R() < 0.5 ? '#2a3c6b' : '#182548', 0.22, 'opacity="0.5"'); }
  s += `<rect x="9" y="-92" width="132" height="184" rx="3" fill="none" stroke="${g}" stroke-width="0.9"/><rect x="11.6" y="-89.4" width="126.8" height="178.8" rx="2" fill="none" stroke="${g}" stroke-width="0.35"/>`;
  const cx = 75, cy = 12;
  for (let i = 0; i < 28; i++) { const a = Math.PI * (i + 0.5) / 28, l = i % 2 ? 40 : 50; s += line(`M${r2(cx + 26 * Math.cos(a))} ${r2(cy + 26 * Math.sin(a))}L${r2(cx + l * Math.cos(a))} ${r2(cy + l * Math.sin(a))}`, g, 0.6); }
  s += `<circle cx="${cx}" cy="${cy}" r="22" fill="${C.coral}"/>`;
  for (const [y, h] of [[-9, 2.4], [-3.4, 1.8], [1.6, 1.2]]) s += `<rect x="50" y="${cy + y}" width="50" height="${h}" fill="#20305a"/>`;
  s += el(path([[67, -18], [83, -18], [80, 28], [82.6, 29.4], [82.6, 31.6], [78.6, 31.6], [78.6, 38], [80, 38], [75, 44], [70, 38], [71.4, 38], [71.4, 31.6], [67.4, 31.6], [67.4, 29.4], [70, 28]]), '#20305a') + line('M67 -18L70 28L67.4 29.4V31.6H71.4V38H70L75 44L80 38H78.6V31.6H82.6V29.4L80 28L83 -18', g, 0.8) + `<rect x="72.4" y="32.4" width="5.2" height="5" fill="${C.lamp}"/>` + line('M66.4 -6H83.6M67.4 8H82.4M68.6 20H81.4', g, 0.5);
  s += el(path([[38, -18], [46, -12], [54, -14], [62, -9], [75, -12], [88, -8], [98, -14], [106, -12], [112, -18]]), '#2c4a66');
  for (let k = 0; k < 4; k++) { let d = ''; for (let x = 26; x <= 124; x += 1) d += `${x === 26 ? 'M' : 'L'}${x} ${r2(-20 - k * 5 + 1.6 * Math.abs(Math.sin((x + k * 4) * 0.2)))}`; s += line(d, k % 2 ? g : '#7fb0a8', 0.6); }
  const word = (text, y, k) => { let w = 0; for (const ch of text) w += (GW[ch] + 3.4) * k; let x = cx - (w - 3.4 * k) / 2; for (const ch of text) { if (GLYPH[ch]) s += `<path transform="translate(${r2(x)} ${y}) scale(${k})" d="${GLYPH[ch]}" fill="none" stroke="${g}" stroke-width="1.15" stroke-linecap="round" stroke-linejoin="round"/>`; x += (GW[ch] + 3.4) * k; } };
  word('LANTERN', -62, 1.15); word('ROCK', -80, 1.15);
  for (const x of [22, 128]) s += star(x, -66, 2.4, g);
  for (const [x, y] of [[26, 70], [40, 78], [60, 72], [92, 80], [112, 70], [124, 78], [75, 74]]) s += star(x, y, 1.5, g);
  return s;
}

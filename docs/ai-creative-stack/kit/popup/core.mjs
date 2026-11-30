// popup core: closed-form kinematics of pop-up book mechanisms. Pure functions, no DOM, no Node APIs.
//
// Book frame (mm): the gutter runs along +y through the origin, z is up. At opening angle th (radians)
// the right page points along (sin th/2, 0, cos th/2) and the left page along (-sin th/2, 0, cos th/2).
//
// A crease is { O, d, uA, uB, theta, panelA, panelB }: two panels meeting on the line O + s d, with in-plane
// directions uA and uB perpendicular to d, and theta the interior angle between them. The orientation rule is
// nA = d x uA and nB = uB x d, where nA and nB point into the interior. Every mechanism is attached to a crease
// and returns new creases, so mechanisms nest to any depth.

export const DEG = Math.PI / 180;
const PI = Math.PI;

// ---------------------------------------------------------------- small vector kit
export const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
export const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
export const mul = (a, s) => [a[0] * s, a[1] * s, a[2] * s];
export const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
export const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
export const len = (a) => Math.hypot(a[0], a[1], a[2]);
export const norm = (a) => { const l = len(a); return [a[0] / l, a[1] / l, a[2] / l]; };
export const mad = (a, b, s) => [a[0] + b[0] * s, a[1] + b[1] * s, a[2] + b[2] * s];
/** cos w * u + sin w * n */
const swing = (u, n, w) => add(mul(u, Math.cos(w)), mul(n, Math.sin(w)));

export class SpecError extends Error {}
export class LockError extends Error {
  constructor(mech, theta, why) { super(`${mech} has no real solution at ${(theta / DEG).toFixed(2)} deg: ${why}`); this.mech = mech; this.theta = theta; }
}

// ---------------------------------------------------------------- triangle angles from side lengths
const SNAP = 1e-9;
/** Planar triangle: the angle between sides x and y opposite side z. Half-angle form, stable when flat. */
export function planarAngle(x, y, z) {
  const s = x + y + z;
  const n = (z - (x - y)) * (z + (x - y)), d = (x + y - z) * s;
  const tol = SNAP * s * s;
  if (n < -tol || d < -tol) return NaN;
  return 2 * Math.atan2(Math.sqrt(Math.max(0, n)), Math.sqrt(Math.max(0, d)));
}
/** Spherical triangle with sides a, b, c (radians): the angle opposite a. */
export function sphericalAngle(a, b, c) {
  const s = (a + b + c) / 2;
  const n = Math.sin(s - b) * Math.sin(s - c), d = Math.sin(s) * Math.sin(s - a);
  const tol = 1e-12;
  if (n < -tol || d < -tol) return NaN;
  return 2 * Math.atan2(Math.sqrt(Math.max(0, n)), Math.sqrt(Math.max(0, d)));
}

// ---------------------------------------------------------------- the two four-bar linkages
/**
 * Planar four-bar across a crease: glue lines at distance a on panel A and b on panel B, folded panels of width
 * wA and wB meeting in a ridge. Returns the outer fold angles (0 when the panel lies flat on the page pointing
 * away from the crease), the ridge angle and the glue-to-glue distance D.
 */
export function planarLinkage(a, b, wA, wB, theta, ridge = 'out') {
  let D = Math.sqrt((a - b) ** 2 + 4 * a * b * Math.sin(theta / 2) ** 2);
  D = Math.max(D, SNAP * (a + b + wA + wB));
  const alB = planarAngle(b, D, a), alA = planarAngle(a, D, b);
  const gaB = planarAngle(wB, D, wA), gaA = planarAngle(wA, D, wB);
  const sg = ridge === 'in' ? -1 : 1;
  return { outA: PI - (alA + sg * gaA), outB: PI - (alB + sg * gaB), ridge: planarAngle(wA, wB, D), D };
}
/** Spherical four-bar: glue lines at angles phiA and phiB from the crease, ridge at betaA and betaB from them. */
export function sphericalLinkage(phiA, phiB, betaA, betaB, theta, ridge = 'out') {
  const h = Math.sin((phiA - phiB) / 2) ** 2 + Math.sin(phiA) * Math.sin(phiB) * Math.sin(theta / 2) ** 2;
  const del = Math.max(2 * Math.asin(Math.sqrt(Math.min(1, Math.max(0, h)))), 1e-9);
  const alA = sphericalAngle(phiB, phiA, del), alB = sphericalAngle(phiA, phiB, del);
  const gaA = sphericalAngle(betaB, betaA, del), gaB = sphericalAngle(betaA, betaB, del);
  const sg = ridge === 'in' ? -1 : 1;
  return { outA: PI - (alA + sg * gaA), outB: PI - (alB + sg * gaB), ridge: sphericalAngle(del, betaA, betaB), del };
}

// ---------------------------------------------------------------- mechanisms
const num = (v, name, lo = -Infinity, hi = Infinity) => {
  if (typeof v !== 'number' || !Number.isFinite(v) || v < lo || v > hi) throw new SpecError(`${name} must be a number in [${lo}, ${hi}], got ${JSON.stringify(v)}`);
  return v;
};
const flipCrease = (c) => ({ ...c, d: mul(c.d, -1), uA: c.uB, uB: c.uA, panelA: c.panelB, panelB: c.panelA });

function solveParallel(m, c, out) {
  const { a, b, wA, wB } = m;
  const L = planarLinkage(a, b, wA, wB, c.theta, m.ridge);
  if (![L.outA, L.outB, L.ridge].every(Number.isFinite)) throw new LockError(m.id, out.theta, `a=${a} b=${b} wA=${wA} wB=${wB} cannot span the gap`);
  const nA = cross(c.d, c.uA), nB = cross(c.uB, c.d);
  const vA = swing(c.uA, nA, L.outA), vB = swing(c.uB, nB, L.outB);
  const oA = mad(c.O, c.uA, a), oB = mad(c.O, c.uB, b);
  const pa = `${m.id}.A`, pb = `${m.id}.B`;
  out.frames[pa] = { o: oA, x: c.d, y: vA, z: cross(c.d, vA) };
  out.frames[pb] = { o: oB, x: c.d, y: vB, z: cross(c.d, vB) };
  const R = mad(oA, vA, wA);
  const range = [m.s0, m.s1];
  out.hinges.push({ id: `${m.id}.ridge`, kind: 'ridge', panels: [pa, pb], line: [[0, wA], [1, wA]], lineB: [[0, wB], [1, wB]], range, angle: L.ridge, zIn: m.ridge === 'in' ? -1 : 1 });
  out.hinges.push({ id: `${m.id}.glueA`, kind: 'glue', panels: [c.panelA, pa], line: [[0, 0], [1, 0]], range, angle: L.outA });
  out.hinges.push({ id: `${m.id}.glueB`, kind: 'glue', panels: [c.panelB, pb], line: [[0, 0], [1, 0]], range, angle: L.outB });
  const K = out.creases;
  K[`${m.id}.outerB`] = { O: oB, d: c.d, uB: c.uB, uA: vB, theta: L.outB, panelB: c.panelB, panelA: pb };
  K[`${m.id}.innerB`] = { O: oB, d: c.d, uB: vB, uA: mul(c.uB, -1), theta: PI - L.outB, panelB: pb, panelA: c.panelB };
  K[`${m.id}.outerA`] = { O: oA, d: c.d, uB: vA, uA: c.uA, theta: L.outA, panelB: pa, panelA: c.panelA };
  K[`${m.id}.innerA`] = { O: oA, d: c.d, uB: mul(c.uA, -1), uA: vA, theta: PI - L.outA, panelB: c.panelA, panelA: pa };
  K[`${m.id}.ridge`] = m.ridge === 'in'
    ? { O: R, d: c.d, uB: mul(vB, -1), uA: mul(vA, -1), theta: L.ridge, panelB: pb, panelA: pa }
    : { O: R, d: c.d, uB: mul(vA, -1), uA: mul(vB, -1), theta: L.ridge, panelB: pa, panelA: pb };
}

function solveVfold(m, c0, out) {
  const c = m.dir === -1 ? flipCrease(c0) : c0;
  const { phiA, phiB, betaA, betaB } = m.rad;
  const L = sphericalLinkage(phiA, phiB, betaA, betaB, c.theta, m.ridge);
  if (![L.outA, L.outB, L.ridge].every(Number.isFinite)) throw new LockError(m.id, out.theta, 'the folded panels cannot reach each other');
  const O = mad(c0.O, c0.d, m.at);
  const nA = cross(c.d, c.uA), nB = cross(c.uB, c.d);
  const p = swing(c.d, c.uA, phiA), q = swing(c.d, c.uB, phiB);
  const wA = sub(mul(c.uA, Math.cos(phiA)), mul(c.d, Math.sin(phiA))), wB = sub(mul(c.uB, Math.cos(phiB)), mul(c.d, Math.sin(phiB)));
  const vA = swing(wA, nA, L.outA), vB = swing(wB, nB, L.outB);
  const rA = swing(p, vA, betaA), rB = swing(q, vB, betaB);
  const pa = `${m.id}.A`, pb = `${m.id}.B`;
  out.frames[pa] = { o: O, x: p, y: vA, z: cross(p, vA) };
  out.frames[pb] = { o: O, x: q, y: vB, z: cross(q, vB) };
  out.hinges.push({ id: `${m.id}.ridge`, kind: 'ridge', panels: [pa, pb], line: [[0, 0], [Math.cos(betaA), Math.sin(betaA)]], lineB: [[0, 0], [Math.cos(betaB), Math.sin(betaB)]], range: [0, m.ridgeLength], angle: L.ridge, zIn: m.ridge === 'in' ? -1 : 1 });
  out.hinges.push({ id: `${m.id}.glueA`, kind: 'glue', panels: [c.panelA, pa], line: [[0, 0], [1, 0]], range: [0, m.lengthA], angle: L.outA });
  out.hinges.push({ id: `${m.id}.glueB`, kind: 'glue', panels: [c.panelB, pb], line: [[0, 0], [1, 0]], range: [0, m.lengthB], angle: L.outB });
  const tA = norm(sub(p, mul(rA, dot(p, rA)))), tB = norm(sub(q, mul(rB, dot(q, rB))));
  const K = out.creases;
  K[`${m.id}.outerA`] = { O, d: p, uB: vA, uA: wA, theta: L.outA, panelB: pa, panelA: c.panelA };
  K[`${m.id}.innerA`] = { O, d: p, uB: mul(wA, -1), uA: vA, theta: PI - L.outA, panelB: c.panelA, panelA: pa };
  K[`${m.id}.outerB`] = { O, d: q, uB: wB, uA: vB, theta: L.outB, panelB: c.panelB, panelA: pb };
  K[`${m.id}.innerB`] = { O, d: q, uB: vB, uA: mul(wB, -1), theta: PI - L.outB, panelB: pb, panelA: c.panelB };
  K[`${m.id}.ridge`] = m.ridge === 'in'
    ? { O, d: rA, uB: tB, uA: tA, theta: L.ridge, panelB: pb, panelA: pa }
    : { O, d: rA, uB: tA, uA: tB, theta: L.ridge, panelB: pa, panelA: pb };
}

/** A floating layer: a tent on the crease (foot distance e, height h) plus one parallelogram on each side. */
function solveFloating(m, c, out) {
  const { e, h, span, s0, s1, id } = m;
  solveParallel({ id: `${id}.tent`, a: e, b: e, wA: h, wB: h, s0: m.t0, s1: m.t1, ridge: 'out' }, c, out);
  const K = out.creases;
  const box = { id, span, h, s0, s1 };
  solveBox({ ...box, side: 'B' }, K[`${id}.tent.outerB`], out);
  solveBox({ ...box, side: 'A' }, K[`${id}.tent.outerA`], out);
  K[`${id}.top`] = { O: out.frames[`${id}.topB`].o, d: c.d, uA: c.uA, uB: c.uB, theta: c.theta, panelA: `${id}.topA`, panelB: `${id}.topB` };
  out.hinges.push({ id: `${id}.fold`, kind: 'ridge', panels: [`${id}.topA`, `${id}.topB`], line: [[0, 0], [1, 0]], lineB: [[0, 0], [1, 0]], range: [s0, s1], angle: c.theta, zIn: 1 });
}
function solveBox(m, c, out) {
  // Parallelogram with sides span (on the page) and h (on the tent wall). The deck starts at the wall's top edge.
  const onA = m.side === 'A';
  const L = onA ? planarLinkage(m.span, m.h, m.h, m.span, c.theta) : planarLinkage(m.h, m.span, m.span, m.h, c.theta);
  if (![L.outA, L.outB, L.ridge].every(Number.isFinite)) throw new LockError(m.id, out.theta, 'parallelogram cannot close');
  const uPage = onA ? c.uA : c.uB, uWall = onA ? c.uB : c.uA;
  const pagePanel = onA ? c.panelA : c.panelB, wallPanel = onA ? c.panelB : c.panelA;
  const nB = cross(c.uB, c.d), nA = cross(c.d, c.uA);
  const nPage = onA ? nA : nB, nWall = onA ? nB : nA;
  const leg = `${m.id}.leg${m.side}`, top = `${m.id}.top${m.side}`;
  const outLeg = onA ? L.outA : L.outB, outTop = onA ? L.outB : L.outA;
  const oLeg = mad(c.O, uPage, m.span), vLeg = swing(uPage, nPage, outLeg);
  const oTop = mad(c.O, uWall, m.h), vTop = swing(uWall, nWall, outTop);
  out.frames[leg] = { o: oLeg, x: c.d, y: vLeg, z: cross(c.d, vLeg) };
  out.frames[top] = { o: oTop, x: c.d, y: vTop, z: cross(c.d, vTop) };
  const range = [m.s0, m.s1];
  out.hinges.push({ id: `${m.id}.edge${m.side}`, kind: 'ridge', panels: [leg, top], line: [[0, m.h], [1, m.h]], lineB: [[0, m.span], [1, m.span]], range, angle: L.ridge, zIn: onA ? 1 : -1 });
  out.hinges.push({ id: `${m.id}.foot${m.side}`, kind: 'glue', panels: [pagePanel, leg], line: [[0, 0], [1, 0]], range, angle: outLeg });
  out.hinges.push({ id: `${m.id}.seat${m.side}`, kind: 'glue', panels: [wallPanel, top], line: [[0, 0], [1, 0]], range, angle: outTop, seat: true });
  const K = out.creases;
  if (onA) {
    K[`${m.id}.outerA`] = { O: oLeg, d: c.d, uB: vLeg, uA: uPage, theta: outLeg, panelB: leg, panelA: pagePanel };
  } else {
    K[`${m.id}.outerB`] = { O: oLeg, d: c.d, uB: uPage, uA: vLeg, theta: outLeg, panelB: pagePanel, panelA: leg };
  }
}

/**
 * A pull-strip rotor riding on one panel of a crease. The strip is glued to the other panel at distance `anchor`
 * from the crease, passes through a slot in the carrier at distance `slot`, then runs flat along the carrier to a
 * pin. Opening the crease changes the chord anchor-slot, so the pin slides and turns a disc about `pivot`
 * (pin in a radial slot: turn = atan2 of the pin seen from the pivot). Strip length is conserved.
 */
function solveRotor(m, c, out) {
  const onA = m.carrier === 'A';
  const carrier = onA ? c.panelA : c.panelB;
  const uC = onA ? c.uA : c.uB, uQ = onA ? c.uB : c.uA;
  const chord = Math.sqrt((m.anchor - m.slot) ** 2 + 4 * m.anchor * m.slot * Math.sin(c.theta / 2) ** 2);
  const yPin = m.slot + (m.length - chord);
  const dx = m.x - m.pivot[0], dy = yPin - m.pivot[1];
  const turn = Math.atan2(dy, dx);
  const zl = cross(c.d, uC);
  const P = mad(mad(c.O, c.d, m.pivot[0]), uC, m.pivot[1]);
  out.frames[`${m.id}.disc`] = { o: mad(P, zl, m.lift), x: swing(c.d, uC, turn), y: add(mul(c.d, -Math.sin(turn)), mul(uC, Math.cos(turn))), z: zl };
  const base = mad(c.O, c.d, m.x);
  const A0 = mad(base, uQ, m.anchor), S0 = mad(base, uC, m.slot), P0 = mad(base, uC, yPin);
  out.straps.push({ id: m.id, mech: m.id, anchor: A0, slot: S0, pin: P0, chord, slide: yPin - m.slot, length: m.length, measured: len(sub(A0, S0)) + dot(sub(P0, S0), uC), pinRadius: Math.hypot(dx, dy), turn, width: m.stripWidth, d: c.d, u: uC, carrier, anchorPanel: onA ? c.panelB : c.panelA, limits: m.pinRange });
}

// ---------------------------------------------------------------- spec
const circle = (r, n = 48) => Array.from({ length: n }, (_, i) => [r * Math.cos(2 * PI * i / n), r * Math.sin(2 * PI * i / n)]);
const isPoly = (p) => Array.isArray(p) && p.length >= 3 && p.every((q) => Array.isArray(q) && q.length === 2 && q.every(Number.isFinite));

/** Validate a spec and fill in defaults. Returns { spec, mechs, panels, pieces }. Throws SpecError. */
export function compile(raw) {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) throw new SpecError('spec must be an object');
  const spec = JSON.parse(JSON.stringify(raw));
  if (!spec.page || typeof spec.page !== 'object') throw new SpecError('page {width, depth} is required');
  const W = num(spec.page.width, 'page.width', 1, 2000), D = num(spec.page.depth, 'page.depth', 1, 2000);
  spec.open = num(spec.open ?? 180, 'open', 10, 180);
  spec.paper = { thickness: 0.35, ...(spec.paper || {}) };
  num(spec.paper.thickness, 'paper.thickness', 0.01, 5);
  spec.anchor = spec.anchor ?? 'right';
  if (!['right', 'left', 'symmetric'].includes(spec.anchor)) throw new SpecError(`anchor must be right, left or symmetric, got ${spec.anchor}`);
  spec.contacts = spec.contacts || [];
  spec.mechanisms = spec.mechanisms || [];
  if (!Array.isArray(spec.mechanisms) || !Array.isArray(spec.contacts)) throw new SpecError('mechanisms and contacts must be lists');
  const panels = {}, mechs = [], ids = new Set(), pieces = [];
  const rect = [[-D / 2, 0], [D / 2, 0], [D / 2, W], [-D / 2, W]];
  panels['page.A'] = { id: 'page.A', kind: 'page', outline: rect, holes: spec.page.holesA || [], front: 1, body: 'page.A', art: 'page.A', lift: 0 };
  panels['page.B'] = { id: 'page.B', kind: 'page', outline: rect, holes: spec.page.holesB || [], front: -1, body: 'page.B', art: 'page.B', lift: 0 };
  const addPanel = (id, p) => { if (panels[id]) throw new SpecError(`duplicate panel ${id}`); panels[id] = { id, body: id, lift: 0, holes: [], art: id, ...p }; };
  const shape = (m, key, fallback) => {
    const o = m.panels && m.panels[key] ? m.panels[key] : {};
    const outline = o.outline || fallback;
    if (!isPoly(outline)) throw new SpecError(`${m.id}.${key}: outline must be a list of [x, y] points`);
    for (const h of o.holes || []) if (!isPoly(h)) throw new SpecError(`${m.id}.${key}: hole must be a list of [x, y] points`);
    return { outline, holes: o.holes || [], art: o.art || `${m.id}.${key}`, mech: m.id };
  };
  const span = (m) => { num(m.s0, `${m.id}.s0`); num(m.s1, `${m.id}.s1`); if (m.s1 <= m.s0) throw new SpecError(`${m.id}: s1 must exceed s0`); };
  for (const m of spec.mechanisms) {
    if (!m || !m.id || ids.has(m.id) || m.id === 'page' || /[^a-z0-9_-]/i.test(m.id)) throw new SpecError(`mechanism id missing, reused or not plain: ${m && m.id}`);
    ids.add(m.id);
    if (m.type !== 'arm') m.on = m.on || 'spine';
    if (m.face !== undefined && !['inside', 'outside'].includes(m.face)) throw new SpecError(`${m.id}.face must be inside or outside`);
    const inside = m.face === 'inside';
    const fA = inside ? 1 : -1, fB = inside ? -1 : 1;
    if (m.type === 'parallel') {
      for (const k of ['a', 'b', 'wA', 'wB']) num(m[k], `${m.id}.${k}`, 1e-6, 5000);
      span(m);
      m.ridge = m.ridge ?? 'out'; if (!['in', 'out'].includes(m.ridge)) throw new SpecError(`${m.id}.ridge must be in or out`);
      addPanel(`${m.id}.A`, { kind: 'fold', front: fA, ...shape(m, 'A', [[m.s0, 0], [m.s1, 0], [m.s1, m.wA], [m.s0, m.wA]]) });
      addPanel(`${m.id}.B`, { kind: 'fold', front: fB, ...shape(m, 'B', [[m.s0, 0], [m.s1, 0], [m.s1, m.wB], [m.s0, m.wB]]) });
      pieces.push({ id: m.id, mech: m.id, chain: [{ panel: `${m.id}.A`, kind: 'strip', width: m.wA, up: true }, { panel: `${m.id}.B`, kind: 'strip', width: m.wB, up: false }], mirror: !inside, range: [m.s0, m.s1] });
    } else if (m.type === 'vfold') {
      num(m.at, `${m.id}.at`); m.dir = m.dir ?? 1; if (m.dir !== 1 && m.dir !== -1) throw new SpecError(`${m.id}.dir must be 1 or -1`);
      m.phiA = m.phiA ?? m.phi; m.phiB = m.phiB ?? m.phi; m.betaA = m.betaA ?? m.beta; m.betaB = m.betaB ?? m.beta;
      for (const k of ['phiA', 'phiB', 'betaA', 'betaB']) num(m[k], `${m.id}.${k}`, 0.5, 179.5);
      m.rad = { phiA: m.phiA * DEG, phiB: m.phiB * DEG, betaA: m.betaA * DEG, betaB: m.betaB * DEG };
      m.ridge = m.ridge ?? 'out'; if (!['in', 'out'].includes(m.ridge)) throw new SpecError(`${m.id}.ridge must be in or out`);
      m.length = m.length ?? 40; m.lengthA = m.lengthA ?? m.length; m.lengthB = m.lengthB ?? m.length; m.ridgeLength = m.ridgeLength ?? 30;
      const quad = (L, be) => [[0, 0], [L, 0], [L + m.ridgeLength * Math.cos(be), m.ridgeLength * Math.sin(be)], [m.ridgeLength * Math.cos(be), m.ridgeLength * Math.sin(be)]];
      addPanel(`${m.id}.A`, { kind: 'fold', front: fA, ...shape(m, 'A', quad(m.lengthA, m.rad.betaA)) });
      addPanel(`${m.id}.B`, { kind: 'fold', front: fB, ...shape(m, 'B', quad(m.lengthB, m.rad.betaB)) });
      pieces.push({ id: m.id, mech: m.id, chain: [{ panel: `${m.id}.A`, kind: 'fan', beta: m.rad.betaA }, { panel: `${m.id}.B`, kind: 'fan', beta: m.rad.betaB }], mirror: !inside, lengths: [m.lengthA, m.lengthB] });
    } else if (m.type === 'floating') {
      for (const k of ['e', 'h', 'span']) num(m[k], `${m.id}.${k}`, 1e-6, 5000);
      span(m);
      if (m.h < m.e) throw new SpecError(`${m.id}: h must be at least e`);
      m.t0 = m.t0 ?? m.s0; m.t1 = m.t1 ?? m.s1;
      const r = (w, s0 = m.s0, s1 = m.s1) => [[s0, 0], [s1, 0], [s1, w], [s0, w]];
      addPanel(`${m.id}.tent.A`, { kind: 'fold', front: -1, ...shape(m, 'wallA', r(m.h, m.t0, m.t1)) });
      addPanel(`${m.id}.tent.B`, { kind: 'fold', front: 1, ...shape(m, 'wallB', r(m.h, m.t0, m.t1)) });
      addPanel(`${m.id}.legA`, { kind: 'fold', front: -1, ...shape(m, 'legA', r(m.h)) });
      addPanel(`${m.id}.legB`, { kind: 'fold', front: 1, ...shape(m, 'legB', r(m.h)) });
      addPanel(`${m.id}.topA`, { kind: 'fold', front: 1, ...shape(m, 'topA', r(m.span)) });
      addPanel(`${m.id}.topB`, { kind: 'fold', front: -1, ...shape(m, 'topB', r(m.span)) });
      pieces.push({ id: `${m.id}-tent`, mech: m.id, chain: [{ panel: `${m.id}.tent.A`, kind: 'strip', width: m.h, up: true }, { panel: `${m.id}.tent.B`, kind: 'strip', width: m.h, up: false }], mirror: true, range: [m.t0, m.t1] });
      pieces.push({ id: `${m.id}-deck`, mech: m.id, chain: [{ panel: `${m.id}.legA`, kind: 'strip', width: m.h, up: true }, { panel: `${m.id}.topA`, kind: 'strip', width: m.span, up: false }, { panel: `${m.id}.topB`, kind: 'strip', width: m.span, up: true }, { panel: `${m.id}.legB`, kind: 'strip', width: m.h, up: false }], mirror: true, range: [m.s0, m.s1] });
    } else if (m.type === 'arm') {
      if (!m.panel) throw new SpecError(`${m.id}: arm needs panel`);
      num(m.layer ?? 1, `${m.id}.layer`);
      if (!isPoly(m.outline)) throw new SpecError(`${m.id}: arm needs an outline`);
      if (m.tab !== undefined) { // a hand-pulled tab: the arm hangs on a pin that slides and turns in the plane of its panel
        if (!m.tab || !Array.isArray(m.tab.pin) || m.tab.pin.length !== 2 || !m.tab.pin.every(Number.isFinite)) throw new SpecError(`${m.id}.tab.pin must be [x, y]`);
        m.tab.from = num(m.tab.from ?? 170, `${m.id}.tab.from`, 0, 180);
      }
      addPanel(`${m.id}.arm`, { kind: 'arm', outline: m.outline, holes: m.holes || [], rides: m.panel, layer: m.layer ?? 1, art: m.art || `${m.id}.arm`, mech: m.id, tab: m.tab });
      pieces.push({ id: m.id, mech: m.id, chain: [{ panel: `${m.id}.arm`, kind: 'flat' }], mirror: false });
    } else if (m.type === 'rotor') {
      m.carrier = m.carrier ?? 'B'; if (!['A', 'B'].includes(m.carrier)) throw new SpecError(`${m.id}.carrier must be A or B`);
      for (const k of ['anchor', 'slot', 'length']) num(m[k], `${m.id}.${k}`, 1e-6, 5000);
      num(m.x, `${m.id}.x`); if (!Array.isArray(m.pivot) || m.pivot.length !== 2 || !m.pivot.every(Number.isFinite)) throw new SpecError(`${m.id}.pivot must be [x, y]`);
      m.stripWidth = m.stripWidth ?? 6; m.lift = m.lift ?? 0;
      m.pinRange = m.pinRange || [0.5, 1e6];
      m.outline = m.outline || circle(10);
      if (!isPoly(m.outline)) throw new SpecError(`${m.id}.outline must be a polygon`);
      addPanel(`${m.id}.disc`, { kind: 'disc', outline: m.outline, holes: m.holes || [], front: m.front ?? 1, lift: m.lift, art: m.art || `${m.id}.disc`, mech: m.id });
      pieces.push({ id: m.id, mech: m.id, chain: [{ panel: `${m.id}.disc`, kind: 'flat' }], mirror: false, strap: { length: m.length, width: m.stripWidth } });
    } else throw new SpecError(`${m.id}: unknown type ${m.type}`);
    mechs.push(m);
  }
  for (const p of Object.values(panels)) {
    if (p.kind !== 'arm') continue;
    const host = panels[p.rides];
    if (!host || host.kind === 'arm') throw new SpecError(`${p.id}: no foldable panel called ${p.rides}`);
    p.front = host.front; p.body = p.rides; p.lift = p.layer * spec.paper.thickness * 1.02 * host.front;
  }
  for (const id of Object.keys((spec.film && spec.film.tabs) || {})) if (!panels[`${id}.arm`] || !panels[`${id}.arm`].tab) throw new SpecError(`film.tabs names ${id}, which is not an arm with a tab`);
  return { spec, mechs, panels, pieces };
}

/**
 * Pull the tabs: move each named arm in the plane of its own panel. `tabs` is { id: { dx, dy, deg } }, with the pin
 * moved by (dx, dy) mm and the sheet turned about it. Changes `frames` in place; the sheet stays rigid and in its layer.
 */
export function moveTabs(K, frames, tabs) {
  for (const [id, q] of Object.entries(tabs || {})) {
    if (!q.dx && !q.dy && !q.deg) continue;
    const P = K.panels[`${id}.arm`], f = frames[P.id], a = q.deg * DEG, c = Math.cos(a), s = Math.sin(a), [px, py] = P.tab.pin;
    const x = f.x.map((v, i) => v * c + f.y[i] * s), y = f.y.map((v, i) => v * c - f.x[i] * s);
    frames[P.id] = { ...f, x, y, o: f.o.map((v, i) => v + f.x[i] * (px + q.dx) + f.y[i] * (py + q.dy) - x[i] * px - y[i] * py) };
  }
  return frames;
}

/** Solve every panel frame at opening angle `deg`. Frames map local (x, y, z) to o + x X + y Y + z Z. */
export function solve(K, deg) {
  const theta = deg * DEG, { spec } = K;
  const s = Math.sin(theta / 2), c = Math.cos(theta / 2);
  const uA = [-s, 0, c], uB = [s, 0, c], d = [0, 1, 0], O = [0, 0, 0];
  const out = { theta, deg, frames: {}, creases: {}, hinges: [], straps: [] };
  out.frames['page.A'] = { o: O, x: d, y: uA, z: cross(d, uA) };
  out.frames['page.B'] = { o: O, x: d, y: uB, z: cross(d, uB) };
  out.creases.spine = { O, d, uA, uB, theta, panelA: 'page.A', panelB: 'page.B' };
  const D = spec.page.depth;
  out.hinges.push({ id: 'spine', kind: 'ridge', panels: ['page.A', 'page.B'], line: [[0, 0], [1, 0]], lineB: [[0, 0], [1, 0]], range: [-D / 2, D / 2], angle: theta, zIn: 1 });
  for (const m of K.mechs) {
    if (m.type === 'arm') continue;
    const cr = out.creases[m.on];
    if (!cr) throw new SpecError(`${m.id}: no crease called ${m.on}; known so far: ${Object.keys(out.creases).join(', ')}`);
    if (m.type === 'parallel') solveParallel(m, cr, out);
    else if (m.type === 'vfold') solveVfold(m, cr, out);
    else if (m.type === 'floating') solveFloating(m, cr, out);
    else if (m.type === 'rotor') solveRotor(m, cr, out);
  }
  for (const p of Object.values(K.panels)) {
    if (p.kind !== 'arm') continue;
    const f = out.frames[p.rides];
    out.frames[p.id] = { ...f, o: mad(f.o, f.z, p.lift) };
  }
  return out;
}

export const at = (f, x, y, z = 0) => [f.o[0] + f.x[0] * x + f.y[0] * y + f.z[0] * z, f.o[1] + f.x[1] * x + f.y[1] * y + f.z[1] * z, f.o[2] + f.x[2] * x + f.y[2] * y + f.z[2] * z];
export const toLocal = (f, p) => { const v = sub(p, f.o); return [dot(v, f.x), dot(v, f.y), dot(v, f.z)]; };

/** Rotation about the gutter that puts the anchored page flat on the table. */
export function anchorAngle(spec, deg) {
  const half = (90 - deg / 2) * DEG;
  return spec.anchor === 'right' ? half : spec.anchor === 'left' ? -half : 0;
}
export const rotY = (p, a) => [p[0] * Math.cos(a) + p[2] * Math.sin(a), p[1], -p[0] * Math.sin(a) + p[2] * Math.cos(a)];
export const anchorFrame = (f, a) => ({ o: rotY(f.o, a), x: rotY(f.x, a), y: rotY(f.y, a), z: rotY(f.z, a) });
/** solve(), then turn the whole book so that the anchored page lies on the table. */
export function solveAnchored(K, deg) {
  const r = solve(K, deg), a = anchorAngle(K.spec, deg);
  const frames = {};
  for (const [k, f] of Object.entries(r.frames)) frames[k] = anchorFrame(f, a);
  const straps = r.straps.map((s) => ({ ...s, anchor: rotY(s.anchor, a), slot: rotY(s.slot, a), pin: rotY(s.pin, a), d: rotY(s.d, a), u: rotY(s.u, a) }));
  return { ...r, frames, straps };
}

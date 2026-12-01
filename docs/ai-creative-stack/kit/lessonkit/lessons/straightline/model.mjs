// The Peaucellier-Lipkin linkage: seven hinged rods that turn a circle into a straight line. Pure: equal inputs and
// seconds give equal state.
//
// World frame: millimetres, x right, y up, angles in degrees. The fixed pin O is the origin. The crank pin M is fixed
// straight above it at (0, base). The crank carries the red joint P around M; `swing` is its angle from straight up,
// clockwise positive. Two long rods join O to the joints A and C, and four short rods make the diamond A P C Q.
export const version = '1.0.0';

export const LONG = 100;             // mm, rods O-A and O-C
export const REACH_MARGIN = 4;       // mm kept between P and the place where the rods would lock straight
export const PERIOD = 8;             // seconds for one swing to and fro

export const LIMITS = { crank: { min: 28, max: 37 }, base: { min: 28, max: 37 }, short: { min: 56, max: 64 } };

function guard(inputs, seconds) {
  if (inputs === null || typeof inputs !== 'object') throw new RangeError('inputs must be an object');
  for (const key of Object.keys(inputs)) if (!Object.hasOwn(LIMITS, key)) throw new RangeError(`unknown input ${key}`);
  for (const [key, l] of Object.entries(LIMITS)) {
    const v = inputs[key];
    if (typeof v !== 'number' || !Number.isFinite(v)) throw new RangeError(`${key} must be a finite number`);
    if (v < l.min || v > l.max) throw new RangeError(`${key} must be from ${l.min} to ${l.max} mm`);
  }
  if (typeof seconds !== 'number' || !Number.isFinite(seconds) || seconds < 0) throw new RangeError('seconds must be a finite number, 0 or more');
}

const DEG = 180 / Math.PI;

/** Where everything is for one crank angle (radians, clockwise from straight up). */
function pose({ crank, base, short }, swing) {
  const P = { x: crank * Math.sin(swing), y: base + crank * Math.cos(swing) };
  const op = Math.hypot(P.x, P.y);
  const ux = P.x / op, uy = P.y / op;                // from O toward P; Q lies on the same ray by symmetry
  const power = LONG * LONG - short * short;
  const oq = power / op;
  const Q = { x: ux * oq, y: uy * oq };
  const mid = (op + oq) / 2;                         // the diamond's center
  const half = Math.sqrt(LONG * LONG - mid * mid);   // half of its other diagonal
  const A = { x: ux * mid - uy * half, y: uy * mid + ux * half };
  const C = { x: ux * mid + uy * half, y: uy * mid - ux * half };
  return { P, Q, A, C, op, oq, mid, half };
}

/** The crank may swing until P would come within reach + margin of O. */
export function swingLimit({ crank, base, short }) {
  const near = LONG - short + REACH_MARGIN;
  return Math.acos(Math.min(1, Math.max(-1, (near * near - crank * crank - base * base) / (2 * crank * base))));
}

export function sample(inputs, seconds) {
  guard(inputs, seconds);
  const { crank, base, short } = inputs;
  const limit = swingLimit(inputs);
  const swing = limit * Math.sin((2 * Math.PI * seconds) / PERIOD);
  const p = pose(inputs, swing);
  const power = LONG * LONG - short * short;

  // The pen's whole path, sampled evenly in crank angle, and how far it bows from straight.
  const N = 72;
  const points = Array.from({ length: N + 1 }, (_, i) => { const q = pose(inputs, -limit + (2 * limit * i) / N).Q; return { x: q.x, y: q.y }; });
  const top = power / (base + crank);                // the pen's height when the crank points straight up
  const end = points[N];
  const bow = end.y - top;
  const bend = Math.abs(bow) < 0.005 ? 'straight' : bow > 0 ? 'up' : 'down';

  return {
    O: { x: 0, y: 0 }, M: { x: 0, y: base }, P: p.P, Q: p.Q, A: p.A, C: p.C,
    crank: { length: crank, swing: swing * DEG, limit: limit * DEG, orient: 90 - swing * DEG },
    rods: { long: LONG, short, base },
    dist: { op: p.op, oq: p.oq, product: p.op * p.oq, power, angle: Math.atan2(p.P.y, p.P.x) * DEG },
    diamond: { mid: p.mid, half: p.half },
    pen: { x: p.Q.x, y: p.Q.y, off: p.Q.y - top },
    path: { points, top, bow, bend, span: 2 * end.x, ends: bend === 'straight' ? 'in a straight line' : bend === 'up' ? 'in an arc with its ends up' : 'in an arc with its ends down' },
    circle: { gap: Math.abs(base - crank) },         // how far the red circle misses the pin O
  };
}

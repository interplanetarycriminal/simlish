// Two external spur gears with real involute teeth. Pure: equal inputs and seconds give equal state.
//
// World frame: millimetres, x right, y up, angles in degrees and counterclockwise positive. The pitch point, where the
// two pitch circles touch, is the origin. The driver's center is at (-r1, 0), the driven gear's at (r2, 0).
export const version = '1.0.0';

export const MODULE = 2;            // mm of pitch diameter per tooth
export const PRESSURE_DEG = 20;
export const ADDENDUM = 1;          // in modules
export const DEDENDUM = 1.25;
export const TIP_RADIUS = 0.38;     // of the cutter that leaves the root fillet, in modules
export const BACKLASH = 0.06;       // mm on the pitch circle, shared by both gears

export const LIMITS = {
  driver_teeth: { min: 18, max: 36, integer: true },
  driven_teeth: { min: 18, max: 54, integer: true },
  driver_rpm: { min: 1, max: 15 },
};

function guard(inputs, seconds) {
  if (inputs === null || typeof inputs !== 'object') throw new RangeError('inputs must be an object');
  for (const key of Object.keys(inputs)) if (!Object.hasOwn(LIMITS, key)) throw new RangeError(`unknown input ${key}`);
  for (const [key, l] of Object.entries(LIMITS)) {
    const v = inputs[key];
    if (typeof v !== 'number' || !Number.isFinite(v)) throw new RangeError(`${key} must be a finite number`);
    if (v < l.min || v > l.max) throw new RangeError(`${key} must be from ${l.min} to ${l.max}`);
    if (l.integer && !Number.isInteger(v)) throw new RangeError(`${key} must be a whole number`);
  }
  if (typeof seconds !== 'number' || !Number.isFinite(seconds) || seconds < 0) throw new RangeError('seconds must be a finite number, 0 or more');
}

const DEG = 180 / Math.PI;
const ALPHA = PRESSURE_DEG / DEG;
const PITCH = Math.PI * MODULE;                     // circular pitch, mm
const THICKNESS = PITCH / 2 - BACKLASH / 2;         // tooth thickness on the pitch circle, mm

/** Radii of one gear, mm. */
export function radii(teeth) {
  const pitch = (MODULE * teeth) / 2;
  return { pitch, base: pitch * Math.cos(ALPHA), tip: pitch + ADDENDUM * MODULE, root: pitch - DEDENDUM * MODULE };
}

/**
 * One side of one tooth space, from the root to the tip, as points [radius, angle from the space center].
 * The shape is the envelope of a straight-sided rack cutter with a rounded tip rolling on the pitch circle, which is
 * how a hob cuts a gear. Nothing here uses the involute formula; checks.mjs compares the result with it.
 */
function cutFlank(teeth) {
  const { pitch: r, tip } = radii(teeth);
  const half = PITCH / 4 + BACKLASH / 4;            // half width of the cutter tooth on the pitch line
  const depth = DEDENDUM * MODULE, rho = TIP_RADIUS * MODULE;
  const cy = depth - rho, cx = half - cy * Math.tan(ALPHA) - rho / Math.cos(ALPHA);
  const points = [];
  // A point of the cutter at (x, y), touching while the pitch point is at p along the rack, in gear polar coordinates.
  const add = (x, y, p) => {
    const dx = x - p, dy = r - y;                   // from the gear center, which sits at (p, r)
    points.push([Math.hypot(dx, dy), Math.atan2(dx, dy) + p / r]);
  };
  // Fillet: the envelope of the cutter's rounded corner, from the root circle to where the straight side takes over.
  const tangentY = cy + rho * Math.sin(ALPHA);
  const pEnd = half - tangentY / (Math.sin(ALPHA) * Math.cos(ALPHA));
  const N = 9;
  for (let i = 0; i <= N; i++) {
    const p = cx + ((pEnd - cx) * i) / N;
    const dx = cx - p, dy = cy, d = Math.hypot(dx, dy);
    add(cx + (rho * dx) / d, cy + (rho * dy) / d, p);
  }
  // Flank: the foot of the perpendicular from the pitch point to the cutter's straight side, until the tip circle.
  const flank = (y) => { const p = half - y / (Math.sin(ALPHA) * Math.cos(ALPHA)); const d = y / Math.sin(ALPHA); return [p + d * Math.cos(ALPHA), y, p]; };
  const radiusAt = (y) => { const [x, yy, p] = flank(y); return Math.hypot(x - p, r - yy); };
  let lo = -2 * MODULE, hi = 0;                     // radiusAt falls as y rises; find the y on the tip circle
  for (let i = 0; i < 60; i++) { const mid = (lo + hi) / 2; if (radiusAt(mid) > tip) lo = mid; else hi = mid; }
  const K = 14;
  for (let i = 1; i <= K; i++) {
    // Even steps in radius, so the curved part near the base circle is not starved of points.
    const u = i / K;
    add(...flank(tangentY + (hi - tangentY) * (1 - (1 - u) ** 1.35)));
  }
  return points;
}

const outlines = new Map();
/** Closed outline of a gear in its own frame: tooth 0 is centered on the +x axis. Points [x, y] in mm, counterclockwise. */
export function outline(teeth) {
  if (outlines.has(teeth)) return outlines.get(teeth);
  const { tip, root } = radii(teeth);
  const flank = cutFlank(teeth);
  const step = (2 * Math.PI) / teeth;
  const pts = [];
  const polar = (rad, a) => pts.push([rad * Math.cos(a), rad * Math.sin(a)]);
  const halfTip = flank.at(-1)[1];
  for (let k = 0; k < teeth; k++) {
    const gap = (k - 0.5) * step;                   // center of the space before tooth k
    polar(root, gap);
    for (const [rad, a] of flank) polar(rad, gap + a);
    const land = step - 2 * halfTip;                // the tip land between two flanks
    for (let i = 1; i < 3; i++) polar(tip, gap + halfTip + (land * i) / 3);
    for (const [rad, a] of [...flank].reverse()) polar(rad, gap + step - a);
  }
  outlines.set(teeth, pts);
  return pts;
}

/** Model time at which `to` shows the driver at the same angle as `from` did. A speed change then never jumps. */
export function rephase(from, seconds, to) {
  guard(from, seconds);
  guard(to, 0);
  return (seconds * from.driver_rpm) / to.driver_rpm;
}

export function sample(inputs, seconds) {
  guard(inputs, seconds);
  const { driver_teeth: z1, driven_teeth: z2, driver_rpm: rpm } = inputs;
  const g1 = radii(z1), g2 = radii(z2);
  const ratio = z1 / z2;
  const turn1 = rpm * 6 * seconds;                  // degrees, counterclockwise
  const turn2 = -turn1 * ratio;
  // Assembly: at time 0 the driver has a tooth centered on the pitch point's direction, and the driven gear is set so
  // that its lower flank rests on that tooth's upper flank.
  const mount2 = 180 - ((2 * THICKNESS) / (MODULE * z2)) * DEG;

  // Contact runs along the line of action. Distance from the pitch point, positive upward; one pair per base pitch.
  const basePitch = PITCH * Math.cos(ALPHA);
  const approach = Math.sqrt(g2.tip ** 2 - g2.base ** 2) - g2.pitch * Math.sin(ALPHA);
  const recess = Math.sqrt(g1.tip ** 2 - g1.base ** 2) - g1.pitch * Math.sin(ALPHA);
  const lead = Math.cos(ALPHA) * (g1.pitch * (turn1 / DEG) + THICKNESS / 2);
  const contacts = [];
  for (let k = Math.ceil((-approach - lead) / basePitch); lead + k * basePitch <= recess; k++) {
    const c = lead + k * basePitch;
    contacts.push({ along: c, x: c * Math.sin(ALPHA), y: c * Math.cos(ALPHA) });
  }

  const lap = turn1 % 360;                          // this turn of the driver, degrees
  return {
    ratio,
    lap: { driver: lap, driven: lap * ratio, length: (lap / DEG) * g1.pitch },
    driver: { teeth: z1, rpm, turn: turn1, turns: turn1 / 360, sense: 'counterclockwise', orient: turn1, x: -g1.pitch, y: 0, ...g1 },
    driven: { teeth: z2, rpm: -rpm * ratio, speed: rpm * ratio, turn: turn2, turns: turn2 / 360, sense: 'clockwise', orient: mount2 + turn2, x: g2.pitch, y: 0, ...g2 },
    mesh: {
      per_minute: rpm * z1,
      per_second: (rpm * z1) / 60,
      passed: (turn1 / 360) * z1,
      surface_mm_s: ((2 * Math.PI * rpm) / 60) * g1.pitch,
      contact_ratio: (approach + recess) / basePitch,
      pairs: contacts.length,
      approach, recess,
      contacts,
    },
  };
}

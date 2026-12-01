// Checks only this lesson can make. They do not use the model's own tooth generator: the involute is written here in
// closed form, and the mesh is measured on outlines, first the model's and then the ones the page really drew.
import { mesh, transform } from '../../lib/util.mjs';

// Textbook numbers, restated here so that a changed model cannot change its own expectation.
const MODULE = 2, ALPHA = (20 * Math.PI) / 180, BACKLASH = 0.06;
const THICKNESS = (Math.PI * MODULE) / 2 - BACKLASH / 2;
const inv = (a) => Math.tan(a) - a;

export const MESH_TOLERANCE = 0.004;           // mm, 0.2% of the module: about 0.02 px on screen
const PAIRS = [[18, 18], [18, 54], [20, 40], [36, 18], [25, 33]];

/** Closed-form half angle of a tooth at radius r (the standard involute tooth thickness formula). */
const halfAngle = (z, r) => { const rp = (MODULE * z) / 2; return THICKNESS / (2 * rp) + inv(ALPHA) - inv(Math.acos((rp * Math.cos(ALPHA)) / r)); };

/** Radius where a standard rack's straight side stops cutting (start of the true involute). */
const involuteStart = (z) => { const rp = (MODULE * z) / 2, d = 1.25 * MODULE - 0.38 * MODULE * (1 - Math.sin(ALPHA)); return Math.hypot(rp - d, d / Math.tan(ALPHA)); };

export const model = [
  {
    name: 'tooth flanks are involutes, against the closed form',
    run({ model: m }) {
      let worst = 0, n = 0;
      for (const z of [18, 20, 25, 36, 40, 54]) {
        const step = (2 * Math.PI) / z, rp = (MODULE * z) / 2;
        for (const [x, y] of m.outline(z)) {
          const r = Math.hypot(x, y);
          // The fillet below the involute is not checked here, nor are the two points on each tip land.
          if (r < involuteStart(z) + 1e-6 || r > rp + MODULE - 1e-6) continue;
          let a = Math.atan2(y, x);
          a = Math.abs(a - Math.round(a / step) * step);
          const want = halfAngle(z, r);
          n++;
          worst = Math.max(worst, Math.abs(a - want) * r);
        }
      }
      return { pass: n > 2000 && worst < 1e-6, detail: `${n} flank points, worst ${worst.toExponential(1)} mm from the involute` };
    },
  },
  {
    name: 'outlines stay between root and tip circles and close once',
    run({ model: m }) {
      const bad = [];
      for (let z = 18; z <= 54; z++) {
        const pts = m.outline(z), rp = z;                                  // module 2: pitch radius = teeth
        const r = pts.map((p) => Math.hypot(...p));
        let turn = 0;
        for (let i = 0; i < pts.length; i++) { const [a, b] = pts[i], [c, d] = pts[(i + 1) % pts.length]; turn += Math.atan2(a * d - b * c, a * c + b * d); }
        if (Math.abs(Math.min(...r) - (rp - 2.5)) > 1e-9 || Math.abs(Math.max(...r) - (rp + 2)) > 1e-9 || Math.abs(turn - 2 * Math.PI) > 1e-9) bad.push(z);
      }
      return { pass: bad.length === 0, detail: bad.length ? `wrong for ${bad}` : '37 tooth counts, radii exact, winding number 1' };
    },
  },
  {
    name: `teeth mesh over a full tooth cycle: no overlap beyond ${MESH_TOLERANCE} mm, always in contact`,
    run({ model: m, sample }) {
      let depth = 0, gap = 0, offLine = 0, normal = 0, tested = 0, pitchPass = 0;
      for (const [z1, z2] of PAIRS) {
        const perTooth = 60 / (6 * z1);                                    // seconds per tooth at 6 rpm
        for (let i = 0; i < 32; i++) {
          const s = sample({ driver_teeth: z1, driven_teeth: z2, driver_rpm: 6 }, (perTooth * i) / 32);
          const a = transform(m.outline(z1), { angle: s.driver.orient, x: s.driver.x }), b = transform(m.outline(z2), { angle: s.driven.orient, x: s.driven.x });
          const k = mesh(a, b, [s.driver.x, 0], [s.driven.x, 0]);
          tested += k.tested;
          depth = Math.max(depth, k.depth);
          gap = Math.max(gap, k.gap.d);
          // Fundamental law of gearing, checked on the outlines: the common normal at the contact passes the pitch point.
          const l = Math.hypot(k.gap.tx, k.gap.ty);
          const miss = Math.abs(k.gap.x * k.gap.tx + k.gap.y * k.gap.ty) / l;
          if (s.mesh.contacts.length === 1) { normal = Math.max(normal, miss); offLine = Math.max(offLine, Math.abs(k.gap.x * Math.cos(ALPHA) - k.gap.y * Math.sin(ALPHA))); }
        }
        // A flank passes exactly through the pitch point once per tooth.
        const lead = THICKNESS / 2 / ((MODULE * z1) / 2);                  // radians from mid-tooth to its working flank
        const s = sample({ driver_teeth: z1, driven_teeth: z2, driver_rpm: 6 }, (((2 * Math.PI) / z1 - lead) * 180) / Math.PI / 36);
        const at = Math.min(...s.mesh.contacts.map((c) => Math.hypot(c.x, c.y)));
        pitchPass = Math.max(pitchPass, at);
      }
      const pass = depth <= MESH_TOLERANCE && gap <= MESH_TOLERANCE && pitchPass < 1e-9 && normal < 0.4 && tested > 10000;
      return { pass, detail: `${PAIRS.length} pairs x 32 phases: deepest overlap ${depth.toFixed(5)} mm, widest gap ${gap.toFixed(5)} mm, the normal where the outlines touch passes the pitch point within ${normal.toFixed(2)} mm and lies within ${offLine.toFixed(2)} mm of the line of action (limited by the 14 chords per flank), pitch-point pass within ${pitchPass.toExponential(1)} mm` };
    },
  },
  {
    name: 'contact points sit on both flanks, against the closed form',
    run({ sample }) {
      let worst = 0, n = 0;
      for (const [z1, z2] of PAIRS) for (let i = 0; i < 24; i++) {
        const s = sample({ driver_teeth: z1, driven_teeth: z2, driver_rpm: 6 }, (10 / z1) * (i / 24) + 3);
        for (const c of s.mesh.contacts) for (const g of [s.driver, s.driven]) {
          const dx = c.x - g.x, dy = c.y, r = Math.hypot(dx, dy), step = (2 * Math.PI) / g.teeth;
          let a = Math.atan2(dy, dx) - (g.orient * Math.PI) / 180;
          a -= Math.round(a / step) * step;
          worst = Math.max(worst, Math.abs(Math.abs(a) - halfAngle(g.teeth, r)) * r);
          n++;
        }
      }
      return { pass: n > 200 && worst < 1e-9, detail: `${n} contact and flank pairs, worst ${worst.toExponential(1)} mm` };
    },
  },
  {
    name: 'a speed change does not move the wheels',
    run({ model: m, sample }) {
      let worst = 0;
      for (const [t, a, b] of [[3.3, 6, 12.5], [20, 15, 1], [0, 2, 9]]) {
        const from = { driver_teeth: 21, driven_teeth: 44, driver_rpm: a }, to = { ...from, driver_rpm: b };
        worst = Math.max(worst, Math.abs(sample(from, t).driver.orient - sample(to, m.rephase(from, t, to)).driver.orient));
      }
      return { pass: worst < 1e-9, detail: `worst jump ${worst.toExponential(1)} degrees` };
    },
  },
];

export const drawn = [
  {
    name: `drawn teeth mesh on the page: no overlap beyond ${MESH_TOLERANCE} mm`,
    async run(page) {
      let depth = 0, gap = 0, n = 0;
      for (const inputs of [{ driver_teeth: 20, driven_teeth: 40 }, { driver_teeth: 36, driven_teeth: 18 }, { driver_teeth: 29, driven_teeth: 51 }]) {
        for (let i = 0; i < 7; i++) {
          await page.at(33.5 + i * 0.137, inputs);
          const [a, b] = await page.vertices(['[data-part=driver] [data-outline]', '[data-part=driven] [data-outline]']);
          const k = mesh(a, b, ...await page.origins(['[data-part=driver]', '[data-part=driven]']));
          depth = Math.max(depth, k.depth);
          gap = Math.max(gap, k.gap.d);
          n++;
        }
      }
      return { pass: depth <= MESH_TOLERANCE && gap <= MESH_TOLERANCE, detail: `${n} drawn poses: deepest overlap ${depth.toFixed(5)} mm, widest gap ${gap.toFixed(5)} mm` };
    },
  },
];

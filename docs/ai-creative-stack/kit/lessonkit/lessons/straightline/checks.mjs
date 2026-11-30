// Checks only this lesson can make. The model places every joint by the inversion formula. Here the joints are found
// without it, by solving the rod lengths numerically (Newton's method on |A|, |C|, |AP|, |CP|, |QA|, |QC|).
const LONG = 100;

function solve([p1, p2], short, guess) {
  // Unknowns: A, C, Q (six numbers). Equations: six squared rod lengths.
  let v = [...guess];
  for (let it = 0; it < 60; it++) {
    const [ax, ay, cx, cy, qx, qy] = v;
    const F = [
      ax * ax + ay * ay - LONG * LONG, cx * cx + cy * cy - LONG * LONG,
      (ax - p1) ** 2 + (ay - p2) ** 2 - short * short, (cx - p1) ** 2 + (cy - p2) ** 2 - short * short,
      (qx - ax) ** 2 + (qy - ay) ** 2 - short * short, (qx - cx) ** 2 + (qy - cy) ** 2 - short * short,
    ];
    const J = [
      [2 * ax, 2 * ay, 0, 0, 0, 0], [0, 0, 2 * cx, 2 * cy, 0, 0],
      [2 * (ax - p1), 2 * (ay - p2), 0, 0, 0, 0], [0, 0, 2 * (cx - p1), 2 * (cy - p2), 0, 0],
      [-2 * (qx - ax), -2 * (qy - ay), 0, 0, 2 * (qx - ax), 2 * (qy - ay)], [0, 0, -2 * (qx - cx), -2 * (qy - cy), 2 * (qx - cx), 2 * (qy - cy)],
    ];
    // Gaussian elimination.
    const M = J.map((row, i) => [...row, -F[i]]);
    for (let c = 0; c < 6; c++) {
      let piv = c;
      for (let r = c + 1; r < 6; r++) if (Math.abs(M[r][c]) > Math.abs(M[piv][c])) piv = r;
      [M[c], M[piv]] = [M[piv], M[c]];
      for (let r = 0; r < 6; r++) if (r !== c) { const k = M[r][c] / M[c][c]; for (let j = c; j < 7; j++) M[r][j] -= k * M[c][j]; }
    }
    const d = M.map((row, i) => row[6] / row[i]);
    v = v.map((x, i) => x + d[i]);
    if (Math.max(...d.map(Math.abs)) < 1e-12) break;
  }
  return v;
}

/** A starting guess well off the answer but on the right side of the linkage. */
const guessFor = ([px, py]) => { const l = Math.hypot(px, py), ux = px / l, uy = py / l; return [ux * 70 - uy * 80, uy * 70 + ux * 80, ux * 70 + uy * 80, uy * 70 - ux * 80, ux * 130, uy * 130]; };

const CASES = [];
for (const crank of [28, 32, 36.5]) for (const base of [28, 32, 37]) for (const short of [56, 60, 64]) CASES.push({ crank, base, short });

export const model = [
  {
    name: 'closed form against a numeric solve of the rod lengths',
    run({ sample }) {
      let worst = 0, n = 0;
      for (const c of CASES) for (let t = 0; t < 8; t += 0.37) {
        const s = sample(c, t);
        const [ax, ay, cx, cy, qx, qy] = solve([s.P.x, s.P.y], c.short, guessFor([s.P.x, s.P.y]));
        worst = Math.max(worst, Math.hypot(ax - s.A.x, ay - s.A.y), Math.hypot(cx - s.C.x, cy - s.C.y), Math.hypot(qx - s.Q.x, qy - s.Q.y));
        n++;
      }
      return { pass: n > 500 && worst < 1e-8, detail: `${n} poses, worst joint ${worst.toExponential(1)} mm apart` };
    },
  },
  {
    name: 'numeric pen path against the predicted line or circle',
    run({ sample }) {
      // Fit a circle through three numerically solved pen points and compare with inversion geometry: center
      // k b / (b^2 - c^2) above O, radius k c / |b^2 - c^2|, or a flat line at k / (2 c) when b = c.
      let worst = 0, lines = 0, arcs = 0;
      for (const c of CASES) {
        const k = LONG ** 2 - c.short ** 2;
        const pen = [0.4, 1.1, 2].map((t) => { const s = sample(c, t); const v = solve([s.P.x, s.P.y], c.short, guessFor([s.P.x, s.P.y])); return [v[4], v[5]]; });
        if (c.base === c.crank) {
          lines++;
          for (const p of pen) worst = Math.max(worst, Math.abs(p[1] - k / (2 * c.crank)));
        } else {
          arcs++;
          const [[x1, y1], [x2, y2], [x3, y3]] = pen;
          const d = 2 * (x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2));
          const ux = ((x1 * x1 + y1 * y1) * (y2 - y3) + (x2 * x2 + y2 * y2) * (y3 - y1) + (x3 * x3 + y3 * y3) * (y1 - y2)) / d;
          const uy = ((x1 * x1 + y1 * y1) * (x3 - x2) + (x2 * x2 + y2 * y2) * (x1 - x3) + (x3 * x3 + y3 * y3) * (x2 - x1)) / d;
          const den = c.base ** 2 - c.crank ** 2;
          worst = Math.max(worst, Math.abs(ux) / 100, Math.abs(uy - (k * c.base) / den) / Math.abs((k * c.base) / den), Math.abs(Math.hypot(x1 - ux, y1 - uy) - (k * c.crank) / Math.abs(den)) / ((k * c.crank) / Math.abs(den)));
        }
      }
      return { pass: lines === 6 && arcs > 10 && worst < 1e-6, detail: `${lines * 3} line cases and ${arcs} arcs, worst relative error ${worst.toExponential(1)}` };
    },
  },
  {
    name: 'the reported path is where the pen goes',
    run({ sample }) {
      let worst = 0;
      for (const c of CASES) {
        const pts = sample(c, 0).path.points;
        for (let t = 0; t < 8; t += 0.21) {
          const { pen } = sample(c, t);
          let d = Infinity;
          for (let i = 1; i < pts.length; i++) {
            const a = pts[i - 1], b = pts[i], dx = b.x - a.x, dy = b.y - a.y, u = Math.max(0, Math.min(1, ((pen.x - a.x) * dx + (pen.y - a.y) * dy) / (dx * dx + dy * dy)));
            d = Math.min(d, Math.hypot(pen.x - a.x - u * dx, pen.y - a.y - u * dy));
          }
          worst = Math.max(worst, d);
        }
      }
      return { pass: worst < 0.02, detail: `pen leaves the drawn path by at most ${worst.toFixed(4)} mm (chords of 72 segments)` };
    },
  },
];

export const drawn = [
  {
    name: 'drawn rods keep their lengths on the page',
    async run(page) {
      let worst = 0, n = 0;
      for (const inputs of [{ crank: 32, base: 32, short: 60 }, { crank: 29, base: 36, short: 57 }, { crank: 37, base: 28, short: 64 }]) {
        for (let i = 0; i < 5; i++) {
          await page.at(39 + i * 0.6, inputs);
          const m = await page.measure([['OA', 100], ['OC', 100], ['AP', inputs.short], ['CP', inputs.short], ['AQ', inputs.short], ['CQ', inputs.short], ['MP', inputs.crank]].map(([id]) => ({ selector: `[data-rod=${id}]`, measure: 'scale' })));
          [100, 100, inputs.short, inputs.short, inputs.short, inputs.short, inputs.crank].forEach((want, k) => { worst = Math.max(worst, Math.abs(m[k].value - want)); n++; });
        }
      }
      return { pass: worst < 0.01, detail: `${n} rods measured, worst ${worst.toFixed(4)} mm` };
    },
  },
];

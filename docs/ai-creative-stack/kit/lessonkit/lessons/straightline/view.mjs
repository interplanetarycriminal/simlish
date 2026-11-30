// Draws linkage state. Geometry comes from state; this file only decides how it looks.
const num = (x) => (Math.round(x * 1e4) / 1e4).toString();
const DEG = 180 / Math.PI;

const STYLE = `
.r-edge { stroke: var(--ink); fill: none; stroke-linecap: round; }
.r-fill { fill: none; stroke-linecap: round; stroke: var(--sheet); }
.r-short .r-fill { stroke: #c9d3c6; } .r-cause .r-fill { stroke: var(--cause); }
.r-base { stroke: var(--ink); fill: url(#s-ground); stroke-width: 1.2; }
.j { fill: var(--sheet); stroke: var(--ink); stroke-width: 2; }
.j-fixed { fill: var(--ink); stroke: var(--sheet); stroke-width: 2; }
.j-P { fill: var(--cause); stroke: var(--sheet); stroke-width: 2.5; } .j-Q { fill: var(--effect); stroke: var(--sheet); stroke-width: 2.5; }
.s-circle { fill: none; stroke: var(--cause); stroke-width: 1.5; stroke-dasharray: 5 5; }
.s-trace { fill: none; stroke: var(--effect); stroke-width: 4; stroke-linejoin: round; }
.s-ruler { fill: var(--sheet); fill-opacity: 0.82; stroke: var(--ink); stroke-width: 1.2; }
.s-ticks { stroke: var(--ink); stroke-width: 1; fill: none; }
.s-dim { fill: none; stroke-width: 2; } .s-dim-op { stroke: var(--cause); } .s-dim-oq { stroke: var(--effect); }
.s-ray { stroke: var(--ink); stroke-width: 1; stroke-dasharray: 2 4; fill: none; }
.s-area { fill: var(--shared-tint); stroke: var(--shared); stroke-width: 1.5; }
.s-letter { text-anchor: middle; font-weight: 600; }
.s-strong { font-weight: 600; }
.s-op { fill: var(--cause) !important; } .s-oq { fill: var(--effect) !important; } .s-shared { fill: var(--shared) !important; }
`;

// Back to front: the diamond's C side, the long rods, its A side, then the crank.
const RODS = [['CP', 'C', 'P'], ['CQ', 'C', 'Q'], ['OC', 'O', 'C'], ['OA', 'O', 'A'], ['AP', 'A', 'P'], ['AQ', 'A', 'Q'], ['MP', 'M', 'P']];

export function mount({ world, overlay, defs, s }) {
  s(defs, 'style', { text: STYLE });
  const ground = s(defs, 'pattern', { id: 's-ground', width: 2.6, height: 2.6, patternUnits: 'userSpaceOnUse', patternTransform: 'rotate(45)' });
  const groundLine = s(ground, 'path', { d: 'M0 1.3H2.6', stroke: 'var(--ink)' });

  const ruler = s(world, 'g');
  const rulerBody = s(ruler, 'path', { class: 's-ruler' }), ticks = s(ruler, 'path', { class: 's-ticks' });
  const circle = s(world, 'circle', { class: 's-circle' });
  const trace = s(world, 'path', { class: 's-trace', 'data-trace': '' });
  const base = s(world, 'path', { class: 'r-base' });
  const rods = {};
  for (const [id, from, to] of RODS) {
    const g = s(world, 'g', { 'data-rod': id, class: id === 'MP' ? 'r-cause' : id[0] === 'O' ? 'r-long' : 'r-short' });
    rods[id] = { g, from, to, edge: s(g, 'path', { class: 'r-edge', d: 'M0 0H1' }), fill: s(g, 'path', { class: 'r-fill', d: 'M0 0H1' }) };
  }
  const dims = s(world, 'g');
  const ray = s(dims, 'path', { class: 's-ray' });
  const dimP = s(dims, 'path', { class: 's-dim s-dim-op' }), dimQ = s(dims, 'path', { class: 's-dim s-dim-oq' });
  const joints = {};
  for (const id of ['A', 'C', 'O', 'M', 'P', 'Q']) joints[id] = s(world, 'circle', { class: `j ${id === 'O' || id === 'M' ? 'j-fixed' : `j-${id}`}`, 'data-joint': id });
  const area = s(world, 'path', { class: 's-area', 'data-area': '' });
  const letters = {};
  for (const id of ['O', 'M', 'A', 'C', 'P', 'Q']) letters[id] = s(overlay, 'text', { class: `s-letter lk-halo ${id === 'P' ? 's-op' : id === 'Q' ? 's-oq' : ''}`, text: id });
  const areaLabel = s(overlay, 'text', { class: 's-shared lk-halo s-strong', 'data-value': 'dist.product', 'data-digits': 0, 'data-suffix': '\u2009mm\u00b2' });
  const areaNote = s(overlay, 'text', { class: 's-shared lk-halo', text: 'OP by OQ, quarter size' });

  function render(state, ui) {
    const { scale, screen, layers, compact } = ui;
    const px = 1 / scale;
    const wide = Math.max(8, Math.min(15, 4 * scale));          // rod width, CSS pixels
    for (const { g, from, to, edge, fill } of Object.values(rods)) {
      const a = state[from], b = state[to];
      g.setAttribute('transform', `translate(${num(a.x)} ${num(a.y)}) rotate(${num(Math.atan2(b.y - a.y, b.x - a.x) * DEG)}) scale(${num(Math.hypot(b.x - a.x, b.y - a.y))} 1)`);
      edge.setAttribute('stroke-width', num(wide));
      fill.setAttribute('stroke-width', num(wide - 3));
    }
    for (const id of Object.keys(joints)) {
      joints[id].setAttribute('cx', num(state[id].x));
      joints[id].setAttribute('cy', num(state[id].y));
      joints[id].setAttribute('r', num((id === 'P' || id === 'Q' ? 0.92 : 0.62) * wide * px));
    }
    groundLine.setAttribute('stroke-width', num(Math.min(0.5, px)));
    const bw = 2.6;
    base.setAttribute('d', `M${-bw} -6H${bw}V${num(state.M.y + 3)}H${-bw}ZM-11 -6H11V-9H-11Z`);

    circle.setAttribute('cx', num(state.M.x));
    circle.setAttribute('cy', num(state.M.y));
    circle.setAttribute('r', num(state.crank.length));
    circle.setAttribute('opacity', layers.circle);

    trace.setAttribute('d', 'M' + state.path.points.map((p) => `${num(p.x)} ${num(p.y)}`).join('L'));
    trace.setAttribute('opacity', layers.trace);

    const top = state.path.top, half = Math.ceil((state.path.span / 2 + 5) / 10) * 10;
    rulerBody.setAttribute('d', `M${-half} ${num(top)}H${half}V${num(top + 9)}H${-half}Z`);
    let t = '';
    for (let x = -half + 5; x < half; x += 5) t += `M${x} ${num(top)}V${num(top + (x % 10 ? 2 : 4))}`;
    ticks.setAttribute('d', t);
    ruler.setAttribute('opacity', layers.ruler);

    // Two dimension lines beside the ray, red for OP and blue for OQ, each on its own side.
    const ang = state.dist.angle / DEG, c = Math.cos(ang), n = Math.sin(ang);
    const along = (d, off) => `${num(c * d - n * off)} ${num(n * d + c * off)}`;
    const dim = (len, off) => `M${along(0, off)}L${along(len, off)}M${along(0, off - 3)}L${along(0, off + 3)}M${along(len, off - 3)}L${along(len, off + 3)}`;
    ray.setAttribute('d', `M0 0L${along(state.dist.oq + 12, 0)}`);
    const gap = Math.max(8, 11 * px);
    dimP.setAttribute('d', dim(state.dist.op, gap));
    dimQ.setAttribute('d', dim(state.dist.oq, -gap));
    dims.setAttribute('opacity', layers.dist);

    // The rectangle has sides OP and OQ at one quarter scale.
    const ax = -120, ay = 3, aw = state.dist.op / 4, ah = state.dist.oq / 4;
    area.setAttribute('d', `M${ax} ${ay}H${num(ax + aw)}V${num(ay + ah)}H${ax}Z`);
    area.setAttribute('opacity', layers.area);
    const fs = compact ? 14 : 17;
    const [lx, ly] = screen(ax, ay);
    areaLabel.setAttribute('x', num(lx));
    areaLabel.setAttribute('y', num(ly + fs * 1.1));
    areaLabel.setAttribute('font-size', fs);
    areaLabel.setAttribute('opacity', layers.area);

    areaNote.setAttribute('x', num(lx));
    areaNote.setAttribute('y', num(ly + fs * 2.1));
    areaNote.setAttribute('font-size', fs - 2);
    areaNote.setAttribute('opacity', layers.area);

    // Letters sit beside their joints, pushed away from the rods.
    const push = wide * 0.9 + fs * 0.72;
    const place = (id, dx, dy) => {
      const [x, y] = screen(state[id].x, state[id].y);
      const l = Math.hypot(dx, dy);
      letters[id].setAttribute('x', num(x + (dx / l) * push));
      letters[id].setAttribute('y', num(y - (dy / l) * push + fs * 0.35));
      letters[id].setAttribute('font-size', fs);
    };
    place('O', 1, -0.15);
    place('M', state.M.x - state.P.x, state.M.y - state.P.y);
    place('A', state.A.x, state.A.y);
    place('C', state.C.x, state.C.y);
    place('P', c, n);
    place('Q', c, n);
  }
  return { render };
}

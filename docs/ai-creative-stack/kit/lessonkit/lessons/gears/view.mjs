// Draws gear state. Everything here is geometry from state or styling; no speeds, ratios or positions are worked out.
import { outline } from './model.mjs';

const num = (x) => (Math.round(x * 1e4) / 1e4).toString();
const pathOf = (pts) => 'M' + pts.map(([x, y]) => `${num(x)} ${num(y)}`).join('L') + 'Z';
const circle = (r, x = 0, y = 0) => `M${num(x + r)} ${num(y)}A${num(r)} ${num(r)} 0 1 1 ${num(x - r)} ${num(y)}A${num(r)} ${num(r)} 0 1 1 ${num(x + r)} ${num(y)}Z`;

/** Arc of `sweep` degrees (counterclockwise positive) about (x, y), starting at `from` degrees. */
function arc(x, y, r, from, sweep) {
  const p = (a) => `${num(x + r * Math.cos((a * Math.PI) / 180))} ${num(y + r * Math.sin((a * Math.PI) / 180))}`;
  const n = Math.max(1, Math.ceil(Math.abs(sweep) / 120));
  let d = `M${p(from)}`;
  for (let i = 1; i <= n; i++) d += `A${num(r)} ${num(r)} 0 0 ${sweep >= 0 ? 1 : 0} ${p(from + (sweep * i) / n)}`;
  return d;
}

const STYLE = `
.g-hatch { fill: none; stroke-width: 1; }
.g-body { stroke: var(--ink); stroke-width: 1.5; stroke-linejoin: round; }
.g-driver .g-body { fill: var(--cause-tint); } .g-driven .g-body { fill: var(--effect-tint); }
.g-driver .g-web { fill: url(#g-hatch-cause); } .g-driven .g-web { fill: url(#g-hatch-effect); }
.g-web, .g-hole { stroke: var(--ink); stroke-width: 1; }
.g-hole { fill: var(--sheet); }
.g-hub { fill: var(--sheet); stroke: var(--ink); stroke-width: 1.5; }
.g-driver .g-dot { fill: var(--cause); } .g-driven .g-dot { fill: var(--effect); }
.g-driver .g-tooth { fill: var(--cause); } .g-driven .g-tooth { fill: var(--effect); }
.g-lap { fill: none; stroke-width: 7; stroke-linecap: butt; }
.g-lap-driver { stroke: var(--cause); } .g-lap-driven { stroke: var(--effect); }
.g-pitch { fill: none; stroke: var(--ink); stroke-width: 1; stroke-dasharray: 7 3 2 3; }
.g-base { fill: none; stroke: var(--shared); stroke-width: 1; stroke-dasharray: 3 4; }
.g-action { stroke: var(--shared); stroke-width: 1.5; }
.g-contact { fill: var(--shared); stroke: var(--sheet); stroke-width: 2; }
.g-middle { fill: none; stroke: var(--shared); stroke-width: 1.5; }
.g-arrow { fill: none; stroke-width: 3.5; }
.g-arrow-driver { stroke: var(--cause); } .g-arrow-driven { stroke: var(--effect); }
.g-head-driver { fill: var(--cause); } .g-head-driven { fill: var(--effect); }
.g-pointer { fill: var(--shared); }
.g-label { text-anchor: middle; font-weight: 600; }
.g-driver-ink { fill: var(--cause) !important; } .g-driven-ink { fill: var(--effect) !important; } .g-shared-ink { fill: var(--shared) !important; }
`;

export function mount({ world, overlay, defs, s }) {
  s(defs, 'style', { text: STYLE });
  for (const [ink, angle] of [['cause', 45], ['effect', -45]]) {
    const p = s(defs, 'pattern', { id: `g-hatch-${ink}`, width: 2.4, height: 2.4, patternUnits: 'userSpaceOnUse', patternTransform: `rotate(${angle})` });
    s(p, 'path', { d: 'M0 1.2H2.4', stroke: `var(--${ink})`, 'stroke-width': 0.3 });
  }
  const hatch = [...defs.querySelectorAll('pattern path')];
  const wheels = {};
  // The driven gear first, so the driver's working flank is on top where they touch.
  for (const part of ['driven', 'driver']) {
    const g = s(world, 'g', { 'data-part': part, class: `g-${part}` });
    wheels[part] = { g, body: s(g, 'path', { class: 'g-body', 'data-outline': '' }), tooth: s(g, 'path', { class: 'g-tooth' }), web: s(g, 'path', { class: 'g-web', 'fill-rule': 'evenodd' }),
      holes: s(g, 'path', { class: 'g-hole' }), hub: s(g, 'path', { class: 'g-hub' }), dot: s(g, 'circle', { class: 'g-dot', 'data-dot': '', r: 1.15 }) };
  }
  const lap = { driver: s(world, 'path', { class: 'g-lap g-lap-driver', 'data-lap': 'driver' }), driven: s(world, 'path', { class: 'g-lap g-lap-driven', 'data-lap': 'driven' }) };
  const touch = s(world, 'g');
  const pitch = { driver: s(touch, 'path', { class: 'g-pitch' }), driven: s(touch, 'path', { class: 'g-pitch' }) };
  const base = { driver: s(touch, 'path', { class: 'g-base' }), driven: s(touch, 'path', { class: 'g-base' }) };
  const action = s(touch, 'path', { class: 'g-action' });
  const middleRing = s(touch, 'circle', { class: 'g-middle' });
  const contacts = s(touch, 'g');
  const arrows = s(world, 'g');
  const arrow = {}, head = {};
  for (const part of ['driver', 'driven']) {
    arrow[part] = s(arrows, 'path', { class: `g-arrow g-arrow-${part}` });
    head[part] = s(arrows, 'path', { class: `g-head-${part}`, 'data-arrow': part });
  }
  const pointer = s(overlay, 'path', { class: 'g-pointer' });
  const label = (attrs) => s(overlay, 'text', { class: 'g-label', ...attrs });
  const teeth = { driver: label({ 'data-value': 'driver.teeth' }), driven: label({ 'data-value': 'driven.teeth' }) };
  const passed = s(overlay, 'text', { class: 'g-label g-shared-ink lk-halo', 'data-value': 'mesh.passed', 'data-digits': 0, 'data-suffix': ' teeth' });
  const middle = s(overlay, 'text', { class: 'g-shared-ink lk-halo', text: 'middle point' });

  function wheel(part, w) {
    const { g, body, tooth, web, holes, hub, dot } = wheels[part];
    g.setAttribute('transform', `translate(${num(w.x)} ${num(w.y)}) rotate(${w.orient})`);
    dot.setAttribute('cx', num(w.pitch - 4.6));
    // The outline depends only on the tooth count, so it is rebuilt only when that changes.
    if (body.dataset.teeth !== String(w.teeth)) {
      body.dataset.teeth = w.teeth;
      const pts = outline(w.teeth);
      body.setAttribute('d', pathOf(pts));
      // Tooth 0, painted: its outline closed along the root circle.
      const per = pts.length / w.teeth;
      tooth.setAttribute('d', pathOf(pts.slice(1, per)));
      const hubR = Math.min(8.2, w.root * 0.5), rim = w.pitch - 7.2, mid = (hubR + rim) / 2;
      const holeR = Math.max(0, Math.min((rim - hubR) / 2 - 1.1, 7));
      web.setAttribute('d', circle(rim) + circle(hubR));
      const n = Math.max(3, Math.min(8, Math.floor((2 * Math.PI * mid) / (holeR * 2 + 5))));
      holes.setAttribute('d', holeR < 1.6 ? '' : Array.from({ length: n }, (_, k) => circle(holeR, mid * Math.cos(((k + 0.5) * 2 * Math.PI) / n), mid * Math.sin(((k + 0.5) * 2 * Math.PI) / n))).join(''));
      hub.setAttribute('d', circle(hubR));
    }
  }

  function render(state, ui) {
    const { scale, screen, layers, masked, compact } = ui;
    const px = 1 / scale;                              // one CSS pixel in millimeters
    for (const line of hatch) line.setAttribute('stroke-width', num(Math.min(0.4, 1.1 * px)));
    for (const part of ['driver', 'driven']) {
      const w = state[part], d = part === 'driver' ? 1 : -1;
      wheel(part, w);
      pitch[part].setAttribute('d', circle(w.pitch, w.x, w.y));
      base[part].setAttribute('d', circle(w.base, w.x, w.y));

      // Rim that has gone through the contact in this turn of the driver.
      lap[part].setAttribute('d', arc(w.x, w.y, w.pitch, part === 'driver' ? 0 : 180, d * state.lap[part]));
      lap[part].setAttribute('opacity', layers.lap * 0.92);

      // One second of turning, drawn just outside the teeth.
      const r = w.tip + 4, size = Math.max(2.4, 9 * px);
      const end = 90 + 6 * w.rpm;
      arrow[part].setAttribute('d', arc(w.x, w.y, r, 90, 6 * w.rpm));
      head[part].setAttribute('d', `M0 ${num(size * 1.3)}L${num(size * 0.8)} ${num(-size * 0.3)}L${num(-size * 0.8)} ${num(-size * 0.3)}Z`);
      head[part].setAttribute('transform', `translate(${num(w.x + r * Math.cos((end * Math.PI) / 180))} ${num(w.y + r * Math.sin((end * Math.PI) / 180))}) rotate(${num(w.rpm > 0 ? end : end + 180)})`);
      const shown = masked(`${part}.rpm`) ? 0 : layers.speed;
      arrow[part].setAttribute('opacity', shown);
      head[part].setAttribute('opacity', shown);

      const size2 = Math.max(13, Math.min(24, 8.6 * scale)), [hx, hy] = screen(w.x, w.y);
      teeth[part].setAttribute('x', num(hx));
      teeth[part].setAttribute('y', num(hy + size2 * 0.35));
      teeth[part].setAttribute('font-size', num(size2));
      // In a close-up the hub may be outside the frame; its number then leaves with it instead of being cut.
      const margin = size2 * 0.9;
      teeth[part].setAttribute('visibility', hx < margin || hx > ui.w - margin || hy < margin || hy > ui.h - margin ? 'hidden' : 'visible');
    }
    // The line of action runs through the first and last possible contact.
    const a = -state.mesh.approach - 4, b = state.mesh.recess + 4, tilt = (20 * Math.PI) / 180;
    action.setAttribute('d', `M${num(a * Math.sin(tilt))} ${num(a * Math.cos(tilt))}L${num(b * Math.sin(tilt))} ${num(b * Math.cos(tilt))}`);
    while (contacts.childElementCount > state.mesh.contacts.length) contacts.lastChild.remove();
    while (contacts.childElementCount < state.mesh.contacts.length) s(contacts, 'circle', { class: 'g-contact', 'data-contact': '' });
    state.mesh.contacts.forEach((c, k) => {
      const dot = contacts.children[k];
      dot.setAttribute('cx', num(c.x));
      dot.setAttribute('cy', num(c.y));
      dot.setAttribute('r', num(6 * px));
    });
    touch.setAttribute('opacity', layers.contact);

    // A pointer down to the contact, with the count standing clear of both wheels.
    const [mx, my] = screen(0, 3.4), top = screen(0, Math.min(state.driver.tip, state.driven.tip) + 4)[1];
    pointer.setAttribute('d', `M${num(mx)} ${num(my)}l-6 -13h4.7V${num(top)}h2.6V${num(my - 13)}h4.7z`);
    pointer.setAttribute('opacity', layers.count);
    const fs = compact ? 15 : 18;
    passed.setAttribute('x', num(mx));
    passed.setAttribute('y', num(top - 7));
    passed.setAttribute('font-size', fs);
    passed.setAttribute('opacity', layers.count);
    const [px0, py0] = screen(0, 0);
    middleRing.setAttribute('r', num(11 * px));
    middle.setAttribute('x', num(px0 + 3.6 * scale));
    middle.setAttribute('y', num(py0 + fs * 0.35));
    middle.setAttribute('font-size', fs);
    middle.setAttribute('opacity', layers.contact);
  }
  return { render };
}

// Every prop, built by code from its manifest parameters. Asset frame: origin at the base center, front toward +z in the
// runtime frame (south in the manifest frame). Nothing here may use the palette's red.
import { THREE, Parts, col, mix, clamp, stream, surface, enu } from './kit.js';

const TAU = Math.PI * 2;
export const SPOOL_TONES = ['mustard', 'teal', 'ivory', 'slate', 'apricot', 'sage', 'deep_teal', 'linen', 'honey'];

function spool(B, x, y, z, r, h, c, pal, { lie = false } = {}) {
  const t = (dy) => (lie ? { x: x + dy, y: y + r, z, rz: Math.PI / 2 } : { x, y: y + dy, z });
  B.cyl('matte', c, r * 0.80, r * 0.80, h * 0.76, t(lie ? 0 : h / 2), { seg: 10 });
  for (const s of [-1, 1]) B.cyl('wood', pal('honey'), r, r, h * 0.12, t(lie ? s * h * 0.44 : h / 2 + s * h * 0.44), { seg: 10 });
}

export const GENERATORS = {
  workbench(ctx, p) {
    const B = new Parts(ctx, 'workbench'), pal = ctx.pal, [w, d, h] = p.size, r = B.rnd;
    for (let i = 0; i < 4; i++) B.box('wood', pal('honey').lerp(pal('oak'), 0.3 + 0.3 * r()), w, 0.055, d / 4 - 0.004, { y: h - 0.0275, z: -d / 2 + (i + 0.5) * (d / 4) }, { r: 0.01 });
    for (const x of [-1, 1]) for (const z of [-1, 1]) B.box('wood', pal('oak'), 0.09, h - 0.05, 0.09, { x: x * (w / 2 - 0.09), y: (h - 0.05) / 2, z: z * (d / 2 - 0.08) });
    B.box('wood', pal('walnut'), w - 0.2, 0.12, 0.03, { y: h - 0.12, z: d / 2 - 0.06 }); B.box('wood', pal('walnut'), w - 0.2, 0.12, 0.03, { y: h - 0.12, z: -d / 2 + 0.06 });
    B.box('wood', pal('oak'), w - 0.14, 0.03, d - 0.16, { y: 0.20 });
    for (const x of [-0.62, 0.62]) { B.box('wood', pal('honey'), 0.42, 0.10, 0.02, { x, y: h - 0.115, z: d / 2 - 0.035 }); B.ball('metal', pal('mustard'), 0.018, { x, y: h - 0.115, z: d / 2 - 0.015 }); }
    // rolls of sailcloth on the lower shelf
    for (let i = 0; i < 5; i++) { const c = pal(['mustard', 'ivory', 'teal', 'apricot', 'slate'][i]); B.cyl('cloth', c, 0.055, 0.055, 1.2 + 0.2 * r(), { x: -0.1 + 0.1 * r(), y: 0.27 + (i % 2) * 0.085, z: -0.2 + i * 0.085, rz: Math.PI / 2 }, { seg: 12 }); }
    // a shallow easel under the kite, tipped toward the seat
B.box('wood', pal('oak').lerp(pal('honey'), 0.5), 1.10, 0.02, 0.60, { x: 0.0, y: h + 0.088, z: -0.02, rx: 0.20 }, { r: 0.006 }); for (const x of [-0.45, 0.45]) B.slab('wood', pal('walnut'), [[-0.27, 0], [0.29, 0], [0.29, 0.148], [-0.27, 0.034]], 0.03, { x, y: h - 0.004, z: -0.02, ry: Math.PI / 2 }, { bevel: 0.003 });
    // tools on the top, kept clear of the kite in the middle
    const y = h; let i = 0;
    for (const [x, z] of [[0.80, 0.24], [0.90, 0.12], [0.72, 0.30], [0.92, 0.28]]) spool(B, x, y, z, 0.035 + 0.008 * r(), 0.07 + 0.03 * r(), pal(SPOOL_TONES[i++]), pal);
    B.lathe('matte', pal('teal'), [[0, 0], [0.05, 0], [0.055, 0.02], [0.05, 0.10], [0.056, 0.115], [0.048, 0.115], [0.044, 0.02], [0, 0.015]], { x: 0.86, y, z: -0.24 });
    for (let k = 0; k < 5; k++) B.cyl('wood', pal(['honey', 'walnut', 'oak', 'mustard', 'honey'][k]), 0.006, 0.006, 0.2, { x: 0.86 + (r() - 0.5) * 0.04, y: y + 0.17, z: -0.24 + (r() - 0.5) * 0.04, rx: (r() - 0.5) * 0.5, rz: (r() - 0.5) * 0.5 }, { seg: 6 });
    B.ball('cloth', pal('mustard'), 0.055, { x: -0.84, y: y + 0.03, z: -0.05, sy: 0.65 }); for (let k = 0; k < 7; k++) { const a = k * 2.1; B.cyl('metal', '#dfe3ea', 0.0016, 0.0016, 0.05, { x: -0.84 + Math.cos(a) * 0.025, y: y + 0.08, z: -0.05 + Math.sin(a) * 0.025, rx: Math.sin(a) * 0.4, rz: -Math.cos(a) * 0.4 }, { seg: 4 }); B.ball('matte', pal(['teal', 'ivory', 'slate'][k % 3]), 0.005, { x: -0.84 + Math.cos(a) * 0.035, y: y + 0.104, z: -0.05 + Math.sin(a) * 0.035 }, { seg: 6 }); }
    B.lathe('matte', pal('ivory'), [[0, 0], [0.032, 0], [0.042, 0.03], [0.045, 0.085], [0.041, 0.085], [0.038, 0.03], [0, 0.012]], { x: -0.82, y, z: 0.22 }); B.torus('matte', pal('ivory'), 0.026, 0.007, { x: -0.775, y: y + 0.045, z: 0.22 }, { seg: 14, tube: 6 }); B.cyl('matte', pal('walnut'), 0.039, 0.039, 0.004, { x: -0.82, y: y + 0.07, z: 0.22 });
    B.slab('wood', pal('ivory').lerp(pal('honey'), 0.5), [[-0.3, -0.018], [0.3, -0.018], [0.3, 0.018], [-0.3, 0.018]], 0.006, { x: 0.1, y: y + 0.005, z: -0.335, rx: -Math.PI / 2 }, { bevel: 0 });
    return B.build();
  },
  spool_stool(ctx, p) {
    const B = new Parts(ctx, 'spool-stool'), pal = ctx.pal, { radius: R, height: h } = p;
    B.lathe('wood', pal('oak'), [[0, 0], [R, 0], [R, 0.05], [R * 0.66, 0.07], [R * 0.66, h - 0.07], [R, h - 0.05], [R, h - 0.015], [R * 0.96, h], [0, h]], {}, { seg: 28 });
    for (let k = 0; k < 9; k++) B.torus('matte', pal('linen').lerp(pal('mustard'), 0.25), R * 0.69, 0.017, { y: 0.095 + k * ((h - 0.19) / 8), rx: Math.PI / 2 }, { seg: 26, tube: 6 });
    B.lathe('cloth', pal('teal'), [[0, 0.05], [R * 0.7, 0.05], [R * 0.92, 0.03], [R * 0.95, 0.0], [0, 0]], { y: h - 0.005 }, { seg: 24 });
    return B.build();
  },
  spool_shelf(ctx, p) {
    const B = new Parts(ctx, 'spool-shelf'), pal = ctx.pal, [w, d, h] = p.size, rows = 6, r = B.rnd, group = new THREE.Group();
    for (const x of [-1, 1]) B.box('wood', pal('oak'), 0.04, h, d, { x: x * (w / 2 - 0.02), y: h / 2 });
    B.box('wood', pal('walnut').lerp(pal('oak'), 0.35), w - 0.03, h - 0.02, 0.014, { y: h / 2, z: -d / 2 + 0.010 }, { r: 0 });
    for (let k = 0; k <= rows; k++) B.box('wood', pal('oak').lerp(pal('honey'), 0.4), w - 0.04, 0.03, d - 0.01, { y: 0.06 + (k * (h - 0.1)) / rows });
    B.slab('wood', pal('walnut'), [[-w / 2, 0], [w / 2, 0], [w / 2, 0.06], [w * 0.2, 0.10], [0, 0.17], [-w * 0.2, 0.10], [-w / 2, 0.06]], 0.03, { y: h - 0.02, z: d / 2 - 0.03 });
    // Spools are one instanced draw: body in thread color, two wooden flanges in another.
    const spots = [], gap = 0.094, hRow = (h - 0.1) / rows;
    for (let k = 1; k < rows; k++) for (let i = 0; i < Math.floor((w - 0.14) / gap); i++) { if (r() < 0.10) continue; spots.push({ x: -w / 2 + 0.10 + i * gap, y: 0.06 + k * hRow + 0.015, z: 0.02 + 0.05 * (r() - 0.5), s: 0.85 + 0.3 * r(), c: SPOOL_TONES[Math.floor((i / 5 + k * 1.7 + r() * 1.2)) % SPOOL_TONES.length] }); }
    const body = new THREE.CylinderGeometry(0.031, 0.031, 0.085, 10).toNonIndexed(), fl = (() => { const a = new THREE.CylinderGeometry(0.040, 0.040, 0.012, 10).toNonIndexed(), b = a.clone(); a.translate(0, 0.049, 0); b.translate(0, -0.049, 0); const n = a.attributes.position.count, g = new THREE.BufferGeometry(); for (const at of ['position', 'normal', 'uv']) { const s = a.attributes[at].itemSize, f = new Float32Array(n * 2 * s); f.set(a.attributes[at].array); f.set(b.attributes[at].array, n * s); g.setAttribute(at, new THREE.BufferAttribute(f, s)); } return g; })();
    const white = (g) => { g.setAttribute('color', new THREE.BufferAttribute(new Float32Array(g.attributes.position.count * 3).fill(1), 3)); return g; };
    const M = new THREE.Matrix4();
    for (const [g, name, c] of [[white(body), 'thread', (o) => pal(o.c).multiplyScalar(0.92 + 0.16 * r())], [white(fl), 'flange', () => pal('honey').multiplyScalar(0.9 + 0.2 * r())]]) {
      const im = new THREE.InstancedMesh(g, ctx.instanced('matte'), spots.length); im.name = `spools:${name}`;
      spots.forEach((o, i) => { M.makeScale(o.s, o.s, o.s); M.setPosition(o.x, o.y + 0.055 * o.s, o.z); im.setMatrixAt(i, M); im.setColorAt(i, c(o)); }); im.castShadow = im.receiveShadow = true; group.add(im);
    }
    for (const [x, c, hh] of [[-0.6, 'slate', 0.3], [-0.45, 'ivory', 0.26], [0.35, 'mustard', 0.32], [0.55, 'teal', 0.24]]) B.box('cloth', pal(c), 0.13, hh * 0.45, 0.2, { x, y: 0.075 + hh * 0.225, z: 0 });
    group.add(B.build()); return group;
  },
  stove(ctx, p) {
    const B = new Parts(ctx, 'stove'), pal = ctx.pal, [w, d, h] = p.size, iron = pal('iron');
    B.box('metal', iron, w, h - 0.2, d, { y: 0.2 + (h - 0.2) / 2 }, { r: 0.05, seg: 2 }); B.box('metal', iron.clone().multiplyScalar(0.8), w + 0.08, 0.05, d + 0.08, { y: h }, { r: 0.02 });
    for (const x of [-1, 1]) for (const z of [-1, 1]) B.lathe('metal', iron, [[0, 0], [0.03, 0], [0.02, 0.08], [0.04, 0.2], [0, 0.2]], { x: x * (w / 2 - 0.08), z: z * (d / 2 - 0.08) }, { seg: 10 });
    B.slab('metal', iron.clone().multiplyScalar(0.7), [[-0.17, 0], [0.17, 0], [0.17, 0.2], [0.08, 0.27], [-0.08, 0.27], [-0.17, 0.2]], 0.03, { y: 0.34, z: d / 2 + 0.01 }); B.slab('glow', '#ff9a3c', [[-0.11, 0], [0.11, 0], [0.11, 0.13], [0.05, 0.17], [-0.05, 0.17], [-0.11, 0.13]], 0.035, { y: 0.385, z: d / 2 + 0.012 }, { bevel: 0 });
    for (const x of [-0.055, 0.055]) B.box('metal', iron, 0.014, 0.18, 0.04, { x, y: 0.46, z: d / 2 + 0.016 }, { r: 0 });
    B.ball('metal', pal('mustard'), 0.022, { x: 0.20, y: 0.47, z: d / 2 + 0.04 });
    B.cyl('metal', iron, 0.075, 0.075, 2.9, { x: 0, y: h + 1.45, z: -0.08 }, { seg: 16 }); B.cyl('metal', iron, 0.095, 0.095, 0.05, { y: h + 0.4, z: -0.08 }, { seg: 16 });
    // kettle
    B.lathe('metal', pal('teal'), [[0, 0], [0.11, 0], [0.135, 0.05], [0.12, 0.12], [0.06, 0.165], [0, 0.17]], { x: 0.10, y: h + 0.025, z: 0.1 }); B.ball('metal', pal('mustard'), 0.018, { x: 0.10, y: h + 0.21, z: 0.1 }); B.torus('metal', pal('iron'), 0.10, 0.009, { x: 0.10, y: h + 0.17, z: 0.1 }, { arc: Math.PI, seg: 16, tube: 6 }); B.tube('metal', pal('teal'), [[0.21, h + 0.08, 0.1], [0.27, h + 0.12, 0.1], [0.30, h + 0.19, 0.1]], 0.016);
    return B.build();
  },
  armchair(ctx, p) {
    const B = new Parts(ctx, 'armchair'), pal = ctx.pal, [w, d, h] = p.size, c = pal('slate').lerp(pal('teal'), 0.25);
    B.box('cloth', c, w - 0.14, 0.22, d - 0.1, { y: 0.28, z: 0.02 }, { r: 0.06, seg: 2 }); B.box('cloth', pal('linen').lerp(pal('mustard'), 0.3), w - 0.26, 0.13, d - 0.22, { y: 0.43, z: 0.06 }, { r: 0.055, seg: 2 });
    B.box('cloth', c, w - 0.1, h - 0.28, 0.17, { y: 0.28 + (h - 0.28) / 2, z: -d / 2 + 0.11, rx: -0.10 }, { r: 0.075, seg: 2 });
    for (const x of [-1, 1]) { B.box('cloth', c, 0.17, 0.34, d - 0.10, { x: x * (w / 2 - 0.085), y: 0.36, z: 0.03 }, { r: 0.07, seg: 2 }); B.cyl('cloth', c, 0.09, 0.09, d - 0.1, { x: x * (w / 2 - 0.085), y: 0.53, z: 0.03, rx: Math.PI / 2 }, { seg: 16 }); for (const z of [-1, 1]) B.cyl('wood', pal('walnut'), 0.025, 0.018, 0.18, { x: x * (w / 2 - 0.1), y: 0.09, z: z * (d / 2 - 0.12) }, { seg: 10 }); }
    // a knitted blanket over one arm
    for (let i = 0; i < 6; i++) B.box('cloth', pal(i % 2 ? 'ivory' : 'mustard'), 0.23, 0.024, 0.075, { x: w / 2 - 0.085, y: 0.615 - 0.003 * i, z: -0.12 + i * 0.077, rx: 0.02 }, { r: 0.01 });
    for (let i = 0; i < 6; i++) B.box('cloth', pal(i % 2 ? 'ivory' : 'mustard'), 0.022, 0.30, 0.075, { x: w / 2 + 0.018, y: 0.47, z: -0.12 + i * 0.077 }, { r: 0.008 });
    return B.build();
  },
  tea_table(ctx, p) {
    const B = new Parts(ctx, 'tea-table'), pal = ctx.pal, { radius: R, height: h } = p;
    B.lathe('wood', pal('walnut'), [[0, h - 0.04], [R - 0.02, h - 0.04], [R, h - 0.02], [R, h - 0.005], [R - 0.01, h], [0, h]], {}, { seg: 28 }); B.lathe('wood', pal('walnut'), [[0, 0], [0.16, 0], [0.16, 0.03], [0.05, 0.07], [0.03, 0.18], [0.045, 0.3], [0.03, h - 0.04], [0, h - 0.04]]);
    B.lathe('matte', pal('ivory'), [[0, 0], [0.05, 0], [0.085, 0.035], [0.09, 0.08], [0.06, 0.12], [0.03, 0.13], [0, 0.133]], { x: -0.05, y: h, z: -0.03 }); B.ball('matte', pal('teal'), 0.014, { x: -0.05, y: h + 0.143, z: -0.03 }); B.tube('matte', pal('ivory'), [[0.03, h + 0.05, -0.03], [0.075, h + 0.07, -0.03], [0.10, h + 0.115, -0.03]], 0.011); B.torus('matte', pal('ivory'), 0.038, 0.008, { x: -0.145, y: h + 0.07, z: -0.03 }, { seg: 16, tube: 6 });
    for (const [x, z] of [[0.08, 0.10], [-0.10, 0.13]]) { B.lathe('matte', pal('teal'), [[0, 0], [0.022, 0], [0.034, 0.03], [0.036, 0.055], [0.032, 0.055], [0.030, 0.03], [0, 0.01]], { x, y: h + 0.006, z }); B.lathe('matte', pal('ivory'), [[0, 0], [0.05, 0.006], [0.055, 0.012], [0, 0.006]], { x, y: h, z }); }
    return B.build();
  },
  rug(ctx, p) {
    const B = new Parts(ctx, 'rug'), pal = ctx.pal, R = p.radius, rings = ['teal', 'ivory', 'mustard', 'ivory', 'slate', 'ivory', 'apricot', 'linen', 'teal'];
    rings.forEach((c, i) => { const r1 = R * (1 - i / rings.length), r0 = R * (1 - (i + 1) / rings.length); const g = new THREE.RingGeometry(Math.max(0.001, r0), r1, 48, 2); g.rotateX(-Math.PI / 2); B.add('cloth', g, pal(c).lerp(pal('linen'), 0.12), { y: 0.012 }, 0); });
    const rim = new THREE.CylinderGeometry(R, R, 0.012, 48, 1, true); B.add('cloth', rim, pal('teal'), { y: 0.006 }, 0);
    for (let i = 0; i < 60; i++) { const a = (i / 60) * TAU; B.box('cloth', pal('linen'), 0.012, 0.006, 0.05, { x: Math.cos(a) * (R + 0.02), y: 0.005, z: Math.sin(a) * (R + 0.02), ry: -a + Math.PI / 2 }, { r: 0 }); }
    return B.build();
  },
  roll_basket(ctx, p) {
    const B = new Parts(ctx, 'roll-basket'), pal = ctx.pal, { radius: R, height: h } = p, r = B.rnd;
    for (let k = 0; k < 9; k++) B.torus('cloth', pal('straw').lerp(pal('oak'), 0.25 + 0.2 * (k % 2)), R * (0.86 + 0.14 * (k / 8)), 0.022, { y: 0.022 + (k * (h - 0.05)) / 8, rx: Math.PI / 2 }, { seg: 24, tube: 6 });
    B.cyl('cloth', pal('oak'), R * 0.84, R * 0.84, 0.02, { y: 0.01 });
    [['mustard', 0.62], ['ivory', 0.74], ['teal', 0.56], ['slate', 0.68], ['apricot', 0.60], ['linen', 0.8]].forEach(([c, L], i) => { const a = i * 1.05 + 0.3, q = 0.10; B.cyl('cloth', pal(c), 0.042, 0.042, L, { x: Math.cos(a) * q, y: 0.05 + L / 2, z: Math.sin(a) * q, rx: Math.sin(a) * 0.22, rz: -Math.cos(a) * 0.22 }, { seg: 12 }); void r; });
    return B.build();
  },
  chest(ctx, p) {
    const B = new Parts(ctx, 'chest'), pal = ctx.pal, [w, d, h] = p.size;
    for (let i = 0; i < 3; i++) B.box('wood', pal('oak').lerp(pal('walnut'), 0.25), w, (h - 0.12) / 3 - 0.004, d, { y: (i + 0.5) * ((h - 0.12) / 3) }, { r: 0.012 });
    B.box('wood', pal('walnut'), w + 0.03, 0.10, d + 0.03, { y: h - 0.06 }, { r: 0.03, seg: 2 });
    for (const x of [-0.3, 0.3]) B.box('metal', pal('mustard'), 0.05, h - 0.02, d + 0.02, { x, y: h / 2 }, { r: 0.005 });
    B.box('metal', pal('mustard'), 0.08, 0.09, 0.02, { y: h - 0.14, z: d / 2 + 0.015 });
    // folded cloth on the lid
    [['ivory', 0.30], ['teal', 0.27], ['mustard', 0.25]].forEach(([c, s], i) => B.box('cloth', pal(c), s, 0.035, s * 0.8, { x: -0.16, y: h + 0.008 + i * 0.036, z: 0, ry: 0.15 * (i - 1) }, { r: 0.015 }));
    return B.build();
  },
  pendant_lamp(ctx, p) {
    const B = new Parts(ctx, 'pendant-lamp'), pal = ctx.pal, L = p.drop;
    B.cyl('matte', pal('iron'), 0.006, 0.006, L, { y: -L / 2 }, { seg: 6 });
    B.lathe('metal', pal('teal'), [[0.02, 0.16], [0.05, 0.15], [0.10, 0.10], [0.20, 0.0], [0.205, -0.01], [0.195, -0.005], [0.095, 0.09], [0.04, 0.135], [0.02, 0.14]], { y: -L - 0.12 }, { seg: 28 });
    const g = B.build(), bulb = new THREE.Mesh(new THREE.SphereGeometry(0.048, 16, 12), new THREE.MeshStandardMaterial({ color: '#4a4238', emissive: '#ffc37a', emissiveIntensity: 0, roughness: 0.4 }));
    bulb.name = 'bulb'; bulb.position.y = -L - 0.10; g.add(bulb); return g;
  },
  hanging_kite(ctx, p, q) {
    const B = new Parts(ctx, `hanging-kite-${q.id}`), pal = ctx.pal, tones = (q.extras?.tones || ['mustard', 'ivory', 'teal']).map(pal), g = new THREE.Group(), swing = new THREE.Group(); swing.name = 'swing'; g.add(swing);
    const drop = 0.34 + 0.12 * B.rnd(), y = -drop; B.cyl('matte', pal('linen'), 0.003, 0.003, drop, { y: -drop / 2 }, { seg: 5 });
    const panel = (pts, c, z = 0) => B.slab('cloth', c, pts, 0.008, { y, z, rx: -0.55 }, { bevel: 0 });
    const v = q.extras?.variant || 'diamond';
    if (v === 'diamond') { const W = 0.34, U = 0.26, D = 0.52; panel([[0, 0], [W, 0], [0, U]], tones[0]); panel([[0, 0], [0, U], [-W, 0]], tones[1]); panel([[0, 0], [-W, 0], [0, -D]], tones[2]); panel([[0, 0], [0, -D], [W, 0]], tones[1]); } else if (v === 'delta') { panel([[0, 0.2], [0.55, -0.22], [0.12, -0.16], [0, -0.3]], tones[0]); panel([[0, 0.2], [0, -0.3], [-0.12, -0.16], [-0.55, -0.22]], tones[2]); panel([[-0.1, 0.02], [0, 0.2], [0.1, 0.02], [0, -0.26]], tones[1], 0.008); } else if (v === 'hex') { for (let k = 0; k < 6; k++) { const a = (k / 6) * TAU, b = ((k + 1) / 6) * TAU; panel([[0, 0], [Math.cos(a) * 0.33, Math.sin(a) * 0.33], [Math.cos(b) * 0.33, Math.sin(b) * 0.33]], tones[k % 3]); } } else { // a fish windsock
      const prof = [[0.03, -0.42], [0.06, -0.30], [0.11, -0.12], [0.135, 0.08], [0.12, 0.24], [0.10, 0.30]]; B.lathe('cloth', tones[0], prof, { y: y - 0.05, rx: Math.PI / 2 - 0.25 }, { seg: 16 }); B.slab('cloth', tones[2], [[0, 0], [0.18, 0.12], [0.12, 0], [0.18, -0.12]], 0.01, { y: y - 0.14, z: -0.46, ry: Math.PI / 2, rz: -0.1 }, { bevel: 0 }); for (const s of [-1, 1]) B.ball('matte', pal('ivory'), 0.03, { x: s * 0.1, y: y + 0.0, z: 0.2 }); for (const s of [-1, 1]) B.ball('matte', pal('walnut'), 0.015, { x: s * 0.122, y: y + 0.005, z: 0.21 });
    }
    if (v !== 'fish') for (let k = 0; k < 4; k++) B.slab('cloth', tones[k % 3], [[-0.05, 0.025], [0, 0], [-0.05, -0.025], [0.05, -0.025], [0, 0], [0.05, 0.025]].map(([a, b]) => [a, b]), 0.006, { y: y - 0.36 - k * 0.12, z: 0.18 + k * 0.02 }, { bevel: 0 });
    swing.add(B.build()); return g;
  },
  wind_chime(ctx, p) {
    const pal = ctx.pal, g = new THREE.Group(), B = new Parts(ctx, 'chime-top'), drop = p.drop ?? 0.24; B.box('wood', pal('walnut'), 0.27, 0.03, 0.03, { x: -0.115, y: 0.012 }); B.box('wood', pal('walnut'), 0.20, 0.022, 0.022, { x: -0.16, y: -0.07, rz: 0.78 }); B.cyl('matte', pal('linen'), 0.004, 0.004, drop, { y: -drop / 2 }, { seg: 5 }); B.lathe('wood', pal('walnut'), [[0, 0], [0.075, 0], [0.08, 0.012], [0.07, 0.024], [0, 0.026]], { y: -drop }); g.add(B.build());
    const n = p.tubes, pivot = new THREE.Group(); pivot.name = 'swing'; pivot.position.y = -drop; g.add(pivot);
    for (let i = 0; i < n; i++) { const a = (i / n) * TAU, L = 0.20 + 0.035 * i, T = new Parts(ctx, `tube${i}`); T.cyl('matte', pal('linen'), 0.0025, 0.0025, 0.06, { y: -0.03 }, { seg: 4 }); T.cyl('metal', pal('mustard').lerp(col('#ffffff'), 0.15), 0.0125, 0.0125, L, { y: -0.06 - L / 2 }, { seg: 10 }); const t = T.build(); t.name = `tube${i}`; t.position.set(Math.cos(a) * 0.058, 0, Math.sin(a) * 0.058); pivot.add(t); }
    const C = new Parts(ctx, 'clapper'); C.cyl('matte', pal('linen'), 0.0025, 0.0025, 0.42, { y: -0.21 }, { seg: 4 }); C.cyl('wood', pal('oak'), 0.03, 0.03, 0.02, { y: -0.17 }, { seg: 12 }); C.slab('cloth', pal('teal'), [[0, 0.07], [0.045, 0], [0, -0.09], [-0.045, 0]], 0.006, { y: -0.46 }, { bevel: 0 }); const c = C.build(); c.name = 'clapper'; pivot.add(c);
    return g;
  },
  flower_box(ctx, p) {
    const B = new Parts(ctx, 'flower-box'), pal = ctx.pal, [w, d, h] = p.size, r = B.rnd;
    B.box('wood', pal('teal'), w, h * 0.8, d, { y: h * 0.4 }, { r: 0.015 }); B.box('wood', pal('deep_teal'), w + 0.03, 0.03, d + 0.03, { y: h * 0.8 }); for (const x of [-w * 0.35, w * 0.35]) B.box('metal', pal('iron'), 0.03, 0.04, d + 0.06, { x, y: -0.02, z: -0.01 });
    for (let i = 0; i < 46; i++) { const x = (r() - 0.5) * (w - 0.08), z = (r() - 0.5) * (d - 0.04), hh = 0.06 + 0.12 * r(); const g = new THREE.ConeGeometry(0.02 + 0.015 * r(), hh, 5); B.add('matte', g, pal('moss').lerp(pal('sage'), r()), { x, y: h * 0.8 + hh / 2, z, rx: (r() - 0.5) * 0.8, rz: (r() - 0.5) * 0.8 }, 0.1); }
    for (let i = 0; i < 26; i++) { const x = (r() - 0.5) * (w - 0.04), z = (r() - 0.4) * (d + 0.04), y = h * 0.8 + 0.06 + 0.13 * r(), c = pal(['ivory', 'mustard', 'apricot', 'ivory'][i % 4]); for (let k = 0; k < 5; k++) { const a = (k / 5) * TAU; B.ball('matte', c, 0.018, { x: x + Math.cos(a) * 0.019, y, z: z + Math.sin(a) * 0.019, sy: 0.55 }, { seg: 6 }); } B.ball('matte', pal('mustard'), 0.011, { x, y: y + 0.008, z }, { seg: 6 }); }
    return B.build();
  },
  doorstep(ctx, p) { const B = new Parts(ctx, 'doorstep'), [w, d, h] = p.size; B.box('stone', ctx.pal('stone').lerp(ctx.pal('apricot'), 0.18), w, h, d, { y: h / 2 }, { r: 0.05, seg: 2 }); return B.build(); },
  rain_barrel(ctx, p) {
    const B = new Parts(ctx, 'rain-barrel'), pal = ctx.pal, { radius: R, height: h } = p, n = 14;
    for (let i = 0; i < n; i++) { const a = (i / n) * TAU; B.box('wood', pal('oak').lerp(pal('walnut'), 0.3 * B.rnd()), (TAU * R) / n - 0.004, h, 0.035, { x: Math.sin(a) * R * 0.97, y: h / 2, z: Math.cos(a) * R * 0.97, ry: a }, { r: 0.008 }); }
    for (const y of [0.12, h / 2, h - 0.12]) B.torus('metal', pal('iron'), R * 1.03, 0.014, { y, rx: Math.PI / 2 }, { seg: 28, tube: 6 }); B.cyl('glass', '#9fb9c4', R * 0.93, R * 0.93, 0.01, { y: h - 0.08 }); B.cyl('matte', pal('deep_teal'), R * 0.9, R * 0.9, 0.02, { y: h - 0.14 });
    return B.build();
  },
  woodpile(ctx, p) {
    const B = new Parts(ctx, 'woodpile'), pal = ctx.pal, [w, d, h] = p.size, r = B.rnd;
    for (let j = 0; j < 5; j++) for (let i = 0; i < 9 - (j > 3 ? 2 : 0); i++) { const R = 0.062 + 0.012 * r(), x = -w / 2 + 0.07 + i * 0.145 + (j % 2) * 0.06 + (j > 3 ? 0.14 : 0), y = 0.07 + j * 0.135; if (x > w / 2 - 0.03) continue; B.cyl('wood', pal('walnut').lerp(pal('oak'), 0.4 * r()), R, R, d, { x, y, z: 0, rx: Math.PI / 2 }, { seg: 9 }); for (const s of [1]) B.cyl('matte', pal('honey').lerp(pal('ivory'), 0.3 * r()), R * 0.82, R * 0.82, 0.006, { x, y, z: s * (d / 2), rx: Math.PI / 2 }, { seg: 9 }); }
    for (const x of [-1, 1]) B.box('wood', pal('walnut'), 0.06, h + 0.05, 0.06, { x: x * (w / 2 + 0.01), y: h / 2, z: d / 2 - 0.06 });
    return B.build();
  },
  garden_bench(ctx, p) {
    const B = new Parts(ctx, 'garden-bench'), pal = ctx.pal, [w, d, h] = p.size, c = pal('oak').lerp(pal('stone'), 0.35);
    for (let i = 0; i < 3; i++) B.box('wood', c, w, 0.03, d / 3 - 0.012, { y: 0.43, z: -d / 2 + (i + 0.5) * (d / 3) }); for (let i = 0; i < 2; i++) B.box('wood', c, w, 0.09, 0.025, { y: 0.56 + i * 0.13, z: -d / 2 + 0.0 - i * 0.02, rx: -0.12 });
    for (const x of [-1, 1]) { B.box('wood', c, 0.06, 0.42, 0.06, { x: x * (w / 2 - 0.08), y: 0.21, z: d / 2 - 0.05 }); B.box('wood', c, 0.06, h, 0.06, { x: x * (w / 2 - 0.08), y: h / 2, z: -d / 2 + 0.02, rx: -0.06 }); B.box('wood', c, 0.06, 0.05, d + 0.02, { x: x * (w / 2 - 0.08), y: 0.60, z: 0 }); }
    return B.build();
  },
  gate_post(ctx, p) {
    const B = new Parts(ctx, 'gate-post'), pal = ctx.pal, h = p.height; B.box('wood', pal('walnut').lerp(pal('stone'), 0.2), 0.16, h, 0.16, { y: h / 2 }, { r: 0.02 }); B.cyl('wood', pal('walnut'), 0.02, 0.13, 0.12, { y: h + 0.06, ry: Math.PI / 4 }, { seg: 4 });
    B.box('metal', pal('iron'), 0.02, 0.02, 0.22, { y: h - 0.16, z: 0.16 }); for (const [x, z] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) B.box('metal', pal('iron'), 0.012, 0.17, 0.012, { x: x * 0.05, y: h - 0.30, z: 0.25 + z * 0.05 }, { r: 0 }); B.box('metal', pal('iron'), 0.13, 0.016, 0.13, { y: h - 0.39, z: 0.25 }); B.cyl('metal', pal('iron'), 0.01, 0.095, 0.07, { y: h - 0.18, z: 0.25, ry: Math.PI / 4 }, { seg: 4 }); B.box('glow', '#ffce86', 0.06, 0.10, 0.06, { y: h - 0.32, z: 0.25 }, { r: 0.02 });
    return B.build();
  },
  kite_sign(ctx) {
    const B = new Parts(ctx, 'kite-sign'), pal = ctx.pal, W = 0.23, U = 0.2, D = 0.34;
    B.box('wood', pal('walnut'), 0.05, 0.05, 0.20, { y: 0.42, z: 0.04 }); const t = { y: 0, z: 0.06 };
    for (const [c, pts] of [['mustard', [[0, 0], [W, 0], [0, U]]], ['ivory', [[0, 0], [0, U], [-W, 0]]], ['teal', [[0, 0], [-W, 0], [0, -D]]], ['apricot', [[0, 0], [0, -D], [W, 0]]]]) B.slab('wood', pal(c), pts, 0.035, t, { bevel: 0.004 });
    B.box('wood', pal('walnut'), 0.022, U + D, 0.03, { y: (U - D) / 2, z: 0.085 }); B.box('wood', pal('walnut'), W * 2, 0.022, 0.03, { z: 0.085 }); B.cyl('matte', pal('linen'), 0.004, 0.004, 0.24, { y: 0.31, z: 0.07 }, { seg: 5 });
    for (let k = 0; k < 3; k++) B.slab('cloth', pal(['mustard', 'ivory', 'teal'][k]), [[-0.055, 0.028], [0, 0.004], [0.055, 0.028], [0.055, -0.028], [0, -0.004], [-0.055, -0.028]], 0.01, { x: 0.02 * (k % 2 ? 1 : -1), y: -D - 0.10 - k * 0.12, z: 0.06 }, { bevel: 0 }); B.cyl('matte', pal('linen'), 0.004, 0.004, 0.42, { y: -D - 0.2, z: 0.06 }, { seg: 5 });
    return B.build();
  },
  kite_reel(ctx, p) {
    const B = new Parts(ctx, 'kite-reel'), pal = ctx.pal, h = p.height; B.box('wood', pal('walnut').lerp(pal('stone'), 0.2), 0.10, h, 0.10, { y: h / 2 }, { r: 0.015 }); B.cyl('wood', pal('walnut'), 0.015, 0.075, 0.07, { y: h + 0.03, ry: Math.PI / 4 }, { seg: 4 });
    const g = B.build(), R = new Parts(ctx, 'reel-wheel'); R.cyl('cloth', pal('linen'), 0.07, 0.07, 0.10, { rx: Math.PI / 2 }, { seg: 16 }); for (const s of [-1, 1]) R.cyl('wood', pal('honey'), 0.115, 0.115, 0.016, { z: s * 0.058, rx: Math.PI / 2 }, { seg: 20 }); R.box('metal', pal('mustard'), 0.015, 0.10, 0.015, { y: 0.05, z: 0.08 }); R.cyl('wood', pal('walnut'), 0.013, 0.013, 0.07, { y: 0.10, z: 0.115, rx: Math.PI / 2 }); const w = R.build(); w.name = 'wheel'; w.position.set(0, h - 0.17, 0.115); g.add(w); return g;
  },
  bunting(ctx, p, q) { // rope and flags; the flags are posed from the wind each frame
    const pal = ctx.pal, g = new THREE.Group(), a = new THREE.Vector3(0, 0, 0), to = q.extras.to, b = enu(to[0] - q.position[0], to[1] - q.position[1], to[2] - q.position[2]), n = p.flags, sag = 0.55;
    const at = (f) => a.clone().lerp(b, f).add(new THREE.Vector3(0, -sag * 4 * f * (1 - f), 0));
    const B = new Parts(ctx, 'bunting-rope'); B.tube('matte', pal('linen'), Array.from({ length: 13 }, (_, i) => at(i / 12)), 0.007, { seg: 40, rad: 5 }); g.add(B.build());
    const s = new THREE.Shape(); s.moveTo(-0.11, 0); s.lineTo(0.11, 0); s.lineTo(0, -0.27); s.closePath(); const fg = new THREE.ShapeGeometry(s); fg.setAttribute('color', new THREE.BufferAttribute(new Float32Array(fg.attributes.position.count * 3).fill(1), 3));
    const im = new THREE.InstancedMesh(fg, ctx.instanced('cloth', THREE.DoubleSide), n); im.name = 'flags'; im.castShadow = true; im.frustumCulled = false;
    const tones = ['mustard', 'ivory', 'teal', 'apricot', 'slate'];
    im.userData.spots = []; for (let i = 0; i < n; i++) { const f = (i + 0.7) / (n + 0.4), P = at(f), Q = at(f + 0.01); im.userData.spots.push({ p: P, yaw: Math.atan2(-(Q.z - P.z), Q.x - P.x), tilt: Math.atan2(Q.y - P.y, Math.hypot(Q.x - P.x, Q.z - P.z)), ph: i * 1.7 }); im.setColorAt(i, pal(tones[i % 5])); }
    g.add(im); return g;
  },
};
void clamp; void mix; void surface; void stream;

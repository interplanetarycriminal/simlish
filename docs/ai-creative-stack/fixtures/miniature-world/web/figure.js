// People, built from a few turned shapes and posed by closed-form functions. pose() takes plain numbers, so the same
// figure plays live and renders to film. Figure frame: feet at the origin, facing +z, left hand at +x.
import { THREE, Parts, col, clamp, mix } from './kit.js';

const UP = new THREE.Vector3(0, 1, 0);
const v3 = (a) => (a.isVector3 ? a : new THREE.Vector3(...a));

/** A hanging strip of cloth: 5 columns by n rows, rebuilt from a wave each frame. */
export class Ribbon {
  constructor(ctx, { color, width, length, rows = 14, cols = 4, notch = null }) {
    this.o = { width, length, rows, cols };
    const N = (rows + 1) * (cols + 1), g = new THREE.BufferGeometry(), idx = [];
    for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) { if (notch && notch(i, j, cols, rows)) continue; const a = j * (cols + 1) + i, b = a + 1, c = a + cols + 1, d = c + 1; idx.push(a, c, b, b, c, d); }
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(N * 3), 3)); g.setAttribute('normal', new THREE.BufferAttribute(new Float32Array(N * 3), 3)); g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(N * 2), 2));
    const c = col(color), cc = new Float32Array(N * 3); for (let k = 0; k < N; k++) { cc[k * 3] = c.r; cc[k * 3 + 1] = c.g; cc[k * 3 + 2] = c.b; } g.setAttribute('color', new THREE.BufferAttribute(cc, 3));
    for (let j = 0; j <= rows; j++) for (let i = 0; i <= cols; i++) g.attributes.uv.setXY(j * (cols + 1) + i, i / cols, (j / rows) * 3);
    g.setIndex(idx);
    this.mesh = new THREE.Mesh(g, ctx.clothDouble); this.mesh.castShadow = this.mesh.receiveShadow = true; this.mesh.frustumCulled = false;
  }
  /** line(f) gives the center of the strip at f in 0..1 and across(f) its width direction; both in the parent's frame. */
  set(line, across) {
    const { rows, cols, width } = this.o, p = this.mesh.geometry.attributes.position;
    for (let j = 0; j <= rows; j++) { const f = j / rows, c = line(f), a = across(f); for (let i = 0; i <= cols; i++) { const u = (i / cols - 0.5) * width, curl = 0.02 * Math.cos((i / cols) * Math.PI * 2 + f * 5) * f; p.setXYZ(j * (cols + 1) + i, c.x + a.x * u, c.y + a.y * u + curl, c.z + a.z * u); } }
    p.needsUpdate = true; this.mesh.geometry.computeVertexNormals();
  }
}

function limb(ctx, color, r0, r1) {
  const B = new Parts(ctx, 'limb'); B.add('matte', new THREE.CylinderGeometry(r1, r0, 1, 14, 1).translate(0, 0.5, 0), col(color), null, 0); B.ball('matte', color, r0, {}, { seg: 14, jitter: 0 }); B.ball('matte', color, r1, { y: 1, sy: 1 }, { seg: 14, jitter: 0 });
  const g = B.build().children[0];
  // Keep the end caps round when the limb is stretched to its length: scale only the shaft.
  const p = g.geometry.attributes.position, base = p.array.slice();
  g.userData.setLength = (L) => { for (let i = 0; i < p.count; i++) { const y = base[i * 3 + 1]; p.setY(i, y <= 0 ? y : y >= 1 ? L + (y - 1) : y * L); } p.needsUpdate = true; };
  return g;
}

export class Figure {
  constructor(ctx, look) {
    this.look = look; const pal = ctx.pal, L = look;
    this.root = new THREE.Group(); this.root.name = L.id;
    this.hips = new THREE.Group(); this.chest = new THREE.Group(); this.head = new THREE.Group();
    this.root.add(this.hips); this.hips.add(this.chest); this.chest.add(this.head);
    const C = { dress: pal(L.dress), top: pal(L.top), apron: pal('ivory'), skin: pal('skin'), hair: pal(L.hair), boot: pal('walnut') };
    // Skirts: one standing, one seated. Both start at the hips (y = 0 here is the hip line, 0.52 m up).
    const S = new Parts(ctx, 'skirt-stand');
    S.lathe('matte', C.dress, [[0, -0.385], [0.235, -0.385], [0.245, -0.36], [0.225, -0.25], [0.19, -0.10], [0.165, 0.02], [0.15, 0.10], [0, 0.10]], {}, { seg: 36, jitter: 0 });
    if (L.apron) { const g = new THREE.LatheGeometry([[0.232, -0.33], [0.242, -0.315], [0.231, -0.25], [0.197, -0.10], [0.172, 0.02], [0.158, 0.08]].map(([a, b]) => new THREE.Vector2(a, b)), 20, -0.95, 1.9); S.add('cloth', g, C.apron, { sx: 1.02, sz: 1.02 }, 0); S.box('cloth', C.apron.clone().multiplyScalar(0.9), 0.13, 0.085, 0.012, { x: 0.045, y: -0.13, z: 0.214, rx: 0.20, ry: 0.2 }, { r: 0.005, jitter: 0 }); S.torus('cloth', C.apron, 0.163, 0.012, { y: 0.045, rx: Math.PI / 2 }, { seg: 28, tube: 6, jitter: 0 }); }
    this.skirtStand = S.build(); this.hips.add(this.skirtStand);
    const Q = new Parts(ctx, 'skirt-sit');
    Q.lathe('matte', C.dress, [[0, -0.10], [0.185, -0.10], [0.20, -0.06], [0.185, 0.01], [0.155, 0.10], [0, 0.10]], {}, { seg: 30, jitter: 0 });
    Q.ball('matte', C.dress, 0.2, { x: 0, y: -0.035, z: 0.15, sx: 1.02, sy: 0.42, sz: 1.12 }, { seg: 24, jitter: 0 }); Q.add('matte', new THREE.CylinderGeometry(0.165, 0.20, 0.34, 28, 1).translate(0, 0, 0), C.dress, { y: -0.20, z: 0.215, sz: 0.62 }, 0);
    if (L.apron) { Q.ball('cloth', C.apron, 0.2, { x: 0, y: -0.022, z: 0.155, sx: 0.82, sy: 0.43, sz: 1.13 }, { seg: 24, jitter: 0 }); Q.torus('cloth', C.apron, 0.163, 0.012, { y: 0.045, rx: Math.PI / 2 }, { seg: 28, tube: 6, jitter: 0 }); }
    this.skirtSit = Q.build(); this.hips.add(this.skirtSit);
    // Boots
    this.boots = [1, -1].map((s) => { const B = new Parts(ctx, `boot${s}`); B.ball('matte', C.boot, 0.075, { y: 0.06, z: 0.035, sx: 0.82, sy: 0.72, sz: 1.28 }, { seg: 14, jitter: 0 }); B.cyl('matte', C.boot, 0.058, 0.062, 0.14, { y: 0.11, z: -0.015 }, { seg: 14, jitter: 0 }); B.box('matte', C.boot.clone().multiplyScalar(0.6), 0.13, 0.022, 0.20, { y: 0.011, z: 0.03 }, { r: 0.01, jitter: 0 }); const g = B.build(); this.root.add(g); g.userData.s = s; return g; });
    // Torso
    const T = new Parts(ctx, 'torso');
    T.lathe('matte', C.top, [[0, 0.0], [0.15, 0.0], [0.165, 0.06], [0.172, 0.14], [0.165, 0.22], [0.135, 0.29], [0.075, 0.335], [0, 0.345]], { sz: 0.92 }, { seg: 32, jitter: 0 });
    for (let k = 0; k < 3; k++) T.ball('matte', pal('walnut'), 0.013, { x: 0, y: 0.07 + k * 0.075, z: 0.158 + (k === 1 ? 0.002 : 0) }, { seg: 8, jitter: 0 });
    T.torus('matte', C.top.clone().multiplyScalar(0.86), 0.154, 0.018, { y: 0.012, rx: Math.PI / 2 }, { seg: 28, tube: 8, jitter: 0 });
    this.torso = T.build(); this.chest.add(this.torso);
    // Head
    const H = new Parts(ctx, 'head'), R = 0.188;
    H.ball('matte', C.skin, R, { sy: 0.97, sx: 1.0 }, { seg: 32, jitter: 0 });
    for (const s of [-1, 1]) { H.ball('matte', C.skin.clone().lerp(col('#e2896c'), 0.62), 0.036, { x: s * 0.112, y: -0.056, z: 0.1395, sz: 0.30, sy: 0.82, ry: s * 0.66 }, { seg: 14, jitter: 0 }); H.ball('matte', C.skin, 0.036, { x: s * (R - 0.004), y: -0.02, z: 0.0, sx: 0.6 }, { seg: 12, jitter: 0 }); }
    H.ball('matte', C.skin.clone().lerp(col('#e58f72'), 0.22), 0.030, { y: -0.022, z: R - 0.002, sy: 0.9 }, { seg: 14, jitter: 0 });
    if (L.bun) {
      // One hair shell set back and up, so the face comes out of it with a clean hairline.
      H.ball('matte', C.hair, R * 1.03, { y: 0.026, z: -0.040, sx: 1.015 }, { seg: 32, jitter: 0 });
      H.ball('matte', C.hair, R * 0.80, { y: -0.060, z: -0.070, sy: 0.80 }, { seg: 24, jitter: 0 });
      for (const s of [-1, 1]) { H.ball('matte', C.hair, 0.062, { x: s * 0.150, y: 0.030, z: 0.050, sx: 0.52, sy: 1.25, sz: 0.9, ry: s * 0.3 }, { seg: 16, jitter: 0 }); H.ball('matte', C.hair, 0.080, { x: s * 0.064, y: 0.145, z: 0.098, sx: 1.06, sy: 0.46, sz: 0.66, rz: -s * 0.34, rx: 0.5 }, { seg: 18, jitter: 0 }); }
      H.ball('matte', C.hair, 0.088, { y: 0.222, z: -0.075, sy: 0.86 }, { seg: 22, jitter: 0 }); H.torus('matte', C.hair.clone().multiplyScalar(0.9), 0.062, 0.022, { y: 0.178, z: -0.062, rx: Math.PI / 2 - 0.4 }, { seg: 20, tube: 8, jitter: 0 });
H.tube('wood', pal('honey').multiplyScalar(0.8), [[-0.165, 0.170, -0.020], [0, 0.236, -0.075], [0.165, 0.302, -0.130]], 0.0062, { seg: 6, rad: 6, jitter: 0 }); for (const s of [-1, 1]) H.ball('wood', pal('mustard'), 0.015, { x: s * 0.168, y: 0.236 + s * 0.067, z: -0.075 - s * 0.056 }, { seg: 10, jitter: 0 });
    } else { // a knitted cap
      const cap = new THREE.SphereGeometry(R * 1.06, 28, 16, 0, Math.PI * 2, 0, Math.PI * 0.46); H.add('cloth', cap, pal(L.cap), { rx: -0.22, y: 0.012 }, 0); H.torus('cloth', pal(L.cap).multiplyScalar(0.9), R * 1.03, 0.028, { y: 0.032, rx: Math.PI / 2 - 0.22, z: -0.01 }, { seg: 30, tube: 8, jitter: 0 }); H.ball('cloth', pal('ivory'), 0.055, { y: 0.215, z: -0.045 }, { seg: 14, jitter: 0 });
      for (const s of [-1, 1]) H.ball('matte', C.hair, 0.05, { x: s * 0.15, y: -0.01, z: 0.06, sx: 0.5, sy: 1.1 }, { seg: 12, jitter: 0 }); H.ball('matte', C.hair, 0.15, { y: -0.03, z: -0.075, sy: 0.8 }, { seg: 16, jitter: 0 });
    }
    if (L.glasses) { for (const s of [-1, 1]) { H.torus('metal', pal('mustard').lerp(col('#fff3d0'), 0.15), 0.052, 0.0062, { x: s * 0.068, y: 0.018, z: 0.181, ry: s * 0.24 }, { seg: 28, tube: 8, jitter: 0 }); H.tube('metal', pal('mustard'), [[s * 0.116, 0.024, 0.166], [s * 0.168, 0.028, 0.085], [s * 0.185, 0.012, 0.0]], 0.0045, { seg: 10, rad: 5 }); } H.tube('metal', pal('mustard'), [[-0.020, 0.022, 0.191], [0, 0.030, 0.196], [0.020, 0.022, 0.191]], 0.0048, { seg: 8, rad: 5 }); }
    this.head.add(H.build());
    const dark = new THREE.MeshStandardMaterial({ color: '#2b211f', roughness: 0.25 }), white = new THREE.MeshBasicMaterial({ color: '#ffffff' }), hairM = ctx.material('matte');
    this.eyes = [1, -1].map((s) => { const g = new THREE.Group(); g.position.set(s * 0.066, 0.016, 0.1655); g.rotation.y = s * 0.30; const e = new THREE.Mesh(new THREE.SphereGeometry(1, 18, 14), dark); e.scale.set(0.0225, 0.031, 0.013); const h = new THREE.Mesh(new THREE.SphereGeometry(0.0078, 10, 8), white); h.position.set(0.007, 0.0125, 0.0115); g.add(e, h); this.head.add(g); return g; });
    const browB = [1, -1].map((s) => { const B = new Parts(ctx, 'brow'); B.add('matte', new THREE.CapsuleGeometry(0.0075, 0.042, 4, 8).rotateZ(Math.PI / 2), L.bun ? C.hair.clone().multiplyScalar(0.60) : C.hair, null, 0); const g = B.build(); g.position.set(s * 0.070, 0.083, 0.168); g.rotation.set(-0.25, s * 0.36, 0); this.head.add(g); g.userData.s = s; return g; });
    this.brows = browB; void hairM;
    const mm = new THREE.MeshStandardMaterial({ color: '#8d4a3c', roughness: 0.6 }); this.mouth = new THREE.Mesh(new THREE.TorusGeometry(0.042, 0.0062, 8, 20, Math.PI), mm); this.mouth.rotation.set(0.22, 0, Math.PI); this.mouth.position.set(0, -0.066, 0.1745); this.head.add(this.mouth);
    // Arms
    this.arms = [1, -1].map((s) => {
      const up = limb(ctx, C.top, 0.054, 0.047), fo = limb(ctx, C.top, 0.047, 0.041), B = new Parts(ctx, 'hand');
      B.ball('matte', C.skin, 0.046, { sx: 0.82, sy: 1.12, sz: 0.66, y: 0.03 }, { seg: 14, jitter: 0 }); B.ball('matte', C.skin, 0.020, { x: -s * 0.034, y: 0.022, z: 0.012, sy: 1.5, rz: s * 0.6 }, { seg: 10, jitter: 0 }); B.torus('matte', C.top.clone().multiplyScalar(0.86), 0.038, 0.013, { y: -0.012, rx: Math.PI / 2 }, { seg: 18, tube: 6, jitter: 0 });
      const hand = B.build(); this.root.add(up, fo, hand); return { s, up, fo, hand, L1: 0.182, L2: 0.180, shoulder: new THREE.Vector3(s * 0.150, 0.262, 0.0) };
    });
    for (const a of this.arms) { a.up.userData.setLength(a.L1); a.fo.userData.setLength(a.L2); }
    // Scarf: a wrapped roll and two tails. One tail is missing a kite-shaped piece: she has cut it out.
    if (L.scarf) {
      const K = new Parts(ctx, 'scarf'); K.torus('cloth', pal('red'), 0.105, 0.040, { y: 0.335, rx: Math.PI / 2 + 0.10, sx: 1.0, sz: 0.8 }, { seg: 32, tube: 12, jitter: 0 }); K.torus('cloth', pal('red').multiplyScalar(0.92), 0.098, 0.034, { y: 0.368, rx: Math.PI / 2 - 0.12 }, { seg: 32, tube: 12, jitter: 0 }); K.ball('cloth', pal('red'), 0.045, { x: 0.072, y: 0.325, z: 0.082, sz: 0.8 }, { seg: 14, jitter: 0 }); this.chest.add(K.build());
      this.tailFront = new Ribbon(ctx, { color: ctx.pal('red'), width: 0.115, length: 0.34, rows: 12 });
      this.tailBack = new Ribbon(ctx, { color: ctx.pal('red'), width: 0.125, length: 0.66, rows: 22, cols: 6, notch: (i, j, c, r) => { const y = r - 4.2 - j, x = i - (c - 1) / 2 + 1.4; return Math.abs(x) * 1.5 + Math.abs(y) < 3.1; } });
      this.root.add(this.tailFront.mesh, this.tailBack.mesh);
    }
    this.root.traverse((o) => { if (o.isMesh) o.frustumCulled = false; });
  }

  /**
   * pose: { at: Vector3, yaw, sit: 0|1, seat, walk: metres walked (or null), lean, twist, headYaw, headPitch, headRoll,
   *   blink, smile, brow, left, right: hand targets in world space (or null), wind: 0..1, windDir (world), t,
   *   feet: [left, right] as { at: Vector3 in world space, pitch, yaw } with `step` counting footfalls (a film's planted feet; replaces the walk formula) }
   */
  pose(p) {
    const r = this.root, L = this.look, s = L.scale || 1; r.position.copy(p.at); r.rotation.y = p.yaw || 0; r.scale.setScalar(s);
    const sit = p.sit ? 1 : 0, seat = (p.seat || 0.46) / s, t = p.t || 0, breathe = Math.sin(t * 1.9) * 0.004;
    const ph = p.feet ? Math.PI * ((p.step || 0) + 0.5) : p.walk != null ? (p.walk / (0.46 * s)) * Math.PI : 0, moving = p.feet || p.walk != null ? (p.walkAmount ?? 1) : 0;
    const bob = moving * (Math.abs(p.feet ? Math.cos(ph) : Math.sin(ph)) * 0.022 - 0.008), hipY = sit ? seat + 0.075 : 0.52;
    this.skirtStand.visible = !sit; this.skirtSit.visible = !!sit;
    this.hips.position.set(0, hipY + bob, 0); this.hips.rotation.set(0, moving * Math.sin(ph) * 0.10, moving * Math.cos(ph) * 0.028);
    this.skirtStand.rotation.x = moving * Math.sin(ph) * 0.06; this.skirtStand.scale.set(1 + 0.02 * moving * Math.sin(ph * 2), 1, 1 + 0.03 * moving * Math.sin(ph * 2 + 1));
    this.chest.position.set(0, 0.08 + breathe, 0); this.chest.rotation.set((p.lean || 0) + moving * 0.05, (p.twist || 0) - moving * Math.sin(ph) * 0.10, p.tilt || 0, 'YXZ');
    this.head.position.set(0, 0.475 + breathe, 0.012); this.head.rotation.set(p.headPitch || 0, p.headYaw || 0, p.headRoll || 0, 'YXZ');
    const blink = clamp(p.blink || 0); for (const e of this.eyes) e.scale.y = 1 - 0.92 * blink;
    const look = p.look || [0, 0]; for (const [k, e] of this.eyes.entries()) { e.position.x = (k ? -1 : 1) * 0.066 + look[0] * 0.008; e.position.y = 0.016 + look[1] * 0.008; }
    const smile = p.smile ?? 0.35; this.mouth.scale.set(mix(0.62, 1.12, smile), mix(0.10, 0.78, smile), 1);
    for (const b of this.brows) { const k = p.brow || 0; b.position.y = 0.083 + 0.020 * Math.max(0, k) - 0.006 * Math.max(0, -k); b.rotation.z = b.userData.s * (-0.10 + 0.26 * Math.min(0, k) * -1 * -1 - 0.12 * Math.max(0, k)); }
    for (const [k, b] of this.boots.entries()) { const q = ph + (k ? Math.PI : 0), side = b.userData.s; if (p.feet) { r.updateMatrixWorld(true); const f = p.feet[k]; r.worldToLocal(b.position.copy(f.at)); b.rotation.set(f.pitch || 0, side * 0.10 + (f.yaw ?? r.rotation.y) - r.rotation.y, 0); } else if (sit) { b.position.set(side * 0.085, 0.0, 0.27); b.rotation.set(0, side * 0.12, 0); } else { b.position.set(side * 0.078, moving * Math.max(0, Math.cos(q)) * 0.055, moving * Math.sin(q) * 0.12); b.rotation.set(moving * Math.sin(q) * -0.25 * (Math.cos(q) > 0 ? 1 : 0.3), side * 0.10, 0); } }
    r.updateMatrixWorld(true);
    // Arms: two bones to a world target, elbows out and down.
    const inv = r.matrixWorld.clone().invert(), toRoot = (w) => w.clone().applyMatrix4(inv), chestM = new THREE.Matrix4().copy(inv).multiply(this.chest.matrixWorld);
    this.handWorld = {};
    for (const a of this.arms) {
      const S = a.shoulder.clone().applyMatrix4(chestM), given = a.s > 0 ? p.left : p.right, swing = moving * Math.sin(ph + (a.s > 0 ? Math.PI : 0)) * 0.10; // an arm goes forward with the other foot
      const T = given ? toRoot(v3(given)) : sit ? new THREE.Vector3(a.s * 0.11, hipY + 0.07, 0.24) : new THREE.Vector3(a.s * 0.235, hipY - 0.02 + 0.02 * Math.abs(swing), 0.03 + swing);
      const d = T.clone().sub(S); let D = d.length(); const max = a.L1 + a.L2 - 0.004; if (D > max) { T.copy(S).add(d.multiplyScalar(max / D)); D = max; }
      const dir = T.clone().sub(S).normalize(), x = (a.L1 * a.L1 - a.L2 * a.L2 + D * D) / (2 * D), h = Math.sqrt(Math.max(0, a.L1 * a.L1 - x * x));
      const pole = (p.pole ? v3(p.pole).clone().setX(v3(p.pole).x * a.s) : new THREE.Vector3(a.s * 0.75, -0.75, -0.25)), n = pole.sub(dir.clone().multiplyScalar(pole.dot(dir))).normalize();
      const E = S.clone().add(dir.clone().multiplyScalar(x)).add(n.multiplyScalar(h));
      const aim = (m, from, to) => { m.position.copy(from); m.quaternion.setFromUnitVectors(UP, to.clone().sub(from).normalize()); };
      aim(a.up, S, E); aim(a.fo, E, T); a.hand.position.copy(T); a.hand.quaternion.copy(a.fo.quaternion);
      if (p.handTurn) a.hand.rotateY(p.handTurn * a.s);
      this.handWorld[a.s > 0 ? 'left' : 'right'] = T.clone().applyMatrix4(r.matrixWorld); this.reachError = Math.max(this.reachError || 0, given ? toRoot(v3(given)).distanceTo(T) : 0);
    }
    if (this.tailBack) {
      const neck = new THREE.Vector3(0.085, 0.325, 0.135).applyMatrix4(chestM), nape = new THREE.Vector3(-0.055, 0.345, -0.115).applyMatrix4(chestM);
      const w = p.wind || 0, wd = p.windDir ? p.windDir.clone().transformDirection(inv) : new THREE.Vector3(0, 0, -1), f1 = 0.34, f2 = 0.66;
      const hang = (f, len, ph0, k) => { const a = clamp(w * 1.25) * (1.30 - 0.35 * (1 - f)), wave = Math.sin(t * (5.2 + k) - f * 5.0 + ph0) * (0.02 + 0.10 * clamp(w)) * f; return { out: Math.sin(a) * len * f, down: Math.cos(a) * len * f, wave }; };
      const side = new THREE.Vector3().crossVectors(UP, wd).normalize();
      this.tailFront.set((f) => { const q = hang(f, f1, 0.4, 0.3); return neck.clone().add(wd.clone().multiplyScalar(q.out * 0.75)).add(new THREE.Vector3(0, -q.down, 0.055 * Math.sin(Math.min(1, f * 1.6) * 1.57) + (sit ? 0.03 * f : 0.0))).add(side.clone().multiplyScalar(q.wave * 0.6)); }, (f) => new THREE.Vector3(1, 0, 0).lerp(side, 0.5 * clamp(w) * f).normalize());
      this.tailBack.set((f) => { const q = hang(f, f2, 0, 0); return nape.clone().add(wd.clone().multiplyScalar(q.out)).add(new THREE.Vector3(0, -q.down * (sit ? 0.86 : 0.92), -0.10 * Math.min(1, f * 3) * (1 - clamp(w)) - (sit ? 0.06 * f : 0.04 * f))).add(side.clone().multiplyScalar(q.wave)).add(new THREE.Vector3(0, Math.sin(t * 6.4 - f * 6.2) * 0.05 * clamp(w) * f, 0)); }, (f) => new THREE.Vector3(1, 0, 0).lerp(new THREE.Vector3(0, 0.35, 0).add(side), 0.8 * clamp(w) * Math.min(1, f * 2)).normalize());
    }
  }
  /** World position of the head's center, for look-at and masks. */
  headWorld() { return this.head.getWorldPosition(new THREE.Vector3()); }
}

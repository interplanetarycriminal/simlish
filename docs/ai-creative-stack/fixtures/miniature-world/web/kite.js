// The torn kite: painted sail, spars, the red patch with its stitches, tail, string and the mender's needle.
// Kite frame: face toward +z, nose up +y, origin where the spars cross.
import { THREE, Parts, col, clamp, mix, smooth, ease } from './kit.js';

const D2 = (x, y) => Math.hypot(x, y);
/** Paint the sail: four tones, seams, hem, a heron in flight, and the tear the patch will cover. */
function paintSail(pal, W, U, D, tear) {
  const N = 384, d = new Uint8Array(N * N * 4), c = (k) => { const q = col(pal(k)).convertLinearToSRGB(); return [q.r, q.g, q.b]; };
  const iv = c('ivory'), te = c('teal'), mu = c('mustard'), ap = c('apricot'), sl = c('slate_dark'), H = U + D;
  const seg = (px, py, a, b) => { const vx = b[0] - a[0], vy = b[1] - a[1], t = clamp(((px - a[0]) * vx + (py - a[1]) * vy) / (vx * vx + vy * vy)); return D2(px - a[0] - vx * t, py - a[1] - vy * t); };
  for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
    const x = ((i + 0.5) / N - 0.5) * 2 * W, y = U - ((j + 0.5) / N) * H; // metres
    let k = y > 0 ? (x > 0 ? iv : te) : x > 0 ? mu : iv;
    k = k.slice();
    // a pale band across the wings and one near the tail
    const e = y > 0 ? Math.abs(x) / W + y / U : Math.abs(x) / W - y / D; // 1 at the hem
    if (e > 0.70 && e < 0.80) k = y > 0 ? (x > 0 ? ap : iv).slice() : (x > 0 ? iv : te).slice();
    // heron: body, neck and legs as strokes, on the ivory lower panel and teal upper panel
    const hx = (x + 0.01) * 0.80, hy = (y - 0.115) * 0.80;
    const body = D2((hx) / 0.085, hy / 0.030) < 1, neck = Math.min(seg(hx, hy, [0.07, 0.008], [0.115, 0.05]), seg(hx, hy, [0.115, 0.05], [0.10, 0.10])) < 0.011, beak = seg(hx, hy, [0.10, 0.102], [0.165, 0.092]) < 0.006 * (1 - clamp((hx - 0.1) / 0.09)), wing = hy > 0 && D2((hx + 0.03) / 0.15, (hy - 0.005) / 0.075) < 1 && hx < 0.055 && hy > 0.35 * (hx + 0.02), legs = Math.min(seg(hx, hy, [-0.06, -0.01], [-0.17, -0.02]), seg(hx, hy, [-0.06, -0.004], [-0.17, -0.004])) < 0.0045;
    if (body || neck || beak || wing || legs) { const s = wing ? 0.12 : 0; k = sl.map((v) => v + s); }
    const weave = 1 + 0.030 * Math.sin(i * 1.3) * Math.sin(j * 1.3);
    if (Math.abs(x) < 0.006 || Math.abs(y) < 0.006) k = k.map((v) => v * 0.80);
    if (e > 0.955) k = k.map((v) => v * 0.86);
    if (e > 0.93 && e < 0.944 && ((i + j) % 12) < 7) k = k.map((v) => mix(v, 1, 0.4));
    // the tear: a jagged dark slot on the lower right panel
    const tx = x - tear[0], ty = y - tear[1], w = 0.024 * (1 - Math.abs(ty) / 0.095) * (1 + 0.5 * Math.sin(ty * 190)); if (Math.abs(ty) < 0.095 && Math.abs(tx - 0.25 * ty) < w) k = [0.20, 0.14, 0.11];
    const o = (j * N + i) * 4; for (let q = 0; q < 3; q++) d[o + q] = clamp(k[q] * weave) * 255; d[o + 3] = 255;
  }
  const t = new THREE.DataTexture(d, N, N, THREE.RGBAFormat); t.colorSpace = THREE.SRGBColorSpace; t.flipY = false; t.magFilter = THREE.LinearFilter; t.minFilter = THREE.LinearMipmapLinearFilter; t.generateMipmaps = true; t.anisotropy = 4; t.needsUpdate = true;
  return t;
}

export class Kite {
  constructor(ctx, params) {
    const pal = ctx.pal, W = params.width / 2, U = params.height * 0.38, D = params.height * 0.62; this.W = W; this.U = U; this.D = D; this.ctx = ctx;
    this.root = new THREE.Group(); this.root.name = 'kite-heron';
    this.tear = [-0.145, -0.20];
    const tex = paintSail(pal, W, U, D, this.tear);
    // Sail: a fan grid per quadrant so the cloth can belly.
    const n = 14, pos = [], uv = [], idx = [], q4 = [[W, 0, 0, U], [0, U, -W, 0], [-W, 0, 0, -D], [0, -D, W, 0]];
    for (const [ax, ay, bx, by] of q4) { const base = pos.length / 3, at = []; for (let i = 0; i <= n; i++) for (let j = 0; j <= n - i; j++) { at[i * 20 + j] = pos.length / 3; const x = (ax * i + bx * j) / n, y = (ay * i + by * j) / n; pos.push(x, y, 0); uv.push(x / (2 * W) + 0.5, (U - y) / (U + D)); } for (let i = 0; i < n; i++) for (let j = 0; j < n - i; j++) { idx.push(at[i * 20 + j], at[(i + 1) * 20 + j], at[i * 20 + j + 1]); if (j < n - i - 1) idx.push(at[(i + 1) * 20 + j], at[(i + 1) * 20 + j + 1], at[i * 20 + j + 1]); } void base; }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); g.setAttribute('color', new THREE.Float32BufferAttribute(new Float32Array(pos.length).fill(1), 3)); g.setIndex(idx); g.computeVertexNormals();
    this.flat = pos.slice(); this.sail = new THREE.Mesh(g, ctx.sail(tex)); this.sail.castShadow = this.sail.receiveShadow = true; this.sail.name = 'sail'; this.root.add(this.sail);
    const B = new Parts(ctx, 'kite-spars'); B.cyl('wood', pal('walnut'), 0.008, 0.008, U + D, { y: (U - D) / 2, z: -0.012 }, { seg: 8 }); B.cyl('wood', pal('walnut'), 0.007, 0.007, 2 * W, { z: -0.018, rz: Math.PI / 2 }, { seg: 8 }); B.ball('matte', pal('mustard'), 0.016, { z: -0.014 }, { seg: 10 }); for (const [x, y] of [[0, U], [0, -D], [W, 0], [-W, 0]]) B.ball('matte', pal('mustard'), 0.013, { x, y, z: -0.01 }, { seg: 10 }); this.root.add(B.build());
    // Patch: a red kite shape, 7 by 7, hinged along its far edge. Stitches appear one by one.
    const pn = 8; this.pn = pn; const pg = new THREE.BufferGeometry(), pp = [], pi = [], pu = [];
    this.pw = 0.145; this.ph = 0.165;
    for (let j = 0; j <= pn; j++) for (let i = 0; i <= pn; i++) { pp.push(0, 0, 0); pu.push(i / pn * 2, j / pn * 2); }
    for (let j = 0; j < pn; j++) for (let i = 0; i < pn; i++) { const a = j * (pn + 1) + i; pi.push(a, a + 1, a + pn + 2, a, a + pn + 2, a + pn + 1); }
    pg.setAttribute('position', new THREE.Float32BufferAttribute(pp, 3)); pg.setAttribute('uv', new THREE.Float32BufferAttribute(pu, 2)); pg.setIndex(pi); const rc = pal('red'); pg.setAttribute('color', new THREE.Float32BufferAttribute(pp.map((_, k) => [rc.r, rc.g, rc.b][k % 3]), 3));
    this.patch = new THREE.Mesh(pg, ctx.clothDouble); this.patch.name = 'patch'; this.patch.castShadow = this.patch.receiveShadow = true; this.patch.frustumCulled = false; this.root.add(this.patch);
    this.stitchSpots = []; const per = [[1, 0], [0, 1], [-1, 0], [0, -1]], m = 5;
    const order = []; for (const k of [0, 1]) for (let s = 0; s < m; s++) order.push([k, s]); for (let s = 0; s < m; s++) order.push([2, s], [3, m - 1 - s]);
    for (const [k, s] of order) { const a = per[k], b = per[(k + 1) % 4], f = (s + 0.5) / m; this.stitchSpots.push({ u: mix(a[0], b[0], f) * 0.86, v: mix(a[1], b[1], f) * 0.86, ang: Math.atan2((b[1] - a[1]) * this.ph, (b[0] - a[0]) * this.pw) }); }
    const sg = new THREE.CapsuleGeometry(0.0036, 0.020, 3, 6).rotateZ(Math.PI / 2); sg.setAttribute('color', new THREE.Float32BufferAttribute(new Float32Array(sg.attributes.position.count * 3).fill(1), 3));
    this.stitches = new THREE.InstancedMesh(sg, ctx.instanced('matte'), this.stitchSpots.length); this.stitches.name = 'stitches'; this.stitches.frustumCulled = false; const iv = pal('ivory'); this.stitchSpots.forEach((_, k) => this.stitches.setColorAt(k, iv)); this.root.add(this.stitches);
    // Needle and thread
    const Nn = new Parts(ctx, 'needle'); Nn.add('metal', new THREE.CylinderGeometry(0.0032, 0.0006, 0.085, 6).translate(0, 0.0425, 0), col('#e9eef4'), null, 0); this.needle = Nn.build(); this.needle.name = 'needle'; this.root.add(this.needle);
    this.thread = new THREE.Mesh(new THREE.BufferGeometry(), ctx.plain(pal('ivory'))); this.thread.frustumCulled = false; this.thread.name = 'thread'; this.root.add(this.thread);
    // Tail: cord and bows in world space; string too.
    this.world = new THREE.Group(); this.world.name = 'kite-lines';
    this.tailN = 7; this.cord = new THREE.Mesh(new THREE.BufferGeometry(), ctx.plain(pal('linen'))); this.cord.frustumCulled = false; this.cord.castShadow = true; this.string = new THREE.Mesh(new THREE.BufferGeometry(), ctx.plain(pal('ivory'))); this.string.frustumCulled = false; this.world.add(this.cord, this.string);
    const bow = new THREE.Shape(); bow.moveTo(0, 0); bow.lineTo(0.085, 0.045); bow.lineTo(0.085, -0.045); bow.closePath(); const bow2 = new THREE.Shape(); bow2.moveTo(0, 0); bow2.lineTo(-0.085, -0.045); bow2.lineTo(-0.085, 0.045); bow2.closePath();
    const bg = new THREE.ShapeGeometry([bow, bow2]); bg.setAttribute('color', new THREE.Float32BufferAttribute(new Float32Array(bg.attributes.position.count * 3).fill(1), 3));
    this.bows = new THREE.InstancedMesh(bg, ctx.instanced('cloth', THREE.DoubleSide), this.tailN); this.bows.castShadow = true; this.bows.frustumCulled = false; ['teal', 'mustard', 'ivory', 'slate', 'apricot', 'teal', 'mustard'].forEach((k, i) => this.bows.setColorAt(i, pal(k))); this.world.add(this.bows);
    this.setPatch(0, 0); this.setBelly(0.05);
  }

  /** Cloth belly in metres at its deepest, with a flutter that depends on time only. */
  setBelly(depth, t = 0, flutter = 0) {
    const p = this.sail.geometry.attributes.position, { W, U, D } = this;
    for (let i = 0; i < p.count; i++) { const x = this.flat[i * 3], y = this.flat[i * 3 + 1], e = y > 0 ? Math.abs(x) / W + y / U : Math.abs(x) / W - y / D, sp = (Math.abs(x) / W) * (1 - Math.abs(x) / W) * 4 * 0.6 + 0.4 * (Math.abs(y) > 0 ? 1 - e : 0), k = Math.max(0, 1 - e) ; p.setZ(i, -depth * (k * 0.9 + sp * k * 0.6) + flutter * 0.02 * Math.sin(t * 17 + x * 22 + y * 9) * e * Math.min(1, Math.abs(x) * 6)); }
    p.needsUpdate = true; this.sail.geometry.computeVertexNormals();
    this.belly = depth; this.flut = [t, flutter];
  }
  sailZ(x, y) { const { W, U, D } = this, e = y > 0 ? Math.abs(x) / W + y / U : Math.abs(x) / W - y / D, k = Math.max(0, 1 - e), sp = (Math.abs(x) / W) * (1 - Math.abs(x) / W) * 4 * 0.6 + 0.4 * (1 - e); const [t, fl] = this.flut || [0, 0]; return -this.belly * (k * 0.9 + sp * k * 0.6) + fl * 0.02 * Math.sin(t * 17 + x * 22 + y * 9) * e * Math.min(1, Math.abs(x) * 6); }

  /** lift 0..1 folds the near corner of the patch up; done 0..1 is the share of stitches already in. */
  setPatch(lift, done) {
    const n = this.pn, p = this.patch.geometry.attributes.position, c = [];
    const at = (u, v) => { // u, v in -1..1 on the diamond's axes; the corner at v = -1 is the last to be sewn
      const over = Math.max(0, -v - 0.22) / 0.78, ang = lift * 2.0 * smooth(0, 0.9, over) * over;
      let x = u * this.pw, y = v * this.ph, z = 0.006 + 0.05 * (this.belly || 0);
      if (over > 0 && lift > 0) { const L = over * 0.78 * this.ph, r = L / Math.max(1e-4, ang); y = -0.22 * this.ph - r * Math.sin(ang); z += r * (1 - Math.cos(ang)); }
      return new THREE.Vector3(this.tear[0] + x, this.tear[1] + y, z + this.sailZ(this.tear[0] + u * this.pw, this.tear[1] + v * this.ph));
    };
    this.patchAt = at;
    for (let j = 0; j <= n; j++) for (let i = 0; i <= n; i++) { const a = (i / n) * 2 - 1, b = (j / n) * 2 - 1, u = (a - b) / 2, v = (a + b) / 2, q = at(u, v); p.setXYZ(j * (n + 1) + i, q.x, q.y, q.z); c.push(q); }
    p.needsUpdate = true; this.patch.geometry.computeVertexNormals();
    const M = new THREE.Matrix4(), Q = new THREE.Quaternion(), S = new THREE.Vector3(), total = this.stitchSpots.length, shown = done * total;
    this.stitchSpots.forEach((o, k) => { const q = at(o.u, o.v), f = clamp(shown - k); Q.setFromAxisAngle(new THREE.Vector3(0, 0, 1), o.ang); S.setScalar(Math.max(0.0001, f)); M.compose(q.add(new THREE.Vector3(0, 0, 0.0065)), Q, S); this.stitches.setMatrixAt(k, M); });
    this.stitches.instanceMatrix.needsUpdate = true;
  }
  /** Needle pose in the kite frame and a thread from a stitch to its eye. visible false hides both. */
  setNeedle(visible, tip, dir, from) {
    this.needle.visible = this.thread.visible = visible; if (!visible) return;
    this.needle.position.copy(tip); this.needle.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.clone().normalize());
    const eye = tip.clone().add(dir.clone().normalize().multiplyScalar(0.085)), L = eye.distanceTo(from), mid = eye.clone().lerp(from, 0.5).add(new THREE.Vector3(0, -0.10 * Math.max(0, 0.26 - L), 0.02 + 0.05 * L));
    this.tube(this.thread, [from, mid, eye], 0.0022, 14, 5);
  }
  tube(mesh, pts, r, seg, rad) { const g = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), seg, r, rad, false); mesh.geometry.dispose(); mesh.geometry = g; }

  /** Tail as a list of world points from the kite's foot outward, with bows at even steps. */
  setTail(points, face = new THREE.Vector3(0, 0, 1)) {
    this.cord.visible = this.bows.visible = !!points; if (!points) return;
    const c = new THREE.CatmullRomCurve3(points); this.tube(this.cord, points, 0.004, 44, 5);
    const M = new THREE.Matrix4(), X = new THREE.Vector3(), Y = new THREE.Vector3(), Z = new THREE.Vector3();
    for (let i = 0; i < this.tailN; i++) { const f = (i + 1) / (this.tailN + 0.35), p = c.getPoint(f); Y.copy(c.getTangent(f)).negate(); Z.copy(face).addScaledVector(Y, -face.dot(Y)).normalize(); X.crossVectors(Y, Z); Y.multiplyScalar(1); M.makeBasis(X, Y, Z); M.scale(new THREE.Vector3(1, 1, 1).multiplyScalar(1 - 0.045 * i)); M.setPosition(p); this.bows.setMatrixAt(i, M); }
    this.bows.instanceMatrix.needsUpdate = true;
  }
  setString(from, to, sag = 0.4, r = 0.004) {
    this.string.visible = !!from; if (!from) return;
    const pts = []; for (let i = 0; i <= 10; i++) { const f = i / 10, q = from.clone().lerp(to, f); q.y -= sag * 4 * f * (1 - f); pts.push(q); }
    this.tube(this.string, pts, r, 36, 5);
  }
}
void ease;

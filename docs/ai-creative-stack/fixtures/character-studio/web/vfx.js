// Runtime effects, driven only by vfx-event-manifest.json. Every particle is stateless: its birth time is a constant,
// its birth place is looked up on the character's own animation, and its state is a closed form of (t - birth).
import * as THREE from 'three';
import { actorPoint, actorDir } from './character.js';
import { rng, SEA_Y } from './world.js';

export const THRUSTERS = ['socket_thruster_UL', 'socket_thruster_UR', 'socket_thruster_LL', 'socket_thruster_LR'];

/** Linear keys [seconds, value]. Before the first key: first value. After the last: last value. */
export function curveAt(keys, t) {
  if (t <= keys[0][0]) return keys[0][1];
  for (let i = 1; i < keys.length; i++) if (t <= keys[i][0]) { const [a, va] = keys[i - 1], [b, vb] = keys[i]; return va + (vb - va) * (t - a) / Math.max(1e-9, b - a); }
  return keys[keys.length - 1][1];
}

/** Absolute event times on the story clock for a track of action instances [{ action, start, offset? , end? }]. */
export function eventTimes(manifest, track, durations, upTo) {
  const out = [];
  track.forEach((seg, i) => {
    const end = Math.min(seg.end ?? track[i + 1]?.start ?? Infinity, upTo);
    for (const e of manifest.events) {
      if (e.action !== seg.action) continue;
      const D = durations[seg.action], loop = seg.action === 'hover';
      for (let c = 0; ; c++) {
        const at = seg.start - (seg.offset || 0) + (loop ? c * D : 0) + e.time;
        if (at > end + 1e-9) break;
        if (at <= upTo + 1e-9) out.push({ e, at, seg, cycle: c });
        if (!loop || c > 400) break;
      }
    }
  });
  return out.sort((a, b) => a.at - b.at);
}

const KEEP = new Set(['start', 'set', 'loop', 'stop']);
export function levelOf(times, effect, t) {
  let last = null;
  for (const x of times) if (x.e.effect === effect && KEEP.has(x.e.lifecycle) && x.at <= t + 1e-9) last = x;
  return last ? curveAt(last.e.intensity_curve.keys, t - last.at) : 0;
}

const MAXP = 420;
const QUAD_VS = /* glsl */`
  attribute vec3 iPos; attribute vec4 iCol; attribute vec3 iShape; attribute vec3 iVel; // iShape: size, spin, stretch
  varying vec2 vUv; varying vec4 vCol; varying float vSeed;
  void main(){
    vUv = position.xy; vCol = iCol; vSeed = iShape.y;
    vec4 mv = viewMatrix * vec4(iPos, 1.);
    vec2 q = position.xy;
    if (iShape.z > 0.) {
      vec2 v = (viewMatrix * vec4(iVel, 0.)).xy; float l = length(v);
      vec2 d = l > 1e-4 ? v / l : vec2(0., 1.); vec2 n = vec2(-d.y, d.x);
      q = d * q.y * (1. + iShape.z * l) + n * q.x;
    } else { float c = cos(iShape.y), s = sin(iShape.y); q = mat2(c, s, -s, c) * q; }
    mv.xy += q * iShape.x;
    gl_Position = projectionMatrix * mv;
  }`;
const DUST_FS = /* glsl */`
  varying vec2 vUv; varying vec4 vCol; varying float vSeed;
  float h(vec2 p){ p = fract(p*vec2(123.34,456.21)); p += dot(p,p+45.32); return fract(p.x*p.y); }
  float vn(vec2 p){ vec2 i=floor(p), f=fract(p); f=f*f*(3.-2.*f); return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y); }
  void main(){ float r = length(vUv); if (r > 1.) discard;
    float n = vn(vUv * 2.2 + vSeed * 7.) * .6 + vn(vUv * 5.1 + vSeed * 13.) * .4;
    float a = smoothstep(1., .15, r + (n - .5) * .55);
    float shade = .35 + .65 * clamp(vUv.y * .6 + .5 + (n - .5), 0., 1.);
    gl_FragColor = vec4(vCol.rgb * shade, vCol.a * a * (.55 + .45 * n)); }`;
const SPARK_FS = 'varying vec2 vUv; varying vec4 vCol; varying float vSeed; void main(){ float r = length(vUv); float a = exp(-r*r*3.4) * step(r, 1.); gl_FragColor = vec4(vCol.rgb * vCol.a * a, 1.); }';

class Quads {
  constructor(n, fs, additive) {
    const g = new THREE.InstancedBufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], 3));
    g.setIndex([0, 1, 2, 0, 2, 3]);
    this.a = { iPos: [3], iCol: [4], iShape: [3], iVel: [3] };
    for (const k in this.a) { const at = new THREE.InstancedBufferAttribute(new Float32Array(n * this.a[k][0]), this.a[k][0]); at.setUsage(THREE.DynamicDrawUsage); g.setAttribute(k, at); this.a[k] = at; }
    this.mesh = new THREE.Mesh(g, new THREE.ShaderMaterial({ vertexShader: QUAD_VS, fragmentShader: fs, transparent: true, depthWrite: false, blending: additive ? THREE.AdditiveBlending : THREE.NormalBlending }));
    this.mesh.frustumCulled = false;
    this.n = n; this.k = 0;
  }
  begin() { this.k = 0; }
  add(p, r, g, b, a, size, spin, stretch = 0, v = null) {
    if (this.k >= this.n || a <= 0.002) return;
    const i = this.k++;
    this.a.iPos.setXYZ(i, p.x, p.y, p.z); this.a.iCol.setXYZW(i, r, g, b, a); this.a.iShape.setXYZ(i, size, spin, stretch);
    this.a.iVel.setXYZ(i, v ? v.x : 0, v ? v.y : 0, v ? v.z : 0);
  }
  end() { for (const k in this.a) this.a[k].needsUpdate = true; this.mesh.geometry.instanceCount = this.k; this.mesh.visible = this.k > 0; }
}

function plumeGeometry(r0, r1, len, seg = 20, rows = 10) {
  const pos = [], uv = [], idx = [];
  for (let i = 0; i <= rows; i++) for (let j = 0; j <= seg; j++) {
    const f = i / rows, a = (j / seg) * Math.PI * 2;
    const r = (r0 + (r1 - r0) * f) * (1 - Math.pow(f, 3.2)) + 0.002 + 0.028 * Math.sin(Math.min(1, f * 2.2) * Math.PI) * (r0 / 0.09);
    pos.push(Math.cos(a) * r, -f * len, Math.sin(a) * r); uv.push(j / seg, f);
  }
  for (let i = 0; i < rows; i++) for (let j = 0; j < seg; j++) { const a = i * (seg + 1) + j; idx.push(a, a + 1, a + seg + 1, a + 1, a + seg + 2, a + seg + 1); }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx); g.computeVertexNormals();
  return g;
}

const PLUME_VS = /* glsl */`
  uniform float uLevel, uT, uSeed; varying vec2 vUv; varying vec3 vN, vV;
  void main(){ vUv = uv; vec3 p = position; float f = uv.y;
    float w = (sin(uT * 31. + uSeed * 5. + f * 9.) + sin(uT * 47. + uSeed * 3. - f * 6.)) * .5;
    p.xz *= (.55 + .55 * uLevel) * (1. + .10 * w * f);
    p.y *= (.18 + 1.05 * uLevel) * (1. + .05 * sin(uT * 39. + uSeed));
    p.x += .020 * f * f * sin(uT * 23. + uSeed * 9.); p.z += .020 * f * f * cos(uT * 19. + uSeed * 4.);
    vec4 mv = modelViewMatrix * vec4(p, 1.); vV = -mv.xyz; vN = normalMatrix * normal; gl_Position = projectionMatrix * mv; }`;
const PLUME_FS = /* glsl */`
  uniform float uLevel, uT, uSeed, uCore; varying vec2 vUv; varying vec3 vN, vV;
  void main(){ float f = vUv.y; float ndv = abs(dot(normalize(vN), normalize(vV)));
    float edge = pow(ndv, uCore > .5 ? 1.3 : 2.0);
    float rings = .80 + .20 * cos(f * 26. - uT * 40. + uSeed);
    float a = edge * pow(1. - f, uCore > .5 ? 1.1 : 1.5) * rings * smoothstep(0., .04, f + .02);
    vec3 hot = vec3(1.0, .78, .42), mid = vec3(1.0, .42, .09), cool = vec3(.70, .10, .04);
    vec3 c = uCore > .5 ? mix(hot, mid, smoothstep(0., .75, f)) * 1.35 : mix(mid, cool, smoothstep(.05, .9, f)) * .85;
    gl_FragColor = vec4(c * a * smoothstep(0., .12, uLevel) * (.35 + .9 * uLevel), 1.); }`;

export class Vfx {
  constructor(scene, ch, manifest) {
    this.ch = ch; this.manifest = manifest;
    this.durations = Object.fromEntries(Object.keys(ch.clips).map((k) => [k, ch.duration(k)]));
    this.fx = Object.fromEntries(manifest.effects.map((e) => [e.id, e]));
    this.plumes = [];
    const G = [plumeGeometry(0.094, 0.06, 0.95), plumeGeometry(0.058, 0.02, 0.62)];
    THRUSTERS.forEach((name, i) => {
      const s = ch.sockets[name];
      const set = G.map((g, core) => {
        const m = new THREE.Mesh(g, new THREE.ShaderMaterial({ vertexShader: PLUME_VS, fragmentShader: PLUME_FS, transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending,
          uniforms: { uLevel: { value: 0 }, uT: { value: 0 }, uSeed: { value: i * 1.7 + 0.3 }, uCore: { value: core } } }));
        m.frustumCulled = false; m.renderOrder = 5 + core;
        s.add(m);
        return m;
      });
      this.plumes.push({ name, socket: s, set });
    });
    this.sparks = new Quads(MAXP, SPARK_FS, true); this.sparks.mesh.renderOrder = 7; scene.add(this.sparks.mesh);
    this.dust = new Quads(MAXP, DUST_FS, false); this.dust.mesh.renderOrder = 6; scene.add(this.dust.mesh);
    // Constant random tables, so particle i always has the same character.
    const R = rng(this.fx.embers.seed), tab = (n) => Array.from({ length: n }, () => [R(), R(), R(), R()]);
    this.tab = { embers: tab(257), wash: tab(241), dust: tab(199), sparks: tab(181) };
    // Beam: one long soft cone on the lens socket.
    const bg = new THREE.CylinderGeometry(0.10, 4.6, 46, 40, 1, true).translate(0, -23, 0).rotateX(-Math.PI / 2);
    this.beam = new THREE.Mesh(bg, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, uniforms: { uI: { value: 0 }, uT: { value: 0 } },
      vertexShader: 'varying vec3 vN, vV, vP; void main(){ vP = position; vec4 mv = modelViewMatrix * vec4(position,1.); vV = -mv.xyz; vN = normalMatrix * normal; gl_Position = projectionMatrix * mv; }',
      fragmentShader: /* glsl */`varying vec3 vN, vV, vP; uniform float uI, uT;
        void main(){ float z = vP.z; float nd = abs(dot(normalize(vN), normalize(vV)));
          float a = pow(nd, 2.6) / (1. + z * .16) * smoothstep(46., 22., z) * smoothstep(.0, .6, z + .3);
          a *= .86 + .14 * sin(z * 1.7 - uT * 1.4 + vP.x * 2.);
          a *= smoothstep(.3, 2.2, length(vV));
          gl_FragColor = vec4(vec3(1., .70, .36) * a * uI, 1.); }` }));
    this.beam.frustumCulled = false; this.beam.renderOrder = 4;
    ch.sockets.socket_lens.add(this.beam);
    // Prisms: emission falls off at grazing angles, so the rings of the drum lens and bullseye stay readable when lit.
    for (const k of ['lens', 'lens_prism']) {
      ch.materials[k].onBeforeCompile = (sh) => { sh.fragmentShader = sh.fragmentShader.replace('#include <lights_physical_fragment>', `totalEmissiveRadiance *= mix(.10, 1.12, pow(abs(dot(normal, normalize(vViewPosition))), 3.2));
        #include <lights_physical_fragment>`); };
      ch.materials[k].needsUpdate = true;
    }
    this.stats = { particles: 0 };
  }

  /** actorAt(t) gives { x, z, h, p, r }; track lists action instances on the story clock. */
  update(t, track, actorAt, { beam = 0, lensGain = 1 } = {}) {
    const times = eventTimes(this.manifest, track, this.durations, t);
    const L = { plume: levelOf(times, 'plume', t), ember_seam: levelOf(times, 'ember_seam', t), lens: levelOf(times, 'lens', t) };
    if (!times.some((x) => x.e.effect === 'lens')) L.lens = 0.55;
    let blink = 1;
    for (const x of times) if (x.e.effect === 'lens_blink' && t - x.at < 0.4) blink = curveAt(x.e.intensity_curve.keys, t - x.at);
    const flick = 1 + 0.05 * Math.sin(t * 17.3) + 0.04 * Math.sin(t * 29.1 + 1);
    const M = this.ch.materials;
    M.lens.emissiveIntensity = this.lensGain(L.lens * blink * lensGain, 1.15);
    M.lens_prism.emissiveIntensity = this.lensGain(L.lens * blink * lensGain, 0.34);
    M.ember.emissiveIntensity = 0.15 + 5.5 * L.ember_seam * flick;
    for (const [i, p] of this.plumes.entries()) for (const m of p.set) {
      m.visible = L.plume > 0.004;
      m.material.uniforms.uLevel.value = L.plume * (1 + 0.06 * Math.sin(t * 13 + i * 2.1));
      m.material.uniforms.uT.value = t;
    }
    this.beam.visible = beam > 0.003;
    this.beam.material.uniforms.uI.value = beam * 1.0 * (0.6 + 0.4 * blink);
    this.beam.material.uniforms.uT.value = t;

    this.sparks.begin(); this.dust.begin();
    const segAt = (q) => { let s = track[0]; for (const x of track) if (x.start <= q + 1e-9) s = x; return s; };
    const sock = (name, q, out) => {
      const s = segAt(q), loc = this.ch.socketLocal(name, s.action, q - s.start + (s.offset || 0), out);
      const a = actorAt(q);
      actorDir(a, loc.d, loc.d); actorPoint(a, loc.p, loc.p);
      return loc;
    };
    const tmp = { p: new THREE.Vector3(), d: new THREE.Vector3() }, v = new THREE.Vector3(), c = new THREE.Vector3();
    const t0 = track[0].start;
    const padR = 3.75;
    const ground = (x, z) => (Math.hypot(x, z) < padR ? 0 : SEA_Y);

    // Embers shed by each plume.
    const er = this.fx.embers.rate_per_second_per_socket, eL = 0.9;
    THRUSTERS.forEach((name, si) => {
      for (let i = Math.ceil((t - eL) * er); i <= Math.floor(t * er); i++) {
        const b = i / er + 0.0021 * si;
        if (b < t0 || b > t) continue;
        const lv = levelOf(times.filter((x) => x.at <= b), 'plume', b);
        if (lv < 0.12) continue;
        const k = this.tab.embers[(((i * 4 + si) % 257) + 257) % 257], age = t - b, life = eL * (0.45 + 0.55 * k[3]);
        if (age > life) continue;
        sock(name, b, tmp);
        const sp = 1.6 + 2.6 * lv;
        v.set(k[0] - 0.5, 0, k[1] - 0.5).multiplyScalar(1.0).addScaledVector(tmp.d, sp * (0.7 + 0.5 * k[2]));
        const dr = (1 - Math.exp(-3.2 * age)) / 3.2;
        c.copy(tmp.p).addScaledVector(v, dr); c.y += 0.35 * age * age;
        const gy = ground(c.x, c.z) + 0.02;
        if (c.y < gy) { const over = gy - c.y; c.y = gy + over * 0.12; c.x += (c.x - tmp.p.x) * over * 0.6; c.z += (c.z - tmp.p.z) * over * 0.6; }
        const f = age / life, g = (1 - f) * lv;
        this.sparks.add(c, 3.2, 1.35 - 0.7 * f, 0.36 - 0.28 * f, g, 0.010 + 0.012 * k[2], 0, 0.22, v.multiplyScalar(Math.exp(-3.2 * age)));
      }
    });

    // One-shot bursts.
    for (const x of times) {
      const age = t - x.at;
      if (x.e.effect === 'sparks' && age < 1.0) {
        const n = this.fx.sparks.count_per_burst, amp = x.e.intensity_curve.keys[0][1];
        x.e.sockets.forEach((name, si) => {
          for (let i = 0; i < n; i++) {
            const k = this.tab.sparks[(i * 4 + si * 37) % 181], life = 0.35 + 0.6 * k[3];
            if (age > life) continue;
            sock(name, x.at, tmp);
            const a = k[0] * Math.PI * 2, up = name.includes('thruster') ? -1.0 - 1.5 * k[1] : 0.5 + 1.7 * k[1];
            v.set(Math.cos(a) * (1.2 + 2.4 * k[2]), up, Math.sin(a) * (1.2 + 2.4 * k[2])).multiplyScalar(amp);
            c.copy(tmp.p).addScaledVector(v, age); c.y -= 2.2 * age * age;
            const gy = ground(c.x, c.z) + 0.015;
            if (c.y < gy) c.y = gy + (gy - c.y) * 0.18;
            const g = 1 - age / life;
            this.sparks.add(c, 3.0, 1.25, 0.35, g * amp, 0.011, 0, 0.16, v);
          }
        });
      }
      if (x.e.effect === 'dust_ring' && age < 2.1) {
        const n = this.fx.dust_ring.count_per_burst, warm = L.plume;
        x.e.sockets.forEach((name, si) => {
          for (let i = 0; i < n; i++) {
            const k = this.tab.dust[(i * 3 + si * 61) % 199], life = 0.8 + 1.2 * k[3];
            if (age > life) continue;
            sock(name, x.at, tmp);
            const a = (i / n) * Math.PI * 2 + k[0] * 0.5, sp = 3.4 + 3.2 * k[1];
            const r = 0.16 + sp * (1 - Math.exp(-2.2 * age)) / 2.2;
            c.set(tmp.p.x + Math.cos(a) * r, 0, tmp.p.z + Math.sin(a) * r);
            const gy = ground(c.x, c.z);
            const f = age / life;
            c.y = Math.max(gy, gy === 0 ? 0 : -0.35 * age * age) + 0.06 + (0.16 + 0.42 * k[2]) * Math.sqrt(age) * (0.5 + f);
            const al = 0.44 * Math.min(1, age * 14) * Math.pow(1 - f, 1.25);
            const hot = warm * Math.exp(-r * 0.55) * 1.4;
            this.dust.add(c, 0.215 + hot * 0.55, 0.19 + hot * 0.27, 0.20 + hot * 0.09, al, 0.11 + 0.40 * Math.sqrt(f) * (0.5 + 0.7 * k[2]), k[0] * 6 + age * (k[1] - 0.5) * 1.2);
          }
        });
      }
    }

    // Ground wash: a steady skirt of spray while thrusters work near the disc.
    const wr = this.fx.ground_wash.rate_per_second, wL = 0.85;
    for (let i = Math.ceil((t - wL) * wr); i <= Math.floor(t * wr); i++) {
      const b = i / wr;
      if (b < t0) continue;
      const past = times.filter((x) => x.at <= b), lv = levelOf(past, 'ground_wash', b);
      if (lv < 0.03) continue;
      const k = this.tab.wash[((i % 241) + 241) % 241], age = t - b, life = wL * (0.5 + 0.5 * k[3]);
      if (age > life) continue;
      const name = THRUSTERS[((i % 4) + 4) % 4];
      sock(name, b, tmp);
      const a = k[0] * Math.PI * 2, r = 0.10 + (1.6 + 1.8 * k[1]) * (1 - Math.exp(-2.4 * age)) / 2.4 * 1.5;
      c.set(tmp.p.x + Math.cos(a) * r, 0, tmp.p.z + Math.sin(a) * r);
      if (Math.hypot(c.x, c.z) > padR) continue;
      const f = age / life;
      c.y = 0.05 + 0.22 * k[2] * age;
      const hot = L.plume * Math.exp(-r * 0.7);
      this.dust.add(c, 0.16 + hot * 0.6, 0.155 + hot * 0.30, 0.16 + hot * 0.10, 0.17 * lv * Math.min(1, age * 10) * (1 - f), 0.10 + 0.30 * f, k[1] * 6 + age);
    }
    this.sparks.end(); this.dust.end();
    this.stats.particles = this.sparks.k + this.dust.k;

    // World-space thrusters and lens for lights, the ground wash decal and water glints.
    const thr = this.plumes.map((p) => ({ p: p.socket.getWorldPosition(new THREE.Vector3()), level: L.plume }));
    return { L, thr, times, flick, lens: L.lens * blink * lensGain };
  }

  lensGain(l, k) { return k * (0.08 + 1.15 * l * l); }
}

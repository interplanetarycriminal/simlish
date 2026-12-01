// Shared building blocks: frames, seeded noise textures, the one lit surface, and a parts builder that merges by material.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { stream } from '../../../kit/treeforge/lib/grow.mjs';

export { THREE, stream };
/** Manifest frame (east, north, up) to the runtime frame (x, y up, z = -north). */
export const enu = (x, y, z = 0) => new THREE.Vector3(x, z, -y);
export const toEnu = (v) => [v.x, -v.z, v.y];
export const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
export const mix = (a, b, f) => a + (b - a) * f;
export const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
export const ease = (f) => { const t = clamp(f); return t * t * t * (t * (t * 6 - 15) + 10); };
/** Damped spring settling from 0 to 1. f in hertz, zeta the damping ratio. Closed form, so it seeks. */
export function spring(t, f = 2.2, zeta = 0.5) {
  if (t <= 0) return 0;
  const w = 2 * Math.PI * f;
  if (zeta >= 1) return 1 - Math.exp(-w * t) * (1 + w * t);
  const d = w * Math.sqrt(1 - zeta * zeta);
  return 1 - Math.exp(-zeta * w * t) * (Math.cos(d * t) + (zeta * w / d) * Math.sin(d * t));
}
export const col = (c) => new THREE.Color(c);

// ------------------------------------------------------------------ textures
function noiseField(seed, px, py) {
  const r = stream(seed, `n${px}x${py}`), g = new Float32Array(px * py);
  for (let i = 0; i < g.length; i++) g[i] = r();
  return (u, v) => {
    const x = u * px, y = v * py, xi = Math.floor(x), yi = Math.floor(y), fx = x - xi, fy = y - yi, sx = fx * fx * (3 - 2 * fx), sy = fy * fy * (3 - 2 * fy);
    const at = (a, b) => g[(((yi + b) % py) + py) % py * px + (((xi + a) % px) + px) % px];
    return mix(mix(at(0, 0), at(1, 0), sx), mix(at(0, 1), at(1, 1), sx), sy);
  };
}
function paint(size, f) {
  const d = new Uint8Array(size * size * 4);
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) { const c = f(x / size, y / size), i = (y * size + x) * 4; for (let q = 0; q < 3; q++) d[i + q] = clamp(Array.isArray(c) ? c[q] : c) * 255; d[i + 3] = 255; }
  const t = new THREE.DataTexture(d, size, size, THREE.RGBAFormat);
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.magFilter = THREE.LinearFilter; t.minFilter = THREE.LinearMipmapLinearFilter; t.generateMipmaps = true; t.anisotropy = 4; t.colorSpace = THREE.SRGBColorSpace; t.needsUpdate = true;
  return t;
}
export function makeTextures(seed) {
  const s = `tex${seed}`;
  const a = noiseField(s + 'a', 4, 4), b = noiseField(s + 'b', 9, 9), c = noiseField(s + 'c', 22, 22), d = noiseField(s + 'd', 64, 64), g1 = noiseField(s + 'g', 3, 26), g2 = noiseField(s + 'h', 5, 90);
  return {
    // Grain runs along U. Value is a multiplier near one, so vertex colors stay in charge of the hue.
    wood: paint(256, (u, v) => { const w = v + 0.012 * (a(u, v) - 0.5), k = 0.80 + 0.16 * g1(u, w) + 0.12 * (g2(u, w) - 0.5) - 0.10 * smooth(0.78, 0.95, g2(u, w * 1)); return [k * 1.0, k * 0.985, k * 0.96]; }),
    plaster: paint(256, (u, v) => { const k = 0.91 + 0.07 * (a(u, v) - 0.5) + 0.07 * (b(u, v) - 0.5) + 0.04 * (c(u, v) - 0.5) + 0.035 * (d(u, v) - 0.5); return [k, k * 0.995, k * 0.985]; }),
    cloth: paint(128, (u, v) => { const th = Math.sin(u * 128 * Math.PI) * Math.sin(v * 128 * Math.PI); return 0.92 + 0.05 * th + 0.05 * (c(u, v) - 0.5); }),
    stone: paint(128, (u, v) => 0.80 + 0.20 * b(u, v) + 0.10 * (c(u, v) - 0.5) + 0.08 * (d(u, v) - 0.5)),
    ground: paint(256, (u, v) => 0.86 + 0.10 * (b(u, v) - 0.5) + 0.12 * (c(u, v) - 0.5) + 0.12 * (d(u, v) - 0.5)),
    soft: noiseField(s + 'soft', 8, 8),
  };
}

// ------------------------------------------------------------------ surfaces
/** Uniforms every lit surface shares. Set them from time and state only. */
export const shared = {
  uDoor: { value: 0 }, uBounce: { value: new THREE.Color(0.32, 0.25, 0.17) }, uLampPos: { value: new THREE.Vector3() }, uLampColor: { value: new THREE.Color('#ffc98a') }, uLampOn: { value: 0 },
  uSunDir: { value: new THREE.Vector3(0.6, 0.5, 0.5) }, uSunCol: { value: new THREE.Color(1, 1, 1) },
};
/** A standard material with baked openness, warm bounce and the lamp. inside: 0 never, 1 always, 2 decided per fragment by position. */
export function surface({ map = null, roughness = 0.85, metalness = 0, inside = 0, bake = false, side = THREE.FrontSide, flat = false, wrap = 0, glow = 0, ...rest } = {}) {
  const m = new THREE.MeshStandardMaterial({ map, roughness, metalness, vertexColors: true, side, flatShading: flat, ...rest });
  m.userData = { inside, bake, wrap };
  m.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, shared);
    sh.vertexShader = sh.vertexShader.replace('#include <common>', `#include <common>
varying vec3 vWP;
${bake ? 'attribute vec2 aBake; varying vec2 vBake;' : ''}`).replace('#include <project_vertex>', `#include <project_vertex>
${bake ? 'vBake = aBake;' : ''}
{ vec4 wp = vec4(transformed, 1.);
#ifdef USE_INSTANCING
  wp = instanceMatrix * wp;
#endif
  vWP = (modelMatrix * wp).xyz; }`);
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>
varying vec3 vWP;
uniform float uDoor, uLampOn; uniform vec3 uBounce, uLampPos, uLampColor, uSunDir, uSunCol;
${bake ? 'varying vec2 vBake;' : ''}`).replace('#include <aomap_fragment>', `#include <aomap_fragment>
{ float open = ${bake ? 'mix(vBake.x, vBake.y, uDoor)' : '1.'};
  float within = ${inside === 1 ? '1.' : inside === 2 ? 'step(-2.72, vWP.x) * step(vWP.x, 2.72) * step(-2.12, vWP.z) * step(vWP.z, 2.12) * step(-.05, vWP.y) * step(vWP.y, 4.6)' : '0.'};
  ${inside && !bake ? 'open = mix(1., .42, within);' : ''}
  reflectedLight.indirectDiffuse *= open;
  ${inside ? `reflectedLight.indirectDiffuse += within * diffuseColor.rgb * uBounce * (1. - open);
  vec3 lv = uLampPos - vWP; float ld = length(lv); vec3 nw = inverseTransformDirection(normal, viewMatrix);
  float lw = clamp(dot(nw, lv / ld) * .72 + .28, 0., 1.) * smoothstep(5.2, .6, ld) / (1. + .55 * ld * ld);
  reflectedLight.directDiffuse += within * diffuseColor.rgb * uLampColor * uLampOn * lw;` : ''}
  ${wrap ? `{ vec3 nw2 = inverseTransformDirection(normal, viewMatrix); float back = clamp(dot(-nw2, uSunDir) * .5 + .5, 0., 1.); reflectedLight.directDiffuse += diffuseColor.rgb * uSunCol * back * ${wrap.toFixed(3)}; }` : ''}
  ${glow ? `totalEmissiveRadiance += diffuseColor.rgb * ${glow.toFixed(3)};` : ''}
}`);
  };
  m.customProgramCacheKey = () => `lull-${inside}-${bake}-${wrap}-${glow}`;
  return m;
}

// ------------------------------------------------------------------ parts
const M4 = () => new THREE.Matrix4();
export function xf({ x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0, sx = 1, sy = 1, sz = 1, s = 1 } = {}) {
  return M4().compose(new THREE.Vector3(x, y, z), new THREE.Quaternion().setFromEuler(new THREE.Euler(rx, ry, rz, 'YXZ')), new THREE.Vector3(sx * s, sy * s, sz * s));
}
export function tint(g, color, jitter = 0, rnd = null) {
  const c = color.isColor ? color : col(color), n = g.attributes.position.count, a = new Float32Array(n * 3), k = jitter && rnd ? 1 + (rnd() - 0.5) * 2 * jitter : 1;
  for (let i = 0; i < n; i++) { a[i * 3] = c.r * k; a[i * 3 + 1] = c.g * k; a[i * 3 + 2] = c.b * k; }
  g.setAttribute('color', new THREE.BufferAttribute(a, 3));
  return g;
}
/** Planar UVs in metres with U along the longest side, so wood grain follows the board. */
export function grainUV(g, dims, scale = 0.6, shift = 0) {
  const p = g.attributes.position, n = g.attributes.normal, uv = new Float32Array(p.count * 2), long = dims[0] >= dims[1] && dims[0] >= dims[2] ? 0 : dims[1] >= dims[2] ? 1 : 2;
  for (let i = 0; i < p.count; i++) {
    const P = [p.getX(i), p.getY(i), p.getZ(i)], N = [Math.abs(n.getX(i)), Math.abs(n.getY(i)), Math.abs(n.getZ(i))], ax = N[0] > N[1] && N[0] > N[2] ? 0 : N[1] > N[2] ? 1 : 2, o = [0, 1, 2].filter((k) => k !== ax), u = o.includes(long) ? long : o[0], v = o.find((k) => k !== u);
    uv[i * 2] = P[u] * scale + shift; uv[i * 2 + 1] = P[v] * scale * 1.0 + shift * 1.7;
  }
  g.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  return g;
}
export class Parts {
  constructor(ctx, name) { this.ctx = ctx; this.name = name; this.lists = new Map(); this.rnd = stream(ctx.seed, name); }
  add(kind, g, color, t = null, jitter = 0.04) {
    if (g.index) g = g.toNonIndexed();
    for (const k of Object.keys(g.attributes)) if (!['position', 'normal', 'uv'].includes(k)) g.deleteAttribute(k);
    if (!g.attributes.uv) g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(g.attributes.position.count * 2), 2));
    tint(g, color, jitter, this.rnd);
    if (t) g.applyMatrix4(t.isMatrix4 ? t : xf(t));
    if (!this.lists.has(kind)) this.lists.set(kind, []);
    this.lists.get(kind).push(g);
    return this;
  }
  box(kind, color, w, h, d, t = {}, { r = 0.012, seg = 1, jitter = 0.05 } = {}) {
    const rr = Math.min(r, w * 0.45, h * 0.45, d * 0.45);
    const g = rr > 0.0005 ? new RoundedBoxGeometry(w, h, d, seg, rr) : new THREE.BoxGeometry(w, h, d);
    return this.add(kind, grainUV(g.index ? g.toNonIndexed() : g, [w, h, d], 0.6, this.rnd()), color, t, jitter);
  }
  cyl(kind, color, rt, rb, h, t = {}, { seg = 18, open = false, jitter = 0.05 } = {}) { const g = new THREE.CylinderGeometry(rt, rb, h, seg, 1, open).toNonIndexed(); grainUV(g, [rt, h, rb], 0.6, this.rnd()); return this.add(kind, g, color, t, jitter); }
  lathe(kind, color, profile, t = {}, { seg = 24, jitter = 0.03 } = {}) { return this.add(kind, new THREE.LatheGeometry(profile.map(([a, b]) => new THREE.Vector2(a, b)), seg), color, t, jitter); }
  ball(kind, color, r, t = {}, { seg = 16, jitter = 0.03 } = {}) { return this.add(kind, new THREE.SphereGeometry(r, seg, Math.max(8, seg * 0.7 | 0)), color, t, jitter); }
  torus(kind, color, R, r, t = {}, { seg = 24, tube = 8, arc = Math.PI * 2, jitter = 0.03 } = {}) { return this.add(kind, new THREE.TorusGeometry(R, r, tube, seg, arc), color, t, jitter); }
  tube(kind, color, pts, r, { seg = 20, rad = 6, jitter = 0.03, closed = false } = {}) { const c = new THREE.CatmullRomCurve3(pts.map((p) => (p.isVector3 ? p : new THREE.Vector3(...p))), closed); return this.add(kind, new THREE.TubeGeometry(c, seg, r, rad, closed), color, null, jitter); }
  /** A closed polygon in x, y extruded along z, with a small bevel. */
  slab(kind, color, pts, depth, t = {}, { bevel = 0.006, jitter = 0.03, holes = [] } = {}) {
    const s = new THREE.Shape(pts.map(([a, b]) => new THREE.Vector2(a, b)));
    for (const h of holes) s.holes.push(new THREE.Path(h.map(([a, b]) => new THREE.Vector2(a, b))));
    const g = new THREE.ExtrudeGeometry(s, { depth, bevelEnabled: bevel > 0, bevelSize: bevel, bevelThickness: bevel, bevelSegments: 1, curveSegments: 10 });
    g.translate(0, 0, -depth / 2);
    return this.add(kind, g, color, t, jitter);
  }
  build() {
    const group = new THREE.Group(); group.name = this.name;
    for (const [kind, list] of this.lists) {
      const g = mergeGeometries(list, false);
      const mesh = new THREE.Mesh(g, this.ctx.material(kind));
      mesh.name = `${this.name}:${kind}`; mesh.castShadow = !/glass|glow/.test(kind); mesh.receiveShadow = true;
      group.add(mesh);
    }
    return group;
  }
}

/** Cloth that swings: a strip or panel whose vertices move by a closed-form wave. Attributes: aHang (0 pinned, 1 free). */
export function triangleCount(root) {
  let n = 0;
  root.traverse((o) => { if (o.isMesh && o.geometry) { const g = o.geometry; n += ((g.index ? g.index.count : g.attributes.position.count) / 3) * (o.isInstancedMesh ? o.count : 1); } });
  return n;
}

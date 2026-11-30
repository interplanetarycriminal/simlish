// The bay at dusk: sky, sea, landing rock, the dark Ninth Light and three beacons. Everything is a function of t.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

export const SUN = new THREE.Vector3(-0.82, 0.055, -0.57).normalize();
export const WORLD = { pad: { x: 0, z: 0, r: 3.6 }, radius: 30, beacons: [{ x: 15, z: -13 }, { x: 22, z: 4 }, { x: 13, z: 19 }], tower: { x: -9.5, z: -13.5 } };
export const SEA_Y = -1.35;

export function rng(seed) { // mulberry32
  let a = seed >>> 0;
  return () => { a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}

export const SKY_GLSL = /* glsl */`
  uniform vec3 uSun;
  float h21(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
  float vn(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.-2.*f);
    return mix(mix(h21(i), h21(i+vec2(1,0)), f.x), mix(h21(i+vec2(0,1)), h21(i+vec2(1,1)), f.x), f.y); }
  float fbm(vec2 p){ float a=.5, s=0.; for(int i=0;i<4;i++){ s += a*vn(p); p = p*2.03+vec2(17.1,9.2); a*=.5; } return s; }
  vec3 skyBase(vec3 d){
    float h = max(d.y, 0.);
    float s = dot(normalize(vec2(d.x, d.z) + 1e-5), normalize(uSun.xz)) * .5 + .5;
    vec3 hor = mix(vec3(.050,.090,.150), vec3(.66,.235,.085), pow(s, 4.5));
    vec3 mid = mix(vec3(.026,.052,.110), vec3(.120,.078,.130), pow(s, 2.2));
    vec3 top = vec3(.0055,.0125,.036);
    vec3 c = mix(hor, mid, 1. - exp(-h * 13.));
    c = mix(c, top, smoothstep(.0, 1., 1. - exp(-h * 2.9)));
    c += vec3(1., .36, .12) * pow(max(dot(d, uSun), 0.), 22.) * .36;
    return c;
  }
  vec3 skyFull(vec3 d, float t){
    vec3 c = skyBase(d);
    float s = dot(normalize(vec2(d.x, d.z) + 1e-5), normalize(uSun.xz)) * .5 + .5;
    if (d.y > 0.004) {
      vec2 p = d.xz / (d.y + .10);
      float f = fbm(p * vec2(.55, .55) + vec2(t * .006, 3.));
      float g = fbm(p * vec2(.22, .9) + vec2(5. + t * .004, 1.));
      float cl = smoothstep(.46, .80, f * .55 + g * .5) * smoothstep(.01, .10, d.y) * (1. - smoothstep(.22, .62, d.y));
      vec3 lit = mix(vec3(.040,.060,.105), vec3(.62,.21,.115), pow(s, 3.0));
      c = mix(c, lit, cl * .62);
      vec2 q = vec2(atan(d.x, d.z) * 95., d.y * 150.);
      vec2 id = floor(q);
      float st = step(.984, h21(id)) * smoothstep(.16, .0, length(fract(q) - .5 - (vec2(h21(id+3.1), h21(id+7.7)) - .5) * .6));
      c += vec3(.75,.85,1.) * st * smoothstep(.10, .45, d.y) * (1. - cl) * (.6 + .4 * sin(t * 2. + h21(id) * 60.)) * (.35 + 1.1 * h21(id + 5.5));
    }
    return c;
  }
`;

function skyMesh() {
  const m = new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, fog: false,
    uniforms: { uSun: { value: SUN }, uT: { value: 0 } },
    vertexShader: 'varying vec3 vD; void main(){ vD = position; vec4 p = projectionMatrix * mat4(mat3(modelViewMatrix)) * vec4(position, 1.); gl_Position = p.xyww; }',
    fragmentShader: `varying vec3 vD; uniform float uT; ${SKY_GLSL} void main(){ gl_FragColor = vec4(skyFull(normalize(vD), uT), 1.); }`,
  });
  const o = new THREE.Mesh(new THREE.SphereGeometry(10, 32, 24), m);
  o.frustumCulled = false;
  o.renderOrder = -10;
  return o;
}

function seaMesh() {
  const N = 7;
  const m = new THREE.ShaderMaterial({
    uniforms: { uSun: { value: SUN }, uT: { value: 0 }, uL: { value: Array.from({ length: N }, () => new THREE.Vector3()) }, uC: { value: Array.from({ length: N }, () => new THREE.Vector3()) } },
    vertexShader: 'varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position, 1.); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }',
    fragmentShader: /* glsl */`
      varying vec3 vW; uniform float uT; uniform vec3 uL[${N}]; uniform vec3 uC[${N}];
      ${SKY_GLSL}
      void wave(inout vec2 g, vec2 p, vec2 d, float k, float a, float sp){ g += d * (k * a * cos(dot(p, d) * k + uT * sp)); }
      void main(){
        vec3 V = cameraPosition - vW; float dist = length(V); V /= dist;
        vec2 p = vW.xz; vec2 g = vec2(0.);
        p += .35 * vec2(vn(p * .35 + uT * .05), vn(p * .35 + 9.));
        wave(g, p, normalize(vec2(1., .3)), .55, .075, .9);
        wave(g, p, normalize(vec2(-.4, 1.)), .95, .045, 1.25);
        wave(g, p, normalize(vec2(.7, -.8)), 1.8, .022, 1.7);
        wave(g, p, normalize(vec2(-.9, -.5)), 3.4, .011, 2.3);
        wave(g, p, normalize(vec2(.2, 1.)), 6.1, .006, 3.1);
        g += (vec2(vn(p * 3.1 + uT * .6), vn(p * 3.1 - uT * .5 + 31.)) - .5) * .13;
        float fade = 1. / (1. + dist * dist * .0011);
        vec3 n = normalize(vec3(-g.x * mix(.35, 1., fade), 1., -g.y * mix(.35, 1., fade)));
        float fr = .025 + .975 * pow(1. - max(dot(n, V), 0.), 5.);
        vec3 R = reflect(-V, n); R.y = abs(R.y) + .015;
        vec3 refl = skyBase(normalize(R));
        vec3 deep = vec3(.0025, .0130, .0185) + vec3(.0, .010, .012) * max(0., dot(n, normalize(vec3(uSun.x, .5, uSun.z))));
        vec3 c = mix(deep, refl * .92, clamp(fr, 0., 1.));
        for (int i = 0; i < ${N}; i++) {
          vec3 L = uL[i] - vW; float d2 = dot(L, L); L /= sqrt(d2);
          float sp = pow(max(dot(R, L), 0.), 70.);
          c += uC[i] * (sp * 1.9 / (1. + d2 * .004) + .02 / (1. + d2 * .35));
        }
        // Foam line around the landing rock.
        float rr = length(vW.xz * vec2(1., 1.04)) - 4.75 - .35 * sin(atan(vW.z, vW.x) * 5.) - .2 * sin(atan(vW.z, vW.x) * 11. + 1.);
        float foam = smoothstep(.55, .0, abs(rr - .12 * sin(uT * 1.1 + vn(p) * 6.))) * smoothstep(.35, .75, fbm(p * 2.2 + uT * .12));
        c += vec3(.14, .18, .22) * foam * .75;
        float fog = 1. - exp(-dist * .0052);
        vec3 hz = skyBase(normalize(vec3(-V.x, .012, -V.z)));
        c = mix(c, hz, clamp(fog, 0., 1.));
        gl_FragColor = vec4(c, 1.);
      }`,
  });
  const o = new THREE.Mesh(new THREE.CircleGeometry(420, 48).rotateX(-Math.PI / 2), m);
  o.position.y = SEA_Y;
  return o;
}

// Value noise in JS for rock displacement.
function vnoise(x, y, z) {
  const h = (i, j, k) => { const s = Math.sin(i * 127.1 + j * 311.7 + k * 74.7) * 43758.5453; return s - Math.floor(s); };
  const xi = Math.floor(x), yi = Math.floor(y), zi = Math.floor(z), f = (t) => t * t * (3 - 2 * t);
  const u = f(x - xi), v = f(y - yi), w = f(z - zi), L = (a, b, t) => a + (b - a) * t;
  return L(L(L(h(xi, yi, zi), h(xi + 1, yi, zi), u), L(h(xi, yi + 1, zi), h(xi + 1, yi + 1, zi), u), v),
    L(L(h(xi, yi, zi + 1), h(xi + 1, yi, zi + 1), u), L(h(xi, yi + 1, zi + 1), h(xi + 1, yi + 1, zi + 1), u), v), w);
}

/** A craggy rock with a level top: rings of a lathe pushed around by ridged noise. Colors darken toward the waterline. */
function rock(rTop, rBase, yTop, yBase, seed, seg = 40, rows = 9) {
  const pos = [], col = [], idx = [], c = new THREE.Color(), dry = new THREE.Color(0.150, 0.138, 0.130), wetC = new THREE.Color(0.022, 0.026, 0.030), weed = new THREE.Color(0.018, 0.040, 0.026);
  const fb = (x, y, z) => vnoise(x, y, z) * 0.55 + vnoise(x * 2.1 + 3, y * 2.1, z * 2.1) * 0.28 + vnoise(x * 4.3, y * 4.3 + 7, z * 4.3) * 0.17;
  for (let i = 0; i <= rows; i++) {
    const f = i / rows;
    for (let j = 0; j < seg; j++) {
      const a = ((j + (i % 2) * 0.5) / seg) * Math.PI * 2, R0 = rTop + (rBase - rTop) * Math.pow(f, 0.75);
      const q = 2.4 / Math.max(1, rTop * 0.45), cx = Math.cos(a), sz = Math.sin(a), y0 = yTop + (yBase - yTop) * f;
      const n = fb(cx * R0 * q + seed, y0 * 1.1, sz * R0 * q + seed * 2), ridge = Math.abs(n - 0.5) * 2;
      const k = Math.min(1, f * 4);
      const r = R0 * (1 + k * (0.20 * (n - 0.5) - 0.10 * ridge)), y = y0 + k * 0.16 * (n - 0.5);
      pos.push(cx * r, y, sz * r);
      const wet = THREE.MathUtils.smoothstep(y, SEA_Y - 0.05, SEA_Y + 0.75);
      c.copy(wetC).lerp(dry, wet * (0.55 + 0.75 * n)).multiplyScalar(0.90 + 0.2 * vnoise(cx * 9 + seed, y * 9, sz * 9));
      if (wet < 0.6) c.lerp(weed, 0.7 * (1 - wet) * vnoise(cx * 6, y * 3 + seed, sz * 6));
      col.push(c.r, c.g, c.b);
    }
  }
  for (let i = 0; i < rows; i++) for (let j = 0; j < seg; j++) {
    const a = i * seg + j, b = i * seg + (j + 1) % seg, d = a + seg, e = b + seg;
    if (i % 2) idx.push(a, b, e, a, e, d); else idx.push(a, b, d, b, e, d);
  }
  const top = pos.length / 3;
  pos.push(0, yTop, 0);
  col.push(0.14, 0.13, 0.125);
  for (let j = 0; j < seg; j++) idx.push(top, (j + 1) % seg, j);
  let g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  g.setIndex(idx);
  g = g.toNonIndexed();
  g.computeVertexNormals();
  const m = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.78, flatShading: true }));
  m.receiveShadow = true;
  return m;
}

/** Landing disc: stone pavers, a painted ring and the numeral, drawn once on a canvas with a seeded generator. */
function padTexture() {
  const S = 1024, cv = document.createElement('canvas');
  cv.width = cv.height = S;
  const x = cv.getContext('2d'), R = rng(77);
  x.fillStyle = '#4a4742'; x.fillRect(0, 0, S, S);
  x.translate(S / 2, S / 2);
  const rings = [0, 0.16, 0.34, 0.52, 0.70, 0.86, 1.0];
  for (let k = 0; k < rings.length - 1; k++) {
    const n = k === 0 ? 6 : 8 + k * 7, off = R() * 6;
    for (let j = 0; j < n; j++) {
      const a0 = off + (j / n) * Math.PI * 2, a1 = off + ((j + 1) / n) * Math.PI * 2, r0 = rings[k] * S / 2, r1 = rings[k + 1] * S / 2;
      const v = 88 + R() * 34 | 0;
      x.fillStyle = `rgb(${v + 4},${v},${v - 7})`;
      x.beginPath();
      const g = 2.4 / Math.max(40, (r0 + r1) / 2);
      x.arc(0, 0, r1 - 2.2, a0 + g, a1 - g); x.arc(0, 0, r0 + 2.2, a1 - g, a0 + g, true); x.closePath(); x.fill();
    }
  }
  const ring = (r, w, c) => { x.strokeStyle = c; x.lineWidth = w; x.beginPath(); x.arc(0, 0, r * S / 2, 0, 7); x.stroke(); };
  ring(0.77, 46, 'rgba(228,216,190,.92)');
  x.setLineDash([64, 44]); ring(0.77, 26, 'rgba(196,62,40,.95)'); x.setLineDash([]);
  x.fillStyle = 'rgba(228,216,190,.86)';
  x.save(); x.fillRect(-92, -120, 34, 240); // I
  x.translate(46, 0);
  for (const s of [1, -1]) { x.save(); x.rotate(s * 0.44); x.fillRect(-17, -132, 34, 264); x.restore(); } // X
  x.restore();
  for (let i = 0; i < 2600; i++) { // wear
    const a = R() * 7, r = Math.sqrt(R()) * S / 2, q = R();
    x.fillStyle = q < 0.5 ? `rgba(40,38,36,${0.10 * R()})` : `rgba(150,146,136,${0.12 * R()})`;
    x.beginPath(); x.arc(Math.cos(a) * r, Math.sin(a) * r, 1 + R() * 9, 0, 7); x.fill();
  }
  const t = new THREE.CanvasTexture(cv);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  return t;
}

function lathe(pts, mat, seg = 32) {
  const m = new THREE.Mesh(new THREE.LatheGeometry(pts.map(([r, y]) => new THREE.Vector2(r, y)), seg), mat);
  m.castShadow = m.receiveShadow = true;
  return m;
}

function tower(mats) {
  const g = new THREE.Group();
  const H = 13.0, rows = 44, seg = 48, pos = [], col = [], idx = [];
  const ivory = new THREE.Color(0.60, 0.56, 0.48), red = new THREE.Color(0.42, 0.065, 0.035);
  for (let i = 0; i <= rows; i++) for (let j = 0; j <= seg; j++) {
    const f = i / rows, tw = f * 4.2, a = (j / seg) * Math.PI * 2 + tw, r = 2.05 - 0.72 * Math.pow(f, 0.85);
    pos.push(Math.cos(a) * r, f * H, Math.sin(a) * r);
    const band = (j % (seg / 2)) < 9, w = 0.78 + 0.22 * vnoise(Math.cos(a) * 3, f * 14, Math.sin(a) * 3);
    const c = band ? red : ivory;
    col.push(c.r * w, c.g * w, c.b * w);
  }
  for (let i = 0; i < rows; i++) for (let j = 0; j < seg; j++) { const a = i * (seg + 1) + j; idx.push(a, a + seg + 1, a + 1, a + 1, a + seg + 1, a + seg + 2); }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  geo.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  geo.setIndex(idx); geo.computeVertexNormals();
  const body = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.62 }));
  body.castShadow = body.receiveShadow = true;
  g.add(body);
  g.add(lathe([[0, 0], [2.6, 0], [2.6, 0.5], [2.2, 0.8], [0, 0.8]], mats.stone));
  g.add(lathe([[1.3, 12.7], [1.95, 13.05], [1.95, 13.25], [0, 13.25]], mats.iron));
  for (let k = 0; k < 20; k++) {
    const a = (k / 20) * Math.PI * 2, p = new THREE.Mesh(mats.postGeo, mats.iron);
    p.position.set(Math.cos(a) * 1.86, 13.6, Math.sin(a) * 1.86);
    g.add(p);
  }
  const rail = new THREE.Mesh(new THREE.TorusGeometry(1.86, 0.035, 6, 40), mats.iron);
  rail.rotation.x = Math.PI / 2; rail.position.y = 13.95; g.add(rail);
  g.add(lathe([[0, 13.25], [1.12, 13.25], [1.12, 13.75], [0, 13.75]], mats.iron));
  const lampMat = new THREE.MeshStandardMaterial({ color: 0x241a10, roughness: 0.12, metalness: 0.0, emissive: 0xffa83a, emissiveIntensity: 0 });
  const lamp = lathe([[0, 13.75], [0.95, 13.75], [1.0, 14.1], [0.94, 14.45], [1.0, 14.8], [0.95, 15.15], [0, 15.15]], lampMat);
  g.add(lamp);
  for (let k = 0; k < 8; k++) for (const s of [1, -1]) {
    const c = new THREE.CatmullRomCurve3(Array.from({ length: 5 }, (_, i) => { const a = (k / 8) * Math.PI * 2 + s * (i / 4 - 0.5) * 0.7; return new THREE.Vector3(Math.cos(a) * 1.05, 13.75 + 1.4 * i / 4, Math.sin(a) * 1.05); }));
    g.add(new THREE.Mesh(new THREE.TubeGeometry(c, 6, 0.028, 5), mats.iron));
  }
  g.add(lathe([[0, 15.15], [1.3, 15.12], [1.36, 15.24], [1.0, 15.5], [0.55, 16.0], [0.30, 16.4], [0.36, 16.55], [0.22, 16.75], [0.03, 16.85], [0.03, 17.6], [0, 17.6]], mats.verdigris));
  for (const [y, a] of [[3.0, 0.8], [6.4, 2.2], [9.6, 3.6]]) { // windows
    const r = 2.05 - 0.72 * Math.pow(y / H, 0.85);
    const w = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.7, 0.2), mats.iron);
    w.position.set(Math.sin(a) * r, y, Math.cos(a) * r); w.rotation.y = a;
    g.add(w);
  }
  g.traverse((o) => { if (o.isMesh) o.receiveShadow = true; });
  return { group: g, lampMat };
}

function beacon(mats) {
  const g = new THREE.Group();
  g.add(lathe([[0, -0.7], [0.75, -0.45], [0.95, 0.05], [0.9, 0.35], [0.35, 0.55], [0, 0.56]], mats.vermilion, 24));
  g.add(lathe([[0.96, -0.05], [0.99, 0.0], [0.96, 0.10]], mats.ivory, 24));
  for (let k = 0; k < 4; k++) {
    const a = (k / 4) * Math.PI * 2 + 0.4;
    const c = new THREE.LineCurve3(new THREE.Vector3(Math.cos(a) * 0.42, 0.5, Math.sin(a) * 0.42), new THREE.Vector3(Math.cos(a) * 0.17, 2.0, Math.sin(a) * 0.17));
    g.add(new THREE.Mesh(new THREE.TubeGeometry(c, 1, 0.035, 5), mats.iron));
  }
  g.add(lathe([[0, 1.98], [0.24, 1.98], [0.24, 2.06], [0, 2.06]], mats.iron, 16));
  const lampMat = new THREE.MeshStandardMaterial({ color: 0x1a1410, roughness: 0.2, emissive: 0xffb04a, emissiveIntensity: 0 });
  g.add(lathe([[0, 2.06], [0.17, 2.06], [0.19, 2.2], [0.17, 2.36], [0, 2.36]], lampMat, 16));
  g.add(lathe([[0, 2.36], [0.26, 2.36], [0.08, 2.56], [0.05, 2.66], [0, 2.67]], mats.verdigris, 16));
  return { group: g, lampMat };
}

/** Bake a group into one mesh per material, to keep draw calls low. Materials in `keep` stay separate meshes. */
function bakeGroup(group, keep = []) {
  group.updateMatrixWorld(true);
  const inv = group.matrixWorld.clone().invert(), by = new Map(), out = new THREE.Group();
  group.traverse((o) => {
    if (!o.isMesh) return;
    const g = (o.geometry.index ? o.geometry.toNonIndexed() : o.geometry.clone()).applyMatrix4(inv.clone().multiply(o.matrixWorld));
    for (const k of Object.keys(g.attributes)) if (!['position', 'normal', 'color'].includes(k) || (k === 'color' && !o.material.vertexColors)) g.deleteAttribute(k);
    if (!by.has(o.material)) by.set(o.material, []);
    by.get(o.material).push(g);
  });
  for (const [m, gs] of by) { const mesh = new THREE.Mesh(gs.length > 1 ? mergeGeometries(gs) : gs[0], m); mesh.receiveShadow = !keep.includes(m); mesh.castShadow = false; out.add(mesh); }
  out.position.copy(group.position);
  return out;
}

export class World {
  constructor(scene, renderer) {
    this.scene = scene;
    const mats = {
      stone: new THREE.MeshStandardMaterial({ color: 0x5b564f, roughness: 0.9 }),
      iron: new THREE.MeshStandardMaterial({ color: 0x1b2024, roughness: 0.55, metalness: 0.6 }),
      ivory: new THREE.MeshStandardMaterial({ color: 0xd9cfb8, roughness: 0.5 }),
      vermilion: new THREE.MeshStandardMaterial({ color: 0xa93422, roughness: 0.55 }),
      verdigris: new THREE.MeshStandardMaterial({ color: 0x3f7f74, roughness: 0.6, metalness: 0.2 }),
      brass: new THREE.MeshStandardMaterial({ color: 0xb98a3e, roughness: 0.35, metalness: 1 }),
      postGeo: new THREE.CylinderGeometry(0.025, 0.025, 0.7, 5),
    };
    this.sky = skyMesh(); scene.add(this.sky);
    this.sea = seaMesh(); scene.add(this.sea);

    // Landing rock and disc.
    const r = rock(3.95, 5.1, -0.06, SEA_Y - 0.5, 3.3, 84, 11); scene.add(r);
    const disc = new THREE.Mesh(new THREE.CircleGeometry(3.6, 72).rotateX(-Math.PI / 2), new THREE.MeshStandardMaterial({ map: padTexture(), roughness: 0.72, metalness: 0.0 }));
    disc.receiveShadow = true; disc.position.y = 0.0; scene.add(disc);
    const curb = lathe([[3.6, -0.10], [3.86, -0.10], [3.86, 0.035], [3.80, 0.06], [3.64, 0.06], [3.6, 0.0]], mats.stone, 72); scene.add(curb);
    const deck = new THREE.Group();
    for (let k = 0; k < 6; k++) { // mooring bollards
      const a = (k + 0.5) / 6 * Math.PI * 2 + 0.25;
      const b = lathe([[0.09, 0.05], [0.075, 0.10], [0.07, 0.26], [0.115, 0.29], [0.115, 0.34], [0.05, 0.38], [0, 0.385]], mats.iron, 16);
      b.position.set(Math.cos(a) * 3.73, 0, Math.sin(a) * 3.73); deck.add(b);
      const t = new THREE.Mesh(new THREE.TorusGeometry(0.085, 0.016, 6, 18), mats.brass); t.rotation.x = Math.PI / 2; t.position.set(b.position.x, 0.2, b.position.z); deck.add(t);
    }
    scene.add(bakeGroup(deck));
    // Skerries: small rocks for depth.
    const R = rng(31), rocks = new THREE.Group();
    for (let k = 0; k < 11; k++) {
      const a = 0.4 + (k / 11) * 6.1 + R() * 0.3, d = 13 + R() * 34, s = 0.6 + R() * 1.6;
      if (WORLD.beacons.some((b) => Math.hypot(Math.cos(a) * d - b.x, Math.sin(a) * d - b.z) < 5)) continue;
      const q = rock(0.5 * s, 1.9 * s, SEA_Y + 0.35 + 0.65 * s * R(), SEA_Y - 0.6, 10 + k * 3.7, 26, 6);
      q.position.set(Math.cos(a) * d, 0, Math.sin(a) * d); q.material = this.rockMat || (this.rockMat = q.material); rocks.add(q);
    }
    scene.add(bakeGroup(rocks));
    const tr = rock(3.4, 5.6, 0.4, SEA_Y - 0.6, 8.1, 64, 11); tr.position.set(WORLD.tower.x, 0, WORLD.tower.z); scene.add(tr);
    this.tower = tower(mats); this.tower.group = bakeGroup(this.tower.group, [this.tower.lampMat]); this.tower.group.position.set(WORLD.tower.x, 0.3, WORLD.tower.z); scene.add(this.tower.group);
    this.beacons = WORLD.beacons.map((b) => { const q = beacon(mats); q.group = bakeGroup(q.group, [q.lampMat]); q.group.position.set(b.x, SEA_Y, b.z); scene.add(q.group); return q; });

    // Lights. The key is the last sun, the rim is the sky behind, the fill is the dome.
    this.key = new THREE.DirectionalLight(0xffa868, 1.55);
    this.key.position.set(-5.5, 3.6, 3.4);
    this.key.castShadow = true;
    this.key.shadow.mapSize.set(2048, 2048);
    Object.assign(this.key.shadow.camera, { left: -3.4, right: 3.4, top: 4.4, bottom: -3.2, near: 0.5, far: 20 });
    this.key.shadow.bias = -0.0006; this.key.shadow.normalBias = 0.012; this.key.shadow.radius = 3;
    scene.add(this.key, this.key.target);
    this.rim = new THREE.DirectionalLight(0x8fb8ff, 0.2); this.rim.position.set(4, 4.5, -6); scene.add(this.rim);
    this.hemi = new THREE.HemisphereLight(0x6f90c4, 0x1c1c20, 0.42); scene.add(this.hemi);
    this.thr = [new THREE.PointLight(0xff9a45, 0, 9, 1.8), new THREE.PointLight(0xff9a45, 0, 9, 1.8)];
    this.lensLight = new THREE.PointLight(0xffb455, 0, 7, 1.9);
    this.towerLight = new THREE.PointLight(0xffb455, 0, 30, 1.6); this.towerLight.position.set(WORLD.tower.x, 14.8, WORLD.tower.z);
    scene.add(...this.thr, this.lensLight, this.towerLight);

    // Reflections: the same sky plus two soft cards, filtered once.
    const env = new THREE.Scene();
    const es = skyMesh(); env.add(es);
    const card = (x, y, z, w, h, c) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: c, side: THREE.DoubleSide })); m.position.set(x, y, z); m.lookAt(0, 0, 0); env.add(m); };
    card(-6, 3.5, 4.5, 4.5, 3.2, new THREE.Color(2.3, 1.3, 0.72));
    card(5.5, 5, 3, 2.2, 4.5, new THREE.Color(0.40, 0.58, 0.90));
    card(2.5, 2.5, -7, 5, 1.2, new THREE.Color(0.65, 0.85, 1.15));
    const floor = new THREE.Mesh(new THREE.CircleGeometry(9, 24).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: new THREE.Color(0.05, 0.055, 0.06) })); floor.position.y = -1.2; env.add(floor);
    const pm = new THREE.PMREMGenerator(renderer);
    scene.environment = pm.fromScene(env, 0.02, 0.1, 50).texture;
    scene.environmentIntensity = 0.95;
    pm.dispose();

    // Warm wash on the disc under the thrusters.
    this.wash = new THREE.Mesh(new THREE.CircleGeometry(3.6, 64).rotateX(-Math.PI / 2), new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2,
      uniforms: { uS: { value: Array.from({ length: 4 }, () => new THREE.Vector4()) } },
      vertexShader: 'varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position,1.); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }',
      fragmentShader: 'varying vec3 vW; uniform vec4 uS[4]; void main(){ float s=0.; for(int i=0;i<4;i++){ vec3 d = uS[i].xyz - vW; float h = max(d.y, .08); float q = h*h + dot(d.xz,d.xz); s += uS[i].w * h / pow(q + .05, 1.5) * .085; } gl_FragColor = vec4(vec3(1., .50, .18) * min(s, 3.), 1.); }',
    }));
    this.wash.position.y = 0.006; scene.add(this.wash);
    this.beamMat = null;
  }

  /** lit: per-beacon 0..1, tower 0..1, lamps: array of {p, c} that glint on the water. */
  update(t, { lit, tower, focus, lamps = [], thrusters = [] }) {
    this.sky.material.uniforms.uT.value = t;
    this.sea.material.uniforms.uT.value = t;
    this.beacons.forEach((b, i) => {
      b.group.position.y = SEA_Y + 0.07 * Math.sin(t * 0.9 + i * 2.1);
      b.group.rotation.set(0.05 * Math.sin(t * 0.8 + i), 0, 0.05 * Math.sin(t * 0.67 + i * 1.7));
      b.lampMat.emissiveIntensity = 7 * lit[i] * (0.9 + 0.1 * Math.sin(t * 7 + i));
    });
    this.tower.lampMat.emissiveIntensity = 8 * tower;
    this.towerLight.intensity = 260 * tower;
    const L = this.sea.material.uniforms.uL.value, C = this.sea.material.uniforms.uC.value;
    const all = [...WORLD.beacons.map((b, i) => ({ p: [b.x, SEA_Y + 2.2, b.z], c: lit[i] })), { p: [WORLD.tower.x, 14.8, WORLD.tower.z], c: tower * 5 }, ...lamps];
    for (let i = 0; i < L.length; i++) {
      const q = all[i];
      if (q) { L[i].set(...q.p); C[i].set(1.0, 0.60, 0.24).multiplyScalar(q.c); } else { C[i].set(0, 0, 0); }
    }
    this.key.target.position.copy(focus);
    this.key.position.set(focus.x - 5.5, focus.y + 3.6, focus.z + 3.4);
    this.key.shadow.camera.updateProjectionMatrix();
    for (let i = 0; i < 4; i++) { const s = thrusters[i]; this.wash.material.uniforms.uS.value[i].set(s ? s.p.x : 0, s ? s.p.y : 9, s ? s.p.z : 0, s ? s.level : 0); }
  }
}

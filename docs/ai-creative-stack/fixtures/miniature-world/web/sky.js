// Air: sky dome, painted ridges, the sea of mist around the hill, chimney smoke, drifting leaves. All functions of time.
import { THREE, col, mix, clamp, smooth, stream, enu } from './kit.js';
import { strength } from '../../../kit/treeforge/lib/wind.mjs';

const NOISE = `float h2(vec2 p){ p = fract(p * vec2(123.34, 345.45)); p += dot(p, p + 34.345); return fract(p.x * p.y); }
float vn(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(h2(i), h2(i + vec2(1, 0)), f.x), mix(h2(i + vec2(0, 1)), h2(i + vec2(1, 1)), f.x), f.y); }
float fbm(vec2 p){ float a = .5, s = 0.; for (int i = 0; i < 5; i++) { s += a * vn(p); p = p * 2.03 + 17.1; a *= .5; } return s; }`;

/** Colors of the hour. 0 is the hush before sunrise, 1 is full morning. */
export const HOUR = {
  top: ['#7288b4', '#5fa6cb'], mid: ['#b3b5d0', '#aedbd9'], low: ['#efc3b6', '#f8e3bf'], glow: ['#f2b79a', '#fff0c4'],
  mist: ['#bcbccb', '#e9ede2'], ridge: [['#9aa0ba', '#a9c6c6'], ['#8a92ae', '#93b5b2'], ['#79839f', '#7fa39b'], ['#69758e', '#6c9083'], ['#5d6a80', '#5f8270']],
};
const lerp = (a, b, f) => col(a).lerp(col(b), f);

export function buildSky(ctx) {
  const group = new THREE.Group(); group.name = 'air';
  const U = { uTop: { value: col('#000') }, uMid: { value: col('#000') }, uLow: { value: col('#000') }, uGlow: { value: col('#000') }, uSun: { value: new THREE.Vector3() }, uT: { value: 0 }, uDay: { value: 1 } };
  const dome = new THREE.Mesh(new THREE.SphereGeometry(300, 48, 24), new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, fog: false, uniforms: U, vertexShader: 'varying vec3 vD; void main(){ vD = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); gl_Position.z = gl_Position.w * .99999; }',
    fragmentShader: `varying vec3 vD; uniform vec3 uTop, uMid, uLow, uGlow, uSun; uniform float uT, uDay; ${NOISE}
      void main(){ vec3 d = normalize(vD); float y = d.y; vec3 c = mix(uLow, uMid, smoothstep(-.02, .22, y)); c = mix(c, uTop, smoothstep(.16, .72, y));
        float s = max(0., dot(d, uSun)); c += uGlow * (pow(s, 7.) * .20 + pow(s, 60.) * .42) * (.35 + .65 * uDay); c += uGlow * smoothstep(.9990, .9996, s) * 2.4 * uDay;
        { vec3 md = normalize(vec3(.64, .60, -.70)), mx = normalize(cross(vec3(0., 1., 0.), md)), my = cross(md, mx); vec2 q = vec2(dot(d, mx), dot(d, my)) / .0150; float disc = smoothstep(1.06, .94, length(q)) * step(0., dot(d, md)), cut = smoothstep(.94, 1.06, length(q - vec2(-.46, .20))); c = mix(c, vec3(1., .96, .88), disc * cut * (1. - smoothstep(.18, .62, uDay)) * .9); }
        if (y > .01) { vec2 p = d.xz / (y + .22); float cl = fbm(p * vec2(.85, 1.9) + vec2(uT * .010, 3.)); float thin = fbm(p * vec2(2.2, 5.) + vec2(uT * .016, 9.));
          float m = smoothstep(.50, .78, cl + .16 * (thin - .5)) * smoothstep(.02, .16, y) * .80; vec3 lit = mix(uLow, vec3(1.), .42 + .2 * uDay) * (1. + .14 * pow(s, 4.)); c = mix(c, lit, m * .62); }
        gl_FragColor = vec4(c, 1.); }`,
  })); dome.name = 'sky'; dome.frustumCulled = false; dome.renderOrder = -10; group.add(dome);
  // Ridges: rings of layered silhouettes, each fading into the mist at its foot.
  const ridges = [], rnd = stream(ctx.seed, 'ridges');
  [[210, 20, 8, 5], [160, 13, 11, 9], [115, 8, 13, 17], [82, 4.0, 17, 29], [56, 0.8, 21, 41]].forEach(([R, h, f, sd], k) => {
    const n = 220, pos = [], idx = [], ph = [rnd() * 9, rnd() * 9, rnd() * 9, rnd() * 9];
    for (let i = 0; i <= n; i++) { const a = (i / n) * Math.PI * 2, w = 0.5 * Math.sin(a * 3 + ph[0]) + 0.35 * Math.sin(a * f * 0.45 + ph[1]) + 0.22 * Math.sin(a * f + ph[2]) + 0.10 * Math.sin(a * f * 2.3 + ph[3]) + 0.035 * Math.sin(a * f * 6.1 + sd); const y = h * (0.62 + 0.55 * w) - 5.5 - 0.6 * (4 - k) * 0; pos.push(Math.sin(a) * R, y, Math.cos(a) * R, Math.sin(a) * R, -30, Math.cos(a) * R); if (i < n) { const b = i * 2; idx.push(b, b + 1, b + 2, b + 2, b + 1, b + 3); } }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx);
    const u = { uC: { value: col('#000') }, uM: { value: col('#000') }, uFoot: { value: -6.0 }, uRise: { value: 5 + h * 0.55 } };
    const m = new THREE.Mesh(g, new THREE.ShaderMaterial({ side: THREE.DoubleSide, fog: false, uniforms: u, vertexShader: 'varying float vY; void main(){ vY = position.y; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }', fragmentShader: 'varying float vY; uniform vec3 uC, uM; uniform float uFoot, uRise; void main(){ float f = smoothstep(uFoot, uFoot + uRise, vY); gl_FragColor = vec4(mix(uM, uC, f * .92), 1.); }' }));
    m.name = `ridge${k}`; m.renderOrder = -9 + k * 0.1; ridges.push(u); group.add(m);
  });
  // Mist: soft sheets that the hill rises out of.
  const sheets = [];
  [[-4.85, 0.42, 14.2, 0.050], [-5.25, 0.60, 15, 0.036], [-5.8, 0.78, 15.6, 0.028], [-6.7, 0.95, 16, 0.02]].forEach(([y, alpha, inner, sc], k) => {
    const u = { uC: { value: col('#fff') }, uA: { value: alpha }, uIn: { value: inner }, uT: { value: 0 }, uS: { value: sc * 2.2 }, uK: { value: k * 7.3 } };
    const m = new THREE.Mesh(new THREE.CircleGeometry(200, 64).rotateX(-Math.PI / 2), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, fog: false, uniforms: u, vertexShader: 'varying vec2 vP; void main(){ vP = position.xz; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }', fragmentShader: `varying vec2 vP; uniform vec3 uC; uniform float uA, uIn, uT, uS, uK; ${NOISE} void main(){ float r = length(vP - vec2(.2, .5)); float n = fbm(vP * uS + vec2(uT * .035 + uK, uK)); float a = uA * smoothstep(uIn - 3., uIn + 6., r + (n - .5) * 9.) * (.55 + .75 * n); gl_FragColor = vec4(uC, clamp(a, 0., 1.)); }` }));
    m.name = `mist${k}`; m.position.y = y; m.renderOrder = 5 - k; sheets.push(u); group.add(m);
  });
  // Smoke: stateless puffs. Each puff's age comes from time; the wind it met bends its rise.
  const N = 16, sg = new THREE.PlaneGeometry(1, 1), sm = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, fog: false, uniforms: { uC: { value: col('#fff') }, uLit: { value: col('#fff') } }, vertexShader: 'attribute vec4 aP; attribute float aA; varying vec2 vU; varying float vA; void main(){ vU = uv * 2. - 1.; vA = aA; vec4 mv = viewMatrix * vec4(aP.xyz, 1.); mv.xy += position.xy * aP.w; gl_Position = projectionMatrix * mv; }', fragmentShader: 'varying vec2 vU; varying float vA; uniform vec3 uC, uLit; void main(){ float r = length(vU); float a = smoothstep(1., .15, r) * vA; vec3 c = mix(uC, uLit, clamp(.5 + .5 * vU.y + .3 * vU.x, 0., 1.)); gl_FragColor = vec4(c, a); }' });
  const ig = new THREE.InstancedBufferGeometry(); ig.index = sg.index; ig.setAttribute('position', sg.attributes.position); ig.setAttribute('uv', sg.attributes.uv); const aP = new THREE.InstancedBufferAttribute(new Float32Array(N * 4), 4), aA = new THREE.InstancedBufferAttribute(new Float32Array(N), 1); ig.setAttribute('aP', aP); ig.setAttribute('aA', aA); ig.instanceCount = N;
  const smoke = new THREE.Mesh(ig, sm); smoke.name = 'smoke'; smoke.frustumCulled = false; smoke.renderOrder = 8; group.add(smoke);
  // Leaves torn loose by a gust. Each belongs to one gust and one launch time.
  const LN = 26, lr = stream(ctx.seed, 'loose'), leafSeeds = Array.from({ length: LN }, (_, i) => ({ d: lr() * 1.3, o: [lr() - 0.5, lr() - 0.5, lr() - 0.5], s: lr(), k: i }));
  const ls = new THREE.Shape(); ls.moveTo(0, -0.055); ls.quadraticCurveTo(0.042, -0.01, 0, 0.065); ls.quadraticCurveTo(-0.042, -0.01, 0, -0.055); const lg = new THREE.ShapeGeometry(ls, 5); lg.setAttribute('color', new THREE.Float32BufferAttribute(new Float32Array(lg.attributes.position.count * 3).fill(1), 3));
  const loose = new THREE.InstancedMesh(lg, ctx.instanced('matte', THREE.DoubleSide), LN); loose.name = 'loose-leaves'; loose.frustumCulled = false; loose.castShadow = true; leafSeeds.forEach((q, i) => loose.setColorAt(i, col(['#f0b552', '#e39a3c', '#f2cf72', '#d9b04c'][i % 4]).multiplyScalar(0.85 + 0.3 * q.s))); group.add(loose);

  const M = new THREE.Matrix4(), Q = new THREE.Quaternion(), E = new THREE.Euler(), S = new THREE.Vector3();
  const set = (t, hour, sunDir, wind) => {
    U.uTop.value.copy(lerp(...HOUR.top, hour)); U.uMid.value.copy(lerp(...HOUR.mid, hour)); U.uLow.value.copy(lerp(...HOUR.low, hour)); U.uGlow.value.copy(lerp(...HOUR.glow, hour)); U.uSun.value.copy(sunDir); U.uT.value = t; U.uDay.value = smooth(0.1, 0.9, hour);
    const mist = lerp(...HOUR.mist, hour); ridges.forEach((u, k) => { u.uC.value.copy(lerp(...HOUR.ridge[k], hour)); u.uM.value.copy(mist); }); sheets.forEach((u) => { u.uC.value.copy(mist); u.uT.value = t; });
    sm.uniforms.uC.value.copy(mist).multiplyScalar(0.86); sm.uniforms.uLit.value.copy(lerp('#e9d7d2', '#fff8e8', hour));
    const top = ctx.chimneyTop, life = 5.2;
    for (let i = 0; i < N; i++) {
      const u = (((t + 40) / life + i / N) % 1 + 1) % 1, age = u * life, born = t - age, s = (strength(wind, born + age * 0.5, top.x, top.z) + strength(wind, t, top.x, top.z)) / 2;
      const drift = (0.10 * age + 0.55 * s * age + 0.16 * s * age * age), rise = 0.78 * age * (1 - 0.35 * clamp(s)) - 0.03 * age * age;
      aP.setXYZW(i, top.x + wind.dir[0] * drift + Math.sin(i * 2.4 + age * 1.3) * 0.06 * age, top.y + rise, top.z + wind.dir[1] * drift + Math.cos(i * 1.7 + age) * 0.06 * age, 0.26 + 0.30 * age * (1 + 0.4 * s)); aA.setX(i, smooth(0, 0.12, u) * (1 - smooth(0.45, 1, u)) * 0.42);
    }
    aP.needsUpdate = aA.needsUpdate = true;
    const gust = (wind.gusts || []).find((g) => g.leaves) || null;
    leafSeeds.forEach((q, i) => {
      const src = ctx.leafSources ? ctx.leafSources[i % ctx.leafSources.length] : null, a = gust && src ? t - (gust.at + (src.x * wind.dir[0] + src.z * wind.dir[1]) / wind.speed) - 0.25 - q.d : -1;
      if (a < 0 || a > 4.5) { M.makeScale(0, 0, 0); } else {
        const sp = 2.6 + 1.6 * q.s, x = src.x + q.o[0] * 2.2 + wind.dir[0] * sp * a, z = src.z + q.o[2] * 2.2 + wind.dir[1] * sp * a + 0.5 * Math.sin(a * 2.1 + i), y = src.y + q.o[1] * 1.4 + 0.55 * Math.sin(a * 1.7 + i * 2.2) - 0.28 * a * a * 0.35 + 0.4 * a * (1 - 0.18 * a);
        E.set(a * (3 + q.s * 3) + i, a * (2 + q.s * 4), i + a * 2.2); Q.setFromEuler(E); S.setScalar((0.85 + 0.5 * q.s) * smooth(0, 0.15, a)); M.compose(new THREE.Vector3(x, y, z), Q, S);
      }
      loose.setMatrixAt(i, M);
    });
    loose.instanceMatrix.needsUpdate = true;
    return { mist };
  };
  return { group, set };
}
void mix; void enu;

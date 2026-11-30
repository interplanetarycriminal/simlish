// "Who looks back": one take, one direction, 10 s, a loop. An eye opens to the sun, the flower that follows
// the sun stands in the sun, an insect's eye sits in one floret, a dying star burns in one facet, and the
// star is the light in the first eye. Five studies by Gokay Aydogan (GLSL Studies, MIT), drawn again at
// every zoom, never scaled up. Everything on screen is a function of the frame index.
import { assembleStudy } from '../gallery.js';

export const FPS = 24, FRAMES = 240, DURATION = FRAMES / FPS;
const W = 1280, H = 720;
const ROOT = '../../../library/glsl-studies/upstream/';
const url = (p) => new URL(p, import.meta.url);

// c: the point the camera falls into, r: radius of the opening there, R: radius that fits into the opening
// of the world before (all in frame heights at zoom 1). hero: zoom and time when it owns the frame.
const WORLDS = [
  { id: 'eye', study: 'animal/01_human_iris_fibres_responding_to_pupil_dilation', c: [0, 0], r: 0.27, R: 0.4, hero: 1.5, at: 0, ss: 1.5, feather: 0.05, seen: [0.05, 0.17] },
  { id: 'sun', study: 'volumes/29_cirrus_ice_halo', c: [-0.0397, 0.0499], r: 0.03, R: 0.44, hero: 1.3, at: 1.9, ss: 0.75, feather: 0.1, seen: [0.012, 0.085] },
  { id: 'flower', study: 'plants/11_sunflower_seed_head_packing', c: [-0.0074, -0.008], r: 0.0082, R: 0.54, hero: 0.95, at: 4, ss: 1.5, feather: 0.06, seen: [0.05, 0.17] },
  { id: 'insect', study: 'animal/02_compound_eye_facets', c: [-0.0982, 0.0537], r: 0.0115, R: 0.28, hero: 1.25, at: 6.1, ss: 1.5, feather: 0.1, seen: [0.012, 0.085] },
  { id: 'star', study: 'volumes/24_pulsating_dust_cavity', c: [0, 0], r: 0.03, R: 0.46, hero: 1.05, at: 8.2, ss: 0.8, feather: 0.5, seen: [0.04, 0.2] },
];
const N = WORLDS.length, GAP = WORLDS.map((w, i) => Math.log(w.r / WORLDS[(i + 1) % N].R));
const BASE = GAP.reduce((a, g) => [...a, a.at(-1) + g], [0]);          // log scale of each world, one full turn
const TURN = -BASE[N];
const KNOT = [...WORLDS.map((w, i) => ({ t: w.at, z: Math.log(w.hero) - BASE[i] })), { t: DURATION, z: Math.log(WORLDS[0].hero) + TURN }];
const SLOPE = [0.34, 0.42, 0.55, 0.55, 0.5, 0.34];

/** Log zoom and its speed at time t: cubic through the hero moments, slow there and fast between. */
export function zoom(t) {
  const k = Math.max(0, Math.min(N - 1, KNOT.findIndex((q) => q.t > t) - 1 + (t >= DURATION ? N + 1 : 0)));
  const a = KNOT[k], b = KNOT[k + 1], d = b.t - a.t, u = (t - a.t) / d, m0 = SLOPE[k] * d, m1 = SLOPE[k + 1] * d;
  const z = (2 * u ** 3 - 3 * u ** 2 + 1) * a.z + (u ** 3 - 2 * u ** 2 + u) * m0 + (-2 * u ** 3 + 3 * u ** 2) * b.z + (u ** 3 - u ** 2) * m1;
  const v = ((6 * u * u - 6 * u) * a.z + (3 * u * u - 4 * u + 1) * m0 + (-6 * u * u + 6 * u) * b.z + (3 * u * u - 2 * u) * m1) / d;
  return { z, v };
}
const smooth = (a, b, x) => { const u = Math.max(0, Math.min(1, (x - a) / (b - a))); return u * u * (3 - 2 * u); };
const lerp = (a, b, u) => a + (b - a) * u;

/** Every visible world at time t, outermost first. */
export function layers(t) {
  const { z, v } = zoom(t), out = [];
  for (let turn = -1; turn <= 1; turn++) WORLDS.forEach((w, k) => {
    const base = BASE[k] - turn * TURN, log = z + base, S = Math.exp(log);
    if (S < 0.004 || S > 220) return;
    const local = log - Math.log(w.hero);                   // 0 at its hero moment, negative before
    out.push({ k, w, S, local, roll: 0.09 * local, order: base, radius: w.R * S, opening: w.r * S });
  });
  out.sort((a, b) => b.order - a.order);
  for (const l of out) {
    l.dilate = l.w.id === 'eye' ? smooth(-0.05, 0.72, l.local) : 0;
    if (l.w.id === 'sun') { const eye = out.find((e) => e.w.id === 'eye' && e.order > l.order); const d = eye ? eye.dilate : 1; l.radius = (eye ? eye.S : l.S / 0.6) * lerp(0.108, 0.266, d); }
    l.alpha = smooth(...l.w.seen, l.radius);
    l.covers = (l.w.id === 'flower' ? 0.28 * l.S : l.radius * (1 - l.w.feather)) > 1.03;
  }
  let first = 0;
  out.forEach((l, i) => { if (l.covers && l.alpha >= 1) first = i; });
  return { z, v, list: out.slice(first).filter((l, i) => i === 0 || l.radius > 0.01) };
}

const VERT = '#version 300 es\nvoid main() { vec2 p = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2)); gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0); }';
const COMP = `#version 300 es
precision highp float;
uniform sampler2D uLayer, uUnder;
uniform vec2 uSize;
uniform float uRadius, uAlpha, uFeather, uBlur, uExposure, uKeep, uFirst, uKey;
uniform vec3 uTint;
out vec4 o;
vec3 lin(vec3 c) { return pow(c, vec3(2.2)); }
void main() {
  vec2 uv = gl_FragCoord.xy / uSize, d = (uv - .5) * vec2(uSize.x / uSize.y, 1.);
  vec3 c = vec3(0.);                                   // the shutter: zoom is radial, so its blur is too
  for (int i = 0; i < 13; i++) { float k = 1. + uBlur * (float(i) / 12. - .5); c += lin(texture(uLayer, .5 + (uv - .5) * k).rgb); }
  c = c / 13.;
  float key = 1.;
  if (uKey > 0.) {                                     // the flower head stands in the sky: its dark ground is left out
    float head = 1. - smoothstep(.94, 1., length((d / uKey - vec2(.024, .006)) / vec2(.378, .33)));
    key = max(head, smoothstep(.04, .16, c.r));
  }
  c *= uExposure * uTint;
  float r = length(d), m = uFirst > .5 ? 1. : key * uAlpha * (1. - smoothstep(uRadius * (1. - uFeather), uRadius, r));
  vec3 under = uFirst > .5 ? vec3(0.) : texture(uUnder, uv).rgb;
  o = vec4(under * (1. - m * uKeep) + c * m, 1.);     // uKeep 0 adds light: the sky in a black pupil
}`;
const LAST = `#version 300 es
precision highp float;
uniform sampler2D uUnder;
uniform vec2 uSize;
out vec4 o;
void main() {
  vec2 uv = gl_FragCoord.xy / uSize, d = (uv - .5) * vec2(1.25, 1.);
  vec3 c = texture(uUnder, uv).rgb * (1. - .42 * smoothstep(.25, .95, length(d)));
  c = pow(clamp(c, 0., 1.), vec3(1. / 2.2));
  o = vec4(c, 1.);
}`;

export async function makeFilm(canvas, { width = W, height = H, quality = 1 } = {}) {
  canvas.width = width; canvas.height = height;
  const gl = canvas.getContext('webgl2', { antialias: false, alpha: false, preserveDrawingBuffer: true });
  gl.getExtension('EXT_color_buffer_float'); gl.getExtension('OES_texture_float_linear');
  gl.bindVertexArray(gl.createVertexArray());
  const program = (frag) => {
    const p = gl.createProgram();
    for (const [type, src] of [[gl.VERTEX_SHADER, VERT], [gl.FRAGMENT_SHADER, frag]]) { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); gl.attachShader(p, s); }
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p) || 'link failed');
    return p;
  };
  const target = (w, h, float) => {
    const tex = gl.createTexture(), fbo = gl.createFramebuffer();
    gl.bindTexture(gl.TEXTURE_2D, tex);
    if (float) gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA16F, w, h, 0, gl.RGBA, gl.HALF_FLOAT, null); else gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    gl.bindFramebuffer(gl.FRAMEBUFFER, fbo);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
    gl.bindTexture(gl.TEXTURE_2D, null);
    return { tex, fbo, w, h };
  };
  const index = await (await fetch(url('../out/index.json'))).json();
  const drawn = [];
  for (const w of WORLDS) {
    const s = index.list.find((x) => x.id === w.study), text = new Map();
    for (const f of s.recipe) text.set(f, (await (await fetch(url(ROOT + f))).text()).replace(/\r\n/g, '\n'));
    // The vendored file is not edited: its text is given a moved, turned and zoomed pixel coordinate here.
    const frag = assembleStudy(s, text).frag.replaceAll('gl_FragCoord', 'filmCoord')
      .replace(/^#version 300 es\n/, '#version 300 es\nprecision highp float;\nuniform vec4 uFilmA;\nuniform vec2 uFilmB;\n#define filmCoord vec4(mat2(uFilmA.x, uFilmA.y, -uFilmA.y, uFilmA.x) * (gl_FragCoord.xy - uFilmB) + uFilmA.zw, gl_FragCoord.zw)\n');
    const ss = w.ss * quality;
    drawn.push({ s, p: program(frag), t: target(Math.round(width * ss), Math.round(height * ss)) });
  }
  const comp = program(COMP), last = program(LAST), ping = [target(width, height, true), target(width, height, true)];
  const u = (p, n) => gl.getUniformLocation(p, n);

  function drawWorld(l, t) {
    const { p, s, t: tg } = drawn[l.k], { w: tw, h: th } = tg, c = l.w.c, scale = l.S * th;
    gl.bindFramebuffer(gl.FRAMEBUFFER, tg.fbo); gl.viewport(0, 0, tw, th); gl.useProgram(p);
    gl.uniform2f(u(p, 'uResolution'), l.S * tw, l.S * th);
    gl.uniform4f(u(p, 'uFilmA'), Math.cos(l.roll), Math.sin(l.roll), l.S * tw / 2 + c[0] * scale, l.S * th / 2 + c[1] * scale);
    gl.uniform2f(u(p, 'uFilmB'), tw / 2, th / 2);
    if (l.w.id === 'eye') gl.uniform1f(u(p, 'uDilation'), l.dilate);
    if (s.defaults.uTime !== undefined) gl.uniform1f(u(p, 'uTime'), 1.4 + 0.25 * l.local);
    // Only the square the mask can show, in rows, so that no single call is long.
    const reach = l.first ? 1e9 : Math.ceil((l.radius + 0.02) * th * 1.06), x0 = Math.max(0, Math.floor(tw / 2 - reach)), x1 = Math.min(tw, Math.ceil(tw / 2 + reach));
    const y0 = Math.max(0, Math.floor(th / 2 - reach)), y1 = Math.min(th, Math.ceil(th / 2 + reach)), px = new Uint8Array(4);
    gl.enable(gl.SCISSOR_TEST);
    for (let y = y0; y < y1; y += 60) { gl.scissor(x0, y, x1 - x0, Math.min(60, y1 - y)); gl.drawArrays(gl.TRIANGLES, 0, 3); gl.readPixels(x0, y, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); }
    gl.disable(gl.SCISSOR_TEST);
  }

  function seek(time) {
    const i = ((Math.round(time * FPS) % FRAMES) + FRAMES) % FRAMES, t = i / FPS, { v, list } = layers(t);
    list.forEach((l, n) => { l.first = n === 0; drawWorld(l, t); });
    let under = 0;
    list.forEach((l, n) => {
      const out = 1 - under, tg = ping[out];
      gl.bindFramebuffer(gl.FRAMEBUFFER, tg.fbo); gl.viewport(0, 0, width, height); gl.useProgram(comp);
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, drawn[l.k].t.tex);
      gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, ping[under].tex);
      const glow = l.w.id === 'flower' || l.w.id === 'eye' ? 1 - smooth(0.08, 0.4, l.radius) : 0;   // it comes out of a light
      const exposure = l.w.id === 'sun' ? lerp(0.3, 1, smooth(-0.35, 0.05, l.local)) : lerp(1, l.w.id === 'flower' ? 4.5 : 1.8, glow);
      const tint = l.w.id === 'eye' ? [1, lerp(1, 0.9, glow), lerp(1, 0.75, glow)] : l.w.id === 'flower' ? [1, 1, lerp(1, 1.5, glow)] : [1, 1, 1];
      const set = { uRadius: l.radius, uAlpha: l.alpha, uFeather: l.w.feather, uBlur: v * 0.5 / FPS, uExposure: exposure, uKeep: l.w.id === 'sun' ? smooth(0.35, 0.8, l.radius) : 1, uKey: l.w.id === 'flower' ? l.S : 0, uFirst: n === 0 ? 1 : 0 };
      for (const [k, x] of Object.entries(set)) gl.uniform1f(u(comp, k), x);
      gl.uniform3f(u(comp, 'uTint'), ...tint); gl.uniform2f(u(comp, 'uSize'), width, height);
      gl.uniform1i(u(comp, 'uLayer'), 0); gl.uniform1i(u(comp, 'uUnder'), 1);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      under = out;
    });
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, width, height); gl.useProgram(last);
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, ping[under].tex);
    gl.uniform1i(u(last, 'uUnder'), 1); gl.uniform2f(u(last, 'uSize'), width, height);
    gl.drawArrays(gl.TRIANGLES, 0, 3); gl.finish();
    for (const k of [gl.TEXTURE0, gl.TEXTURE1]) { gl.activeTexture(k); gl.bindTexture(gl.TEXTURE_2D, null); }
  }
  const beats = [{ t: 0, id: 'eye', caption: 'An eye' }, ...WORLDS.slice(1).map((w) => ({ t: w.at, id: w.id, caption: w.study }))];
  return { seek, setTime: seek, beats, setBeat: (n) => seek(beats[n].t), duration: DURATION,
    digest: (t) => layers(Math.round(t * FPS) / FPS).list.map((l) => `${l.w.id}:${l.S.toFixed(5)}:${l.radius.toFixed(5)}:${l.dilate.toFixed(4)}`).join(' ') };
}

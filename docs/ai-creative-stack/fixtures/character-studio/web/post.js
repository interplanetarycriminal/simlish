// Film pipe: HDR scene target with MSAA, a three-level bloom, then tone mapping, grade, vignette and seeded grain.
import * as THREE from 'three';
import { FullScreenQuad } from 'three/addons/postprocessing/Pass.js';

const VS = 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }';
const mat = (fs, uniforms) => new THREE.ShaderMaterial({ vertexShader: VS, fragmentShader: fs, uniforms, depthTest: false, depthWrite: false, toneMapped: false });

export class Post {
  constructor(renderer, w, h) {
    this.r = renderer;
    const rt = (W, H, o = {}) => new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, ...o });
    this.scene = rt(w, h, { samples: 4 });
    this.levels = [2, 4, 8, 16].map((d) => { const W = Math.max(1, Math.round(w / d)), H = Math.max(1, Math.round(h / d)); return { a: rt(W, H, { depthBuffer: false }), b: rt(W, H, { depthBuffer: false }), W, H }; });
    this.down = mat(`varying vec2 vUv; uniform sampler2D tD; uniform vec2 uPx; uniform float uTh;
      vec3 s(vec2 o){ return min(texture2D(tD, vUv + o * uPx).rgb, vec3(12.)); }
      void main(){ vec3 c = (s(vec2(-1,-1)) + s(vec2(1,-1)) + s(vec2(-1,1)) + s(vec2(1,1))) * .25;
        if (uTh > 0.) { float l = max(c.r, max(c.g, c.b)); c *= smoothstep(uTh, uTh * 2.6, l); } gl_FragColor = vec4(c, 1.); }`, { tD: { value: null }, uPx: { value: new THREE.Vector2() }, uTh: { value: 0 } });
    this.blur = mat(`varying vec2 vUv; uniform sampler2D tD; uniform vec2 uDir;
      void main(){ vec3 c = texture2D(tD, vUv).rgb * .2270270270;
        c += (texture2D(tD, vUv + uDir * 1.3846153846).rgb + texture2D(tD, vUv - uDir * 1.3846153846).rgb) * .3162162162;
        c += (texture2D(tD, vUv + uDir * 3.2307692308).rgb + texture2D(tD, vUv - uDir * 3.2307692308).rgb) * .0702702703; gl_FragColor = vec4(c, 1.); }`, { tD: { value: null }, uDir: { value: new THREE.Vector2() } });
    this.final = mat(`varying vec2 vUv; uniform sampler2D tD, b0, b1, b2, b3; uniform float uT, uExp, uFade, uAsp, uGrain; uniform vec2 uRes;
      float h(vec2 p){ p = fract(p * vec2(443.897, 441.423)); p += dot(p, p.yx + 19.19); return fract((p.x + p.y) * p.x); }
      vec3 aces(vec3 x){ return clamp((x * (2.51 * x + .03)) / (x * (2.43 * x + .59) + .14), 0., 1.); }
      void main(){ vec2 uv = vUv; vec2 q = uv - .5;
        vec3 c = texture2D(tD, uv).rgb;
        vec3 bl = texture2D(b0, uv).rgb * .30 + texture2D(b1, uv).rgb * .34 + texture2D(b2, uv).rgb * .36 + texture2D(b3, uv).rgb * .42;
        c += bl * .34;
        c *= uExp;
        c = aces(c * .92);
        float l = dot(c, vec3(.2126, .7152, .0722));
        c = mix(vec3(l), c, 1.10);
        c = mix(c, c * vec3(.93, 1.0, 1.10), (1. - smoothstep(.0, .45, l)) * .55);
        c = mix(c, c * vec3(1.04, 1.0, .95), smoothstep(.45, 1., l) * .6);
        float v = dot(q * vec2(uAsp * .62, 1.0), q * vec2(uAsp * .62, 1.0));
        c *= 1. - smoothstep(.10, .62, v) * .42;
        c = pow(max(c, 0.), vec3(1. / 2.2));
        c += (h(gl_FragCoord.xy + floor(uT * 24. + .5) * 7.13) - .5) * uGrain;
        gl_FragColor = vec4(c * uFade, 1.); }`,
    { tD: { value: null }, b0: { value: null }, b1: { value: null }, b2: { value: null }, b3: { value: null }, uT: { value: 0 }, uExp: { value: 1 }, uFade: { value: 1 }, uAsp: { value: w / h }, uGrain: { value: 0.018 }, uRes: { value: new THREE.Vector2(w, h) } });
    this.q = new FullScreenQuad(this.final);
  }

  setSize(w, h) {
    this.scene.setSize(w, h);
    this.levels.forEach((l, i) => { const d = 2 << i; l.W = Math.max(1, Math.round(w / d)); l.H = Math.max(1, Math.round(h / d)); l.a.setSize(l.W, l.H); l.b.setSize(l.W, l.H); });
    this.final.uniforms.uAsp.value = w / h;
  }

  pass(m, target) { this.q.material = m; this.r.setRenderTarget(target); this.q.render(this.r); }

  render(scene, camera, { t = 0, exposure = 1, fade = 1, grain = 0.018 } = {}) {
    const r = this.r;
    r.setRenderTarget(this.scene);
    r.render(scene, camera);
    this.sceneInfo = { calls: r.info.render.calls, triangles: r.info.render.triangles };
    let src = this.scene.texture, sw = this.scene.width, sh = this.scene.height;
    this.levels.forEach((l, i) => {
      this.down.uniforms.tD.value = src; this.down.uniforms.uPx.value.set(0.5 / sw, 0.5 / sh); this.down.uniforms.uTh.value = i === 0 ? 0.80 : 0;
      this.pass(this.down, l.a);
      for (const [from, to, x, y] of [[l.a, l.b, 1 / l.W, 0], [l.b, l.a, 0, 1 / l.H], [l.a, l.b, 1.8 / l.W, 0], [l.b, l.a, 0, 1.8 / l.H]]) {
        this.blur.uniforms.tD.value = from.texture; this.blur.uniforms.uDir.value.set(x, y); this.pass(this.blur, to);
      }
      src = l.a.texture; sw = l.W; sh = l.H;
    });
    const u = this.final.uniforms;
    u.tD.value = this.scene.texture;
    this.levels.forEach((l, i) => { u[`b${i}`].value = l.a.texture; });
    u.uT.value = t; u.uExp.value = exposure; u.uFade.value = fade; u.uGrain.value = grain;
    this.pass(this.final, null);
  }
}

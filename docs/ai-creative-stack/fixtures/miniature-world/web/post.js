// Picture pipe: HDR scene with MSAA and depth, contact shade from depth, shallow focus, bloom, tone, grade, vignette.
import * as THREE from 'three';
import { FullScreenQuad } from 'three/addons/postprocessing/Pass.js';

const VS = 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }';
const mat = (fs, uniforms) => new THREE.ShaderMaterial({ vertexShader: VS, fragmentShader: `precision highp float; varying vec2 vUv;\n${fs}`, uniforms, depthTest: false, depthWrite: false, toneMapped: false });
const DEPTH = 'uniform sampler2D tZ; uniform float uNear, uFar; float lin(vec2 uv){ float z = texture2D(tZ, uv).x; return uNear * uFar / (uFar - z * (uFar - uNear)); }';

export class Post {
  constructor(renderer, w, h, { ao = true, dof = true, samples = 4 } = {}) {
    this.r = renderer; this.opt = { ao, dof, samples };
    const rt = (W, H, o = {}) => new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: false, ...o });
    this.make = rt;
    this.build(w, h);
    this.down = mat(`uniform sampler2D tD; uniform vec2 uPx; uniform float uTh;
      vec3 s(vec2 o){ return min(texture2D(tD, vUv + o * uPx).rgb, vec3(9.)); }
      void main(){ vec3 c = (s(vec2(-1,-1)) + s(vec2(1,-1)) + s(vec2(-1,1)) + s(vec2(1,1))) * .25; if (uTh > 0.) { float l = max(c.r, max(c.g, c.b)); c *= smoothstep(uTh, uTh * 2.4, l); } gl_FragColor = vec4(c, 1.); }`, { tD: { value: null }, uPx: { value: new THREE.Vector2() }, uTh: { value: 0 } });
    this.blur = mat(`uniform sampler2D tD; uniform vec2 uDir;
      void main(){ vec3 c = texture2D(tD, vUv).rgb * .2270270270; c += (texture2D(tD, vUv + uDir * 1.3846153846).rgb + texture2D(tD, vUv - uDir * 1.3846153846).rgb) * .3162162162; c += (texture2D(tD, vUv + uDir * 3.2307692308).rgb + texture2D(tD, vUv - uDir * 3.2307692308).rgb) * .0702702703; gl_FragColor = vec4(c, 1.); }`, { tD: { value: null }, uDir: { value: new THREE.Vector2() } });
    const z = () => ({ tZ: { value: null }, uNear: { value: 0.1 }, uFar: { value: 400 } });
    this.aoMat = mat(`${DEPTH} uniform vec2 uTan, uPx; uniform float uRad;
      vec3 P(vec2 uv){ float d = lin(uv); return vec3((uv * 2. - 1.) * uTan * d, d); }
      void main(){ vec3 p = P(vUv); if (p.z > 60.) { gl_FragColor = vec4(1., p.z, 0., 1.); return; }
        vec3 dx1 = P(vUv + vec2(uPx.x, 0.)) - p, dx2 = p - P(vUv - vec2(uPx.x, 0.)), dy1 = P(vUv + vec2(0., uPx.y)) - p, dy2 = p - P(vUv - vec2(0., uPx.y));
        vec3 dx = abs(dx1.z) < abs(dx2.z) ? dx1 : dx2, dy = abs(dy1.z) < abs(dy2.z) ? dy1 : dy2; vec3 n = normalize(cross(dy, dx));
        float rad = uRad * clamp(p.z / 4., .35, 2.5), sc = rad / (uTan.y * p.z) * .5, occ = 0., rot = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715)))) * 6.2831853;
        sc = min(sc, .12);
        for (int i = 0; i < 12; i++) { float f = (float(i) + .5) / 12., a = float(i) * 2.399963 + rot, q = sqrt(f); vec2 o = vec2(cos(a) * uTan.y / uTan.x, sin(a)) * q * sc; vec3 v = P(vUv + o) - p; float d2 = dot(v, v), nv = dot(n, v); occ += max(0., nv - .012 * p.z * .25 - .004) / (d2 + .002) * smoothstep(rad * rad, 0., d2); }
        float ao = clamp(1. - occ * rad * .16, 0., 1.); gl_FragColor = vec4(ao, p.z, 0., 1.); }`, { ...z(), uTan: { value: new THREE.Vector2() }, uPx: { value: new THREE.Vector2() }, uRad: { value: 0.34 } });
    this.aoBlur = mat(`uniform sampler2D tD; uniform vec2 uDir;
      void main(){ vec2 c = texture2D(tD, vUv).xy; float s = c.x, w = 1.; for (int i = -3; i <= 3; i++) { if (i == 0) continue; vec2 q = texture2D(tD, vUv + uDir * float(i)).xy; float k = exp(-float(i * i) * .12) * step(abs(q.y - c.y), .03 * c.y + .02); s += q.x * k; w += k; } gl_FragColor = vec4(s / w, c.y, 0., 1.); }`, { tD: { value: null }, uDir: { value: new THREE.Vector2() } });
    this.dofMat = mat(`${DEPTH} uniform sampler2D tD; uniform vec2 uPx; uniform float uFocus, uAperture, uMax;
      float coc(vec2 uv){ float d = lin(uv); return clamp(uAperture * abs(d - uFocus) / d, 0., uMax); }
      void main(){ float c0 = coc(vUv), d0 = lin(vUv); vec3 s = texture2D(tD, vUv).rgb; float w = 1.; float R = max(c0, .6);
        for (int i = 0; i < 28; i++) { float f = (float(i) + .5) / 28., a = float(i) * 2.399963; vec2 o = vec2(cos(a), sin(a)) * sqrt(f) * uMax; vec2 u = vUv + o * uPx; float c = coc(u), dd = lin(u); float reach = sqrt(f) * uMax; float k = smoothstep(reach - 1.2, reach + .4, dd < d0 ? c : min(c, max(c0, .001) + .0)); s += min(texture2D(tD, u).rgb, vec3(6.)) * k; w += k; }
        gl_FragColor = vec4(s / w, c0); }`, { ...z(), tD: { value: null }, uPx: { value: new THREE.Vector2() }, uFocus: { value: 5 }, uAperture: { value: 0 }, uMax: { value: 9 } });
    this.final = mat(`uniform sampler2D tD, tA, b0, b1, b2, b3; uniform float uExp, uAsp, uAo, uBloom, uWarm, uFade; uniform vec3 uLift;
      vec3 curve(vec3 x){ x = max(vec3(0.), x - .0015); return (x * (6.2 * x + .50)) / (x * (6.2 * x + 1.85) + .11); }
      vec3 srgb(vec3 c){ return mix(c * 12.92, 1.055 * pow(max(c, vec3(.0031308)), vec3(1. / 2.4)) - .055, step(.0031308, c)); }
      void main(){ vec3 c = texture2D(tD, vUv).rgb; float ao = mix(1., texture2D(tA, vUv).x, uAo);
        c *= mix(vec3(.58, .56, .66) * .0 + vec3(ao), vec3(1.), .12);
        vec3 bl = texture2D(b0, vUv).rgb * .22 + texture2D(b1, vUv).rgb * .30 + texture2D(b2, vUv).rgb * .36 + texture2D(b3, vUv).rgb * .44;
        c += bl * uBloom; c *= uExp;
        // tone on luminance mostly, so saturated cloth keeps its hue
        float l = dot(c, vec3(.2126, .7152, .0722)); vec3 a = curve(c), b = c * (curve(vec3(l)).x / max(l, 1e-4)); c = mix(a, clamp(b, 0., 1.), .35);
        l = dot(c, vec3(.2126, .7152, .0722));
        c = mix(vec3(l), c, 1.10);
        c = mix(c, c * vec3(.93, .99, 1.08) + uLift, (1. - smoothstep(0., .42, l)) * .85);
        c = mix(c, c * vec3(1.035, 1.0, .955), smoothstep(.40, .95, l) * (.6 + .6 * uWarm));
        vec2 q = (vUv - .5) * vec2(uAsp * .6, 1.); c *= 1. - smoothstep(.12, .78, dot(q, q)) * .30;
        gl_FragColor = vec4(srgb(clamp(c, 0., 1.)) * uFade, 1.); }`,
    { tD: { value: null }, tA: { value: null }, b0: { value: null }, b1: { value: null }, b2: { value: null }, b3: { value: null }, uExp: { value: 1 }, uAsp: { value: w / h }, uAo: { value: 0 }, uBloom: { value: 0.32 }, uWarm: { value: 0 }, uFade: { value: 1 }, uLift: { value: new THREE.Vector3(0.008, 0.010, 0.016) } });
    this.q = new FullScreenQuad(this.final);
  }
  build(w, h) {
    this.w = w; this.h = h; const rt = this.make;
    this.scene = rt(w, h, { samples: this.opt.samples, depthBuffer: true, depthTexture: new THREE.DepthTexture(w, h, THREE.UnsignedIntType) });
    const hw = Math.max(1, w >> 1), hh = Math.max(1, h >> 1);
    this.ao = [rt(hw, hh), rt(hw, hh)]; this.dof = rt(w, h);
    this.levels = [2, 4, 8, 16].map((d) => { const W = Math.max(1, Math.round(w / d)), H = Math.max(1, Math.round(h / d)); return { a: rt(W, H), b: rt(W, H), W, H }; });
  }
  setSize(w, h) { if (w === this.w && h === this.h) return; [this.scene, ...this.ao, this.dof, ...this.levels.flatMap((l) => [l.a, l.b])].forEach((t) => t.dispose()); this.scene.depthTexture?.dispose(); this.build(w, h); this.final.uniforms.uAsp.value = w / h; }
  pass(m, target) { this.q.material = m; this.r.setRenderTarget(target); this.q.render(this.r); }
  render(scene, camera, { exposure = 1, focus = 6, aperture = 0, warm = 0, bloom = 0.32, fade = 1, aoAmount = 0.9 } = {}) {
    const r = this.r;
    r.setRenderTarget(this.scene); r.clear(); r.render(scene, camera);
    this.info = { calls: r.info.render.calls, triangles: r.info.render.triangles };
    const cam = (u) => { u.tZ.value = this.scene.depthTexture; u.uNear.value = camera.near; u.uFar.value = camera.far; };
    const f = this.final.uniforms;
    if (this.opt.ao) {
      const u = this.aoMat.uniforms; cam(u); const ty = Math.tan((camera.fov * Math.PI) / 360); u.uTan.value.set(ty * camera.aspect, ty); u.uPx.value.set(1 / this.w, 1 / this.h);
      this.pass(this.aoMat, this.ao[0]);
      for (let k = 0; k < 2; k++) { this.aoBlur.uniforms.tD.value = this.ao[0].texture; this.aoBlur.uniforms.uDir.value.set(2 / this.w, 0); this.pass(this.aoBlur, this.ao[1]); this.aoBlur.uniforms.tD.value = this.ao[1].texture; this.aoBlur.uniforms.uDir.value.set(0, 2 / this.h); this.pass(this.aoBlur, this.ao[0]); }
      f.tA.value = this.ao[0].texture; f.uAo.value = aoAmount;
    } else f.uAo.value = 0;
    let src = this.scene.texture;
    if (this.opt.dof && aperture > 0) { const u = this.dofMat.uniforms; cam(u); u.tD.value = src; u.uPx.value.set(1 / this.w, 1 / this.h); u.uFocus.value = focus; u.uAperture.value = aperture * (this.h / 1080); u.uMax.value = 10 * (this.h / 1080); this.pass(this.dofMat, this.dof); src = this.dof.texture; }
    f.tD.value = src;
    let s = src, sw = this.w, sh = this.h;
    this.levels.forEach((l, i) => {
      this.down.uniforms.tD.value = s; this.down.uniforms.uPx.value.set(0.5 / sw, 0.5 / sh); this.down.uniforms.uTh.value = i === 0 ? 0.95 : 0; this.pass(this.down, l.a);
      for (const [a, b, x, y] of [[l.a, l.b, 1 / l.W, 0], [l.b, l.a, 0, 1 / l.H], [l.a, l.b, 1.8 / l.W, 0], [l.b, l.a, 0, 1.8 / l.H]]) { this.blur.uniforms.tD.value = a.texture; this.blur.uniforms.uDir.value.set(x, y); this.pass(this.blur, b); }
      s = l.a.texture; sw = l.W; sh = l.H; f[`b${i}`].value = l.a.texture;
    });
    f.uExp.value = exposure; f.uWarm.value = warm; f.uBloom.value = bloom; f.uFade.value = fade;
    this.pass(this.final, null);
  }
}

// The shader host: WebGL2, one full-screen triangle, one program per study. State is only what the
// caller passes in. There is no clock, no frame counter and no random number in this file.
const VERT = `#version 300 es
void main() { vec2 p = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2)); gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0); }`;

export function createHost(canvas) {
  const gl = canvas.getContext('webgl2', { antialias: false, alpha: false, depth: false, stencil: false, preserveDrawingBuffer: true });
  if (!gl) throw new Error('no WebGL2');
  const floatExt = gl.getExtension('EXT_color_buffer_float');
  const linearExt = gl.getExtension('OES_texture_float_linear');
  const vao = gl.createVertexArray();

  function shader(type, source) {
    const s = gl.createShader(type);
    gl.shaderSource(s, source); gl.compileShader(s);
    return s;
  }
  function program(vert, frag) {
    const t0 = performance.now();
    const v = shader(gl.VERTEX_SHADER, vert), f = shader(gl.FRAGMENT_SHADER, frag);
    const p = gl.createProgram();
    gl.attachShader(p, v); gl.attachShader(p, f); gl.linkProgram(p);
    const ok = gl.getProgramParameter(p, gl.LINK_STATUS);
    const log = ok ? '' : [gl.getShaderInfoLog(v), gl.getShaderInfoLog(f), gl.getProgramInfoLog(p)].filter(Boolean).join('\n');
    const warn = ok ? (gl.getShaderInfoLog(f) || '').trim() : '';
    gl.deleteShader(v); gl.deleteShader(f);
    const uniforms = {};
    if (ok) {
      const n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
      for (let i = 0; i < n; i++) {
        const a = gl.getActiveUniform(p, i);
        uniforms[a.name.replace(/\[0\]$/, '')] = { type: a.type, loc: gl.getUniformLocation(p, a.name) };
      }
    }
    return { p, ok, log, warn, uniforms, ms: performance.now() - t0 };
  }
  function set(prog, values) {
    for (const [name, value] of Object.entries(values)) {
      const u = prog.uniforms[name];
      if (!u) continue;
      const v = Array.isArray(value) ? value : [value];
      switch (u.type) {
        case gl.FLOAT: gl.uniform1fv(u.loc, v); break;
        case gl.FLOAT_VEC2: gl.uniform2fv(u.loc, v); break;
        case gl.FLOAT_VEC3: gl.uniform3fv(u.loc, v); break;
        case gl.FLOAT_VEC4: gl.uniform4fv(u.loc, v); break;
        case gl.INT: case gl.BOOL: case gl.SAMPLER_2D: gl.uniform1iv(u.loc, v.map(Number)); break;
        case gl.UNSIGNED_INT: gl.uniform1uiv(u.loc, v); break;
        default: throw new Error(`uniform ${name}: unsupported type ${u.type}`);
      }
    }
  }

  const targets = new Map();
  function target(kind, w, h) {
    const key = `${kind}:${w}x${h}`;
    if (targets.has(key)) return targets.get(key);
    for (const [k, t] of targets) { gl.deleteFramebuffer(t.fbo); gl.deleteTexture(t.tex); targets.delete(k); }
    const tex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, tex);
    if (kind === 'rgba32f') gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA32F, w, h, 0, gl.RGBA, gl.FLOAT, null);
    else gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
    const fbo = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, fbo);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
    if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE) throw new Error(`framebuffer ${kind} incomplete`);
    // Leave no texture bound: an unset sampler reads unit 0, and a target that samples itself draws nothing.
    gl.bindTexture(gl.TEXTURE_2D, null);
    const t = { tex, fbo };
    targets.set(key, t);
    return t;
  }

  let main = null, caustic = null, receiver = null;

  /** spec: { frag, uniforms, caustic?: { vert, frag, grid, map } } */
  function load(spec) {
    if (main) gl.deleteProgram(main.p);
    if (caustic) gl.deleteProgram(caustic.p);
    if (receiver) { gl.deleteFramebuffer(receiver.fbo); gl.deleteTexture(receiver.tex); }
    main = caustic = receiver = null;
    main = program(VERT, spec.frag);
    const out = { ok: main.ok, log: main.log, warn: main.warn, compileMs: main.ms, active: Object.keys(main.uniforms) };
    if (!out.ok || !spec.caustic) return out;
    const c = program(spec.caustic.vert, spec.caustic.frag);
    out.ok = c.ok; out.log = c.log; out.compileMs += c.ms;
    if (!c.ok) return out;
    if (!floatExt) { out.ok = false; out.log = 'EXT_color_buffer_float is missing'; return out; }
    const n = spec.caustic.map, tex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA16F, n, n, 0, gl.RGBA, gl.HALF_FLOAT, null);
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    const fbo = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, fbo);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
    caustic = c;
    receiver = { tex, fbo, n, grid: spec.caustic.grid, key: null };
    return out;
  }

  // Light packets in rows, so that one call never holds the driver for long.
  function causticPass(values) {
    if (!caustic) return 0;
    const key = JSON.stringify([values.uTime, values.uLightAzimuth]);
    if (receiver.key === key) return 0;
    const t0 = performance.now(), { n, grid } = receiver;
    gl.bindVertexArray(vao);
    gl.bindFramebuffer(gl.FRAMEBUFFER, receiver.fbo);
    gl.viewport(0, 0, n, n); gl.disable(gl.SCISSOR_TEST);
    gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE);
    gl.useProgram(caustic.p);
    set(caustic, { ...values, uGrid: grid, uMapSize: n });
    const px = new Float32Array(4), rows = 16;
    for (let y = 0; y < grid; y += rows) {
      gl.drawArrays(gl.POINTS, y * grid, Math.min(rows, grid - y) * grid);
      gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.FLOAT, px);
    }
    gl.disable(gl.BLEND);
    receiver.key = key;
    return performance.now() - t0;
  }
  function causticStats() {
    if (!receiver) return null;
    const n = receiver.n, px = new Float32Array(n * n * 4);
    gl.bindFramebuffer(gl.FRAMEBUFFER, receiver.fbo);
    gl.readPixels(0, 0, n, n, gl.RGBA, gl.FLOAT, px);
    let bad = 0, negative = 0, max = 0, sum = 0;
    for (let i = 0; i < px.length; i++) {
      if (i % 4 === 3) continue;
      const v = px[i];
      if (!Number.isFinite(v)) bad++;
      else { if (v < 0) negative++; if (v > max) max = v; sum += v; }
    }
    return { bad, negative, max, mean: sum / (n * n * 3) };
  }

  function bindReceiver(values) {
    if (!receiver) return;
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, receiver.tex);
    values.uReceiver = 0; values.uHasReceiver = 1;
  }

  // Draw into a texture in scissored tiles. gl_FragCoord does not depend on the scissor box, and tiles
  // start on even pixels, so derivative quads are the same as in one big draw.
  async function paint(kind, w, h, values, tile = 64, budgetMs = Infinity) {
    const t0 = performance.now();
    const all = { ...values, uResolution: [w, h] };
    const causticMs = causticPass(all);
    const t = target(kind, w, h);
    gl.bindFramebuffer(gl.FRAMEBUFFER, t.fbo); gl.viewport(0, 0, w, h);
    gl.disable(gl.BLEND); gl.disable(gl.DEPTH_TEST);
    gl.useProgram(main.p); gl.bindVertexArray(vao);
    bindReceiver(all);
    set(main, all);
    gl.disable(gl.SCISSOR_TEST); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
    gl.enable(gl.SCISSOR_TEST);
    const one = kind === 'rgba32f' ? new Float32Array(4) : new Uint8Array(4);
    const type = kind === 'rgba32f' ? gl.FLOAT : gl.UNSIGNED_BYTE;
    for (let y = 0; y < h; y += tile) for (let x = 0; x < w; x += tile) {
      gl.scissor(x, y, Math.min(tile, w - x), Math.min(tile, h - y));
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      gl.readPixels(x, y, 1, 1, gl.RGBA, type, one);
      if (performance.now() - t0 > budgetMs) { gl.disable(gl.SCISSOR_TEST); throw new Error(`BUDGET ${Math.round(performance.now() - t0)} ms`); }
    }
    gl.disable(gl.SCISSOR_TEST);
    return { ms: performance.now() - t0, causticMs, glError: gl.getError() };
  }
  async function bytes(w, h, values, opt = {}) {
    const info = await paint('rgba8', w, h, values, opt.tile, opt.budgetMs);
    const px = new Uint8Array(w * h * 4);
    gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px);
    return { px, ...info };
  }
  async function floats(w, h, values, opt = {}) {
    if (!floatExt) return null;
    const info = await paint('rgba32f', w, h, values, opt.tile, opt.budgetMs);
    const px = new Float32Array(w * h * 4);
    gl.readPixels(0, 0, w, h, gl.RGBA, gl.FLOAT, px);
    return { px, ...info };
  }
  /** Draw straight to the visible canvas, for live pages. */
  function show(values) {
    const w = canvas.width, h = canvas.height, all = { ...values, uResolution: [w, h] };
    causticPass(all);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, w, h); gl.disable(gl.SCISSOR_TEST); gl.disable(gl.BLEND);
    gl.useProgram(main.p); gl.bindVertexArray(vao);
    bindReceiver(all);
    set(main, all);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
  const dbg = gl.getExtension('WEBGL_debug_renderer_info');
  const env = { renderer: dbg ? gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER), version: gl.getParameter(gl.VERSION), float: !!floatExt, floatLinear: !!linearExt };
  return { gl, load, bytes, floats, show, env, causticStats, program, set };
}

export function b64(u8) {
  let s = '';
  for (let i = 0; i < u8.length; i += 0x8000) s += String.fromCharCode.apply(null, u8.subarray(i, i + 0x8000));
  return btoa(s);
}

/** The window API the runner talks to. A page with other behavior (see test/) can offer the same API. */
export function install(canvas) {
  const host = createHost(canvas);
  let base = {};
  window.sk = {
    host,
    env: () => host.env,
    load(spec) { base = spec.uniforms || {}; return host.load(spec); },
    /** RGBA8 bytes, bottom row first, as base64. */
    async bytes({ w, h, uniforms = {}, tile, budgetMs }) {
      const r = await host.bytes(w, h, { ...base, ...uniforms }, { tile, budgetMs });
      return { data: b64(r.px), ms: r.ms, causticMs: r.causticMs, glError: r.glError };
    },
    /** Draw into RGBA32F and count what is not a number. */
    async finite({ w, h, uniforms = {}, tile, budgetMs }) {
      const r = await host.floats(w, h, { ...base, ...uniforms }, { tile, budgetMs });
      if (!r) return null;
      let nan = 0, inf = 0, min = Infinity, max = -Infinity;
      const where = [];
      for (let i = 0; i < r.px.length; i += 4) {
        let bad = 0;
        for (let c = 0; c < 3; c++) {
          const v = r.px[i + c];
          if (Number.isNaN(v)) bad |= 1; else if (!Number.isFinite(v)) bad |= 2; else { if (v < min) min = v; if (v > max) max = v; }
        }
        if (bad & 1) nan++; else if (bad & 2) inf++;
        if (bad && where.length < 4) where.push([(i / 4) % w, Math.floor(i / 4 / w)]);
      }
      return { nan, inf, min: Number.isFinite(min) ? min : null, max: Number.isFinite(max) ? max : null, where, ms: r.ms };
    },
    async floats({ w, h, uniforms = {}, tile, budgetMs }) {
      const r = await host.floats(w, h, { ...base, ...uniforms }, { tile, budgetMs });
      return r && { data: b64(new Uint8Array(r.px.buffer)), ms: r.ms };
    },
    caustic: () => host.causticStats(),
  };
  window.__ready = true;
}

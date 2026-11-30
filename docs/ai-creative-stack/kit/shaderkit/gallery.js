// The specimen cabinet: every study of GLSL Studies by Gokay Aydogan (MIT), with a live stage on demand.
// One file, three parts: assembly and renderer (also used by film/thumbs.mjs and the film), the worker
// that owns the only WebGL context, and the page. A shader that never ends can then be ended by
// ending the worker, and the page never blocks.

/* ---------- assembly: the same parts in the same order as lib/catalog.mjs ---------- */

export const HEAD = '#version 300 es\nprecision highp float;\nprecision highp int;\n';
const VERT = '#version 300 es\nvoid main() { vec2 p = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2)); gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0); }';
const RECEIVER = ['interfaces/examples/receiver.vert.glsl', 'interfaces/examples/receiver.frag.glsl'];

/** Upstream files a study needs, in order. */
export const filesOf = (s) => [...s.recipe, ...(s.collection === 'interfaces' ? RECEIVER : [])];

/** `text` is a Map of upstream path to source. Returns null for a module nobody can draw yet. */
export function assembleStudy(s, text, header = '') {
  const part = (f) => { if (!text.has(f)) throw new Error(`missing source ${f}`); return text.get(f); };
  if (s.kind === 'standalone') return { frag: part(s.recipe[0]).replace(/^(#version 300 es[^\n]*\n)/, (m) => m + header) };
  const body = s.recipe.map((f) => part(f).replace(/^#version[^\n]*\n/, '')).join('\n');
  const defines = (s.defines || []).map(([k, v]) => `#define ${k} ${v}\n`).join('');
  if (s.hostGlsl) return { frag: `${HEAD}${defines}${header}${body}\n${s.hostGlsl}\n` };
  if (s.kind !== 'scene' && s.hosted !== 'upstream') return null;
  const out = { frag: HEAD + defines + header + body };
  if (s.collection === 'interfaces') {
    const upTo = s.recipe.slice(0, 3).map(part).join('\n');
    out.caustic = { vert: `${HEAD}${upTo}\n${part(RECEIVER[0])}`, frag: HEAD + part(RECEIVER[1]), grid: 384, map: 256 };
  }
  return out;
}

/* ---------- renderer: state is only what the caller passes in ---------- */

const pause = (ms = 0) => new Promise((r) => setTimeout(r, ms));
export class Stopped extends Error {}

export class Stage {
  constructor(canvas) {
    this.canvas = canvas;
    const gl = this.gl = canvas.getContext('webgl2', { antialias: false, alpha: false, depth: false, stencil: false, preserveDrawingBuffer: true });
    if (!gl) throw new Error('WebGL2 is not available in this browser');
    this.parallel = gl.getExtension('KHR_parallel_shader_compile');
    this.float = gl.getExtension('EXT_color_buffer_float');
    this.vao = gl.createVertexArray();
    this.main = this.caustic = this.receiver = this.target = null;
  }

  async program(vert, frag) {
    const gl = this.gl, t0 = performance.now(), p = gl.createProgram();
    const made = [[gl.VERTEX_SHADER, vert], [gl.FRAGMENT_SHADER, frag]].map(([type, source]) => {
      const s = gl.createShader(type);
      gl.shaderSource(s, source); gl.compileShader(s); gl.attachShader(p, s);
      return s;
    });
    gl.linkProgram(p);
    while (this.parallel && !gl.getProgramParameter(p, this.parallel.COMPLETION_STATUS_KHR) && !gl.isContextLost()) await pause(8);
    const ok = gl.getProgramParameter(p, gl.LINK_STATUS);
    const log = ok ? '' : [...made.map((s) => gl.getShaderInfoLog(s)), gl.getProgramInfoLog(p)].filter(Boolean).join('\n');
    for (const s of made) gl.deleteShader(s);
    const uniforms = {};
    if (ok) for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) {
      const a = gl.getActiveUniform(p, i);
      uniforms[a.name.replace(/\[0\]$/, '')] = { type: a.type, loc: gl.getUniformLocation(p, a.name) };
    }
    return { p, ok, log, uniforms, ms: performance.now() - t0 };
  }

  set(prog, values) {
    const gl = this.gl;
    for (const [name, value] of Object.entries(values)) {
      const u = prog.uniforms[name];
      if (!u) continue;
      const v = (Array.isArray(value) ? value : [value]).map(Number);
      switch (u.type) {
        case gl.FLOAT: gl.uniform1fv(u.loc, v); break;
        case gl.FLOAT_VEC2: gl.uniform2fv(u.loc, v); break;
        case gl.FLOAT_VEC3: gl.uniform3fv(u.loc, v); break;
        case gl.FLOAT_VEC4: gl.uniform4fv(u.loc, v); break;
        case gl.UNSIGNED_INT: gl.uniform1uiv(u.loc, v); break;
        case gl.INT: case gl.BOOL: case gl.SAMPLER_2D: gl.uniform1iv(u.loc, v); break;
        default: throw new Error(`uniform ${name} has a type this stage does not set`);
      }
    }
  }

  async load({ frag, caustic }) {
    const gl = this.gl;
    for (const x of [this.main, this.caustic]) if (x) gl.deleteProgram(x.p);
    if (this.receiver) { gl.deleteFramebuffer(this.receiver.fbo); gl.deleteTexture(this.receiver.tex); }
    this.main = this.caustic = this.receiver = null;
    this.rate = null;
    this.main = await this.program(VERT, frag);
    if (!this.main.ok || !caustic || !this.float) return { ok: this.main.ok, log: this.main.log, ms: this.main.ms };
    const c = await this.program(caustic.vert, caustic.frag);
    if (!c.ok) return { ok: false, log: c.log, ms: c.ms };
    const n = caustic.map, tex = gl.createTexture(), fbo = gl.createFramebuffer();
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA16F, n, n, 0, gl.RGBA, gl.HALF_FLOAT, null);
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    gl.bindFramebuffer(gl.FRAMEBUFFER, fbo);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
    gl.bindTexture(gl.TEXTURE_2D, null);
    this.caustic = c;
    this.receiver = { tex, fbo, n, grid: caustic.grid, key: null };
    return { ok: true, log: '', ms: this.main.ms + c.ms };
  }

  /** Light packets for the glass and liquid scenes, in rows, so that no single call is long. */
  async causticPass(values, stopped) {
    if (!this.caustic) return;
    const { gl, receiver: r } = this, key = JSON.stringify([values.uTime, values.uLightAzimuth]);
    if (r.key === key) return;
    const px = new Float32Array(4), rows = 16;
    for (let y = 0; y < r.grid; y += rows) {
      gl.bindVertexArray(this.vao); gl.bindFramebuffer(gl.FRAMEBUFFER, r.fbo);
      gl.viewport(0, 0, r.n, r.n); gl.disable(gl.SCISSOR_TEST);
      if (!y) { gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT); }
      gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE);
      gl.useProgram(this.caustic.p);
      this.set(this.caustic, { ...values, uGrid: r.grid, uMapSize: r.n });
      gl.drawArrays(gl.POINTS, y * r.grid, Math.min(rows, r.grid - y) * r.grid);
      gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.FLOAT, px);
      gl.disable(gl.BLEND);
      if (stopped?.()) throw new Stopped();
      await pause();
    }
    r.key = key;
  }

  frame(w, h) {
    const gl = this.gl;
    if (this.target?.w === w && this.target.h === h) return this.target;
    if (this.target) { gl.deleteFramebuffer(this.target.fbo); gl.deleteTexture(this.target.tex); }
    const tex = gl.createTexture(), fbo = gl.createFramebuffer();
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
    gl.bindFramebuffer(gl.FRAMEBUFFER, fbo);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
    gl.bindTexture(gl.TEXTURE_2D, null);    // an unset sampler reads unit 0: never let it read the target
    return (this.target = { tex, fbo, w, h });
  }

  /** Draw in scissored tiles that adapt to the speed of the shader. Tiles start on even pixels. */
  async paint(values, w, h, { tileMs = 60, first = 32, onTile, stopped } = {}) {
    const gl = this.gl, t0 = performance.now(), all = { ...values, uResolution: [w, h] };
    await this.causticPass(all, stopped);
    const t = this.frame(w, h), one = new Uint8Array(4);
    const side = () => (this.rate ? Math.max(16, Math.min(2048, 2 * Math.round(Math.sqrt(tileMs / this.rate) / 2))) : first);
    let done = 0;
    for (let y = 0; y < h;) {
      const th = Math.min(side(), h - y);
      for (let x = 0; x < w;) {
        const tw = Math.min(Math.max(16, 2 * Math.round(side() ** 2 / th / 2)), w - x), at = performance.now();
        gl.bindFramebuffer(gl.FRAMEBUFFER, t.fbo); gl.viewport(0, 0, w, h); gl.disable(gl.BLEND);
        gl.useProgram(this.main.p); gl.bindVertexArray(this.vao);
        if (this.receiver) { gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.receiver.tex); all.uReceiver = 0; all.uHasReceiver = 1; }
        this.set(this.main, all);
        gl.enable(gl.SCISSOR_TEST); gl.scissor(x, y, tw, th);
        gl.drawArrays(gl.TRIANGLES, 0, 3);
        gl.readPixels(x, y, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, one);
        gl.disable(gl.SCISSOR_TEST);
        if (this.receiver) gl.bindTexture(gl.TEXTURE_2D, null);
        const ms = performance.now() - at, rate = Math.max(ms, 0.05) / (tw * th);
        this.rate = this.rate ? 0.6 * this.rate + 0.4 * rate : rate;
        x += tw; done += tw * th;
        onTile?.(done / (w * h));
        if (stopped?.()) throw new Stopped();
        if (ms > 8) await pause();
      }
      y += th;
    }
    return { ms: performance.now() - t0 };
  }

  /** Copy the painted frame to the canvas. */
  present() {
    const { gl, target: t, canvas } = this;
    if (canvas.width !== t.w || canvas.height !== t.h) { canvas.width = t.w; canvas.height = t.h; }
    gl.bindFramebuffer(gl.READ_FRAMEBUFFER, t.fbo); gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, null);
    gl.blitFramebuffer(0, 0, t.w, t.h, 0, 0, t.w, t.h, gl.COLOR_BUFFER_BIT, gl.NEAREST);
  }

  /** RGBA bytes of the painted frame, top row first. */
  pixels() {
    const { gl, target: t } = this, px = new Uint8Array(t.w * t.h * 4), out = new Uint8ClampedArray(px.length), row = t.w * 4;
    gl.bindFramebuffer(gl.FRAMEBUFFER, t.fbo);
    gl.readPixels(0, 0, t.w, t.h, gl.RGBA, gl.UNSIGNED_BYTE, px);
    for (let y = 0; y < t.h; y++) out.set(px.subarray(y * row, (y + 1) * row), (t.h - 1 - y) * row);
    for (let i = 3; i < out.length; i += 4) out[i] = 255;
    return out;
  }
}

/* ---------- worker: owns the only WebGL context ---------- */

const inWorker = typeof document === 'undefined' && typeof self !== 'undefined' && self.name === 'cabinet-stage';
if (inWorker) {
  let stage = null, next = null, busy = false;
  const post = (m, t) => self.postMessage(m, t || []);
  const draw = async () => {
    busy = true;
    while (next) {
      const job = next; next = null;
      for (const scale of job.scales) {
        const w = Math.max(8, 2 * Math.round(job.w * scale / 2)), h = Math.max(8, 2 * Math.round(job.h * scale / 2));
        try {
          let beat = 0;
          const { ms } = await stage.paint(job.values, w, h, {
            stopped: () => next !== null,
            onTile: (done) => { if (performance.now() - beat > 60) { beat = performance.now(); post({ type: 'tile', seq: job.seq, done, scale }); } },
          });
          stage.present();
          const bitmap = stage.canvas.transferToImageBitmap();
          post({ type: 'frame', seq: job.seq, bitmap, ms, w, h, scale }, [bitmap]);
        } catch (e) {
          if (e instanceof Stopped) break;
          post({ type: 'error', message: e.message });
        }
        await pause();
        if (next) break;
      }
    }
    busy = false;
  };
  self.onmessage = async ({ data }) => {
    try {
      if (data.type === 'load') {
        stage = stage || new Stage(new OffscreenCanvas(8, 8));
        post({ type: 'loaded', ...(await stage.load(data.spec)) });
      } else if (data.type === 'draw') {
        next = data;
        if (!busy) draw();
      }
    } catch (e) { post({ type: 'error', message: e.message }); }
  };
}

/* ---------- the list: index.json, or PIN.json and the sources when there is no usable index ---------- */

const here = (p) => new URL(p, import.meta.url);
const UP = '../../library/glsl-studies/upstream/';
const TITLES = {
  animal: 'Animal surface structures', ceramics: 'Fired ceramics, glazes and glass', construction: 'Construction, joinery and masonry', deformation: 'Local deformation',
  fibres: 'Fibres', fur: 'Fur', ice: 'Snow and ice formations', interfaces: 'Glass and liquid interfaces', leaves: 'Leaves', liquids: 'Liquid behavior and water surfaces',
  materials: 'Materials', mechanical: 'Mechanical parts', minerals: 'Minerals and crystals', optics: 'Optical components', plants: 'Plant structures',
  print: 'Paper, pigment and print', sculpt: 'Sculpt', skin: 'Biological skin and soft tissue', terrain: 'Terrain', textiles: 'Textiles', volumes: 'Volumes', wear: 'Wear, deposits and ageing',
};
const KIND = { standalone: 'standalone picture', scene: 'scene module', module: 'function module' };

export const validIndex = (d) => Array.isArray(d?.list) && d.list.length > 0 && d.list.every((s) =>
  typeof s.id === 'string' && typeof s.collection === 'string' && typeof s.title === 'string' && typeof s.file === 'string'
  && s.kind in KIND && Array.isArray(s.recipe) && Array.isArray(s.uniforms) && Array.isArray(s.notices));

export function parseUniforms(source) {
  const out = [];
  for (const m of source.matchAll(/^[ \t]*uniform\s+(?:(?:highp|mediump|lowp)\s+)?(\w+)\s+([^;]+);/gm)) for (const n of m[2].split(',')) out.push({ type: m[1], name: n.trim() });
  return out;
}

/** The list without an index. Notices are null, which the page shows as unknown, never as none. */
export function listFromPin(pin) {
  const list = [];
  for (const file of Object.keys(pin.files).sort()) {
    const m = file.match(/^([a-z]+)\/lib\/(\d\d)_(.+)\.glsl$/);
    if (!m || m[2] === '00') continue;
    const [, collection, n, stem] = m, k = Number(n), lib = `${collection}/lib/00_common.glsl`;
    const kind = collection === 'volumes' || collection === 'interfaces' ? 'scene' : collection === 'sculpt' || collection === 'materials' ? 'module' : 'standalone';
    const recipe = collection === 'volumes' ? (k <= 20 ? [lib, file, `volumes/examples/${k <= 10 ? 'render' : 'components'}.glsl`] : [lib, 'volumes/examples/experiment_common.glsl', file, 'volumes/examples/experiment_render.glsl'])
      : collection === 'interfaces' ? [lib, file, 'interfaces/examples/transport.glsl', 'interfaces/examples/render.glsl'] : [file];
    list.push({ id: `${collection}/${n}_${stem}`, collection, title: stem.replace(/_/g, ' '), file, kind, recipe: recipe.filter((f) => f in pin.files), uniforms: null, defaults: null, notices: null,
      hosted: kind === 'standalone' ? 'study' : kind === 'scene' ? 'upstream' : null, credit: `credit.md#shader-${collection}-lib-${n}-${stem.replace(/_/g, '-')}`, lines: null });
  }
  return list;
}

const getJSON = async (p) => { const r = await fetch(here(p), { cache: 'no-cache' }); if (!r.ok) throw new Error(`${p}: ${r.status}`); return r.json(); };
const texts = new Map();
const getText = (p) => {
  if (!texts.has(p)) texts.set(p, fetch(here(p)).then((r) => { if (!r.ok) throw new Error(`${p.split('/').pop()}: ${r.status}`); return r.text(); }).catch((e) => { texts.delete(p); throw e; }));
  return texts.get(p);
};

/* ---------- documents: upstream text is data, shown as text and never as markup ---------- */

const slug = (t) => t.toLowerCase().replace(/[^\p{L}\p{N}\- ]/gu, '').replace(/ /g, '-');

/** A heading's own text and, when it has no license block, the block of the section around it. */
export function section(md, anchor) {
  const heads = [...md.matchAll(/^(#{2,4}) (.+)$/gm)].map((m) => ({ level: m[1].length, title: m[2], at: m.index, body: m.index + m[0].length }));
  const i = heads.findIndex((h) => slug(h.title) === anchor);
  if (i < 0) return null;
  const end = (k) => heads.slice(k + 1).find((h) => h.level <= heads[k].level)?.at ?? md.length;
  const raw = md.slice(heads[i].body, heads[i + 1]?.at ?? md.length);
  let block = raw.match(/```text\n([\s\S]*?)```/)?.[1];
  for (let k = i; !block && k >= 0; k--) if (heads[k].level === 2) { block = md.slice(heads[k].body, end(k)).match(/```text\n([\s\S]*?)```/)?.[1]; break; }
  return { title: heads[i].title, text: raw.replace(/```text[\s\S]*?```/g, '').trim(), block: block || null };
}

const el = (tag, props = {}, ...kids) => {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v === undefined || v === null || v === false) continue;
    if (k === 'class') n.className = v; else if (k === 'data') Object.assign(n.dataset, v); else if (k === 'style') n.style.cssText = v;
    else if (k.startsWith('on')) n.addEventListener(k.slice(2), v); else if (k in n) n[k] = v; else n.setAttribute(k, v);
  }
  n.append(...kids.flat().filter((x) => x !== null && x !== undefined && x !== false));
  return n;
};

/** Bold, code and web links of one line of Markdown, as nodes. */
function inline(line) {
  const out = [];
  let at = 0;
  for (const m of line.matchAll(/\*\*([^*]+)\*\*|`([^`]+)`|\[([^\]]+)\]\(([^)\s]+)\)/g)) {
    out.push(line.slice(at, m.index));
    if (m[1]) out.push(el('strong', {}, m[1]));
    else if (m[2]) out.push(el('code', { class: 'typed' }, m[2]));
    else if (/^https?:\/\//.test(m[4])) out.push(el('a', { href: m[4], rel: 'noopener noreferrer' }, m[3].replace(/[`*]/g, '')));
    else out.push(m[3].replace(/[`*]/g, ''));
    at = m.index + m[0].length;
  }
  out.push(line.slice(at));
  return out.filter((x) => x !== '');
}

export function headerOf(s, doc) {
  const plain = String(doc.copyright || 'Copyright (c) 2026 Gokay Aydogan').normalize('NFD').replace(/[^\x20-\x7e]/g, '');
  const notices = s.notices === null ? ['// Third-party notices: unknown, read THIRD_PARTY_NOTICES.md.'] : s.notices.length
    ? ['// Third-party notices that apply (THIRD_PARTY_NOTICES.md):', ...s.notices.map((k) => `//   ${doc.notices?.[k]?.title || k}`)] : ['// No third-party notice applies by upstream list or by code pattern.'];
  return [`// Study ${s.id} from GLSL Studies by Gokay Aydogan, ${doc.repository || doc.source || 'https://github.com/gokayfem/glsl-studies'}`, `// Commit ${doc.commit}. MIT License. ${plain}`,
    '// Keep the MIT license text (LICENSE) and the notices below with any copy.', s.credit ? `// Credits: ${s.credit}` : '// Credits: upstream has no per-file credit entry for this study.',
    ...notices, `// Assembled by kit/shaderkit from: ${s.recipe.join(', ')}`].join('\n') + '\n';
}

/* ---------- controls: only what the study declares ---------- */

const TAU = Math.PI * 2;
const KNOBS = {
  uTime: ['Time', 'time', 0, 20, 0.02], uOpen: ['Open', 'time', 0, 1, 0.01], uDilation: ['Pupil dilation', 'time', 0, 1, 0.01], uPressure: ['Pressure', 'time', -1, 1, 0.01],
  uTide: ['Tide', 'time', -1, 1, 0.01], uDew: ['Dew', 'time', 0, 1, 0.01], uWindStrength: ['Wind', 'time', 0, 1, 0.01],
  uSlide: ['Slide sideways, meters', 'camera', -40, 40, 0.5], uCamFov: ['Field of view, degrees', 'camera', 12, 70, 1], uOrbit: ['Turn the camera', 'camera', -3.14, 3.14, 0.02],
  uLightAzimuth: ['Light around', 'light', -3.14, 3.14, 0.02], uInternalLight: ['Inner light', 'light', 0, 2, 0.01], uExposure: ['Exposure', 'light', 0.25, 3, 0.05],
  uDensity: ['Density', 'look', 0.35, 2, 0.01], uLength: ['Length', 'look', 0.35, 2, 0.01], uModeParam: ['Variation', 'look', 0, 1, 0.01], uSeed: ['Seed', 'look', 0, 20, 1],
};
const CHOICES = { uLightMode: ['Light', 'light', 4], uLightPreset: ['Light', 'light', 5], uLight: ['Light', 'light', 3], uCamMode: ['View', 'camera', 2], uView: ['View', 'camera', 3],
  uColorMode: ['Color', 'look', 3], uDebugMode: ['Diagnostic picture', 'look', 4], uDebug: ['Diagnostic picture', 'look', 3] };
const CHECKS = { uReference: ['Finer reference sampling, slower', 'look'], uFastReflection: ['Fast reflection', 'look'] };
const GROUPS = { time: 'Time and state', camera: 'Camera', light: 'Light', look: 'Look and diagnostics' };
const has = (s, n) => !!s.uniforms?.some((u) => u.name === n);
export const CONTROL = {
  time: (s) => has(s, 'uTime'), open: (s) => has(s, 'uOpen'), wind: (s) => has(s, 'uWindStrength'),
  camera: (s) => ['uCamPos', 'uCamMode', 'uView', 'uOrbit'].some((n) => has(s, n)), light: (s) => ['uLightMode', 'uLightPreset', 'uLight', 'uLightDir', 'uLightAzimuth'].some((n) => has(s, n)),
};

/** The range of a choice and the names its author gave, read from the source. */
export function choicesFor(name, source, fallback) {
  const seen = [...source.matchAll(new RegExp(`\\b${name}\\s*==\\s*(\\d)`, 'g'))].map((m) => Number(m[1]));
  const line = source.split('\n').find((l) => l.includes('//') && new RegExp(`\\b${name}\\b.*\\b0\\s*=\\s*[A-Za-z]`).test(l));
  const names = {};
  if (line) for (const m of line.slice(line.search(new RegExp(`\\b${name}\\b`))).matchAll(/(\d)\s*=\s*([A-Za-z][^,()0-9]*)/g)) if (!(m[1] in names)) names[m[1]] = m[2].trim();
  const top = Math.max(0, ...seen, ...Object.keys(names).map(Number), seen.length || line ? 0 : fallback - 1);
  return Array.from({ length: top + 1 }, (_, i) => ({ value: i, name: names[i] || (i ? `Setting ${i}` : 'Default') }));
}

/** 0 to 1, unless the study reads uOpen on both sides of zero. */
export const openRange = (source) => (/sat\(\s*uOpen|clamp\(\s*uOpen\s*,\s*0|uOpen \(0\.\.1\)/.test(source) ? [0, 1] : [-1, 1]);

/** A camera to orbit: what the study is given, else the fallback written in its source, else null. */
export function orbitBase(s, source) {
  const vec = (m) => (m ? m[1].split(',').map(Number) : null);
  const d = s.defaults || {}, given = d.uCamPos && d.uCamPos.some((v) => v);
  const pos = given ? d.uCamPos : vec(source.match(/uCamPos\s*:\s*vec3\(([^)]+)\)/));
  const target = given ? d.uCamTarget || [0, 0, 0] : vec(source.match(/uCamTarget\s*:\s*vec3\(([^)]+)\)/)) || [0, 0, 0];
  return pos && pos.every(Number.isFinite) && target.every(Number.isFinite) ? { pos, target } : null;
}
export function orbit(base, yaw, pitch, dist) {
  const d = base.pos.map((v, i) => v - base.target[i]), r = Math.hypot(...d), az = Math.atan2(d[0], d[2]) + yaw;
  const up = Math.max(-1.5, Math.min(1.5, Math.asin(d[1] / r) + pitch)), R = r * dist;
  return [R * Math.cos(up) * Math.sin(az), R * Math.sin(up), R * Math.cos(up) * Math.cos(az)].map((v, i) => v + base.target[i]);
}

/* ---------- the page ---------- */

if (typeof document !== 'undefined' && document.getElementById('trays')) cabinet();

function cabinet() {
  const $ = (id) => document.getElementById(id);
  const params = new URLSearchParams(location.search);
  const LIMIT = { compile: Number(params.get('compile') || 30000), tile: Number(params.get('tile') || 8000), still: Number(params.get('still') || 15000) };
  const calm = matchMedia('(prefers-reduced-motion: reduce)');
  const state = { q: '', drawer: '', kind: '', control: '', order: 'drawer' };
  let doc = { list: [], notices: {} }, thumbs = {}, hostInfo = {}, byId = new Map(), tiles = new Map(), current = null;
  const info = window.__cabinet = { get doc() { return doc; }, get visible() { return shown().map((t) => t.dataset.id); }, contexts: 0, live: 0, source: null, frames: 0, settled: 0 };

  const code = (s) => `${s.collection.slice(0, 2).toUpperCase()} ${s.id.split('/')[1].slice(0, 2)}`;
  const drawable = (s) => (s.kind === 'module' && s.hosted !== 'upstream' ? !!hostInfo[s.id]?.files : !!s.hosted);
  const noticeWords = (s) => (s.notices === null ? 'notices unknown' : s.notices.length === 1 ? '1 third-party notice' : s.notices.length ? `${s.notices.length} third-party notices` : 'no third-party notice');

  /* --- loading --- */
  async function load() {
    try { const t = await getJSON('out/thumbs/thumbs.json'); thumbs = t.list || {}; hostInfo = t.hosts || {}; } catch { thumbs = {}; }
    for (let i = 0; i < 5; i++) {
      let d = null;
      try { d = await getJSON('out/index.json'); } catch { /* not there yet */ }
      if (validIndex(d)) return use(d, '');
      $('count').textContent = `Waiting for out/index.json, try ${i + 1} of 5.`;
      await pause(Number(params.get('retry') || 900));
    }
    let pin = null;
    try { pin = await getJSON('../../library/glsl-studies/PIN.json'); } catch { /* below */ }
    if (!pin) {
      $('count').textContent = 'The library cannot be read.';
      $('warn').hidden = false;
      $('warn').textContent = location.protocol === 'file:' ? 'A browser does not let a page read the files next to it. Serve the catalogue root over HTTP, for example with python -m http.server, and open kit/shaderkit/gallery.html there.' : 'Serve the catalogue root, so that library/glsl-studies is next to kit.';
      window.__ready = true;
      return;
    }
    use({ repository: pin.repository, commit: pin.commit, license: pin.license, copyright: pin.copyright, notices: {}, list: listFromPin(pin) },
      'out/index.json is missing or cannot be read. This list comes from PIN.json. Which notices apply is unknown until the index is back. Run: node shaderkit.mjs index');
    const again = setInterval(async () => { try { const d = await getJSON('out/index.json'); if (validIndex(d)) { clearInterval(again); use(d, ''); } } catch { /* still missing */ } }, 5000);
  }

  function use(d, warning) {
    doc = d;
    byId = new Map(d.list.map((s) => [s.id, s]));
    for (const s of d.list) { const h = hostInfo[s.id]; if (h?.files && s.kind === 'module') { s.uniforms = h.uniforms || s.uniforms; s.defaults = { ...s.defaults, ...h.defaults }; } }
    $('commit').textContent = String(d.commit).slice(0, 7);
    $('warn').hidden = !warning;
    $('warn').textContent = warning;
    build();
    apply();
    route();
    window.__ready = true;
  }

  /* --- drawers and slides --- */
  const rgb = ([L, a, b]) => {
    const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3, m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3, s = (L - 0.0894841775 * a - 1.291485548 * b) ** 3;
    const f = (v) => Math.round(255 * Math.max(0, Math.min(1, v <= 0.0031308 ? 12.92 * v : 1.055 * v ** (1 / 2.4) - 0.055)));
    return `rgb(${f(4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s)} ${f(-1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s)} ${f(-0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s)})`;
  };
  const colorOf = (s) => { const t = thumbs[s.id]?.lab; return t ? { h: (Math.atan2(t[2], t[1]) + TAU) % TAU, c: Math.hypot(t[1], t[2]), l: t[0] } : { h: 9, c: 0, l: -1 }; };

  function build() {
    const groups = new Map();
    for (const s of doc.list) groups.set(s.collection, [...(groups.get(s.collection) || []), s]);
    const edge = (list) => {
      const c = list.map((s) => thumbs[s.id]?.lab).filter(Boolean).sort((a, b) => Math.atan2(a[2], a[1]) - Math.atan2(b[2], b[1])).map(rgb);
      return c.length ? `linear-gradient(90deg, ${c.map((x, i) => `${x} ${(100 * i) / c.length}% ${(100 * (i + 1)) / c.length}%`).join(', ')})` : 'none';
    };
    const front = (key, label, n, list) => el('li', {}, el('button', { type: 'button', data: { drawer: key }, 'aria-pressed': 'false', style: `--n:${key ? n : 8}`, onclick: () => { state.drawer = state.drawer === key ? '' : key; sync(); apply(); } },
      el('span', {}, label), el('b', {}, String(n)), el('span', { class: 'edge', 'aria-hidden': 'true', style: `background:${edge(list)}` })));
    $('drawers').replaceChildren(front('', 'all drawers', doc.list.length, []), ...[...groups].map(([k, list]) => front(k, k, list.length, list)));
    $('drawer').replaceChildren(el('option', { value: '' }, 'All drawers'), ...[...groups].map(([k, list]) => el('option', { value: k }, `${TITLES[k] || k} (${list.length})`)));
    const kinds = {};
    for (const s of doc.list) kinds[s.kind] = (kinds[s.kind] || 0) + 1;
    $('kind').replaceChildren(el('option', { value: '' }, 'All kinds'), ...Object.keys(KIND).filter((k) => kinds[k]).map((k) => el('option', { value: k }, `${KIND[k]} (${kinds[k]})`)));
    tiles = new Map(doc.list.map((s) => [s.id, tile(s)]));
    sync();
  }

  function tile(s) {
    const t = thumbs[s.id];
    const picture = t?.file ? el('img', { src: here(`out/thumbs/${t.file}`).href, alt: '', width: 176, height: 132, loading: 'lazy', decoding: 'async' })
      : el('span', { class: 'none', 'aria-hidden': 'true' }, el('b', {}, s.title), el('small', {}, s.kind === 'module' ? 'module, no host' : 'not drawn yet'));
    const b = el('button', { type: 'button', class: 'slide', tabIndex: -1, data: { id: s.id, kind: s.kind }, onclick: () => open(s.id) },
      picture,
      el('span', { class: 'tag' }, el('i', { 'aria-hidden': 'true' }), code(s), el('span', { class: 'paper', 'aria-hidden': 'true' }, (s.notices || []).map(() => el('u')))),
      el('span', { class: 'name' }, s.title));
    b.setAttribute('aria-label', `${s.title}, ${code(s)}, ${KIND[s.kind]}, ${noticeWords(s)}`);
    b.addEventListener('focus', () => { setCurrent(b); say(s); });
    b.addEventListener('pointerenter', () => say(s));
    return b;
  }
  const say = (s) => { $('under').textContent = `${code(s)}  ${s.title}, ${KIND[s.kind]}, ${noticeWords(s)}`; };
  const shown = () => [...$('trays').querySelectorAll('.slide')];
  function setCurrent(b) { if (current) current.tabIndex = -1; current = b; if (b) b.tabIndex = 0; }

  function matches(s) {
    if (state.drawer && s.collection !== state.drawer) return false;
    if (state.kind && s.kind !== state.kind) return false;
    if (state.control && !CONTROL[state.control](s)) return false;
    const words = state.q.toLowerCase().split(/\s+/).filter(Boolean);
    if (!words.length) return true;
    const hay = `${s.id.replace(/_/g, ' ')} ${code(s)} ${TITLES[s.collection] || ''} ${KIND[s.kind]} ${(s.uniforms || []).map((u) => u.name).join(' ')} ${(s.notices || []).map((k) => doc.notices?.[k]?.title || k).join(' ')}`.toLowerCase();
    return words.every((w) => hay.includes(w));
  }

  function apply() {
    const list = doc.list.filter(matches), trays = [];
    const tray = (title, items) => trays.push(el('section', { class: 'tray' }, el('h2', {}, title, el('span', {}, `${items.length} ${items.length === 1 ? 'slide' : 'slides'}`)), el('div', { class: 'slots' }, items.map((s) => tiles.get(s.id)))));
    if (state.order === 'drawer') {
      const groups = new Map();
      for (const s of list) groups.set(s.collection, [...(groups.get(s.collection) || []), s]);
      for (const [k, items] of groups) tray(TITLES[k] || k, items);
    } else if (state.order === 'color') {
      const c = new Map(list.map((s) => [s.id, colorOf(s)])), by = (f) => (a, b) => f(c.get(a.id)) - f(c.get(b.id));
      const colored = list.filter((s) => c.get(s.id).c >= 0.03).sort(by((x) => Math.floor(x.h / 0.35) * 10 + x.l));
      const gray = list.filter((s) => c.get(s.id).c < 0.03 && c.get(s.id).l >= 0).sort(by((x) => x.l)), none = list.filter((s) => c.get(s.id).l < 0);
      if (colored.length) tray('By hue, dark to light in each', colored);
      if (gray.length) tray('Near gray, dark to light', gray);
      if (none.length) tray('Without a picture', none);
    } else if (list.length) tray('From the shortest source to the longest', [...list].sort((a, b) => (a.lines || 0) - (b.lines || 0)));
    $('trays').className = state.order === 'color' ? 'compact' : '';
    $('trays').replaceChildren(...trays);
    $('count').textContent = list.length === doc.list.length ? `${list.length} studies in ${new Set(list.map((s) => s.collection)).size} drawers.` : list.length ? `${list.length} of ${doc.list.length} studies.` : 'No study matches. Clear the search to see all of them.';
    const first = shown();
    setCurrent(current && first.includes(current) ? current : first[0] || null);
  }
  function sync() {
    for (const k of ['drawer', 'kind', 'control', 'order']) $(k).value = state[k];
    for (const b of $('drawers').querySelectorAll('button')) b.setAttribute('aria-pressed', String(b.dataset.drawer === state.drawer));
  }

  $('finder').addEventListener('submit', (e) => e.preventDefault());
  $('q').addEventListener('input', () => { state.q = $('q').value; apply(); });
  for (const k of ['drawer', 'kind', 'control', 'order']) $(k).addEventListener('change', () => { state[k] = $(k).value; sync(); apply(); });
  $('finder').addEventListener('reset', (e) => { e.preventDefault(); Object.assign(state, { q: '', drawer: '', kind: '', control: '', order: 'drawer' }); $('q').value = ''; sync(); apply(); });
  $('door').addEventListener('click', () => { const o = document.querySelector('.cabinet').classList.toggle('open'); $('door').setAttribute('aria-expanded', String(o)); $('door').textContent = o ? 'Close the cabinet' : 'Open the cabinet'; });
  const dark = () => (document.documentElement.dataset.theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light')) === 'dark';
  const themeWord = () => { $('theme').textContent = dark() ? 'Switch to day' : 'Switch to night'; };
  $('theme').addEventListener('click', () => { const t = dark() ? 'light' : 'dark'; document.documentElement.dataset.theme = t; try { localStorage.setItem('cabinet-theme', t); } catch { /* storage may be blocked */ } themeWord(); });
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', themeWord);
  themeWord();

  /* --- keyboard walk: one tab stop, arrows move between slides --- */
  const WALK = new Set(['ArrowRight', 'ArrowLeft', 'ArrowDown', 'ArrowUp', 'Home', 'End', 'PageDown', 'PageUp']);
  $('trays').addEventListener('keydown', (e) => {
    const all = shown(), i = all.indexOf(document.activeElement);
    if (i < 0 || !WALK.has(e.key) || e.altKey || e.ctrlKey || e.metaKey) return;
    e.preventDefault();
    const box = all[i].getBoundingClientRect(), x = box.left + box.width / 2;
    const row = (dir) => {
      let best = null, bestY = null, bestX = Infinity;
      for (let k = i + dir; k >= 0 && k < all.length; k += dir) {
        const r = all[k].getBoundingClientRect();
        if (Math.abs(r.top - box.top) < 2) continue;
        if (bestY === null) bestY = r.top;
        if (Math.abs(r.top - bestY) > 2) break;
        const d = Math.abs(r.left + r.width / 2 - x);
        if (d < bestX) { bestX = d; best = all[k]; }
      }
      return best;
    };
    const trays = [...document.querySelectorAll('.tray')], t = trays.indexOf(all[i].closest('.tray'));
    const to = { ArrowRight: () => all[i + 1], ArrowLeft: () => all[i - 1], ArrowDown: () => row(1), ArrowUp: () => row(-1), Home: () => all[0], End: () => all.at(-1), PageDown: () => trays[t + 1]?.querySelector('.slide'), PageUp: () => trays[t - 1]?.querySelector('.slide') }[e.key]();
    if (to) { to.focus({ preventScroll: true }); to.scrollIntoView({ block: 'nearest' }); }
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === '/' && !$('bench').open && !/^(INPUT|SELECT|TEXTAREA)$/.test(document.activeElement?.tagName)) { e.preventDefault(); $('q').focus(); }
  });

  /* --- the bench --- */
  let study = null, live = null, values = {}, knobs = {}, source = '', from = null;

  function route() { const id = decodeURIComponent(location.hash.slice(2)); if (byId.has(id) && study?.id !== id) open(id); }
  addEventListener('hashchange', route);

  async function open(id) {
    stop();
    const s = study = byId.get(id);
    if (!$('bench').open) { from = tiles.get(id); $('bench').showModal(); }
    history.replaceState(null, '', `#/${id}`);
    $('bench').scrollTop = 0;
    $('bench-acc').textContent = `${code(s)}, ${TITLES[s.collection] || s.collection}, ${KIND[s.kind]}${s.lines ? `, ${s.lines} lines` : ''}`;
    $('bench-title').textContent = s.title;
    const t = thumbs[id], ok = drawable(s);
    $('poster').hidden = !t?.file; $('live').hidden = true; $('progress').hidden = true;
    if (t?.file) { $('poster').src = here(`out/thumbs/${t.file}`).href; $('poster').alt = `Thumbnail of ${s.title}`; } else $('poster').removeAttribute('src');
    $('blank').hidden = !!t?.file;
    $('blank').replaceChildren(el('b', {}, s.title), ok ? 'No thumbnail yet. The stage can still draw it.' : 'A function module: code that a host calls. It draws nothing by itself and this kit has no host for it yet. Its source and notices are here to read.');
    $('run').hidden = !ok; $('play').hidden = true; $('full').hidden = true; $('knobs').replaceChildren();
    tell(ok ? `The light is out. ${s.hosted === 'study' ? 'The author wrote the whole picture.' : s.hosted === 'upstream' ? 'The author wrote the scene and its renderer.' : 'The module is the author’s. The host that shows it is this kit’s.'}` : 'This module compiles and has no picture, because it has no host.');
    $('bench-title').focus();
    values = {}; knobs = {}; source = '';
    slips(s);
    let text = null;
    try { text = await sources(s); } catch (e) { return tell(`The source cannot be read: ${e.message}`, true); }
    if (study !== s) return;
    source = s.recipe.map((f) => text.get(f)).join('\n');
    if (!s.uniforms) { s.uniforms = parseUniforms(source); s.defaults = s.collection === 'fibres' ? { uLightMask: 7, uCamPos: [0.15, 0.25, 2.4], uCamTarget: [0, 0, 0], uCamFov: 35 } : s.collection === 'volumes' ? { uTime: 1.4 } : {}; }
    values = { ...s.defaults };
    if (ok) controls(s);
    info.opened = id;
  }

  async function sources(s) {
    const files = filesOf(s), got = await Promise.all(files.map((f) => getText(UP + f)));
    return new Map(files.map((f, i) => [f, got[i].replace(/\r\n/g, '\n')]));
  }
  async function spec(s) {
    const text = await sources(s), h = hostInfo[s.id];
    let use = s;
    if (s.kind === 'module' && s.hosted !== 'upstream' && h?.files) {
      const parts = await Promise.all(h.files.map(getText));
      use = { ...s, hostGlsl: parts.map((t) => t.replace(/\r\n/g, '\n')).join('\n'), recipe: h.recipe || s.recipe, defines: h.defines || s.defines };
      for (const f of use.recipe) if (!text.has(f)) text.set(f, (await getText(UP + f)).replace(/\r\n/g, '\n'));
    }
    const a = assembleStudy(use, text, headerOf(use, doc));
    info.source = a?.frag || null;
    return a;
  }
  function tell(words, bad = false) { $('say').textContent = words; $('say').className = bad ? 'say bad' : 'say'; }

  /* --- slips: license, notices, credit, file --- */
  async function slips(s) {
    const list = [];
    const slip = (kind, title, ...kids) => el('section', { class: 'slip', data: { slip: kind } }, el('h3', {}, title), ...kids);
    list.push(slip('license', 'MIT License', el('p', {}, doc.copyright || 'Copyright (c) 2026 Gökay Aydoğan'), el('p', { class: 'how' }, 'The license text and the notices below must travel with every copy.'),
      folded('Full license text', async (d) => d.append(el('pre', {}, await getText(`${UP}LICENSE`))))));
    if (s.notices === null) list.push(slip('unknown', 'Notices unknown', el('p', {}, 'The index is not there. Read THIRD_PARTY_NOTICES.md before you copy this study.')));
    else if (!s.notices.length) list.push(slip('none', 'No third-party notice', el('p', {}, 'None by the upstream list and none found by code pattern.')));
    for (const k of s.notices || []) {
      const n = doc.notices?.[k], found = s.noticesFoundInCode?.includes(k), listed = s.noticesListedUpstream?.includes(k);
      const one = slip('notice', n?.title || k,
        el('p', { class: 'how' }, found && listed ? 'Listed upstream and found in the code.' : found ? 'Found in the code, not on the upstream list.' : listed ? 'On the upstream list. The code pattern was not found.' : 'Named by the index.'),
        folded('Notice text', async (d) => {
          const part = n?.anchor ? section(await getText(`${UP}THIRD_PARTY_NOTICES.md`), n.anchor.split('#')[1]) : null;
          if (!part) return d.append(el('p', {}, 'The section was not found in THIRD_PARTY_NOTICES.md.'));
          d.append(...part.text.split(/\n{2,}/).filter(Boolean).slice(0, 3).map((p) => el('p', {}, inline(p))));
          if (part.block) d.append(el('pre', {}, part.block));
        }));
      one.dataset.notice = k;
      list.push(one);
    }
    const credit = slip('credit', 'Credits', el('p', {}, 'Reading credit.md.'));
    const note = el('p', { class: 'how', data: { hash: '' } }, 'Comparing with PIN.json.');
    const file = slip('file', 'Source', el('ul', { class: 'typed' }, s.recipe.map((f) => el('li', {}, f))), note,
      folded('Read the source', async (d) => d.append(el('pre', { class: 'code', tabIndex: 0 }, (await getText(UP + s.file))))));
    $('slips').replaceChildren(...list, credit, file);
    if (!s.credit) credit.lastChild.textContent = 'Upstream has no per-file credit entry for this study.';
    else getText(`${UP}credit.md`).then((md) => {
      const at = md.indexOf(`#### Shader \`${s.credit.split('#shader-')[1]}\``);
      const lines = at < 0 ? [] : md.slice(md.indexOf('\n', at) + 1).split(/^#{2,4} /m)[0].split('\n').filter((l) => l.startsWith('- '));
      credit.lastChild.replaceWith(lines.length ? el('ul', {}, lines.map((l) => el('li', {}, inline(l.slice(2))))) : el('p', {}, 'No entry was found in credit.md.'));
    }).catch(() => { credit.lastChild.textContent = 'credit.md cannot be read.'; });
    try {
      const pin = await getJSON('../../library/glsl-studies/PIN.json');
      if (!crypto.subtle) throw new Error('this page is not on a secure origin');
      let bad = 0;
      for (const f of s.recipe) {
        const digest = await crypto.subtle.digest('SHA-256', await (await fetch(here(UP + f))).arrayBuffer());
        if ([...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, '0')).join('') !== pin.files[f]?.sha256) bad++;
      }
      note.textContent = bad ? `${bad} of ${s.recipe.length} files differ from PIN.json.` : `${s.recipe.length} of ${s.recipe.length} files match PIN.json (SHA-256).`;
    } catch (e) { note.textContent = `Hash unknown: ${e.message}.`; }
  }
  function folded(title, fill) {
    const d = el('details', {}, el('summary', {}, title));
    d.addEventListener('toggle', () => { if (d.open && !d.dataset.full) { d.dataset.full = '1'; fill(d).catch((e) => d.append(el('p', {}, `Cannot be read: ${e.message}`))); } });
    return d;
  }

  /* --- controls --- */
  function controls(s) {
    const groups = { time: [], camera: [], light: [], look: [] };
    const fmt = (v) => (Math.abs(v) >= 10 || Number.isInteger(v) ? String(+v.toFixed(1)) : v.toFixed(2));
    const slider = (name, label, group, min, max, step, value, set) => {
      const out = el('output', {}, fmt(value)), input = el('input', { type: 'range', min, max, step, data: { knob: name } });
      input.value = String(value);
      input.addEventListener('input', () => { out.textContent = fmt(Number(input.value)); set(Number(input.value)); changed(); });
      knobs[name] = { input, out };
      groups[group].push(el('label', { class: 'knob' }, el('span', {}, label), out, input));
    };
    const box = (label, group, name, checked, set) => {
      const input = el('input', { type: 'checkbox', checked, data: { knob: name } });
      input.addEventListener('change', () => { set(input.checked); changed(); });
      groups[group].push(el('label', { class: 'knob check' }, input, el('span', {}, label)));
    };
    const base = has(s, 'uCamPos') ? orbitBase(s, source) : null;
    for (const u of s.uniforms) {
      if (u.name in KNOBS) {
        let [label, group, min, max, step] = KNOBS[u.name];
        if (u.name === 'uOpen') [min, max] = openRange(source);
        let value = values[u.name] ?? 0;
        if (u.name === 'uCamFov' && !value) value = Number(source.match(/uCamFov\s*:\s*([\d.]+)/)?.[1] || 35);
        if (u.name === 'uExposure' && !value) value = 1;
        slider(u.name, label, group, min, max, step, value, (v) => { values[u.name] = v; });
      } else if (u.name in CHOICES) {
        const [label, group, n] = CHOICES[u.name], list = choicesFor(u.name, source, n);
        if (list.length < 2) continue;
        const select = el('select', { data: { knob: u.name } }, list.map((c) => el('option', { value: String(c.value) }, c.name)));
        select.value = String(values[u.name] ?? 0);
        select.addEventListener('change', () => { values[u.name] = Number(select.value); changed(); });
        knobs[u.name] = { input: select };
        groups[group].push(el('label', { class: 'knob' }, el('span', {}, label), select));
      } else if (u.name in CHECKS) box(...CHECKS[u.name], u.name, false, (on) => { values[u.name] = on ? 1 : 0; });
      else if (u.name === 'uLightMask') for (const [bit, label] of [[1, 'Key light'], [2, 'Fill light'], [4, 'Rim light']]) box(label, 'light', `mask${bit}`, !!((values.uLightMask ?? 7) & bit), (on) => { values.uLightMask = ((values.uLightMask ?? 7) & ~bit) | (on ? bit : 0); });
      else if (u.name === 'uLightDir') {
        const dir = { az: 40, el: 40 };
        const set = () => {
          const a = dir.az * TAU / 360, e = dir.el * TAU / 360;
          values.uLightDir = [Math.cos(e) * Math.sin(a), Math.sin(e), Math.cos(e) * Math.cos(a)];
          if (has(s, 'uLightPreset')) { values.uLightPreset = 4; if (knobs.uLightPreset) knobs.uLightPreset.input.value = '4'; }
        };
        slider('lightAz', 'Own light, around', 'light', -180, 180, 1, dir.az, (v) => { dir.az = v; set(); });
        slider('lightEl', 'Own light, height', 'light', -80, 85, 1, dir.el, (v) => { dir.el = v; set(); });
      }
    }
    if (base) {
      const cam = { yaw: 0, pitch: 0, dist: 1 };
      const set = () => {
        const moved = cam.yaw || cam.pitch || cam.dist !== 1;
        values.uCamPos = moved ? orbit(base, cam.yaw * TAU / 360, cam.pitch * TAU / 360, cam.dist) : s.defaults.uCamPos;
        values.uCamTarget = moved ? base.target : s.defaults.uCamTarget;
      };
      slider('yaw', 'Around, degrees', 'camera', -180, 180, 1, 0, (v) => { cam.yaw = v; set(); });
      slider('pitch', 'Over, degrees', 'camera', -80, 80, 1, 0, (v) => { cam.pitch = v; set(); });
      slider('dist', 'Distance', 'camera', 0.5, 2, 0.01, 1, (v) => { cam.dist = v; set(); });
    }
    $('knobs').replaceChildren(...Object.entries(groups).filter(([, g]) => g.length).map(([k, g]) => el('fieldset', { disabled: true }, el('legend', {}, GROUPS[k]), g)));
  }

  /* --- running: one worker, one context --- */
  async function run(cap = 1) {
    stop();
    const s = study, me = live = { seq: 0, rate: null, cap, playing: false, timer: 0, waiting: false, full: false };
    $('run').disabled = true;
    tell('Reading and compiling.');
    let what;
    try { what = await spec(s); } catch (e) { live = null; $('run').disabled = false; return tell(`The source cannot be read: ${e.message}`, true); }
    if (live !== me) return;
    info.contexts++; info.live++;
    me.worker = new Worker(here('gallery.js'), { type: 'module', name: 'cabinet-stage' });
    const t0 = performance.now();
    me.worker.onerror = (e) => fail(me, `The stage could not start: ${e.message || 'unknown error'}.`);
    me.worker.onmessage = ({ data }) => {
      if (live !== me) { data.bitmap?.close(); return; }
      clearTimeout(me.timer);
      if (data.type === 'error') return fail(me, `The stage stopped: ${data.message}.`);
      if (data.type === 'loaded') {
        if (!data.ok) return fail(me, `It does not compile here: ${data.log.trim().split('\n')[0].slice(0, 200)}`);
        me.compiled = performance.now() - t0;
        me.ready = true;
        $('play').hidden = !has(s, 'uTime');
        $('run').textContent = 'Put out the light'; $('run').disabled = false;
        for (const f of $('knobs').querySelectorAll('fieldset')) f.disabled = false;
        tell('Drawing.');
        return ask(me, [0.25 * me.cap]);
      }
      if (data.type === 'tile') { $('progress').hidden = false; $('progress').value = data.done; return watch(me); }
      if (data.type === 'frame') frame(me, data);
    };
    me.worker.postMessage({ type: 'load', spec: what });
    me.timer = setTimeout(() => fail(me, `Compiling took more than ${LIMIT.compile / 1000} s, so it was stopped. The shader is too heavy for this machine.`, true), LIMIT.compile);
  }
  const size = () => { const r = $('view').getBoundingClientRect(), w = Math.max(160, Math.min(1280, Math.round(r.width * Math.min(1.5, devicePixelRatio || 1)))); return { w, h: Math.round(w * 3 / 4) }; };
  function ask(me, scales) {
    if (!me.ready) return;
    me.waiting = true;
    me.worker.postMessage({ type: 'draw', seq: ++me.seq, values: { ...values }, ...size(), scales });
    watch(me);
  }
  function watch(me) {
    clearTimeout(me.timer);
    me.timer = setTimeout(() => fail(me, `No progress for ${LIMIT.tile / 1000} s, so it was stopped. This study is too slow for this machine at this size.`, true), LIMIT.tile);
  }
  /** The scale that fits a time budget, from the measured cost of a pixel. */
  const fit = (me, ms) => { const { w, h } = size(); return Math.max(0.1, Math.min(1, Math.sqrt(ms / Math.max(1e-9, me.rate * w * h)))); };
  function frame(me, data) {
    clearTimeout(me.timer);
    info.frames++;
    const c = $('live');
    c.width = data.w; c.height = data.h;
    c.getContext('bitmaprenderer').transferFromImageBitmap(data.bitmap);
    c.hidden = false; $('poster').hidden = true; $('blank').hidden = true; $('progress').hidden = true;
    c.setAttribute('aria-label', `Live picture of ${study.title}`);
    me.rate = data.ms / (data.w * data.h);
    if (data.seq !== me.seq) return;
    me.waiting = false;
    if (me.playing) { requestAnimationFrame(() => step(me)); return; }
    const top = me.full ? 1 : Math.min(me.cap, fit(me, LIMIT.still));
    if (data.scale < top - 0.02) return ask(me, [top]);
    const { w, h } = size();
    $('full').hidden = data.scale >= 0.98;
    tell(`${data.w} by ${data.h}, drawn in ${sec(data.ms)}, compiled in ${sec(me.compiled)}.${data.scale < 0.98 ? ` Full size would take about ${sec(me.rate * w * h)} here.` : ''}`);
    info.settled++;
  }
  const sec = (ms) => (ms < 950 ? `${Math.max(1, Math.round(ms))} ms` : `${(ms / 1000).toFixed(1)} s`);
  function changed() {
    const me = live;
    if (!me?.ready || me.playing) return;
    const quick = me.rate ? Math.min(me.cap, fit(me, 120)) : 0.25;
    ask(me, [quick > 0.9 ? me.cap : quick]);
  }
  function step(me) {
    if (live !== me || !me.playing) return;
    const now = performance.now(), dt = Math.min(0.5, (now - me.at) / 1000);
    me.at = now;
    values.uTime = ((values.uTime || 0) + dt) % 20;
    if (knobs.uTime) { knobs.uTime.input.value = String(values.uTime); knobs.uTime.out.textContent = values.uTime.toFixed(2); }
    ask(me, [me.rate ? Math.min(me.cap, fit(me, 90)) : 0.25]);
  }
  function setPlay(on) {
    const me = live;
    if (!me?.ready) return;
    me.playing = on;
    $('play').textContent = on ? 'Pause' : 'Play';
    if (on) { me.at = performance.now(); tell('Playing. The picture is smaller while it moves, if it has to be.'); if (!me.waiting) step(me); } else changed();
  }
  function fail(me, words, slow = false) {
    if (live !== me) return;
    const again = slow && me.cap > 0.3;
    stop();
    tell(words, true);
    if (again) { $('run').textContent = 'Try again at a quarter of the size'; $('run').dataset.cap = '0.25'; }
  }
  function stop() {
    if (!live) return;
    const me = live;
    live = null;
    clearTimeout(me.timer);
    if (me.worker) { me.worker.terminate(); info.live--; }
    $('run').disabled = false; $('run').textContent = 'Light the stage'; $('run').dataset.cap = '1';
    $('play').hidden = true; $('play').textContent = 'Play'; $('full').hidden = true; $('progress').hidden = true;
    for (const f of $('knobs').querySelectorAll('fieldset')) f.disabled = true;
  }
  $('run').addEventListener('click', () => { if (live) { stop(); tell('The light is out. The last picture stays.'); } else run(Number($('run').dataset.cap || 1)); });
  $('play').addEventListener('click', () => setPlay(!live?.playing));
  $('full').addEventListener('click', () => { if (live?.ready) { live.full = true; live.cap = 1; ask(live, [1]); } });
  document.addEventListener('visibilitychange', () => { if (document.hidden && live?.playing) setPlay(false); });
  calm.addEventListener('change', () => { if (calm.matches && live?.playing) setPlay(false); });
  $('copy').addEventListener('click', async () => {
    const s = study;
    try { const a = await spec(s); await navigator.clipboard.writeText(a?.frag || headerOf(s, doc) + source); tell('Copied, with the author, the license line and the notices at the top.'); } catch (e) { tell(`Could not copy: ${e.message}`, true); }
  });
  const go = (d) => { const all = shown().map((t) => t.dataset.id), to = all[(all.indexOf(study?.id) + d + all.length) % all.length] || doc.list[0].id; from = tiles.get(to); open(to); };
  $('prev').addEventListener('click', () => go(-1));
  $('next').addEventListener('click', () => go(1));
  $('close').addEventListener('click', () => $('bench').close());
  $('bench').addEventListener('close', () => { stop(); study = null; history.replaceState(null, '', location.pathname + location.search); (from?.isConnected ? from : current)?.focus(); });
  $('bench').addEventListener('click', (e) => { if (e.target === $('bench')) $('bench').close(); });
  $('bench').addEventListener('keydown', (e) => {
    if (/^(INPUT|SELECT|PRE|SUMMARY)$/.test(e.target.tagName) || e.altKey || e.ctrlKey || e.metaKey) return;
    if (e.key === 'ArrowRight') { e.preventDefault(); go(1); } else if (e.key === 'ArrowLeft') { e.preventDefault(); go(-1); }
  });
  let drag = null;
  $('live').addEventListener('pointerdown', (e) => { if (knobs.yaw && live?.ready) { drag = { x: e.clientX, y: e.clientY, yaw: Number(knobs.yaw.input.value), pitch: Number(knobs.pitch.input.value) }; $('live').setPointerCapture(e.pointerId); } });
  $('live').addEventListener('pointermove', (e) => {
    if (!drag) return;
    for (const [k, v] of [['yaw', drag.yaw - (e.clientX - drag.x) * 0.5], ['pitch', drag.pitch + (e.clientY - drag.y) * 0.4]]) { knobs[k].input.value = String(v); knobs[k].input.dispatchEvent(new Event('input')); }
  });
  $('live').addEventListener('pointerup', () => { drag = null; });
  Object.defineProperties(info, { spec: { value: spec }, study: { get: () => study }, values: { get: () => values } });
  load();
}

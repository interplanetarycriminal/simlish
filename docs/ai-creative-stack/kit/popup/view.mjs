// popup view: draws a compiled spec as cut paper in Three.js. The page owns no clock; call setTime(t).
// Lighting is accumulated: many passes, each with one jittered light and one shadow map, so shadows are soft
// and contact shading is real. The sample sequence is fixed, so a frame depends only on t.
import { compile, solve, solveAnchored, moveTabs, at } from './core.mjs';
import { stageAt, filmOf } from './stage.mjs';
import { panelMesh, artBox } from './mesh.mjs';

const VERT = `
precision highp float;
in vec3 position; in vec3 normal; in vec2 uv; in vec2 mm;
uniform mat4 modelMatrix, viewMatrix, projectionMatrix;
out vec2 vUv, vMm; out vec3 vPos, vN;
void main() {
  vec4 w = modelMatrix * vec4(position, 1.0);
  vPos = w.xyz; vN = mat3(modelMatrix) * normal; vUv = uv; vMm = mm;
  gl_Position = projectionMatrix * viewMatrix * w;
}`;

const FRAG = `
precision highp float; precision highp sampler2D;
in vec2 vUv, vMm; in vec3 vPos, vN;
uniform sampler2D map, glow, shadowMap;
uniform mat4 shadowMatrix, modelMatrix;
uniform vec3 cameraPosition, base, lightDir, lightColor, ambient, lampPos, lampColor, far;
uniform float hasMap, kind, weight, gain, shadowTexel, thin, emit, seed;
out vec4 outColor;
float hash(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float noise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y); }
// Felted fibers: a few rotated, stretched noise layers.
float fibers(vec2 p) {
  float s = 0.0, a = seed * 1.7;
  for (int i = 0; i < 4; i++) { float c = cos(a), n = sin(a); vec2 q = vec2(c * p.x + n * p.y, -n * p.x + c * p.y); s += noise(q * vec2(0.55, 5.2) + float(i) * 17.0 + seed); a += 0.83; }
  return s * 0.25;
}
float paperHeight(vec2 p) { return 0.62 * fibers(p * 1.25) + 0.25 * noise(p * 2.6 + seed) + 0.13 * noise(p * 7.0); }
float lit(vec3 p) {
  vec4 q = shadowMatrix * vec4(p, 1.0); vec3 c = q.xyz * 0.5 + 0.5;
  if (c.x < 0.0 || c.x > 1.0 || c.y < 0.0 || c.y > 1.0) return 1.0;
  float s = 0.0;
  for (int i = -1; i <= 1; i++) for (int j = -1; j <= 1; j++) {
    vec2 g = c.xy / shadowTexel - 0.5 + vec2(float(i), float(j)) * 1.5, f = fract(g), b = (floor(g) + 0.5) * shadowTexel;
    float a00 = step(c.z - 0.0006, texture(shadowMap, b).r), a10 = step(c.z - 0.0006, texture(shadowMap, b + vec2(shadowTexel, 0)).r);
    float a01 = step(c.z - 0.0006, texture(shadowMap, b + vec2(0, shadowTexel)).r), a11 = step(c.z - 0.0006, texture(shadowMap, b + vec2(shadowTexel)).r);
    s += mix(mix(a00, a10, f.x), mix(a01, a11, f.x), f.y);
  }
  return s / 9.0;
}
void main() {
  vec3 N = normalize(vN); vec3 V = normalize(cameraPosition - vPos);
  vec3 alb = base; float em = 0.0; vec2 p = vMm;
  float rough = 1.0;
  if (kind < 0.5) { // printed face
    alb = pow(texture(map, vUv).rgb, vec3(2.2)); em = texture(glow, vUv).r;
  }
  if (kind < 2.5) { // paper: face, back, edge
    float e = 0.12, h = paperHeight(p), hx = paperHeight(p + vec2(e, 0.0)), hy = paperHeight(p + vec2(0.0, e));
    vec3 tx = normalize(mat3(modelMatrix) * vec3(1, 0, 0)), ty = normalize(mat3(modelMatrix) * vec3(0, 1, 0));
    float k = kind < 1.5 ? 0.11 : 0.04;
    N = normalize(N - (tx * (hx - h) + ty * (hy - h)) * (k / e));
    alb *= 0.955 + 0.09 * h;
    // ink sits thinner on raised fibers
    if (kind < 0.5) alb = mix(alb, vec3(0.83, 0.77, 0.66), smoothstep(0.60, 0.82, h) * 0.10);
    if (kind > 1.5) alb = mix(alb, vec3(0.97, 0.93, 0.85), 0.35);
  } else if (kind < 3.5) { // book cloth
    float w = 0.5 + 0.25 * sin(p.x * 9.0) + 0.25 * sin(p.y * 9.0); alb *= 0.86 + 0.2 * w * noise(p * 3.0); if (hasMap > 0.5) alb = pow(texture(map, vUv).rgb, vec3(2.2)) * (0.88 + 0.18 * w);
  } else { // table
    float n = noise(vPos.xy * 0.02) * 0.6 + noise(vPos.xy * 0.09) * 0.25 + noise(vPos.xy * 1.7) * 0.15;
    alb *= 0.86 + 0.28 * n;
    float r = length(vPos.xy * vec2(1.0, 1.15)) / 900.0; alb *= mix(1.0, 0.42, smoothstep(0.15, 1.1, r));
  }
  float nl = dot(N, lightDir);
  vec3 G = normalize(vN); G *= dot(G, lightDir) >= 0.0 ? 1.0 : -1.0;
  float v = lit(vPos + G * 0.55 + lightDir * 0.35);
  vec3 c = vec3(0.0);
  if (nl > 0.0) {
    c += alb * lightColor * nl * v;
    vec3 H = normalize(lightDir + V); float sp = pow(max(dot(N, H), 0.0), kind > 2.5 && kind < 3.5 ? 34.0 : 14.0);
    c += lightColor * sp * v * (kind > 2.5 && kind < 3.5 ? 0.05 : 0.022);
  } else if (thin > 0.0) {
    c += alb * sqrt(alb) * lightColor * vec3(1.0, 0.82, 0.62) * (-nl) * v * thin; // light through the sheet
  }
  c += alb * ambient * weight;
  // the lantern: a small warm point light, no shadow
  vec3 L = lampPos - vPos; float d2 = dot(L, L); float ll = max(0.0, dot(N, normalize(L)) * 0.75 + 0.25);
  c += alb * lampColor * ll * (900.0 / (900.0 + d2)) * weight;
  c += alb * lampColor * (em * 4.6 + emit) * weight;
  if (kind > 3.5) { float fog = smoothstep(260.0, 1150.0, length(vPos.xy)); c = mix(c, far * weight, fog); }
  outColor = vec4(c, 1.0);
}`;

const BLIT_V = `in vec3 position; out vec2 vUv; void main() { vUv = position.xy * 0.5 + 0.5; gl_Position = vec4(position.xy, 0.0, 1.0); }`;
const ADD_F = `precision highp float; uniform sampler2D tex; in vec2 vUv; out vec4 o; void main() { o = vec4(texture(tex, vUv).rgb, 1.0); }`;
const FINAL_F = `precision highp float; uniform sampler2D tex; uniform float gain, aspect; uniform vec3 glowPos; uniform vec3 glowColor; in vec2 vUv; out vec4 o;
float hash(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
vec3 curve(vec3 x) { return (x * (2.36 * x + 0.06)) / (x * (2.18 * x + 0.52) + 0.14); }
void main() {
  vec3 c = texture(tex, vUv).rgb * gain;
  vec2 g = (vUv - glowPos.xy) * vec2(aspect, 1.0); float d = length(g);
  c += glowColor * (0.55 * exp(-d * d / 0.00035) + 0.20 * exp(-d / 0.05) + 0.06 * exp(-d / 0.18));
  c = curve(c * 1.02);
  float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
  c = mix(vec3(l), c, 1.06);
  vec2 q = (vUv - 0.5) * vec2(1.0, 0.86); c *= 1.0 - 0.42 * smoothstep(0.30, 0.82, length(q));
  c = pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2));
  c += (hash(gl_FragCoord.xy) - 0.5) * 0.006;
  o = vec4(c, 1.0);
}`;

const nrm = (a) => { const l = Math.hypot(...a) || 1; return a.map((v) => v / l); };
const radical = (i, b) => { let f = 1, r = 0; while (i > 0) { f /= b; r += f * (i % b); i = Math.floor(i / b); } return r; };

/** Rasterize SVG markup for one panel into a canvas (mm box, pixels per mm). */
export async function rasterPanel(markup, box, ppm, { glow = false, creases = [], grain = 1, seed = 1, back = '#e2d8c6' } = {}) {
  const w = Math.max(2, Math.round((box[2] - box[0]) * ppm)), h = Math.max(2, Math.round((box[3] - box[1]) * ppm));
  const style = glow ? '<style>*{fill:#000 !important;stroke:#000 !important;opacity:1 !important}.glow{fill:#fff !important;stroke:none !important}</style>' : '';
  const lines = glow ? '' : creases.map(([a, b]) => `<path d="M${a[0]} ${a[1]}L${b[0]} ${b[1]}" stroke="#fff4e2" stroke-width="0.34" opacity="0.5" fill="none"/><path d="M${a[0]} ${a[1]}L${b[0]} ${b[1]}" stroke="#2a1d2b" stroke-width="0.14" opacity="0.35" fill="none"/>`).join('');
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="${box[0]} ${-box[3]} ${box[2] - box[0]} ${box[3] - box[1]}">${style}<g transform="scale(1 -1)"><rect x="${box[0]}" y="${box[1]}" width="${box[2] - box[0]}" height="${box[3] - box[1]}" fill="${glow ? '#000' : back}"/>${markup}${lines}</g></svg>`;
  const img = new Image();
  img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
  await img.decode();
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  const g = c.getContext('2d', { willReadFrequently: true });
  g.drawImage(img, 0, 0, w, h);
  if (!glow && grain) {
    // ink mottle: uneven coverage like a soft litho print
    const d = g.getImageData(0, 0, w, h), px = d.data;
    let s = (seed * 2654435761) >>> 0;
    const nx = Math.ceil(w / 5) + 2, ny = Math.ceil(h / 5) + 2, coarse = new Float32Array(nx * ny);
    for (let i = 0; i < coarse.length; i++) { s = (Math.imul(s, 1664525) + 1013904223) >>> 0; coarse[i] = s / 4294967296; }
    for (let y = 0, k = 0; y < h; y++) {
      const gy = y / 5, j = Math.floor(gy), fy = gy - j;
      for (let x = 0; x < w; x++, k += 4) {
        s = (Math.imul(s, 1664525) + 1013904223) >>> 0;
        const gx = x / 5, i = Math.floor(gx), fx = gx - i, o = j * nx + i;
        const m = (coarse[o] * (1 - fx) + coarse[o + 1] * fx) * (1 - fy) + (coarse[o + nx] * (1 - fx) + coarse[o + nx + 1] * fx) * fy;
        const n = grain * ((m - 0.5) * 11 + ((s >>> 16) / 65536 - 0.5) * 8);
        px[k] += n; px[k + 1] += n; px[k + 2] += n;
      }
    }
    g.putImageData(d, 0, 0);
  }
  return c;
}

export async function createPopupScene(THREE, canvas, spec, art, opts = {}) {
  const K = compile(spec), film = filmOf(K.spec), T = K.spec.paper.thickness;
  const quality = { passes: opts.passes || 40, shadow: opts.shadow || 1536 };
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: 'low-power' });
  const floatBlend = !!renderer.getContext().getExtension('EXT_float_blend') && !!renderer.getContext().getExtension('EXT_color_buffer_float');
  renderer.autoClear = false; renderer.setPixelRatio(1);
  renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
  const scene = new THREE.Scene(), bookGroup = new THREE.Group();
  scene.add(bookGroup); scene.matrixWorldAutoUpdate = true;
  const camera = new THREE.PerspectiveCamera(33, 16 / 9, 20, 4000); camera.up.set(0, 0, 1);
  const lightCam = new THREE.OrthographicCamera(-230, 230, 230, -230, 10, 1400);
  const white = new THREE.DataTexture(new Uint8Array([255, 255, 255, 255]), 1, 1); white.needsUpdate = true;
  const black = new THREE.DataTexture(new Uint8Array([0, 0, 0, 255]), 1, 1); black.needsUpdate = true;
  const shared = {
    shadowMap: { value: null }, shadowMatrix: { value: new THREE.Matrix4() }, lightDir: { value: new THREE.Vector3() }, lightColor: { value: new THREE.Vector3() },
    ambient: { value: new THREE.Vector3() }, weight: { value: 1 }, gain: { value: 1 }, shadowTexel: { value: 1 / quality.shadow },
    lampPos: { value: new THREE.Vector3(0, 0, 1e4) }, lampColor: { value: new THREE.Vector3() }, far: { value: new THREE.Vector3(0.01, 0.01, 0.015) },
  };
  let nextSeed = 1;
  const material = (kind, extra = {}) => new THREE.RawShaderMaterial({
    glslVersion: THREE.GLSL3, vertexShader: VERT, fragmentShader: FRAG, side: THREE.DoubleSide,
    uniforms: { ...shared, map: { value: white }, glow: { value: black }, base: { value: new THREE.Vector3(0.8, 0.75, 0.66) }, hasMap: { value: 0 }, kind: { value: kind }, thin: { value: 0.22 }, emit: { value: 0 }, seed: { value: (nextSeed = (nextSeed * 7.31 + 3.7) % 97) }, ...extra },
  });
  const geometry = (g) => { const b = new THREE.BufferGeometry(); b.setAttribute('position', new THREE.Float32BufferAttribute(g.pos, 3)); b.setAttribute('normal', new THREE.Float32BufferAttribute(g.nor, 3)); b.setAttribute('uv', new THREE.Float32BufferAttribute(g.uv, 2)); b.setAttribute('mm', new THREE.Float32BufferAttribute(g.mm, 2)); b.setIndex(g.idx); return b; };
  const hex = (h) => { const n = parseInt(h.slice(1), 16); return [n >> 16, (n >> 8) & 255, n & 255].map((v) => Math.pow(v / 255, 2.2)); };
  const texture = (c) => { const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.NoColorSpace; t.anisotropy = 4; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; t.wrapS = t.wrapT = THREE.ClampToEdgeWrapping; return t; };
  const nodes = {};
  const ref = solve(K, K.spec.open * 0.5);
  const creaseLines = {};
  for (const h of ref.hinges) if (h.kind === 'ridge' && h.id !== 'spine') for (const [i, ln] of [h.line, h.lineB].entries()) {
    const pt = (s) => [ln[0][0] + (ln[1][0] - ln[0][0]) * s, ln[0][1] + (ln[1][1] - ln[0][1]) * s];
    (creaseLines[h.panels[i]] = creaseLines[h.panels[i]] || []).push([pt(h.range[0]), pt(h.range[1])]);
  }
  let seed = 11;
  for (const P of Object.values(K.panels)) {
    const m = panelMesh(P, T), box = artBox(P), node = new THREE.Group(); node.matrixAutoUpdate = false;
    const big = Math.max(box[2] - box[0], box[3] - box[1]), ppm = P.kind === 'page' ? (opts.pagePpm || 7) : Math.min(opts.ppm || 10, 1500 / big);
    const markup = (art.panelArt && art.panelArt(P.id)) || defaultArt(P, seed);
    const back = art.backColor ? art.backColor(P.id) : '#e2d8c6';
    const front = material(0);
    front.uniforms.map.value = texture(await rasterPanel(markup, box, ppm, { creases: creaseLines[P.id] || [], seed: seed++, back }));
    if (markup.includes('class="glow"')) front.uniforms.glow.value = texture(await rasterPanel(markup, box, ppm, { glow: true, seed }));
    if (/^beam/.test(P.id)) front.userData.beam = true;
    const bm = material(1); bm.uniforms.base.value.set(...hex(back));
    const em = material(2); em.uniforms.base.value.set(...hex('#f3ead8'));
    for (const x of [front, bm, em]) x.uniforms.thin.value = P.kind === 'page' ? 0 : 0.26;
    node.add(new THREE.Mesh(geometry(m.front), front), new THREE.Mesh(geometry(m.back), bm), new THREE.Mesh(geometry(m.edge), em));
    nodes[P.id] = node; bookGroup.add(node);
    if (front.userData.beam) nodes[P.id].userData.beam = [front, bm];
  }
  // boards and spine
  const board = K.spec.cover && K.spec.cover.board ? K.spec.cover.board : 0, oh = (K.spec.cover && K.spec.cover.overhang) || 3;
  const boards = {};
  if (board) {
    const W = K.spec.page.width, D = K.spec.page.depth;
    const coverMarkup = art.coverArt ? art.coverArt() : '';
    const cb = [0, -D / 2 - oh, W + oh, D / 2 + oh];
    const ct = coverMarkup ? texture(await rasterPanel(coverMarkup, cb, 6, { grain: 0.5, seed: 501 })) : null;
    for (const k of ['A', 'B']) {
      const node = new THREE.Group(); node.matrixAutoUpdate = false;
      const geo = new THREE.BoxGeometry(D + 2 * oh, W + oh, board); geo.translate(0, (W + oh) / 2, 0);
      const pos = geo.attributes.position, mm = new Float32Array(pos.count * 2);
      for (let i = 0; i < pos.count; i++) { mm[2 * i] = pos.getX(i); mm[2 * i + 1] = pos.getY(i); }
      geo.setAttribute('mm', new THREE.BufferAttribute(mm, 2)); geo.clearGroups();
      const cm = material(3); cm.uniforms.base.value.set(...hex(K.spec.cover.color || '#20305a')); cm.uniforms.thin.value = 0;
      node.add(new THREE.Mesh(geo, cm));
      if (k === 'A' && ct) {
        // the cover print is drawn in reader coordinates: x from the spine, y along the gutter
        const pg = new THREE.PlaneGeometry(D + 2 * oh, W + oh); pg.translate(0, (W + oh) / 2, 0);
        const p2 = pg.attributes.position, uv = pg.attributes.uv; for (let i = 0; i < p2.count; i++) pg.attributes.normal.setXYZ(i, 0, 0, -1);
        const m2 = new Float32Array(p2.count * 2);
        for (let i = 0; i < p2.count; i++) { const gx = p2.getX(i), gy = p2.getY(i); uv.setXY(i, gy / (W + oh), (gx + D / 2 + oh) / (D + 2 * oh)); m2[2 * i] = gx; m2[2 * i + 1] = gy; }
        pg.setAttribute('mm', new THREE.BufferAttribute(m2, 2));
        const pm = material(3, {}); pm.uniforms.map.value = ct; pm.uniforms.hasMap.value = 1; pm.uniforms.thin.value = 0;
        const mesh = new THREE.Mesh(pg, pm); mesh.position.z = -board / 2 - 0.04; node.add(mesh);
      }
      boards[k] = node; bookGroup.add(node);
    }
  }
  const dynamic = (n, kind, color) => { const g = new THREE.BufferGeometry(); for (const [a, s] of [['position', 3], ['normal', 3], ['uv', 2], ['mm', 2]]) g.setAttribute(a, new THREE.BufferAttribute(new Float32Array(n * s), s)); const m = material(kind); m.uniforms.base.value.set(...hex(color)); m.uniforms.thin.value = 0; const mesh = new THREE.Mesh(g, m); mesh.frustumCulled = false; bookGroup.add(mesh); return mesh; };
  const SP = 10, spine = board ? dynamic((SP + 1) * 2, 3, K.spec.cover.color || '#20305a') : null;
  if (spine) { const idx = []; for (let i = 0; i < SP; i++) idx.push(2 * i, 2 * i + 1, 2 * i + 2, 2 * i + 1, 2 * i + 3, 2 * i + 2); spine.geometry.setIndex(idx); }
  // A convex fold opens a hairline wedge between the two printed faces; bridge it with a strip of the same print.
  const folds = [];
  for (const h of ref.hinges) {
    if (h.kind !== 'ridge' || h.id === 'spine') continue;
    const [a, b] = h.panels, m = dynamic(4, 0, '#ffffff');
    m.material = nodes[a].children[0].material;
    m.geometry.setIndex([0, 1, 2, 0, 2, 3]);
    const pt = (ln, s) => [ln[0][0] + (ln[1][0] - ln[0][0]) * s, ln[0][1] + (ln[1][1] - ln[0][1]) * s], box = artBox(K.panels[a]);
    // only where both outlines really reach the hinge
    const reach = (id, q) => K.panels[id].outline.some((u, i, r) => { const v = r[(i + 1) % r.length], dx = v[0] - u[0], dy = v[1] - u[1], l2 = dx * dx + dy * dy, k = l2 ? Math.max(0, Math.min(1, ((q[0] - u[0]) * dx + (q[1] - u[1]) * dy) / l2)) : 0; return Math.hypot(q[0] - u[0] - k * dx, q[1] - u[1] - k * dy) < 0.08; });
    let lo = null, hi = null;
    for (let i = 0; i <= 240; i++) { const v = h.range[0] + (h.range[1] - h.range[0]) * i / 240; if (reach(a, pt(h.line, v)) && reach(b, pt(h.lineB, v))) { lo = lo ?? v; hi = v; } }
    if (lo === null || hi - lo < 0.5) { m.visible = false; continue; }
    h.range = [lo, hi];
    const P0 = pt(h.line, h.range[0]), P1 = pt(h.line, h.range[1]), cx = (box[0] + box[2]) / 2, cy = (box[1] + box[3]) / 2;
    const ux = P1[0] - P0[0], uy = P1[1] - P0[1], ul = Math.hypot(ux, uy);
    const inn = (p) => { let nx = -uy / ul, ny = ux / ul; if (nx * (cx - p[0]) + ny * (cy - p[1]) < 0) { nx = -nx; ny = -ny; } return [p[0] + nx * 0.35, p[1] + ny * 0.35]; };
    const q = [inn(P0), inn(P1), inn(P1), inn(P0)], uv = m.geometry.attributes.uv.array, mm = m.geometry.attributes.mm.array;
    q.forEach((p, i) => { uv[2 * i] = (p[0] - box[0]) / (box[2] - box[0]); uv[2 * i + 1] = (p[1] - box[1]) / (box[3] - box[1]); mm[2 * i] = p[0]; mm[2 * i + 1] = p[1]; });
    folds.push({ mesh: m, a, b, pa: [P0, P1], pb: [pt(h.lineB, h.range[0]), pt(h.lineB, h.range[1])], fa: K.panels[a].front, fb: K.panels[b].front });
  }
  const straps = {};
  for (const s of ref.straps) { const m = dynamic(8, 1, '#efe3cb'); m.geometry.setIndex([0, 1, 2, 0, 2, 3, 4, 5, 6, 4, 6, 7]); straps[s.id] = m; }
  const tableGeo = new THREE.PlaneGeometry(6000, 6000); tableGeo.setAttribute('mm', new THREE.BufferAttribute(new Float32Array(8), 2));
  const tableMat = material(4); tableMat.uniforms.base.value.set(...hex((K.spec.stage && K.spec.stage.table) || '#2f2937')); tableMat.uniforms.thin.value = 0;
  const table = new THREE.Mesh(tableGeo, tableMat); table.position.z = -T / 2 - board - 0.05; table.frustumCulled = false; scene.add(table);
  const farTone = hex((K.spec.stage && K.spec.stage.far) || '#120f18'); shared.far.value.set(...farTone);
  scene.traverse((o) => { o.frustumCulled = false; });

  // targets
  const depthTex = new THREE.DepthTexture(quality.shadow, quality.shadow, THREE.UnsignedIntType);
  const shadowRT = new THREE.WebGLRenderTarget(quality.shadow, quality.shadow, { depthTexture: depthTex, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter });
  depthTex.minFilter = depthTex.magFilter = THREE.NearestFilter;
  shared.shadowMap.value = depthTex;
  const depthMat = new THREE.MeshBasicMaterial({ side: THREE.DoubleSide, colorWrite: false });
  let passRT = null, sumRT = null, width = 0, height = 0;
  const quadScene = new THREE.Scene(), quadCam = new THREE.Camera();
  const quadGeo = new THREE.BufferGeometry(); quadGeo.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3));
  const quad = new THREE.Mesh(quadGeo); quad.frustumCulled = false; quadScene.add(quad);
  const addMat = new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: 'precision highp float;' + BLIT_V, fragmentShader: ADD_F, uniforms: { tex: { value: null } }, blending: THREE.CustomBlending, blendEquation: THREE.AddEquation, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, depthTest: false, depthWrite: false });
  const finalMat = new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: 'precision highp float;' + BLIT_V, fragmentShader: FINAL_F, uniforms: { tex: { value: null }, gain: { value: 1 }, aspect: { value: 1 }, glowPos: { value: new THREE.Vector3() }, glowColor: { value: new THREE.Vector3() } }, depthTest: false, depthWrite: false });

  function setSize(w, h) {
    width = w; height = h; renderer.setSize(w, h, false);
    for (const r of [passRT, sumRT]) if (r) r.dispose();
    const o = { type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter };
    passRT = new THREE.WebGLRenderTarget(w, h, o); sumRT = new THREE.WebGLRenderTarget(w, h, { ...o, type: floatBlend ? THREE.FloatType : THREE.HalfFloatType, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, depthBuffer: false });
    camera.aspect = w / h; camera.updateProjectionMatrix();
  }

  const setFrame = (node, f) => { node.matrix.set(f.x[0], f.y[0], f.z[0], f.o[0], f.x[1], f.y[1], f.z[1], f.o[1], f.x[2], f.y[2], f.z[2], f.o[2], 0, 0, 0, 1); node.matrixWorldNeedsUpdate = true; };
  let state = null;
  const orbit = { yaw: 0, pitch: 0, zoom: 1 };
  const lampPanel = K.spec.lamp || { panel: 'tower.A', at: [0, 49.8] };

  function pose(t, override) {
    const st = stageAt(K.spec, t);
    if (override !== undefined) st.deg = override;
    const s = solveAnchored(K, st.deg);
    if (override === undefined) moveTabs(K, s.frames, st.tabs);
    for (const [id, node] of Object.entries(nodes)) setFrame(node, s.frames[id]);
    if (board) {
      for (const k of ['A', 'B']) {
        const f = s.frames[`page.${k}`], n = k === 'A' ? 1 : -1; // interior normal = n * z
        setFrame(boards[k], { ...f, z: f.z.map((v) => v * n), x: f.x.map((v) => v * n), o: f.o.map((v, i) => v - f.z[i] * n * (board / 2 + T / 2)) });
      }
      const D = K.spec.page.depth / 2 + oh, fA = s.frames['page.A'], fB = s.frames['page.B'];
      const off = board + T / 2, pA = fA.z.map((v) => -v * off), pB = fB.z.map((v) => v * off);
      const mid = fA.y.map((v, i) => -(v + fB.y[i])); const ml = Math.hypot(...mid) || 1;
      const bulge = 2.4 * Math.min(1, ml), ctl = pA.map((v, i) => (v + pB[i]) / 2 + (ml > 1e-6 ? mid[i] / ml : 0) * bulge);
      const gp = spine.geometry.attributes, P = gp.position.array, N = gp.normal.array, M = gp.mm.array;
      for (let i = 0; i <= SP; i++) {
        const u = i / SP, q = [0, 1, 2].map((j) => (1 - u) ** 2 * pA[j] + 2 * u * (1 - u) * ctl[j] + u * u * pB[j]);
        const nn = ml > 1e-6 ? mid.map((v) => v / ml) : [0, 0, -1];
        for (let k = 0; k < 2; k++) { const o = (2 * i + k) * 3; P[o] = q[0]; P[o + 1] = (k ? 1 : -1) * D; P[o + 2] = q[2]; N[o] = nn[0]; N[o + 1] = 0; N[o + 2] = nn[2]; M[(2 * i + k) * 2] = u * 5; M[(2 * i + k) * 2 + 1] = P[o + 1]; }
      }
      for (const a of Object.values(gp)) a.needsUpdate = true;
    }
    for (const q of folds) {
      const fa = s.frames[q.a], fb = s.frames[q.b], g = q.mesh.geometry.attributes, P = g.position.array, N = g.normal.array;
      const list = [at(fa, ...q.pa[0], q.fa * T / 2), at(fa, ...q.pa[1], q.fa * T / 2), at(fb, ...q.pb[1], q.fb * T / 2), at(fb, ...q.pb[0], q.fb * T / 2)];
      const n = nrm(fa.z.map((v, k) => v * q.fa + fb.z[k] * q.fb));
      list.forEach((p, i) => { for (let k = 0; k < 3; k++) { P[3 * i + k] = p[k]; N[3 * i + k] = n[k]; } });
      g.position.needsUpdate = g.normal.needsUpdate = true;
    }
    for (const q of s.straps) {
      const g = straps[q.id].geometry.attributes, P = g.position.array, N = g.normal.array, w = q.width / 2, d = q.d;
      const lift = s.frames[`${q.id}.disc`], zl = lift.z;
      const put = (i, p, sd, n) => { for (let k = 0; k < 3; k++) { P[i * 3 + k] = p[k] + d[k] * sd * w; N[i * 3 + k] = n[k]; } g.mm.array[2 * i] = sd * w; g.mm.array[2 * i + 1] = i; };
      const down = q.slot.map((v, k) => v - q.anchor[k]), n1 = [down[1] * d[2] - down[2] * d[1], down[2] * d[0] - down[0] * d[2], down[0] * d[1] - down[1] * d[0]], l1 = Math.hypot(...n1) || 1, nn = n1.map((v) => v / l1);
      put(0, q.anchor, -1, nn); put(1, q.anchor, 1, nn); put(2, q.slot, 1, nn); put(3, q.slot, -1, nn);
      const sh = (p) => p.map((v, k) => v - zl[k] * 0.45);
      put(4, sh(q.slot), -1, zl); put(5, sh(q.slot), 1, zl); put(6, sh(q.pin), 1, zl); put(7, sh(q.pin), -1, zl);
      for (const a of Object.values(g)) a.needsUpdate = true;
    }
    const host = s.frames[lampPanel.panel];
    const lp = host ? at(host, lampPanel.at[0], lampPanel.at[1]) : [0, 0, 1e4];
    const lv = host ? st.lamp : 0;
    shared.lampPos.value.set(...lp); shared.lampColor.value.set(1.35 * lv, 0.86 * lv, 0.40 * lv);
    for (const n of Object.values(nodes)) if (n.userData.beam) for (const m of n.userData.beam) m.uniforms.emit.value = 0.32;
    bookGroup.updateMatrixWorld(true); table.updateMatrixWorld(true);
    state = { t, st, deg: st.deg, frames: s.frames, straps: s.straps, lamp: lp, lampLevel: lv };
    return state;
  }

  // light rig: warm key from the upper left front, sunset rim from behind on the right, cool dusk dome
  const RIG = { key: { dir: [-0.55, -0.60, 0.72], color: [2.05, 1.62, 1.16], spread: 0.085, share: 0.38 }, rim: { dir: [0.62, 0.62, 0.42], color: [1.5, 0.70, 0.40], spread: 0.10, share: 0.22 }, dome: { color: [0.30, 0.34, 0.50], share: 0.40 }, ambient: [0.03, 0.033, 0.05], ...(K.spec.rig || {}) };
  function lightSample(i, N) {
    const nk = Math.max(1, Math.round(N * RIG.key.share)), nr = Math.max(1, Math.round(N * RIG.rim.share)), nd = Math.max(1, N - nk - nr);
    const jit = (L, j) => { const d = nrm(L.dir), a = nrm([d[1], -d[0], 0]), b = [d[1] * a[2] - d[2] * a[1], d[2] * a[0] - d[0] * a[2], d[0] * a[1] - d[1] * a[0]]; const r = L.spread * Math.sqrt(radical(j + 1, 2)), q = 2 * Math.PI * radical(j + 1, 3); return nrm(d.map((v, k) => v + a[k] * r * Math.cos(q) + b[k] * r * Math.sin(q))); };
    if (i < nk) return { dir: jit(RIG.key, i), color: RIG.key.color.map((v) => v / nk) };
    if (i < nk + nr) return { dir: jit(RIG.rim, i - nk), color: RIG.rim.color.map((v) => v / nr) };
    const j = i - nk - nr, z = 0.1 + 0.9 * radical(j + 1, 2), r = Math.sqrt(1 - z * z), q = 2 * Math.PI * radical(j + 1, 3);
    return { dir: [r * Math.cos(q), r * Math.sin(q), z], color: RIG.dome.color.map((v) => 1.7 * v / nd) };
  }

  const clearTone = new THREE.Color();
  function drawPass(i, N) {
    const L = lightSample(i, N), st = state.st;
    const c = [20, 0, 40];
    lightCam.position.set(c[0] + L.dir[0] * 700, c[1] + L.dir[1] * 700, c[2] + L.dir[2] * 700); lightCam.up.set(Math.abs(L.dir[2]) > 0.95 ? 1 : 0, 0, Math.abs(L.dir[2]) > 0.95 ? 0 : 1); lightCam.lookAt(...c); lightCam.updateMatrixWorld(true);
    shared.shadowMatrix.value.multiplyMatrices(lightCam.projectionMatrix, lightCam.matrixWorldInverse.copy(lightCam.matrixWorld).invert());
    scene.overrideMaterial = depthMat; table.visible = false;
    renderer.setRenderTarget(shadowRT); renderer.clear(); renderer.render(scene, lightCam);
    scene.overrideMaterial = null; table.visible = true;
    shared.lightDir.value.set(...L.dir); shared.lightColor.value.set(...L.color.map((v) => v * st.dim)); shared.weight.value = 1 / N; shared.ambient.value.set(...RIG.ambient.map((v) => v * st.dim));
    // camera: subpixel jitter for antialiasing, small lens shift for depth of field
    const target = st.target, rel = st.eye.map((v, k) => v - target[k]);
    const cy = Math.cos(orbit.yaw), sy = Math.sin(orbit.yaw); let e = [rel[0] * cy - rel[1] * sy, rel[0] * sy + rel[1] * cy, rel[2]];
    const R = Math.hypot(...e), el = Math.max(0.06, Math.min(1.45, Math.asin(e[2] / R) + orbit.pitch)), az = Math.atan2(e[1], e[0]);
    e = [R * Math.cos(el) * Math.cos(az), R * Math.cos(el) * Math.sin(az), R * Math.sin(el)].map((v) => v * orbit.zoom);
    // windows narrower than the film keep the film's width in view
    const wide = (film.size[0] / film.size[1]) / (width / height);
    camera.fov = wide > 1 ? 2 * Math.atan(Math.tan(st.fov * Math.PI / 360) * wide) * 180 / Math.PI : st.fov; camera.position.set(target[0] + e[0], target[1] + e[1], target[2] + e[2]); camera.lookAt(...target); camera.updateMatrixWorld(true);
    const ap = (film.aperture ?? 1.6) * Math.sqrt(radical(i + 1, 5)), aq = 2 * Math.PI * radical(i + 1, 7);
    const rx = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 0), uy = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 1);
    camera.position.addScaledVector(rx, ap * Math.cos(aq)).addScaledVector(uy, ap * Math.sin(aq)); camera.lookAt(...target); camera.updateMatrixWorld(true);
    camera.setViewOffset(width, height, radical(i + 1, 2) - 0.5, radical(i + 1, 3) - 0.5, width, height);
    renderer.setRenderTarget(passRT); clearTone.setRGB(farTone[0] / N, farTone[1] / N, farTone[2] / N); renderer.setClearColor(clearTone, 1); renderer.clear(); renderer.render(scene, camera);
    addMat.uniforms.tex.value = passRT.texture; quad.material = addMat;
    renderer.setRenderTarget(sumRT); renderer.render(quadScene, quadCam);
  }
  function begin() { renderer.setRenderTarget(sumRT); renderer.setClearColor(0x000000, 1); renderer.clear(); }
  function present(done, N) {
    camera.clearViewOffset(); camera.updateProjectionMatrix();
    const p = new THREE.Vector3(...state.lamp).project(camera);
    finalMat.uniforms.tex.value = sumRT.texture; finalMat.uniforms.gain.value = N / done; finalMat.uniforms.aspect.value = width / height;
    finalMat.uniforms.glowPos.value.set(p.x * 0.5 + 0.5, p.y * 0.5 + 0.5, 0);
    finalMat.uniforms.glowColor.value.set(1.0, 0.62, 0.26).multiplyScalar(state.lampLevel * 1.1);
    quad.material = finalMat; renderer.setRenderTarget(null); renderer.render(quadScene, quadCam);
  }
  /** Draw story time t completely. Deterministic: a fixed number of passes with a fixed sample sequence. */
  function setTime(t, passes = quality.passes, override) {
    pose(Math.max(0, Math.min(film.duration, t)), override);
    begin();
    for (let i = 0; i < passes; i++) drawPass(i, passes);
    present(passes, passes);
    renderer.getContext().finish();
  }
  const round = (v) => Math.round(v * 1e4) / 1e4;
  function digest() { return JSON.stringify({ t: round(state.t), deg: round(state.deg), lamp: round(state.lampLevel), eye: state.st.eye.map(round), panels: Object.fromEntries(Object.entries(state.frames).map(([k, f]) => [k, [...f.o, ...f.x, ...f.y].map(round)])) }); }
  setSize(opts.width || 1280, opts.height || 720);
  return { K, film, duration: film.duration, setTime, setSize, pose, digest, orbit, drawPass, begin, present, renderer, state: () => state, degAt: (t) => stageAt(K.spec, t).deg };
}

/** Plain tinted art for specs that bring no art module: flat color, hatch and a border, seeded per panel. */
export function defaultArt(P, seed) {
  const hues = ['#c9684f', '#d99a55', '#5d8a86', '#465a8c', '#8a6a93', '#7f955f'];
  const c = P.kind === 'page' ? '#efe4cf' : hues[seed % hues.length], b = artBox(P, 2);
  let s = `<rect x="${b[0]}" y="${b[1]}" width="${b[2] - b[0]}" height="${b[3] - b[1]}" fill="${c}"/>`;
  if (P.kind !== 'page') for (let x = b[0] - (b[3] - b[1]); x < b[2]; x += 3) s += `<path d="M${x} ${b[1]}l${b[3] - b[1]} ${b[3] - b[1]}" stroke="#fff6e4" stroke-width="0.35" opacity="0.35"/>`;
  return s + `<path d="M${P.outline.map((p) => p.join(' ')).join('L')}Z" fill="none" stroke="#fff6e4" stroke-width="1.4" opacity="0.8"/>`;
}

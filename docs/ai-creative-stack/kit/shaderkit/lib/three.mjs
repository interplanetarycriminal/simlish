// Emit a small ES module that wraps one assembled study for three.js 0.187.
//   node lib/three.mjs <id> --out study.js
// The module exports: source, uniformDefaults, createMaterial(THREE, values?), createFullscreen(THREE, values?)
// -> { scene, camera, material, resize(w, h) }, and createTexture(THREE, renderer, w, h, values?)
// -> { texture, target, render(values?) } for use as a map on any mesh.
import { writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { assemble, loadHosts } from './assemble.mjs';

const TYPES = { float: 'f', int: 'i', uint: 'i', bool: 'b', vec2: 'v2', vec3: 'v3', vec4: 'v4' };

/** Uniforms as they are declared in the source, with array forms refused. */
export function declared(source) {
  const bare = source.replace(/\/\*[\s\S]*?\*\//g, '').replace(/\/\/[^\n]*/g, ''), out = [];
  for (const m of bare.matchAll(/^[ \t]*uniform\s+(?:(?:highp|mediump|lowp)\s+)?(\w+)\s+([^;]+);/gm)) for (const n of m[2].split(',')) out.push({ type: m[1], name: n.trim() });
  return out;
}

export function emit(id, { drop = [] } = {}) {
  const a = assemble(id);
  if (!a.hosted) throw new Error(`${a.id}: compiles, not hosted`);
  if (a.passes.length > 1) throw new Error(`${a.id}: ${a.passes.length} passes; the wrapper covers single-pass studies`);
  const uniforms = declared(a.source);
  const odd = uniforms.find((u) => !(u.type in TYPES) || /\[/.test(u.name));
  if (odd) throw new Error(`${a.id}: uniform ${odd.type} ${odd.name} is outside this wrapper`);
  const zero = { float: 0, int: 0, uint: 0, bool: 0, vec2: [0, 0], vec3: [0, 0, 0], vec4: [0, 0, 0, 0] };
  const list = uniforms.filter((u) => !drop.includes(u.name)).map((u) => ({ ...u, value: u.name === 'uResolution' ? [1, 1] : a.defaults[u.name] ?? zero[u.type] }));
  const out = (a.source.match(/^\s*(?:layout\s*\([^)]*\)\s*)?out\s+(?:(?:highp|mediump)\s+)?vec4\s+(\w+)\s*;/m) || [])[1];
  if (!out) throw new Error(`${a.id}: no vec4 output found`);
  const body = a.source.replace(/^#version[^\n]*\n/, '');
  return `// ${a.id}, wrapped for three.js 0.187 by kit/shaderkit/lib/three.mjs. The license header is inside \`source\`.
export const id = ${JSON.stringify(a.id)};
export const uniformList = ${JSON.stringify(list)};
export const uniformDefaults = Object.fromEntries(uniformList.map((u) => [u.name, u.value]));
export const source = ${JSON.stringify(body)};
// The study writes display-encoded color. Into an sRGB texture three encodes again, so decode first.
export const linearSource = source.replace(/void\\s+main\\s*\\(\\s*(?:void)?\\s*\\)/, 'void studyMain()') + \`
void main() {
    studyMain();
    vec3 c = clamp(${out}.rgb, 0., 1.);
    ${out} = vec4(mix(c / 12.92, pow((c + .055) / 1.055, vec3(2.4)), step(.04045, c)), 1.);
}
\`;
const vertexShader = 'void main() { vec2 p = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2)); gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0); }';
function toValue(THREE, u, v) {
  if (u.type === 'vec2') return new THREE.Vector2(...v);
  if (u.type === 'vec3') return new THREE.Vector3(...v);
  if (u.type === 'vec4') return new THREE.Vector4(...v);
  return v;
}
export function setUniforms(THREE, material, values) {
  for (const u of uniformList) if (u.name in values) material.uniforms[u.name].value = toValue(THREE, u, values[u.name]);
}
export function createMaterial(THREE, values = {}, { linear = false } = {}) {
  const uniforms = Object.fromEntries(uniformList.map((u) => [u.name, { value: toValue(THREE, u, values[u.name] ?? u.value) }]));
  return new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader, fragmentShader: linear ? linearSource : source, uniforms, depthTest: false, depthWrite: false, toneMapped: false, blending: THREE.NoBlending });
}
export function createFullscreen(THREE, values = {}, options = {}) {
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(new Float32Array(9), 3));
  const material = createMaterial(THREE, values, options), mesh = new THREE.Mesh(geometry, material);
  mesh.frustumCulled = false;
  const scene = new THREE.Scene(), camera = new THREE.Camera();
  scene.add(mesh);
  return { scene, camera, material, resize: (w, h) => material.uniforms.uResolution?.value.set(w, h) };
}
export function createTexture(THREE, renderer, w, h, values = {}) {
  const pass = createFullscreen(THREE, values, { linear: true });
  pass.resize(w, h);
  const target = new THREE.WebGLRenderTarget(w, h, { depthBuffer: false, colorSpace: THREE.SRGBColorSpace });
  const render = (more = {}) => {
    setUniforms(THREE, pass.material, more);
    const old = renderer.getRenderTarget();
    renderer.setRenderTarget(target); renderer.render(pass.scene, pass.camera); renderer.setRenderTarget(old);
    return target.texture;
  };
  render();
  return { texture: target.texture, target, material: pass.material, render };
}
`;
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  const id = process.argv[2], at = process.argv.indexOf('--out');
  if (!id) { console.error('three.mjs <id> [--out study.js]'); process.exit(3); }
  await loadHosts();
  try {
    const t = emit(id);
    if (at > 0) writeFileSync(process.argv[at + 1], t); else process.stdout.write(t);
  } catch (e) { console.error(e.message); process.exit(3); }
}

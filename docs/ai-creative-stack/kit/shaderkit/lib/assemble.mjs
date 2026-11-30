// The public API of shaderkit, for other tools and pages builders. Names and shapes here are fixed.
//
//   loadIndex({ root }?)            -> { repository, commit, license, studies, kinds, notices, list: [study, ...] }
//   assemble(id, opts?)             -> { id, study, source, passes, uniforms, defaults, notices, hosted, header }
//   loadHosts()                     -> registers lib/hosts.mjs when it exists; returns true or false
//
// `source` is the fragment shader of the last pass. `passes` lists every pass in draw order:
//   { name, vert|null, frag, draw: 'triangle' | { points: n*n, grid: n }, target: 'screen' | { size, format }, blend, uniforms }
// A null `vert` means the full-screen triangle. A pass with a target is read by the next one through `sampler`.
// `uniforms` is [{ type, name, note }], `defaults` is { name: value } without uResolution.
// `hosted` says who wrote the entry point: 'study', 'upstream', 'kit', or null for a module that only compiles.
//
// Hosts drop in as lib/hosts.mjs, which must export
//   host(study, { read }) -> null | { glsl, recipe?, defines?, defaults?, uniforms? }
// where glsl is everything after the upstream parts: uniforms, `out vec4 fragColor;` and main().
// `recipe` replaces the list of upstream files, `defines` is [[name, value]], `read(file)` gives upstream text.
import { existsSync } from 'node:fs';
import { join } from 'node:path';
import { KIT, NOTICES, assembleText, buildIndex, find, openLibrary, parseUniforms } from './catalog.mjs';

let hosts = null;
export function registerHosts(mod) { hosts = mod; }
export async function loadHosts() {
  const file = join(KIT, 'lib', 'hosts.mjs');
  if (!hosts && existsSync(file)) hosts = await import('./hosts.mjs');
  return !!hosts;
}

const libraries = new Map();
function library(root) {
  const key = root || '';
  if (!libraries.has(key)) { const lib = openLibrary(root); libraries.set(key, { lib, index: buildIndex(lib) }); }
  return libraries.get(key);
}

export function indexDocument(lib, index) {
  const kinds = {};
  for (const s of index) kinds[s.kind] = (kinds[s.kind] || 0) + 1;
  return {
    repository: lib.pin.repository, commit: lib.pin.commit, license: lib.pin.license, copyright: lib.pin.copyright,
    studies: index.length, kinds, withMain: index.filter((s) => s.hasMain).length,
    notices: Object.fromEntries(Object.entries(NOTICES).map(([k, v]) => [k, { title: v.title, license: v.license, anchor: `THIRD_PARTY_NOTICES.md#${v.anchor}` }])),
    list: index,
  };
}

export function loadIndex({ root } = {}) {
  const { lib, index } = library(root);
  return indexDocument(lib, index);
}

export function assemble(id, opts = {}) {
  const { lib, index } = opts.lib ? { lib: opts.lib, index: opts.index || buildIndex(opts.lib) } : library(opts.root);
  const study = typeof id === 'object' ? id : find(index, id);
  const host = study.kind === 'module' && opts.host !== false ? (opts.host || hosts?.host?.(study, { read: lib.read }) || null) : null;
  const built = assembleText(lib, study, host);
  const defaults = { ...study.defaults, ...(host?.defaults || {}), ...(built.defaults || {}) };
  const uniforms = host?.uniforms || parseUniforms(built.source);
  const passes = [];
  if (study.collection === 'interfaces' && built.caustic) {
    passes.push({ name: 'caustic', vert: built.caustic.vert, frag: built.caustic.frag, draw: { points: 384 * 384, grid: 384 }, target: { size: 256, format: 'RGBA16F' }, blend: 'add', sampler: 'uReceiver', uniforms: { uGrid: 384, uMapSize: 256 } });
  }
  passes.push({ name: 'image', vert: null, frag: built.source, draw: 'triangle', target: 'screen', blend: null, uniforms: defaults });
  return { id: study.id, study, source: built.source, passes, uniforms, defaults, notices: study.notices.map((k) => ({ id: k, ...NOTICES[k], test: undefined })), hosted: built.hosted, header: built.header, caustic: built.caustic ? { ...built.caustic, grid: 384, map: 256 } : null };
}

/** What host.js `load` wants. */
export function hostSpec(a, uniforms = {}) {
  return { frag: a.source, uniforms: { ...a.defaults, ...uniforms }, ...(a.caustic ? { caustic: a.caustic } : {}) };
}

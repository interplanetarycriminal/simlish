// Hosts for the function modules: which files there are, how one is assembled, and how to switch the
// hosted function off so that a test can tell whether the picture depends on it. The contract with
// lib/assemble.mjs is host(study, { read }).
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { KIT, buildIndex, find, openLibrary } from './catalog.mjs';

export const HOSTS = join(KIT, 'hosts');
const text = (name) => readFileSync(join(HOSTS, name), 'utf8').replace(/\r\n/g, '\n');
const fileOf = (id) => `${id.replace('/', '-')}.glsl`;

export const DEFAULTS = { uLightAzimuth: 0, uOrbit: 0, uDebug: 0 };
export const UNIFORMS = [
  { type: 'float', name: 'uLightAzimuth', note: 'radians added to the key light' },
  { type: 'float', name: 'uOrbit', note: 'radians added to the camera' },
  { type: 'int', name: 'uDebug', note: '0 beauty, 1 normal, 2 object mask and hit distance' },
];

/** Ids that have an original host file. Sculpt 21 to 28 use upstream's own example instead. */
export function hosted() {
  return readdirSync(HOSTS).filter((f) => /^(sculpt|materials)-\d\d_.*\.glsl$/.test(f)).map((f) => f.slice(0, -5).replace('-', '/')).sort();
}
export const hasHost = (id) => existsSync(join(HOSTS, fileOf(id)));

export function host(study) {
  if (!hasHost(study.id)) return null;
  return { glsl: `${text('_head.glsl')}\n${text(fileOf(study.id))}\n${text('_studio.glsl')}`, defaults: { ...DEFAULTS }, uniforms: UNIFORMS };
}

const library = openLibrary();
const index = buildIndex(library);
export const studyOf = (id) => find(index, id);
export const HEAD = '#version 300 es\nprecision highp float;\nprecision highp int;\n';

/** The upstream part of a hosted study, in order, with no version lines. `mutate` edits one file's text. */
export function moduleText(id, mutate = (file, t) => t) {
  return studyOf(id).recipe.map((f) => mutate(f, library.read(f)).replace(/^#version[^\n]*\n/, '')).join('\n');
}
export function hostText(id) { return text(fileOf(id)); }
export const headText = () => text('_head.glsl');
export const studioText = () => text('_studio.glsl');

/** What "off" means for the hosted function: one statement that flattens its result. */
const OFF = {
  'sculpt/01_terrace': ['terrace', 'r.h = x; r.water = x - 1.;'],
  'sculpt/03_crater': ['craterField', 'r.h = 0.; r.zone = 9.;'],
  'sculpt/07_knurl': ['knurl', 'r.h = 0.;'],
  'sculpt/10_weave': ['weave', 'r.h = 0.; r.warp = 0.;'],
};
export function moduleOff(id) {
  const rule = OFF[id];
  if (!rule) throw new Error(`no off rule for ${id}`);
  const [fn, body] = rule;
  return (file, t) => {
    const m = t.match(new RegExp(`^(\\w+)\\s+${fn}\\(([^)]*)\\)\\s*\\{`, 'm'));
    if (!m) return t;
    const names = m[2].split(',').map((x) => x.trim().split(/\s+/).pop()).join(', ');
    return `#define ${fn} ${fn}_upstream\n${t}\n#undef ${fn}\n${m[1]} ${fn}(${m[2]}) { ${m[1]} r = ${fn}_upstream(${names}); ${body} return r; }\n`;
  };
}

/** Assemble with replacements, for tests and bakes. */
export function assembleHost(id, { mutate, hostSource } = {}) {
  return `${HEAD}${moduleText(id, mutate)}\n${headText()}\n${hostSource ?? hostText(id)}\n${studioText()}`;
}

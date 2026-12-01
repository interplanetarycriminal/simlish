// The catalogue of studies: what each vendored file is, how to assemble it, and which third-party
// notices must travel with it. Everything is read from the pinned sources.
import { createHash } from 'node:crypto';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

export const KIT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
export const LIBRARY = resolve(KIT, '../../library/glsl-studies');
const REPO = 'https://github.com/gokayfem/glsl-studies';
const HEAD = '#version 300 es\nprecision highp float;\nprecision highp int;\n';
const MODULES = { volumes: 'scene', interfaces: 'scene', sculpt: 'module', materials: 'module' };
const SCULPT_TOOLS = ['21_edge_finish', '22_local_scrape', '23_profile_engrave', '24_outline_stamp', '25_stepped_pocket', '26_fitted_inlay', '27_pinch_crease', '28_scallop_gouge'];
const FIBRE_CAMERAS = {
  '01': [[0, 0.18, 2.55], [0, 0.12, 0], 35, 0.65], '02': [[0.15, 0.10, 2.35], [0, 0, 0], 36, 0.40], '03': [[0.25, 0.32, 2.45], [0, 0, 0], 36, 0.85],
  '04': [[0.10, 0.42, 2.25], [0, 0, 0], 34, 0.50], '05': [[0.20, 0.22, 2.45], [0.05, 0, 0], 35, 1.15], '06': [[0.15, 0.25, 2.30], [0, 0, 0], 35, 0.35],
  '07': [[0.30, 1.05, 3.45], [0.08, 0, 0], 35, 0.30], '08': [[0.15, 0.25, 2.55], [0, 0.10, 0], 35, 0.45], '09': [[0.22, 0.28, 2.40], [0.05, 0, 0], 35, 0.35],
  '10': [[0, 1.05, 2.45], [0, -0.08, 0], 36, 0.90],
};

export const sha256 = (data) => createHash('sha256').update(data).digest('hex');

/** A library root holds PIN.json and upstream/. Tests pass a synthetic one. */
export function openLibrary(root = LIBRARY) {
  const pin = JSON.parse(readFileSync(join(root, 'PIN.json'), 'utf8'));
  const up = join(root, 'upstream');
  const cache = new Map();
  const read = (file) => {
    if (!cache.has(file)) cache.set(file, readFileSync(join(up, file), 'utf8').replace(/\r\n/g, '\n'));
    return cache.get(file);
  };
  return { root, up, pin, read, fresh: (file) => readFileSync(join(up, file)) };
}

/** Third-party code found by its shape in the source, not by what a document says. */
export const NOTICES = {
  'hoskins-hash': { title: 'David Hoskins, Hash without Sine (MIT)', anchor: 'david-hoskins--hash-without-sine', license: 'MIT',
    test: (s) => /0?\.103[01]\b/.test(s) && /\b(?:33\.33|19\.19)\b/.test(s) },
  'hill-aces': { title: 'Stephen Hill, ACES fitted transform, via Baking Lab (MIT, MJP)', anchor: 'stephen-hill--aces-fitted-transform', license: 'MIT',
    test: (s) => /0?\.59719/.test(s) && /1\.60475/.test(s) },
  'narkowicz-aces': { title: 'Krzysztof Narkowicz, ACES filmic curve (CC0 or MIT)', anchor: 'krzysztof-narkowicz--aces-filmic-tone-mapping-curve', license: 'CC0',
    test: (s) => /(?<![\d.])2\.51\b[\s\S]{0,60}(?<![\d.])0?\.03\b[\s\S]{0,140}(?<![\d.])2\.43\b[\s\S]{0,60}(?<![\d.])0?\.59\b/.test(s) },
  'quilez-distance': { title: 'Inigo Quilez, box and capped-cylinder distances (MIT)', anchor: 'inigo-quilez--box-and-capped-cylinder-distance-functions', license: 'MIT',
    test: (s) => /length\s*\(\s*max\s*\([^;]{1,60}0?\.0?\s*\)\s*\)\s*\+\s*min\s*\(\s*max\s*\(/.test(s) || /min\s*\(\s*max\s*\([^;]{1,60}\)\s*,\s*0?\.0?\s*\)\s*\+\s*length\s*\(\s*max\s*\(/.test(s) },
  'quilez-smin': { title: 'Inigo Quilez, quadratic distance blends (MIT)', anchor: 'quadratic-distance-blends', license: 'MIT',
    test: (s) => /max\(\s*\w+\s*-\s*abs\(\s*\w+\s*-\s*\w+\s*\)\s*,\s*0?\.0?\s*\)/.test(s) },
  'quilez-voronoi': { title: 'Inigo Quilez, Voronoi edges (MIT)', anchor: 'voronoi-edges', license: 'MIT',
    test: (s) => /\br\s*-\s*mr\b/.test(s) || /\(\s*mr\s*\+\s*r\s*\)/.test(s) },
  'quilez-roundcone': { title: 'Inigo Quilez, round cone (MIT)', anchor: 'round-cone-and-ellipsoid', license: 'MIT', test: (s) => /\w*RoundCone\s*\(/.test(s) },
  'quilez-ellipsoid': { title: 'Inigo Quilez, ellipsoid bound (MIT)', anchor: 'round-cone-and-ellipsoid', license: 'MIT',
    test: (s) => /k0\s*\*\s*\(\s*k0\s*-\s*1/.test(s) },
  'appleby-fmix32': { title: 'Austin Appleby, MurmurHash3 finalizer rounds (public domain)', anchor: 'austin-appleby--murmurhash3-finalizer', license: 'public domain',
    test: (s) => /(\w+)\s*\^?=?[^;\n]{0,16}>>\s*16u[\s\S]{0,60}\*=?\s*2246822(?:507|519)u[\s\S]{0,90}>>\s*13u[\s\S]{0,60}3266489(?:909|917)u/.test(s) },
};

/** What upstream says: the ranges in THIRD_PARTY_NOTICES.md and the links in each credit.md entry. */
function upstreamSays(id, entry = '') {
  const [c, rest] = id.split('/');
  const n = Number(rest.slice(0, 2));
  const out = [];
  const inRange = (a, b) => n >= a && n <= b;
  if (['sculpt', 'materials', 'fur', 'fibres', 'leaves', 'terrain', 'liquids', 'ice', 'plants'].includes(c)
    || (c === 'mechanical' && n === 11) || (c === 'construction' && inRange(1, 9)) || (c === 'textiles' && inRange(5, 14))
    || (c === 'wear' && inRange(10, 16)) || (c === 'animal' && inRange(1, 2))) out.push('hoskins-hash');
  if (c === 'terrain') out.push('hill-aces');
  if (['fibres', 'leaves'].includes(c) || (c === 'fur' && inRange(1, 9)) || (c === 'mechanical' && inRange(1, 10))) out.push('narkowicz-aces');
  if (['sculpt', 'materials'].includes(c)) out.push('quilez-distance', 'quilez-smin', 'quilez-voronoi');
  if (c === 'materials' && n === 14) out.push('quilez-roundcone');
  if ((c === 'materials' && n === 12) || (c === 'fur' && n !== 4)) out.push('quilez-ellipsoid');
  if ((c === 'animal' && n === 13) || (c === 'minerals' && inRange(1, 9))) out.push('appleby-fmix32');
  for (const [k, v] of Object.entries(NOTICES)) if (k !== 'quilez-roundcone' && k !== 'quilez-ellipsoid' && entry.includes(`#${v.anchor})`)) out.push(k);
  return [...new Set(out)];
}

export function parseUniforms(source) {
  const out = [];
  for (const m of source.matchAll(/^[ \t]*uniform\s+(?:(?:highp|mediump|lowp)\s+)?(\w+)\s+([^;]+);(?:[ \t]*\/\/[ \t]*(.*))?/gm)) {
    for (const name of m[2].split(',')) out.push({ type: m[1], name: name.trim(), note: (m[3] || '').trim().slice(0, 90) || undefined });
  }
  return out;
}

function defaults(collection, n, uniforms) {
  const zero = { float: 0, int: 0, uint: 0, bool: 0, vec2: [0, 0], vec3: [0, 0, 0], vec4: [0, 0, 0, 0] };
  const d = {};
  for (const u of uniforms) if (u.name !== 'uResolution' && u.type in zero) d[u.name] = zero[u.type];
  const put = (o) => { for (const [k, v] of Object.entries(o)) if (k in d) d[k] = v; };
  if (collection === 'fibres') { const [p, t, f, l] = FIBRE_CAMERAS[n]; put({ uCamPos: p, uCamTarget: t, uCamFov: f, uInternalLight: l, uLightMask: 7, uExposure: 1 }); }
  // Upstream's fur studies 04 and 05 have no fallback camera. Ours is the one 01 and 02 fall back to.
  if (collection === 'fur') put({ uBgColor: [-1, -1, -1], uDensity: 1, uLength: 1, uCamPos: [0.42, 0.48, 2.55], uCamFov: 34 });
  if (collection === 'volumes') put({ uTime: 1.4 });
  return d;
}

/** The ordered list of upstream files that make one shader. */
export function recipe(collection, n, file) {
  const lib = (x) => `${collection}/lib/${x}.glsl`;
  if (collection === 'volumes') {
    const k = Number(n);
    if (k <= 20) return [lib('00_common'), file, `volumes/examples/${k <= 10 ? 'render' : 'components'}.glsl`];
    return [lib('00_common'), 'volumes/examples/experiment_common.glsl', file, 'volumes/examples/experiment_render.glsl'];
  }
  if (collection === 'interfaces') return [lib('00_common'), file, 'interfaces/examples/transport.glsl', 'interfaces/examples/render.glsl'];
  if (collection === 'sculpt' && Number(n) >= 21) {          // sculpt/TOOLS.md, "Reproducing the gallery"
    return [lib('00_common'), lib('16_damgroove'), ...SCULPT_TOOLS.map(lib), 'sculpt/examples/tool_studies.glsl'];
  }
  if (collection === 'sculpt' || collection === 'materials') {
    const r = [lib('00_common'), lib('00_fibre')];
    if (collection === 'sculpt' && (n === '13' || n === '18')) r.push(lib('12_facetnoise'));
    return [...r, file];
  }
  return [file];
}

export function buildIndex(lib) {
  const entries = new Map((existsSync(join(lib.up, 'credit.md')) ? lib.read('credit.md') : '').split(/^#### Shader /m).slice(1).map((t) => [t.slice(1, t.indexOf('`', 1)), t]));
  const studies = [];
  for (const file of Object.keys(lib.pin.files).sort()) {
    const m = file.match(/^([a-z]+)\/lib\/(\d\d)_(.+)\.glsl$/);
    if (!m || m[2] === '00') continue;
    const [, collection, n, stem] = m;
    const source = lib.read(file);
    const kind = MODULES[collection] || 'standalone';
    const upstreamHost = kind === 'scene' || (collection === 'sculpt' && Number(n) >= 21);
    const parts = recipe(collection, n, file).filter((p) => p in lib.pin.files);
    const whole = parts.map((p) => lib.read(p)).join('\n');
    const uniforms = parseUniforms(kind === 'module' && !upstreamHost ? source : whole);
    const id = `${collection}/${n}_${stem}`;
    const found = Object.keys(NOTICES).filter((k) => NOTICES[k].test(whole));
    const anchor = `shader-${collection}-lib-${n}-${stem.replace(/_/g, '-')}`;
    const entry = entries.get(anchor.slice(7)) || '';
    const listed = upstreamSays(id, entry);
    // Upstream credits the box distance as a mathematical method in many files, without asking for the notice.
    const method = entry.includes('](#distance-formulas)') && found.includes('quilez-distance') && !listed.includes('quilez-distance');
    studies.push({
      id, collection, title: stem.replace(/_/g, ' '), file, kind, hasMain: /void\s+main\s*\(/.test(source), lines: source.split('\n').length - 1,
      uniforms, defaults: defaults(collection, n, uniforms),
      recipe: parts, defines: collection === 'sculpt' && upstreamHost ? [['TOOL_STUDY', n]] : undefined, hosted: kind === 'standalone' ? 'study' : upstreamHost ? 'upstream' : null, credit: entry ? `credit.md#${anchor}` : null,
      notices: [...new Set([...listed, ...found])].sort(),
      noticesFoundInCode: found, noticesListedUpstream: listed.sort(),
      creditedAsMethod: method || undefined, codeNotListed: found.filter((k) => !listed.includes(k) && !(method && k === 'quilez-distance')), listedNotFound: listed.filter((k) => !found.includes(k)),
    });
  }
  return studies;
}

export function find(index, id) {
  const s = index.find((x) => x.id === id || x.file === id || x.id.replace(/_.*/, '') === id) || index.find((x) => x.id.startsWith(id));
  if (!s) throw new Error(`no study matches "${id}"`);
  return s;
}

export function header(lib, s) {
  const p = lib.pin;
  return [
    `// Study ${s.id} from GLSL Studies by Gokay Aydogan, ${REPO}`,
    `// Commit ${p.commit} (${p.commit_date.slice(0, 10)}). MIT License. ${p.copyright.normalize('NFD').replace(/[̀-ͯ]/g, '')}`,
    `// Keep the MIT license text (LICENSE) and the notices below with any copy.`,
    s.credit ? `// Credits: ${s.credit}` : '// Credits: upstream has no per-file credit entry for this study.',
    ...(s.notices.length ? ['// Third-party notices that apply (THIRD_PARTY_NOTICES.md):', ...s.notices.map((k) => `//   ${NOTICES[k].title}`)] : ['// No third-party notice applies by upstream list or by code pattern.']),
    `// Assembled by kit/shaderkit from: ${s.recipe.join(', ')}`,
  ].join('\n') + '\n';
}

/**
 * One self-contained fragment shader as text, with who hosts it: 'study' (it has its own main), 'upstream'
 * (a renderer the repository ships), 'kit' (a host of ours) or null (a module that only compiles).
 */
export function assembleText(lib, s, host = null) {
  if (host?.recipe) s = { ...s, recipe: host.recipe };
  const head = header(lib, s);
  const parts = s.recipe.map((f) => lib.read(f));
  if (s.kind === 'standalone') return { source: parts[0].replace(/^(#version 300 es[^\n]*\n)/, (m) => m + head), header: head, hosted: 'study' };
  const defines = [...(s.defines || []), ...(host?.defines || [])].map(([k, v]) => `#define ${k} ${v}\n`).join('');
  const body = parts.map((t) => t.replace(/^#version[^\n]*\n/, '')).join('\n');
  if (s.kind === 'scene' || s.hosted === 'upstream') {
    const out = { source: HEAD + defines + head + body, header: head, hosted: 'upstream' };
    if (s.collection === 'interfaces') {
      const upTo = s.recipe.slice(0, 3).map((f) => lib.read(f)).join('\n');
      out.caustic = { vert: HEAD + head + upTo + '\n' + lib.read('interfaces/examples/receiver.vert.glsl'), frag: HEAD + lib.read('interfaces/examples/receiver.frag.glsl') };
    }
    return out;
  }
  if (host) return { source: `${HEAD}${defines}${head}${body}\n// Host: original, from kit/shaderkit. The code above is upstream's.\n${host.glsl}\n`, header: head, hosted: 'kit' };
  return { source: `${HEAD}${defines}${head}${body}\n// Host: none. This entry point only proves that the module compiles.\nout vec4 fragColor;\nvoid main() { fragColor = vec4(0.5, 0.5, 0.5, 1.0); }\n`, header: head, hosted: null };
}

/** The text alone. */
export const assemble = (lib, s) => assembleText(lib, s).source;

export function checkHash(lib, s) {
  for (const f of s.recipe) {
    const want = lib.pin.files[f];
    if (!want) return ['UNKNOWN', `${f} is not in PIN.json`];
    const got = sha256(lib.fresh(f));
    if (got !== want.sha256) return ['FAIL', `${f} differs from PIN.json`];
  }
  return ['PASS', `${s.recipe.length} file(s)`];
}

/** Every notice that applies must be named in the header of the assembled shader. */
export function checkNotices(s, text) {
  const missing = s.notices.filter((k) => !text.includes(NOTICES[k].title));
  const found = Object.keys(NOTICES).filter((k) => NOTICES[k].test(text) && !text.includes(NOTICES[k].title));
  const all = [...new Set([...missing, ...found])];
  return all.length ? ['FAIL', `missing: ${all.join(', ')}`] : ['PASS', s.notices.join(', ') || 'none apply'];
}

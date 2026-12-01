// preset.mjs: the frozen-preset contract for tunepanel, shared by the browser and Node.
// Canonical JSON, spec hashing, value coercion (clamp and snap), freeze, validate and applyPreset.
// No dependencies. SHA-256 comes from node:crypto in Node, Web Crypto in the browser, and a small
// pure-JS fallback when neither is available (an insecure http origin). All three give identical hex.

export const FORMAT = 'kit.tunepanel/1';
export const PARAM_TYPES = ['number', 'boolean', 'color', 'select', 'text', 'vec2', 'vec3'];
export const LAYOUT_TYPES = ['folder', 'button', 'monitor', 'separator'];
const AXES = { vec2: ['x', 'y'], vec3: ['x', 'y', 'z'] };

export class PresetError extends Error {
  constructor(errors, message) {
    super(message || `preset rejected: ${errors.map((e) => `${e.code}${e.key ? ` (${e.key})` : ''}`).join(', ')}`);
    this.name = 'PresetError';
    this.errors = errors;
  }
}

// ---------- hashing ----------
const IS_NODE = typeof process !== 'undefined' && !!process.versions?.node;
const nodeCrypto = IS_NODE ? await import('node:crypto') : null;

export function hashBackend() {
  if (nodeCrypto) return 'node:crypto';
  if (globalThis.crypto?.subtle) return 'webcrypto';
  return 'js';
}

const toHex = (bytes) => Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');

export async function sha256Hex(text) {
  const bytes = new TextEncoder().encode(text);
  if (nodeCrypto) return nodeCrypto.createHash('sha256').update(bytes).digest('hex');
  if (globalThis.crypto?.subtle) return toHex(new Uint8Array(await globalThis.crypto.subtle.digest('SHA-256', bytes)));
  return sha256Js(bytes);
}

// Plain SHA-256 (FIPS 180-4) for contexts without Web Crypto. Exported so the test can compare it.
const K = new Uint32Array([
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5, 0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3,
  0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174, 0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
  0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13,
  0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
  0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208,
  0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2]);
export function sha256Js(bytes) {
  const len = bytes.length;
  const padded = new Uint8Array(((len + 9 + 63) >> 6) << 6);
  padded.set(bytes);
  padded[len] = 0x80;
  const view = new DataView(padded.buffer);
  view.setUint32(padded.length - 8, Math.floor(len / 0x20000000));
  view.setUint32(padded.length - 4, (len << 3) >>> 0);
  const H = new Uint32Array([0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19]);
  const W = new Uint32Array(64);
  const rotr = (x, n) => (x >>> n) | (x << (32 - n));
  for (let off = 0; off < padded.length; off += 64) {
    for (let i = 0; i < 16; i++) W[i] = view.getUint32(off + i * 4);
    for (let i = 16; i < 64; i++) {
      const s0 = rotr(W[i - 15], 7) ^ rotr(W[i - 15], 18) ^ (W[i - 15] >>> 3);
      const s1 = rotr(W[i - 2], 17) ^ rotr(W[i - 2], 19) ^ (W[i - 2] >>> 10);
      W[i] = (W[i - 16] + s0 + W[i - 7] + s1) >>> 0;
    }
    let [a, b, c, d, e, f, g, h] = H;
    for (let i = 0; i < 64; i++) {
      const t1 = (h + (rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25)) + ((e & f) ^ (~e & g)) + K[i] + W[i]) >>> 0;
      const t2 = ((rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22)) + ((a & b) ^ (a & c) ^ (b & c))) >>> 0;
      h = g; g = f; f = e; e = (d + t1) >>> 0; d = c; c = b; b = a; a = (t1 + t2) >>> 0;
    }
    H[0] += a; H[1] += b; H[2] += c; H[3] += d; H[4] += e; H[5] += f; H[6] += g; H[7] += h;
  }
  const out = new Uint8Array(32);
  const ov = new DataView(out.buffer);
  H.forEach((v, i) => ov.setUint32(i * 4, v));
  return toHex(out);
}

// ---------- canonical JSON ----------
// Numbers are rounded to 15 significant digits (so 0.1 + 0.2 becomes 0.3) and -0 becomes 0.
// Object keys are sorted by UTF-16 code unit; undefined members are dropped; NaN and Infinity are refused.
export function normNumber(x) {
  if (!Number.isFinite(x)) throw new TypeError(`not a finite number: ${x}`);
  if (x === 0) return 0;
  return Number(x.toPrecision(15));
}

export function canonical(v) {
  if (v === null) return 'null';
  switch (typeof v) {
    case 'number': return JSON.stringify(normNumber(v));
    case 'string': case 'boolean': return JSON.stringify(v);
    case 'object':
      if (Array.isArray(v)) return `[${v.map((x) => (x === undefined ? 'null' : canonical(x))).join(',')}]`;
      return `{${Object.keys(v).filter((k) => v[k] !== undefined).sort().map((k) => `${JSON.stringify(k)}:${canonical(v[k])}`).join(',')}}`;
    default: throw new TypeError(`cannot put a ${typeof v} in canonical JSON`);
  }
}

// The same ordering and number form, indented for files people read. Byte-stable across runtimes.
export function serialise(v, indent = 2) {
  const pad = (n) => ' '.repeat(n * indent);
  const walk = (x, depth) => {
    if (x === null || typeof x !== 'object') return canonical(x);
    if (Array.isArray(x)) {
      if (!x.length) return '[]';
      if (x.every((y) => y === null || typeof y !== 'object')) return `[${x.map((y) => canonical(y)).join(', ')}]`;
      return `[\n${x.map((y) => pad(depth + 1) + walk(y, depth + 1)).join(',\n')}\n${pad(depth)}]`;
    }
    const keys = Object.keys(x).filter((k) => x[k] !== undefined).sort();
    if (!keys.length) return '{}';
    return `{\n${keys.map((k) => `${pad(depth + 1)}${JSON.stringify(k)}: ${walk(x[k], depth + 1)}`).join(',\n')}\n${pad(depth)}}`;
  };
  return walk(v, 0) + '\n';
}

// ---------- spec ----------
export function params(spec) {
  const out = [];
  const walk = (items) => { for (const it of items || []) { if (it.type === 'folder') walk(it.items); else if (PARAM_TYPES.includes(it.type)) out.push(it); } };
  walk(spec?.items);
  return out;
}

export function optionsOf(p) {
  return (p.options || []).map((o) => (o !== null && typeof o === 'object' ? { value: o.value, label: String(o.label ?? o.value) } : { value: o, label: String(o) }));
}

const boundsFrom = (src, fallback) => ({ min: src?.min ?? fallback.min, max: src?.max ?? fallback.max, step: src?.step ?? fallback.step ?? 0 });
export function axesOf(p) {
  return AXES[p.type].map((name, i) => {
    const per = p[name] || (Array.isArray(p.axes) ? p.axes[i] : null);
    const shared = { min: Array.isArray(p.min) ? p.min[i] : p.min, max: Array.isArray(p.max) ? p.max[i] : p.max, step: Array.isArray(p.step) ? p.step[i] : p.step };
    return { name, ...boundsFrom(per, shared) };
  });
}
export function boundsOf(p) { return { min: p.min, max: p.max, step: p.step ?? 0, log: !!p.log }; }

// Problems with a spec itself; mount, freeze and validate refuse a spec with any.
export function checkSpec(spec) {
  const problems = [];
  if (!spec || typeof spec !== 'object' || !Array.isArray(spec.items)) return ['spec must be an object with an items array'];
  const seen = new Set();
  const bounds = (b, where) => {
    if (!Number.isFinite(b.min) || !Number.isFinite(b.max) || !(b.min < b.max)) problems.push(`${where}: needs finite min < max`);
    if (!Number.isFinite(b.step) || b.step < 0) problems.push(`${where}: step must be a number >= 0`);
  };
  const walk = (items, path) => {
    for (const it of items) {
      if (!it || typeof it !== 'object') { problems.push(`${path}: item is not an object`); continue; }
      if (it.type === 'folder') { if (!Array.isArray(it.items)) problems.push(`${path}: folder needs items`); else walk(it.items, `${path}/${it.label || 'folder'}`); continue; }
      if (it.type === 'monitor') { if (typeof it.key !== 'string' || !it.key) problems.push(`${path}: monitor needs a key`); continue; }
      if (LAYOUT_TYPES.includes(it.type)) continue;
      if (!PARAM_TYPES.includes(it.type)) { problems.push(`${path}: unknown item type ${JSON.stringify(it.type)}`); continue; }
      if (typeof it.key !== 'string' || !it.key) { problems.push(`${path}: parameter needs a key`); continue; }
      if (seen.has(it.key)) problems.push(`duplicate key ${it.key}`);
      seen.add(it.key);
      if (it.type === 'number') {
        bounds(boundsOf(it), it.key);
        if (it.log && !(it.min > 0)) problems.push(`${it.key}: log scale needs min > 0`);
      }
      if (AXES[it.type]) axesOf(it).forEach((a) => bounds(a, `${it.key}.${a.name}`));
      if (it.type === 'select') {
        const opts = optionsOf(it);
        if (!opts.length) problems.push(`${it.key}: select needs options`);
        if (opts.some((o) => !['string', 'number', 'boolean'].includes(typeof o.value))) problems.push(`${it.key}: option values must be strings, numbers or booleans`);
      }
      if (it.type === 'text' && it.maxLength !== undefined && !(Number.isInteger(it.maxLength) && it.maxLength > 0)) problems.push(`${it.key}: maxLength must be a positive integer`);
    }
  };
  walk(spec.items, 'items');
  if (!problems.length) {
    for (const p of params(spec)) if (p.default !== undefined && coerce(p, p.default).error) problems.push(`${p.key}: default ${JSON.stringify(p.default)} is not a valid value`);
  }
  return problems;
}
export function assertSpec(spec) {
  const problems = checkSpec(spec);
  if (problems.length) throw new Error(`invalid tunepanel spec: ${problems.join('; ')}`);
}

// The value contract: only what decides which values are legal. Labels, folders, units, buttons,
// monitors and defaults are presentation, so editing them does not invalidate frozen presets.
export function contract(spec) {
  const out = {};
  for (const p of params(spec)) {
    const c = { type: p.type };
    if (p.type === 'number') Object.assign(c, boundsOf(p));
    if (AXES[p.type]) c.axes = axesOf(p).map(({ name, min, max, step }) => ({ name, min, max, step }));
    if (p.type === 'select') c.options = optionsOf(p).map((o) => o.value);
    if (p.type === 'text') c.maxLength = p.maxLength ?? null;
    out[p.key] = c;
  }
  return { format: FORMAT, params: out };
}
export async function specHash(spec) { return sha256Hex(canonical(contract(spec))); }

// ---------- values ----------
const decimals = (n) => {
  const [mant, exp] = String(n).split('e');
  const d = (mant.split('.')[1] || '').length - (exp ? Number(exp) : 0);
  return Math.max(0, d);
};

// Clamp to [min, max] and snap to min + k * step. When max is not on the step grid the top value is the
// last grid point below it. Results are rounded to the decimals of step and min, so 0.1 steps stay exact.
export function snap(v, b) {
  let x = Math.min(b.max, Math.max(b.min, v));
  if (b.step > 0) {
    const n = Math.round((x - b.min) / b.step);
    const d = Math.min(15, Math.max(decimals(b.step), decimals(b.min)));
    const at = (k) => Number((b.min + k * b.step).toFixed(d));
    x = at(n);
    if (x > b.max) x = at(n - 1);
    if (x < b.min) x = at(n + 1);
  }
  return normNumber(x);
}

const isHex6 = (s) => typeof s === 'string' && /^#[0-9a-f]{6}$/.test(s);
function parseColor(raw) {
  if (typeof raw !== 'string') return null;
  let s = raw.trim().toLowerCase();
  if (!s.startsWith('#')) s = '#' + s;
  if (/^#[0-9a-f]{3}$/.test(s)) s = '#' + s.slice(1).split('').map((c) => c + c).join('');
  return isHex6(s) ? s : null;
}
const err = (code, key, message) => ({ code, key, message });

// Lenient: used by the pane and freeze. Turns user input into a legal value (clamp, snap, truncate,
// parse numeric strings, expand #rgb) or returns an error when it cannot.
export function coerce(p, raw) {
  const k = p.key;
  switch (p.type) {
    case 'number': {
      const v = typeof raw === 'string' && raw.trim() !== '' ? Number(raw) : raw;
      if (typeof v !== 'number' || !Number.isFinite(v)) return { error: err('type', k, `expected a number, got ${JSON.stringify(raw)}`) };
      const value = snap(v, boundsOf(p));
      return { value, changed: value !== v };
    }
    case 'boolean':
      if (typeof raw !== 'boolean') return { error: err('type', k, `expected true or false, got ${JSON.stringify(raw)}`) };
      return { value: raw, changed: false };
    case 'color': {
      const value = parseColor(raw);
      if (!value) return { error: err('type', k, `expected a #rrggbb colour, got ${JSON.stringify(raw)}`) };
      return { value, changed: value !== raw };
    }
    case 'select': {
      const opts = optionsOf(p);
      const hit = opts.find((o) => o.value === raw) || opts.find((o) => String(o.value) === String(raw));
      if (!hit) return { error: err('option', k, `${JSON.stringify(raw)} is not one of ${opts.map((o) => JSON.stringify(o.value)).join(', ')}`) };
      return { value: hit.value, changed: hit.value !== raw };
    }
    case 'text': {
      if (typeof raw !== 'string') return { error: err('type', k, `expected a string, got ${JSON.stringify(raw)}`) };
      const value = p.maxLength ? Array.from(raw).slice(0, p.maxLength).join('') : raw;
      return { value, changed: value !== raw };
    }
    default: {
      const axes = axesOf(p);
      let obj = raw;
      if (Array.isArray(raw)) obj = Object.fromEntries(axes.map((a, i) => [a.name, raw[i]]));
      if (!obj || typeof obj !== 'object' || Array.isArray(obj)) return { error: err('type', k, `expected {${axes.map((a) => a.name).join(', ')}}`) };
      const extra = Object.keys(obj).filter((n) => !axes.some((a) => a.name === n));
      if (extra.length) return { error: err('type', k, `unknown axis ${extra.join(', ')}`) };
      const value = {};
      let changed = Array.isArray(raw);
      for (const a of axes) {
        const v = typeof obj[a.name] === 'string' && obj[a.name].trim() !== '' ? Number(obj[a.name]) : obj[a.name];
        if (typeof v !== 'number' || !Number.isFinite(v)) return { error: err('type', k, `${a.name}: expected a number, got ${JSON.stringify(obj[a.name])}`) };
        value[a.name] = snap(v, a);
        if (value[a.name] !== v) changed = true;
      }
      return { value, changed };
    }
  }
}

// Strict: used by validate. A frozen value must already be exactly legal; nothing is repaired.
export function check(p, v) {
  const k = p.key;
  const num = (x, b, where) => {
    if (typeof x !== 'number' || !Number.isFinite(x)) return err('type', k, `${where}expected a number, got ${JSON.stringify(x)}`);
    if (x < b.min || x > b.max) return err('out-of-bounds', k, `${where}${x} is outside [${b.min}, ${b.max}]`);
    if (snap(x, b) !== x) return err('off-step', k, `${where}${x} is not on the step ${b.step} grid from ${b.min}`);
    return null;
  };
  switch (p.type) {
    case 'number': return num(v, boundsOf(p), '');
    case 'boolean': return typeof v === 'boolean' ? null : err('type', k, `expected true or false, got ${JSON.stringify(v)}`);
    case 'color': return isHex6(v) ? null : err('type', k, `expected a lowercase #rrggbb colour, got ${JSON.stringify(v)}`);
    case 'select': {
      const opts = optionsOf(p);
      return opts.some((o) => o.value === v) ? null : err('option', k, `${JSON.stringify(v)} is not one of ${opts.map((o) => JSON.stringify(o.value)).join(', ')}`);
    }
    case 'text':
      if (typeof v !== 'string') return err('type', k, `expected a string, got ${JSON.stringify(v)}`);
      if (p.maxLength && Array.from(v).length > p.maxLength) return err('out-of-bounds', k, `longer than ${p.maxLength} characters`);
      return null;
    default: {
      const axes = axesOf(p);
      if (!v || typeof v !== 'object' || Array.isArray(v)) return err('type', k, `expected {${axes.map((a) => a.name).join(', ')}}`);
      const names = Object.keys(v);
      if (names.length !== axes.length || names.some((n) => !axes.some((a) => a.name === n))) return err('type', k, `expected exactly the axes ${axes.map((a) => a.name).join(', ')}`);
      for (const a of axes) { const e = num(v[a.name], a, `${a.name}: `); if (e) return e; }
      return null;
    }
  }
}

function fallbackDefault(p) {
  switch (p.type) {
    case 'number': return p.min;
    case 'boolean': return false;
    case 'color': return '#000000';
    case 'select': return optionsOf(p)[0]?.value;
    case 'text': return '';
    default: return Object.fromEntries(axesOf(p).map((a) => [a.name, Math.min(a.max, Math.max(a.min, 0))]));
  }
}
export function defaultsOf(spec) {
  const out = {};
  for (const p of params(spec)) {
    const r = coerce(p, p.default !== undefined ? p.default : fallbackDefault(p));
    out[p.key] = r.error ? coerce(p, fallbackDefault(p)).value : r.value;
  }
  return out;
}

// Coerce a whole values object. Missing keys come from defaults; unknown keys and type errors are reported.
export function normalise(spec, values = {}, { fill = true } = {}) {
  const defs = params(spec);
  const known = new Set(defs.map((p) => p.key));
  const errors = []; const adjusted = []; const out = {};
  for (const key of Object.keys(values || {})) if (!known.has(key)) errors.push(err('unknown-key', key, `${key} is not in the spec`));
  const defaults = fill ? defaultsOf(spec) : {};
  for (const p of defs) {
    if (!values || !(p.key in values)) { if (fill) out[p.key] = defaults[p.key]; continue; }
    const r = coerce(p, values[p.key]);
    if (r.error) errors.push(r.error);
    else { out[p.key] = r.value; if (r.changed) adjusted.push({ key: p.key, from: values[p.key], to: r.value }); }
  }
  return { values: out, errors, adjusted };
}

// ---------- presets ----------
const bodyOf = (preset) => ({ format: preset.format, spec_hash: preset.spec_hash, values: preset.values, meta: preset.meta });

export async function freeze(spec, values, meta = {}) {
  assertSpec(spec);
  if (meta === null || typeof meta !== 'object' || Array.isArray(meta)) throw new PresetError([err('format', null, 'meta must be an object')]);
  const n = normalise(spec, values);
  if (n.errors.length) throw new PresetError(n.errors);
  const body = { format: FORMAT, spec_hash: await specHash(spec), values: n.values, meta: JSON.parse(canonical(meta)) };
  return { ...body, sha256: await sha256Hex(canonical(body)) };
}

// Integrity only, no spec needed: does sha256 match the canonical body?
export async function verifySha(preset) {
  try { return preset?.sha256 === await sha256Hex(canonical(bodyOf(preset))); } catch { return false; }
}

export async function validate(spec, preset) {
  assertSpec(spec);
  const errors = [];
  const hash = await specHash(spec);
  if (!preset || typeof preset !== 'object' || Array.isArray(preset)) return { ok: false, errors: [err('format', null, 'preset must be a JSON object')], spec_hash: hash };
  if (preset.format !== FORMAT) errors.push(err('format', null, `format is ${JSON.stringify(preset.format)}, expected ${FORMAT}`));
  const extra = Object.keys(preset).filter((k) => !['format', 'spec_hash', 'values', 'meta', 'sha256'].includes(k));
  if (extra.length) errors.push(err('format', null, `unexpected fields: ${extra.join(', ')}`));
  if (preset.meta !== undefined && (preset.meta === null || typeof preset.meta !== 'object' || Array.isArray(preset.meta))) errors.push(err('format', null, 'meta must be an object'));
  if (preset.spec_hash !== hash) errors.push(err('spec-hash', null, `preset was frozen against spec ${String(preset.spec_hash).slice(0, 12)}, this spec is ${hash.slice(0, 12)}`));
  const values = preset.values;
  if (!values || typeof values !== 'object' || Array.isArray(values)) errors.push(err('format', null, 'values must be an object'));
  else {
    const defs = params(spec);
    for (const key of Object.keys(values)) if (!defs.some((p) => p.key === key)) errors.push(err('unknown-key', key, `${key} is not in the spec`));
    for (const p of defs) {
      if (!(p.key in values)) { errors.push(err('missing-key', p.key, `${p.key} is missing`)); continue; }
      const e = check(p, values[p.key]);
      if (e) errors.push(e);
    }
  }
  if (!(await verifySha(preset))) errors.push(err('sha256', null, 'sha256 does not match the canonical body: the preset was edited after freezing'));
  return { ok: errors.length === 0, errors, spec_hash: hash };
}

// Production path, no UI: spec defaults, then your own defaults, then the approved preset values.
// Throws PresetError on an invalid preset unless { fallback: true }, which returns the defaults instead.
export async function applyPreset(spec, preset, defaults = {}, { fallback = false, onError } = {}) {
  const base = normalise(spec, defaults);
  if (base.errors.length) throw new PresetError(base.errors, 'invalid defaults');
  const r = await validate(spec, preset);
  if (!r.ok) {
    if (!fallback) throw new PresetError(r.errors);
    onError?.(r.errors);
    return base.values;
  }
  return { ...base.values, ...JSON.parse(canonical(preset.values)) };
}

// Value differences between two presets (no spec needed).
export function diffPresets(a, b) {
  const av = a?.values || {}; const bv = b?.values || {};
  const keys = [...new Set([...Object.keys(av), ...Object.keys(bv)])].sort();
  const changes = [];
  for (const key of keys) {
    if (!(key in av)) changes.push({ key, kind: 'added', to: bv[key] });
    else if (!(key in bv)) changes.push({ key, kind: 'removed', from: av[key] });
    else if (canonical(av[key]) !== canonical(bv[key])) changes.push({ key, kind: 'changed', from: av[key], to: bv[key] });
  }
  return { changes, same_spec: a?.spec_hash === b?.spec_hash, meta_changed: canonical(a?.meta ?? {}) !== canonical(b?.meta ?? {}) };
}

#!/usr/bin/env node
// designmd: parse, lint, diff and export DESIGN.md files (tokens in YAML front matter or ```yaml blocks, rationale in Markdown).
// Exports: css, tailwind3, tailwind4, dtcg, and the 3D and motion gap: three, blender, gsap. Also builds a DESIGN.md from
// kit/tokenextract's tokens.json (from-tokens).
// Usage: node designmd.mjs <parse|lint|diff|export|from-tokens> ... (see usage() below). Node 22+, no npm dependencies.
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

export const VERSION = '1.0.0';

// =====================================================================================================
// YAML subset: block maps and lists by indentation, flow [..] and {..}, quoted and plain scalars,
// comments, | and > block scalars. No anchors, aliases, tags or multi-document streams.
// =====================================================================================================
const isObj = (v) => v !== null && typeof v === 'object' && !Array.isArray(v);

function stripComment(s) {
  let q = null;
  for (let i = 0; i < s.length; i++) {
    const ch = s[i];
    if (q === '"') { if (ch === '\\') i++; else if (ch === '"') q = null; continue; }
    if (q === "'") { if (ch === "'") q = null; continue; }
    if (ch === '"' || ch === "'") { if (i === 0 || /[\s:[{,-]/.test(s[i - 1])) q = ch; continue; }
    if (ch === '#' && (i === 0 || s[i - 1] === ' ' || s[i - 1] === '\t')) return s.slice(0, i).trimEnd();
  }
  return s.trimEnd();
}

// Index of the "key: value" colon outside quotes and brackets, or -1.
function findColon(s) {
  let q = null, depth = 0;
  for (let i = 0; i < s.length; i++) {
    const ch = s[i];
    if (q === '"') { if (ch === '\\') i++; else if (ch === '"') q = null; continue; }
    if (q === "'") { if (ch === "'") q = null; continue; }
    if ((ch === '"' || ch === "'") && (i === 0 || /[\s[{,]/.test(s[i - 1]))) { q = ch; continue; }
    if (ch === '[' || ch === '{') depth++;
    else if (ch === ']' || ch === '}') depth--;
    else if (ch === ':' && depth === 0 && (i + 1 === s.length || s[i + 1] === ' ' || s[i + 1] === '\t')) return i;
  }
  return -1;
}

function splitFlow(inner) {
  const out = []; let q = null, depth = 0, cur = '';
  for (let i = 0; i < inner.length; i++) {
    const ch = inner[i];
    if (q) { cur += ch; if (q === '"' && ch === '\\') { cur += inner[++i] ?? ''; continue; } if (ch === q) q = null; continue; }
    if (ch === '"' || ch === "'") { q = ch; cur += ch; continue; }
    if (ch === '[' || ch === '{') depth++;
    if (ch === ']' || ch === '}') depth--;
    if (ch === ',' && depth === 0) { out.push(cur.trim()); cur = ''; continue; }
    cur += ch;
  }
  if (cur.trim()) out.push(cur.trim());
  return out;
}

function readDouble(s) { // s starts with ", returns [string, endIndex]
  let out = '';
  const ESC = { n: '\n', t: '\t', r: '\r', '0': '\0', '"': '"', '\\': '\\', '/': '/', b: '\b', f: '\f', ' ': ' ' };
  for (let i = 1; i < s.length; i++) {
    const ch = s[i];
    if (ch === '"') return [out, i + 1];
    if (ch === '\\') {
      const n = s[++i];
      if (n === 'u') { out += String.fromCharCode(parseInt(s.slice(i + 1, i + 5), 16)); i += 4; }
      else if (n === 'x') { out += String.fromCharCode(parseInt(s.slice(i + 1, i + 3), 16)); i += 2; }
      else out += ESC[n] ?? n;
    } else out += ch;
  }
  return [out, -1];
}
function readSingle(s) {
  let out = '';
  for (let i = 1; i < s.length; i++) {
    if (s[i] === "'") { if (s[i + 1] === "'") { out += "'"; i++; continue; } return [out, i + 1]; }
    out += s[i];
  }
  return [out, -1];
}

function plainScalar(s) {
  if (s === '' || /^(null|Null|NULL|~)$/.test(s)) return null;
  if (/^(true|True|TRUE)$/.test(s)) return true;
  if (/^(false|False|FALSE)$/.test(s)) return false;
  if (/^[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?$/.test(s)) return Number(s);
  if (/^0x[0-9a-fA-F]+$/.test(s)) return parseInt(s, 16);
  return s;
}

export function parseYaml(text, lineOffset = 0) {
  const errors = [];
  const raw = text.replace(/\r\n?/g, '\n').split('\n');
  const lines = [];
  raw.forEach((r, i) => {
    if (/^\s*(#.*)?$/.test(r)) return;
    if (/^ *\t/.test(r)) errors.push({ line: i + 1 + lineOffset, severity: 'error', message: 'tab used for indentation; YAML needs spaces' });
    const indent = r.match(/^[ \t]*/)[0].length;
    lines.push({ indent, text: stripComment(r.slice(indent)), no: i + 1 + lineOffset, ri: i });
  });
  let p = 0;
  const err = (L, message, severity = 'error') => errors.push({ line: L ? L.no : lineOffset + 1, severity, message });
  const isItem = (t) => t === '-' || t.startsWith('- ');

  function parseInline(s, L) {
    s = s.trim();
    if (s[0] === '"' || s[0] === "'") {
      const [str, end] = s[0] === '"' ? readDouble(s) : readSingle(s);
      if (end < 0) err(L, 'unclosed quoted string');
      else if (s.slice(end).trim()) err(L, `unexpected text after quoted string: ${s.slice(end).trim()}`);
      return str;
    }
    if (s[0] === '[') {
      if (!s.endsWith(']')) { err(L, 'unclosed flow sequence'); return s; }
      return splitFlow(s.slice(1, -1)).map((x) => parseInline(x, L));
    }
    if (s[0] === '{') {
      if (/^\{\s*[\w.-]+\s*\}$/.test(s)) { // YAML would read this as a map; DESIGN.md authors mean a token reference.
        err(L, `unquoted token reference ${s}; quote it ("${s}") so YAML parsers do not read a map`, 'warning');
        return s.replace(/\s+/g, '');
      }
      if (!s.endsWith('}')) { err(L, 'unclosed flow map'); return s; }
      const o = {};
      for (const part of splitFlow(s.slice(1, -1))) {
        const c = findColon(part);
        if (c < 0) { err(L, `flow map entry without "key: value": ${part}`); continue; }
        const k = unquoteKey(part.slice(0, c).trim());
        if (Object.hasOwn(o, k)) err(L, `duplicate key "${k}"`);
        else o[k] = parseInline(part.slice(c + 1), L);
      }
      return o;
    }
    return plainScalar(s);
  }
  function unquoteKey(k) {
    if (k[0] === '"') return readDouble(k)[0];
    if (k[0] === "'") return readSingle(k)[0];
    return k;
  }
  function blockScalar(L, ind, header) {
    const chomp = header.includes('-') ? 'strip' : header.includes('+') ? 'keep' : 'clip';
    const body = []; let last = L.ri;
    for (let j = L.ri + 1; j < raw.length; j++) {
      const r = raw[j];
      if (/^\s*$/.test(r)) { body.push(''); continue; }
      if (r.match(/^ */)[0].length <= ind) break;
      body.push(r); last = j;
    }
    while (body.length && body[body.length - 1] === '' && last < L.ri + body.length) body.pop();
    const content = body.filter((x) => x !== '');
    const ci = content.length ? Math.min(...content.map((x) => x.match(/^ */)[0].length)) : 0;
    const ls = body.map((x) => x.slice(ci));
    let out = header[0] === '|' ? ls.join('\n') : ls.reduce((acc, x, i) => acc + (i === 0 ? x : x === '' ? '\n' : (acc.endsWith('\n') ? '' : ' ') + x), '');
    if (chomp === 'clip') out = out.replace(/\n*$/, '\n'); else if (chomp === 'strip') out = out.replace(/\n*$/, '');
    else out += '\n';
    while (p < lines.length && lines[p].ri <= last) p++;
    return out;
  }
  function parseBlock(minIndent) {
    const L = lines[p];
    if (!L || L.indent < minIndent) return null;
    return isItem(L.text) ? parseSeq(L.indent) : parseMap(L.indent);
  }
  function parseMap(ind) {
    const obj = {};
    while (p < lines.length) {
      const L = lines[p];
      if (L.indent < ind) break;
      if (L.indent > ind) { err(L, 'unexpected indentation'); p++; continue; }
      if (isItem(L.text)) { err(L, 'list item where a "key: value" was expected'); p++; continue; }
      const c = findColon(L.text);
      if (c < 0) { err(L, `expected "key: value", got: ${L.text}`); p++; continue; }
      const key = unquoteKey(L.text.slice(0, c).trim());
      const rest = L.text.slice(c + 1).trim();
      const dup = Object.hasOwn(obj, key);
      if (dup) err(L, `duplicate key "${key}"`);
      p++;
      let val;
      if (rest === '') {
        const N = lines[p];
        if (N && N.indent > ind) val = parseBlock(N.indent);
        else if (N && N.indent === ind && isItem(N.text)) val = parseSeq(ind);
        else val = null;
      } else if (/^[|>][-+]?\d*$/.test(rest)) val = blockScalar(L, ind, rest);
      else val = parseInline(rest, L);
      if (!dup) obj[key] = val;
    }
    return obj;
  }
  function parseSeq(ind) {
    const arr = [];
    while (p < lines.length) {
      const L = lines[p];
      if (L.indent < ind) break;
      if (L.indent > ind) { err(L, 'unexpected indentation'); p++; continue; }
      if (!isItem(L.text)) break;
      const rest = L.text === '-' ? '' : L.text.slice(1).replace(/^ +/, '');
      if (rest === '') { p++; const N = lines[p]; arr.push(N && N.indent > ind ? parseBlock(N.indent) : null); continue; }
      const off = L.text.length - rest.length;
      if (isItem(rest) || findColon(rest) >= 0) { lines[p] = { ...L, indent: ind + off, text: rest }; arr.push(parseBlock(ind + off)); continue; }
      arr.push(parseInline(rest, L)); p++;
    }
    return arr;
  }
  let value = null;
  if (lines.length) {
    value = parseBlock(lines[0].indent);
    while (p < lines.length) { err(lines[p], `unexpected content: ${lines[p].text}`); p++; }
  }
  return { value, errors };
}

// =====================================================================================================
// Colour: CSS colour parsing to sRGB, the exact sRGB transfer function, WCAG contrast, CIEDE2000.
// =====================================================================================================
const NAMED = Object.fromEntries('aliceblue:f0f8ff antiquewhite:faebd7 aqua:00ffff aquamarine:7fffd4 azure:f0ffff beige:f5f5dc bisque:ffe4c4 black:000000 blanchedalmond:ffebcd blue:0000ff blueviolet:8a2be2 brown:a52a2a burlywood:deb887 cadetblue:5f9ea0 chartreuse:7fff00 chocolate:d2691e coral:ff7f50 cornflowerblue:6495ed cornsilk:fff8dc crimson:dc143c cyan:00ffff darkblue:00008b darkcyan:008b8b darkgoldenrod:b8860b darkgray:a9a9a9 darkgreen:006400 darkgrey:a9a9a9 darkkhaki:bdb76b darkmagenta:8b008b darkolivegreen:556b2f darkorange:ff8c00 darkorchid:9932cc darkred:8b0000 darksalmon:e9967a darkseagreen:8fbc8f darkslateblue:483d8b darkslategray:2f4f4f darkslategrey:2f4f4f darkturquoise:00ced1 darkviolet:9400d3 deeppink:ff1493 deepskyblue:00bfff dimgray:696969 dimgrey:696969 dodgerblue:1e90ff firebrick:b22222 floralwhite:fffaf0 forestgreen:228b22 fuchsia:ff00ff gainsboro:dcdcdc ghostwhite:f8f8ff gold:ffd700 goldenrod:daa520 gray:808080 green:008000 greenyellow:adff2f grey:808080 honeydew:f0fff0 hotpink:ff69b4 indianred:cd5c5c indigo:4b0082 ivory:fffff0 khaki:f0e68c lavender:e6e6fa lavenderblush:fff0f5 lawngreen:7cfc00 lemonchiffon:fffacd lightblue:add8e6 lightcoral:f08080 lightcyan:e0ffff lightgoldenrodyellow:fafad2 lightgray:d3d3d3 lightgreen:90ee90 lightgrey:d3d3d3 lightpink:ffb6c1 lightsalmon:ffa07a lightseagreen:20b2aa lightskyblue:87cefa lightslategray:778899 lightslategrey:778899 lightsteelblue:b0c4de lightyellow:ffffe0 lime:00ff00 limegreen:32cd32 linen:faf0e6 magenta:ff00ff maroon:800000 mediumaquamarine:66cdaa mediumblue:0000cd mediumorchid:ba55d3 mediumpurple:9370db mediumseagreen:3cb371 mediumslateblue:7b68ee mediumspringgreen:00fa9a mediumturquoise:48d1cc mediumvioletred:c71585 midnightblue:191970 mintcream:f5fffa mistyrose:ffe4e1 moccasin:ffe4b5 navajowhite:ffdead navy:000080 oldlace:fdf5e6 olive:808000 olivedrab:6b8e23 orange:ffa500 orangered:ff4500 orchid:da70d6 palegoldenrod:eee8aa palegreen:98fb98 paleturquoise:afeeee palevioletred:db7093 papayawhip:ffefd5 peachpuff:ffdab9 peru:cd853f pink:ffc0cb plum:dda0dd powderblue:b0e0e6 purple:800080 rebeccapurple:663399 red:ff0000 rosybrown:bc8f8f royalblue:4169e1 saddlebrown:8b4513 salmon:fa8072 sandybrown:f4a460 seagreen:2e8b57 seashell:fff5ee sienna:a0522d silver:c0c0c0 skyblue:87ceeb slateblue:6a5acd slategray:708090 slategrey:708090 snow:fffafa springgreen:00ff7f steelblue:4682b4 tan:d2b48c teal:008080 thistle:d8bfd8 tomato:ff6347 turquoise:40e0d0 violet:ee82ee wheat:f5deb3 white:ffffff whitesmoke:f5f5f5 yellow:ffff00 yellowgreen:9acd32'.split(' ').map((p) => p.split(':')));
export const NAMED_COLORS = NAMED;

// The exact IEC 61966-2-1 sRGB transfer function and its inverse (channels 0..1).
export const srgbToLinear = (c) => (c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4));
export const linearToSrgb = (c) => (c <= 0.0031308 ? c * 12.92 : 1.055 * Math.pow(c, 1 / 2.4) - 0.055);

const mul3 = (m, v) => m.map((row) => row[0] * v[0] + row[1] * v[1] + row[2] * v[2]);
const XYZ65_TO_LRGB = [[3.2409699419045226, -1.537383177570094, -0.4986107602930034], [-0.9692436362808796, 1.8759675015077202, 0.04155505740717559], [0.05563007969699366, -0.20397695888897652, 1.0569715142428786]];
const LRGB_TO_XYZ65 = [[0.41239079926595934, 0.357584339383878, 0.1804807884018343], [0.21263900587151027, 0.715168678767756, 0.07219231536073371], [0.01933081871559182, 0.11919477979462598, 0.9505321522496607]];
const D50_TO_D65 = [[0.9554734527042182, -0.023098536874261423, 0.0632593086610217], [-0.028369706963208136, 1.0099954580058226, 0.021041398966943008], [0.012314001688319899, -0.020507696433477912, 1.3303659366080753]];
const D50 = [0.3457 / 0.3585, 1, (1 - 0.3457 - 0.3585) / 0.3585];

function num(tok, pctScale = 1) { // CSS number or percentage
  if (tok === undefined || tok === 'none') return 0;
  const m = String(tok).match(/^([-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?)(%?)$/i);
  if (!m) return NaN;
  return m[2] ? (parseFloat(m[1]) / 100) * pctScale : parseFloat(m[1]);
}
function hue(tok) {
  if (tok === undefined || tok === 'none') return 0;
  const m = String(tok).match(/^([-+]?(?:\d+\.?\d*|\.\d+))(deg|grad|rad|turn)?$/i);
  if (!m) return NaN;
  const v = parseFloat(m[1]); const u = (m[2] || 'deg').toLowerCase();
  return u === 'deg' ? v : u === 'grad' ? v * 0.9 : u === 'rad' ? (v * 180) / Math.PI : v * 360;
}
function hslToRgb(h, s, l) {
  h = ((h % 360) + 360) % 360;
  const f = (n) => { const k = (n + h / 30) % 12; return l - s * Math.min(l, 1 - l) * Math.max(-1, Math.min(k - 3, 9 - k, 1)); };
  return [f(0), f(8), f(4)];
}
const labD50ToLinear = (L, a, b) => {
  const fy = (L + 16) / 116, fx = fy + a / 500, fz = fy - b / 200;
  const e = 216 / 24389, k = 24389 / 27;
  const inv = (f) => (f ** 3 > e ? f ** 3 : (116 * f - 16) / k);
  const xyz50 = [inv(fx) * D50[0], (L > k * e ? fy ** 3 : L / k) * D50[1], inv(fz) * D50[2]];
  return mul3(XYZ65_TO_LRGB, mul3(D50_TO_D65, xyz50));
};
const oklabToLinear = (L, a, b) => {
  const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3, m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3, s = (L - 0.0894841775 * a - 1.291485548 * b) ** 3;
  return [4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s, -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s];
};

// Parse a CSS colour string. Returns { srgb: [r,g,b] 0..1 (gamma-encoded), alpha, clipped, space } or { error }.
export function parseColor(input) {
  if (input === null || input === undefined || input === '') return { error: 'empty value' };
  if (typeof input !== 'string') return { error: `not a colour string (${typeof input})` };
  const s = input.trim().toLowerCase();
  const fin = (rgb, alpha = 1, space = 'srgb', linear = false) => {
    if ([...rgb, alpha].some((v) => !Number.isFinite(v))) return { error: `cannot read ${input}` };
    let g = linear ? rgb.map((c) => Math.sign(c) * linearToSrgb(Math.abs(c))) : rgb;
    const clipped = g.some((c) => c < -1e-4 || c > 1 + 1e-4);
    g = g.map((c) => Math.min(1, Math.max(0, c)));
    return { srgb: g, alpha: Math.min(1, Math.max(0, alpha)), clipped, space };
  };
  if (s === 'transparent') return fin([0, 0, 0], 0);
  if (NAMED[s]) return parseColor('#' + NAMED[s]);
  let m = s.match(/^#([0-9a-f]{3,8})$/);
  if (m) {
    const h = m[1];
    if (![3, 4, 6, 8].includes(h.length)) return { error: `hex colour needs 3, 4, 6 or 8 digits: ${input}` };
    const d = h.length <= 4 ? [...h].map((c) => parseInt(c + c, 16)) : h.match(/../g).map((x) => parseInt(x, 16));
    return fin(d.slice(0, 3).map((v) => v / 255), d.length === 4 ? d[3] / 255 : 1, 'hex');
  }
  if (/^color-mix\(/.test(s)) return { error: 'color-mix() is valid CSS but is not converted here', unsupported: true };
  m = s.match(/^([a-z-]+)\(\s*(.*?)\s*\)$/);
  if (!m) return { error: `not a CSS colour: ${input}` };
  const fn = m[1];
  let parts = m[2].replace(/,/g, ' ').replace(/\//g, ' / ').trim().split(/\s+/);
  let alpha = 1;
  const slash = parts.indexOf('/');
  if (slash >= 0) { alpha = num(parts[slash + 1], 1); parts = parts.slice(0, slash); }
  else if (/a$/.test(fn) && parts.length === 4) { alpha = num(parts[3], 1); parts = parts.slice(0, 3); }
  if (fn === 'color') {
    const space = parts.shift();
    if (parts.length !== 3) return { error: `color() needs three channels: ${input}` };
    const v = parts.map((x) => num(x, 1));
    if (space === 'srgb') return fin(v, alpha, 'srgb');
    if (space === 'srgb-linear') return fin(v, alpha, 'srgb-linear', true);
    return { error: `colour space ${space} is not supported here`, unsupported: true };
  }
  if (parts.length !== 3) return { error: `${fn}() needs three channels: ${input}` };
  const [a, b, c] = parts;
  switch (fn) {
    case 'rgb': case 'rgba': {
      const v = [a, b, c].map((x) => num(x, 255) / 255);
      if (v.some((x) => x < 0 || x > 1)) return { error: `rgb channel out of range 0..255: ${input}` };
      return fin(v, alpha, 'rgb');
    }
    case 'hsl': case 'hsla': return fin(hslToRgb(hue(a), num(b, 1) / (String(b).endsWith('%') ? 1 : 100), num(c, 1) / (String(c).endsWith('%') ? 1 : 100)), alpha, 'hsl');
    case 'hwb': {
      let w = num(b, 1), k = num(c, 1);
      if (w + k >= 1) { const g = w / (w + k); return fin([g, g, g], alpha, 'hwb'); }
      return fin(hslToRgb(hue(a), 1, 0.5).map((x) => x * (1 - w - k) + w), alpha, 'hwb');
    }
    case 'lab': return fin(labD50ToLinear(num(a, 100), num(b, 125), num(c, 125)), alpha, 'lab', true);
    case 'lch': { const C = num(b, 150), H = (hue(c) * Math.PI) / 180; return fin(labD50ToLinear(num(a, 100), C * Math.cos(H), C * Math.sin(H)), alpha, 'lch', true); }
    case 'oklab': return fin(oklabToLinear(num(a, 1), num(b, 0.4), num(c, 0.4)), alpha, 'oklab', true);
    case 'oklch': { const C = num(b, 0.4), H = (hue(c) * Math.PI) / 180; return fin(oklabToLinear(num(a, 1), C * Math.cos(H), C * Math.sin(H)), alpha, 'oklch', true); }
    case 'color-mix': return { error: 'color-mix() is not converted here', unsupported: true };
    default: return { error: `unknown colour function ${fn}()` };
  }
}
export const toHex = (rgb) => '#' + rgb.map((v) => Math.round(Math.min(1, Math.max(0, v)) * 255).toString(16).padStart(2, '0')).join('');
export const relativeLuminance = (rgb) => { const [r, g, b] = rgb.map(srgbToLinear); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
export function contrastRatio(fg, bg) { const a = relativeLuminance(fg), b = relativeLuminance(bg); return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05); }
export function srgbToLab(rgb) {
  const xyz = mul3(LRGB_TO_XYZ65, rgb.map(srgbToLinear));
  const W = [0.95047, 1, 1.08883];
  const f = (t) => (t > 216 / 24389 ? Math.cbrt(t) : ((24389 / 27) * t + 16) / 116);
  const [fx, fy, fz] = xyz.map((v, i) => f(v / W[i]));
  return [116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)];
}
// CIEDE2000 colour difference (Sharma, Wu and Dalal 2005), written from the published equations.
export function ciede2000(lab1, lab2) {
  const [L1, a1, b1] = lab1, [L2, a2, b2] = lab2;
  const r = Math.PI / 180;
  const Cab = (Math.hypot(a1, b1) + Math.hypot(a2, b2)) / 2;
  const G = 0.5 * (1 - Math.sqrt(Cab ** 7 / (Cab ** 7 + 25 ** 7)));
  const ap1 = a1 * (1 + G), ap2 = a2 * (1 + G);
  const Cp1 = Math.hypot(ap1, b1), Cp2 = Math.hypot(ap2, b2);
  const h = (b, a) => (a === 0 && b === 0 ? 0 : ((Math.atan2(b, a) / r) + 360) % 360);
  const hp1 = h(b1, ap1), hp2 = h(b2, ap2);
  const dL = L2 - L1, dC = Cp2 - Cp1;
  let dh = 0;
  if (Cp1 * Cp2 !== 0) { dh = hp2 - hp1; if (dh > 180) dh -= 360; else if (dh < -180) dh += 360; }
  const dH = 2 * Math.sqrt(Cp1 * Cp2) * Math.sin((dh * r) / 2);
  const Lm = (L1 + L2) / 2, Cm = (Cp1 + Cp2) / 2;
  let hm = hp1 + hp2;
  if (Cp1 * Cp2 !== 0) hm = Math.abs(hp1 - hp2) <= 180 ? hm / 2 : hm < 360 ? (hm + 360) / 2 : (hm - 360) / 2;
  const T = 1 - 0.17 * Math.cos((hm - 30) * r) + 0.24 * Math.cos(2 * hm * r) + 0.32 * Math.cos((3 * hm + 6) * r) - 0.2 * Math.cos((4 * hm - 63) * r);
  const SL = 1 + (0.015 * (Lm - 50) ** 2) / Math.sqrt(20 + (Lm - 50) ** 2), SC = 1 + 0.045 * Cm, SH = 1 + 0.015 * Cm * T;
  const RT = -2 * Math.sqrt(Cm ** 7 / (Cm ** 7 + 25 ** 7)) * Math.sin(60 * Math.exp(-(((hm - 275) / 25) ** 2)) * r);
  return Math.sqrt((dL / SL) ** 2 + (dC / SC) ** 2 + (dH / SH) ** 2 + RT * (dC / SC) * (dH / SH));
}

// Correlated colour temperature to linear sRGB (max channel 1): Planckian locus xy from Kim et al. (2002) cubic fits, Y = 1.
export function kelvinToLinear(T) {
  T = Math.min(25000, Math.max(1667, T));
  const x = T <= 4000 ? -0.2661239e9 / T ** 3 - 0.2343589e6 / T ** 2 + 0.8776956e3 / T + 0.17991 : -3.0258469e9 / T ** 3 + 2.1070379e6 / T ** 2 + 0.2226347e3 / T + 0.24039;
  const y = T <= 2222 ? -1.1063814 * x ** 3 - 1.3481102 * x ** 2 + 2.18555832 * x - 0.20219683
    : T <= 4000 ? -0.9549476 * x ** 3 - 1.37418593 * x ** 2 + 2.09137015 * x - 0.16748867
      : 3.081758 * x ** 3 - 5.8733867 * x ** 2 + 3.75112997 * x - 0.37001483;
  const rgb = mul3(XYZ65_TO_LRGB, [x / y, 1, (1 - x - y) / y]).map((c) => Math.max(0, c));
  const mx = Math.max(...rgb);
  return rgb.map((c) => c / mx);
}

// =====================================================================================================
// Motion: easing keywords and a cubic Bezier evaluator (Newton steps with a bisection fallback).
// =====================================================================================================
export const EASING_KEYWORDS = { linear: [0, 0, 1, 1], ease: [0.25, 0.1, 0.25, 1], 'ease-in': [0.42, 0, 1, 1], 'ease-out': [0, 0, 0.58, 1], 'ease-in-out': [0.42, 0, 0.58, 1] };

export function cubicBezier(x1, y1, x2, y2) {
  const cx = 3 * x1, bx = 3 * (x2 - x1) - cx, ax = 1 - cx - bx;
  const cy = 3 * y1, by = 3 * (y2 - y1) - cy, ay = 1 - cy - by;
  const X = (t) => ((ax * t + bx) * t + cx) * t;
  const Y = (t) => ((ay * t + by) * t + cy) * t;
  const dX = (t) => (3 * ax * t + 2 * bx) * t + cx;
  return function ease(x) {
    if (x <= 0) return 0;
    if (x >= 1) return 1;
    let t = x;
    for (let i = 0; i < 8; i++) {
      const e = X(t) - x;
      if (Math.abs(e) < 1e-7) return Y(t);
      const d = dX(t);
      if (Math.abs(d) < 1e-6) break;
      t -= e / d;
    }
    let lo = 0, hi = 1; t = x;
    for (let i = 0; i < 60 && hi - lo > 1e-9; i++) { if (X(t) < x) lo = t; else hi = t; t = (lo + hi) / 2; }
    return Y(t);
  };
}

export function parseEasing(v) {
  if (typeof v !== 'string') return { error: 'easing must be a string' };
  const s = v.trim().toLowerCase();
  if (EASING_KEYWORDS[s]) return { bezier: EASING_KEYWORDS[s], css: s };
  const m = s.match(/^cubic-bezier\(([^)]*)\)$/);
  if (m) {
    const p = m[1].split(',').map((x) => Number(x.trim()));
    if (p.length !== 4 || p.some((x) => !Number.isFinite(x))) return { error: `cubic-bezier needs four numbers: ${v}` };
    if (p[0] < 0 || p[0] > 1 || p[2] < 0 || p[2] > 1) return { error: `cubic-bezier x values must be within 0..1: ${v}` };
    return { bezier: p, css: `cubic-bezier(${p.join(', ')})` };
  }
  if (/^(steps\([^)]*\)|step-start|step-end|linear\([^)]*\))$/.test(s)) return { bezier: null, css: s, note: 'valid CSS easing with no cubic Bezier form' };
  return { error: `not an easing: ${v}` };
}

// =====================================================================================================
// Value parsers for dimensions, durations, angles and temperatures.
// =====================================================================================================
export function parseDimension(v, { allowNumber = false, units = ['px', 'rem', 'em'] } = {}) {
  if (typeof v === 'number') return allowNumber || v === 0 ? { value: v, unit: 'px', px: v } : { error: `bare number ${v} needs a unit (${units.join(', ')})` };
  if (typeof v !== 'string') return { error: v === null ? 'empty value' : `not a dimension: ${JSON.stringify(v)}` };
  const m = v.trim().match(/^([-+]?(?:\d+\.?\d*|\.\d+))([a-z%]*)$/i);
  if (!m) return { error: `not a dimension: ${v}` };
  const value = parseFloat(m[1]); const unit = m[2].toLowerCase();
  if (!unit) return allowNumber || value === 0 ? { value, unit: 'px', px: value } : { error: `${v} needs a unit (${units.join(', ')})` };
  if (!units.includes(unit)) return { error: `unit "${unit}" in ${v} is not one of ${units.join(', ')}` };
  return { value, unit, px: unit === 'rem' || unit === 'em' ? value * 16 : unit === 'px' ? value : null };
}
export function parseDuration(v) {
  if (typeof v === 'number') return { error: `duration ${v} needs a unit (ms)` };
  if (typeof v !== 'string') return { error: v === null ? 'empty value' : `not a duration: ${JSON.stringify(v)}` };
  const m = v.trim().match(/^([-+]?(?:\d+\.?\d*|\.\d+))(ms|s)$/i);
  if (!m) return { error: `not a duration (number + ms): ${v}` };
  const ms = parseFloat(m[1]) * (m[2].toLowerCase() === 's' ? 1000 : 1);
  if (ms < 0) return { error: `negative duration: ${v}` };
  return { ms };
}
const parseAngle = (v) => { if (typeof v === 'number') return { deg: v }; const h = hue(String(v).trim()); return Number.isFinite(h) ? { deg: h } : { error: `not an angle: ${v}` }; };
const parseKelvin = (v) => { const m = String(v).trim().match(/^(\d+\.?\d*)\s*k?$/i); if (!m) return { error: `not a colour temperature: ${v}` }; const k = parseFloat(m[1]); return k < 1667 || k > 25000 ? { error: `colour temperature ${k}K is outside 1667..25000K` } : { k }; };
function parseFontWeight(v) {
  if (v === 'normal') return { value: 400 };
  if (v === 'bold') return { value: 700 };
  const n = typeof v === 'number' ? v : Number(v);
  return Number.isFinite(n) && n >= 1 && n <= 1000 ? { value: n } : { error: `font weight must be 1..1000, normal or bold: ${v}` };
}
function parseLineHeight(v) {
  if (typeof v === 'number') return v > 0 ? { ratio: v } : { error: `line height must be positive: ${v}` };
  if (typeof v === 'string' && /%$/.test(v.trim()) && Number.isFinite(parseFloat(v))) return { ratio: parseFloat(v) / 100 };
  if (typeof v === 'string' && /^[\d.]+$/.test(v.trim())) return { ratio: parseFloat(v) };
  const d = parseDimension(v);
  return d.error ? { error: `line height must be a number or a dimension: ${v}` } : { dim: d };
}
const familyList = (v) => (Array.isArray(v) ? v.map(String) : String(v).split(',')).map((f) => f.trim().replace(/^["']|["']$/g, '')).filter(Boolean);

// =====================================================================================================
// Document model: sections, YAML blocks, flattened tokens.
// =====================================================================================================
export const GROUPS = ['colors', 'typography', 'rounded', 'spacing', 'motion', 'components', 'materials', 'lighting'];
const SPEC_GROUPS = ['colors', 'typography', 'rounded', 'spacing', 'motion', 'components'];
const KNOWN_TOP = ['version', 'name', 'description', 'omitted', ...GROUPS];
export const TYPO_PROPS = ['fontFamily', 'fontSize', 'fontWeight', 'lineHeight', 'letterSpacing', 'fontFeature', 'fontVariation'];
const MOTION_PROPS = ['duration', 'delay', 'timingFunction'];
export const COMPONENT_PROPS = ['backgroundColor', 'textColor', 'typography', 'rounded', 'padding', 'size', 'height', 'width'];
const MATERIAL_UNIT = ['roughness', 'metalness', 'clearcoat', 'clearcoatRoughness', 'transmission', 'sheen', 'opacity', 'specularIntensity', 'iridescence'];
const MATERIAL_PROPS = ['color', 'emissive', 'emissiveIntensity', 'ior', ...MATERIAL_UNIT];
const LIGHT_PROPS = ['type', 'color', 'temperature', 'intensity', 'azimuth', 'elevation', 'distance'];

export const SECTIONS = [
  ['Overview', ['overview', 'brand & style', 'brand and style']],
  ['Colors', ['colors', 'colours', 'color', 'colour']],
  ['Typography', ['typography']],
  ['Layout', ['layout', 'layout & spacing', 'layout and spacing']],
  ['Elevation & Depth', ['elevation & depth', 'elevation and depth', 'elevation']],
  ['Shapes', ['shapes', 'shape']],
  ['Motion & Micro-interaction', ['motion & micro-interaction', 'motion & micro-interactions', 'motion and micro-interactions', 'motion']],
  ['Voice & Content Strategy', ['voice & content strategy', 'voice and content strategy', 'voice']],
  ['Components', ['components']],
  ["Do's and Don'ts", ["do's and don'ts", "dos and don'ts", 'dos and donts', "do's & don'ts"]],
];
export function canonicalSection(name) {
  const n = name.toLowerCase().replace(/[’‘]/g, "'").replace(/\s+/g, ' ').trim();
  const hit = SECTIONS.findIndex(([, al]) => al.includes(n));
  return hit < 0 ? null : { name: SECTIONS[hit][0], index: hit };
}

export function parseDesignMd(text) {
  text = text.replace(/^﻿/, '').replace(/\r\n?/g, '\n');
  const lines = text.split('\n');
  const issues = []; const blocks = [];
  let start = 0;
  if (lines[0].trim() === '---') {
    const end = lines.findIndex((l, i) => i > 0 && (l.trim() === '---' || l.trim() === '...'));
    if (end < 0) issues.push({ severity: 'error', rule: 'yaml', path: 'front-matter', message: 'front matter opened with --- but never closed', line: 1 });
    else {
      const r = parseYaml(lines.slice(1, end).join('\n'), 1);
      blocks.push({ source: 'front matter', line: 2, value: r.value, errors: r.errors });
      start = end + 1;
    }
  }
  const sections = []; let title = null;
  let cur = { name: null, line: start + 1, prose: [], yamlBlocks: 0 };
  let fence = null;
  for (let i = start; i < lines.length; i++) {
    const ln = lines[i];
    if (fence) {
      const close = ln.match(/^ {0,3}(`{3,}|~{3,})\s*$/);
      if (close && close[1][0] === fence.ch && close[1].length >= fence.len) {
        if (fence.yaml) {
          const r = parseYaml(fence.buf.join('\n'), fence.line);
          blocks.push({ source: `yaml block under "${cur.name ?? 'preamble'}"`, line: fence.line + 1, value: r.value, errors: r.errors, section: cur.name });
          cur.yamlBlocks++;
        } else cur.prose.push(ln);
        fence = null;
      } else if (fence.yaml) fence.buf.push(ln); else cur.prose.push(ln);
      continue;
    }
    const open = ln.match(/^ {0,3}(`{3,}|~{3,})\s*([^\s`]*)/);
    if (open) {
      fence = { ch: open[1][0], len: open[1].length, yaml: /^(yaml|yml)$/i.test(open[2]), buf: [], line: i + 1 };
      if (!fence.yaml) cur.prose.push(ln);
      continue;
    }
    const h = ln.match(/^(#{1,6})\s+(.+?)\s*#*\s*$/);
    if (h && h[1].length === 1 && title === null) { title = h[2]; continue; }
    if (h && h[1].length === 2) {
      sections.push(cur);
      cur = { name: h[2].trim(), line: i + 1, prose: [], yamlBlocks: 0 };
      continue;
    }
    cur.prose.push(ln);
  }
  if (fence) issues.push({ severity: 'error', rule: 'yaml', path: 'body', message: `code fence opened on line ${fence.line} is never closed`, line: fence.line });
  sections.push(cur);
  const preamble = sections.shift();
  for (const s of sections) { s.prose = s.prose.join('\n').trim(); const c = canonicalSection(s.name); s.canonical = c?.name ?? null; s.order = c?.index ?? null; }

  // Merge YAML blocks: front matter first, then blocks in order. Maps merge; a key defined twice is an error.
  const tokens = {};
  // The spec allows each top-level key once across the whole document, so blocks do not merge into each other's groups.
  const merge = (dst, src, block) => {
    for (const [k, v] of Object.entries(src)) {
      if (!Object.hasOwn(dst, k)) dst[k] = v;
      else issues.push({ severity: 'error', rule: 'duplicate-key', path: k, message: `top-level key "${k}" is defined twice (again in the ${block.source}, line ${block.line}); each key may appear once per document`, line: block.line });
    }
  };
  for (const b of blocks) {
    for (const e of b.errors) issues.push({ severity: e.severity, rule: e.severity === 'warning' ? 'unquoted-reference' : /duplicate key/.test(e.message) ? 'duplicate-key' : 'yaml', path: `line ${e.line}`, message: `${b.source}: ${e.message}`, line: e.line });
    if (b.value === null) continue;
    if (!isObj(b.value)) { issues.push({ severity: 'error', rule: 'yaml', path: b.source, message: `${b.source} must be a map of keys, not a ${Array.isArray(b.value) ? 'list' : 'scalar'}`, line: b.line }); continue; }
    merge(tokens, b.value, b);
  }

  // Flatten token groups into dot paths. Objects are tokens when they carry the group's properties, else nested groups.
  const flat = new Map();
  for (const g of GROUPS) {
    const node = tokens[g];
    if (node === undefined || node === null) continue;
    if (!isObj(node)) { issues.push({ severity: 'error', rule: 'yaml', path: g, message: `${g} must be a map of tokens` }); continue; }
    const leafObj = (v) => g === 'typography' ? Object.keys(v).some((k) => TYPO_PROPS.includes(k))
      : g === 'motion' ? Object.keys(v).some((k) => MOTION_PROPS.includes(k))
        : ['components', 'materials', 'lighting'].includes(g);
    const walk = (obj, path, depth) => {
      for (const [k, v] of Object.entries(obj)) {
        const p = `${path}.${k}`;
        if (isObj(v) && !leafObj(v) && depth < 8) { walk(v, p, depth + 1); continue; }
        if (flat.has(p)) { issues.push({ severity: 'error', rule: 'token-collision', path: p, message: `${p} is defined both as a flat token name and as a nested group` }); continue; }
        flat.set(p, { path: p, group: g, name: p.slice(g.length + 1), raw: v });
      }
    };
    walk(node, g, 0);
  }
  return { title, preamble: preamble.prose.join('\n').trim(), sections, tokens, flat, blocks, issues };
}

// =====================================================================================================
// Reference resolution with cycle detection.
// =====================================================================================================
const REF = /^\{([^{}\s]+)\}$/;
export const isRef = (v) => typeof v === 'string' && REF.test(v.trim());

export function resolveAll(doc) {
  const { flat } = doc;
  const lookup = (path) => {
    if (flat.has(path)) return { entry: flat.get(path) };
    const parts = path.split('.');
    for (let i = parts.length - 1; i > 0; i--) {
      const e = flat.get(parts.slice(0, i).join('.'));
      if (e && isObj(e.raw) && i === parts.length - 1 && Object.hasOwn(e.raw, parts[i])) return { entry: e, prop: parts[i] };
    }
    for (const k of flat.keys()) if (k.startsWith(path + '.')) return { group: true };
    return null;
  };
  // Resolve one value. stack holds the slot paths being resolved (for cycles); chain records the references followed.
  const resolveValue = (v, stack, chain, depth = 0) => {
    if (depth > 64) return { error: { type: 'depth', chain } };
    if (typeof v === 'string' && REF.test(v.trim())) {
      const target = v.trim().match(REF)[1];
      const at = stack.indexOf(target);
      if (at >= 0) return { error: { type: 'cycle', cycle: [...stack.slice(at), target], chain: [...chain, target] } };
      const L = lookup(target);
      if (!L) return { error: { type: 'missing', ref: target, depth: chain.length, chain: [...chain, target] } };
      if (L.group) return { error: { type: 'group', ref: target, depth: chain.length, chain: [...chain, target] } };
      const next = L.prop ? L.entry.raw[L.prop] : L.entry.raw;
      const r = resolveValue(next, [...stack, target], [...chain, target], depth + 1);
      if (!r.error) r.target = r.target ?? target;
      return r;
    }
    if (isObj(v)) {
      const out = {}; const errs = {};
      for (const [k, x] of Object.entries(v)) {
        const r = resolveValue(x, stack, chain, depth + 1);
        if (r.error) errs[k] = r.error; else out[k] = r.value;
      }
      return Object.keys(errs).length ? { value: out, propErrors: errs } : { value: out };
    }
    return { value: v };
  };
  // A slot is a scalar token, or one property of an object token (typography, motion, component, material, light).
  const slots = [];
  for (const e of flat.values()) {
    if (isObj(e.raw)) for (const [k, v] of Object.entries(e.raw)) slots.push({ path: `${e.path}.${k}`, entry: e, prop: k, raw: v });
    else slots.push({ path: e.path, entry: e, prop: null, raw: e.raw });
  }
  for (const s of slots) {
    const r = resolveValue(s.raw, [s.path], [s.path]);
    s.ref = isRef(s.raw) ? s.raw.trim().match(REF)[1] : null;
    if (r.error) s.error = r.error;
    else if (r.propErrors) { s.value = r.value; s.error = Object.values(r.propErrors)[0]; }
    else { s.value = r.value; s.target = r.target ?? null; }
  }
  for (const e of flat.values()) {
    const mine = slots.filter((s) => s.entry === e);
    e.slots = mine;
    if (isObj(e.raw)) { e.value = {}; for (const s of mine) if (!s.error) e.value[s.prop] = s.value; e.ok = mine.every((s) => !s.error); }
    else { e.value = mine[0].value; e.ok = !mine[0].error; }
  }
  return slots;
}

// =====================================================================================================
// Lint.
// =====================================================================================================
const levenshtein = (a, b) => {
  const d = Array.from({ length: a.length + 1 }, (_, i) => [i, ...Array(b.length).fill(0)]);
  for (let j = 1; j <= b.length; j++) d[0][j] = j;
  for (let i = 1; i <= a.length; i++) for (let j = 1; j <= b.length; j++) d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
  return d[a.length][b.length];
};
const SIZE_RANK = { '3xl': 7, '2xl': 6, xl: 5, lg: 4, large: 4, md: 3, medium: 3, base: 3, sm: 2, small: 2, xs: 1, '2xs': 0 };
export const DEFAULTS = { de: 2.0, minDuration: 50, maxDuration: 1000, maxDelay: 1000, spacingShare: 0.75, remPx: 16 };

// Expected value kind for a slot path.
function slotKind(s) {
  const g = s.entry.group, p = s.prop;
  if (g === 'colors') return 'color';
  if (g === 'rounded') return 'radius';
  if (g === 'spacing') return 'spacing';
  if (g === 'typography') return p === null ? 'typography' : { fontSize: 'dimension', letterSpacing: 'dimension', fontWeight: 'weight', lineHeight: 'lineHeight', fontFamily: 'family' }[p] || 'any';
  if (g === 'motion') return p === null ? 'motion-scalar' : p === 'timingFunction' ? 'easing' : 'duration';
  if (g === 'components') return ['backgroundColor', 'textColor'].includes(p) ? 'color' : p === 'typography' ? 'typography' : p === 'padding' ? 'padding' : ['rounded', 'size', 'height', 'width'].includes(p) ? 'dimension' : 'any';
  if (g === 'materials') return ['color', 'emissive'].includes(p) ? 'color' : MATERIAL_UNIT.includes(p) ? 'unit' : p === 'emissiveIntensity' ? 'nonneg' : p === 'ior' ? 'ior' : 'any';
  if (g === 'lighting') return p === 'color' ? 'color' : p === 'temperature' ? 'kelvin' : p === 'intensity' || p === 'distance' ? 'nonneg' : ['azimuth', 'elevation'].includes(p) ? 'angle' : 'any';
  return 'any';
}
function checkKind(kind, v) {
  switch (kind) {
    case 'color': { const c = parseColor(v); return c.error ? c.error : null; }
    case 'dimension': { const d = parseDimension(v, { units: ['px', 'rem', 'em', '%'] }); return d.error || null; }
    case 'radius': { const d = parseDimension(v); return d.error || null; }
    case 'spacing': { const d = parseDimension(v, { allowNumber: true }); return d.error || null; }
    case 'padding': { if (typeof v === 'number') return null; if (typeof v !== 'string') return 'padding must be one to four dimensions'; const parts = v.trim().split(/\s+/); if (parts.length > 4) return 'padding takes at most four values'; for (const x of parts) { const d = parseDimension(x, { allowNumber: true }); if (d.error) return d.error; } return null; }
    case 'weight': return parseFontWeight(v).error || null;
    case 'lineHeight': return parseLineHeight(v).error || null;
    case 'family': return (typeof v === 'string' && v.trim()) || (Array.isArray(v) && v.length) ? null : 'font family must be a name or a list';
    case 'typography': return isObj(v) && Object.keys(v).some((k) => TYPO_PROPS.includes(k)) ? null : 'expected a typography token';
    case 'duration': return parseDuration(v).error || null;
    case 'easing': return parseEasing(v).error || null;
    case 'motion-scalar': return parseDuration(v).error && parseEasing(v).error ? `not a duration or an easing: ${v}` : null;
    case 'unit': return typeof v === 'number' && v >= 0 && v <= 1 ? null : `must be a number from 0 to 1, got ${JSON.stringify(v)}`;
    case 'nonneg': return typeof v === 'number' && v >= 0 ? null : `must be a number of 0 or more, got ${JSON.stringify(v)}`;
    case 'ior': return typeof v === 'number' && v >= 1 && v <= 2.333 ? null : `index of refraction must be 1..2.333, got ${JSON.stringify(v)}`;
    case 'kelvin': return parseKelvin(v).error || null;
    case 'angle': return parseAngle(v).error || null;
    default: return null;
  }
}
const RULE_FOR_KIND = { color: 'invalid-color', dimension: 'invalid-dimension', radius: 'invalid-dimension', spacing: 'invalid-dimension', padding: 'invalid-dimension', weight: 'invalid-typography', lineHeight: 'invalid-typography', family: 'invalid-typography', typography: 'invalid-typography', duration: 'invalid-duration', easing: 'invalid-easing', 'motion-scalar': 'invalid-motion' };

export function analyse(text, opts = {}) {
  const o = { ...DEFAULTS, ...opts };
  const doc = parseDesignMd(text);
  const slots = resolveAll(doc);
  const F = [...doc.issues];
  const add = (severity, rule, path, message, value) => F.push(value === undefined ? { severity, rule, path, message } : { severity, rule, path, message, value });
  const { flat, tokens, sections } = doc;
  const entries = [...flat.values()];
  const byGroup = (g) => entries.filter((e) => e.group === g);

  // 1. References.
  for (const s of slots) {
    if (!s.error) continue;
    const e = s.error;
    if (e.type === 'cycle' && e.cycle.includes(s.path)) add('error', 'circular-ref', s.path, `circular reference: ${e.cycle.join(' -> ')}`);
    else if ((e.type === 'missing' || e.type === 'group') && e.depth === 1) add('error', 'broken-ref', s.path, e.type === 'missing' ? `{${e.ref}} does not resolve to any token` : `{${e.ref}} points to a group, not a token`);
    else if (e.type === 'depth') add('error', 'broken-ref', s.path, 'reference chain is too deep');
  }

  // 2. Value validation. Literal values are checked where they are written; references are checked for type match.
  const invalid = new Set();
  for (const s of slots) {
    if (s.ref) continue;
    const g = s.entry.group;
    if (g === 'components' && s.prop && !COMPONENT_PROPS.includes(s.prop)) { add('warning', 'unknown-component-property', s.path, `${s.prop} is not a component property (${COMPONENT_PROPS.join(', ')})`); continue; }
    if (g === 'materials' && s.prop && !MATERIAL_PROPS.includes(s.prop)) { add('warning', 'unknown-material-property', s.path, `${s.prop} is not a material property (${MATERIAL_PROPS.join(', ')})`); continue; }
    if (g === 'lighting' && s.prop && !LIGHT_PROPS.includes(s.prop)) { add('warning', 'unknown-light-property', s.path, `${s.prop} is not a light property (${LIGHT_PROPS.join(', ')})`); continue; }
    if (g === 'typography' && s.prop && !TYPO_PROPS.includes(s.prop)) { add('warning', 'unknown-typography-property', s.path, `${s.prop} is not a typography property`); continue; }
    if (g === 'motion' && s.prop && !MOTION_PROPS.includes(s.prop)) { add('warning', 'unknown-motion-property', s.path, `${s.prop} is not a motion property (${MOTION_PROPS.join(', ')})`); continue; }
    const kind = slotKind(s);
    let msg = checkKind(kind, s.raw);
    if (kind === 'color' && msg && typeof s.raw === 'string' && parseColor(s.raw).unsupported) { add('warning', 'unsupported-color', s.path, `${msg}; it is valid CSS but cannot be converted for contrast or 3D export`); continue; }
    if (kind === 'color' && msg && s.raw === null) msg += ' (an unquoted #hex starts a YAML comment; quote it)';
    if (msg) {
      invalid.add(s.path);
      const rule = g === 'materials' ? 'invalid-material' : g === 'lighting' ? 'invalid-light' : RULE_FOR_KIND[kind] || 'invalid-value';
      add('error', rule, s.path, `${s.path}: ${msg}`);
    }
  }
  for (const s of slots) {
    if (!s.ref || s.error) continue;
    const kind = slotKind(s);
    const end = s.target;
    if (end && (invalid.has(end) || [...invalid].some((p) => p.startsWith(end + '.')))) continue;
    const msg = checkKind(kind, s.value);
    if (msg) add('error', 'type-mismatch', s.path, `{${s.ref}} resolves to ${JSON.stringify(s.value)}, which is not valid here: ${msg}`);
  }
  const okColor = (v) => { const c = parseColor(v); return c.error ? null : c; };

  // 3. Contrast (WCAG 2.2, 1.4.3): component text on background, variants inherit missing colours from their base component;
  //    plus on-X / X colour pairs. Large text (24px, or 18.66px at 700+) needs 3:1, other text 4.5:1.
  const contrast = [];
  const comps = byGroup('components');
  const compVal = (e, prop) => {
    if (e.value && e.value[prop] !== undefined) return { v: e.value[prop], bad: !!e.slots.find((s) => s.prop === prop)?.error || invalid.has(`${e.path}.${prop}`) };
    const base = comps.filter((b) => b !== e && e.name.startsWith(b.name + '-')).sort((a, b) => b.name.length - a.name.length)[0];
    return base ? compVal(base, prop) : null;
  };
  const pairCheck = (path, fgV, bgV, typo, label) => {
    const fg = okColor(fgV), bg = okColor(bgV);
    if (!fg || !bg) return;
    const bgRgb = bg.srgb.map((c) => c * bg.alpha + (1 - bg.alpha)); // translucent backgrounds are judged over white
    const fgRgb = fg.srgb.map((c, i) => c * fg.alpha + bgRgb[i] * (1 - fg.alpha));
    const ratio = contrastRatio(fgRgb, bgRgb);
    let large = false;
    if (isObj(typo)) { const fs = parseDimension(typo.fontSize ?? ''); const fw = parseFontWeight(typo.fontWeight ?? 400); if (fs.px) large = fs.px >= 24 || (fs.px >= 18.66 && (fw.value || 400) >= 700); }
    const need = large ? 3 : 4.5;
    const r2 = Math.round(ratio * 100) / 100;
    contrast.push({ path, ratio: r2, required: need, pass: ratio >= need, pair: label });
    if (ratio < need) add('error', 'contrast-ratio', path, `${label} has contrast ${r2.toFixed(2)}:1, below WCAG 2.2 AA ${need}:1${large ? ' for large text' : ''}`, r2);
  };
  for (const e of comps) {
    const t = compVal(e, 'textColor'), b = compVal(e, 'backgroundColor');
    if (!t || !b || t.bad || b.bad) continue;
    const ty = compVal(e, 'typography');
    pairCheck(e.path, t.v, b.v, ty && !ty.bad ? ty.v : null, `textColor ${t.v} on backgroundColor ${b.v}`);
  }
  for (const e of byGroup('colors')) {
    const m = e.name.match(/^(.*?)on-([^.]+)$/);
    if (!m || !e.ok || invalid.has(e.path)) continue;
    const base = flat.get(`colors.${m[1]}${m[2]}`);
    if (base && base.ok && !invalid.has(base.path)) pairCheck(e.path, e.value, base.value, null, `${e.path} (${e.value}) on ${base.path} (${base.value})`);
  }

  // 4. Near-duplicate colours among literal palette colours (CIEDE2000 below the threshold); exact repeats are noted only.
  const lits = byGroup('colors').filter((e) => !isRef(e.raw) && !invalid.has(e.path)).map((e) => ({ e, c: okColor(e.raw) })).filter((x) => x.c);
  for (let j = 0; j < lits.length; j++) {
    for (let i = 0; i < j; i++) {
      const a = lits[i], b = lits[j];
      if (Math.abs(a.c.alpha - b.c.alpha) > 0.01) continue;
      const d = ciede2000(srgbToLab(a.c.srgb), srgbToLab(b.c.srgb));
      if (d < 1e-6) { add('info', 'duplicate-color', b.e.path, `${b.e.path} has the same value as ${a.e.path} (${toHex(a.c.srgb)}); a reference would keep them in step`); break; }
      if (d < o.de) { add('warning', 'near-duplicate-color', b.e.path, `${b.e.path} (${toHex(b.c.srgb)}) is within CIEDE2000 ${d.toFixed(2)} of ${a.e.path} (${toHex(a.c.srgb)}); merge them or make the difference deliberate`, +d.toFixed(3)); break; }
    }
  }

  // 5. Spacing scale: infer the base unit, then flag literal spacing and component padding values off it.
  const spaceVals = byGroup('spacing').filter((e) => !isRef(e.raw) && !invalid.has(e.path)).map((e) => ({ path: e.path, d: parseDimension(e.raw, { allowNumber: true }) })).filter((x) => !x.d.error && x.d.px > 0);
  let spacingBase = null;
  const onBase = (px, base) => { const r = px % base; return r < 0.01 || base - r < 0.01 || (px < base && [base / 2, base / 4].some((f) => Math.abs(px - f) < 0.01)); };
  if (spaceVals.length >= 3) {
    // The base unit is the candidate that covers the most values (ties go to the larger base), if it covers enough of them.
    let best = { base: null, share: 0 };
    for (const base of [8, 6, 5, 4, 3, 2]) {
      const share = spaceVals.filter((x) => onBase(x.d.px, base)).length / spaceVals.length;
      if (share > best.share + 1e-9) best = { base, share };
    }
    if (best.share >= o.spacingShare) spacingBase = best.base;
    if (!spacingBase) add('warning', 'no-spacing-scale', 'spacing', `no base unit (8, 6, 5, 4, 3 or 2 px) covers ${Math.round(o.spacingShare * 100)}% of spacing values`);
    else {
      for (const x of spaceVals) if (!onBase(x.d.px, spacingBase)) add('warning', 'off-scale-spacing', x.path, `${x.path} is ${x.d.px}px, not on the ${spacingBase}px scale`, x.d.px);
      for (const e of comps) {
        const s = e.slots.find((q) => q.prop === 'padding');
        if (!s || s.ref || invalid.has(s.path) || s.raw === null) continue;
        for (const part of String(s.raw).trim().split(/\s+/)) { const d = parseDimension(part, { allowNumber: true }); if (!d.error && d.px > 0 && !onBase(d.px, spacingBase)) add('warning', 'off-scale-spacing', s.path, `${s.path} uses ${d.px}px, not on the ${spacingBase}px scale`, d.px); }
      }
    }
  }

  // 6. Type scale: h1 > h2 > ... and, within one role, xl > lg > md > sm > xs.
  const typeScale = [];
  const typos = byGroup('typography').filter((e) => e.ok && isObj(e.value)).map((e) => ({ e, px: parseDimension(e.value.fontSize ?? '').px })).filter((x) => x.px);
  const heads = typos.map((x) => ({ ...x, level: +(x.e.name.match(/(?:^|[.-])h(?:eading-?)?([1-6])$/i)?.[1] || 0) })).filter((x) => x.level).sort((a, b) => a.level - b.level);
  for (let i = 1; i < heads.length; i++) {
    const prev = heads.slice(0, i).filter((h) => h.level < heads[i].level).at(-1);
    if (prev && heads[i].px > prev.px) add('warning', 'type-scale', heads[i].e.path, `${heads[i].e.path} (${heads[i].px}px) is larger than ${prev.e.path} (${prev.px}px); heading sizes should fall with level`, heads[i].px);
  }
  const roles = {};
  for (const x of typos) { const m = x.e.name.match(/^(.*)[-_](3xl|2xl|xl|lg|large|md|medium|base|sm|small|xs|2xs)$/i); if (m) (roles[m[1]] ||= []).push({ ...x, rank: SIZE_RANK[m[2].toLowerCase()] }); }
  for (const list of Object.values(roles)) {
    list.sort((a, b) => b.rank - a.rank);
    for (let i = 1; i < list.length; i++) if (list[i].px > list[i - 1].px && list[i].rank < list[i - 1].rank) add('warning', 'type-scale', list[i].e.path, `${list[i].e.path} (${list[i].px}px) is larger than ${list[i - 1].e.path} (${list[i - 1].px}px)`, list[i].px);
  }
  for (const x of typos.sort((a, b) => b.px - a.px)) typeScale.push({ path: x.e.path, px: x.px });

  // 7. Motion durations within sensible bounds, and a reduced-motion note when motion tokens exist.
  const motionEntries = byGroup('motion');
  for (const s of slots.filter((q) => q.entry.group === 'motion' && !q.ref && !invalid.has(q.path))) {
    const isDelay = s.prop === 'delay';
    if (s.prop === 'timingFunction') continue;
    const d = parseDuration(s.raw);
    if (d.error) continue;
    if (isDelay ? d.ms > o.maxDelay : (d.ms > 0 && d.ms < o.minDuration) || d.ms > o.maxDuration) add('warning', 'motion-duration-range', s.path, `${s.path} is ${d.ms}ms; interface ${isDelay ? 'delays should stay under ' + o.maxDelay + 'ms' : `motion reads best between ${o.minDuration} and ${o.maxDuration}ms`}`, d.ms);
  }
  const allProse = [doc.preamble, ...sections.map((s) => `${s.name}\n${s.prose}`)].join('\n');
  if (motionEntries.length && !/reduc(e|ed|ing)[- ]motion/i.test(allProse)) add('warning', 'reduced-motion', 'motion', 'motion tokens exist but no prose says what happens under prefers-reduced-motion');

  // 8. Sections: duplicates, canonical order, recommended sections.
  const seen = new Map();
  for (const s of sections) {
    const key = s.canonical || s.name.toLowerCase();
    if (seen.has(key)) add('error', 'duplicate-section', `sections.${s.canonical || s.name}`, `section "${s.name}" appears twice (lines ${seen.get(key)} and ${s.line})`);
    else seen.set(key, s.line);
  }
  let maxOrder = -1, maxName = null;
  for (const s of sections) {
    if (s.order === null) continue;
    if (s.order < maxOrder) add('warning', 'section-order', `sections.${s.canonical}`, `"${s.name}" comes after "${maxName}"; the spec order is ${SECTIONS.map((x) => x[0]).join(', ')}`);
    else { maxOrder = s.order; maxName = s.name; }
  }
  const GROUP_SECTION = { colors: 'Colors', typography: 'Typography', spacing: 'Layout', rounded: 'Shapes', motion: 'Motion & Micro-interaction', components: 'Components' };
  const omitted = (Array.isArray(tokens.omitted) ? tokens.omitted : []).map((x) => { const n = String(isObj(x) ? x.section ?? x.name ?? '' : x).trim(); return GROUP_SECTION[n.toLowerCase()] || canonicalSection(n)?.name; }).filter(Boolean);
  const present = new Set(sections.map((s) => s.canonical).filter(Boolean));
  const NEED = { Overview: null, Colors: 'colors', Typography: 'typography', Layout: 'spacing', Shapes: 'rounded', 'Motion & Micro-interaction': 'motion', Components: 'components' };
  for (const [name] of SECTIONS) {
    if (present.has(name) || omitted.includes(name)) continue;
    if (name in NEED) {
      const g = NEED[name];
      if (g === null || tokens[g] !== undefined) add('warning', 'missing-section', `sections.${name}`, g ? `${g} tokens exist but there is no "${name}" section explaining them` : 'no "Overview" section; agents need the intent before the values');
      else add('info', 'missing-section', `sections.${name}`, `no "${name}" section`);
    } else add('info', 'missing-section', `sections.${name}`, `no "${name}" section`);
  }

  // 9. Structure: primary colour, typography, unknown top-level keys, orphaned colours, token summary.
  if (tokens.colors !== undefined && !flat.has('colors.primary')) add('warning', 'missing-primary', 'colors', 'colours are defined but there is no colors.primary; agents will invent one');
  if (tokens.colors !== undefined && tokens.typography === undefined) add('warning', 'missing-typography', 'typography', 'colours are defined but there are no typography tokens; agents will use default fonts');
  for (const k of Object.keys(tokens)) {
    if (KNOWN_TOP.includes(k)) continue;
    const near = KNOWN_TOP.find((x) => levenshtein(k.toLowerCase(), x) <= 2);
    const text = JSON.stringify(tokens[k]) || '';
    if (near) add('warning', 'unknown-key', k, `top-level key "${k}" is not read; did you mean "${near}"?`);
    else if (/#[0-9a-f]{3,8}\b|\d(px|rem|ms)\b|fontFamily/i.test(text)) add('warning', 'token-like-ignored', k, `top-level key "${k}" holds token-like values but is not a known group, so they are ignored`);
  }
  const used = new Set(slots.filter((s) => s.ref).flatMap((s) => (s.error?.chain || [s.path, s.ref]).slice(1)));
  for (const s of slots) if (s.target) used.add(s.target);
  for (const e of byGroup('colors')) if (!used.has(e.path) && !e.name.startsWith('on-')) add('info', 'orphaned-token', e.path, `${e.path} is not referenced by any component or token`);
  const counts = Object.fromEntries(GROUPS.map((g) => [g, byGroup(g).length]).filter(([, n]) => n));
  add('info', 'token-summary', 'tokens', Object.entries(counts).map(([g, n]) => `${g}: ${n}`).join(', ') || 'no tokens');

  const order = { error: 0, warning: 1, info: 2 };
  F.sort((a, b) => order[a.severity] - order[b.severity]);
  const summary = { errors: F.filter((f) => f.severity === 'error').length, warnings: F.filter((f) => f.severity === 'warning').length, infos: F.filter((f) => f.severity === 'info').length };
  return { doc, slots, findings: F, summary, metrics: { tokens: counts, spacingBase, contrast, typeScale, sections: sections.map((s) => s.name) } };
}

export function lint(text, opts) {
  const a = analyse(text, opts);
  return { findings: a.findings, summary: a.summary, metrics: a.metrics };
}

// =====================================================================================================
// Diff.
// =====================================================================================================
const stable = (v) => (isObj(v) ? `{${Object.keys(v).sort().map((k) => `${JSON.stringify(k)}:${stable(v[k])}`).join(',')}}` : Array.isArray(v) ? `[${v.map(stable).join(',')}]` : JSON.stringify(v));

export function diff(beforeText, afterText, opts) {
  const A = analyse(beforeText, opts), B = analyse(afterText, opts);
  const groups = [...new Set([...SPEC_GROUPS, ...GROUPS.filter((g) => A.doc.tokens[g] !== undefined || B.doc.tokens[g] !== undefined)])];
  const tokens = {};
  for (const g of groups) {
    const map = (an) => new Map([...an.doc.flat.values()].filter((e) => e.group === g).map((e) => [e.name, stable(e.raw)]));
    const a = map(A), b = map(B);
    tokens[g] = { added: [...b.keys()].filter((k) => !a.has(k)), removed: [...a.keys()].filter((k) => !b.has(k)), modified: [...b.keys()].filter((k) => a.has(k) && a.get(k) !== b.get(k)) };
  }
  const meta = ['version', 'name', 'description'].filter((k) => stable(A.doc.tokens[k]) !== stable(B.doc.tokens[k]));
  const secMap = (an) => new Map(an.doc.sections.map((s) => [s.canonical || s.name, s.prose.replace(/\s+/g, ' ').trim()]));
  const sa = secMap(A), sb = secMap(B);
  const prose = { added: [...sb.keys()].filter((k) => !sa.has(k)), removed: [...sa.keys()].filter((k) => !sb.has(k)), changed: [...sb.keys()].filter((k) => sa.has(k) && sa.get(k) !== sb.get(k)) };
  const delta = { errors: B.summary.errors - A.summary.errors, warnings: B.summary.warnings - A.summary.warnings };
  return { tokens, meta, prose, findings: { before: A.summary, after: B.summary, delta }, regression: delta.errors > 0 || delta.warnings > 0 };
}

// =====================================================================================================
// Resolved model shared by the exports.
// =====================================================================================================
const kebab = (s) => s.replace(/\./g, '-').replace(/([a-z0-9])([A-Z])/g, '$1-$2').replace(/[^A-Za-z0-9-]+/g, '-').toLowerCase();
const r6 = (x) => Math.round(x * 1e7) / 1e7;

export function buildModel(text, opts = {}) {
  const a = analyse(text, opts);
  const { flat, tokens } = a.doc;
  const ok = (e) => e.ok;
  const entries = [...flat.values()];
  const colors = [];
  for (const e of entries.filter((x) => x.group === 'colors' && ok(x))) {
    const c = parseColor(e.value);
    if (c.error) continue;
    colors.push({ name: e.name, path: e.path, css: String(e.value).trim(), ref: isRef(e.raw) ? e.raw.trim().slice(1, -1) : null, srgb: c.srgb, alpha: c.alpha, hex: toHex(c.srgb), linear: c.srgb.map((v) => r6(srgbToLinear(v))) });
  }
  const typography = [];
  for (const e of entries.filter((x) => x.group === 'typography' && ok(x) && isObj(x.value))) {
    const v = e.value; const fs = parseDimension(v.fontSize ?? '');
    const lh = v.lineHeight !== undefined ? parseLineHeight(v.lineHeight) : null;
    const ls = v.letterSpacing !== undefined ? parseDimension(v.letterSpacing) : null;
    typography.push({ name: e.name, path: e.path, ref: isRef(e.raw) ? e.raw.trim().slice(1, -1) : null, fontFamily: v.fontFamily !== undefined ? familyList(v.fontFamily) : null, fontSize: fs.error ? null : fs,
      fontWeight: v.fontWeight !== undefined ? parseFontWeight(v.fontWeight).value ?? null : null, lineHeight: lh && !lh.error ? lh : null, letterSpacing: ls && !ls.error ? ls : null, raw: v });
  }
  const dims = (g) => entries.filter((x) => x.group === g && ok(x)).map((e) => ({ name: e.name, path: e.path, css: typeof e.value === 'number' ? `${e.value}px` : String(e.value).trim(), ref: isRef(e.raw) ? e.raw.trim().slice(1, -1) : null, d: parseDimension(e.value, { allowNumber: true }) })).filter((x) => !x.d.error);
  const motion = [];
  for (const e of entries.filter((x) => x.group === 'motion' && ok(x))) {
    const v = e.value;
    if (isObj(v)) {
      const d = parseDuration(v.duration ?? '0ms'), dl = parseDuration(v.delay ?? '0ms'), ez = parseEasing(v.timingFunction ?? 'ease');
      if (d.error || dl.error || ez.error) continue;
      motion.push({ name: e.name, path: e.path, kind: 'transition', durationMs: d.ms, delayMs: dl.ms, easing: ez.css, bezier: ez.bezier });
    } else {
      const d = parseDuration(v);
      if (!d.error) { motion.push({ name: e.name, path: e.path, kind: 'duration', durationMs: d.ms }); continue; }
      const ez = parseEasing(v);
      if (!ez.error) motion.push({ name: e.name, path: e.path, kind: 'easing', easing: ez.css, bezier: ez.bezier });
    }
  }
  const components = entries.filter((x) => x.group === 'components').map((e) => ({ name: e.name, path: e.path, props: Object.fromEntries(e.slots.filter((s) => !s.error).map((s) => [s.prop, { raw: s.raw, value: s.value, ref: s.ref }])) }));

  // 3D materials: one per colour role, overridden by materials.<role>; materials.default sets the defaults.
  const matTok = Object.fromEntries(entries.filter((x) => x.group === 'materials').map((e) => [e.name, e]));
  const base = { roughness: 0.5, metalness: 0, ...(matTok.default && matTok.default.value ? pickNums(matTok.default.value) : {}) };
  const materials = [];
  const mkMat = (name, colorVal, over) => {
    const c = parseColor(colorVal); if (c.error) return null;
    const m = { name, role: name, type: 'MeshStandardMaterial', color: c.srgb.map((v) => r6(srgbToLinear(v))), srgbHex: toHex(c.srgb), roughness: base.roughness, metalness: base.metalness, opacity: c.alpha, transparent: c.alpha < 1, emissive: [0, 0, 0], emissiveIntensity: 0 };
    for (const k of MATERIAL_UNIT) if (base[k] !== undefined) m[k] = base[k];
    for (const [k, v] of Object.entries(pickNums(over || {}))) m[k] = v;
    if (over && over.emissive !== undefined) { const ec = parseColor(over.emissive); if (!ec.error) { m.emissive = ec.srgb.map((v) => r6(srgbToLinear(v))); m.emissiveIntensity = over.emissiveIntensity ?? 1; } }
    if (over && over.opacity !== undefined) m.transparent = m.opacity < 1;
    if (['clearcoat', 'clearcoatRoughness', 'transmission', 'sheen', 'iridescence', 'ior', 'specularIntensity'].some((k) => m[k] !== undefined)) m.type = 'MeshPhysicalMaterial';
    return m;
  };
  for (const c of colors) { const over = matTok[c.name]; if (over && !over.ok) continue; const m = mkMat(c.name, over?.value?.color ?? c.css, over?.value); if (m) materials.push(m); }
  for (const [name, e] of Object.entries(matTok)) {
    if (name === 'default' || colors.some((c) => c.name === name) || !e.ok || e.value.color === undefined) continue;
    const m = mkMat(name, e.value.color, e.value); if (m) materials.push(m);
  }
  // Light rig: lighting.key / fill / rim (and any other names); defaults give a neutral three-point rig.
  const lightTok = Object.fromEntries(entries.filter((x) => x.group === 'lighting' && x.ok).map((e) => [e.name, e.value]));
  const DEF = { key: { temperature: 5600, intensity: 3, azimuth: 45, elevation: 35 }, fill: { temperature: 6500, intensity: 1, azimuth: -60, elevation: 15 }, rim: { temperature: 7000, intensity: 2, azimuth: 165, elevation: 50 } };
  const lightNames = Object.keys(lightTok).length ? Object.keys(lightTok) : Object.keys(DEF);
  const lights = [];
  for (const name of lightNames) {
    const v = { ...(DEF[name] && !lightTok[name] ? DEF[name] : {}), ...(lightTok[name] || {}) };
    const type = v.type === 'ambient' || name === 'ambient' ? 'ambient' : 'directional';
    let color, temperature = null;
    if (v.color !== undefined) { const c = parseColor(v.color); if (c.error) continue; color = c.srgb.map((x) => r6(srgbToLinear(x))); }
    else { temperature = v.temperature !== undefined ? parseKelvin(v.temperature).k : 6500; color = kelvinToLinear(temperature).map(r6); }
    const az = parseAngle(v.azimuth ?? 0).deg, el = parseAngle(v.elevation ?? 30).deg, dist = v.distance ?? 10;
    const rad = Math.PI / 180;
    const pos = [Math.sin(az * rad) * Math.cos(el * rad), Math.sin(el * rad), Math.cos(az * rad) * Math.cos(el * rad)].map((x) => r6(x * dist));
    lights.push({ name, type, color, temperature, intensity: v.intensity ?? 1, azimuth: az, elevation: el, position: pos, blenderLocation: [pos[0], r6(-pos[2]), pos[1]] });
  }
  return { analysis: a, name: tokens.name ?? null, description: tokens.description ?? null, colors, typography, rounded: dims('rounded'), spacing: dims('spacing'), motion, components, materials, lights };
}
function pickNums(o) { const out = {}; for (const k of [...MATERIAL_UNIT, 'ior']) if (typeof o[k] === 'number') out[k] = o[k]; return out; }

// =====================================================================================================
// Exports.
// =====================================================================================================
const fmtNum = (n) => String(r6(n));
const typoShort = (t) => [t.fontWeight ?? 400, `${t.fontSize ? t.fontSize.value + t.fontSize.unit : '1rem'}${t.lineHeight ? '/' + (t.lineHeight.ratio ?? t.lineHeight.dim.value + t.lineHeight.dim.unit) : ''}`, (t.fontFamily || ['sans-serif']).map((f) => (/\s/.test(f) ? `"${f}"` : f)).join(', ')].join(' ');

export function cssVariables(model) {
  const V = []; const ref = new Map(); // token path -> custom property name
  const push = (name, value, path) => { V.push({ name, value, path }); if (path) ref.set(path, name); };
  for (const c of model.colors) push(`--color-${kebab(c.name)}`, c.css, c.path);
  for (const t of model.typography) {
    const n = `--typography-${kebab(t.name)}`;
    push(n, typoShort(t), t.path);
    if (t.fontFamily) push(`${n}-font-family`, t.fontFamily.map((f) => (/\s/.test(f) ? `"${f}"` : f)).join(', '));
    if (t.fontSize) push(`${n}-font-size`, `${t.fontSize.value}${t.fontSize.unit}`, `${t.path}.fontSize`);
    if (t.fontWeight) push(`${n}-font-weight`, String(t.fontWeight));
    if (t.lineHeight) push(`${n}-line-height`, t.lineHeight.ratio !== undefined ? String(t.lineHeight.ratio) : `${t.lineHeight.dim.value}${t.lineHeight.dim.unit}`);
    if (t.letterSpacing) push(`${n}-letter-spacing`, `${t.letterSpacing.value}${t.letterSpacing.unit}`);
  }
  for (const r of model.rounded) push(`--rounded-${kebab(r.name)}`, r.css, r.path);
  for (const s of model.spacing) push(`--spacing-${kebab(s.name)}`, s.css, s.path);
  for (const m of model.motion) {
    const n = `--motion-${kebab(m.name)}`;
    if (m.kind === 'transition') { push(`${n}-duration`, `${m.durationMs}ms`, `${m.path}.duration`); push(`${n}-delay`, `${m.delayMs}ms`); push(`${n}-easing`, m.easing, `${m.path}.timingFunction`); }
    else if (m.kind === 'duration') push(n, `${m.durationMs}ms`, m.path);
    else push(n, m.easing, m.path);
  }
  for (const c of model.components) {
    for (const [prop, p] of Object.entries(c.props)) {
      if (!COMPONENT_PROPS.includes(prop)) continue;
      const name = `--component-${kebab(c.name)}-${kebab(prop)}`;
      if (p.ref && ref.has(p.ref)) push(name, `var(${ref.get(p.ref)})`);
      else if (!isObj(p.value)) push(name, typeof p.value === 'number' ? `${p.value}px` : String(p.value));
    }
  }
  return V;
}

export function exportCss(model) {
  const V = cssVariables(model);
  const L = [`/* Generated by kit/designmd from DESIGN.md${model.name ? ` "${model.name}"` : ''}. Do not edit; edit DESIGN.md and export again. */`, ':root {'];
  for (const v of V) L.push(`  ${v.name}: ${v.value};`);
  L.push('}');
  const reduce = V.filter((v) => /^--motion-.*(-duration|-delay)$/.test(v.name) || model.motion.some((m) => m.kind === 'duration' && v.name === `--motion-${kebab(m.name)}`));
  if (reduce.length) { L.push('', '@media (prefers-reduced-motion: reduce) {', '  :root {'); for (const v of reduce) L.push(`    ${v.name}: 0ms;`); L.push('  }', '}'); }
  return L.join('\n') + '\n';
}

const nest = (pairs) => { const o = {}; for (const [path, v] of pairs) { const ks = path.split('.'); let n = o; ks.slice(0, -1).forEach((k) => { n[k] = isObj(n[k]) ? n[k] : {}; n = n[k]; }); n[ks.at(-1)] = v; } return o; };
export function exportTailwind3(model) {
  const ext = {};
  if (model.colors.length) ext.colors = nest(model.colors.map((c) => [c.name, c.css]));
  const fams = model.typography.filter((t) => t.fontFamily);
  if (fams.length) ext.fontFamily = Object.fromEntries(fams.map((t) => [kebab(t.name), t.fontFamily]));
  const sizes = model.typography.filter((t) => t.fontSize);
  if (sizes.length) ext.fontSize = Object.fromEntries(sizes.map((t) => { const o = {}; if (t.lineHeight) o.lineHeight = t.lineHeight.ratio !== undefined ? String(t.lineHeight.ratio) : `${t.lineHeight.dim.value}${t.lineHeight.dim.unit}`; if (t.letterSpacing) o.letterSpacing = `${t.letterSpacing.value}${t.letterSpacing.unit}`; if (t.fontWeight) o.fontWeight = String(t.fontWeight); return [kebab(t.name), [`${t.fontSize.value}${t.fontSize.unit}`, o]]; }));
  if (model.rounded.length) ext.borderRadius = Object.fromEntries(model.rounded.map((r) => [kebab(r.name), r.css]));
  if (model.spacing.length) ext.spacing = Object.fromEntries(model.spacing.map((s) => [kebab(s.name), s.css]));
  const tr = model.motion.filter((m) => m.kind !== 'easing'), ez = model.motion.filter((m) => m.easing);
  if (tr.length) ext.transitionDuration = Object.fromEntries(tr.map((m) => [kebab(m.name), `${m.durationMs}ms`]));
  if (ez.length) ext.transitionTimingFunction = Object.fromEntries(ez.map((m) => [kebab(m.name), m.bezier ? `cubic-bezier(${m.bezier.join(', ')})` : m.easing]));
  const dl = model.motion.filter((m) => m.kind === 'transition' && m.delayMs);
  if (dl.length) ext.transitionDelay = Object.fromEntries(dl.map((m) => [kebab(m.name), `${m.delayMs}ms`]));
  return { theme: { extend: ext } };
}
export function exportTailwind4(model) {
  const L = [`/* Generated by kit/designmd. Tailwind v4 theme variables. */`, '@theme {'];
  for (const c of model.colors) L.push(`  --color-${kebab(c.name)}: ${c.css};`);
  for (const t of model.typography) {
    const n = kebab(t.name);
    if (t.fontFamily) L.push(`  --font-${n}: ${t.fontFamily.map((f) => (/\s/.test(f) ? `"${f}"` : f)).join(', ')};`);
    if (t.fontSize) L.push(`  --text-${n}: ${t.fontSize.value}${t.fontSize.unit};`);
    if (t.lineHeight) L.push(`  --text-${n}--line-height: ${t.lineHeight.ratio ?? t.lineHeight.dim.value + t.lineHeight.dim.unit};`);
    if (t.letterSpacing) L.push(`  --text-${n}--letter-spacing: ${t.letterSpacing.value}${t.letterSpacing.unit};`);
    if (t.fontWeight) L.push(`  --text-${n}--font-weight: ${t.fontWeight};`);
  }
  for (const r of model.rounded) L.push(`  --radius-${kebab(r.name)}: ${r.css};`);
  for (const s of model.spacing) L.push(`  --spacing-${kebab(s.name)}: ${s.css};`);
  for (const m of model.motion.filter((x) => x.bezier)) L.push(`  --ease-${kebab(m.name)}: cubic-bezier(${m.bezier.join(', ')});`);
  L.push('}');
  const durs = model.motion.filter((m) => m.kind !== 'easing');
  if (durs.length) { L.push('', '/* Durations have no Tailwind v4 theme namespace; use them as arbitrary values, e.g. duration-(--duration-quick). */', ':root {'); for (const m of durs) L.push(`  --duration-${kebab(m.name)}: ${m.durationMs}ms;`); L.push('}'); }
  return L.join('\n') + '\n';
}

// W3C DTCG JSON in the same shape as kit/tokenextract's tokens.json (colour objects, { value, unit } dimensions and durations).
const dtcgColor = (c) => { const v = { colorSpace: 'srgb', components: c.srgb.map((x) => +x.toFixed(4)), hex: c.hex }; if (c.alpha < 1) v.alpha = +c.alpha.toFixed(3); return v; };
const dtcgDim = (d) => (d.unit === 'px' || d.unit === 'rem' ? { value: d.value, unit: d.unit } : d.unit === 'em' ? { value: d.value, unit: 'rem' } : { value: d.px ?? d.value, unit: 'px' });
export function exportDtcg(model) {
  const ext = (o) => ({ 'kit.designmd': o });
  const T = { $description: `Design tokens exported by kit/designmd from DESIGN.md${model.name ? ` "${model.name}"` : ''}.`, $extensions: ext({ name: model.name, generator: `kit/designmd ${VERSION}` }) };
  const setPath = (root, path, v) => { const ks = path.split('.'); let n = root; for (const k of ks.slice(0, -1)) n = n[k] ||= {}; n[ks.at(-1)] = v; };
  const tok = (value, extra) => { const t = { $value: value }; if (extra && Object.values(extra).some((x) => x !== null && x !== undefined)) t.$extensions = ext(Object.fromEntries(Object.entries(extra).filter(([, x]) => x !== null && x !== undefined))); return t; };
  if (model.colors.length) { T.color = { $type: 'color' }; for (const c of model.colors) setPath(T.color, c.name, tok(dtcgColor(c), { ref: c.ref, css: c.css })); }
  if (model.typography.length) {
    T.typography = { $type: 'typography' };
    for (const t of model.typography) {
      const fsPx = t.fontSize?.px ?? 16;
      const v = { fontFamily: t.fontFamily ?? ['sans-serif'], fontSize: t.fontSize ? dtcgDim(t.fontSize) : { value: 1, unit: 'rem' }, fontWeight: t.fontWeight ?? 400,
        lineHeight: t.lineHeight ? (t.lineHeight.ratio ?? +(t.lineHeight.dim.px / fsPx).toFixed(4)) : 1.2,
        letterSpacing: t.letterSpacing ? (t.letterSpacing.unit === 'em' ? { value: +(t.letterSpacing.value * fsPx).toFixed(4), unit: 'px' } : dtcgDim(t.letterSpacing)) : { value: 0, unit: 'px' } };
      setPath(T.typography, t.name, tok(v, { ref: t.ref }));
    }
  }
  if (model.rounded.length) { T.radius = { $type: 'dimension' }; for (const r of model.rounded) setPath(T.radius, r.name, tok(dtcgDim(r.d), { ref: r.ref })); }
  if (model.spacing.length) { T.space = { $type: 'dimension' }; for (const s of model.spacing) setPath(T.space, s.name, tok(dtcgDim(s.d), { ref: s.ref })); }
  const durs = model.motion.filter((m) => m.kind === 'duration'), eases = model.motion.filter((m) => m.kind === 'easing'), trs = model.motion.filter((m) => m.kind === 'transition');
  if (durs.length) { T.duration = { $type: 'duration' }; for (const m of durs) setPath(T.duration, m.name, tok({ value: m.durationMs, unit: 'ms' })); }
  if (eases.length) { T.easing = { $type: 'cubicBezier' }; for (const m of eases) setPath(T.easing, m.name, m.bezier ? tok(m.bezier, { css: m.easing }) : { $value: [0, 0, 1, 1], $description: `No cubic Bezier form: ${m.easing}`, $extensions: ext({ css: m.easing }) }); }
  if (trs.length) { T.transition = { $type: 'transition' }; for (const m of trs) setPath(T.transition, m.name, tok({ duration: { value: m.durationMs, unit: 'ms' }, delay: { value: m.delayMs, unit: 'ms' }, timingFunction: m.bezier ?? [0, 0, 1, 1] }, { css: m.easing })); }
  if (model.components.length) T.$extensions['kit.designmd'].components = Object.fromEntries(model.components.map((c) => [c.name, Object.fromEntries(Object.entries(c.props).map(([k, p]) => [k, p.ref ? `{${p.ref}}` : p.value]))]));
  return T;
}

// Shared by the three and gsap modules: the same evaluator source text is embedded, so 3D and web motion agree.
function motionTables(model) {
  const ease = {}, duration = {}, motion = {};
  for (const m of model.motion) {
    if (m.bezier) ease[m.name] = m.bezier;
    if (m.kind !== 'easing') duration[m.name] = m.durationMs / 1000;
    if (m.kind === 'transition') motion[m.name] = { duration: m.durationMs / 1000, delay: m.delayMs / 1000, ease: m.bezier ? m.name : null, css: m.easing };
  }
  return { ease, duration, motion };
}
const MOTION_RUNTIME = (tables) => `${cubicBezier.toString()}

const EASE_POINTS = ${JSON.stringify(tables.ease)};
/** Easing functions from DESIGN.md motion tokens: ease.name(progress 0..1) -> eased value. */
export const ease = Object.fromEntries(Object.entries(EASE_POINTS).map(([k, p]) => [k, cubicBezier(...p)]));
/** Durations in seconds (GSAP and Three.js clocks use seconds). */
export const duration = ${JSON.stringify(tables.duration)};
/** Motion tokens: { duration, delay } in seconds, ease as a function. */
export const motion = Object.fromEntries(Object.entries(${JSON.stringify(tables.motion)}).map(([k, m]) => [k, { duration: m.duration, delay: m.delay, ease: m.ease ? ease[m.ease] : (t) => t, css: m.css }]));
/** True when the user asks for reduced motion (always false outside a browser). */
export const prefersReducedMotion = () => typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
/** Eased progress of a motion token at elapsed seconds since it started; jumps to 1 under reduced motion. */
export function progress(token, elapsed, { reduced = prefersReducedMotion() } = {}) {
  const m = motion[token];
  if (!m) throw new Error('unknown motion token ' + token);
  if (reduced || m.duration === 0) return elapsed >= 0 ? 1 : 0;
  const t = Math.min(1, Math.max(0, (elapsed - m.delay) / m.duration));
  return m.ease(t);
}
export { cubicBezier };
`;

export function exportThree(model) {
  const preset = { generator: `kit/designmd ${VERSION}`, name: model.name, colorSpace: 'srgb-linear',
    note: 'Colours are linear sRGB (exact sRGB transfer). Light intensity is a relative number: Three.js DirectionalLight.intensity and Blender Sun strength use it as is; set exposure per renderer.',
    materials: model.materials, lights: model.lights, motion: model.motion.map(({ name, kind, durationMs, delayMs, easing, bezier }) => ({ name, kind, durationMs, delayMs, easing, bezier })) };
  const mod = `// Generated by kit/designmd from DESIGN.md${model.name ? ` "${model.name}"` : ''}. Three.js materials, a light rig and motion from design tokens.
// Usage: import * as THREE from 'three'; import { createMaterials, createLightRig, ease, duration } from './three-materials.mjs';
export const preset = ${JSON.stringify(preset, null, 1)};

const PHYSICAL_ONLY = ['clearcoat', 'clearcoatRoughness', 'transmission', 'sheen', 'iridescence', 'ior', 'specularIntensity'];
/** Plain parameter objects per colour role, ready for new THREE.MeshStandardMaterial(params) or MeshPhysicalMaterial. Colours are linear sRGB arrays. */
export const materialParams = Object.fromEntries(preset.materials.map((m) => {
  const p = { name: m.name, color: m.color, roughness: m.roughness, metalness: m.metalness, emissive: m.emissive, emissiveIntensity: m.emissiveIntensity, opacity: m.opacity, transparent: m.transparent };
  if (m.type === 'MeshPhysicalMaterial') for (const k of PHYSICAL_ONLY) if (m[k] !== undefined) p[k] = m[k];
  return [m.name, { type: m.type, params: p }];
}));

/** Build the materials with your THREE namespace. Colours are set as linear sRGB, so they match DESIGN.md under Three's colour management. */
export function createMaterials(THREE) {
  const out = {};
  for (const [name, { type, params }] of Object.entries(materialParams)) {
    const { color, emissive, ...rest } = params;
    const mat = new THREE[type](rest);
    mat.color.setRGB(color[0], color[1], color[2], THREE.LinearSRGBColorSpace);
    mat.emissive.setRGB(emissive[0], emissive[1], emissive[2], THREE.LinearSRGBColorSpace);
    mat.userData.designmdRole = name;
    out[name] = mat;
  }
  return out;
}

/** A light rig (key, fill, rim by default) as a THREE.Group of DirectionalLights aimed at the origin. */
export function createLightRig(THREE) {
  const group = new THREE.Group();
  group.name = 'designmd-light-rig';
  for (const l of preset.lights) {
    const light = l.type === 'ambient' ? new THREE.AmbientLight() : new THREE.DirectionalLight();
    light.name = l.name;
    light.color.setRGB(l.color[0], l.color[1], l.color[2], THREE.LinearSRGBColorSpace);
    light.intensity = l.intensity;
    if (l.type !== 'ambient') light.position.set(l.position[0], l.position[1], l.position[2]);
    group.add(light);
  }
  return group;
}

${MOTION_RUNTIME(motionTables(model))}`;
  return { preset, module: mod };
}

export function exportGsap(model) {
  return `// Generated by kit/designmd from DESIGN.md${model.name ? ` "${model.name}"` : ''}. Motion tokens as plain easing functions and durations.
// GSAP accepts a function as ease: gsap.to(el, { x: 100, duration: duration.quick, ease: ease.quick }). No plugins needed.
// The same evaluator is embedded in the Three.js export, so UI and 3D motion share one curve.
${MOTION_RUNTIME(motionTables(model))}`;
}

export function exportBlender(model) {
  const data = { name: model.name, materials: model.materials, lights: model.lights };
  return `"""Generated by kit/designmd from DESIGN.md${model.name ? ` "${model.name}"` : ''}.
Creates Principled BSDF materials named by colour role (linear base colours, roughness, metallic, coat, emission)
and the light rig as Sun lamps aimed at the origin.

Run headless:  blender -b --python this_file.py -- [--save out.blend]
"""
import json
import sys

import bpy
from mathutils import Vector

DATA = json.loads(${JSON.stringify(JSON.stringify(data))})


def principled(mat):
    """Return the material's Principled BSDF node, building a minimal node tree when there is none."""
    if hasattr(mat, "use_nodes") and not mat.use_nodes:
        try:
            mat.use_nodes = True
        except Exception:
            pass
    tree = mat.node_tree
    node = next((n for n in tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if node is None:
        tree.nodes.clear()
        node = tree.nodes.new("ShaderNodeBsdfPrincipled")
        out = tree.nodes.new("ShaderNodeOutputMaterial")
        out.location = (300, 0)
        tree.links.new(node.outputs["BSDF"], out.inputs["Surface"])
    return node


def set_input(node, names, value):
    for n in names:
        if n in node.inputs:
            node.inputs[n].default_value = value
            return True
    return False


made = []
for m in DATA["materials"]:
    mat = bpy.data.materials.get(m["name"]) or bpy.data.materials.new(m["name"])
    node = principled(mat)
    rgba = (m["color"][0], m["color"][1], m["color"][2], 1.0)
    set_input(node, ["Base Color"], rgba)
    set_input(node, ["Roughness"], m["roughness"])
    set_input(node, ["Metallic"], m["metalness"])
    if m.get("clearcoat") is not None:
        set_input(node, ["Coat Weight", "Clearcoat"], m["clearcoat"])
    if m.get("clearcoatRoughness") is not None:
        set_input(node, ["Coat Roughness", "Clearcoat Roughness"], m["clearcoatRoughness"])
    if m.get("transmission") is not None:
        set_input(node, ["Transmission Weight", "Transmission"], m["transmission"])
    if m.get("ior") is not None:
        set_input(node, ["IOR"], m["ior"])
    if m.get("emissiveIntensity", 0) > 0:
        e = m["emissive"]
        set_input(node, ["Emission Color", "Emission"], (e[0], e[1], e[2], 1.0))
        set_input(node, ["Emission Strength"], m["emissiveIntensity"])
    if m.get("opacity", 1) < 1:
        set_input(node, ["Alpha"], m["opacity"])
    mat.diffuse_color = rgba
    mat.roughness = m["roughness"]
    mat.metallic = m["metalness"]
    mat["designmd_role"] = m["role"]
    mat.use_fake_user = True
    made.append(mat.name)

rig = bpy.data.collections.get("designmd light rig") or bpy.data.collections.new("designmd light rig")
if rig.name not in bpy.context.scene.collection.children:
    bpy.context.scene.collection.children.link(rig)
for l in DATA["lights"]:
    name = "designmd " + l["name"]
    if l["type"] == "ambient":
        world = bpy.context.scene.world
        if world and world.node_tree:
            bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
            if bg:
                bg.inputs["Color"].default_value = (l["color"][0], l["color"][1], l["color"][2], 1.0)
                bg.inputs["Strength"].default_value = l["intensity"]
        continue
    light = bpy.data.lights.get(name) or bpy.data.lights.new(name, "SUN")
    light.color = tuple(l["color"])
    light.energy = l["intensity"]
    obj = bpy.data.objects.get(name) or bpy.data.objects.new(name, light)
    if obj.name not in rig.objects:
        rig.objects.link(obj)
    loc = Vector(l["blenderLocation"])
    obj.location = loc
    obj.rotation_euler = (-loc).to_track_quat("-Z", "Y").to_euler()
    obj["designmd_light"] = l["name"]

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if "--save" in args:
    path = args[args.index("--save") + 1]
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
print("designmd: %d materials, %d lights" % (len(made), len(DATA["lights"])))
`;
}

// =====================================================================================================
// from-tokens: kit/tokenextract tokens.json (or our own DTCG export) -> DESIGN.md.
// =====================================================================================================
const yamlKey = (k) => (/^[A-Za-z0-9_-]+$/.test(k) ? k : JSON.stringify(k));
const yamlScalar = (v) => (typeof v === 'number' || typeof v === 'boolean' || v === null ? String(v) : /^-?(\d+\.?\d*|\.\d+)(px|rem|em|ms|s|deg|K)$/.test(v) ? v : JSON.stringify(v));
export function toYaml(obj, indent = 0) {
  const pad = ' '.repeat(indent); const L = [];
  for (const [k, v] of Object.entries(obj)) {
    if (v === undefined) continue;
    if (isObj(v) && Object.keys(v).length) { L.push(`${pad}${yamlKey(k)}:`); L.push(toYaml(v, indent + 2)); }
    else if (Array.isArray(v)) L.push(`${pad}${yamlKey(k)}: [${v.map(yamlScalar).join(', ')}]`);
    else L.push(`${pad}${yamlKey(k)}: ${isObj(v) ? '{}' : yamlScalar(v)}`);
  }
  return L.join('\n');
}

export function fromTokens(T, { name, source = 'tokens.json' } = {}) {
  const kids = (node) => Object.entries(node || {}).filter(([k]) => !k.startsWith('$'));
  const myExt = (t) => t?.$extensions?.['kit.designmd'] || {};
  const teExt = (t) => t?.$extensions?.['kit.tokenextract'] || {};
  const walkTokens = (node, path = [], type = node?.$type) => {
    const out = [];
    for (const [k, v] of kids(node)) {
      const t = v.$type || type;
      if (v.$value !== undefined) out.push({ path: [...path, k], type: t, tok: v });
      else if (isObj(v)) out.push(...walkTokens(v, [...path, k], t));
    }
    return out;
  };
  const setP = (root, path, v) => { let n = root; for (const k of path.slice(0, -1)) n = n[k] ||= {}; n[path.at(-1)] = v; };
  const dim = (d) => (isObj(d) ? `${d.value}${d.unit}` : typeof d === 'number' ? `${d}px` : String(d));
  const colorStr = (v) => { if (typeof v === 'string') return v; if (v.hex) return v.alpha !== undefined && v.alpha < 1 ? v.hex + Math.round(v.alpha * 255).toString(16).padStart(2, '0') : v.hex; return toHex(v.components) + (v.alpha !== undefined && v.alpha < 1 ? Math.round(v.alpha * 255).toString(16).padStart(2, '0') : ''); };
  const bez = (b) => (Array.isArray(b) ? `cubic-bezier(${b.join(', ')})` : String(b));
  const refBack = (r) => (r ? `{${r}}` : null);

  const Y = { version: 'alpha', name: name || T.$extensions?.['kit.designmd']?.name || 'Extracted design system', description: `Built by kit/designmd from ${source}; review before adopting.` };
  const colorToks = walkTokens(T.color);
  if (colorToks.length) {
    Y.colors = {};
    for (const c of colorToks) setP(Y.colors, c.path, refBack(myExt(c.tok).ref) || colorStr(c.tok.$value));
    const all = colorToks.filter((c) => !myExt(c.tok).ref);
    const brand = all.filter((c) => c.path[0] === 'brand');
    const roleCount = (c, r) => teExt(c.tok).roles?.[r] || 0;
    const neutrals = all.filter((c) => c.path[0] === 'neutral');
    const ref = (c) => `{colors.${c.path.join('.')}}`;
    if (!Y.colors.primary && (brand[0] || all[0])) Y.colors.primary = ref(brand[0] || all[0]);
    const bg = [...neutrals].sort((a, b) => roleCount(b, 'background') - roleCount(a, 'background'))[0];
    const fg = [...neutrals].filter((c) => c !== bg).sort((a, b) => roleCount(b, 'text') - roleCount(a, 'text'))[0];
    if (bg && roleCount(bg, 'background') && !Y.colors.background) Y.colors.background = ref(bg);
    if (fg && roleCount(fg, 'text') && !Y.colors['on-background']) Y.colors['on-background'] = ref(fg);
    const prim = brand[0] || all[0];
    if (prim && !Y.colors['on-primary'] && neutrals.length) {
      const pc = parseColor(colorStr(prim.tok.$value));
      const best = neutrals.map((n) => ({ n, r: contrastRatio(parseColor(colorStr(n.tok.$value)).srgb, pc.srgb) })).sort((a, b) => b.r - a.r)[0];
      if (best) Y.colors['on-primary'] = ref(best.n);
    }
  }
  const typoToks = walkTokens(T.typography);
  if (typoToks.length) {
    Y.typography = {};
    for (const t of typoToks) {
      if (myExt(t.tok).ref) { setP(Y.typography, t.path, `{${myExt(t.tok).ref}}`); continue; }
      const v = t.tok.$value; const o = {};
      if (v.fontFamily) o.fontFamily = Array.isArray(v.fontFamily) ? v.fontFamily.map((f) => (/[\s,]/.test(f) ? `"${f}"` : f)).join(', ') : v.fontFamily;
      if (v.fontSize !== undefined) o.fontSize = dim(v.fontSize);
      if (v.fontWeight !== undefined) o.fontWeight = v.fontWeight;
      if (v.lineHeight !== undefined) o.lineHeight = v.lineHeight;
      if (v.letterSpacing !== undefined) o.letterSpacing = dim(v.letterSpacing);
      setP(Y.typography, t.path, o);
    }
  }
  const dimGroup = (src, dst) => { const ts = walkTokens(T[src]); if (!ts.length) return; Y[dst] = {}; for (const t of ts) setP(Y[dst], t.path, refBack(myExt(t.tok).ref) || dim(t.tok.$value)); };
  dimGroup('radius', 'rounded');
  dimGroup('space', 'spacing');
  const mo = {};
  for (const t of walkTokens(T.duration)) setP(mo, t.path, dim(t.tok.$value));
  for (const t of walkTokens(T.easing)) setP(mo, t.path, myExt(t.tok).css && !Array.isArray(t.tok.$value) ? myExt(t.tok).css : bez(t.tok.$value));
  for (const t of walkTokens(T.transition)) { const v = t.tok.$value; const m = { duration: dim(v.duration) }; if (v.delay && v.delay.value) m.delay = dim(v.delay); m.timingFunction = bez(v.timingFunction); setP(mo, t.path, m); }
  if (Object.keys(mo).length) Y.motion = mo;
  const comps = T.$extensions?.['kit.designmd']?.components;
  if (comps) Y.components = comps;
  else if (Y.colors?.primary && Y.colors['on-primary']) {
    Y.components = { 'button-primary': { backgroundColor: '{colors.primary}', textColor: '{colors.on-primary}' } };
    if (Y.rounded) Y.components['button-primary'].rounded = `{rounded.${Object.keys(Y.rounded)[0]}}`;
    if (Y.colors.background && Y.colors['on-background']) Y.components.page = { backgroundColor: '{colors.background}', textColor: '{colors.on-background}' };
  }
  const shadows = walkTokens(T.shadow), bps = walkTokens(T.breakpoint);
  const spaceDesc = T.space?.$description;
  const list = (ts, f) => ts.map((t) => `- \`${t.path.join('.')}\`: ${f(t)}`).join('\n') || '_None._';
  const body = [
    '## Overview', '', `Draft built by kit/designmd from \`${source}\`. The values are measured, the intent is not: a person must write the identity, voice and rules below before this file becomes the authority.`, '',
    '## Colors', '', list(colorToks, (t) => `${colorStr(t.tok.$value)}${teExt(t.tok).roles ? ` (${Object.entries(teExt(t.tok).roles).map(([r, n]) => `${r} ${n}`).join(', ')})` : ''}`), '',
    '## Typography', '', list(typoToks, (t) => { const v = t.tok.$value; return isObj(v) ? `${dim(v.fontSize)} / ${v.lineHeight} at ${v.fontWeight}` : String(v); }), '',
    '## Layout', '', spaceDesc ? `${spaceDesc}.` : 'Spacing scale as tokenised above.', bps.length ? `Breakpoints: ${bps.map((t) => dim(t.tok.$value)).join(', ')}.` : 'No breakpoints recorded.', '',
    '## Elevation & Depth', '', shadows.length ? list(shadows, (t) => `\`${teExt(t.tok).css || JSON.stringify(t.tok.$value)}\``) : '_No shadows recorded._', '',
    '## Shapes', '', Y.rounded ? `Corner radii: ${Object.values(Y.rounded).join(', ')}.` : '_No radii recorded._', '',
    '## Motion & Micro-interaction', '', Y.motion ? 'Durations and easings as tokenised above. Under prefers-reduced-motion, durations drop to 0 ms (the CSS export does this) and nothing moves on its own.' : '_No motion recorded._', '',
    '## Voice & Content Strategy', '', '_To fill in._', '',
    '## Components', '', Y.components ? Object.keys(Y.components).map((c) => `- \`${c}\``).join('\n') : '_None defined._', '',
    "## Do's and Don'ts", '', '_To fill in._', '',
  ];
  return `---\n${toYaml(Y)}\n---\n\n${body.join('\n')}`;
}

// =====================================================================================================
// CLI.
// =====================================================================================================
function usage() {
  return `designmd ${VERSION}
  node designmd.mjs parse <DESIGN.md>
  node designmd.mjs lint <DESIGN.md> [--out report.json] [--de 2.0] [--max-duration 1000]
  node designmd.mjs diff <before.md> <after.md> [--out diff.json]
  node designmd.mjs export <DESIGN.md> --format css|tailwind3|tailwind4|dtcg|three|blender|gsap [--out file-or-dir]
  node designmd.mjs from-tokens <tokens.json> [--out DESIGN.md] [--name "Name"]
Exit codes: lint 1 on errors; diff 1 on a regression; 2 on unreadable input or bad usage.`;
}
const readIn = (f) => (f === '-' ? readFileSync(0, 'utf8') : readFileSync(f, 'utf8'));
const write = (out, text) => { if (!out) { process.stdout.write(text.endsWith('\n') ? text : text + '\n'); return; } mkdirSync(dirname(resolve(out)), { recursive: true }); writeFileSync(out, text); };

async function main(argv) {
  const [cmd, ...rest] = argv;
  const pos = []; const opt = {};
  for (let i = 0; i < rest.length; i++) { if (rest[i].startsWith('--')) opt[rest[i].slice(2)] = rest[i + 1] !== undefined && !rest[i + 1].startsWith('--') ? rest[++i] : true; else pos.push(rest[i]); }
  const lintOpts = { ...(opt.de ? { de: +opt.de } : {}), ...(opt['max-duration'] ? { maxDuration: +opt['max-duration'] } : {}) };
  let text;
  try { text = pos.map(readIn); } catch (e) { console.error(`designmd: cannot read input: ${e.message}`); return 2; }
  switch (cmd) {
    case 'parse': {
      if (!text[0]) break;
      const d = parseDesignMd(text[0]);
      write(opt.out, JSON.stringify({ title: d.title, tokens: d.tokens, sections: d.sections.map(({ name, canonical, line, prose }) => ({ name, canonical, line, prose })), issues: d.issues }, null, 2));
      return 0;
    }
    case 'lint': {
      if (!text[0]) break;
      const r = lint(text[0], lintOpts);
      write(opt.out, JSON.stringify(r, null, 2));
      if (opt.out) console.log(`designmd lint: ${r.summary.errors} errors, ${r.summary.warnings} warnings, ${r.summary.infos} infos -> ${opt.out}`);
      return r.summary.errors ? 1 : 0;
    }
    case 'diff': {
      if (text.length < 2) break;
      const r = diff(text[0], text[1], lintOpts);
      write(opt.out, JSON.stringify(r, null, 2));
      return r.regression ? 1 : 0;
    }
    case 'export': {
      if (!text[0]) break;
      const model = buildModel(text[0], lintOpts);
      for (const s of model.analysis.slots.filter((x) => x.error)) console.error(`designmd export: skipped ${s.path} (unresolved)`);
      switch (opt.format) {
        case 'css': write(opt.out, exportCss(model)); return 0;
        case 'tailwind3': case 'json-tailwind': case 'tailwind': write(opt.out, JSON.stringify(exportTailwind3(model), null, 2)); return 0;
        case 'tailwind4': case 'css-tailwind': write(opt.out, exportTailwind4(model)); return 0;
        case 'dtcg': write(opt.out, JSON.stringify(exportDtcg(model), null, 2)); return 0;
        case 'gsap': write(opt.out, exportGsap(model)); return 0;
        case 'blender': write(opt.out, exportBlender(model)); return 0;
        case 'three': {
          const t = exportThree(model);
          if (!opt.out) { write(null, JSON.stringify(t.preset, null, 2)); return 0; }
          mkdirSync(opt.out, { recursive: true });
          writeFileSync(join(opt.out, 'three-preset.json'), JSON.stringify(t.preset, null, 2));
          writeFileSync(join(opt.out, 'three-materials.mjs'), t.module);
          console.log(`designmd export three: ${t.preset.materials.length} materials, ${t.preset.lights.length} lights, ${t.preset.motion.length} motion tokens -> ${opt.out}`);
          return 0;
        }
        default: console.error(`designmd: unknown --format ${opt.format}\n${usage()}`); return 1;
      }
    }
    case 'from-tokens': {
      if (!text[0]) break;
      let T;
      try { T = JSON.parse(text[0]); } catch (e) { console.error(`designmd: tokens.json is not JSON: ${e.message}`); return 2; }
      write(opt.out, fromTokens(T, { name: opt.name, source: pos[0].replace(/\\/g, '/') }));
      return 0;
    }
  }
  console.error(usage());
  return 2;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) process.exitCode = await main(process.argv.slice(2));

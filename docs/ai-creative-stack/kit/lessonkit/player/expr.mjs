// A small, safe expression reader for lesson files. No eval and no method calls: numbers, strings, paths and math.
//   compile('abs(driven.rpm) * in.driven_teeth')(scope) -> number
// Dotted paths read the scope; array indices are path parts (contacts.0.x).
const FN = {
  abs: Math.abs, sign: Math.sign, sqrt: Math.sqrt, sin: Math.sin, cos: Math.cos, tan: Math.tan, acos: Math.acos, asin: Math.asin,
  atan2: Math.atan2, hypot: Math.hypot, min: Math.min, max: Math.max, round: Math.round, floor: Math.floor, pow: Math.pow, exp: Math.exp,
  rad: (d) => (d * Math.PI) / 180, deg: (r) => (r * 180) / Math.PI,
  mod: (a, b) => ((a % b) + b) % b,
  // Signed smallest difference between two angles in degrees.
  angdiff: (a, b) => ((((a - b) % 360) + 540) % 360) - 180,
};
const TOKEN = /\s*(?:(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)|([A-Za-z_]\w*(?:\.\w+)*)|("[^"]*")|(<=|>=|==|!=|[-+*/^(),<>]))/y;

export function getPath(scope, path) {
  let v = scope;
  for (const key of path.split('.')) {
    if (v === null || typeof v !== 'object' || !Object.hasOwn(v, key) || (Array.isArray(v) && !/^[0-9]+$/.test(key))) throw new ReferenceError(`no value at "${path}"`);
    v = v[key];
  }
  return v;
}

export function setPath(scope, path, value) {
  const keys = path.split('.');
  let v = scope;
  for (const key of keys.slice(0, -1)) v = v[key];
  v[keys.at(-1)] = value;
}

function tokenize(text) {
  const out = [];
  let at = 0;
  while (at < text.length && text.slice(at).trim()) {
    TOKEN.lastIndex = at;
    const m = TOKEN.exec(text);
    if (!m) throw new SyntaxError(`cannot read "${text}" at "${text.slice(at)}"`);
    at = TOKEN.lastIndex;
    if (m[1] !== undefined) out.push({ k: 'num', v: Number(m[1]) });
    else if (m[2] !== undefined) out.push({ k: 'path', v: m[2] });
    else if (m[3] !== undefined) out.push({ k: 'str', v: m[3].slice(1, -1) });
    else out.push({ k: m[4] });
  }
  return out;
}

const COMPARE = {
  '<': (a, b) => a < b, '>': (a, b) => a > b, '<=': (a, b) => a <= b, '>=': (a, b) => a >= b, '==': (a, b) => a === b, '!=': (a, b) => a !== b,
};

const cache = new Map();
export function compile(text) {
  if (typeof text === 'number') return () => text;
  if (cache.has(text)) return cache.get(text);
  const toks = tokenize(text);
  let i = 0;
  const peek = () => toks[i]?.k;
  const eat = (k) => { if (peek() !== k) throw new SyntaxError(`expected "${k}" in "${text}"`); i++; };
  function primary() {
    const t = toks[i++];
    if (!t) throw new SyntaxError(`unexpected end of "${text}"`);
    if (t.k === 'num' || t.k === 'str') return () => t.v;
    if (t.k === '(') { const e = compare(); eat(')'); return e; }
    if (t.k === 'path') {
      if (peek() === '(') {
        const fn = Object.hasOwn(FN, t.v) ? FN[t.v] : null;
        if (!fn) throw new SyntaxError(`unknown function "${t.v}"`);
        eat('(');
        const args = [];
        if (peek() !== ')') { args.push(compare()); while (peek() === ',') { i++; args.push(compare()); } }
        eat(')');
        return (s) => fn(...args.map((a) => a(s)));
      }
      if (t.v === 'pi') return () => Math.PI;
      return (s) => getPath(s, t.v);
    }
    throw new SyntaxError(`unexpected "${t.k}" in "${text}"`);
  }
  function unary() { if (peek() === '-') { i++; const e = unary(); return (s) => -e(s); } return power(); }
  function power() { const b = primary(); if (peek() === '^') { i++; const e = unary(); return (s) => b(s) ** e(s); } return b; }
  function product() {
    let l = unary();
    while (peek() === '*' || peek() === '/') {
      const op = toks[i++].k, a = l, r = unary();
      l = op === '*' ? (s) => a(s) * r(s) : (s) => a(s) / r(s);
    }
    return l;
  }
  function sum() {
    let l = product();
    while (peek() === '+' || peek() === '-') {
      const op = toks[i++].k, a = l, r = product();
      l = op === '+' ? (s) => a(s) + r(s) : (s) => a(s) - r(s);
    }
    return l;
  }
  function compare() {
    const a = sum(), op = peek();
    if (!Object.hasOwn(COMPARE, op ?? '')) return a;
    i++;
    const b = sum();
    return (s) => COMPARE[op](a(s), b(s));
  }
  const fn = compare();
  if (i !== toks.length) throw new SyntaxError(`extra input in "${text}"`);
  cache.set(text, fn);
  return fn;
}

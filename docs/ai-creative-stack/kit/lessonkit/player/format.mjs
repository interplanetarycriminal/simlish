// Number formatting and caption templates. Text is always made from state, never typed in as a number.
import { compile } from './expr.mjs';

const MINUS = '\u2212';
const THIN = '\u2009';

/** Fixed digits, a real minus sign, never "-0". */
export function formatNumber(value, digits = 0, { plus = false } = {}) {
  if (typeof value !== 'number' || !Number.isFinite(value)) return 'no value';
  const s = Math.abs(value).toFixed(digits);
  const zero = Number(s) === 0;
  const [whole, frac] = s.split('.');
  const grouped = whole.replace(/\B(?=(\d{3})+$)/g, THIN);
  return (value < 0 && !zero ? MINUS : plus && !zero ? '+' : '') + grouped + (frac ? '.' + frac : '');
}

/** Every number in a piece of on-screen text, as JavaScript numbers. */
export function parseNumbers(text) {
  const plain = String(text).replace(/[\u2009\u202f\u00a0]/g, '').replace(/\u2212/g, '-');
  return [...plain.matchAll(/(?<![\w.])[-+]?\d+(?:\.\d+)?/g)].map((m) => Number(m[0]));
}

/**
 * "{driven.rpm|1}" becomes the state value with one digit. "{driven.sense}" inserts a word. "{mesh.x|1,+}" shows a plus sign.
 * Paths in `hidden` become "?" until they are revealed.
 */
export function fillTemplate(text, scope, hidden = new Set()) {
  return text.replace(/\{([^}|]+)(?:\|([^}]*))?\}/g, (all, expr, opts) => {
    const path = expr.trim();
    if ([...hidden].some((h) => path.includes(h))) return '?';
    const v = compile(path)(scope);
    if (typeof v === 'string') return v;
    const [digits, flag] = (opts || '0').split(',');
    return formatNumber(v, Number(digits), { plus: flag === '+' });
  });
}

/** The expressions a template reads, with their digits. */
export const templateParts = (text) => [...text.matchAll(/\{([^}|]+)(?:\|([^}]*))?\}/g)].map((m) => ({ path: m[1].trim(), digits: Number((m[2] || '0').split(',')[0]) }));

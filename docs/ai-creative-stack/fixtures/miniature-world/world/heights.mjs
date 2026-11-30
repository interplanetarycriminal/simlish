#!/usr/bin/env node
// Write the terrain posts into world/manifest.json from its own recipe (terrain.extras.recipe). Deterministic.
//
//   node world/heights.mjs           write
//   node world/heights.mjs --check   exit 1 if the stored posts are not what the recipe gives
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { fill } from './terrain.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
/** Compact, hand-editable JSON: arrays of plain values stay on one line. */
export function format(v, pad = '') {
  const simple = (x) => x === null || typeof x !== 'object';
  if (simple(v)) return JSON.stringify(v);
  if (Array.isArray(v)) {
    if (v.every(simple) || (v.length <= 8 && v.every((x) => Array.isArray(x) && x.length <= 4 && x.every(simple)))) return `[${v.map((x) => (simple(x) ? JSON.stringify(x) : `[${x.map((y) => JSON.stringify(y)).join(', ')}]`)).join(', ')}]`;
    return `[\n${v.map((x) => `${pad} ${format(x, `${pad} `)}`).join(',\n')}\n${pad}]`;
  }
  const keys = Object.keys(v);
  if (!keys.length) return '{}';
  const flat = `{ ${keys.map((k) => `${JSON.stringify(k)}: ${simple(v[k]) || (Array.isArray(v[k]) && v[k].every(simple)) ? format(v[k]) : '\u0000'}`).join(', ')} }`;
  if (!flat.includes('\u0000') && flat.length < 120) return flat;
  return `{\n${keys.map((k) => `${pad} ${JSON.stringify(k)}: ${format(v[k], `${pad} `)}`).join(',\n')}\n${pad}}`;
}

if (process.argv[1] && pathToFileURL(resolve(process.argv[1])).href === import.meta.url) {
  const file = join(HERE, 'manifest.json'), text = readFileSync(file, 'utf8'), m = JSON.parse(text);
  const before = JSON.stringify(m.terrain.tiles.map((t) => t.heights));
  fill(m);
  const same = before === JSON.stringify(m.terrain.tiles.map((t) => t.heights));
  if (process.argv.includes('--check')) { console.log(same ? 'PASS posts match the recipe' : 'FAIL posts differ from the recipe'); process.exitCode = same ? 0 : 1; } else writeFileSync(file, `${format(m)}\n`);
}

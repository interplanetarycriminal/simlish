#!/usr/bin/env node
// Compile film/events.json (beats as exact fractions) to film/timing.json (integer frames and sample indices).
// Every value is multiplied exactly and rounded once. Picture and sound both read timing.json and nothing else.
//
//   node film/timing.mjs           write film/timing.json
//   node film/timing.mjs --check   exit 1 if the stored file is stale
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
export function rational(x) {
  const s = String(x).trim(), m = /^(-?\d+)(?:\/([1-9]\d*)|\.(\d+))?$/.exec(s);
  if (!m) throw new Error(`Not an exact number: ${s}`);
  if (m[3] !== undefined) return [BigInt(m[1] + m[3]), 10n ** BigInt(m[3].length)];
  return [BigInt(m[1]), BigInt(m[2] || 1)];
}
export const mul = (a, b) => [a[0] * b[0], a[1] * b[1]];
export const div = (a, b) => [a[0] * b[1], a[1] * b[0]];
/** Round half up, once. */
export const round = ([n, d]) => { const t = 2n * n + d, q = 2n * d; return Number(t >= 0n ? t / q : -((-t + q - 1n) / q)); };
export function compile(src) {
  const bpm = rational(src.bpm), fps = rational(src.fps), perBeat = div(mul([60n, 1n], fps), bpm);
  const frame = (b) => round(mul(rational(b), perBeat)), sample = (f) => round(div(mul([BigInt(f), 1n], [BigInt(src.sample_rate), 1n]), fps));
  const frames = frame(src.beats);
  return {
    schema: 'lull-hill-timing/1', source: 'film/events.json', title: src.title, size: src.size, fps: src.fps, frames, sample_rate: src.sample_rate, samples: sample(frames), frames_per_beat: String(perBeat[0] / perBeat[1]) + (perBeat[0] % perBeat[1] ? `+${perBeat[0] % perBeat[1]}/${perBeat[1]}` : ''),
    shots: src.shots.map((s) => ({ id: s.id, start: frame(s.from), end: frame(s.to) })),
    events: src.events.map((e) => ({ id: e.id, beat: e.beat, frame: frame(e.beat), sample: sample(frame(e.beat)), voice: e.voice, ...(e.note ? { note: e.note } : {}) })),
  };
}
if (process.argv[1] && pathToFileURL(resolve(process.argv[1])).href === import.meta.url) {
  const out = `${JSON.stringify(compile(JSON.parse(readFileSync(join(HERE, 'events.json'), 'utf8'))), null, 1)}\n`, file = join(HERE, 'timing.json');
  if (process.argv.includes('--check')) { let old = ''; try { old = readFileSync(file, 'utf8'); } catch { /* missing */ } console.log(old === out ? 'PASS timing.json is current' : 'FAIL timing.json is stale'); process.exitCode = old === out ? 0 : 1; } else writeFileSync(file, out);
}

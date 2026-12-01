#!/usr/bin/env node
// Render the film: timing, sound, frames through kit/framecap, one tagged encode, contact sheet, approval stills.
//
//   node film/render.mjs                    1920x1080, six capture processes, out/a-good-wind.mp4
//   node film/render.mjs --size 960x540 --upscale --out out/tmp/draft.mp4
//   node film/render.mjs --keep             leave the frames in out/tmp for the next run
//   node film/render.mjs --shots S2,S4      capture these shots again, take the others from a --keep run
//   node film/render.mjs --sound-only       re-score and re-mux the existing picture
//
// Node 22+, Python with numpy and scipy, Chrome, FFmpeg. Software WebGL only.
import { spawn, execFileSync, spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { serve } from '../../lib/cdp.mjs';
import { compile } from './timing.mjs';

const HERE = dirname(fileURLToPath(import.meta.url)), FIX = join(HERE, '..'), ROOT = join(HERE, '../../..');
process.chdir(FIX);
const arg = (k, d) => { const i = process.argv.indexOf(`--${k}`); return i > 0 ? process.argv[i + 1] : d; }, has = (k) => process.argv.includes(`--${k}`);
const size = arg('size', '1920x1080'), out = arg('out', 'out/a-good-wind.mp4'), jobs = Number(arg('jobs', 6)), rate = arg('rate', '1500k'), TMP = arg('tmp', 'out/tmp');
const ff = (args) => execFileSync('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-y', ...args], { stdio: ['ignore', 'pipe', 'inherit'] });
mkdirSync(TMP, { recursive: true }); mkdirSync(dirname(out), { recursive: true });

writeFileSync('film/timing.json', `${JSON.stringify(compile(JSON.parse(readFileSync('film/events.json', 'utf8'))), null, 1)}\n`);
execFileSync(process.execPath, ['film/contract.mjs']);
const T = JSON.parse(readFileSync('film/timing.json', 'utf8')), fps = Number(T.fps), dur = T.frames / fps, wav = join(TMP, 'score.wav');
const py = spawnSync(process.env.PYTHON || 'python', ['film/score.py', 'film/timing.json', wav], { encoding: 'utf8' });
if (py.status !== 0) { console.error(py.stderr); process.exit(1); }
const score = JSON.parse(py.stdout);
const t0 = Date.now(), dirs = [], counts = [];
if (!has('sound-only')) {
  const server = await serve(ROOT), port = server.address().port, again = arg('shots'), chunks = [];
  for (const sh of T.shots) for (let first = sh.start; first < sh.end; first += 20) chunks.push({ shot: sh.id, first, n: Math.min(20, sh.end - first), dir: join(TMP, `frames-${size}-${String(first).padStart(3, '0')}`) });
  const run = ({ first, n, dir }) => new Promise((ok, no) => {
    rmSync(dir, { recursive: true, force: true });
    const p = spawn(process.execPath, ['../../kit/framecap/framecap.mjs', `http://127.0.0.1:${port}/fixtures/miniature-world/film.html?from=${first / fps}`, '--duration', String(n / fps), '--fps', String(fps), '--size', size, '--format', 'png', '--out', dir, '--ready', 'window.__ready === true'], { stdio: ['ignore', 'pipe', 'pipe'] });
    let log = ''; p.stdout.on('data', (d) => { log += d; }); p.stderr.on('data', (d) => { log += d; });
    p.on('exit', (code) => (code === 0 ? ok() : no(new Error(`framecap at frame ${first}: ${log.slice(-600)}`))));
  });
  const todo = chunks.filter((c) => !again || again.split(',').includes(c.shot) || !existsSync(c.dir)), queue = [...todo];
  await Promise.all(Array.from({ length: jobs }, async () => { while (queue.length) await run(queue.shift()); }));
  for (const c of todo) counts.push(c.n);
  for (const c of chunks) dirs.push(c.dir);
  server.close();
  // One encode with the color described, so every player reads it the same way.
  const inputs = dirs.flatMap((d) => ['-framerate', String(fps), '-i', join(d, 'f%05d.png')]);
  const graph = ['-filter_complex', `${dirs.map((_, k) => `[${k}:v]`).join('')}concat=n=${dirs.length}:v=1:a=0,scale=${has('upscale') ? T.size.join(':') + ':' : ''}out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int+bicubic,format=yuv420p,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709[v]`, '-map', '[v]'];
  // Two passes to a size: the whole fixture has to stay under 4 MB, and wind in grass costs bits.
  const x264 = ['-c:v', 'libx264', '-preset', 'veryslow', '-tune', 'animation', '-b:v', rate, '-passlogfile', join(TMP, 'x264')], nul = process.platform === 'win32' ? 'NUL' : '/dev/null';
  ff([...inputs, ...graph, ...x264, '-pass', '1', '-an', '-f', 'null', nul]);
  ff([...inputs, ...graph, ...x264, '-pass', '2', '-profile:v', 'high', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-color_range', 'tv', '-movflags', '+faststart', join(TMP, 'picture.mp4')]);
}
ff(['-i', has('sound-only') && !existsSync(join(TMP, 'picture.mp4')) ? out : join(TMP, 'picture.mp4'), '-i', wav, '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-t', String(dur), '-movflags', '+faststart', join(TMP, 'film.mp4')]);
execFileSync(process.execPath, ['-e', `require('fs').copyFileSync(${JSON.stringify(join(TMP, 'film.mp4'))}, ${JSON.stringify(out)})`]);
const meta = { output: out, size, fps, frames: T.frames, framesCaptured: counts.reduce((a, b) => a + b, 0), captureProcesses: has('sound-only') ? 0 : jobs, captureSeconds: has('sound-only') ? null : Math.round((Date.now() - t0) / 1000), bytes: statSync(out).size, score };
if (!has('sound-only')) {
  ff(['-i', out, '-vf', `select='not(mod(n\\,${Math.floor(T.frames / 20)}))',scale=320:-1:flags=lanczos,tile=4x5:padding=4:color=0xF4EFE2`, '-frames:v', '1', '-fps_mode', 'vfr', '-q:v', '5', out.replace(/\.mp4$/, '-sheet.jpg')]);
  for (const d of dirs) { rmSync(`${d}.report.json`, { force: true }); if (!has('keep')) rmSync(d, { recursive: true, force: true }); }
}
writeFileSync(out.replace(/\.mp4$/, '-render.json'), `${JSON.stringify(meta, null, 1)}\n`);
console.log(JSON.stringify(meta));

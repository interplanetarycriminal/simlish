// Renders the film through kit/framecap with the catalogue root served, so the page can read the library,
// then encodes it in two passes under 2 MB and makes the contact sheet.
//   node film/render.mjs            render (about 12 minutes in software WebGL), encode, sheet
//   node film/render.mjs master.mp4 encode and sheet only
import { spawn, spawnSync } from 'node:child_process';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { serve } from '../lib/chrome.mjs';

const KIT = resolve(dirname(fileURLToPath(import.meta.url)), '..'), ROOT = resolve(KIT, '../..');
const out = join(KIT, 'out', 'film-who-looks-back.mp4'), work = mkdtempSync(join(tmpdir(), 'film-'));
const ff = (...a) => { const r = spawnSync('ffmpeg', ['-y', '-v', 'error', ...a], { stdio: 'inherit', cwd: work }); if (r.status) throw new Error('ffmpeg failed'); };
let master = process.argv[2] && resolve(process.argv[2]);
try {
  if (!master) {
    master = join(work, 'master.mp4');
    const server = await serve({ '/': ROOT });
    const p = spawn(process.execPath, [join(ROOT, 'kit/framecap/framecap.mjs'), `${server.url}/kit/shaderkit/film/film.html`, '--duration', '10', '--fps', '24', '--size', '1280x720', '--crf', '15', '--out', master], { stdio: 'inherit', cwd: KIT });
    const code = await new Promise((ok) => p.on('exit', ok));
    await server.close();
    if (code) throw new Error('framecap failed');
  }
  const tags = ['-pix_fmt', 'yuv420p', '-profile:v', 'high', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv'];
  const x264 = ['-c:v', 'libx264', '-preset', 'veryslow', '-b:v', '1480k', '-passlogfile', 'pass', ...tags];
  ff('-i', master, ...x264, '-pass', '1', '-an', '-f', 'null', '-');
  ff('-i', master, ...x264, '-pass', '2', '-an', '-map_metadata', '-1', '-fflags', '+bitexact', '-movflags', '+faststart', '-metadata', 'title=Who looks back', '-metadata', 'comment=Shaders: GLSL Studies by Gokay Aydogan, MIT License', out);
  ff('-i', out, '-vf', "select='not(mod(n,12))',scale=320:-1,tile=4x5:padding=4:margin=4:color=0x0d1211", '-frames:v', '1', '-update', '1', '-map_metadata', '-1', '-fflags', '+bitexact', '-flags:v', '+bitexact', '-q:v', '5', join(KIT, 'out', 'film-contact.jpg'));
} finally { rmSync(work, { recursive: true, force: true }); }

// A lesson's film, rendered by kit/framecap from the same page, and the proof that its frames are the lesson.
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, rmSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { render } from '../../framecap/framecap.mjs';
import { Page, serveLesson } from './page.mjs';
import { decodePng, diffImages } from './util.mjs';
import { REPAINT_NOISE } from './browsercheck.mjs';

const psnr = (a, b) => { let se = 0; for (let i = 0; i < a.length; i++) se += (a[i] - b[i]) ** 2; return se === 0 ? 99 : 10 * Math.log10((255 * 255) / (se / a.length)); };

export async function film(dir, { out, fps = 30, size = '1280x720', seconds, crf = 18, patches = {}, page: given = null, probes: wanted = 8 } = {}) {
  const server = await serveLesson(dir, patches);
  const checks = [];
  const test = (name, pass, detail) => checks.push({ name, pass: !!pass, detail });
  const [width, height] = size.split('x').map(Number);
  const page = given || await Page.start({ width, height });
  const frames = `${out}.frames`;
  let report = null;
  try {
    await page.size(width, height);
    await page.open(`${server.url}?film`);
    const { duration, beats, stages } = await page.run('({ duration: window.__scene.duration, beats: window.__scene.beats.map((b) => b.t), stages: window.__scene.stages })');
    const length = seconds || duration;
    mkdirSync(dirname(out), { recursive: true });
    report = await render({ input: `${server.url}?film`, duration: length, fps, size, audio: null, alpha: false, format: 'mp4', out, ready: 'window.__ready === true', chrome: undefined, crf, keepFrames: true });
    test('stream', report.pass && report.mode === 'scene', `${report.probe.codec} ${report.width}x${report.height}, ${report.frames} frames at ${fps} fps, ${report.mode} clock`);

    // Probe frames: every beat, every reveal and some in between. A fresh page seeks to each and must show the same.
    const total = report.frames;
    const pick = [...new Set([...beats, ...stages.filter((s) => s.gate).map((s) => s.gate + 0.8), ...Array.from({ length: wanted }, (_, k) => ((k + 0.5) * length) / wanted)].map((t) => Math.round(t * fps)))].filter((i) => i < total).reverse();
    let worst = 0, identical = 0, digests = 0;
    const bad = [];
    for (const i of pick) {
      const t = i / fps;
      await page.size(width, height);
      await page.open(`${server.url}?film#t=${t}`);
      await page.run(`window.__scene.seek(${t}), true`);
      const live = await page.shot(), frame = readFileSync(join(frames, `f${String(i).padStart(5, '0')}.png`));
      const filmDigest = await page.run('window.__scene.digest()');
      const n = live.equals(frame) ? 0 : diffImages(decodePng(live), decodePng(frame), 3).count;
      worst = Math.max(worst, n);
      if (live.equals(frame)) identical++;
      if (n > REPAINT_NOISE) bad.push(`frame ${i} (${n} pixels)`);
      // The interactive page, opened by link at the same time, is in the same state as the film frame.
      await page.size(1280, 860);
      await page.open(`${server.url}#t=${t}`);
      if ((await page.run('window.__scene.digest()')) === filmDigest) digests++;
    }
    test('film frames match live seeks', !bad.length, bad.length ? `differs at ${bad.slice(0, 4).join(', ')}` : `${pick.length} frames, ${identical} byte-identical, the rest within ${worst} antialiasing pixels`);
    test('the lesson opened at a frame\'s time is in the frame\'s state', digests === pick.length, `${digests} of ${pick.length} digests equal`);

    // And the encoded file shows those frames at those times.
    let low = 99, margin = 99, told = 0;
    const frameData = (i) => decodePng(readFileSync(join(frames, `f${String(i).padStart(5, '0')}.png`))).data;
    for (const i of pick.slice(0, 6)) {
      const raw = execFileSync('ffmpeg', ['-v', 'error', '-i', out, '-vf', `select=eq(n\\,${i})`, '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], { maxBuffer: 1 << 28 });
      const here = frameData(i), away = frameData(i > fps ? i - Math.max(1, Math.round(fps / 2)) : Math.min(total - 1, i + fps));
      const right = psnr(raw, here);
      low = Math.min(low, right);
      // While the story holds for a question the two frames are the same picture and prove nothing.
      if (psnr(here, away) < 45) { margin = Math.min(margin, right - psnr(raw, away)); told++; }
    }
    test('encoded frames are the captured frames', low > 30 && margin > 1 && told > 0, `lowest PSNR ${low.toFixed(1)} dB over ${Math.min(6, pick.length)} frames, at least ${margin.toFixed(1)} dB above a frame half a second away (${told} moving frames)`);
  } finally {
    if (!given) await page.close();
    await server.close();
    if (existsSync(frames)) rmSync(frames, { recursive: true, force: true });
    rmSync(`${out}.report.json`, { force: true });
  }
  return { pass: checks.every((c) => c.pass), checks, frames: report?.frames, seconds: report?.captureSeconds };
}

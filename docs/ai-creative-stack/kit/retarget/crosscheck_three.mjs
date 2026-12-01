// Load a viewer page in headless Chrome (software WebGL), seek takes and read bone and skinned vertex positions as
// Three.js computes them. Optionally saves screenshots.
//   node crosscheck_three.mjs JOB.json
// JOB: { page, takes: [{ index, times, names, verts }], shots: [{ index, time, cam, file, width?, height?, hideSource? }], out }
import { readFileSync, writeFileSync } from 'node:fs';
import { basename, dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
const HERE = dirname(fileURLToPath(import.meta.url));
const { launch, open, evaluate, screenshot, serve } = await import(pathToFileURL(join(HERE, '..', '..', 'fixtures', 'lib', 'cdp.mjs')).href);

const job = JSON.parse(readFileSync(process.argv[2], 'utf8'));
const server = await serve(dirname(job.page));
const cdp = await launch(undefined, { width: 1280, height: 760, args: ['--disable-threaded-animation'] });
const result = { browser: cdp.version, takes: [] };
try {
  const errors = [];
  await cdp.send('Runtime.enable');
  await open(cdp, `http://127.0.0.1:${server.address().port}/${basename(job.page)}?still`);
  result.list = await evaluate(cdp, 'window.__retarget.takes');
  for (const k of job.takes) {
    const rows = [];
    for (const t of k.times) {
      await evaluate(cdp, `window.__retarget.show(${k.index}, ${t})`);
      rows.push({ t, joints: await evaluate(cdp, `window.__retarget.world(${JSON.stringify(k.names)})`), verts: await evaluate(cdp, `window.__retarget.skinned(${JSON.stringify(k.verts)})`) });
    }
    result.takes.push({ index: k.index, rows });
  }
  for (const s of job.shots || []) {
    await cdp.send('Emulation.setDeviceMetricsOverride', { width: s.width || 1280, height: s.height || 760, deviceScaleFactor: 1, mobile: false });
    if (s.hideSource !== undefined) await evaluate(cdp, `{ const b = document.getElementById('src'); if ((b.getAttribute('aria-pressed') === 'true') === ${s.hideSource}) b.click(); }`);
    await evaluate(cdp, `window.__retarget.show(${s.index}, ${s.time}, '${s.cam}')`);
    writeFileSync(s.file, await screenshot(cdp));
  }
  result.overflow = await evaluate(cdp, 'document.documentElement.scrollWidth > innerWidth');
} finally {
  await cdp.close();
  server.close();
}
writeFileSync(job.out, JSON.stringify(result));

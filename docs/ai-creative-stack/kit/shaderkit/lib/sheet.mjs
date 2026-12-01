// One labelled contact sheet: a few studies from every collection that can be drawn today.
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { Browser, Timeout, serve } from './chrome.mjs';
import { KIT } from './catalog.mjs';
import { assemble, hostSpec } from './assemble.mjs';
import { png } from './png.mjs';

export async function sheet(lib, index, args) {
  const [w, h] = (args.size || '240x180').split('x').map(Number);
  const per = Number(args.per || 2), ms = Number(args.timeout || 20000);
  const drawable = index.filter((s) => assemble(s, { lib, index }).hosted && (!args._[0] || s.collection === args._[0]));
  const collections = [...new Set(drawable.map((s) => s.collection))];
  const chosen = args._[0] ? drawable : collections.flatMap((c) => {
    const l = drawable.filter((s) => s.collection === c);
    return Array.from({ length: Math.min(per, l.length) }, (_, i) => l[Math.floor((i + 0.5) * l.length / Math.min(per, l.length))]);
  });
  const server = await serve({ '/kit/': KIT });
  const shots = new Array(chosen.length);
  let next = 0;
  await Promise.all(Array.from({ length: 4 }, async () => {
    let b = null;
    while (next < chosen.length) {
      const i = next++, s = chosen[i];
      try {
        if (!b) { b = await Browser.launch(); await b.open(`${server.url}/kit/host/host.html`); }
        const l = await b.call('(s) => sk.load(s)', hostSpec(assemble(s, { lib, index })), ms);
        if (!l.ok) throw new Error('does not compile');
        const r = await b.call('(s) => sk.bytes(s)', { w, h }, ms);
        shots[i] = `data:image/png;base64,${png(Buffer.from(r.data, 'base64'), w, h).toString('base64')}`;
      } catch (e) { shots[i] = null; if (e instanceof Timeout || b?.dead) { b?.kill(); b = null; } }
    }
    b?.kill();
  }));
  const cols = Number(args.cols || 7), cellH = h + 34, rows = Math.ceil(chosen.length / cols);
  const width = cols * (w + 10) + 30, height = rows * cellH + 92;
  const html = `<!doctype html><meta charset="utf-8"><style>
    body{margin:0;background:#15181a;color:#e9ebe6;font:13px/1.25 system-ui,"Segoe UI",sans-serif;width:${width}px}
    h1{font-size:21px;font-weight:650;margin:18px 20px 2px} p{margin:0 20px 12px;color:#aab2ad}
    main{display:grid;grid-template-columns:repeat(${cols},${w}px);gap:10px 10px;padding:0 20px}
    figure{margin:0} img,i{display:block;width:${w}px;height:${h}px;background:#222} i{display:grid;place-items:center;font-style:normal;color:#aab2ad}
    figcaption{padding:4px 0 0;height:16px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis} b{font-weight:600;color:#d9b26a}</style>
    <h1>GLSL Studies by G&ouml;kay Aydo&#287;an (MIT), drawn by kit/shaderkit</h1>
    <p>${chosen.length} of ${index.length} studies, software WebGL, default controls. Commit ${lib.pin.commit.slice(0, 7)}.</p>
    <main>${chosen.map((s, i) => `<figure>${shots[i] ? `<img src="${shots[i]}">` : '<i>not drawn in time</i>'}<figcaption><b>${s.collection}</b> ${s.title}</figcaption></figure>`).join('')}</main>`;
  server.memory['/sheet.html'] = html;
  const b = await Browser.launch({ width, height });
  try {
    await b.open(`${server.url}/sheet.html`, 'document.readyState === "complete" && [...document.images].every((i) => i.complete)');
    mkdirSync(join(KIT, 'out'), { recursive: true });
    const jpg = await b.screenshot({ format: 'jpeg', quality: 78 });
    writeFileSync(join(KIT, 'out', `sheet${args._[0] ? `-${args._[0]}` : ''}.jpg`), jpg);
    console.log(`${shots.filter(Boolean).length} of ${chosen.length} drawn, ${Math.round(jpg.length / 1024)} kB`);
  } finally { b.kill(); await server.close(); }
  return shots.every(Boolean) ? 0 : 2;
}

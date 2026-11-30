// popup bundle: one self-contained HTML file (Three.js from jsDelivr, pinned) with the spec, solver, art and view inside.
import { readFileSync } from 'node:fs';
import { basename, join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
export const THREE_URL = 'https://cdn.jsdelivr.net/npm/three@0.187.0/build/three.module.js';

/** Wrap an ES module (static imports of other listed modules, plain export statements) as an expression returning its exports. */
function wrap(source, deps) {
  const names = [];
  let s = source.replace(/^import\s*\{([^}]*)\}\s*from\s*['"]\.{1,2}\/([^'"]+)['"];?\s*$/gm, (_, list, file) => {
    const key = deps[basename(file)];
    if (!key) throw new Error(`bundle: ${file} is not listed`);
    return `const {${list.replace(/\s+as\s+/g, ': ')}} = ${key};`;
  });
  s = s.replace(/^export\s+(async\s+function|function|class|const|let)\s+([A-Za-z0-9_$]+)/gm, (_, kind, name) => { names.push(name); return `${kind} ${name}`; });
  if (/^(import|export)\s/m.test(s)) throw new Error('bundle: unsupported import or export form');
  return `(() => {\n${s}\nreturn { ${names.join(', ')} };\n})()`;
}

const PAGE = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" href="data:,">
<title>%TITLE%</title>
<script>window.__ready = false;</script>
<script type="importmap">{ "imports": { "three": "%THREE%" } }</script>
<style>
  :root { color-scheme: dark; }
  * { box-sizing: border-box; }
  html, body { margin: 0; height: 100%; background: #0d1220; color: #f3e9d6; font: 15px/1.4 Georgia, "Iowan Old Style", serif; overflow: hidden; }
  canvas { position: fixed; inset: 0; width: 100vw; height: 100vh; display: block; touch-action: none; cursor: grab; }
  .bar { position: fixed; left: 50%; bottom: 18px; transform: translateX(-50%); display: flex; gap: 14px; align-items: center; padding: 8px 14px; border-radius: 10px; background: rgba(13, 18, 32, .78); width: min(620px, calc(100vw - 32px)); }
  .bar button { font: inherit; color: inherit; background: transparent; border: 1px solid rgba(243, 233, 214, .45); border-radius: 7px; padding: 6px 14px; min-width: 76px; min-height: 36px; cursor: pointer; }
  .bar button:focus-visible, .bar input:focus-visible { outline: 2px solid #f7b06a; outline-offset: 2px; }
  .bar input { flex: 1; min-width: 0; accent-color: #ee8560; }
  .bar output { min-width: 6.5em; text-align: right; font-variant-numeric: tabular-nums; }
  body.render .bar { display: none; }
  #fail { position: fixed; inset: 0; display: none; place-items: center; padding: 24px; text-align: center; }
</style>
</head>
<body>
<canvas id="c" role="img" aria-label="%TITLE%: a pop-up book opens into a paper scene."></canvas>
<div class="bar"><button id="play" type="button">Play</button><input id="fold" type="range" min="0" max="1" step="0.001" value="1" aria-label="Story time"><output id="deg"></output></div>
<div id="fail" role="alert"></div>
<script type="module">
import * as THREE from 'three';
%MODULES%
const SPEC = %SPEC%;
%RUN%
</script>
</body>
</html>
`;

const RUN = `const q = new URLSearchParams(location.search), film = __stage.filmOf(SPEC);
// Render mode: the window is exactly the film size (a frame capture), or ?render=1. No controls, full quality.
const exact = innerWidth === film.size[0] && innerHeight === film.size[1];
const RENDER = q.has('render') || (exact && !q.has('live'));
const canvas = document.getElementById('c');
try {
  if (RENDER) document.body.classList.add('render');
  const size = () => { const r = RENDER ? 1 : Math.min(devicePixelRatio || 1, 1.5); return [Math.max(2, Math.round(innerWidth * r)), Math.max(2, Math.round(innerHeight * r))]; };
  const s = await __view.createPopupScene(THREE, canvas, SPEC, __art, { width: size()[0], height: size()[1], passes: Number(q.get('passes')) || (RENDER ? film.passes || 44 : 32) });
  const D = s.duration, fold = document.getElementById('fold'), deg = document.getElementById('deg'), play = document.getElementById('play');
  let t = film.still;
  const beats = film.beats || [{ t: 0, id: 'closed', caption: 'The book is closed.' }, { t: film.still, id: 'open', caption: 'The scene stands open.' }];
  const seek = (v) => { t = Math.max(0, Math.min(D, Number(v) || 0)); s.setTime(t); return t; };
  window.duration = D; window.fps = film.fps; window.frames = Math.round(D * film.fps); window.seek = seek;
  window.__scene = { seek, setTime: seek, setBeat: (n) => seek(beats[n].t), beats, duration: D, fps: film.fps, digest: s.digest };
  window.__popup = s;
  if (RENDER) seek(0);
  else {
    const still = matchMedia('(prefers-reduced-motion: reduce)').matches || q.has('still');
    let playing = false, t0 = 0, w0 = 0, pass = 0, dirty = true; const N = 32;
    const label = () => { fold.value = t / D; deg.textContent = Math.round(s.degAt(t)) + ' degrees'; play.textContent = playing ? 'Pause' : 'Play'; };
    const tick = (now) => {
      if (playing) { t = t0 + (now - w0) / 1000; if (t >= D) { t = D; playing = false; dirty = true; } label(); }
      if (playing) s.setTime(t, 10);
      else if (dirty) { s.pose(t); s.begin(); pass = 0; dirty = false; }
      if (!playing && pass < N) { for (let k = 0; k < 4 && pass < N; k++) { s.drawPass((pass * 13) % N, N); pass++; } s.present(pass, N); }
      requestAnimationFrame(tick);
    };
    play.onclick = () => { playing = !playing; if (playing) { if (t >= D - 0.02) t = 0; t0 = t; w0 = performance.now(); } else dirty = true; label(); };
    fold.oninput = () => { playing = false; t = fold.value * D; dirty = true; label(); };
    addEventListener('resize', () => { s.setSize(...size()); dirty = true; });
    let drag = null;
    canvas.onpointerdown = (e) => { drag = [e.clientX, e.clientY, s.orbit.yaw, s.orbit.pitch]; canvas.setPointerCapture(e.pointerId); };
    canvas.onpointermove = (e) => { if (!drag) return; s.orbit.yaw = Math.max(-1.1, Math.min(1.1, drag[2] - (e.clientX - drag[0]) * 0.005)); s.orbit.pitch = Math.max(-0.35, Math.min(0.7, drag[3] + (e.clientY - drag[1]) * 0.004)); dirty = true; };
    canvas.onpointerup = canvas.onpointercancel = () => { drag = null; };
    s.setSize(...size()); label(); requestAnimationFrame(tick);
    if (!still) { t = 0; play.click(); }
  }
  window.__ready = true;
} catch (e) {
  const f = document.getElementById('fail'); f.style.display = 'grid'; f.textContent = 'This scene needs WebGL 2 and network access for Three.js. ' + e.message;
  window.__error = String(e.stack || e);
}`;

export function buildHtml(spec, artFile) {
  const read = (f) => readFileSync(join(HERE, f), 'utf8').replace(/\r\n/g, '\n');
  const deps = { 'core.mjs': '__core', 'stage.mjs': '__stage', 'mesh.mjs': '__mesh', 'view.mjs': '__view' };
  const mods = Object.entries(deps).map(([f, k]) => `const ${k} = ${wrap(read(f), deps)};`);
  mods.push(artFile ? `const __art = ${wrap(readFileSync(artFile, 'utf8').replace(/\r\n/g, '\n'), deps)};` : 'const __art = {};');
  const title = String(spec.title || spec.name || 'Pop-up').replace(/[<>&"]/g, '');
  const fill = { TITLE: title, THREE: THREE_URL, MODULES: mods.join('\n'), SPEC: JSON.stringify(spec).replace(/</g, '\\u003c'), RUN };
  return PAGE.replace(/%(TITLE|THREE|MODULES|SPEC|RUN)%/g, (_, k) => fill[k]);
}

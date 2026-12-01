#!/usr/bin/env node
// World-tools fixture: what do the upstream world-building tools really do in a browser?
//
//   node run.mjs [--only ez-tree,model-viewer,kaykit,splat] [--evidence <folder with the GitHub trees>] [--offline]
//
// EZ-Tree, model-viewer, the KayKit packs and the PlayCanvas engine load from pinned CDN URLs into headless
// Chrome (software WebGL, through ../lib/cdp.mjs). Nothing upstream is installed or saved.
//
// Every check has a kind:
//   gate      the tool must do this, or our own measurement must agree with a second implementation
//   control   a defect we planted on purpose; PASS means the measurement caught it
//   property  an upstream fact worth knowing. FAIL here is a recorded finding about the tool, not a broken fixture
// Exit 0: every gate and control passed. Exit 1: one failed. Exit 2: a tool was NOT RUN (CDN or offline). Never a pass.
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { evaluate, launch, open, serve } from '../lib/cdp.mjs';
import { PINS, glbBounds, readAccessor, readGLB } from './pages/shared.js';

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = join(HERE, '..', '..');
const OUT = join(HERE, 'out');
mkdirSync(OUT, { recursive: true });
const arg = (name) => { const i = process.argv.indexOf(name); return i > 0 ? process.argv[i + 1] : null; };
const ONLY = arg('--only') ? arg('--only').split(',') : null;
const EVIDENCE = arg('--evidence');
const OFFLINE = process.argv.includes('--offline');
const BLOCK = ['--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1'];

const server = await serve(ROOT);
const base = `http://127.0.0.1:${server.address().port}/fixtures/world-tools/pages`;
let chrome = null;

class NotRun extends Error { constructor(why) { super(why); this.notRun = true; } }
const isCdn = (e) => Boolean(e && e.notRun) || /CDN unreachable|dynamically imported module|Failed to fetch|net::ERR_/i.test(String((e && e.message) || e));
/** Fresh browser per call, so "repeatable" means a new process. prep runs before navigation. */
async function withPage(page, fn, { size = { width: 960, height: 600 }, prep = null, args = [] } = {}) {
  const cdp = await launch(undefined, { ...size, args: ['--disable-threaded-animation', ...(OFFLINE ? BLOCK : []), ...args] });
  chrome = cdp.version;
  try {
    if (prep) await prep(cdp);
    try { await open(cdp, `${base}/${page}`); } catch (e) { throw new NotRun(`${page} did not become ready (slow CDN or a hang): ${clean(e.message)}`); }
    const fail = await evaluate(cdp, 'window.__fail || null');
    if (fail) { if (fail.kind === 'cdn') throw new NotRun(fail.message.split('\n')[0]); throw new Error(`${page}: ${fail.message}`); }
    return await fn((expr) => evaluate(cdp, expr), cdp);
  } finally { await cdp.close(); }
}
const J = JSON.stringify;
const r = (v, d = 3) => (Array.isArray(v) ? v.map((x) => r(x, d)) : Number.isFinite(v) ? Math.round(v * 10 ** d) / 10 ** d : null);
const same = (a, b) => J(a) === J(b);
const maxAbs = (a, b) => Math.max(...a.map((v, i) => Math.abs(v - b[i])));
const savePng = (name, url) => writeFileSync(join(OUT, name), Buffer.from(url.split(',')[1], 'base64'));
/** Evidence must not record this machine's folders or ports. */
const clean = (text) => String(text).replace(/file:\/\/\/[^\s)]*\//g, '').replace(/(?<![A-Za-z])[A-Za-z]:[\\/][^\s'"`]*[\\/]/g, '').replace(/127\.0\.0\.1:\d+/g, 'localhost');
const sleep = (ms) => new Promise((ok) => setTimeout(ok, ms));

// One ledger per tool.
function ledger(tool) {
  const checks = [], findings = [];
  const put = (kind) => (name, pass, detail) => { checks.push({ tool, name, kind, status: pass === null ? 'UNKNOWN' : pass ? 'PASS' : 'FAIL', pass, detail }); return pass; };
  return { checks, findings, gate: put('gate'), control: put('control'), property: put('property'), finding: (text) => findings.push(`${tool}: ${text}`) };
}

// =================================================================================================
// EZ-Tree
// =================================================================================================
/** Branch and leaf triangles from the parameters alone: a second implementation of the growth rule, not of the code. */
function expectedTree(o) {
  const deciduous = o.type === 'deciduous';
  let branch = 0, leaves = 0, branchVerts = 0;
  const walk = (level, S, N, count) => {
    branch += count * 2 * S * N;
    branchVerts += count * (S + 1) * (N + 1);
    if (level === o.branch.levels) { leaves += count * (o.leaves.count + (deciduous ? 1 : 0)); return; }
    if (deciduous) walk(level + 1, S, N, count); // a deciduous branch continues from its own tip
    walk(level + 1, o.branch.sections[level + 1], o.branch.segments[level + 1], count * o.branch.children[level]);
  };
  walk(0, o.branch.sections[0], o.branch.segments[0], 1);
  const quads = o.leaves.billboard === 'double' ? 2 : 1;
  return { branch, leaf: leaves * quads * 2, branchVerts, leafVerts: leaves * quads * 4 };
}

async function ezTree(L) {
  const ev = { pins: { npm: PINS.eztree_npm, sha: PINS.eztree_sha, three: PINS.three.version }, builds: {} };
  const SEEDS = [1, 2, 3, 35729, 99999, 123456];
  for (const build of ['npm', 'sha']) {
    const label = build === 'npm' ? 'npm 1.1.0' : 'commit dcf309b';
    const page = `eztree.html?build=${build}`;
    const one = await withPage(page, async (q) => {
      const o = { info: await q('__ez.info()') };
      o.hashes = await q(`__ez.hashes('Oak Small', ${J([...SEEDS, ...SEEDS])})`);
      o.more = {};
      for (const p of ['Pine Small', 'Bush 1', 'Aspen Small']) o.more[p] = await q(`__ez.hashes('${p}', [7, 7])`);
      o.regenerate = await q("__ez.regenerate('Oak Small', 7)");
      o.interleaved = await q("__ez.interleaved('Oak Small', 7)");
      o.leak = { trellisThenOak: await q("__ez.presetLeak('Trellis', 'Oak Small')"), pineThenOak: await q("__ez.presetLeak('Pine Small', 'Oak Small')") };
      o.perturbed = await q("__ez.hashes('Oak Small', [35729, 35730])");
      o.ulp = await q("__ez.ulpControl('Oak Small', 7)");
      o.presets = [];
      for (const p of o.info.presets) { const m = await q(`__ez.preset('${p}')`); m.options = await q(`__ez.options('${p}')`); o.presets.push(m); }
      o.dense = await q('__ez.dense()');
      o.textures = await q("__ez.textures('Oak Medium')");
      o.sharedTexture = await q('__ez.sharedTexture()');
      o.lfs = build === 'sha' ? { leaf: await q("__ez.lfsProbe('src/app/public/textures/leaves/oak.png')"), bark: await q("__ez.lfsProbe('src/app/public/textures/bark/Bark001_1K-JPG/Bark001_1K-JPG_Color.jpg')") } : null;
      o.lod = build === 'sha' ? Object.fromEntries(await Promise.all(['Oak Medium', 'Ash Large', 'Pine Medium', 'Aspen Small', 'Bush 1'].map(async (p) => [p, await q(`__ez.lod('${p}')`)]))) : null;
      o.exports = { fresh: await q("__ez.exportRoundTrip('Oak Small', false)"), afterRender: await q("__ez.exportRoundTrip('Oak Small', true)") };
      o.idle = await q("__ez.windIdle('Oak Small')");
      o.first = await q("__ez.windFirstFrame('Oak Small')");
      o.wind = await q("__ez.wind('Oak Small', [0, 1, 3, 1, 0, 7.25, 1], 'seek')");
      o.clock = await q("__ez.wind('Oak Small', [0, 1, 3, 1, 0, 7.25, 1], 'wallclock')");
      o.phase = await q("__ez.windPhase('Oak Small')");
      o.clone = await q("__ez.cloneReport('Oak Small')");
      const a = await q("__ez.instancedLeaves('Oak Small', false)"), b = await q("__ez.instancedLeaves('Oak Small', true)");
      o.instanced = { library: { clones: a.clones, instanced: a.instanced, pixelDiff: a.pixelDiff }, patched: { clones: b.clones, instanced: b.instanced, pixelDiff: b.pixelDiff } };
      o.forest = {};
      for (const m of ['instances', 'clones', 'unique']) o.forest[m] = await q(`__ez.forest('Oak Small', 200, '${m}')`);
      const shots = [];
      for (const p of ['Oak Medium', 'Aspen Medium', 'Pine Medium', 'Bush 1']) shots.push(await q(`__ez.portrait('${p}', 2)`));
      savePng(`ez-tree-${build}.png`, await q(`__ez.sheet(${J(shots)}, { cols: 4, w: 320, h: 400, captions: ${J(['Oak Medium', 'Aspen Medium', 'Pine Medium', 'Bush 1'].map((n) => `${n}, ${label}`))} })`));
      if (build === 'npm') savePng('ez-tree-instancing.png', await q(`__ez.sheet(${J([a.png, b.png])}, { cols: 2, w: 560, h: 260, captions: ['3 instanced canopies, library leaf material', 'the same, one shader line added'] })`));
      return o;
    });
    const two = await withPage(page, async (q) => ({ hashes: await q(`__ez.hashes('Oak Small', ${J(SEEDS)})`), wind: await q("__ez.wind('Oak Small', [1, 7.25], 'seek')") }));

    const h = one.hashes.slice(0, SEEDS.length);
    if (build === 'npm') L.gate(`${label}: CDN file matches the pinned SHA-256`, one.info.file.hashMatchesPin === true, { bytes: one.info.file.bytes, sha256: one.info.file.sha256 });
    L.gate(`${label}: same seed gives identical geometry bytes`, same(h, one.hashes.slice(SEEDS.length)) && Object.values(one.more).every(([a, b]) => a === b) && one.regenerate[0] === one.regenerate[1] && one.interleaved[0] === one.interleaved[1], { seeds: SEEDS, presets: ['Oak Small', ...Object.keys(one.more)], regenerateInPlace: true, interleavedWithAnotherTree: true, hashes: h.map((x) => x.slice(0, 16)) });
    L.gate(`${label}: identical in a fresh browser`, same(h, two.hashes), { seeds: SEEDS.length });
    L.gate(`${label}: different seeds give different geometry`, new Set(h).size === SEEDS.length, { distinct: new Set(h).size });
    L.gate(`${label}: loading another preset first changes nothing`, Object.values(one.leak).every(([a, b]) => a === b), Object.fromEntries(Object.entries(one.leak).map(([k, v]) => [k, v.map((x) => x.slice(0, 16))])));
    L.control(`${label}: perturbed seed (35729 vs 35730) is detected`, one.perturbed[0] !== one.perturbed[1], one.perturbed.map((x) => x.slice(0, 16)));
    L.control(`${label}: one vertex moved by one unit in the last place is detected`, one.ulp[0] !== one.ulp[1], one.ulp.map((x) => x.slice(0, 16)));

    const table = one.presets.map((p) => {
      const x = expectedTree(p.options);
      return { name: p.name, seed: p.seed, triangles: p.triangles, branchTriangles: p.branches.triangles, leafTriangles: p.leaves.triangles, vertices: p.vertices, expected: x, matches: x.branch === p.branches.triangles && x.leaf === p.leaves.triangles && x.branchVerts === p.branches.vertices && x.leafVerts === p.leaves.vertices, height: r(p.bounds.max[1]), spread: r(Math.max(p.bounds.size[0], p.bounds.size[2])), belowGround: r(p.bounds.min[1]), trunkRadius: r(p.trunkRadius), materials: p.materials, degenerate: p.branches.degenerateTriangles + p.leaves.degenerateTriangles, badNormals: p.branches.badNormals + p.leaves.badNormals, against: p.branches.normalsAgainstWinding, nan: p.branches.nanValues + p.leaves.nanValues, outOfRange: p.branches.indicesOutOfRange + p.leaves.indicesOutOfRange, openEdges: p.branches.boundaryEdges, fits16bit: p.branches.vertices <= 65536 && p.leaves.vertices <= 65536 };
    });
    L.gate(`${label}: triangle and vertex counts equal a count from the parameters`, table.every((t) => t.matches), { presets: table.length, smallest: Math.min(...table.map((t) => t.triangles)), largest: Math.max(...table.map((t) => t.triangles)), mismatches: table.filter((t) => !t.matches).map((t) => t.name) });
    L.gate(`${label}: no NaN, no index outside the vertex buffer in any preset`, table.every((t) => !t.nan && !t.outOfRange), { presets: table.length });
    L.property(`${label}: normals are unit length and agree with the winding in every preset`, table.every((t) => !t.badNormals && !t.against), { badNormals: table.reduce((n, t) => n + t.badNormals, 0), trianglesAgainstWinding: table.reduce((n, t) => n + t.against, 0), worst: [...table].sort((a, b) => b.against + b.badNormals - a.against - a.badNormals)[0].name });
    L.property(`${label}: no degenerate triangles in any preset`, table.every((t) => !t.degenerate), { degenerate: Object.fromEntries(table.filter((t) => t.degenerate).map((t) => [t.name, t.degenerate])) });
    L.property(`${label}: branch mesh is closed`, table.every((t) => t.openEdges === 0), { openEdges: Object.fromEntries(table.map((t) => [t.name, t.openEdges])) });
    L.property(`${label}: every preset fits its 16-bit index buffer`, table.every((t) => t.fits16bit), { largestVertexCount: Math.max(...one.presets.map((p) => Math.max(p.branches.vertices, p.leaves.vertices))) });
    L.property(`${label}: a denser legal setting stays valid`, one.dense.leafMaxIndex >= one.dense.leafVertices - 1, one.dense);
    if (one.dense.leafMaxIndex < one.dense.leafVertices - 1) L.finding(`${label} always writes 16-bit indices. A dense oak (12 and 8 children, 120 leaves per twig) has ${one.dense.leafVertices} leaf vertices but its indices stop at ${one.dense.leafMaxIndex}, so most of the canopy is drawn from the wrong vertices, with no warning. All 16 presets fit.`);

    const heights = Object.fromEntries(table.map((t) => [t.name, t.height]));
    L.property(`${label}: preset heights are plausible if one unit is one meter (trees up to 45 m, bushes up to 5 m)`, table.every((t) => t.height <= (/Bush/.test(t.name) ? 5 : 45)), { heights, trunkRadius: Object.fromEntries(table.map((t) => [t.name, t.trunkRadius])), factorForA20mOakMedium: r(20 / heights['Oak Medium']) });
    L.property(`${label}: trees stand on the ground plane`, table.every((t) => Math.abs(t.belowGround) < 0.01), { lowestPoint: Object.fromEntries(table.filter((t) => Math.abs(t.belowGround) >= 0.01).map((t) => [t.name, t.belowGround])) });

    const tex = one.textures.list;
    if (build === 'npm') L.property(`${label}: bark and leaf textures load from the package itself`, tex.length === 5 && tex.every((t) => t.width === 1024 && t.height === 1024 && /^data:/.test(t.source)) && one.textures.remoteImages.length === 0, { textures: tex, extraImageRequests: one.textures.remoteImages.length });
    else {
      L.property(`${label}: bark and leaf textures load from the package itself`, tex.length > 0, { textures: tex.length, lfsThroughTheCdn: one.lfs });
      L.finding(`${label} bundles no textures (its CHANGELOG says so), and the CDN serves the repository's texture paths as Git LFS pointer text with an image content type ("${one.lfs.leaf.startsWith}"), so a page that loads them from the commit gets a broken image. Bring your own maps.`);
    }
    if (build === 'npm') {
      L.property(`${label}: two trees do not share mutable texture state`, !one.sharedTexture.sameObject, one.sharedTexture);
      if (one.sharedTexture.sameObject) L.finding(`${label} shares one texture object per bark type and writes the repeat onto it: making a second oak with another textureScale changed the first oak's repeat from ${J(one.sharedTexture.before)} to ${J(one.sharedTexture.after)}.`);
    }

    const e0 = one.exports.fresh, e1 = one.exports.afterRender;
    const round = (x) => !x.error && x.geometryIdentical && x.rawTris === x.ownTris && x.rawTris === x.loaderTris && maxAbs(x.raw, x.own) < 1e-6 && maxAbs(x.raw, x.loader) < 1e-6 && x.uv === 2 && x.normalsOk === 2;
    L.gate(`${label}: GLB export round-trips through GLTFLoader and through our own reader`, round(e0) && round(e1), { triangles: e0.rawTris, bounds: r(e0.raw), maxPositionDifference: e0.maxPosDiff, bytes: e0.bytes, meshes: e0.meshes, images: e0.images, extensionsUsed: e0.extensionsUsed, warnings: e0.warnings });
    L.property(`${label}: a GLB exported after rendering carries no shader source`, !e1.shaderInExtras, { extrasBytesFresh: e0.extrasBytes, extrasBytesAfterRender: e1.extrasBytes });
    if (e1.shaderInExtras) L.finding(`${label}: exporting after the tree has been rendered once puts ${Math.round(e1.extrasBytes / 1024)} KB of GLSL into the GLB's material extras (material.userData.shader). Export before the first render, or delete userData.shader. The commit fixes this.`);
    L.property(`${label}: wind survives export`, e0.animations > 0, { animations: e0.animations, note: 'wind lives in a vertex shader; the GLB has no clip, so an exported tree is still' });
    if (build === 'npm') L.finding(`${label}: the exported oak is ${(e0.bytes / 1e6).toFixed(1)} MB for ${e0.rawTris} triangles, because the five 1024 px maps are re-encoded as PNG and the Phong bark is converted (${e0.warnings.length} exporter warnings). The geometry itself is bit-exact.`);

    const w = one.wind;
    const byT = (t) => w.filter((x) => x.t === t).map((x) => x.hash);
    L.gate(`${label}: wind is seekable (same t gives identical pixels, in any order and in a fresh browser)`, new Set(byT(1)).size === 1 && new Set(byT(0)).size === 1 && new Set([byT(0)[0], byT(1)[0], byT(3)[0], byT(7.25)[0]]).size === 4 && two.wind[0].hash === byT(1)[0] && two.wind[1].hash === byT(7.25)[0] && w.every((x) => x.uTime === x.t), { times: w.map((x) => x.t), hashes: w.map((x) => x.hash.slice(0, 12)) });
    L.gate(`${label}: nothing moves the wind by itself`, one.idle.uTimeAtStart === 0 && one.idle.uTimeAfterIdle === 0 && one.idle.framesRendered > 3, one.idle);
    const c = one.clock;
    L.control(`${label}: a wall-clock seek is detected as not repeatable`, !(c[1].hash === c[3].hash && c[3].hash === c[6].hash) && !(c[0].hash === c[4].hash), { uTime: c.map((x) => r(x.uTime)), hashes: c.map((x) => x.hash.slice(0, 12)) });
    L.property(`${label}: update(t) before the first render takes effect on that render`, one.first.firstFrameIsAtT, one.first);
    if (!one.first.firstFrameIsAtT) L.finding(`${label}: update(t) is silently ignored until the leaf shader has compiled, and again after every generate(). The first frame of an offline render is at t = 0, whatever t was asked for. Render once, call update(t), then render the frame you keep.`);
    L.property(`${label}: two trees at different places sway out of step`, one.phase.some((p) => p.silhouetteDiff > 0), one.phase.map((p) => ({ t: p.t, leafPixels: p.cover, differingPixels: p.silhouetteDiff })));
    if (one.phase.every((p) => p.silhouetteDiff === 0)) L.finding(`${label}: wind noise is sampled in the tree's local space, so copies of one tree sway in perfect step wherever they stand (0 differing silhouette pixels at 3 times). Vary the seed, or add a world offset to the shader.`);

    const li = one.instanced.library, pi = one.instanced.patched;
    L.property(`${label}: InstancedMesh with the library's leaf material draws every instance in place`, li.instanced.every((v) => v > 0) && li.pixelDiff === 0, li);
    L.gate(`${label}: one added shader line makes instanced leaves match ordinary meshes exactly`, pi.pixelDiff === 0 && pi.instanced.every((v) => v > 0), pi);
    if (li.pixelDiff) L.finding(`${label}: the leaf material replaces three's project_vertex chunk and drops instanceMatrix, so every instanced canopy is drawn on top of the first (leaf pixels per slot ${J(li.instanced)} against ${J(li.clones)} for meshes). Adding "#ifdef USE_INSTANCING mvPosition = instanceMatrix * mvPosition; #endif" before the modelViewMatrix line gives 0 differing pixels.`);
    L.property(`${label}: clone() gives a clean copy with working wind`, one.clone.emptyMeshesInClone === 0 && one.clone.cloneLeavesMeshIsChildWithGeometry, one.clone);
    if (one.clone.emptyMeshesInClone) L.finding(`${label}: Tree.clone() re-runs the constructor, so each clone has ${one.clone.cloneChildren} children (${one.clone.emptyMeshesInClone} empty meshes) and its leavesMesh points at an empty one: clone.update(t) does nothing.`);
    const f = one.forest;
    L.gate(`${label}: cost of 200 trees is measured (renderer.info)`, f.instances.calls === 2 && f.clones.calls === 400 && f.instances.triangles === f.clones.triangles, f);
    ev.builds[build] = { label, info: one.info, presets: table.map(({ expected, ...t }) => t), determinism: { seeds: SEEDS, hashes: h }, textures: one.textures, lod: one.lod, exports: one.exports, wind: { idle: one.idle, firstFrame: one.first, seek: w, wallClock: c, phase: one.phase }, instancing: one.instanced, clone: one.clone, forest: f, dense: one.dense };
    if (one.lod) {
      const ratios = Object.fromEntries(Object.entries(one.lod).map(([k, v]) => [k, v.levels.map((x) => r(x.triangles / v.full))]));
      L.property(`${label}: default LODs reach about 40% and 20% of full detail, as the README says (within 5 points)`, Object.values(ratios).every((x) => Math.abs(x[1] - 0.4) <= 0.05 && Math.abs(x[2] - 0.2) <= 0.05), ratios);
      L.finding(`${label}: default LOD triangle ratios are ${J(ratios)}; the README says roughly 40% and 20%.`);
    }
  }
  const a = ev.builds.npm, b = ev.builds.sha;
  L.property('the same preset and seed give the same tree in npm 1.1.0 and at commit dcf309b', a.determinism.hashes[0] === b.determinism.hashes[0], { npmOakSmallHeight: a.presets.find((p) => p.name === 'Oak Small').height, commitOakSmallHeight: b.presets.find((p) => p.name === 'Oak Small').height });
  L.finding(`the registry's pin dcf309b is 10 commits after the v1.1.0 tag and is not on npm (npm latest is 1.1.0, gitHead 89083a0). The same preset and seed give different trees (Oak Small is ${a.presets.find((p) => p.name === 'Oak Small').height} units tall in 1.1.0 and ${b.presets.find((p) => p.name === 'Oak Small').height} at dcf309b), so a manifest must store preset JSON, seed and build together.`);
  L.finding(`200 Oak Small trees cost ${a.forest.instances.calls} draw calls as instances and ${a.forest.clones.calls} as clones, for the same ${a.forest.clones.triangles} triangles; clones also add ${a.forest.clones.geometriesAdded} geometries because of the empty meshes. The 2-call version needs the shader line above, or its leaves land on one spot.`);
  L.finding(`one unit is not one meter: Oak Medium is ${a.presets.find((p) => p.name === 'Oak Medium').height} units tall. Scale by about ${r(20 / a.presets.find((p) => p.name === 'Oak Medium').height, 2)} for a 20 m oak.`);
  return ev;
}

// =================================================================================================
// model-viewer
// =================================================================================================
const MODELS = {
  limb: { src: 'fixtures/blender-glb/out/toy_limb.glb', alt: 'A toy limb with one bending joint', clip: 'bend', times: [0, 0.5, 1] },
  skerry: { src: 'fixtures/character-studio/out/skerry.glb', alt: 'Skerry, a lighthouse keeper in armor', clip: 'hover', times: [0, 0.5, 1], camera: { 'camera-target': '0m 4.2m 0m', 'camera-orbit': '20deg 80deg 13m', 'max-camera-orbit': 'auto auto 40m' } },
  popup: { src: 'kit/popup/out/lantern-rock.glb', alt: 'Lantern Rock, a pop-up paper island', clip: 'fold-open', times: [0.5, 2, 3.5] },
};
async function modelViewer(L) {
  const ev = { pin: PINS.model_viewer, models: {} };
  const attrs = (m, extra = {}) => J({ src: `../../../${m.src}`, alt: m.alt, 'camera-controls': true, 'interaction-prompt': 'none', ...extra });
  const missing = Object.values(MODELS).filter((m) => !existsSync(join(ROOT, m.src)));
  if (missing.length) throw new Error(`missing catalogue GLBs: ${missing.map((m) => m.src).join(', ')}`);
  const glbs = Object.fromEntries(Object.entries(MODELS).map(([k, m]) => [k, readGLB(readFileSync(join(ROOT, m.src)))]));

  const seekRun = async (q, k) => {
    const m = MODELS[k], [a, b, c] = m.times;
    const loaded = await q(`__mv.load(${attrs(m, m.camera)})`);
    if (loaded.how !== 'load') return { loaded };
    return { loaded, seek: await q(`__mv.seek('${m.clip}', ${J([a, b, c, b, a, b, b])})`) };
  };
  const main = await withPage('modelviewer.html', async (q, cdp) => {
    const o = { info: await q('__mv.info()'), models: {} };
    await q('__mv.setMinimumRenderScale(1)');
    const shots = [];
    for (const k of Object.keys(MODELS)) {
      o.models[k] = await seekRun(q, k);
      o.models[k].immediate = await q(`(async () => { const before = (await __mv.seek('${MODELS[k].clip}', [${MODELS[k].times[0]}]))[0].hash; const now = (await __mv.seekImmediate(${MODELS[k].times[1]})).hash; return { staleEqualsPrevious: now === before }; })()`);
      if (k !== 'skerry') shots.push(await q(`(async () => { await __mv.seek('${MODELS[k].clip}', [${MODELS[k].times[k === 'popup' ? 2 : 1]}]); return __mv.portrait(); })()`));
    }
    o.clock = await q(`(async () => { await __mv.load(${attrs(MODELS.limb)}); return __mv.wallClock('bend'); })()`);
    o.skerryRest = await q(`__mv.load(${attrs(MODELS.skerry)})`);
    await q('new Promise((ok) => setTimeout(ok, 1500))');
    shots.splice(1, 0, await q('__mv.portrait()'));
    o.skerryHoverAutoFrame = await q("__mv.seek('hover', [0.5])");
    savePng('model-viewer.png', await q(`__mv.sheet(${J(shots)}, { cols: 3, w: 400, h: 400, captions: ${J(['toy_limb.glb, bend at 0.5 s', 'skerry.glb, rest pose', 'lantern-rock.glb, fold-open at 3.5 s'])} })`));
    // camera-controls brings the default interaction prompt, which nudges the camera after 3 s.
    const prompted = JSON.parse(attrs(MODELS.limb));
    delete prompted['interaction-prompt'];
    o.promptDrift = await q(`(async () => { await __mv.load(${J(prompted)}); await new Promise((ok) => setTimeout(ok, 4500)); return __mv.seek('bend', [0.5, 0.5, 0.5, 0.5, 0.5, 0.5]); })()`);
    o.wrongScale = await q(`__mv.load(${attrs(MODELS.limb, { scale: '1.1 1.1 1.1' })})`);
    // Accessibility: alt, keyboard.
    o.a11yLoad = await q(`__mv.load(${attrs(MODELS.limb)})`);
    o.a11y = await q('__mv.a11y()');
    await q('__mv.focusStart()');
    const key = async (k, code, vk) => { for (const type of ['rawKeyDown', 'keyUp']) await cdp.send('Input.dispatchKeyEvent', { type, key: k, code, windowsVirtualKeyCode: vk }); await sleep(700); };
    await key('Tab', 'Tab', 9);
    o.focus = await q('__mv.focused()');
    o.keys = { start: await q('__mv.orbit()'), label0: await q('__mv.status()') };
    for (const [n, c, v] of [['ArrowRight', 'ArrowRight', 39], ['ArrowUp', 'ArrowUp', 38], ['PageUp', 'PageUp', 33], ['PageDown', 'PageDown', 34]]) { await key(n, c, v); await sleep(500); o.keys[n] = await q('__mv.orbit()'); }
    for (let n = 0; n < 4; n++) await key('ArrowRight', 'ArrowRight', 39);
    await sleep(800);
    o.keys.afterFiveRight = await q('__mv.orbit()');
    o.keys.label1 = await q('__mv.status()');
    // Poster: a manual reveal keeps the poster until it is dismissed.
    const svg = '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40"><rect width="40" height="40" fill="#c8553d"/></svg>';
    o.posterQuoted = await q(`__mv.poster(${attrs(MODELS.limb, { poster: `data:image/svg+xml,${svg.replace(/"/g, "'").replace(/[<>#]/g, encodeURIComponent)}` })})`);
    o.poster = await q(`__mv.poster(${attrs(MODELS.limb, { poster: `data:image/svg+xml;base64,${Buffer.from(svg).toString('base64')}` })})`);
    o.posterAfter = await q('__mv.dismissPoster()');
    return o;
  });
  const again = await withPage('modelviewer.html', async (q) => {
    await q('__mv.setMinimumRenderScale(1)');
    const o = {};
    for (const k of Object.keys(MODELS)) o[k] = await seekRun(q, k);
    return o;
  });
  // Default render scaling on slow frames: no minimum set, a heavy model, several captures right after load.
  const scaling = await withPage('modelviewer.html', async (q) => {
    await q(`__mv.load(${attrs(MODELS.skerry)})`);
    return q("__mv.slowSizes(1400, 1000, 14)");
  }, { size: { width: 1400, height: 1000 } });
  const reduce = (cdp) => cdp.send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] });
  const motion = {};
  for (const mode of ['no-preference', 'reduce']) {
    motion[mode] = await withPage('modelviewer.html', async (q) => {
      await q(`__mv.load(${attrs(MODELS.limb, { 'auto-rotate': true, 'auto-rotate-delay': '0', autoplay: true })})`);
      await q('__mv.motion(2500)'); // the first software-rendered frames are slow; measure after they are done
      const spin = await q('__mv.motion(1500)');
      await q(`__mv.load(${attrs(MODELS.limb, { 'interaction-prompt': 'auto', 'interaction-prompt-threshold': '100' })})`);
      return { spin, prompt: await q('__mv.prompt(3500)') };
    }, { prep: mode === 'reduce' ? reduce : null });
  }
  const UA = {
    desktop: null,
    android: 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Mobile Safari/537.36',
    iphone: 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1',
  };
  const ar = {};
  for (const [name, ua] of Object.entries(UA)) {
    ar[name] = await withPage('modelviewer.html', async (q) => {
      const o = {};
      for (const mode of ['webxr', 'scene-viewer', 'quick-look', 'webxr scene-viewer quick-look']) o[mode] = await q(`__mv.ar(${attrs(MODELS.limb)}, '${mode}')`);
      return o;
    }, { prep: ua ? (cdp) => cdp.send('Emulation.setUserAgentOverride', { userAgent: ua }) : null });
  }

  L.gate('CDN file matches the pinned SHA-256', main.info.file.hashMatchesPin === true, { bytes: main.info.file.bytes, sha256: main.info.file.sha256 });
  const dims = {};
  for (const [k, m] of Object.entries(MODELS)) {
    const x = main.models[k], own = glbBounds(glbs[k]), g = x.loaded.dimensions || [0, 0, 0];
    dims[k] = { modelViewer: r(g, 5), own: r(own.size, 5), maxDifference: r(maxAbs(g, own.size), 6), centerDifference: r(maxAbs(x.loaded.center, own.min.map((v, i) => (v + own.max[i]) / 2)), 6) };
    const clips = (glbs[k].json.animations || []).map((a) => a.name).sort();
    L.gate(`${k}: load event fires`, x.loaded.how === 'load', { loadMs: x.loaded.loadMs, events: x.loaded.eventNames, materials: x.loaded.materials });
    L.gate(`${k}: getDimensions equals the GLB's own bounds (within 0.1% and 1 mm)`, g.every((v, i) => Math.abs(v - own.size[i]) <= Math.max(0.001 * own.size[i], 1e-6) && Math.abs(v - own.size[i]) < 0.001), dims[k]);
    L.gate(`${k}: animation names match the file`, same([...x.loaded.animations].sort(), clips), { animations: x.loaded.animations, durationBeforeAClipIsChosen: x.loaded.duration });
    const s = x.seek, at = (t) => [...new Set(s.filter((v) => v.t === t).map((v) => v.hash))];
    const distinct = new Set(m.times.map((t) => at(t)[0])).size;
    L.gate(`${k}: paused seeking is deterministic (same time twice, out of order) and shows the model`, m.times.every((t) => at(t).length === 1) && distinct === m.times.length && s.every((v) => v.inkPixels > 800 && v.paused && v.currentTime === v.t), { clip: m.clip, order: s.map((v) => v.t), inkPixels: s.map((v) => v.inkPixels), hashes: s.map((v) => v.hash.slice(0, 10)) });
    L.gate(`${k}: identical in a fresh browser`, m.times.every((t) => again[k].seek.find((v) => v.t === t).hash === at(t)[0]), m.times.map((t) => at(t)[0].slice(0, 10)));
  }
  const ws = main.wrongScale.dimensions, ownLimb = glbBounds(glbs.limb).size;
  L.control('a wrong scale (1.1) is caught by the same dimension check', ws.some((v, i) => Math.abs(v - ownLimb[i]) > 0.001 * ownLimb[i]), { modelViewer: r(ws, 4), own: r(ownLimb, 4) });
  const [c0, c1] = main.clock;
  L.control('a wall-clock capture (left playing) is detected as not repeatable', c0.hash !== c1.hash && c0.currentTime !== c1.currentTime, { first: { t: c0.currentTime, hash: c0.hash.slice(0, 10) }, second: { t: c1.currentTime, hash: c1.hash.slice(0, 10) } });
  const stale = Object.fromEntries(Object.entries(main.models).map(([k, x]) => [k, x.immediate.staleEqualsPrevious]));
  L.property('toBlob right after setting currentTime shows the new time', Object.values(stale).every((v) => !v), { staleImage: stale });
  if (Object.values(stale).some(Boolean)) L.finding('toBlob() called straight after "currentTime = t" returns the previous frame. Wait two animation frames first; after that, seeking is bit-exact in any order.');

  // Skerry's hover lifts the root far above the stored pose that model-viewer framed.
  const anim = glbs.skerry.json.animations.find((a) => a.name === 'hover');
  const ch = anim.channels.find((c) => c.target.path === 'translation' && glbs.skerry.json.nodes[c.target.node].name === 'root');
  const keys = readAccessor(glbs.skerry, anim.samplers[ch.sampler].output);
  const ys = [...keys].filter((_, i) => i % 3 === 1);
  const blank = main.skerryHoverAutoFrame[0];
  L.property('auto framing keeps an animated character in view', blank.inkPixels > 800, { clip: 'hover', rootHeightInClip: r([Math.min(...ys), Math.max(...ys)]), storedPoseHeight: r(glbBounds(glbs.skerry).size[1]), inkPixelsWithAutoFraming: blank.inkPixels, inkPixelsWithCameraTarget: main.models.skerry.seek[0].inkPixels });
  if (blank.inkPixels <= 800) L.finding(`the camera frames the GLB's stored pose only. Skerry's "hover" clip holds the root ${r(Math.min(...ys), 1)} to ${r(Math.max(...ys), 1)} units up, so the default view is an empty canvas (${blank.inkPixels} pixels) with no error. Set camera-target and camera-orbit for clips that move the root. Blank frames also hash identically, so a determinism test must count drawn pixels.`);
  const sizes = [...new Set(scaling.map((s) => s.join('x')))];
  L.property('captures keep the element size on a slow machine (default settings)', sizes.length === 1 && sizes[0] === '1400x1000', { element: '1400x1000', sizesSeen: sizes });
  L.gate('with minimumRenderScale = 1 every capture keeps the element size', Object.values(main.models).every((x) => x.seek.every((s) => s.w === 400 && s.h === 400)), { captures: Object.values(main.models).reduce((n, x) => n + x.seek.length, 0) });
  if (sizes.length > 1 || sizes[0] !== '1400x1000') L.finding(`by default the render scale drops when frames are slow: captures of a 1400 x 1000 element came out as ${sizes.join(', ')}. Set ModelViewerElement.minimumRenderScale = 1 (a static setter on the class; reading it back gives undefined in 4.4.0) before any capture.`);

  L.gate('alt text becomes the accessible name of the model', main.a11y.input && main.a11y.input.role === 'img' && main.a11y.input.ariaLabel.startsWith(MODELS.limb.alt), main.a11y);
  L.gate('poster shows until dismissed and carries the alt text', main.poster.slotShown && main.poster.backgroundImageSet && main.poster.ariaHidden !== 'true' && (main.poster.ariaLabel || '').includes(MODELS.limb.alt) && !main.poster.modelVisible && main.posterAfter.modelVisible, { before: main.poster, after: main.posterAfter });
  const K = main.keys;
  L.gate('keyboard: Tab reaches the model; arrows orbit; Page Down zooms', main.focus.outer === 'MODEL-VIEWER' && Math.abs(K.ArrowRight.theta - K.start.theta) > 0.05 && Math.abs(K.ArrowUp.phi - K.ArrowRight.phi) > 0.05 && (Math.abs(K.PageDown.fov - K.PageUp.fov) > 0.05 || Math.abs(K.PageDown.radius - K.PageUp.radius) > 0.001), { focus: main.focus, start: K.start, afterArrowRight: K.ArrowRight, afterArrowUp: K.ArrowUp, afterPageUp: K.PageUp, afterPageDown: K.PageDown });
  L.property('a status message announces the new view after keyboard orbit', K.label1 !== K.label0 && /view/i.test(K.label1), { before: K.label0, after: K.label1, thetaAfter: K.afterFiveRight.theta });
  L.property('a poster given as a quoted SVG data URI shows', main.posterQuoted.backgroundImageSet, { quoted: main.posterQuoted.backgroundImageSet, base64: main.poster.backgroundImageSet });
  if (!main.posterQuoted.backgroundImageSet) L.finding('the poster URL is put unquoted into a CSS url(), so an SVG data URI that contains quotes or spaces shows no poster and reports no error. Use a file or a base64 data URI.');
  const drift = new Set(main.promptDrift.map((x) => x.hash)).size;
  L.property('paused captures stay identical with camera-controls at its defaults', drift === 1, { capturesOfOneTime: main.promptDrift.length, distinctImages: drift });
  if (drift > 1) L.finding(`camera-controls turns on the interaction prompt, which swings the camera after about 3 s even when the animation is paused: ${main.promptDrift.length} captures of one time gave ${drift} different images. Set interaction-prompt="none" for captures (every seek gate here does).`);
  const mr = motion.reduce, mn = motion['no-preference'];
  L.gate('reduced-motion emulation is active and auto-rotate and autoplay do move without it', mr.spin.reduceMatches && !mn.spin.reduceMatches && Math.abs(mn.spin.turntableDelta) > 0.05 && Math.abs(mn.spin.timeDelta) > 0.2, { noPreference: mn.spin });
  L.property('prefers-reduced-motion stops auto-rotate', Math.abs(mr.spin.turntableDelta) < 0.01, { turntableRadiansIn1500ms: { reduce: mr.spin.turntableDelta, noPreference: mn.spin.turntableDelta } });
  L.property('prefers-reduced-motion stops an autoplaying clip', mr.spin.timeDelta === 0, { secondsPlayed: { reduce: mr.spin.timeDelta, noPreference: mn.spin.timeDelta } });
  L.property('prefers-reduced-motion stops the interaction prompt', !mr.prompt.promptVisible && mr.prompt.thetaRange < 0.005, { reduce: mr.prompt, noPreference: mn.prompt });
  L.finding(`prefers-reduced-motion is not honored: with it set, auto-rotate turned ${r(mr.spin.turntableDelta)} rad and the clip advanced ${r(mr.spin.timeDelta, 2)} s in 1.5 s (without it: ${r(mn.spin.turntableDelta)} rad and ${r(mn.spin.timeDelta, 2)} s). The page has to leave out auto-rotate, autoplay and interaction-prompt itself.`);
  const row = Object.fromEntries(Object.entries(ar).map(([d, o]) => [d, Object.fromEntries(Object.entries(o).map(([m, x]) => [m, x.buttonShown ? `button ${x.buttonBox.join('x')} px` : 'no button']))]));
  L.property('AR button: shown for Scene Viewer on an Android user agent, hidden on desktop', ar.android['scene-viewer'].buttonShown && Object.values(ar.desktop).every((x) => !x.buttonShown), row);
  L.property('AR really starts on a device (WebXR, Scene Viewer, Quick Look)', null, { webxrImmersiveARHeadless: ar.desktop.webxr.webxrImmersiveAR, relListSupportsARHeadless: ar.iphone['quick-look'].relListSupportsAR, why: 'needs real Android and iOS devices; a user agent string proves only that the button is drawn' });
  L.property('Draco, KTX2 and Meshopt models', null, { why: 'not loaded here. The component points at decoders on www.gstatic.com by default, which a privacy or offline rule must replace.' });
  const remote = main.models.popup.loaded.remote;
  L.gate('plain GLBs cause no third-party request beyond the pinned module', remote.length === 1 && remote[0] === PINS.model_viewer.url, remote);
  L.finding('npm 4.4.0 was built from commit adc877c (the v4.4.0 tag). The registry pin 5cc277a on master diverges from that tag (12 commits ahead, 1 behind) and is not published; this fixture tests the release.');
  Object.assign(ev, { dims, models: main.models, scaling, promptDrift: main.promptDrift, a11y: main.a11y, keys: K, focus: main.focus, poster: { before: main.poster, after: main.posterAfter }, motion, ar, wallClock: main.clock, skerryHoverAutoFrame: blank, modules: main.info.modules });
  return ev;
}

// =================================================================================================
// KayKit
// =================================================================================================
async function getJson(url) {
  let res;
  try { if (OFFLINE) throw new Error('offline mode'); res = await fetch(url, { headers: { 'user-agent': 'world-tools-fixture' } }); } catch (e) { throw new NotRun(`unreachable: ${url} (${e.message})`); }
  if (!res.ok) throw new NotRun(`unreachable: ${url} (HTTP ${res.status})`);
  return res.json();
}
/** File list at the pinned commit. GitHub's tree is the full list; jsDelivr's listing leaves out FBX and dot files. */
async function listing(pack) {
  const cdn = (await getJson(`https://data.jsdelivr.com/v1/packages/gh/${pack.repo}@${pack.sha}?structure=flat`)).files.map((f) => ({ path: f.name.replace(/^\//, ''), size: f.size }));
  let tree = null;
  try { tree = (await getJson(`https://api.github.com/repos/${pack.repo}/git/trees/${pack.sha}?recursive=1`)).tree.filter((e) => e.type === 'blob').map((e) => ({ path: e.path, size: e.size })); } catch (e) { if (!e.notRun) throw e; }
  return { cdn, tree };
}
/** The block is computed from a road mask and from the sockets measured on the tiles, not from a hand-written tile list. */
function cityPlan(sockets, module, measured) {
  const N = 7, road = (i, j) => i >= 0 && j >= 0 && i < N && j < N && (i % 3 === 0 || j % 3 === 0);
  const turn = { E: 'N', N: 'W', W: 'S', S: 'E' };
  const rotated = (open, k) => { let o = open; for (let n = 0; n < k; n++) o = o.map((s) => turn[s]); return [...o].sort().join(''); };
  const pos = (i) => (i - (N - 1) / 2) * module;
  const tiles = [], props = [];
  const cells = {};
  for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
    if (!road(i, j)) continue;
    const want = [['E', 1, 0], ['W', -1, 0], ['S', 0, 1], ['N', 0, -1]].filter(([, dx, dz]) => road(i + dx, j + dz)).map(([s]) => s).sort().join('');
    const nearJunction = (Math.abs(i - 3) === 1 && j === 3) || (Math.abs(j - 3) === 1 && i === 3);
    const order = ['road_straight', 'road_corner_curved', 'road_tsplit', 'road_junction'];
    let hit = null;
    for (const n of order) for (let k = 0; k < 4 && !hit; k++) if (rotated(sockets[n], k) === want) hit = { n, r: k * 90 };
    if (!hit) throw new Error(`no tile fits sockets ${want} at ${i},${j}`);
    if (hit.n === 'road_straight' && nearJunction) hit.n = 'road_straight_crossing';
    cells[`${i},${j}`] = hit;
    tiles.push({ ...hit, x: pos(i), z: pos(j), road: true });
  }
  const lots = { '1,1': 'H', '2,1': 'G', '1,2': 'F', '2,2': 'E', '4,1': 'D', '5,1': 'H', '4,2': 'C', '5,2': 'G', '1,4': 'C', '2,4': 'D', '1,5': 'A', '2,5': 'B', '4,4': 'E', '5,4': 'F', '4,5': null, '5,5': null };
  const at = (n, x, z, rot = 0, y = 0.1, s = 1) => props.push({ n, x, z, r: rot, y, s });
  for (const [key, b] of Object.entries(lots)) {
    const [i, j] = key.split(',').map(Number);
    // Face the nearest road; the two lots behind the park face the park.
    const facing = j === 2 || j === 5 || (j === 4 && i > 3) ? 0 : i === 2 || i === 5 ? 90 : 180;
    tiles.push({ n: b ? `building_${b}` : 'base', x: pos(i), z: pos(j), r: b ? facing : 0, road: false });
  }
  // Pocket park on the two front lots.
  const px = (pos(4) + pos(5)) / 2, pz = pos(5);
  for (let k = 0; k < 9; k++) at('bush', px - 1.75 + k * 0.4375, pz - 0.82, k * 47);
  for (let k = 0; k < 4; k++) at('bush', px - 1.78, pz - 0.35 + k * 0.38, k * 80);
  for (let k = 0; k < 3; k++) at('bench', px - 1.1 + k * 1.1, pz - 0.48, 0, 0.1, 1);
  at('bench', px - 1.15, pz + 0.45, 180); at('bench', px + 0.25, pz + 0.45, 180);
  for (let k = 0; k < 4; k++) at('bush', px + 1.78, pz - 0.35 + k * 0.38, k * 60);
  at('streetlight', px - 0.55, pz + 0.1, 90); at('trash_A', px + 0.65, pz - 0.1, 30); at('bench', px + 1.15, pz + 0.45, 180); at('trash_B', px + 0.8, pz + 0.05, 70);
  // Street furniture on the curb strip of straight tiles.
  let n = 0;
  for (const [key, c] of Object.entries(cells)) {
    const [i, j] = key.split(',').map(Number), x = pos(i), z = pos(j), ns = c.r % 180 === 0;
    if (c.n !== 'road_straight') continue;
    n++;
    if (n % 2) { if (ns) at('streetlight', x + 0.95, z, 0); else at('streetlight', x, z - 0.95, 90); }
    else if (ns) at('streetlight', x - 0.95, z, 180); else at('streetlight', x, z + 0.95, 270);
  }
  const c3 = pos(3);
  at('trafficlight_B', c3 + 0.95, c3 + 0.95, 0); at('trafficlight_B', c3 - 0.95, c3 - 0.95, 180); at('trafficlight_B', c3 + 0.95, c3 - 0.95, 90); at('trafficlight_B', c3 - 0.95, c3 + 0.95, 270);
  // Cars: right-hand lanes, wheels on the measured road surface.
  const car = (name, i, j, dir, along = 0) => {
    const y = measured.roadY - measured.carMinY, x = pos(i), z = pos(j), lane = 0.4;
    if (dir === 'S') props.push({ n: name, x: x - lane, z: z + along, y, r: 0 });
    if (dir === 'N') props.push({ n: name, x: x + lane, z: z + along, y, r: 180 });
    if (dir === 'E') props.push({ n: name, x: x + along, z: z + lane, y, r: 90 });
    if (dir === 'W') props.push({ n: name, x: x + along, z: z - lane, y, r: 270 });
  };
  car('car_taxi', 3, 4, 'N', 0.5); car('car_sedan', 3, 5, 'S', -0.3); car('car_police', 2, 3, 'E', 0.35); car('car_stationwagon', 5, 3, 'W', -0.3); car('car_hatchback', 4, 6, 'E', 0.2); car('car_taxi', 1, 6, 'E', 0.6); car('car_sedan', 6, 4, 'S', 0.1); car('car_hatchback', 6, 2, 'N', 0.4); car('car_stationwagon', 0, 4, 'S', 0.3); car('car_police', 3, 1, 'N', 0.2); car('car_sedan', 5, 0, 'W', 0.4); car('car_taxi', 2, 6, 'W', 0.1);
  return { tiles, props, lots };
}

async function kaykit(L) {
  const ev = { pins: { city: PINS.kaykit_city, furniture: PINS.kaykit_furniture }, inventory: {} };
  const names = {};
  const claim = { city: 32, furniture: 50 };
  for (const [k, pack] of [['city', PINS.kaykit_city], ['furniture', PINS.kaykit_furniture]]) {
    const { cdn, tree } = await listing(pack), files = tree || cdn;
    const inDir = (d, ext) => files.filter((f) => f.path.startsWith(`${pack.assets}${d}/`) && f.path.endsWith(ext)).map((f) => f.path.split('/').pop().slice(0, -ext.length)).sort();
    const by = { gltf: inDir('gltf', '.gltf'), fbx: inDir('fbx', '.fbx'), fbxUnity: inDir('fbx(unity)', '.fbx'), obj: inDir('obj', '.obj') };
    names[k] = by.gltf;
    const variants = by.gltf.filter((n) => /_withoutBase$/.test(n)).length;
    const parts = by.obj.filter((n) => !by.gltf.includes(n));
    const inv = { counts: Object.fromEntries(Object.entries(by).map(([f, l]) => [f, l.length])), withoutBaseVariants: variants, distinctModels: by.gltf.length - variants, readmeClaim: `${claim[k]}+`, objOnlyParts: parts, sameSetInGltfAndFbx: same(by.gltf, by.fbx) && same(by.gltf, by.fbxUnity), bytes: files.reduce((n, f) => n + f.size, 0) };
    inv.source = tree ? 'GitHub tree at the pinned SHA' : 'jsDelivr listing (GitHub API not reachable; FBX not counted)';
    const differ = (x, y) => { const m = new Map(y.map((f) => [f.path, f.size])); return x.filter((f) => m.has(f.path) && m.get(f.path) !== f.size).map((f) => f.path); };
    if (tree) {
      const inCdn = new Set(cdn.map((f) => f.path)), left = tree.filter((f) => !inCdn.has(f.path));
      inv.listedOnlyOnGithub = left.reduce((o, f) => { const e = f.path.split('.').pop(); o[e] = (o[e] || 0) + 1; return o; }, {});
      L.gate(`${k}: every file both list has the same size on the CDN and on GitHub`, differ(tree, cdn).length === 0, { github: tree.length, cdn: cdn.length, leftOutOfTheCdnListing: inv.listedOnlyOnGithub });
    }
    if (EVIDENCE && tree) {
      const dir = readdirSync(EVIDENCE).find((d) => d.includes(k === 'city' ? 'city-builder-bits' : 'furniture-bits'));
      const saved = dir ? readFileSync(join(EVIDENCE, dir, 'TREE.txt'), 'utf8').split(/\r?\n/).filter(Boolean).map((l) => { const [n, f] = l.split('\t'); return { path: f, size: Number(n) }; }) : [];
      L.gate(`${k}: the live tree equals the saved evidence tree`, saved.length === tree.length && differ(saved, tree).length === 0, { saved: saved.length, live: tree.length });
    }
    L.gate(`${k}: model count backs the README claim (${claim[k]}+)`, by.gltf.length >= claim[k] && inv.distinctModels >= claim[k], inv);
    L.property(`${k}: glTF, FBX and OBJ hold the same set of models`, tree ? inv.sameSetInGltfAndFbx && parts.length === 0 : null, { counts: inv.counts, objOnlyParts: parts.length });
    ev.inventory[k] = inv;
  }
  const survey = await withPage('kaykit.html', async (q) => {
    const o = {};
    for (const k of ['city', 'furniture']) o[k] = { rows: await q(`__kk.survey('${k}', ${J(names[k])})`), atlas: await q(`__kk.atlas('${k}')`), small: await q(`__kk.downsample('${k}', ${J(names[k])}, 128)`) };
    o.edges = {};
    for (const n of ['road_straight', 'road_straight_crossing', 'road_corner', 'road_corner_curved', 'road_tsplit', 'road_junction', 'base']) o.edges[n] = await q(`__kk.edges('${n}')`);
    o.shifted = await q("__kk.edges('road_straight', { dx: 0.01 })");
    o.raised = await q("__kk.edges('road_straight', { dy: 0.01 })");
    o.levels = {};
    for (const n of ['chair_A', 'chair_B', 'chair_C', 'chair_stool', 'armchair', 'couch', 'table_small', 'table_medium', 'table_low', 'bed_single_A', 'bed_double_A', 'lamp_standing', 'cabinet_medium']) o.levels[n] = await q(`__kk.levels('furniture', '${n}')`);
    o.seatRay = { chair_A: await q("__kk.ray('furniture', 'chair_A', 0, 0.1)"), couch: await q("__kk.ray('furniture', 'couch', 0.6, 0.3)"), stool: await q("__kk.ray('furniture', 'chair_stool', 0, 0)") };
    o.doors = {};
    for (const b of 'ABCDEFGH') o.doors[b] = await q(`__kk.islands('city', 'building_${b}')`);
    o.cityLevels = { bench: await q("__kk.levels('city', 'bench')"), road: await q("__kk.ray('city', 'road_straight', 0.3, 0)"), curb: await q("__kk.ray('city', 'road_straight', 0.96, 0)") };
    const look = (w, y) => `__kk.shot({ from: [${w * 0.5 + 2}, ${y + 4.2}, 18], at: [${w * 0.5}, ${y}, 0], ortho: ${w * 0.235} })`;
    let w = (await q("__kk.sheet('furniture', ['chair_A', 'table_medium', 'couch', 'lamp_standing', 'bed_single_A', 'cabinet_medium'], { cols: 9, gap: 0.5, human: 1.7 })")).width;
    await q(look(w, 0.95));
    savePng('kaykit-furniture-scale.png', await q('__kk.png()'));
    w = (await q("__kk.sheet('city', ['building_A', 'car_sedan', 'bench', 'firehydrant', 'streetlight', 'dumpster'], { cols: 9, gap: 1.2, human: 1.7, scale: 4.25 })")).width;
    await q(`__kk.shot({ from: [${w * 0.5 + 4}, 9, 40], at: [${w * 0.5}, 3.3, 0], ortho: ${w * 0.232} })`);
    savePng('kaykit-city-scale.png', await q('__kk.png()'));
    o.modules = await q('__kk.modules()');
    return o;
  }, { size: { width: 1120, height: 480 } });

  const all = [...survey.city.rows, ...survey.furniture.rows];
  L.gate('every glTF in both packs loads, and two readers agree on triangles and bounds', all.length === names.city.length + names.furniture.length && all.every((x) => x.triangles === x.loaderTriangles && maxAbs(x.size, x.loaderSize) < 1e-5), { models: all.length, triangles: { city: survey.city.rows.reduce((n, x) => n + x.triangles, 0), furniture: survey.furniture.rows.reduce((n, x) => n + x.triangles, 0) }, perModel: { cityMax: Math.max(...survey.city.rows.map((x) => x.triangles)), furnitureMax: Math.max(...survey.furniture.rows.map((x) => x.triangles)) } });
  for (const k of ['city', 'furniture']) {
    const rows = survey[k].rows, uris = new Set(rows.flatMap((x) => x.images)), objs = new Set(rows.flatMap((x) => x.textureUuids)), mats = new Set(rows.flatMap((x) => x.materials));
    L.gate(`${k}: one shared atlas, 1024 x 1024, one material name`, uris.size === 1 && survey[k].atlas.w === 1024 && survey[k].atlas.h === 1024 && mats.size === 1, { atlas: [...uris], bytes: survey[k].atlas.bytes, materials: [...mats], distinctTexelColors: survey[k].atlas.distinctColors });
    L.property(`${k}: GLTFLoader shares the atlas between files by itself`, objs.size === 1, { files: rows.length, textureObjects: objs.size });
    L.property(`${k}: a 128 px atlas keeps the colors (README claim; channel error up to 16 of 255)`, survey[k].small.maxChannelError <= 16, survey[k].small);
    L.property(`${k}: normals are unit length and no triangle is degenerate`, rows.every((x) => !x.badNormals && !x.degenerate && !x.normalsAgainstWinding), { degenerate: Object.fromEntries(rows.filter((x) => x.degenerate).map((x) => [x.name, x.degenerate])) });
    L.property(`${k}: instancing is safe (no root transform, no scale, one primitive per mesh, no skin)`, rows.every((x) => !x.rootTransforms && !x.scaledNodes && !x.negativeDeterminant && x.primitives === x.meshes), { multiMeshModels: rows.filter((x) => x.meshes > 1).map((x) => `${x.name} (${x.meshes})`) });
    const onFloor = rows.filter((x) => Math.abs(x.min[1]) < 0.003), off = rows.filter((x) => Math.abs(x.min[1]) >= 0.003);
    L.property(`${k}: every model's pivot sits on the floor`, off.length === 0, { onFloor: onFloor.length, others: Object.fromEntries(off.map((x) => [x.name, r(x.min[1])])) });
  }
  const inv = ev.inventory;
  if (inv.city.listedOnlyOnGithub) L.finding(`jsDelivr serves the packs' FBX files but leaves them out of its file listing (${inv.city.listedOnlyOnGithub.fbx} in city, ${inv.furniture.listedOnlyOnGithub.fbx} in furniture). Count from the GitHub tree. City has ${inv.city.counts.gltf} glTF models (${inv.city.distinctModels} without the _withoutBase variants), ${inv.city.counts.obj} OBJ because the ${inv.city.objOnlyParts.length} wheels are separate files; furniture has ${inv.furniture.counts.gltf} in every format.`);
  const nObj = new Set(survey.city.rows.flatMap((x) => x.textureUuids)).size;
  L.finding(`KayKit packs share one atlas file but not one texture object: loading ${names.city.length} city files makes ${nObj} textures in GLTFLoader. Reassign one material, or every file uploads its own 1024 px copy.`);

  // -- grid module and road edges ---------------------------------------------------------------
  const roads = survey.city.rows.filter((x) => /^road_|^base$/.test(x.name));
  const planes = Math.max(...Object.values(survey.edges).map((e) => Math.max(...['E', 'W', 'S', 'N'].map((s) => Math.abs(e.touch[s])))));
  L.gate('road tiles and base are a 2 x 2 unit module with side planes exactly at plus and minus 1', roads.every((x) => Math.abs(x.size[0] - 2) < 1e-6 && Math.abs(x.size[2] - 2) < 1e-6) && planes < 1e-6, { module: 2, maxPlaneError: planes, tiles: roads.length });
  const isRoad = (side) => Math.min(...side.y.filter((v) => v !== null)) < 0.085;
  const sockets = Object.fromEntries(Object.entries(survey.edges).map(([n, e]) => [n, ['E', 'N', 'S', 'W'].filter((s) => isRoad(e.sides[s]))]));
  const roadSides = Object.entries(survey.edges).flatMap(([n, e]) => ['E', 'N', 'S', 'W'].filter((s) => isRoad(e.sides[s])).map((s) => ({ id: `${n}.${s}`, ...e.sides[s] })));
  const closedSides = Object.entries(survey.edges).flatMap(([n, e]) => ['E', 'N', 'S', 'W'].filter((s) => !isRoad(e.sides[s])).map((s) => ({ id: `${n}.${s}`, ...e.sides[s] })));
  const worstOf = (sides) => { let y = 0, c = 0; for (const s of sides) { y = Math.max(y, maxAbs(s.y, sides[0].y), maxAbs([...s.y].reverse(), sides[0].y)); c = Math.max(c, s.color.filter((v, i) => { const a = v.split(',').map(Number), b = sides[0].color[i].split(',').map(Number); return maxAbs(a, b) > 12; }).length); } return { maxHeightDifference: y, maxColorMismatches: c }; };
  const rw = worstOf(roadSides), cw = worstOf(closedSides);
  L.gate('every open road edge has the same height and color profile, symmetric, so any two meet exactly', rw.maxHeightDifference < 1e-6 && rw.maxColorMismatches === 0, { openEdges: roadSides.length, samplesPerEdge: 401, ...rw });
  L.gate('every closed edge (curb side and base) has the same profile', cw.maxHeightDifference < 1e-6 && cw.maxColorMismatches === 0, { closedEdges: closedSides.length, ...cw });
  const raised = survey.raised.sides.N, flat = survey.edges.road_straight.sides.N;
  const planeError = (e) => Math.max(...['E', 'W', 'S', 'N'].map((k) => Math.abs(e.touch[k])));
  const profileError = Math.max(...survey.shifted.sides.N.y.map((v, i) => (v === null ? 0 : Math.abs(v - flat.y[i]))));
  L.control('a road tile shifted by 0.01 fails the plane check and the profile check', planeError(survey.shifted) > 0.009 && profileError > 1e-3 && planeError(survey.edges.road_straight) < 1e-6, { planeError: r(planeError(survey.shifted), 5), profileError: r(profileError, 5), cleanPlaneError: planeError(survey.edges.road_straight) });
  L.control('a road tile raised by 0.01 changes its edge profile', maxAbs(raised.y, flat.y) > 0.009, { profileDifference: r(maxAbs(raised.y, flat.y), 5) });
  const over = survey.city.rows.filter((x) => /^building_.$/.test(x.name) && (x.size[0] > 2.000001 || x.size[2] > 2.000001));
  L.property('every building with a base stays inside its 2 x 2 module', over.length === 0, Object.fromEntries(over.map((x) => [x.name, r(x.size, 4)])));
  if (over.length) L.finding(`buildings ${over.map((x) => x.name.slice(-1)).join(', ')} reach past the 2 x 2 module (E to H are 2.007 wide, D is 2.02 deep), so two of them side by side overlap by 0.007 units at the cornice. The ground tiles themselves are exact.`);

  // -- human scale -------------------------------------------------------------------------------
  const doors = Object.entries(survey.doors).map(([b, list]) => {
    // A door leaf: a flat, upright panel that starts at the threshold and is the only full-height one that narrow.
    const d = list.find((i) => i.min[1] > 0.1 && i.min[1] < 0.2 && i.size[1] > 0.4 && i.size[1] < 0.6 && Math.min(i.size[0], i.size[2]) < 0.001 && Math.max(i.size[0], i.size[2]) < 0.3);
    return d ? { building: b, width: Math.max(d.size[0], d.size[2]), top: d.min[1] + d.size[1], height: r(d.min[1] + d.size[1] - 0.1, 4) } : { building: b, height: null };
  });
  const car = survey.city.rows.find((x) => x.name === 'car_sedan'), light = survey.city.rows.find((x) => x.name === 'streetlight'), hyd = survey.city.rows.find((x) => x.name === 'firehydrant');
  const doorH = doors[0].height;
  const HUMAN = { door: 2.03, carLength: 4.5, carHeight: 1.45, benchSeat: 0.45, hydrant: 0.75, twoLaneRoad: 6.5, storey: 3.1 };
  const storey = survey.city.rows.find((x) => x.name === 'building_H_withoutBase').size[1] - survey.city.rows.find((x) => x.name === 'building_G_withoutBase').size[1];
  const cityCues = { door: [doorH, HUMAN.door], carLength: [car.size[2], HUMAN.carLength], benchSeat: [survey.cityLevels.bench.levels[0].y, HUMAN.benchSeat], hydrant: [hyd.size[1], HUMAN.hydrant], roadWidth: [1.8, HUMAN.twoLaneRoad], storey: [storey, HUMAN.storey] };
  const factor = Object.fromEntries(Object.entries(cityCues).map(([k, [u, m]]) => [k, r(m / u, 2)]));
  const fs = Object.values(factor).sort((a, b) => a - b), cityFactor = r((fs[2] + fs[3]) / 2, 2);
  L.gate('a door leaf is found on all 8 buildings and they agree', doors.every((d) => d.height && Math.abs(d.height - doorH) < 0.001), doors);
  L.property('city: a door is door-sized in meters as delivered (1.9 to 2.2 m)', doorH >= 1.9 && doorH <= 2.2, { doorUnits: doorH, factorPerCue: factor, suggestedFactor: cityFactor, spread: r(fs.at(-1) / fs[0], 2), streetlightAtThatFactor: r(light.size[1] * cityFactor, 2) });
  L.finding(`the city pack is about ${cityFactor} times too small for meters: the door is ${doorH} units, the sedan ${r(car.size[2], 2)} long, a storey ${r(storey, 2)}. Per cue the factor is ${J(factor)}. At ${cityFactor} a road tile is ${r(2 * cityFactor, 1)} m, and the streetlight is only ${r(light.size[1] * cityFactor, 1)} m, a stylized toy height.`);
  L.property('city: cars stand on their pivot', Math.abs(car.min[1]) < 0.003, { carLowestPoint: r(car.min[1], 4), atCityFactorMeters: r(car.min[1] * cityFactor, 2) });
  L.finding(`car pivots are ${r(-car.min[1], 3)} units above the tires (${r(-car.min[1] * cityFactor, 2)} m at city scale). Placing a car at road height sinks its wheels; add ${r(-car.min[1], 3)} and the road surface (0.07).`);
  const S = (n) => survey.levels[n], seat = S('chair_A').levels[0].y, table = S('table_medium').max[1], bed = S('bed_single_A').size;
  const RANGE = { chairSeat: [0.4, 0.51], tableTop: [0.71, 0.76], couchSeat: [0.38, 0.5], bedLength: [1.9, 2.15], bedWidth: [0.8, 1.1], chairWidth: [0.4, 0.58], floorLamp: [1.4, 1.8], coffeeTable: [0.35, 0.5] };
  const F = { chairSeat: seat, tableTop: table, couchSeat: S('couch').levels[0].y, bedLength: bed[2], bedWidth: bed[0], chairWidth: S('chair_A').size[0], floorLamp: S('lamp_standing').size[1], coffeeTable: S('table_low').max[1] };
  const inRange = (v, [a, b]) => v >= a && v <= b;
  const furn = Object.fromEntries(Object.entries(F).map(([k, v]) => [k, { units: r(v), humanRange: RANGE[k], ok: inRange(v, RANGE[k]), factor: r((RANGE[k][0] + RANGE[k][1]) / 2 / v, 2) }]));
  const ff = Object.values(furn).map((x) => x.factor).sort((a, b) => a - b);
  L.gate('seat height: area histogram and a vertical ray agree', Math.abs(seat - survey.seatRay.chair_A) < 0.02 && Math.abs(S('couch').levels[0].y - survey.seatRay.couch) < 0.02 && Math.abs(S('chair_stool').levels[0].y - survey.seatRay.stool) < 0.02, { histogram: r([seat, S('couch').levels[0].y, S('chair_stool').levels[0].y]), ray: r(Object.values(survey.seatRay)) });
  for (const [k, x] of Object.entries(furn)) L.property(`furniture: ${k} is plausible in meters as delivered (${x.humanRange.join(' to ')} m)`, x.ok, { units: x.units, factorNeeded: x.factor });
  L.control('a chair scaled by 1.5 is flagged by the seat check, and so is one in centimeters', !inRange(seat * 1.5, RANGE.chairSeat) && !inRange(seat * 100, RANGE.chairSeat) && inRange(seat, RANGE.chairSeat), { asDelivered: r(seat), times1_5: r(seat * 1.5), centimeters: r(seat * 100) });
  L.finding(`furniture is at meter scale for seats (chair ${r(seat, 2)}) but chunky everywhere else: table ${r(table, 2)}, single bed ${r(bed[0], 1)} x ${r(bed[2], 1)}, chair ${r(S('chair_A').size[0], 2)} wide, floor lamp ${r(F.floorLamp, 2)}. Factors run from ${ff[0]} to ${ff.at(-1)}, so no single scale makes it human. Table top is ${r(table / seat, 2)} times the seat height (people use about 1.65), so a seated figure at ${r(0.45 / seat, 2)} scale meets a ${r((table * 0.45) / seat, 2)} m table.`);
  L.finding(`the two packs are not on one scale: city wants about ${cityFactor} and chairs ${r(0.45 / seat, 2)}, so furniture has to shrink to about ${r(0.45 / seat / cityFactor, 2)} before it fits inside a city building.`);

  // -- the toy city --------------------------------------------------------------------------------
  const plan = cityPlan(sockets, 2, { roadY: survey.cityLevels.road, carMinY: car.min[1] });
  const bare = { tiles: plan.tiles.map((t) => (t.road ? t : { ...t, n: 'base' })), props: [] };
  const BEAUTY = { from: [13.2, 13.4, 18.2], at: [0.1, -0.45, 0.75], fov: 33 };
  const TOP = { from: [0, 30, 0], at: [0, 0, 0], up: [0, 0, -1], ortho: 7.6 };
  const OBLIQUE = { from: [9, 8, 12], at: [0, 0, 0], fov: 40 };
  const city = await withPage('kaykit.html', async (q) => {
    const o = {};
    for (const mode of ['instanced', 'shared', 'asLoaded']) {
      o[mode] = { built: await q(`__kk.city(${J(plan)}, { mode: '${mode}', shadows: false })`) };
      await q('__kk.warm()');
      await q(`__kk.shot(${J(BEAUTY)})`);
      o[mode].info = await q(`__kk.shot(${J(BEAUTY)})`);
      o[mode].pixels = await q(`__kk.pixels('${mode}')`);
    }
    for (const mode of ['instanced', 'shared']) { await q(`__kk.city(${J(plan)}, { mode: '${mode}', shadows: false, sort: false })`); await q(`__kk.shot(${J(BEAUTY)})`); await q(`__kk.pixels('${mode}Unsorted')`); }
    o.instancedVsShared = await q("__kk.compare('instancedUnsorted', 'sharedUnsorted')");
    const front = plan.tiles.reduce((best, t, i, l) => (t.road && t.x + t.z > l[best].x + l[best].z ? i : best), 0);
    await q(`__kk.city(${J(plan)}, { mode: 'instanced', shadows: false, sort: false, shift: ${J({ index: front, dx: 0.1 })} })`);
    await q(`__kk.shot(${J(BEAUTY)})`); await q("__kk.pixels('moved')");
    o.movedInstance = await q("__kk.compare('moved', 'sharedUnsorted')");
    await q(`__kk.city(${J(bare)}, { shadows: false, onlyTiles: true, clear: 0xff00ff })`);
    o.seams = await q('__kk.seams(2)');
    await q(`__kk.shot(${J(TOP)})`); o.leakTop = await q('__kk.leaks(6.99, 0.1)');
    await q(`__kk.shot(${J(OBLIQUE)})`); o.leakOblique = await q('__kk.leaks(6.98, 0.1)');
    const bad = plan.tiles.findIndex((t) => t.n === 'road_junction');
    o.shift = {};
    for (const [name, s] of [['0.05 sideways', { dx: 0.05 }], ['0.001 sideways', { dx: 0.001 }], ['0.01 up', { dy: 0.01 }]]) {
      await q(`__kk.city(${J(bare)}, { shadows: false, onlyTiles: true, clear: 0xff00ff, shift: ${J({ index: bad, ...s })} })`);
      o.shift[name] = { seams: await q('__kk.seams(2)') };
      await q(`__kk.shot(${J(TOP)})`); o.shift[name].leak = await q('__kk.leaks(6.99, 0.1)');
      if (name === '0.05 sideways') savePng('kaykit-seam-control.png', await q('__kk.png()'));
    }
    await q(`__kk.city(${J(plan)}, { mode: 'instanced', shadows: true })`);
    o.shadowInfo = await q(`__kk.shot(${J(BEAUTY)})`);
    savePng('kaykit-city.png', await q('__kk.png()'));
    return o;
  }, { size: { width: 1280, height: 800 } });

  L.gate('city block builds from the measured sockets with every placement drawn', city.instanced.built.placements === plan.tiles.length + plan.props.length && city.instanced.pixels.ink > 200000, { roadTiles: plan.tiles.filter((t) => t.road).length, lots: plan.tiles.filter((t) => !t.road).length, props: plan.props.length, models: city.instanced.built.models });
  const tolerance = Math.round(city.instancedVsShared.total * 0.0005);
  L.gate('instances look like ordinary meshes (under 0.05% of pixels differ, at edges, from float rounding)', city.instancedVsShared.differingPixels <= tolerance, { ...city.instancedVsShared, tolerance });
  L.control('one instance moved by 0.1 is outside that tolerance', city.movedInstance.differingPixels > tolerance, city.movedInstance);
  const calls = { instanced: city.instanced.info, sharedMaterialMeshes: city.shared.info, asLoadedMeshes: city.asLoaded.info, instancedWithShadows: city.shadowInfo };
  L.gate('instancing cuts draw calls and keeps the triangles', city.instanced.info.calls < city.shared.info.calls / 3 && city.instanced.info.triangles >= city.shared.info.triangles, calls);
  L.finding(`the toy block (${plan.tiles.length} tiles, ${plan.props.length} props, ${city.instanced.info.triangles} triangles) is ${city.instanced.info.calls} draw calls with InstancedMesh, ${city.shared.info.calls} as separate meshes, and the files' own materials hold ${city.asLoaded.info.textures} textures against ${city.shared.info.textures}.`);
  L.gate('no seam: adjacent ground tiles touch within 1e-6 and share height and color', Math.abs(city.seams.maxGap) < 1e-6 && city.seams.maxStep !== null && city.seams.maxStep < 1e-6 && city.seams.colorMismatch === 0, { ...city.seams, worst: city.seams.worst.slice(0, 3) });
  L.gate('no seam in pixels: no background shows through, from above or at an angle', city.leakTop.leak === 0 && city.leakOblique.leak === 0 && city.leakTop.inside > 300000, { top: city.leakTop, oblique: city.leakOblique });
  const sh = city.shift;
  L.control('a road tile shifted 0.05 is caught by the seam numbers and by pixels', Math.abs(sh['0.05 sideways'].seams.maxGap) > 0.04 && sh['0.05 sideways'].leak.leak > 100, { gap: r(sh['0.05 sideways'].seams.maxGap, 5), leakPixels: sh['0.05 sideways'].leak.leak, badPairs: sh['0.05 sideways'].seams.worstCount });
  L.control('a road tile shifted 0.001 is caught by the seam numbers', Math.abs(sh['0.001 sideways'].seams.maxGap) > 5e-4, { gap: r(sh['0.001 sideways'].seams.maxGap, 5), leakPixels: sh['0.001 sideways'].leak.leak });
  L.control('a road tile raised 0.01 is caught by the seam numbers', sh['0.01 up'].seams.maxStep > 0.009, { step: r(sh['0.01 up'].seams.maxStep, 5), leakPixels: sh['0.01 up'].leak.leak });
  Object.assign(ev, { sockets, module: 2, city: { calls, seams: city.seams, shift: city.shift, instancedVsShared: city.instancedVsShared, movedInstance: city.movedInstance, leaks: { top: city.leakTop, oblique: city.leakOblique } }, scale: { cityCues, cityFactor, factorPerCue: factor, doors, furniture: furn }, models: Object.fromEntries(['city', 'furniture'].map((k) => [k, survey[k].rows.map((x) => ({ name: x.name, triangles: x.triangles, meshes: x.meshes, size: r(x.size, 4), min: r(x.min, 4) }))])), atlas: { city: survey.city.atlas, furniture: survey.furniture.atlas, downsample128: { city: survey.city.small, furniture: survey.furniture.small } }, edges: { open: rw, closed: cw, openEdges: roadSides.length, closedEdges: closedSides.length } });
  return ev;
}

// =================================================================================================
// PlayCanvas reading a splat PLY (the renderer under SuperSplat). Optional: never gates the result.
// =================================================================================================
function readPly(buf) {
  const head = buf.subarray(0, 4096).toString('latin1'), end = head.indexOf('end_header\n') + 11;
  const count = Number(head.match(/element vertex (\d+)/)[1]), props = [...head.slice(0, end).matchAll(/property float (\w+)/g)].map((m) => m[1]);
  return { end, count, props, stride: props.length * 4 };
}
async function splat(L) {
  const py = process.env.PYTHON || 'python';
  const work = mkdtempSync(join(tmpdir(), 'world-tools-splat-'));
  let ply, scene;
  try {
    try { execFileSync(py, [join(ROOT, 'kit', 'splatview', 'synth.py'), join(work, 'synth.ply')], { stdio: ['ignore', 'pipe', 'pipe'] }); } catch (e) { throw new NotRun(`kit/splatview/synth.py did not run: ${String(e.message).split('\n')[0].slice(0, 120)}`); }
    ply = readFileSync(join(work, 'synth.ply'));
    scene = JSON.parse(readFileSync(join(work, 'synth.json'), 'utf8'));
  } finally { rmSync(work, { recursive: true, force: true }); }
  const h = readPly(ply), min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
  for (let i = 0; i < h.count; i++) for (let k = 0; k < 3; k++) { const v = ply.readFloatLE(h.end + i * h.stride + k * 4); min[k] = Math.min(min[k], v); max[k] = Math.max(max[k], v); }
  const flipped = Buffer.from(ply);
  for (let i = 0; i < h.count; i++) flipped.writeFloatLE(-ply.readFloatLE(h.end + i * h.stride + 4), h.end + i * h.stride + 4);
  const mesh = Buffer.from('ply\nformat ascii 1.0\nelement vertex 3\nproperty float x\nproperty float y\nproperty float z\nelement face 1\nproperty list uchar int vertex_indices\nend_header\n0 0 0\n1 0 0\n0 1 0\n3 0 1 2\n');
  const o = await withPage('splat.html', async (q) => {
    const res = { info: await q('__sp.info()') };
    const view = async (buf, name) => { const l = await q(`__sp.load('${buf.toString('base64')}', '${name}')`); if (l.how !== 'ready') return { loaded: l }; const g = await q('__sp.grab(2500)'); const at = {}; for (const s of scene.spheres) at[s.name] = await q(`__sp.at(${J(s.center)}, ${s.radius})`); return { loaded: l, ink: g.ink, at }; };
    res.clean = await view(ply, 'synth.ply');
    savePng('playcanvas-splat.png', await q('__sp.png()'));
    res.flipped = await view(flipped, 'flipped.ply');
    res.mesh = (await view(mesh, 'mesh.ply')).loaded;
    return res;
  }, { size: { width: 640, height: 480 } });
  const colorOk = (v) => scene.spheres.every((s) => maxAbs(v.at[s.name].mean, s.color.map((c) => c * 255)) < 14);
  L.gate('PlayCanvas engine 2.24.3 loads and matches its pinned SHA-256', o.info.file.hashMatchesPin === true, { engine: o.info.engine, device: o.info.device });
  L.gate('our PLY reads with the same splat count and bounds as our own parser', o.clean.loaded.how === 'ready' && o.clean.loaded.numSplats === h.count && same(o.clean.loaded.properties, h.props) && maxAbs(o.clean.loaded.min, min) < 1e-5 && maxAbs(o.clean.loaded.max, max) < 1e-5, { splats: o.clean.loaded.numSplats, expected: h.count, min: r(o.clean.loaded.min, 4), max: r(o.clean.loaded.max, 4) });
  L.gate('the three spheres render at their projected places in their own colors', colorOk(o.clean), Object.fromEntries(scene.spheres.map((s) => [s.name, { expected: s.color.map((c) => Math.round(c * 255)), got: o.clean.at[s.name].mean }])));
  L.control('an upside-down copy of the PLY is caught by the same color check', !colorOk(o.flipped), { red: o.flipped.at && o.flipped.at.red.mean });
  L.property('a mesh PLY (faces, no splat attributes) is refused, not drawn as splats', o.mesh.how !== 'ready', o.mesh);
  return { pin: PINS.playcanvas, ply: { bytes: ply.length, splats: h.count, properties: h.props }, ...o };
}

// =================================================================================================
const TOOLS = { 'ez-tree': { fn: ezTree, required: true }, 'model-viewer': { fn: modelViewer, required: true }, kaykit: { fn: kaykit, required: true }, splat: { fn: splat, required: false } };
const resultPath = join(OUT, 'result.json');
const previous = existsSync(resultPath) ? JSON.parse(readFileSync(resultPath, 'utf8')) : null;
const result = { fixture: 'world-tools', date: new Date().toISOString().slice(0, 10), chrome: null, pass: false, summary: {}, checks: [], not_run: [], findings: [] };
let broken = false;
try {
  // Planted control: with every outside host blocked, the page must report a CDN failure (NOT RUN), not a pass or a tool failure.
  if (ONLY && previous) result.checks.push(...previous.checks.filter((c) => c.tool === 'harness'));
  if (!ONLY && !OFFLINE) {
    const L = ledger('harness');
    let seen = null;
    try { await withPage('eztree.html?build=npm', async () => { seen = 'the page loaded'; }, { args: BLOCK }); } catch (e) { seen = isCdn(e) ? 'NOT RUN' : `other: ${e.message}`; }
    L.control('with the CDN blocked, a tool reports NOT RUN', seen === 'NOT RUN', { seen });
    result.checks.push(...L.checks);
  }
  for (const [tool, t] of Object.entries(TOOLS)) {
    if (ONLY && !ONLY.includes(tool)) {
      if (previous) { result.checks.push(...previous.checks.filter((c) => c.tool === tool)); result.findings.push(...previous.findings.filter((f) => f.startsWith(`${tool}:`))); result.not_run.push(...previous.not_run.filter((n) => n.tool === tool)); }
      continue;
    }
    const L = ledger(tool), t0 = Date.now();
    try {
      const evidence = await t.fn(L);
      writeFileSync(join(OUT, `${tool}.json`), `${J({ tool, date: result.date, chrome, evidence }, null, 1)}\n`);
    } catch (e) {
      if (isCdn(e)) { result.not_run.push({ tool, optional: !t.required, reason: clean(e.message).slice(0, 300) }); console.log(`NOT RUN  ${tool}: ${clean(e.message).slice(0, 160)}`); continue; }
      L.gate('the checks ran to the end', false, { error: clean(e.stack || e).slice(0, 700) });
    }
    result.checks.push(...L.checks);
    result.findings.push(...L.findings);
    for (const c of L.checks) console.log(`${c.status.padEnd(7)} ${c.kind.padEnd(8)} ${tool}: ${c.name}`);
    console.log(`        ${tool} took ${Math.round((Date.now() - t0) / 1000)} s`);
  }
} finally { server.close(); }
const keptStatic = [
  { tool: 'SuperSplat editor (163)', optional: true, reason: 'The editor is a web application without a pinned CDN build, and building it needs npm installs. Only the PlayCanvas engine it pins (2.24.3) was run, on a PLY from kit/splatview.' },
  { tool: 'OpenSCAD WASM (161)', optional: true, reason: 'No official pinned CDN build: the openscad organization publishes no npm package and its WebAssembly releases are zip files on GitHub. The npm copies are third-party repackages with no link to the pinned commit, so running one would be evidence about the repackage.' },
];
for (const n of keptStatic) result.not_run.push(n);
result.chrome = chrome ?? previous?.chrome ?? null;
const gating = result.checks.filter((c) => c.kind !== 'property' && TOOLS[c.tool]?.required !== false);
const count = (f) => result.checks.filter(f).length;
result.summary = Object.fromEntries(['gate', 'control', 'property'].map((k) => [k, Object.fromEntries(['PASS', 'FAIL', 'UNKNOWN'].map((s) => [s, count((c) => c.kind === k && c.status === s)]))]));
result.meaning = 'pass = every gate and planted control passed for EZ-Tree, model-viewer and KayKit. A FAIL of kind property is a measured upstream limit, listed in findings.';
broken = gating.some((c) => c.status !== 'PASS');
const missing = result.not_run.some((n) => !n.optional) || Object.entries(TOOLS).some(([k, t]) => t.required && !result.checks.some((c) => c.tool === k));
result.pass = !broken && !missing;
// A run with nothing to show must not erase the last recorded evidence: offline results go to their own file.
writeFileSync(OFFLINE ? join(OUT, 'offline.json') : resultPath, `${J(OFFLINE ? { ...result, pass: undefined, verdict: 'NOT RUN, as required offline' } : result, null, 1)}\n`);
console.log(J(result.summary));
console.log(result.pass ? 'ALL GATES AND CONTROLS PASS' : missing ? 'NOT RUN: a required tool did not load' : 'A GATE OR CONTROL FAILED');
process.exit(broken ? 1 : missing ? 2 : 0);

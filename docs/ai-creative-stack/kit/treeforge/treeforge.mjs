#!/usr/bin/env node
// treeforge: seeded procedural trees with levels of detail, impostors, forests and seekable wind.
//
//   node treeforge.mjs tree --species birch --seed 2 --season autumn --out out/birch.glb [--report out/birch.json] [--budget budget.json]
//   node treeforge.mjs forest --species oak --seed 4 --count 120 --area -20,-20,20,20 --spacing 2.6 --out out/forest.json [--glb out/forest.glb]
//   node treeforge.mjs list
//
// Exit 0: written and inside its budget. 1: a budget or a structural check failed. 2: a required check is unknown. 3: bad input.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { dirname, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { makeTree, boundsOf, scatter, SPECIES, BUDGET } from './lib/tree.mjs';
import { stream, V } from './lib/grow.mjs';
import { encodePng, writeGlb } from './lib/glb.mjs';
import { rasterize, overdraw, bakeImpostor } from './lib/raster.mjs';

export const LOD_NAMES = ['LOD0', 'LOD1', 'LOD2', 'IMPOSTOR'];
/** Share of the screen height at which each level takes over (MSFT_screencoverage order). */
export const COVERAGE = [0.42, 0.18, 0.07, 0.0];

export function frameOf(tree) {
  const b = boundsOf(tree.levels[0]);
  const cx = (b.lo[0] + b.hi[0]) / 2, cz = (b.lo[2] + b.hi[2]) / 2;
  let r = 0;
  for (const m of [tree.levels[0].wood.mesh, tree.levels[0].leaves]) for (let i = 0; i < m.position.length; i += 3) r = Math.max(r, Math.hypot(m.position[i] - cx, m.position[i + 2] - cz));
  const h = Math.max(b.hi[1], 0.5), side = Math.max(h * 1.02, 2 * r * 1.02);
  return { w: side, h: side, y0: 0, cx, cz };
}
export const rasterParts = (tree, k) => {
  const L = tree.levels[k], parts = [{ mesh: L.wood.mesh, texture: tree.barkTexture.color, cutoff: null }];
  if (L.leaves.cards) parts.push({ mesh: L.leaves, texture: tree.leafTexture, cutoff: 0.42 });
  return parts;
};

/** Two crossed cards showing the front and side views of the atlas. Extras carry the full view layout. */
export function impostorMesh(frame, atlas) {
  const m = { position: [], normal: [], uv: [], color: [], wind: [], index: [] };
  const half = frame.w / 2;
  const card = (view, dir, nrm) => {
    const base = m.position.length / 3, c = view % atlas.columns, r = Math.floor(view / atlas.columns);
    const e = 0.5 / atlas.cell, u0 = (c + e) / atlas.columns, u1 = (c + 1 - e) / atlas.columns, v0 = (r + e) / atlas.rows, v1 = (r + 1 - e) / atlas.rows;
    for (const [a, up] of [[-1, 0], [1, 0], [-1, 1], [1, 1]]) {
      m.position.push(frame.cx + dir[0] * a * half, up * frame.h, frame.cz + dir[2] * a * half);
      const n = V.norm([nrm[0] + dir[0] * a * 0.7, 0.35 + 0.5 * up, nrm[2] + dir[2] * a * 0.7]);
      m.normal.push(...n); m.uv.push(a < 0 ? u0 : u1, up ? v0 : v1); m.color.push(1, 1, 1, 1); m.wind.push(0, 0, 0, 0);
    }
    m.index.push(base, base + 1, base + 3, base, base + 3, base + 2);
  };
  card(0, [1, 0, 0], [0, 0, 1]);
  // The rasterizer turns the tree by yaw, so a quarter turn puts -Z on the right and +X toward the viewer.
  card(atlas.views / 4, [0, 0, -1], [1, 0, 0]);
  return m;
}

export function exportTree(tree) {
  const frame = frameOf(tree), atlas = bakeImpostor(rasterParts(tree, 0), frame);
  const images = [{ name: 'bark', png: encodePng(tree.barkTexture.color) }, { name: 'bark_normal', png: encodePng(tree.barkTexture.normal) }];
  const materials = [{ name: 'bark', pbrMetallicRoughness: { baseColorTexture: { index: 0 }, metallicFactor: 0, roughnessFactor: 0.95 }, normalTexture: { index: 1 } }];
  if (tree.leafTexture) {
    images.push({ name: 'leaves', png: encodePng(tree.leafTexture), clamp: true });
    materials.push({ name: 'leaves', pbrMetallicRoughness: { baseColorTexture: { index: images.length - 1 }, metallicFactor: 0, roughnessFactor: 0.8 }, alphaMode: 'MASK', alphaCutoff: 0.42, doubleSided: true });
  }
  images.push({ name: 'impostor', png: encodePng(atlas), clamp: true });
  materials.push({ name: 'impostor', pbrMetallicRoughness: { baseColorTexture: { index: images.length - 1 }, metallicFactor: 0, roughnessFactor: 0.9 }, alphaMode: 'MASK', alphaCutoff: 0.5, doubleSided: true });
  const imp = impostorMesh(frame, atlas);
  const scenes = tree.levels.map((L, k) => ({ name: LOD_NAMES[k], nodes: [{ name: LOD_NAMES[k], extras: { triangles: L.triangles, leafCards: L.leaves.cards }, parts: [{ mesh: L.wood.mesh, material: 0 }, ...(L.leaves.cards ? [{ mesh: L.leaves, material: 1 }] : [])] }] }));
  scenes.push({ name: 'IMPOSTOR', nodes: [{ name: 'IMPOSTOR', extras: { views: atlas.views, columns: atlas.columns, rows: atlas.rows, frame }, parts: [{ mesh: imp, material: materials.length - 1 }] }] });
  const glb = writeGlb({
    scenes, materials, images, lod: { names: LOD_NAMES, coverage: COVERAGE },
    asset: { extras: { tool: 'treeforge/1', species: tree.species, seed: String(tree.seed), season: tree.season, height: tree.sp.height, wind: '_WIND = flex, limb phase, flutter, leaf phase' } },
  });
  return { glb, atlas, frame, impostor: imp };
}

/** Counts for the report. The test measures the same facts again from the GLB bytes. */
export function measure(tree, frame) {
  const od = rasterize(rasterParts(tree, 0), { width: 320, height: 320, frame });
  return {
    species: tree.species, seed: String(tree.seed), season: tree.season,
    nodes: tree.skel.nodes.length, tips: tree.skel.tips, branches: tree.skel.branches.length, tipRadius: +tree.skel.tip.toFixed(4),
    triangles: Object.fromEntries(tree.levels.map((L, k) => [`lod${k}`, L.triangles])), leafCards: tree.levels.map((L) => L.leaves.cards),
    overdraw: overdraw(od),
  };
}
export function gate(m, budget = BUDGET) {
  const checks = [];
  for (const k of ['lod0', 'lod1', 'lod2']) checks.push({ name: `triangles ${k}`, status: m.triangles[k] === undefined ? 'UNKNOWN' : m.triangles[k] <= budget[k] ? 'PASS' : 'FAIL', value: m.triangles[k], limit: budget[k] });
  checks.push({ name: 'triangles fall with each level', status: m.triangles.lod1 < m.triangles.lod0 * 0.5 && m.triangles.lod2 < m.triangles.lod1 * 0.6 ? 'PASS' : 'FAIL', value: m.triangles });
  checks.push({ name: 'canopy overdraw', status: m.leafCards[0] === 0 ? 'N/A' : m.overdraw.meanLayers <= budget.overdraw ? 'PASS' : 'FAIL', value: m.overdraw.meanLayers, limit: budget.overdraw });
  return checks;
}

function args(argv) {
  const o = { _: [] };
  for (let i = 0; i < argv.length; i++) { if (argv[i].startsWith('--')) { const k = argv[i].slice(2); if (i + 1 >= argv.length) throw new Error(`--${k} needs a value`); o[k] = argv[++i]; } else o._.push(argv[i]); }
  return o;
}
function main() {
  const o = args(process.argv.slice(2)), cmd = o._[0];
  const write = (p, d) => { mkdirSync(dirname(resolve(p)), { recursive: true }); writeFileSync(p, d); };
  if (cmd === 'list') { for (const [k, s] of Object.entries(SPECIES)) console.log(`${k.padEnd(10)} ${s.title}, ${s.height} m, ${Object.keys(s.seasons).join(' ')}`); return 0; }
  if (cmd === 'tree') {
    const t0 = Date.now(), tree = makeTree({ species: o.species || 'oak', seed: o.seed ?? '1', season: o.season || 'summer', overrides: o.overrides ? JSON.parse(readFileSync(o.overrides, 'utf8')) : {} });
    const { glb, frame } = exportTree(tree), m = measure(tree, frame);
    const checks = gate(m, o.budget ? { ...BUDGET, ...JSON.parse(readFileSync(o.budget, 'utf8')) } : BUDGET);
    const out = o.out || `out/${tree.species}-${tree.seed}-${tree.season}.glb`;
    write(out, glb);
    const report = { ...m, bytes: glb.length, sha256: createHash('sha256').update(glb).digest('hex'), checks };
    if (o.report) write(o.report, JSON.stringify(report, null, 1) + '\n');
    for (const c of checks) console.log(`${c.status.padEnd(7)} ${c.name}: ${JSON.stringify(c.value)}${c.limit ? ` (limit ${c.limit})` : ''}`);
    console.log(`${out}  ${(glb.length / 1024).toFixed(0)} KB  ${report.sha256.slice(0, 12)}  ${Date.now() - t0} ms`);
    return checks.some((c) => c.status === 'FAIL') ? 1 : checks.some((c) => c.status === 'UNKNOWN') ? 2 : 0;
  }
  if (cmd === 'forest') {
    const area = (o.area || '-20,-20,20,20').split(',').map(Number), spacing = Number(o.spacing || 2.6);
    if (area.length !== 4 || area.some((v) => !Number.isFinite(v)) || !(spacing > 0)) throw new Error('forest needs --area x0,z0,x1,z1 and a positive --spacing');
    const inst = scatter({ seed: o.seed ?? '1', count: Number(o.count || 100), area, spacing, scale: (o.scale || '0.8,1.2').split(',').map(Number) }, stream);
    const round = (v) => Math.round(v * 1e5) / 1e5;
    const data = { tool: 'treeforge/1', species: o.species || 'oak', seed: String(o.seed ?? '1'), season: o.season || 'summer', spacing, area, count: inst.length, instances: inst.map((q) => [q.x, q.y, q.z, q.yaw, q.scale].map(round)) };
    write(o.out || 'out/forest.json', JSON.stringify(data) + '\n');
    if (o.glb) {
      const tree = makeTree({ species: data.species, seed: data.seed, season: data.season }), L = tree.levels[2];
      const images = [{ name: 'bark', png: encodePng(tree.barkTexture.color) }], materials = [{ name: 'bark', pbrMetallicRoughness: { baseColorTexture: { index: 0 }, metallicFactor: 0, roughnessFactor: 0.95 } }];
      const parts = [{ mesh: L.wood.mesh, material: 0 }];
      if (L.leaves.cards) { images.push({ name: 'leaves', png: encodePng(tree.leafTexture), clamp: true }); materials.push({ name: 'leaves', pbrMetallicRoughness: { baseColorTexture: { index: 1 }, metallicFactor: 0, roughnessFactor: 0.8 }, alphaMode: 'MASK', alphaCutoff: 0.42, doubleSided: true }); parts.push({ mesh: L.leaves, material: 1 }); }
      const instances = { translation: inst.flatMap((q) => [q.x, q.y, q.z]), rotation: inst.flatMap((q) => [0, Math.sin(q.yaw / 2), 0, Math.cos(q.yaw / 2)]), scale: inst.flatMap((q) => [q.scale, q.scale, q.scale]) };
      write(o.glb, writeGlb({ scenes: [{ name: 'forest', nodes: [{ name: 'FOREST', parts, instances }] }], materials, images, asset: { extras: { tool: 'treeforge/1', instances: inst.length } } }));
    }
    console.log(`${inst.length} instances, spacing ${spacing} m`);
    return inst.length === Number(o.count || 100) ? 0 : 1;
  }
  throw new Error('Commands: tree, forest, list');
}
if (process.argv[1] && pathToFileURL(resolve(process.argv[1])).href === import.meta.url) {
  try { process.exitCode = main(); } catch (e) { console.error(e.message); process.exitCode = 3; }
}

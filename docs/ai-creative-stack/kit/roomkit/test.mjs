// Test for roomkit: node kit/roomkit/test.mjs
// Builds a ground-truth L-shaped room, plants spec errors, checks the GLB with an independent parser and in
// Three's GLTFLoader, measures the geometry back, renders reference images from 3 named cameras, and checks that a
// perturbed copy scores clearly worse, that the identical model scores near perfect, and that the hottest heatmap
// region sits on the perturbation. Also imports a synthetic house-capture/5 file. Writes out/result.json.
import { spawnSync } from 'node:child_process';
import { mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { launch, evaluate, open, serve } from '../../fixtures/lib/cdp.mjs';
import { validateSpec, buildRoom, writeGLB, readGLB, measureGLB, triangulate, signedArea, decodePNG, encodePNG, decodeIds, pointInPolygon } from './roomkit.mjs';
import { importHouseCapture } from './capture.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
const OUT = join(HERE, 'out');
rmSync(OUT, { recursive: true, force: true });
mkdirSync(join(OUT, 'fixtures'), { recursive: true });
const clone = (o) => JSON.parse(JSON.stringify(o));
const checks = [];
const check = (name, ok, detail = '') => { checks.push({ name, ok: !!ok, detail: String(detail) }); console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail !== '' ? '  -- ' + detail : ''}`); };
const tool = (...a) => { const r = spawnSync(process.execPath, ['roomkit.mjs', ...a], { cwd: HERE, encoding: 'utf8' }); if (r.stdout.trim()) console.log(r.stdout.trim()); if (r.stderr.trim()) console.log(r.stderr.trim()); return r; };
const metrics = {};

// ---------------------------------------------------------------- ground truth: L-shaped room, 2.6 m ceiling
const GT = {
  format: 'roomkit/1', name: 'fixture-l-room',
  floor: [[0, 0], [6, 0], [6, 3], [3.5, 3], [3.5, 5], [0, 5]],
  ceilingHeight: 2.6, wallThickness: 0.12,
  openings: [
    { id: 'door', type: 'door', wall: 5, offset: 2.6, width: 0.9, height: 2.1 },
    { id: 'win-south', type: 'window', wall: 0, offset: 1.5, width: 1.6, height: 1.2, sill: 0.9 },
    { id: 'win-north', type: 'window', wall: 4, offset: 1.0, width: 1.2, height: 1.1, sill: 1.0 },
  ],
  objects: [
    { id: 'table', kind: 'box', size: [1.6, 0.75, 0.9], position: [3.4, 0, 1.4], rotation: 15, material: 'oak' },
    { id: 'shelf', kind: 'box', size: [1.2, 1.8, 0.35], position: [0.18, 0, 4.0], rotation: 90, material: 'walnut' },
    { id: 'lamp', kind: 'cylinder', radius: 0.18, height: 1.5, position: [5.5, 0, 2.5], material: 'brass' },
    { id: 'sofa', kind: 'extrude', footprint: [[0, 0], [1.8, 0], [1.8, 0.8], [0.8, 0.8], [0.8, 1.6], [0, 1.6]], height: 0.8, position: [1.0, 0, 3.2], material: 'fabric' },
  ],
  materials: {
    paint: { color: '#e4dfd5', roughness: 0.9 }, boards: { color: '#9c7b55', roughness: 0.7 }, plaster: { color: '#f2f0eb', roughness: 0.95 },
    oak: { color: '#b5875a', roughness: 0.6 }, walnut: { color: '#5b3f2c', roughness: 0.6 }, brass: { color: '#b89a52', roughness: 0.4 }, fabric: { color: '#4f6d7a', roughness: 1 },
  },
  surfaces: { floor: 'boards', walls: 'paint', ceiling: 'plaster' },
  cameras: {
    east: { position: [0.6, 1.5, 1.6], target: [6, 1.2, 1.4], fov: 60, size: [480, 320] },
    north: { position: [5.4, 1.6, 1.0], target: [1.5, 1.2, 4.6], fov: 60, size: [480, 320] },
    overview: { position: [5.7, 2.4, 0.3], target: [2.0, 0.4, 3.0], fov: 65, size: [480, 320] },
  },
};
const WALL_LENGTHS = [6, 3, 2.5, 2, 3.5, 5];
writeFileSync(join(OUT, 'fixtures', 'room.json'), JSON.stringify(GT, null, 2));
// Perturbed copy: wall 1 moved 20 cm outward (x = 6 -> 6.2), window win-north shifted 30 cm along its wall.
const PERT = clone(GT);
PERT.name = 'fixture-l-room-perturbed';
PERT.floor[1] = [6.2, 0]; PERT.floor[2] = [6.2, 3];
PERT.openings[2].offset = 1.3;
writeFileSync(join(OUT, 'fixtures', 'room-perturbed.json'), JSON.stringify(PERT, null, 2));
// Control copy: the same two changes at 1 mm, below what a tape measure resolves. Its score drop is the noise floor
// (rasterisation and antialiasing flips) that a real discrepancy has to clear.
const CTRL = clone(GT);
CTRL.name = 'fixture-l-room-control';
CTRL.floor[1] = [6.001, 0]; CTRL.floor[2] = [6.001, 3];
CTRL.openings[2].offset = 1.001;
writeFileSync(join(OUT, 'fixtures', 'room-control.json'), JSON.stringify(CTRL, null, 2));

// Independent GLB parser for the checks (does not share code with roomkit's reader).
function parseGLB(buf) {
  const res = { problems: [] };
  const bad = (m) => res.problems.push(m);
  if (buf.readUInt32LE(0) !== 0x46546c67) bad('magic'); if (buf.readUInt32LE(4) !== 2) bad('version'); if (buf.readUInt32LE(8) !== buf.length) bad('length');
  const jl = buf.readUInt32LE(12); if (buf.readUInt32LE(16) !== 0x4e4f534a) bad('first chunk is not JSON'); if (jl % 4) bad('JSON chunk not 4-aligned');
  res.json = JSON.parse(buf.subarray(20, 20 + jl).toString('utf8'));
  const bo = 20 + jl, bl = buf.readUInt32LE(bo); if (buf.readUInt32LE(bo + 4) !== 0x004e4942) bad('second chunk is not BIN'); if (bl % 4) bad('BIN chunk not 4-aligned');
  if (bo + 8 + bl !== buf.length) bad('chunks do not fill the file');
  res.bin = buf.subarray(bo + 8, bo + 8 + bl);
  if (res.json.buffers[0].byteLength > bl) bad('buffer longer than BIN chunk');
  const J = res.json, size = { 5126: 4, 5125: 4, 5123: 2 }, n = { VEC3: 3, SCALAR: 1 };
  res.read = (ai) => {
    const a = J.accessors[ai], v = J.bufferViews[a.bufferView], es = size[a.componentType] * n[a.type];
    if (v.byteOffset + v.byteLength > bl) bad(`view ${a.bufferView} outside BIN`);
    if (a.count * es > v.byteLength) bad(`accessor ${ai} count ${a.count} does not fit its view`);
    if (v.byteOffset % size[a.componentType]) bad(`view ${a.bufferView} misaligned`);
    const out = [];
    for (let k = 0; k < a.count * n[a.type]; k++) { const o = v.byteOffset + k * size[a.componentType]; out.push(a.componentType === 5126 ? res.bin.readFloatLE(o) : a.componentType === 5125 ? res.bin.readUInt32LE(o) : res.bin.readUInt16LE(o)); }
    return out;
  };
  return res;
}

try {
  // ---------------------------------------------------------------- unit checks
  const comb = [[0, 0], [5, 0], [5, 3], [4, 3], [4, 1], [3, 1], [3, 3], [2, 3], [2, 1], [1, 1], [1, 3], [0, 3]];
  for (const poly of [comb, comb.slice().reverse(), GT.floor]) {
    const tris = triangulate(poly), area = tris.reduce((s, [a, b, c]) => s + Math.abs((poly[b][0] - poly[a][0]) * (poly[c][1] - poly[a][1]) - (poly[c][0] - poly[a][0]) * (poly[b][1] - poly[a][1])) / 2, 0);
    check(`ear clipping: ${poly.length}-gon gives ${poly.length - 2} triangles with the shoelace area`, tris.length === poly.length - 2 && Math.abs(area - Math.abs(signedArea(poly))) < 1e-9, `${tris.length} triangles, ${area.toFixed(6)} m² vs ${Math.abs(signedArea(poly)).toFixed(6)}`);
  }
  const img = { width: 7, height: 5, data: Uint8Array.from({ length: 140 }, (_, i) => (i * 37 + (i >> 3)) & 255) };
  const back = decodePNG(encodePNG(img));
  check('PNG encode and decode round trip is exact', back.width === 7 && back.height === 5 && Buffer.compare(Buffer.from(back.data), Buffer.from(img.data)) === 0);

  // ---------------------------------------------------------------- validation with planted errors
  const v0 = validateSpec(GT);
  check('ground-truth spec is valid', v0.ok && v0.errors.length === 0, v0.errors.map((e) => e.message).join('; ') || `${v0.warnings.length} warnings`);
  const planted = [
    ['self-intersecting floor (bow tie)', (s) => { s.floor = [[0, 0], [4, 0], [0, 3], [4, 3]]; s.openings = []; s.objects = []; s.cameras = {}; }, 'floor-self-intersects'],
    ['opening past the wall end', (s) => { s.openings[2].offset = 2.6; }, 'opening-outside-wall'],
    ['object through a wall', (s) => { s.objects[0].position = [5.8, 0, 1.4]; }, 'object-through-wall'],
    ['overlapping openings', (s) => { s.openings.push({ id: 'win-extra', type: 'window', wall: 0, offset: 2.5, width: 1.0, height: 1.0, sill: 1.0 }); }, 'openings-overlap'],
    ['floating object', (s) => { s.objects[2].position = [5.5, 0.4, 2.5]; }, 'object-floating'],
    ['window above the ceiling', (s) => { s.openings[1].sill = 1.6; }, 'opening-outside-wall'],
  ];
  for (const [label, mutate, code] of planted) {
    const s = clone(GT); mutate(s); const v = validateSpec(s);
    const hit = v.errors.find((e) => e.code === code);
    check(`validation catches ${label}`, !v.ok && hit && v.errors.every((e) => e.code === code), hit ? hit.message : v.errors.map((e) => e.code).join(','));
  }
  const shelfOnTable = clone(GT); shelfOnTable.objects.push({ id: 'vase', kind: 'cylinder', radius: 0.08, height: 0.3, position: [3.4, 0.75, 1.4] });
  check('an object resting on another object is not floating', validateSpec(shelfOnTable).ok);
  const cli = tool('validate', 'out/fixtures/room.json');
  check('CLI validate exits 0 on the ground truth', cli.status === 0);

  // ---------------------------------------------------------------- build and GLB checks
  const b = tool('build', 'out/fixtures/room.json', '--out', 'out/gt');
  check('CLI build exits 0', b.status === 0, b.status);
  const glbBuf = readFileSync(join(OUT, 'gt', 'room.glb'));
  const G = parseGLB(glbBuf);
  let tris = 0, verts = 0, accOk = true, boundsOk = true, mmOk = true, unitN = true, meshNodes = 0; const accProblems = [];
  const lo = [-0.12 - 1e-6, -1e-6, -0.12 - 1e-6], hi = [6.12 + 1e-6, 2.6 + 1e-6, 5.12 + 1e-6];
  for (const m of G.json.meshes) for (const p of m.primitives) {
    const pos = G.read(p.attributes.POSITION), nrm = G.read(p.attributes.NORMAL), idx = G.read(p.indices), pa = G.json.accessors[p.attributes.POSITION];
    if (pos.length !== nrm.length) { accOk = false; accProblems.push(`${m.name}: normal count`); }
    if (idx.length % 3 || Math.max(...idx) >= pos.length / 3) { accOk = false; accProblems.push(`${m.name}: indices`); }
    for (let k = 0; k < pos.length; k++) if (pos[k] < lo[k % 3] || pos[k] > hi[k % 3]) boundsOk = false;
    for (let c = 0; c < 3; c++) { const vals = pos.filter((_, k) => k % 3 === c); if (Math.min(...vals) !== pa.min[c] || Math.max(...vals) !== pa.max[c]) mmOk = false; }
    for (let k = 0; k < nrm.length; k += 3) if (Math.abs(Math.hypot(nrm[k], nrm[k + 1], nrm[k + 2]) - 1) > 1e-5) unitN = false;
    tris += idx.length / 3; verts += pos.length / 3;
  }
  meshNodes = G.json.nodes.filter((nd) => nd.mesh !== undefined).length;
  check('GLB structure: header, JSON and BIN chunks, views inside the buffer', G.problems.length === 0, G.problems.join('; ') || `${glbBuf.length} bytes`);
  check('GLB accessors: position and normal counts match, indices in range', accOk && G.problems.length === 0, accProblems.join('; ') || `${G.json.accessors.length} accessors, ${verts} vertices, ${tris} triangles`);
  check('GLB POSITION min and max match the data', mmOk);
  check('GLB bounds sit within the room (floor outline plus wall thickness, floor to ceiling)', boundsOk);
  check('GLB normals are unit length', unitN);
  check('GLB has 6 walls, 3 openings, 4 objects, floor, ceiling and 3 cameras', G.json.nodes.filter((nd) => /^wall_\d+$/.test(nd.name)).length === 6 && G.json.nodes.filter((nd) => nd.name.startsWith('opening_')).length === 3 &&
    G.json.nodes.filter((nd) => nd.name.startsWith('object_')).length === 4 && G.json.cameras?.length === 3 && ['floor', 'ceiling'].every((nm) => G.json.nodes.some((nd) => nd.name === nm)));
  // Floor area recomputed by the test itself from the floor triangles.
  const fm = G.json.meshes[G.json.nodes.find((nd) => nd.name === 'floor').mesh].primitives[0], fp = G.read(fm.attributes.POSITION), fi = G.read(fm.indices), fn = G.read(fm.attributes.NORMAL);
  let fa = 0; for (let k = 0; k < fi.length; k += 3) { const [a, bb, c] = [fi[k], fi[k + 1], fi[k + 2]].map((i) => [fp[3 * i], fp[3 * i + 2]]); fa += Math.abs((bb[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (bb[1] - a[1])) / 2; }
  let windUp = true; for (let k = 0; k < fi.length; k += 3) { const [a, bb, c] = [fi[k], fi[k + 1], fi[k + 2]].map((i) => [fp[3 * i], fp[3 * i + 1], fp[3 * i + 2]]); const u = [bb[0] - a[0], bb[1] - a[1], bb[2] - a[2]], w = [c[0] - a[0], c[1] - a[1], c[2] - a[2]]; if (u[2] * w[0] - u[0] * w[2] <= 0) windUp = false; }
  check('floor triangles (test\'s own sum) cover 25 m² within 0.001 m²', Math.abs(fa - 25) <= 0.001, `${fa.toFixed(6)} m²`);
  check('floor triangles wind counter-clockwise seen from above and normals point up', windUp && fn.every((v, k) => k % 3 !== 1 || v === 1));

  // ---------------------------------------------------------------- measurement from the geometry
  const M = JSON.parse(readFileSync(join(OUT, 'gt', 'measure.json'), 'utf8'));
  metrics.measure = { area: M.floor.area, perimeter: M.floor.perimeter, maxAbsDelta: M.maxAbsDelta, compared: M.compared };
  check('measured floor area 25 m² within 0.001', Math.abs(M.floor.area - 25) <= 0.001, M.floor.area);
  check('measured perimeter 22 m within 1 mm', Math.abs(M.floor.perimeter - 22) <= 0.001, M.floor.perimeter);
  check('measured wall lengths match 6, 3, 2.5, 2, 3.5, 5 m within 1 mm', M.walls.length === 6 && M.walls.every((w, i) => Math.abs(w.length - WALL_LENGTHS[i]) <= 0.001), M.walls.map((w) => w.length).join(', '));
  const want = Object.fromEntries(GT.openings.map((o) => [o.id, { ...o, sill: o.sill ?? 0 }]));
  const opOk = M.openings.length === 3 && M.openings.every((o) => { const s = want[o.id]; return s && o.wall === s.wall && ['offset', 'width', 'height', 'sill'].every((f) => Math.abs(o[f] - s[f]) <= 0.001); });
  check('measured opening offsets, widths, heights and sills match within 1 mm', opOk, M.openings.map((o) => `${o.id}: ${o.offset}+${o.width} x ${o.height} @ ${o.sill}`).join('; '));
  const boxA = (o) => o.size[0] * o.size[2];
  const objOk = M.objects.length === 4 && Math.abs(M.objects.find((o) => o.id === 'table').footprintArea - boxA(GT.objects[0])) <= 0.001 && Math.abs(M.objects.find((o) => o.id === 'shelf').footprintArea - boxA(GT.objects[1])) <= 0.001 &&
    Math.abs(M.objects.find((o) => o.id === 'sofa').footprintArea - 2.08) <= 0.001 && GT.objects.every((g) => { const m = M.objects.find((o) => o.id === g.id); return Math.abs(m.centreX - (g.kind === 'extrude' ? m.centreX : g.position[0])) <= 0.001 && Math.abs(m.centreZ - (g.kind === 'extrude' ? m.centreZ : g.position[2])) <= 0.001 && Math.abs(m.bottom) <= 0.001; });
  check('measured object footprints and centres match within 1 mm (0.001 m²)', objOk, M.objects.map((o) => `${o.id} ${o.footprintArea} m² at (${o.centreX}, ${o.centreZ})`).join('; '));
  check('every measured value is within tolerance of the spec', M.pass === true && M.withinTolerance === M.compared, `${M.withinTolerance}/${M.compared}, largest difference ${M.maxAbsDelta}`);
  // Orientation normalisation: the same room with the floor listed clockwise.
  const CW = clone(GT); CW.floor = GT.floor.slice().reverse();
  const n = GT.floor.length; CW.openings = GT.openings.map((o) => ({ ...o, wall: (n - 2 - o.wall + n) % n, offset: WALL_LENGTHS[o.wall] - o.offset - o.width }));
  const cwRep = measureGLB(writeGLB(buildRoom(CW)), CW);
  const cwCentres = cwRep.openings.map((o) => o.centre.join(',')).sort().join(' | '), gtCentres = M.openings.map((o) => o.centre.join(',')).sort().join(' | ');
  const inward = cwRep.walls.every((w) => { const mid = [(w.start[0] + w.end[0]) / 2 + w.inwardNormal[0] * 0.01, (w.start[1] + w.end[1]) / 2 + w.inwardNormal[1] * 0.01]; return pointInPolygon(mid, GT.floor); });
  check('clockwise floor builds the same room: area, opening positions, inward wall normals', Math.abs(cwRep.floor.area - 25) <= 0.001 && cwCentres === gtCentres && inward && cwRep.pass, `${cwRep.floor.area} m²; ${cwRep.withinTolerance}/${cwRep.compared} within tolerance`);

  // ---------------------------------------------------------------- viewer in Chrome: GLTFLoader, plan labels
  const server = await serve(join(OUT, 'gt'));
  const cdp = await launch(undefined, { width: 960, height: 640 });
  metrics.chrome = cdp.version;
  try {
    const base = `http://127.0.0.1:${server.address().port}/viewer.html`;
    await open(cdp, base, 'window.__ready === true || !!window.__error');
    const R = await evaluate(cdp, 'JSON.stringify({ e: window.__error || null, r: window.__room })').then(JSON.parse);
    check('Three GLTFLoader loads the GLB in Chrome (dollhouse view)', !R.e && R.r.meshes === meshNodes && R.r.triangles === tris && R.r.gltfCameras === 3, R.e || `${R.r.meshes} meshes, ${R.r.triangles} triangles, ${R.r.gltfCameras} cameras`);
    writeFileSync(join(OUT, 'gt', 'dollhouse.png'), Buffer.from(await evaluate(cdp, 'window.__png()'), 'base64'));
    await open(cdp, base + '?mode=plan', 'window.__ready === true || !!window.__error');
    const P = await evaluate(cdp, 'JSON.stringify(window.__room.labels)').then(JSON.parse);
    check('plan view shows 9 dimension labels (6 walls, 3 openings) inside the view', P.length === 9 && P.every((l) => l.x > 0 && l.x < 960 && l.y > 0 && l.y < 640) && P.some((l) => l.text === '6.00 m') && P.some((l) => l.text === 'door 0.90'), P.map((l) => l.text).join(', '));
    writeFileSync(join(OUT, 'gt', 'plan.png'), Buffer.from(await evaluate(cdp, 'window.__png()'), 'base64'));
    await open(cdp, base + '?mode=walk', 'window.__ready === true || !!window.__error');
    check('walk view renders', (await evaluate(cdp, 'window.__room.mode')) === 'walk');
  } finally { await cdp.close(); server.close(); }

  // ---------------------------------------------------------------- reference images and the matched-camera loop
  const rr = tool('render', 'out/fixtures/room.json', '--out', 'out/gt');
  const refs = join(OUT, 'gt', 'renders'), cams = Object.keys(GT.cameras);
  const refImgs = Object.fromEntries(cams.map((c) => [c, decodePNG(readFileSync(join(refs, `${c}.png`)))]));
  const sd = (im) => { let s = 0, s2 = 0; const N = im.width * im.height; for (let i = 0; i < N; i++) { const g = im.data[4 * i + 1]; s += g; s2 += g * g; } return Math.sqrt(s2 / N - (s / N) ** 2); };
  check('3 reference images rendered at 480x320 from the ground truth, not blank', rr.status === 0 && cams.every((c) => refImgs[c].width === 480 && refImgs[c].height === 320 && sd(refImgs[c]) > 10), cams.map((c) => `${c} sd ${sd(refImgs[c]).toFixed(1)}`).join(', '));
  const cg = tool('compare', 'out/fixtures/room.json', '--refs', 'out/gt/renders', '--out', 'out/compare-gt');
  const cp = tool('compare', 'out/fixtures/room-perturbed.json', '--refs', 'out/gt/renders', '--out', 'out/compare-perturbed');
  const cc = tool('compare', 'out/fixtures/room-control.json', '--refs', 'out/gt/renders', '--out', 'out/compare-control');
  check('CLI compare runs for the identical, the 1 mm control and the perturbed model', cg.status === 0 && cp.status === 0 && cc.status === 0);
  const RG = JSON.parse(readFileSync(join(OUT, 'compare-gt', 'compare.json'), 'utf8')), RP = JSON.parse(readFileSync(join(OUT, 'compare-perturbed', 'compare.json'), 'utf8'));
  const RC = JSON.parse(readFileSync(join(OUT, 'compare-control', 'compare.json'), 'utf8'));
  metrics.compare = {};
  for (const c of cams) metrics.compare[c] = { identical: RG.cameras[c].scores, control1mm: RC.cameras[c].scores, perturbed: RP.cameras[c].scores };
  check('identical model scores near perfect at every camera (SSIM >= 0.999, edge F1 >= 0.999, chamfer <= 0.05 px)', cams.every((c) => { const s = RG.cameras[c].scores; return s.ssim >= 0.999 && s.edgeF1 >= 0.999 && s.chamferPx <= 0.05; }),
    cams.map((c) => `${c}: SSIM ${RG.cameras[c].scores.ssim}, F1 ${RG.cameras[c].scores.edgeF1}, chamfer ${RG.cameras[c].scores.chamferPx}`).join('; '));
  // Where the perturbation is: pixels whose element differs between the ground-truth and perturbed ID passes.
  const lab = (dir, c) => decodeIds(decodePNG(readFileSync(join(OUT, dir, 'renders', `${c}.ids.png`))), JSON.parse(readFileSync(join(OUT, dir, 'renders', `${c}.ids.json`), 'utf8')));
  metrics.heat = {};
  for (const c of cams) {
    const A = lab('compare-gt', c), B = lab('compare-perturbed', c), W = 480, H = 320;
    const mask = new Uint8Array(W * H); let mc = 0; for (let i = 0; i < W * H; i++) if (A[i] !== B[i]) { mask[i] = 1; mc++; }
    const frac = mc / (W * H), changed = [...new Set(A.map((a, i) => (a !== B[i] ? `${a}>${B[i]}` : null)).filter(Boolean))].slice(0, 6);
    const s0 = RG.cameras[c].scores, s1 = RP.cameras[c].scores, sc = RC.cameras[c].scores;
    // Clearly worse: every score moves at least 5 times as far as the 1 mm control moves it, and by a floor of
    // 0.01 agreement, 0.02 edge F1, 0.002 SSIM and 0.1 px chamfer.
    const drop = (k, s) => (k === 'chamferPx' ? s[k] - s0[k] : s0[k] - s[k]);
    const floors = { agreement: 0.01, edgeF1: 0.02, ssim: 0.002, chamferPx: 0.1 };
    const worse = Object.entries(floors).every(([k, f]) => drop(k, s1) >= Math.max(f, 5 * drop(k, sc)));
    check(`camera ${c}: perturbed model scores clearly worse than the identical one and the 1 mm control`, frac > 0.002 && worse,
      `perturbation covers ${(100 * frac).toFixed(1)}% of the view; agreement ${s0.agreement} / ${sc.agreement} / ${s1.agreement}, edge F1 ${s0.edgeF1} / ${sc.edgeF1} / ${s1.edgeF1}, SSIM ${s0.ssim} / ${sc.ssim} / ${s1.ssim}, chamfer ${s0.chamferPx} / ${sc.chamferPx} / ${s1.chamferPx} px (identical / 1 mm / perturbed)`);
    const rg = RP.cameras[c].regions[0];
    let inside = 0, area = 0; const [x0, y0, x1, y1] = rg.box;
    for (const [r, cc] of rg.cells) { const cb = RP.cameras[c].cells.find((q) => q.row === r && q.col === cc).box; for (let y = cb[1]; y < cb[3]; y++) for (let x = cb[0]; x < cb[2]; x++) { area++; inside += mask[y * W + x]; } }
    const peak = RP.cameras[c].cells.reduce((a, q) => (q.score > a.score ? q : a)); let peakIn = 0; for (let y = peak.box[1]; y < peak.box[3]; y++) for (let x = peak.box[0]; x < peak.box[2]; x++) peakIn += mask[y * W + x];
    const share = inside / area, lift = share / frac;
    metrics.heat[c] = { maskShare: +frac.toFixed(4), hottestRegion: rg.box, regionMaskShare: +share.toFixed(3), lift: +lift.toFixed(1), peakCellMaskPx: peakIn, elements: rg.elements, changed };
    const named = (rg.elements || []).map((e) => e.name), culprits = ['wall 1', 'wall 4', 'opening win-north'];
    check(`camera ${c}: hottest region's element list names a perturbed element`, named.some((e) => culprits.includes(e)), named.join(', '));
    check(`camera ${c}: hottest heatmap region overlaps the perturbation`, share >= 0.05 && lift >= 2 && peakIn > 0, `region (${x0},${y0})-(${x1},${y1}) is ${(100 * share).toFixed(1)}% perturbed pixels vs ${(100 * frac).toFixed(1)}% image-wide (${lift.toFixed(1)}x); hottest cell holds ${peakIn} perturbed px; elements there: ${(rg.elements || []).map((e) => e.name).join(', ')}`);
  }
  const hm = decodePNG(readFileSync(join(OUT, 'compare-perturbed', 'heatmaps', 'east.png')));
  check('heatmap PNG decodes at 960x320 (edges and heat side by side)', hm.width === 960 && hm.height === 320);
  const meanAgree = (R) => cams.reduce((s, c) => s + R.cameras[c].scores.agreement, 0) / cams.length;
  check('mean agreement over the 3 cameras drops clearly for the perturbed model', meanAgree(RP) <= meanAgree(RG) - 0.03, `${meanAgree(RG).toFixed(3)} -> ${meanAgree(RP).toFixed(3)}`);

  // ---------------------------------------------------------------- importer on a synthetic house-capture/5 session
  const cap = join(OUT, 'fixtures', 'capture-session');
  mkdirSync(join(cap, 'rooms'), { recursive: true }); mkdirSync(join(cap, 'photos'), { recursive: true });
  const yaw = (25 * Math.PI) / 180, FY = -1.35, T0 = [10, 0, -4]; // session frame: rotated 25 degrees, floor 1.35 m below the origin
  const toS = ([x, y, z]) => [T0[0] + x * Math.cos(yaw) + z * Math.sin(yaw), y + FY, T0[2] - x * Math.sin(yaw) + z * Math.cos(yaw)];
  const dirS = ([x, y, z]) => [x * Math.cos(yaw) + z * Math.sin(yaw), y, -x * Math.sin(yaw) + z * Math.cos(yaw)];
  const mat = (xh, yh, zh, t) => [...xh, 0, ...yh, 0, ...zh, 0, ...t, 1]; // column-major
  const flipWalls = new Set([1, 4]);
  const walls = GT.floor.map((p, i) => {
    const q = GT.floor[(i + 1) % n], L = Math.hypot(q[0] - p[0], q[1] - p[1]); let d = [(q[0] - p[0]) / L, 0, (q[1] - p[1]) / L];
    if (flipWalls.has(i)) d = d.map((v) => -v); // RoomPlan does not promise a wall direction
    const c = [(p[0] + q[0]) / 2, 1.3, (p[1] + q[1]) / 2];
    return { identifier: `W${i}`, category: { wall: {} }, confidence: { high: {} }, dimensions: [L, 2.6, 0], transform: mat(dirS(d), [0, 1, 0], dirS([-d[2], 0, d[0]]), toS(c)), parentIdentifier: null, completedEdges: [], polygonCorners: [], story: 0 };
  });
  const wallPt = (o, u, v) => { const p = GT.floor[o.wall], q = GT.floor[(o.wall + 1) % n], L = WALL_LENGTHS[o.wall]; return [p[0] + ((q[0] - p[0]) * u) / L, v, p[1] + ((q[1] - p[1]) * u) / L]; };
  const opEl = (o, k) => { const s = o.sill ?? 0, c = wallPt(o, o.offset + o.width / 2, s + o.height / 2), w = walls[o.wall]; return { identifier: `O${k}`, category: o.type === 'door' ? { door: { isOpen: false } } : { window: {} }, confidence: { high: {} }, dimensions: [o.width, o.height, 0], transform: [...w.transform.slice(0, 12), ...toS(c), 1], parentIdentifier: `W${o.wall}` }; };
  const boxEl = (o, cat) => { const t = (o.rotation * Math.PI) / 180, xh = [Math.cos(t), 0, -Math.sin(t)]; return { identifier: o.id, category: { [cat]: {} }, confidence: { medium: {} }, dimensions: o.size, transform: mat(dirS(xh), [0, 1, 0], dirS([Math.sin(t), 0, Math.cos(t)]), toS([o.position[0], o.size[1] / 2, o.position[2]])) }; };
  const structure = { version: 2, walls, doors: GT.openings.filter((o) => o.type === 'door').map(opEl), windows: GT.openings.filter((o) => o.type === 'window').map((o, k) => opEl(o, k + 10)), openings: [],
    floors: [{ identifier: 'F0', category: { floor: {} }, dimensions: [6, 5, 0], transform: mat([1, 0, 0], [0, 0, -1], [0, 1, 0], toS([3, 0, 2.5])) }], objects: [boxEl(GT.objects[0], 'table'), boxEl(GT.objects[1], 'storage')], sections: [] };
  writeFileSync(join(cap, 'manifest.json'), JSON.stringify({ format: 'house-capture/5', rooms: [{ index: 0 }] }));
  writeFileSync(join(cap, 'rooms', 'room-0.json'), JSON.stringify(structure));
  const ec = GT.cameras.east, fwd = (() => { const d = [ec.target[0] - ec.position[0], ec.target[1] - ec.position[1], ec.target[2] - ec.position[2]], l = Math.hypot(...d); return d.map((v) => v / l); })();
  const zc = dirS(fwd.map((v) => -v)), xc = (() => { const x = [zc[2], 0, -zc[0]], l = Math.hypot(...x); return x.map((v) => v / l); })(), yc = [zc[1] * xc[2] - zc[2] * xc[1], zc[2] * xc[0] - zc[0] * xc[2], zc[0] * xc[1] - zc[1] * xc[0]];
  writeFileSync(join(cap, 'photos', 'photos.json'), JSON.stringify([{ filename: '0001.jpg', room: 0, transform: mat(xc, yc, zc, toS(ec.position)), intrinsics: [1400, 0, 0, 0, 1400, 0, 960, 720, 1], width: 1920, height: 1440 }]));
  const imp = importHouseCapture(cap);
  writeFileSync(join(OUT, 'fixtures', 'imported-room.json'), JSON.stringify(imp.spec, null, 2));
  const iv = validateSpec(imp.spec), irep = iv.ok ? measureGLB(writeGLB(buildRoom(imp.spec)), imp.spec) : null;
  const iLens = irep ? irep.walls.map((w) => w.length).sort((a, b) => a - b) : [], gLens = WALL_LENGTHS.slice().sort((a, b) => a - b);
  const iOps = irep ? irep.openings.map((o) => `${o.width.toFixed(3)}x${o.height.toFixed(3)}@${o.sill.toFixed(3)}`).sort().join(' ') : '', gOps = GT.openings.map((o) => `${o.width.toFixed(3)}x${o.height.toFixed(3)}@${(o.sill ?? 0).toFixed(3)}`).sort().join(' ');
  const iDoor = imp.spec.openings.find((o) => o.type === 'door'), iDoorWall = imp.spec.floor[iDoor.wall], doorOffOk = Math.abs(iDoor.offset - 2.6) < 0.001 || Math.abs(iDoor.offset - (5 - 2.6 - 0.9)) < 0.001;
  const icam = Object.values(imp.spec.cameras)[0];
  check('importer: synthetic house-capture/5 session becomes a valid spec with the same room', iv.ok && Math.abs(irep.floor.area - 25) <= 0.001 && iLens.every((l, i) => Math.abs(l - gLens[i]) <= 0.001) && iOps === gOps && doorOffOk && imp.spec.objects.length === 2 && Math.abs(imp.spec.ceilingHeight - 2.6) < 1e-6,
    iv.ok ? `area ${irep.floor.area} m², walls ${iLens.join('/')}, openings ${iOps}, door wall starts at (${iDoorWall})` : iv.errors.map((e) => e.message).join('; '));
  const tableI = imp.spec.objects.find((o) => o.id.startsWith('table'));
  check('importer: object boxes, floor height and photo pose map back to room coordinates', tableI && Math.abs(tableI.position[1]) < 1e-6 && Math.abs(tableI.size[0] - 1.6) < 1e-6 && icam && Math.abs(icam.position[1] - 1.5) < 1e-3 && Math.abs(icam.fov - (2 * Math.atan(960 / 1400) * 180) / Math.PI) < 1e-3 && icam.size[0] === 480 && icam.size[1] === 640,
    `table bottom ${tableI?.position[1]}, camera height ${icam?.position[1]}, fov ${icam?.fov}, size ${icam?.size}`);
} catch (e) {
  check('run without error', false, e.stack);
}

const size = (d) => readdirSync(d, { withFileTypes: true }).reduce((s, e) => s + (e.isDirectory() ? size(join(d, e.name)) : statSync(join(d, e.name)).size), 0);
const outBytes = size(OUT);
check('out/ stays under 4 MB', outBytes < 4e6, `${(outBytes / 1e6).toFixed(2)} MB`);
const pass = checks.length > 0 && checks.every((c) => c.ok);
writeFileSync(join(OUT, 'result.json'), JSON.stringify({ tool: 'roomkit', pass, checks, metrics, outBytes }, null, 2));
console.log(`\n${pass ? 'PASS' : 'FAIL'}: ${checks.filter((c) => c.ok).length}/${checks.length} checks`);
process.exit(pass ? 0 : 1);

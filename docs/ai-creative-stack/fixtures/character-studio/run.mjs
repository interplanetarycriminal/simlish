#!/usr/bin/env node
// character-studio: build the character with five roles, then check every handoff, the runtime and the film.
//
//   node run.mjs                build (six packages through kit/workledger), then all checks -> out/result.json
//   node run.mjs --film         also render the teaser (kit/framecap) and the Cycles hero still first
//   node run.mjs --skip-build   use the handoffs that are already there
//   node run.mjs --keep         keep the .blend files and out/tmp
//
// Node 22+, Python 3.10+, Blender 5.x, Chrome, FFmpeg. CPU and software WebGL only. Exit 0 only when every check passes.
import { execFileSync, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { copyFileSync, cpSync, existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { tmpdir, cpus, platform } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { serve, launch, evaluate, screenshot } from '../lib/cdp.mjs';
import { readGlb, writeGlb, channel, nodeNamed } from './checks/glbpatch.mjs';
import * as Logic from './checks/logic.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
process.chdir(HERE);
const flag = (f) => process.argv.includes(f);
const TMP = 'out/tmp';
mkdirSync(TMP, { recursive: true });
const J = (p) => JSON.parse(readFileSync(p, 'utf8'));
const save = (p, d) => writeFileSync(p, JSON.stringify(d, null, 1) + '\n');
const sha = (p) => createHash('sha256').update(readFileSync(p)).digest('hex');
const PY = process.env.PYTHON || 'python';
const py = (args, opt = {}) => spawnSync(PY, args, { encoding: 'utf8', timeout: 900000, maxBuffer: 1 << 26, ...opt });
const checks = [], measured = {};
const add = (name, pass, detail) => { checks.push({ name, status: pass === null ? 'UNKNOWN' : pass ? 'PASS' : 'FAIL', pass: pass === true, detail }); console.log((pass === null ? 'UNKNOWN ' : pass ? 'PASS    ' : 'FAIL    ') + name + (pass === true ? '' : '  ' + JSON.stringify(detail).slice(0, 2500))); };
const TOL = { socket_m: 0.001, thrust_dot: 0.9999, bone_m: 0.001, loop_pos_m: 0.0001, loop_vel_mps: 0.2, contact_m: 0.004, slide_m: 0.002, clearance_m: 0.004 };
const LEDGER = '../../kit/workledger/workledger.py', FRAMECAP = '../../kit/framecap/framecap.mjs';

// ------------------------------------------------------------------ build through the governed runner
let ledgerFile = null;
if (!flag('--skip-build') || !existsSync('handoff/animator/anim.blend')) {
  const prevGlb = existsSync('out/skerry.glb') ? sha('out/skerry.glb') : null;
  py(['roles/packages.py']);
  const plan = JSON.parse(py([LEDGER, 'check', 'character-work-packages.json']).stdout || '{}');
  add('packages: plan is valid and serialized', plan.problems?.length === 0 && plan.waves?.length === 6, plan);
  const dir = mkdtempSync(join(tmpdir(), 'character-studio-'));
  ledgerFile = join(dir, 'execution-ledger.jsonl');
  const r = py([LEDGER, 'run', 'character-work-packages.json', '--root', '.', '--ledger', ledgerFile]);
  const run = JSON.parse(r.stdout || '{}');
  copyFileSync(ledgerFile, 'out/execution-ledger.jsonl');
  add('packages: all six run inside their write scope and pass their gate', r.status === 0 && Object.values(run.status || {}).every((s) => s === 'done') && run.stats.scope_deviations === 0, { status: run.status, stats: run.stats, err: r.stderr?.slice(-300) });
  py(['roles/packages.py', '--status', 'out/execution-ledger.jsonl']);
  if (prevGlb) add('packages: rebuilt GLB is byte-identical to the previous build', prevGlb === sha('out/skerry.glb'), { previous: prevGlb.slice(0, 12), now: sha('out/skerry.glb').slice(0, 12) });
}
const bible = J('bible.json'), man = J('vfx-event-manifest.json'), anim = J('handoff/animator/handoff.json'), ref = J('handoff/export/reference.json'), exp = J('handoff/export/handoff.json'), rig = J('handoff/rigger/handoff.json');
const BUD = bible.budget;
const DUR = Object.fromEntries(Object.entries(anim.actions).map(([k, v]) => [k, v.frames / (anim.frame_rate.num / anim.frame_rate.den)]));
const fps = anim.frame_rate.num / anim.frame_rate.den;

// Packages really are scoped: a rogue animator that also edits the modeler's handoff is stopped, and its dependents are blocked.
{
  const root = mkdtempSync(join(tmpdir(), 'character-studio-rogue-'));
  for (const d of ['handoff', 'roles', 'web']) cpSync(d, join(root, d), { recursive: true });
  mkdirSync(join(root, 'out'), { recursive: true });
  for (const f of ['bible.json', 'vfx-event-manifest.json', 'index.html', 'film.html', 'out/skerry.glb']) copyFileSync(f, join(root, f));
  const pk = J('character-work-packages.json');
  const noop = `${PY} -c "pass"`;
  for (const p of pk.packages) p.command = p.id === 'VFX' || p.id === 'BIND' ? p.command : noop;
  const clean = join(root, 'plan.json'), rogue = join(root, 'rogue.json');
  save(clean, pk);
  const bad = structuredClone(pk);
  bad.packages.find((p) => p.id === 'ANIM').command = `${PY} -c "import pathlib; p=pathlib.Path('handoff/modeler/handoff.json'); p.write_text(p.read_text()+' ')"`;
  save(rogue, bad);
  const runIt = (f) => { const d = mkdtempSync(join(tmpdir(), 'cs-led-')); return JSON.parse(py([LEDGER, 'run', f, '--root', root, '--ledger', join(d, 'l.jsonl')]).stdout || '{}'); };
  const a = runIt(clean), b = runIt(rogue);
  add('planted: animator writing the modeler scope is stopped (clean copy runs)', Object.values(a.status || {}).every((s) => s === 'done') && b.status?.ANIM === 'scope_deviation' && ['EXPORT', 'VFX', 'BIND'].every((k) => b.status[k] === 'blocked'), { clean: a.status, rogue: b.status });
  // A stale handoff: one byte of model.blend changes, so the model gate and the rig gate must refuse it.
  const g = (w) => py(['roles/gate.py', w], { cwd: root }).status;
  copyFileSync('handoff/modeler/handoff.json', join(root, 'handoff/modeler/handoff.json'));
  const before = g('model');
  const f = join(root, 'handoff/modeler/model.blend'), buf = readFileSync(f);
  buf[buf.length >> 1] ^= 1;
  writeFileSync(f, buf);
  add('planted: a changed model.blend no longer matches its handoff', before === 0 && g('model') === 1, { before, after: g('model') });
  rmSync(root, { recursive: true, force: true });
}

// ------------------------------------------------------------------ contracts
{
  const script = `
import json, sys
try:
    import jsonschema
except ImportError:
    print(json.dumps(None)); sys.exit()
C = '../../registry/contracts/'
L = lambda p: json.load(open(p, encoding='utf-8'))
V = lambda s, d: [e.message[:160] for e in jsonschema.Draft202012Validator(L(C + s)).iter_errors(d)][:5]
out = {'vfx': V('vfx-event-manifest.schema.json', L('vfx-event-manifest.json')), 'packages': V('work-packages.schema.json', L('character-work-packages.json'))}
out['ledger'] = [m for line in open('out/execution-ledger.jsonl', encoding='utf-8') for m in V('execution-ledger.schema.json', json.loads(line))]
out['entries'] = sum(1 for _ in open('out/execution-ledger.jsonl', encoding='utf-8'))
bad = L('vfx-event-manifest.json'); bad['events'][0]['lifecycle'] = 'forever'
out['planted'] = len(V('vfx-event-manifest.schema.json', bad))
print(json.dumps(out))`;
  const r = py(['-c', script]);
  const o = JSON.parse(r.stdout.trim() || 'null'), why = r.stderr.trim().slice(-200) || 'jsonschema is not installed';
  add('contracts: event manifest, packages and ledger match the registry schemas', o ? o.vfx.length + o.packages.length + o.ledger.length === 0 && o.entries === 6 : null, o || why);
  add('planted: an unknown lifecycle breaks the event schema', o ? o.planted > 0 : null, o?.planted ?? why);
}

// ------------------------------------------------------------------ Blender side
const blender = (args) => py(['roles/blender.py', ...args]);
const reimport = (glb, out) => { blender(['checks/reimport.py', '--', glb, out]); return existsSync(out) ? J(out) : null; };
{
  const r = reimport('out/skerry.glb', `${TMP}/reimport.json`);
  add('blender: GLB re-imports with the same bones, parents, actions, durations and sockets', r?.pass === true, r);
  measured.reimport = r;
  const g = readGlb('out/skerry.glb');
  g.json.animations.find((a) => a.name === 'landing').name = 'land';
  nodeNamed(g, 'forearm_L').name = 'forearm_left';
  writeGlb(`${TMP}/renamed.glb`, g);
  const b = reimport(`${TMP}/renamed.glb`, `${TMP}/reimport-bad.json`);
  add('planted: a renamed clip and bone fail the re-import check', b && b.checks.same_actions === false && b.checks.same_bones === false, b?.checks);
}
{
  const run = (extra, out) => { blender(['checks/clearance.py', '--', 'handoff/animator/anim.blend', out, '--tolerance', String(TOL.clearance_m), ...extra]); return existsSync(out) ? J(out) : null; };
  const c = run(['--step', '4'], `${TMP}/clearance.json`);
  measured.clearance = c && { max_depth_m: c.max_depth_m, pairs: c.pairs, poses: c.poses, named_poses_m: c.named_poses_m, touching_within_tolerance: c.pairs_touching_within_tolerance, calibration: c.calibration };
  add('armor: no interpenetration beyond 4 mm in bind, test poses and every fourth frame', !!c && c.pairs_over_tolerance.length === 0, c && { max: c.max_depth_m, over: c.pairs_over_tolerance });
  add('armor: depth measure is right on boxes with a known 10 mm overlap and a known gap', !!c && Math.abs(c.calibration.overlap_10mm_measured - 0.010) < 0.0005 && c.calibration.gap_measured === 0, c?.calibration);
  const d = run(['--step', '96', '--defect', 'shoulder_bell_L:-0.03,0,0'], `${TMP}/clearance-bad.json`);
  add('planted: a shoulder bell moved 3 cm into the chest is caught', !!d && d.pairs_over_tolerance.some((x) => x.pair.includes('shoulder_bell_L') && x.depth_m > 0.01), d?.pairs_over_tolerance?.slice(0, 2));
}

// ------------------------------------------------------------------ logic, no browser
{
  const t = Logic.tableCheck(Logic.M.transition);
  add('machine: every state and input does what the contract table says', t.pass, t);
  const s = Logic.simCheck(man, DUR);
  measured.session = { path: s.path, rejected: s.rejected, events: s.session_events, fuzz: s.fuzz };
  add('machine: a played session reaches every state and rejects every invalid input', s.reaches_every_state && s.expected_path && s.rejects_invalid && s.off_pad_reason, s);
  add('machine: 60 random sessions never leave the legal transitions', s.fuzz_ok, s.fuzz);
  add('machine: replay and out-of-order seek rebuild the same state from the input log', s.replay_same && s.seek_same && s.seek_back_to_end, { replay: s.replay_same, seek: s.seek_same, back: s.seek_back_to_end });
  const e = Logic.scheduleCheck(Logic.M.eventsBetween, man, DUR);
  add('events: each fires exactly once per action (per cycle in the loop) under 138 clock cuts', e.pass && s.events_exactly_once, { ...e, session: s.events_exactly_once });
  const p = Logic.planted(man, DUR);
  for (const [k, v] of Object.entries(p)) add(`planted: ${k.replaceAll('_', ' ')} is caught`, v, v);
}

// ------------------------------------------------------------------ runtime in headless Chrome
const server = await serve(HERE);
const BASE = `http://127.0.0.1:${server.address().port}`;
const CHROME_ARGS = ['--disable-threaded-animation'];
async function page(path, size = {}) {
  const cdp = await launch(undefined, { ...size, args: CHROME_ARGS });
  await cdp.send('Page.enable');
  await cdp.send('Page.addScriptToEvaluateOnNewDocument', { source: "window.__err=[];addEventListener('error',e=>__err.push(e.message));addEventListener('unhandledrejection',e=>__err.push(String(e.reason)));const ce=console.error;console.error=(...a)=>{__err.push(a.map(String).join(' ').slice(0,400));ce(...a)};" });
  await cdp.send('Page.navigate', { url: `${BASE}/${path}` });
  for (let i = 0; i < 600; i++) { if (await evaluate(cdp, 'window.__ready === true').catch(() => false)) return cdp; await new Promise((r) => setTimeout(r, 100)); }
  const err = await evaluate(cdp, 'JSON.stringify(window.__err)').catch(() => '');
  await cdp.close();
  throw new Error(`page never became ready: ${path} ${err}`);
}
const MEASURE = `(async () => {
  const S = window.__studio, REF = await (await fetch('handoff/export/reference.json')).json(), out = {};
  const d = (a, b) => Math.hypot(a[0]-b[0], a[1]-b[1], a[2]-b[2]);
  let sock = 0, dot = 1, bone = 0, n = 0, where = '';
  for (const [a, rows] of Object.entries(REF.actions)) for (const row of rows) {
    const w = S.socketWorld(a, row.time); n++;
    for (const [k, v] of Object.entries(row.sockets)) { const q = w.sockets[k]; const e = q ? d(q.p, v.p) : 9; if (e > sock) { sock = e; where = a + '@' + row.frame + ' ' + k; } if (q && k.includes('thruster')) dot = Math.min(dot, q.thrust[0]*v.thrust[0]+q.thrust[1]*v.thrust[1]+q.thrust[2]*v.thrust[2]); }
    for (const [k, v] of Object.entries(row.bones)) bone = Math.max(bone, w.bones[k] ? d(w.bones[k], v) : 9);
  }
  out.sockets = { poses: n, worst_m: sock, worst_at: where, min_thrust_dot: dot, worst_bone_m: bone };
  out.clips = {};
  for (const [name, c] of Object.entries(S.ch.clips)) {
    const A = S.socketWorld(name, 0).bones; let moved = 0;
    for (let k = 1; k <= 8; k++) { const B = S.socketWorld(name, c.duration * k / 9).bones; for (const b in B) moved = Math.max(moved, d(A[b], B[b])); }
    out.clips[name] = { duration: c.duration, tracks: c.tracks.length, moved_m: moved };
  }
  const T = S.ch.clips.hover.duration, f = 1 / 24, P = (t) => S.socketWorld('hover', t).bones;
  const p0 = P(0), p1 = P(f), q1 = P(T), q0 = P(T - f); let pos = 0, vel = 0, vb = '';
  for (const b in p0) { pos = Math.max(pos, d(p0[b], q1[b])); if (!b.startsWith('vane')) { const dv = Math.hypot(...[0,1,2].map(i => ((p1[b][i]-p0[b][i]) - (q1[b][i]-q0[b][i])) / f)); if (dv > vel) { vel = dv; vb = b; } } }
  out.loop = { duration: T, worst_position_m: pos, worst_velocity_mps: vel, worst_velocity_bone: vb };
  const feet = (clip, t0, t1) => { let lo = 1, hi = -1, slide = 0; const ref = {};
    for (let t = t0; t <= t1 + 1e-9; t += 1 / 48) { const w = S.socketWorld(clip, t); for (const s of ['L', 'R']) { const y = S.lowestVertex('body_foot_' + s); lo = Math.min(lo, y); hi = Math.max(hi, y); const p = w.sockets['socket_contact_' + s].p; ref[s] ??= p; slide = Math.max(slide, Math.hypot(p[0]-ref[s][0], p[2]-ref[s][2])); } }
    return { lowest_m: lo, highest_lowest_m: hi, slide_m: slide }; };
  out.landing = feet('landing', ${anim.touchdown_frame / fps}, S.ch.clips.landing.duration);
  out.liftoff = feet('liftoff', 0, ${anim.contacts.liftoff.planted_frames[1] / fps});
  const t0 = ${anim.touchdown_frame / fps}; S.socketWorld('landing', t0 - 3 / 24); out.before_touch_m = S.lowestVertex('body_foot_L');
  return out;
})()`;
const gates = (m) => ({
  sockets: m.sockets.worst_m < TOL.socket_m && m.sockets.min_thrust_dot > TOL.thrust_dot && m.sockets.worst_bone_m < TOL.bone_m,
  clips: Object.keys(m.clips).length === 3 && Object.entries(m.clips).every(([k, c]) => Math.abs(c.duration - DUR[k]) < 1e-3 && c.tracks > 38 && c.moved_m > 0.05),
  loop: m.loop.worst_position_m < TOL.loop_pos_m && m.loop.worst_velocity_mps < TOL.loop_vel_mps,
  contact: Math.max(Math.abs(m.landing.lowest_m), Math.abs(m.landing.highest_lowest_m)) < TOL.contact_m && m.before_touch_m > 0.05,
  slide: m.landing.slide_m < TOL.slide_m,
  liftoff: Math.max(Math.abs(m.liftoff.lowest_m), Math.abs(m.liftoff.highest_lowest_m)) < TOL.contact_m && m.liftoff.slide_m < TOL.slide_m,
});

const shut = (c) => Promise.race([c.close(), new Promise((r) => setTimeout(r, 20000))]); // a busy machine can stall Chrome's exit
const cdp = await page('film.html');
try {
  const m = await evaluate(cdp, MEASURE), g = gates(m);
  measured.runtime = m;
  add('three: GLB loads and all three clips play with the animator\'s durations', g.clips, m.clips);
  add('three: socket and bone world positions match Blender within 1 mm at every sampled pose', g.sockets, m.sockets);
  add('three: hover loop closes in position and velocity', g.loop, m.loop);
  add('three: landing soles rest on the ground within 4 mm from touchdown to the end', g.contact, { ...m.landing, before_touch_m: m.before_touch_m });
  add('three: landing feet do not slide (2 mm)', g.slide, m.landing);
  add('three: lift-off feet stay planted until the heels roll', g.liftoff, m.liftoff);

  // Effects follow the manifest. Expected values are written from the manifest's curves.
  const fx = await evaluate(cdp, `(() => { const S = __studio, D = S.vfx.durations, at = (track, t) => { const T = S.eventTimes(S.manifest, track, D, t); return { plume: S.levelOf(T, 'plume', t), ember: S.levelOf(T, 'ember_seam', t) }; };
    const A = [{ action: 'grounded', start: -5 }, { action: 'liftoff', start: 0 }, { action: 'hover', start: 3 }, { action: 'landing', start: 12 }, { action: 'grounded', start: 15 }];
    const draw = (t) => { S.vfx.update(t, A, () => ({ x: 0, z: 0, h: 0, p: 0, r: 0 }), {}); return { total: S.vfx.stats.particles, dust: S.vfx.dust.k, sparks: S.vfx.sparks.k }; };
    let peak = 0; for (let t = 0; t < 16; t += 1 / 24) peak = Math.max(peak, draw(t).total);
    return { before: at(A, 0.3), ignited: at(A, 10/24 + 0.08), launch: at(A, 32/24 + 0.06), hover: at(A, 3 + 1), cut: at(A, 12 + 37/24 + 0.46), end: at(A, 15.5),
      dust: { before: draw(12 + 33/24 - 0.02).sparks * 0 + draw(12 + 33/24 - 0.02).dust, after: draw(12 + 33/24 + 0.2).dust, gone: draw(15.8).total }, peak }; })()`);
  measured.effects = fx;
  const near = (a, b) => Math.abs(a - b) < 1e-4; // manifest times carry six decimals
  add('effects: plume is off before ignite, starts, peaks at launch, loops in hover and ends after cutoff', near(fx.before.plume, 0) && near(fx.ignited.plume, 0.34) && near(fx.launch.plume, 1.0) && near(fx.hover.plume, 0.54) && near(fx.cut.plume, 0) && near(fx.end.plume, 0) && near(fx.end.ember, 0), fx);
  add('effects: touchdown plays dust and everything has died away later', fx.dust.after > 20 + fx.dust.before && fx.dust.gone === 0, fx.dust);
  add('effects: particles stay inside the budget through a full flight', fx.peak > 60 && fx.peak <= man.particle_budget_max, { peak: fx.peak, budget: man.particle_budget_max });

  // Budgets, measured with renderer.info.
  const only = await evaluate(cdp, `(() => { const S = __studio, R = S.renderer; __scene.seek(7.8); const vis = S.scene.children.map(c => c.visible), hid = [];
    S.scene.children.forEach(c => { if (c !== S.ch.actor) c.visible = false; }); S.ch.actor.traverse(o => { if (o.isMesh && o.material.blending === S.THREE.AdditiveBlending && o.visible) { o.visible = false; hid.push(o); } });
    const sh = R.shadowMap.enabled; R.shadowMap.enabled = false; R.setRenderTarget(null); R.render(S.scene, S.camera); const r = { calls: R.info.render.calls, triangles: R.info.render.triangles };
    R.shadowMap.enabled = sh; S.scene.children.forEach((c, i) => { c.visible = vis[i]; }); hid.forEach(o => { o.visible = true; }); return r; })()`);
  const scene = [];
  for (const t of [1.5, 3.9, 4.95, 7.8, 10.4, 13.9, 17.0]) { await evaluate(cdp, `__scene.seek(${t})`); scene.push({ t, ...(await evaluate(cdp, '__studio.info()')) }); }
  const peak = (k) => Math.max(...scene.map((s) => s[k]));
  measured.budget = { character: only, scene_peak: { draw_calls_with_shadows: peak('calls'), triangles_with_shadows: peak('triangles'), textures: peak('textures'), particles: peak('particles') }, glb_bytes: statSync('out/skerry.glb').size, texture_bytes: exp.census.texture_bytes_total, budget: BUD };
  const within = (b) => only.triangles <= b.triangles_max && only.calls <= b.draw_calls_character_max && peak('calls') <= b.scene_draw_calls_max && peak('triangles') <= b.scene_triangles_max && statSync('out/skerry.glb').size <= b.glb_bytes_max && exp.census.texture_bytes_total <= b.texture_bytes_max && exp.census.materials <= b.materials_max;
  add('budget: triangles, draw calls, textures and GLB bytes (renderer.info)', within(BUD), measured.budget);
  add('planted: the same measurement fails a budget cut in half', !within(Object.fromEntries(Object.entries(BUD).map(([k, v]) => [k, v / 2]))), 'half budget');
  add('planted: the same GLB fails when its draw budget is one below the measurement', !within({ ...BUD, draw_calls_character_max: only.calls - 1 }), only.calls);

  // Film determinism: in order, out of order, fresh browser, and a deep link.
  const T = [0.8, 3.7, 4.96, 6.9, 9.6, 12.2, 13.9, 17.2];
  const shot = async (c, t) => { await evaluate(c, `__scene.seek(${t})`); return { png: createHash('sha256').update(await screenshot(c)).digest('hex'), digest: await evaluate(c, '__scene.digest()') }; };
  const A = {}, B = {}, C = {};
  for (const t of T) A[t] = await shot(cdp, t);
  for (const t of [...T].reverse()) B[t] = await shot(cdp, t);
  const jitter = await evaluate(cdp, `(() => { const a = __scene.digest; __scene.seek(6.9); const x = a(); const add = __studio.ch.actor; __scene.seek(6.9); add.position.x += 0.002 * (0.5 + Math.random()); add.updateMatrixWorld(true); return x !== a(); })()`);
  const fresh = await page(`film.html#t=${T[2]}`);
  let link;
  try { link = await evaluate(fresh, '__scene.digest()'); for (const t of T) C[t] = await shot(fresh, t); } finally { await shut(fresh); }
  const same = (X, Y) => T.filter((t) => X[t].png !== Y[t].png || X[t].digest !== Y[t].digest);
  add('film: frames are byte-identical in order and out of order', same(A, B).length === 0, { differ: same(A, B) });
  add('film: frames are byte-identical in a fresh browser', same(A, C).length === 0, { differ: same(A, C) });
  // A reload decodes the GLB's textures in another order, so materials get other ids. Draw order must not follow them.
  const D = {}, ids = [];
  {
    const c = await page('film.html');
    const idOrder = () => evaluate(c, "Object.values(__studio.ch.materials).sort((a, b) => a.id - b.id).map((m) => m.name).join(' ')");
    try {
      ids.push(await idOrder());
      for (let k = 0; k < 2; k++) {
        await evaluate(c, 'window.__ready = false').catch(() => {});
        await c.send('Page.reload');
        for (let i = 0; i < 600; i++) { if (await evaluate(c, 'window.__ready === true').catch(() => false)) break; await new Promise((r) => setTimeout(r, 100)); }
        ids.push(await idOrder());
        D[k] = {};
        for (const t of T) D[k][t] = await shot(c, t);
      }
    } finally { await shut(c); }
  }
  add('film: frames are byte-identical after a reload, whatever order the textures decode in', same(A, D[0]).length === 0 && same(A, D[1]).length === 0, { first: same(A, D[0]), second: same(A, D[1]), material_orders_seen: new Set(ids).size });
  const reordered = await (async () => {
    await evaluate(cdp, '__studio.drawOrder(-1)');
    const out = {};
    for (const t of T) out[t] = await shot(cdp, t);
    await evaluate(cdp, '__studio.drawOrder(1)');
    return out;
  })();
  add('planted: the same meshes drawn in the reverse order change pixels and not the digest', T.some((t) => reordered[t].png !== A[t].png) && T.every((t) => reordered[t].digest === A[t].digest), { frames_changed: T.filter((t) => reordered[t].png !== A[t].png) });
  add('film: a #t= link opens on the same state digest', link === A[T[2]].digest, { link: link?.slice(0, 80) });
  add('planted: 2 mm of unseeded actor jitter changes the digest', jitter === true, jitter);
  const err = await evaluate(cdp, 'JSON.stringify(window.__err)');
  add('three: no page errors', err === '[]', err);

  // Cue list for the score and the shot manifest.
  const cues = await evaluate(cdp, `(() => { const S = __studio, D = S.vfx.durations, ev = [], pt = [], pv = [];
    for (const s of S.SHOTS) for (const x of S.eventTimes(S.manifest, s.track, D, s.t1)) if (x.at >= s.t0 - 1e-9 && x.at < s.t1) ev.push({ id: x.e.id, t: x.at, shot: s.id });
    for (let i = 0; i <= Math.ceil(__scene.duration * 50); i++) { const t = i / 50, s = S.SHOTS.find(q => t < q.t1) || S.SHOTS.at(-1); pt.push(t); pv.push(S.levelOf(S.eventTimes(S.manifest, s.track, D, t), 'plume', t)); }
    const T = (id) => ev.filter(e => e.id === id).map(e => e.t);
    return { duration: __scene.duration, events: ev, plume: { t: pt, v: pv }, shots: S.SHOTS.map(({ id, t0, t1, note, cues }) => ({ id, t0, t1, note, cues })), lens_ticks: S.FILM.LENS_TICKS, unfold: S.SHOTS.find(s => s.id === 'S2').t0 + 0.14,
      launches: T('liftoff.launch.plume'), touchdowns: T('landing.touchdown.dust_ring'), blinks: T('hover.blink.lens_blink').filter(t => t > 11), stows: T('landing.stow.lens'), answers: S.FILM.LIT_AT, tower: S.FILM.TOWER_AT, beats: __scene.beats }; })()`);
  save(`${TMP}/cues.json`, cues);
  measured.cues = { events: cues.events.length };
} finally { await shut(cdp); }

// Planted runtime defects: copies of the GLB, measured by the same code.
{
  const plant = async (name, fn) => { const g = readGlb('out/skerry.glb'); fn(g); writeGlb(`${TMP}/${name}.glb`, g); const c = await page(`film.html?glb=${TMP}/${name}.glb`); try { return await evaluate(c, MEASURE); } finally { await shut(c); } };
  const a = await plant('socket', (g) => { nodeNamed(g, 'socket_thruster_LR').translation[0] += 0.004; });
  add('planted: a thruster socket moved 4 mm is caught', !gates(a).sockets && gates(a).loop, a.sockets);
  const b = await plant('loop', (g) => { const { values } = channel(g, 'hover', 'root', 'translation'); values.f[values.acc.count * 3 - 2] += 0.01; });
  add('planted: a hover loop that ends 1 cm high is caught', !gates(b).loop && gates(b).contact, b.loop);
  const c = await plant('contact', (g) => { const { times, values } = channel(g, 'landing', 'root', 'translation'); for (let i = 0; i < values.acc.count; i++) if (times.f[i] >= anim.touchdown_frame / fps - 1e-4) values.f[i * 3 + 1] += 0.012; });
  add('planted: a landing that floats 12 mm is caught', !gates(c).contact, c.landing);
  const d = await plant('slide', (g) => { const { times, values } = channel(g, 'landing', 'root', 'translation'); for (let i = 0; i < values.acc.count; i++) if (times.f[i] > anim.touchdown_frame / fps) values.f[i * 3] += 0.02 * (times.f[i] - anim.touchdown_frame / fps); });
  add('planted: feet that drift 3 cm after touchdown are caught', !gates(d).slide && gates(d).contact, d.landing);
}

// The playable page, driven by real key events.
{
  const c = await page('index.html?hold', { width: 960, height: 540 });
  try {
    const key = async (k, code, down = true) => c.send('Input.dispatchKeyEvent', { type: down ? 'keyDown' : 'keyUp', key: k, code, windowsVirtualKeyCode: k === ' ' ? 32 : k.toUpperCase().charCodeAt(0) });
    const tap = async (k, code) => { await key(k, code); await key(k, code, false); };
    const go = (s) => evaluate(c, `(() => { const S = __studio.sim; S.advance(S.t + ${s}); __studio.drawSim(); return S.s.state; })()`);
    const raf = () => evaluate(c, 'new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))');
    const hud = async () => { await raf(); return evaluate(c, "({ state: document.getElementById('state').textContent, act: document.getElementById('act').textContent, off: document.getElementById('act').disabled, msg: document.getElementById('msg').textContent, lights: document.getElementById('lights').textContent })"); };
    const steps = [];
    steps.push(['start', await go(0.3), await hud()]);
    await tap(' ', 'Space'); steps.push(['lift', await go(1.0), await hud()]);
    await tap(' ', 'Space'); steps.push(['press during lift-off', await go(0.2), await hud()]);
    steps.push(['hover', await go(2.2), await hud()]);
    // Fly to each beacon with real keys, steering toward it one axis at a time.
    const fly = async (x, z) => { for (let i = 0; i < 60; i++) { const s = await evaluate(c, '({ x: __studio.sim.s.x, z: __studio.sim.s.z, yaw: 0.35 })'); const dx = x - s.x, dz = z - s.z; if (Math.hypot(dx, dz) < 2.2) break;
      const cy = Math.cos(0.35), sy = Math.sin(0.35), mx = dx * cy - dz * sy, mz = dx * sy + dz * cy; const keys = []; if (Math.abs(mx) > 0.6) keys.push(mx > 0 ? ['d', 'KeyD'] : ['a', 'KeyA']); if (Math.abs(mz) > 0.6) keys.push(mz > 0 ? ['s', 'KeyS'] : ['w', 'KeyW']);
      for (const k of keys) await key(...k); await evaluate(c, '(() => { const S = __studio.sim; S.advance(S.t + 0.35); })()'); for (const k of keys) await key(...k, false); await evaluate(c, '(() => { const S = __studio.sim; S.advance(S.t + 0.05); })()'); } };
    await fly(15, -13); steps.push(['beacon 1', await go(0.2), await hud()]);
    await tap(' ', 'Space'); steps.push(['land over water', await go(0.2), await hud()]);
    await fly(22, 4); await fly(13, 19); steps.push(['beacon 3', await go(0.2), await hud()]);
    await fly(0, 0); await go(0.8); await tap(' ', 'Space'); steps.push(['land', await go(0.5), await hud()]);
    writeFileSync(`${TMP}/play-landing.png`, await screenshot(c));
    steps.push(['down', await go(3.2), await hud()]);
    writeFileSync(`${TMP}/play-end.png`, await screenshot(c));
    const st = Object.fromEntries(steps.map(([k, s, h]) => [k, { ...h, hud: h.state, state: s }]));
    measured.play = st;
    add('play: keyboard lifts off, hovers, lights three beacons, refuses to land on water, returns and lands', st.start.state === 'grounded' && st.lift.state === 'liftoff' && st.lift.off === true && st['press during lift-off'].state === 'liftoff' && /Wait/.test(st['press during lift-off'].msg)
      && st.hover.state === 'hover' && st.hover.act === 'Land' && /1 of 3/.test(st['beacon 1'].lights) && st['land over water'].state === 'hover' && /No ground/.test(st['land over water'].msg) && /burning/.test(st['beacon 3'].lights) && st.land.state === 'landing' && st.down.state === 'grounded', st);
    const err = await evaluate(c, 'JSON.stringify(window.__err)');
    add('play: no page errors', err === '[]', err);
  } finally { await shut(c); }
}

// ------------------------------------------------------------------ film outputs
const run = (cmd, args) => execFileSync(cmd, args, { stdio: ['ignore', 'pipe', 'pipe'], maxBuffer: 1 << 28 }).toString();
if (flag('--film')) {
  const cues = J(`${TMP}/cues.json`);
  const t0 = Date.now();
  const s = py(['film/score.py', `${TMP}/cues.json`, `${TMP}/score.wav`]);
  console.log(s.stdout.trim());
  const scoreSeconds = (Date.now() - t0) / 1000;
  const fc = spawnSync(process.execPath, [FRAMECAP, 'film.html', '--duration', String(cues.duration), '--fps', String(fps), '--size', '1280x720', '--audio', `${TMP}/score.wav`, '--crf', '12', '--out', `${TMP}/master.mp4`], { encoding: 'utf8', maxBuffer: 1 << 26 });
  console.log(fc.stdout.slice(-600), fc.stderr.slice(-400));
  const rep = J(`${TMP}/master.mp4.report.json`);
  // Delivery encode: two passes at a fixed size target, so the committed file stays small. The picture keeps the master's
  // BT.709 and its tags; the sound is encoded once, from the score itself, so its peaks stay where the master put them.
  const vb = '690k', COLOR = ['-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv'];
  for (const pass of ['1', '2']) run('ffmpeg', ['-nostdin', '-hide_banner', '-loglevel', 'error', '-y', '-i', `${TMP}/master.mp4`, '-i', `${TMP}/score.wav`, '-map', '0:v:0', ...(pass === '2' ? ['-map', '1:a:0'] : []), '-c:v', 'libx264', '-preset', 'veryslow', '-profile:v', 'high', '-pix_fmt', 'yuv420p', ...COLOR, '-b:v', vb, '-pass', pass, '-passlogfile', `${TMP}/pass`, ...(pass === '1' ? ['-an', '-f', 'null', '-'] : ['-c:a', 'aac', '-b:a', '128k', '-t', String(cues.duration), '-movflags', '+faststart', 'out/teaser.mp4'])]);
  const hr = blender(['film/hero.py', '--', `${TMP}/hero.jpg`, '--samples', '128', '--frame', '27']);
  console.log(hr.stdout.trim().slice(0, 200));
  copyFileSync(`${TMP}/hero.jpg`, 'out/hero.jpg');
  const hero = J(`${TMP}/hero.json`);
  // Contact sheet from the delivered film.
  const times = [2.5, 3.75, 4.55, 4.96, 5.8, 7.5, 8.7, 10.7, 11.76, 13.0, 13.55, 17.2];
  const picks = times.map((t) => `eq(n\\,${Math.round(t * fps)})`).join('+');
  run('ffmpeg', ['-nostdin', '-hide_banner', '-loglevel', 'error', '-y', '-i', 'out/teaser.mp4', '-vf', `select='${picks}',scale=426:240,tile=3x4`, '-frames:v', '1', '-q:v', '4', 'out/contact-sheet.jpg']);
  save(`${TMP}/film.json`, { report: rep, hero, scoreSeconds, code: { capture_seconds: rep.captureSeconds, per_frame_seconds: +(rep.captureSeconds / rep.frames).toFixed(3) }, offline3d: { seconds: hero.seconds, per_frame_seconds: hero.seconds } });
}
if (existsSync(`${TMP}/film.json`)) { // write the shot render manifest from the render that just happened
  const F = J(`${TMP}/film.json`), cues = J(`${TMP}/cues.json`);
  const src = ['film.html', ...readdirSync('web').filter((f) => f.endsWith('.js')).map((f) => `web/${f}`)].sort();
  const rev = 'sha256:' + createHash('sha256').update(src.map((f) => `${f} ${sha(f)}`).join('\n')).digest('hex');
  const assets = [{ id: 'character', path: 'out/skerry.glb', sha256: sha('out/skerry.glb'), license_ref: 'original work' }, { id: 'vfx-events', path: 'vfx-event-manifest.json', sha256: sha('vfx-event-manifest.json'), license_ref: 'original work' }, { id: 'score', path: 'film/score.py', sha256: sha('film/score.py'), license_ref: 'original work, synthesized' }];
  const host = { platform: platform(), cpu: cpus()[0].model.trim(), threads: cpus().length, gpu: 'not used (software WebGL, Cycles CPU)' };
  const common = { schema_version: '1.0', rational_fps: anim.frame_rate, width: 1280, height: 720, assets, color_transform: 'linear scene, ACES-style curve and grade in web/post.js, sRGB out; H.264 yuv420p, BT.709 limited range and tagged', alpha_mode: 'none' };
  const chk = (n) => checks.find((c) => c.name.startsWith(n))?.status ?? 'UNKNOWN';
  const film = { name: 'framecap', version: F.report.chrome, build: null, clock: 'seek(t)' };
  const out = [{ kind: 'video', path: 'out/teaser.mp4', sha256: sha('out/teaser.mp4'), frame_count: F.report.frames }];
  const evidence = { command: 'node run.mjs --film', same_frame_twice: chk('film: frames are byte-identical in order'), after_later_frame: chk('film: frames are byte-identical in order'), fresh_browser: chk('film: frames are byte-identical in a fresh'), deep_link: chk('film: a #t='), host, capture_seconds: F.code.capture_seconds, per_frame_seconds: F.code.per_frame_seconds, stream: F.report.checks, evidence_files: ['out/result.json', 'out/contact-sheet.jpg'] };
  const seeds = man.effects.filter((e) => e.seed).map((e) => e.seed);
  const shots = cues.shots.map((s) => ({ ...common, shot_id: s.id, route: 'code', note: s.note, frame_start: Math.round(s.t0 * fps), frame_end: Math.round(s.t1 * fps), handles: [0, 0], renderer: film, scene_revision: rev, seed: seeds[0], seeds, cache_policy: 'none', outputs: out.map((o) => ({ ...o, frame_count: Math.round(s.t1 * fps) - Math.round(s.t0 * fps), film_frame_start: Math.round(s.t0 * fps) })), audio_cue_ids: s.cues, tolerance: { kind: 'byte', scope: 'same host, same browser build', value: null }, render_evidence: evidence }));
  const hero = { ...common, shot_id: 'HERO', route: 'offline3d', note: 'Cycles still, same source character and event levels', frame_start: F.hero.frame, frame_end: F.hero.frame + 1, handles: [0, 0], renderer: { name: 'Cycles', version: `Blender ${F.hero.blender}`, build: F.hero.build, clock: 'blender-frame' },
    scene_revision: `sha256:${createHash('sha256').update(`${sha('film/hero.py')} ${anim.blend_sha256}`).digest('hex')}`, assets: [{ id: 'character-source', path: anim.blend, sha256: anim.blend_sha256, license_ref: 'original work, rebuilt by run.mjs' }, assets[1]], seed: F.hero.seed, cache_policy: 'none', color_transform: `Blender ${F.hero.view}, sRGB JPEG`, outputs: [{ kind: 'still', path: 'out/hero.jpg', sha256: sha('out/hero.jpg'), frame_count: 1 }], audio_cue_ids: [], tolerance: { kind: 'psnr', scope: 'same host', value: null }, render_evidence: { command: 'python roles/blender.py film/hero.py', samples: F.hero.samples, denoiser: F.hero.denoiser, device: F.hero.device, seconds: F.hero.seconds, host, clip: F.hero.clip } };
  save('shot-render-manifest.json', { ...common, shot_id: 'FILM', route: 'code', note: 'The Ninth Light, 19.25 s teaser. shots[] holds one manifest per shot and the offline still.', frame_start: 0, frame_end: F.report.frames, renderer: film, scene_revision: rev, seed: seeds[0], seeds, cache_policy: 'none', outputs: out, audio_cue_ids: [...new Set(cues.shots.flatMap((s) => s.cues))], tolerance: { kind: 'byte', scope: 'same host, same browser build', value: null }, render_evidence: evidence,
    comparison: { question: 'Code-only shot against offline 3D, same character and event levels', code: { seconds_per_frame: F.code.per_frame_seconds, frames: F.report.frames }, offline3d: { seconds_per_frame: F.hero.seconds, frames: 1, samples: F.hero.samples }, note: 'One machine under shared load. A full offline film was not rendered.' }, shots: [...shots, hero] });
}
if (existsSync('out/teaser.mp4') && existsSync('shot-render-manifest.json')) {
  const p = JSON.parse(run('ffprobe', ['-v', 'error', '-count_frames', '-show_entries', 'stream=codec_type,codec_name,width,height,r_frame_rate,nb_read_frames,pix_fmt,color_range,color_space,color_transfer,color_primaries:format=duration,size', '-of', 'json', 'out/teaser.mp4']));
  const v = p.streams.find((s) => s.codec_type === 'video'), a = p.streams.find((s) => s.codec_type === 'audio'), size = Number(p.format.size);
  measured.teaser = { frames: +v.nb_read_frames, size: [v.width, v.height], fps: v.r_frame_rate, seconds: +p.format.duration, bytes: size, audio: a?.codec_name };
  add('teaser: 1280x720, 24 fps, 15 to 20 s, with sound, under 2.5 MB', v.width === 1280 && v.height === 720 && v.r_frame_rate === '24/1' && +v.nb_read_frames >= 360 && +v.nb_read_frames <= 480 && !!a && size < 2.5e6, measured.teaser);
  const meter = spawnSync('ffmpeg', ['-nostdin', '-hide_banner', '-nostats', '-i', 'out/teaser.mp4', '-map', '0:a:0', '-af', 'ebur128=peak=true', '-f', 'null', '-'], { encoding: 'utf8' }).stderr;
  const summary = meter.slice(meter.lastIndexOf('Summary:'));
  measured.teaser.loudness = { integrated_lufs: Number(summary.match(/I:\s+(-?[\d.]+) LUFS/)?.[1]), true_peak_dbtp: Number(summary.match(/True peak:\s+Peak:\s+(-?[\d.]+) dBFS/)?.[1]) };
  measured.teaser.color = { matrix: v.color_space, primaries: v.color_primaries, transfer: v.color_transfer, range: v.color_range };
  const okColor = (c) => c.matrix === 'bt709' && c.primaries === 'bt709' && c.transfer === 'bt709' && c.range === 'tv';
  const okLoud = (l) => Math.abs(l.integrated_lufs + 14) <= 1 && l.true_peak_dbtp <= -2;
  add('teaser: BT.709 and tagged, -14 LUFS within 1 and true peak at or under -2 dBTP after AAC', okColor(measured.teaser.color) && okLoud(measured.teaser.loudness), { ...measured.teaser.loudness, ...measured.teaser.color });
  const M = J('shot-render-manifest.json');
  add('teaser: manifest hashes match the files', M.outputs[0].sha256 === sha('out/teaser.mp4') && M.shots.at(-1).outputs[0].sha256 === sha('out/hero.jpg') && M.assets[0].sha256 === sha('out/skerry.glb'), { teaser: M.outputs[0].sha256.slice(0, 12) });
  const cover = M.shots.filter((s) => s.route === 'code').sort((x, y) => x.frame_start - y.frame_start);
  add('teaser: shots cover the film with no gap or overlap', cover[0].frame_start === 0 && cover.at(-1).frame_end === M.frame_end && cover.every((s, i) => i === 0 || s.frame_start === cover[i - 1].frame_end), cover.map((s) => [s.shot_id, s.frame_start, s.frame_end]));
  const r = py(['-c', `import json
try:
    import jsonschema
    S = json.load(open('../../registry/contracts/shot-render-manifest.schema.json', encoding='utf-8')); D = json.load(open('shot-render-manifest.json', encoding='utf-8'))
    V = jsonschema.Draft202012Validator(S); print(json.dumps([e.message[:120] for d in [D, *D['shots']] for e in V.iter_errors(d)][:5]))
except ImportError:
    print('null')`]);
  const o = JSON.parse(r.stdout || 'null');
  add('contracts: film manifest and every shot match the registry schema', o ? o.length === 0 : null, o ?? r.stderr?.slice(-200));
  const snd = JSON.parse(py(['checks/soundsync.py', 'out/teaser.mp4', `${TMP}/cues.json`]).stdout || 'null');
  measured.teaser.sound = snd;
  add('teaser: sound starts at the launch, touchdown, beacon and tower cues', snd?.pass === true, snd);
  add('planted: cues shifted half a second late find no onset', snd?.planted_half_second_late_passes === 0, snd?.planted_half_second_late_passes);
  // The delivered file is this film: decode three frames and compare with the page.
  const c = await page('film.html');
  try {
    const psnr = [];
    for (const t of [3.75, 8.0, 17.25]) {
      await evaluate(c, `__scene.seek(${t})`);
      writeFileSync(`${TMP}/cmp-page.png`, await screenshot(c));
      run('ffmpeg', ['-nostdin', '-hide_banner', '-loglevel', 'error', '-y', '-i', 'out/teaser.mp4', '-vf', `select=eq(n\\,${Math.round(t * fps)})`, '-frames:v', '1', `${TMP}/cmp-film.png`]);
      const q = spawnSync('ffmpeg', ['-nostdin', '-hide_banner', '-i', `${TMP}/cmp-page.png`, '-i', `${TMP}/cmp-film.png`, '-lavfi', 'psnr', '-f', 'null', '-'], { encoding: 'utf8' });
      psnr.push(+(q.stderr.match(/average:([\d.]+)/)?.[1] ?? 0));
    }
    measured.teaser.psnr_against_page_db = psnr;
    add('teaser: three decoded frames match the live film page (30 dB or better)', psnr.every((x) => x >= 30), psnr);
  } finally { await shut(c); }
} else add('teaser: rendered', null, 'run node run.mjs --film');
server.close();

// ------------------------------------------------------------------ result
const result = { tool: 'character-studio', pass: checks.every((c) => c.status === 'PASS'), counts: { pass: checks.filter((c) => c.status === 'PASS').length, fail: checks.filter((c) => c.status === 'FAIL').length, unknown: checks.filter((c) => c.status === 'UNKNOWN').length, planted: checks.filter((c) => c.name.startsWith('planted')).length }, tolerances: TOL, checks, measured };
const clean = JSON.parse(JSON.stringify(result, (k, v) => (typeof v === 'number' ? (Number.isFinite(v) ? Math.round(v * 1e6) / 1e6 : null) : v)));
save('out/result.json', clean);
if (!flag('--keep')) {
  for (const f of ['handoff/modeler/model.blend', 'handoff/rigger/rig.blend', 'handoff/animator/anim.blend']) rmSync(f, { force: true });
  rmSync(TMP, { recursive: true, force: true });
}
console.log(`${clean.pass ? 'PASS' : 'NOT PASS'}: ${clean.counts.pass} pass, ${clean.counts.fail} fail, ${clean.counts.unknown} unknown (${clean.counts.planted} planted defects)`);
process.exit(clean.pass ? 0 : 1);

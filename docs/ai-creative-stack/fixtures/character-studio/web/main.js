// One scene, two drivers: a live game (wall clock into a fixed-step Sim) and a film (seek(t)).
// Contract: docs/contracts/time-contract.md in this catalogue.
import * as THREE from 'three';
import { loadCharacter, placeActor } from './character.js';
import { World, WORLD, SEA_Y } from './world.js';
import { Vfx, levelOf, eventTimes } from './vfx.js';
import { Post } from './post.js';
import { Sim, STEP } from './machine.js';
import { filmState, DURATION, BEATS, SHOTS, LIT_AT, TOWER_AT, LENS_TICKS } from './film.js';

window.__ready = false;
const MODE = window.__MODE || 'play';
const params = new URLSearchParams(location.search);
const canvas = document.getElementById('c');
const fixed = MODE === 'film';
const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
renderer.toneMapping = THREE.NoToneMapping;
renderer.outputColorSpace = THREE.LinearSRGBColorSpace; // the post pass grades and encodes
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
renderer.setPixelRatio(fixed ? 1 : Math.min(devicePixelRatio, 1.5));
const size = () => (fixed ? [1280, 720] : [innerWidth, innerHeight]);
let [W, H] = size();
renderer.setSize(W, H, false);

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(35, W / H, 0.05, 900);
const [manifest, ch] = await Promise.all([fetch('vfx-event-manifest.json').then((r) => r.json()), loadCharacter(params.get('glb') || 'out/skerry.glb')]);
for (const m of Object.values(ch.materials)) if (m.clearcoat) { m.clearcoat = 0.5; m.clearcoatRoughness = 0.36; }
const world = new World(scene, renderer);
scene.add(ch.actor);
const vfx = new Vfx(scene, ch, manifest);
const post = new Post(renderer, W * renderer.getPixelRatio(), H * renderer.getPixelRatio());

// Tower beams for the last shot and the won game: two opposed cones.
const towerBeams = new THREE.Group();
for (const s of [1, -1]) {
  const m = new THREE.Mesh(vfx.beam.geometry, vfx.beam.material.clone());
  m.scale.set(1.5, 1.5, s * 1.5);
  m.position.z = s * 0.9;
  m.frustumCulled = false;
  m.renderOrder = 4;
  towerBeams.add(m);
}
towerBeams.position.set(WORLD.tower.x, 14.75, WORLD.tower.z);
scene.add(towerBeams);

// Draw order. Three.js sorts opaque objects by material id, and ids follow the order in which the GLB's textures happen to
// decode, which changes from load to load. Where two surfaces share a depth, the last one drawn wins, so a few edge pixels
// changed with every reload. Sort by name instead, which is the same on every load.
let drawSign = 1; // the checks draw once in reverse, to show that order is visible
{
  const rank = new Map(), all = [];
  scene.traverse((o) => { if (o.isMesh || o.isLine || o.isPoints) all.push([ch.root.getObjectById(o.id) ? `1 ${o.material.name} ${o.name}` : `0 ${String(all.length).padStart(5, '0')}`, o.id]); });
  all.sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0)).forEach(([, id], i) => rank.set(id, i));
  const key = (it) => drawSign * (rank.get(it.object.id) ?? 1e6);
  renderer.setOpaqueSort((a, b) => a.groupOrder - b.groupOrder || a.renderOrder - b.renderOrder || key(a) - key(b) || a.z - b.z || a.id - b.id);
  renderer.setTransparentSort((a, b) => a.groupOrder - b.groupOrder || a.renderOrder - b.renderOrder || b.z - a.z || key(a) - key(b));
}

const rootYAt = (track, q) => {
  let s = track[0];
  for (const x of track) if (x.start <= q + 1e-9) s = x;
  return ch.socketLocal('socket_ground', s.action, q - s.start + (s.offset || 0)).p.y;
};

/** Clip weights at time q on a track. A landing that interrupts the hover loop cross-fades from where the loop was. */
const BLEND = 0.28;
function weightsAt(track, q) {
  let i = 0;
  track.forEach((x, k) => { if (x.start <= q + 1e-9) i = k; });
  const s = track[i], local = q - s.start + (s.offset || 0);
  const D = ch.duration('hover'), wrap = (x) => x - Math.floor(x / D) * D;
  if (s.action === 'grounded') return [['landing', ch.duration('landing'), 1]];
  if (s.action === 'hover') return [['hover', wrap(local), 1]];
  const prev = track[i - 1];
  if (s.action === 'landing' && prev && prev.action === 'hover' && local < BLEND) {
    const k = THREE.MathUtils.smoothstep(local, 0, BLEND);
    return [['hover', wrap(q - prev.start), 1 - k], ['landing', local, k]];
  }
  return [[s.action, local, 1]];
}

/** Draw one state. Everything below depends only on its argument. */
let last = null;
function draw(st) {
  const { t, track, actorAt, actor } = st;
  placeActor(ch, actor);
  const weights = weightsAt(track, t);
  ch.pose(weights, st.idle || 0, t, st.act || null);
  const fx = vfx.update(t, track, actorAt, { beam: st.beam || 0, lensGain: st.lensGain ?? 1 });
  const up = fx.thr[0].p.clone().add(fx.thr[1].p).multiplyScalar(0.5), lo = fx.thr[2].p.clone().add(fx.thr[3].p).multiplyScalar(0.5);
  up.y -= 0.35;
  lo.y -= 0.30;
  [up, lo].forEach((p, i) => { const l = world.thr[i]; l.position.copy(p); l.intensity = 7.5 * fx.L.plume * fx.flick * (i ? 1 : 0.8); });
  const lens = ch.sockets.socket_lens;
  const lp = lens.getWorldPosition(new THREE.Vector3());
  const lf = new THREE.Vector3(0, 0, 1).applyQuaternion(lens.getWorldQuaternion(new THREE.Quaternion()));
  world.lensLight.position.copy(lp).addScaledVector(lf, 0.32);
  world.lensLight.intensity = 2.2 * fx.lens * fx.lens;
  const rootY = ch.sockets.socket_ground.getWorldPosition(new THREE.Vector3()).y;
  const focus = new THREE.Vector3(actor.x, rootY + 0.6, actor.z);
  const lamps = [{ p: lp.toArray(), c: fx.lens * 0.5 }, { p: lo.toArray(), c: fx.L.plume * 0.9 }];
  if (st.beam > 0.01) { // where the beam meets the water
    const k = lf.y < -0.01 ? Math.min(40, (SEA_Y - lp.y) / lf.y) : 32;
    const hit = lp.clone().addScaledVector(lf, k);
    lamps.push({ p: [hit.x, Math.max(hit.y, SEA_Y + 0.6), hit.z], c: 2.2 * st.beam });
  }
  world.update(t, { lit: st.lit, tower: st.tower || 0, focus, lamps, thrusters: fx.thr.map((q) => ({ p: q.p, level: q.level * fx.flick })) });
  towerBeams.visible = (st.towerBeam || 0) > 0.003;
  towerBeams.rotation.y = 0.75 + (t - 16.5) * 0.35;
  towerBeams.children.forEach((m) => { m.material.uniforms.uI.value = 0.55 * (st.towerBeam || 0); m.material.uniforms.uT.value = t; });
  const c = st.camera;
  camera.fov = c.fov;
  camera.aspect = W / H;
  camera.position.copy(c.pos);
  camera.up.set(0, 1, 0);
  camera.lookAt(c.tgt);
  if (c.roll) camera.rotateZ(c.roll);
  camera.updateProjectionMatrix();
  camera.updateMatrixWorld(true);
  scene.updateMatrixWorld();
  post.render(scene, camera, { t, exposure: st.exposure ?? 1.12, fade: st.fade ?? 1, grain: st.grain ?? 0.014 });
  last = { st, fx, weights, rootY };
  return last;
}

const info = () => ({ ...post.sceneInfo, geometries: renderer.info.memory.geometries, textures: renderer.info.memory.textures, particles: vfx.stats.particles, programs: renderer.info.programs.length });
const R = (v) => (typeof v === 'number' ? v.toFixed(5) : v.toArray().map((x) => x.toFixed(5)).join(','));
function digest() {
  const { st, fx, weights } = last;
  const tips = ['socket_thruster_UL', 'socket_thruster_LR', 'socket_lens', 'socket_contact_L'].map((n) => R(ch.sockets[n].getWorldPosition(new THREE.Vector3())));
  return [R(st.t), weights.map((w) => `${w[0]}:${w[1].toFixed(5)}:${w[2].toFixed(5)}`).join('+'), ...tips, R(camera.position), R(camera.fov),
    R(fx.L.plume), R(fx.L.lens), vfx.stats.particles, st.lit.map((x) => x.toFixed(4)).join('/'), R(st.tower || 0)].join('|');
}

// ------------------------------------------------------------------ film driver
function seekFilm(t) {
  const st = filmState(t, rootYAt);
  draw(st);
  const cap = document.getElementById('cap'), title = document.getElementById('title');
  if (cap) {
    const a = st.captions.find((c) => c.id === 'cap'), b = st.captions.find((c) => c.id === 'title');
    cap.style.opacity = a ? a.a.toFixed(4) : '0';
    title.style.opacity = b ? b.a.toFixed(4) : '0';
    title.style.letterSpacing = b ? `${(0.30 + 0.06 * (1 - b.a)).toFixed(4)}em` : '0.3em';
  }
  return true;
}

// ------------------------------------------------------------------ live driver
const sim = new Sim({ durations: vfx.durations, manifest, world: WORLD });
let yaw = 0.35;
function drawSim() {
  const s = sim.s, t = sim.t;
  const track = [{ action: 'grounded', start: -20 }, ...s.track];
  const y = rootYAt(track, t), k = 5.6, won = s.lit.every(Boolean), all = Math.max(...s.lit), inState = t - s.since * STEP;
  return draw({
    t, track, actorAt: (q) => sim.actorAt(q), actor: sim.actorAt(t), idle: s.state === 'grounded' ? Math.min(1, inState / 0.6) : 0,
    beam: s.state === 'hover' ? Math.min(1, inState / 0.8) * 0.9 : 0,
    lit: s.lit.map((q) => (q ? Math.min(1, (t - q) / 0.4) : 0)), tower: won ? Math.min(1, (t - all) / 1.2) : 0, towerBeam: won ? Math.min(1, Math.max(0, t - all - 0.6)) : 0,
    camera: { pos: new THREE.Vector3(s.x * 0.94 + Math.sin(yaw) * k, y * 0.75 + 1.55, s.z * 0.94 + Math.cos(yaw) * k), tgt: new THREE.Vector3(s.x, y + 1.05, s.z), fov: 42, roll: 0 },
  });
}

function wirePlay() {
  const el = (id) => document.getElementById(id);
  const keys = new Set(), msg = el('msg');
  let stick = { x: 0, z: 0 }, msgUntil = 0;
  const say = (m) => { msg.textContent = m; msg.style.opacity = 1; msgUntil = performance.now() + 1800; };
  const act = () => {
    const n = sim.log.length;
    sim.push(sim.s.state === 'hover' ? 'land' : 'lift');
    sim.step();
    const r = sim.log[n];
    if (r && !r.ok) say(r.reason === 'no ground below' ? 'No ground below. Fly back to the landing disc.' : 'Wait for the move to finish.');
  };
  const reset = () => { sim.inputs.length = 0; sim.reset(); };
  const sendStick = () => {
    const mx = (keys.has('arrowright') || keys.has('d') ? 1 : 0) - (keys.has('arrowleft') || keys.has('a') ? 1 : 0) + stick.x;
    const mz = (keys.has('arrowdown') || keys.has('s') ? 1 : 0) - (keys.has('arrowup') || keys.has('w') ? 1 : 0) + stick.z;
    const c = Math.cos(yaw), q = Math.sin(yaw), x = mx * c + mz * q, z = -mx * q + mz * c;
    if (Math.abs(x - sim.s.mx) > 1e-3 || Math.abs(z - sim.s.mz) > 1e-3) sim.push('move', { x, z });
  };
  addEventListener('keydown', (e) => {
    const k = e.key.toLowerCase();
    if (e.target.tagName === 'BUTTON' && (k === ' ' || k === 'enter')) return;
    if (k === ' ' || k === 'enter') { if (!e.repeat) act(); e.preventDefault(); }
    else if (k === 'r') reset();
    else if (k.startsWith('arrow') || ['w', 'a', 's', 'd'].includes(k)) { keys.add(k); e.preventDefault(); sendStick(); }
  });
  addEventListener('keyup', (e) => { keys.delete(e.key.toLowerCase()); sendStick(); });
  addEventListener('blur', () => { keys.clear(); sendStick(); });
  el('act').addEventListener('click', act);
  el('reset').addEventListener('click', reset);
  for (const b of document.querySelectorAll('[data-dir]')) {
    const [x, z] = b.dataset.dir.split(',').map(Number);
    const on = (e) => { e.preventDefault(); stick = { x, z }; sendStick(); }, off = () => { stick = { x: 0, z: 0 }; sendStick(); };
    b.addEventListener('pointerdown', on);
    b.addEventListener('pointerup', off);
    b.addEventListener('pointerleave', off);
  }
  let drag = null;
  canvas.addEventListener('pointerdown', (e) => { drag = e.clientX; });
  addEventListener('pointermove', (e) => { if (drag !== null) { yaw -= (e.clientX - drag) * 0.005; drag = e.clientX; } });
  addEventListener('pointerup', () => { drag = null; });
  addEventListener('resize', () => { [W, H] = size(); renderer.setSize(W, H, false); post.setSize(W * renderer.getPixelRatio(), H * renderer.getPixelRatio()); });
  const label = { grounded: 'On the rock', liftoff: 'Lifting off', hover: 'Hovering', landing: 'Landing' };
  let prev = performance.now(), hold = params.has('hold');
  window.__hold = (v) => { hold = v; };
  const frame = (now) => {
    const dt = Math.min(0.05, (now - prev) / 1000);
    prev = now;
    if (!hold) { sim.advance(sim.t + dt); drawSim(); }
    const s = sim.s;
    el('state').textContent = label[s.state];
    el('act').textContent = s.state === 'hover' ? 'Land' : 'Lift off';
    el('act').disabled = s.state === 'liftoff' || s.state === 'landing';
    el('lights').textContent = s.lit.every(Boolean) ? 'The Ninth Light is burning' : `${s.lit.filter(Boolean).length} of 3 beacons lit`;
    if (performance.now() > msgUntil) msg.style.opacity = 0;
    requestAnimationFrame(frame);
  };
  drawSim();
  requestAnimationFrame(frame);
}

// ------------------------------------------------------------------ surface used by the checks
window.__studio = {
  drawOrder(sign) { drawSign = sign; },
  THREE, ch, vfx, world, sim, manifest, renderer, post, camera, scene, info, digest, drawSim, filmState, rootYAt, weightsAt, levelOf, eventTimes, SHOTS, FILM: { LIT_AT, TOWER_AT, LENS_TICKS },
  socketWorld(action, time) {
    placeActor(ch, { x: 0, z: 0, h: 0, p: 0, r: 0 });
    ch.pose([[action, time, 1]]);
    const q = new THREE.Quaternion(), sockets = {}, bones = {};
    for (const [n, o] of Object.entries(ch.sockets)) sockets[n] = { p: o.getWorldPosition(new THREE.Vector3()).toArray(), thrust: new THREE.Vector3(0, -1, 0).applyQuaternion(o.getWorldQuaternion(q)).toArray() };
    for (const [n, b] of Object.entries(ch.bones)) bones[n] = b.getWorldPosition(new THREE.Vector3()).toArray();
    return { sockets, bones };
  },
  lowestVertex(nodeName) {
    const o = ch.root.getObjectByName(nodeName), v = new THREE.Vector3();
    let y = Infinity;
    o.traverse((m) => { if (m.isMesh) { const p = m.geometry.attributes.position; for (let i = 0; i < p.count; i++) y = Math.min(y, v.fromBufferAttribute(p, i).applyMatrix4(m.matrixWorld).y); } });
    return y;
  },
};
if (fixed) {
  window.__scene = { duration: DURATION, beats: BEATS, seek: seekFilm, setTime: seekFilm, setBeat: (n) => seekFilm(BEATS[n].t), digest };
  seekFilm(Number(new URLSearchParams(location.hash.slice(1)).get('t') || 0));
} else if (document.getElementById('act')) wirePlay();
window.__ready = true;

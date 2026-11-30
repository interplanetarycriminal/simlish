// The playable hill. game.mjs holds the rules; this file draws them, reads input and plays quiet sound.
import { THREE, enu, clamp, mix, smooth, ease, spring, col } from './kit.js';
import { loadManifest, buildWorld } from './world.js';
import { Post } from './post.js';
import { makeGame, DT, digestState } from './game.mjs';
import { shellBoxes } from './plan.mjs';
import { strength } from '../../../kit/treeforge/lib/wind.mjs';

const $ = (id) => document.getElementById(id), V = (x, y, z) => new THREE.Vector3(x, y, z);
const query = new URLSearchParams(location.search), calm = matchMedia('(prefers-reduced-motion: reduce)');
const coarse = matchMedia('(pointer: coarse)').matches, small = Math.min(innerWidth, innerHeight) < 520;
const quality = query.get('quality') || (coarse || small ? 'low' : 'high');
const canvas = $('c'), r = new THREE.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFShadowMap; r.autoClear = false; r.localClippingEnabled = true;
const ratio = () => Math.min(devicePixelRatio || 1, quality === 'low' ? 1.25 : 1.5), size = () => [Math.max(2, Math.round(innerWidth * ratio())), Math.max(2, Math.round(innerHeight * ratio()))];
const [w0, h0] = size(); r.setSize(w0, h0, false);
const { manifest, text } = await loadManifest();
const world = buildWorld(manifest, { quality }), game = makeGame(manifest);
const post = new Post(r, w0, h0, { ao: quality !== 'low', dof: quality !== 'low', samples: quality === 'low' ? 2 : 4 });
const camera = new THREE.PerspectiveCamera(38, w0 / h0, 0.08, 600);
let state = game.initial(), mode = 'walk', lifted = false;

// ------------------------------------------------------------------ the dollhouse cut
const plane = new THREE.Plane(V(0, -1, 0), 9), CUT = 1.34;
const cutMats = new Set(); for (const root of [world.house.shell, ...['thread-shelf', 'stove', 'armchair', 'pendant'].map((id) => world.objects.get(id))]) root.traverse((o) => { if (o.isMesh) cutMats.add(o.material); });
for (const m of cutMats) { m.clippingPlanes = [plane]; m.clipShadows = false; }
const cap = new THREE.Group(); cap.name = 'cut-cap'; { const mat = new THREE.MeshStandardMaterial({ color: col(manifest.palette.cream).multiplyScalar(0.62), roughness: 1, side: THREE.DoubleSide }); for (const b of shellBoxes(world.room)) { if (b.tag !== 'wall' || b.lo[2] > CUT || b.hi[2] < CUT) continue; const m = new THREE.Mesh(new THREE.PlaneGeometry(b.hi[0] - b.lo[0], b.hi[1] - b.lo[1]).rotateX(-Math.PI / 2), mat); m.position.copy(enu((b.lo[0] + b.hi[0]) / 2, (b.lo[1] + b.hi[1]) / 2, CUT - 0.003)); m.receiveShadow = true; cap.add(m); } } world.scene.add(cap);

// ------------------------------------------------------------------ input
const keys = new Set(), pad = { x: 0, y: 0 }, look = { az: state.visitor.yaw + Math.PI, el: 0.10, zoom: 1, orbitAz: manifest.cameras[0].orbit.start_deg * Math.PI / 180, orbitEl: 0.30, orbitZoom: 1 };
const MOVE = { w: [0, 1], arrowup: [0, 1], s: [0, -1], arrowdown: [0, -1], a: [-1, 0], arrowleft: [-1, 0], d: [1, 0], arrowright: [1, 0] };
const typing = (e) => e.target instanceof HTMLElement && /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName);
addEventListener('keydown', (e) => {
  if (typing(e) || e.ctrlKey || e.metaKey || e.altKey) return; const k = e.key.toLowerCase(), onButton = e.target instanceof HTMLButtonElement;
  if (k in MOVE) { keys.add(k); e.preventDefault(); } else if (k === 'e' || ((k === 'enter' || k === ' ') && !onButton)) { if (!e.repeat) interact(); e.preventDefault(); } else if (k === 'o') setMode(mode === 'orbit' ? 'walk' : 'orbit'); else if (k === 'r') setLift(!lifted); else if (k === '+' || k === '=') look[mode === 'orbit' ? 'orbitZoom' : 'zoom'] = clamp(look[mode === 'orbit' ? 'orbitZoom' : 'zoom'] * 0.92, 0.45, 1.6); else if (k === '-') look[mode === 'orbit' ? 'orbitZoom' : 'zoom'] = clamp(look[mode === 'orbit' ? 'orbitZoom' : 'zoom'] * 1.08, 0.45, 1.6);
});
addEventListener('keyup', (e) => keys.delete(e.key.toLowerCase())); addEventListener('blur', () => keys.clear());
let drag = null; const pointers = new Map(); let pinch = 0;
canvas.addEventListener('pointerdown', (e) => { pointers.set(e.pointerId, [e.clientX, e.clientY]); drag = { x: e.clientX, y: e.clientY }; canvas.setPointerCapture(e.pointerId); });
canvas.addEventListener('pointermove', (e) => {
  if (!pointers.has(e.pointerId)) return; const [px, py] = pointers.get(e.pointerId); pointers.set(e.pointerId, [e.clientX, e.clientY]);
  if (pointers.size === 2) { const [a, b] = [...pointers.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]); if (pinch) zoomBy(pinch / d); pinch = d; return; }
  const dx = e.clientX - px, dy = e.clientY - py; if (mode === 'orbit') { look.orbitAz -= dx * 0.006; look.orbitEl = clamp(look.orbitEl + dy * 0.004, 0.05, 1.25); } else { look.az -= dx * 0.006; look.el = clamp(look.el + dy * 0.004, -0.02, 1.1); look.touched = performance.now(); }
});
const up = (e) => { pointers.delete(e.pointerId); pinch = 0; }; canvas.addEventListener('pointerup', up); canvas.addEventListener('pointercancel', up);
const zoomBy = (f) => { const k = mode === 'orbit' ? 'orbitZoom' : 'zoom'; look[k] = clamp(look[k] * f, 0.45, 1.6); };
canvas.addEventListener('wheel', (e) => { zoomBy(1 + Math.sign(e.deltaY) * 0.07); e.preventDefault(); }, { passive: false });
void drag;
for (const b of document.querySelectorAll('[data-dir]')) { const [x, y] = b.dataset.dir.split(',').map(Number), on = (e) => { e.preventDefault(); pad.x = x; pad.y = y; }, off = () => { if (pad.x === x && pad.y === y) pad.x = pad.y = 0; }; b.addEventListener('pointerdown', on); for (const n of ['pointerup', 'pointerleave', 'pointercancel']) b.addEventListener(n, off); b.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { pad.x = x; pad.y = y; e.preventDefault(); } }); b.addEventListener('keyup', off); b.addEventListener('blur', off); }

// ------------------------------------------------------------------ words
const say = (s) => { $('msg').textContent = s; $('msg').classList.add('on'); clearTimeout(say.t); say.t = setTimeout(() => $('msg').classList.remove('on'), 4200); };
const WORDS = { 'door-open': 'The door swings in. It smells of tea and sailcloth.', 'door-close': 'The door clicks shut.', 'lamp-on': 'The lamp comes up warm over the bench.', 'lamp-off': 'The lamp goes out.', chime: 'The chime answers, and the wind comes over the hill.', 'kite-taken': 'Tilly hands you the kite. The red patch is a piece of her scarf.', 'kite-flying': 'It takes the wind and goes up.' };
function interact(id) {
  const n = id ? { id } : mode === 'walk' ? game.near(state) : null; if (!n) return false;
  const ev = game.act(state, n.id); if (ev) { say(WORDS[ev] || ''); sound(ev); refresh(true); } else if (n.id === 'door') say('You are standing in the doorway.');
  return !!ev;
}
$('act').addEventListener('click', () => interact());
for (const b of document.querySelectorAll('[data-go]')) b.addEventListener('click', () => { setMode('walk'); const id = b.dataset.go === 'kite' && state.kite.where === 'carried' ? 'kite-then' : b.dataset.go; say(game.goTo(state, id) ? `Walking to ${b.textContent.trim().toLowerCase()}.` : 'There is no way from here.'); canvas.focus(); });
function setMode(m) { mode = m; $('mode').textContent = m === 'orbit' ? 'Walk' : 'Look around'; $('mode').setAttribute('aria-pressed', String(m === 'orbit')); document.body.dataset.mode = m; refresh(true); }
function setLift(v) { lifted = v; $('lift').textContent = v ? 'Close the house' : 'Open the house'; $('lift').setAttribute('aria-pressed', String(v)); }
$('mode').addEventListener('click', () => setMode(mode === 'orbit' ? 'walk' : 'orbit')); $('lift').addEventListener('click', () => setLift(!lifted)); $('again').addEventListener('click', () => { state = game.initial(); say('Back at the gate.'); refresh(true); });
let shown = null;
function refresh(force) { const n = mode === 'walk' ? game.near(state) : null, key = n ? `${n.id}:${game.label(state, n.id)}` : ''; if (!force && key === shown) return; shown = key; $('act').hidden = !n; if (n) $('act').querySelector('span').textContent = game.label(state, n.id); for (const b of document.querySelectorAll('[data-go="kite"]')) b.textContent = state.kite.where === 'carried' ? 'The reel post' : 'The kite'; }

// ------------------------------------------------------------------ sound, off until asked for
let ac = null, windGain = null;
$('sound').addEventListener('click', () => { if (!ac) { ac = new AudioContext(); const len = ac.sampleRate * 4, buf = ac.createBuffer(1, len, ac.sampleRate), d = buf.getChannelData(0); let b = 0, seed = 7; for (let i = 0; i < len; i++) { seed = (seed * 16807) % 2147483647; const wn = seed / 1073741823.5 - 1; b = b * 0.985 + wn * 0.015; d[i] = b * 6; } const src = ac.createBufferSource(); src.buffer = buf; src.loop = true; const f = ac.createBiquadFilter(); f.type = 'bandpass'; f.frequency.value = 420; f.Q.value = 0.5; windGain = ac.createGain(); windGain.gain.value = 0; src.connect(f).connect(windGain).connect(ac.destination); src.start(); } const on = ac.state !== 'running' || $('sound').getAttribute('aria-pressed') !== 'true'; if (on) ac.resume(); else ac.suspend(); $('sound').setAttribute('aria-pressed', String(on)); $('sound').textContent = on ? 'Sound on' : 'Sound off'; });
function tone(f, at, dur, gain, type = 'sine') { const o = ac.createOscillator(), g = ac.createGain(); o.type = type; o.frequency.value = f; g.gain.setValueAtTime(0, at); g.gain.linearRampToValueAtTime(gain, at + 0.008); g.gain.exponentialRampToValueAtTime(0.0001, at + dur); o.connect(g).connect(ac.destination); o.start(at); o.stop(at + dur + 0.05); }
function sound(ev) { if (!ac || ac.state !== 'running') return; const t = ac.currentTime; if (ev === 'chime') [784, 988, 1175, 1319, 1568].forEach((f, i) => { tone(f, t + i * 0.09 + (i % 2) * 0.03, 2.4, 0.06); tone(f * 2.76, t + i * 0.09, 0.7, 0.015); }); else if (ev.startsWith('lamp')) tone(1800, t, 0.05, 0.05, 'square'); else if (ev.startsWith('door')) { tone(150, t, 0.25, 0.06, 'triangle'); tone(96, t + 0.1, 0.35, 0.06, 'triangle'); } else if (ev.startsWith('kite')) [392, 494, 587, 784].forEach((f, i) => tone(f, t + i * 0.14, 1.2, 0.05)); }

// ------------------------------------------------------------------ drawing
const K = world.kite, cam = { pos: V(0, 2, 8), target: V(0, 1, 0), cut: 9, inside: 0, orbit: 0, ready: false };
const dayWind = () => ({ base: calm.matches ? 0.05 : 0.13, gusts: (calm.matches ? state.gusts.map((g) => ({ ...g, gain: g.gain * 0.35 })) : state.gusts) });
const benchTail = () => { const o = world.anchors.benchTop, foot = V(0, -K.D, 0).applyMatrix4(world.anchors.kiteBench()); return [foot, ...[[-0.02, 0.06], [-0.10, 0.10], [-0.19, 0.16], [-0.15, 0.24], [-0.02, 0.27], [0.08, 0.31], [0.04, 0.37]].map(([x, z]) => V(o.x + x, o.y + 0.012, o.z + 0.62 + z))]; };
const reelTop = () => world.objects.get('reel').getObjectByName('wheel').getWorldPosition(V(0, 0, 0));
function flight(t, from) { const a = t, go = spring(Math.max(0, a), 0.22, 0.8), w = world.windDir3, p = from.clone().addScaledVector(w, 0.4 + 3.2 * go).add(V(0, 0.6 + 4.6 * go, 0)).add(V(0.2 * Math.sin(a * 0.9), 0.22 * Math.sin(a * 1.3 + 0.8) * go, 0.5 * Math.sin(a * 0.78) * go)), look2 = from.clone().sub(p).normalize(), nose = V(0, 1, 0).addScaledVector(w, 0.4).normalize(), z = look2.lerp(V(-0.1, -0.1, 1), 0.6).normalize(), x = new THREE.Vector3().crossVectors(nose, z).normalize(), y = new THREE.Vector3().crossVectors(z, x).normalize(); return { at: p, quat: new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(x, y, z)).multiply(new THREE.Quaternion().setFromAxisAngle(V(0, 0, 1), 0.18 * Math.cos(a * 0.78 + 0.5))) }; }
function tailFrom(t, poseAt, W) { const pts = []; for (let i = 0; i <= 10; i++) { const f = i / 10, q = poseAt(t - f * 0.4), foot = V(0, -K.D, 0).applyQuaternion(q.quat).add(q.at), s = clamp(strength(W, state.t, foot.x, foot.z)); pts.push(foot.add(V(0, -f * mix(1.02, 0.55, s), 0)).addScaledVector(world.windDir3, f * mix(0.05, 0.8, s)).add(V(0, 0, 0.07 * Math.sin(state.t * 4 - f * 5) * f))); } return pts; }
const seat = manifest.placements.find((p) => p.id === 'tilly-stool').position, stool = [world.room.origin[0] + seat[0], world.room.origin[1] + seat[1]];
const route = manifest.paths.find((p) => p.id === 'mender-route').points, inhabitant = manifest.extras.inhabitants[0];
const along = (pts, s) => { for (let i = 0; i + 1 < pts.length; i++) { const L = Math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]); if (s <= L || i + 2 === pts.length) { const f = clamp(s / L); return { x: pts[i][0] + f * (pts[i + 1][0] - pts[i][0]), y: pts[i][1] + f * (pts[i + 1][1] - pts[i][1]), yaw: Math.atan2(pts[i + 1][0] - pts[i][0], -(pts[i + 1][1] - pts[i][1])), end: s >= L && i + 2 === pts.length }; } s -= L; } return null; };
/** Everything the world needs to show this game state. A function of the state only. */
function view(s) {
  const t = s.t, wind = dayWind(), W = { ...world.windBase, ...wind }, v = s.visitor, fl = game.floorAt(v.x, v.y) ?? 0, vis = enu(v.x, v.y, fl);
  const out = { t, hour: 1, wind, door: s.door.open ? clamp(spring(t - s.door.at, 1.1, 0.75), 0, 1.06) : 1 - ease((t - s.door.at) / 0.6), lamp: s.lamp.on ? ease((t - s.lamp.at) / 0.25) : 1 - ease((t - s.lamp.at) / 0.25), chimes: s.chimes, shadow: { center: [v.x * 0.5, v.y * 0.5, 1], radius: 11 }, people: {}, kite: null };
  if (s.door.at < 0) out.door = 0; if (s.lamp.at < 0) out.lamp = 0;
  const speed = clamp(v.speed / 1.4), hold = s.kite.where === 'carried';
  const person = { at: vis, yaw: v.yaw, walk: v.walk, walkAmount: speed, smile: 0.6, brow: 0.2, blink: smooth(0.94, 0.97, (t % 3.7) / 3.7) * (1 - smooth(0.985, 1, (t % 3.7) / 3.7)), wind: 0 };
  // Tilly: sewing at her bench, or out on the lookout to watch it fly.
  const headTo = (from, yaw, to) => { const d = Math.atan2(to.x - from.x, to.z - from.z) - yaw; return clamp(((d + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI, -1.1, 1.1); };
  let tilly;
  if (s.tilly.mode === 'out') {
    const go = Math.max(0, t - s.tilly.at - 0.3), dist = Math.max(0, go * 0.95), q = along(route, dist), L = route.reduce((n, p, i) => n + (i ? Math.hypot(p[0] - route[i - 1][0], p[1] - route[i - 1][1]) : 0), 0), arrived = clamp((dist - L) / 0.2), at = enu(q.x, q.y, game.floorAt(q.x, q.y) ?? 0), kp = s.kite.where === 'flying' ? flight(t - s.kite.at, reelTop()).at : vis, yaw = mix(q.yaw, -1.0, ease(arrived));
    tilly = { at, yaw, walk: Math.min(dist, L), walkAmount: 1 - arrived, smile: 0.95, brow: 0.6, headYaw: headTo(at, yaw, kp) * arrived, headPitch: -0.36 * arrived, wind: clamp(0.1 + strength(W, t, at.x, at.z)), left: arrived > 0.5 ? at.clone().add(V(-0.10, 1.12 + 0.05 * Math.sin(t * 5), 0.16)) : null };
  } else {
    const at = enu(stool[0], stool[1], 0), d = vis.distanceTo(at), greet = game.inRoom(v.x, v.y) ? smooth(3.2, 1.9, d) : 0, ph = (t % 1.9) / 1.9, M = world.anchors.kiteBench(), pt = V(-0.13 + 0.02 * Math.sin(t), -0.20, 0.05 + 0.10 * Math.max(0, Math.sin(ph * Math.PI * 2))).applyMatrix4(M), lp = V(-0.20, 0.05, 0.05).applyMatrix4(M), on = s.kite.where === 'bench';
    tilly = { at, yaw: Math.PI / 2, sit: 1, seat: 0.46, lean: on ? 0.22 * (1 - 0.6 * greet) : 0.06, headPitch: on ? mix(0.26, 0.0, greet) : 0.04, headYaw: mix(-0.25 + 0.06 * Math.sin(t * 0.8), headTo(at, Math.PI / 2, vis), greet), smile: 0.35 + 0.6 * greet, brow: 0.5 * greet, blink: smooth(0.955, 0.975, (t % 4.3) / 4.3) * (1 - smooth(0.985, 1, (t % 4.3) / 4.3)), right: on ? pt : null, left: on ? lp : null, wind: 0.04 };
  }
  out.people.tilly = tilly;
  if (s.kite.where === 'bench') out.kite = { mode: 'bench', lift: 0, done: 1, tail: benchTail(), tailFace: V(0, 1, 0), needle: { tip: V(-0.14, -0.22, 0.03), dir: V(-0.6, -0.5, 0.7), from: K.patchAt(0.2, -0.5) } };
  else if (hold) {
    const c = Math.cos(v.yaw), n = Math.sin(v.yaw), R = (x, y, z) => vis.clone().add(V(x * c + z * n, y, -x * n + z * c)), pose = { at: R(-0.31, 0.66 + 0.012 * Math.sin(v.walk * 13), 0.02), quat: new THREE.Quaternion().setFromEuler(new THREE.Euler(0, v.yaw - Math.PI / 2, 0.32, 'YXZ')) };
    person.right = R(-0.26, 0.56, 0.05); out.kite = { mode: 'free', ...pose, lift: 0, done: 1, belly: 0.02, flutter: 0.3, tail: tailFrom(t, () => pose, W) };
  } else {
    const from = reelTop(), a = t - s.kite.at, q = flight(a, from); out.kite = { mode: 'free', ...q, lift: 0, done: 1, belly: 0.10, flutter: 0.6, tail: tailFrom(a, (u) => flight(u, from), W), string: [from, q.at.clone().add(V(0, -0.1, 0))], sag: 0.5, stringR: 0.006 };
    world.objects.get('reel').getObjectByName('wheel').rotation.z = -Math.min(a, 6) * 9;
    person.headPitch = -0.30; person.headYaw = headTo(vis, v.yaw, q.at);
  }
  if (!person.headPitch && game.inRoom(v.x, v.y)) person.headPitch = -0.04;
  person.yaw = v.yaw; out.people.visitor = person;
  return out;
}
function camTick(dt) {
  const v = state.visitor, vis = enu(v.x, v.y, game.floorAt(v.x, v.y) ?? 0), inside = game.inRoom(v.x, v.y) ? 1 : 0, snap = calm.matches || !cam.ready, k = snap ? 1 : 1 - Math.exp(-dt * 5);
  cam.inside += (inside - cam.inside) * k; let pos, target, fov = 38;
  if (mode === 'orbit') { const o = manifest.cameras[0].orbit, c = enu(...o.center), R = o.radius * look.orbitZoom * (camera.aspect < 0.8 ? 1.9 : 1); pos = c.clone().add(V(Math.cos(look.orbitAz) * Math.cos(look.orbitEl) * R, Math.sin(look.orbitEl) * R, -Math.sin(look.orbitAz) * Math.cos(look.orbitEl) * R)); target = c; fov = 32; } else {
    const wide = camera.aspect < 0.8 ? 1.25 : 1, dOut = 4.4 * look.zoom * wide, p1 = vis.clone().add(V(Math.sin(look.az) * Math.cos(look.el) * dOut, Math.sin(look.el) * dOut + 0.95, Math.cos(look.az) * Math.cos(look.el) * dOut)), t1 = vis.clone().add(V(0, 0.95, 0));
    for (let i = 1; i <= 12; i++) { const q = t1.clone().lerp(p1, i / 12), R = world.room, inBox = q.x > R.x0 - 0.15 && q.x < R.x1 + 0.15 && -q.z > R.y0 - 0.15 && -q.z < R.y1 + 0.15 && q.y < 4.4; if (inBox && !inside) { p1.copy(t1.clone().lerp(p1, Math.max(0.2, (i - 1) / 12))); break; } }
    const g = world.ground(p1.x, -p1.z); if (g !== null) p1.y = Math.max(p1.y, g + 0.4);
    const t2 = enu(mix(0, v.x, 0.45), mix(0, v.y, 0.45), 0.5), el = 0.95, d2 = 6.6 * look.zoom * wide, az = -0.42 + (look.az + 0.55) * 0.35, p2 = t2.clone().add(V(Math.sin(az) * Math.cos(el) * d2, Math.sin(el) * d2, Math.cos(az) * Math.cos(el) * d2));
    const f = ease(cam.inside); pos = p1.lerp(p2, f); target = t1.lerp(t2, f);
  }
  cam.pos.lerp(pos, k); cam.target.lerp(target, k); cam.ready = true;
  const open = lifted || cam.inside > 0.25; const want = open ? CUT : 5.2; cam.cut += (want - cam.cut) * (snap ? 1 : 1 - Math.exp(-dt * 6)); plane.constant = cam.cut; world.house.lid.visible = !open; cap.visible = open && cam.cut < CUT + 0.05;
  for (const id of ['kite-a', 'kite-b', 'kite-c', 'kite-d']) world.objects.get(id).visible = !open;
  for (const n of ['curtain0', 'curtain1']) world.scene.getObjectByName(n).visible = !open;
  camera.position.copy(cam.pos); camera.lookAt(cam.target); camera.fov = fov; camera.aspect = r.domElement.width / r.domElement.height; camera.updateProjectionMatrix();
}
function readInput() {
  let x = pad.x, y = pad.y; for (const k of keys) { x += MOVE[k][0]; y += MOVE[k][1]; }
  if (mode === 'orbit') { look.orbitAz += x * 0.02; look.orbitEl = clamp(look.orbitEl + y * 0.014, 0.05, 1.25); return { x: 0, y: 0 }; }
  const az = Math.atan2(cam.target.x - cam.pos.x, -(cam.target.z - cam.pos.z)), c = Math.cos(az), n = Math.sin(az); return { x: x * c + y * n, y: -x * n + y * c };
}
let acc = 0, last = 0;
function frame(now) {
  const dt = Math.min(0.1, (now - last) / 1000 || 0); last = now; acc += dt; const input = readInput();
  while (acc >= DT) { game.step(state, input); acc -= DT; }
  // Walking turns the camera slowly behind the visitor unless a hand is on it.
  if (mode === 'walk' && state.visitor.speed > 0.3 && performance.now() - (look.touched || -1e9) > 1500 && !game.inRoom(state.visitor.x, state.visitor.y)) { const want = state.visitor.yaw + Math.PI; let d = want - look.az; d = ((d + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI; if (Math.abs(d) < 2.4) look.az += d * Math.min(1, dt * 0.9); }
  render(dt); refresh(); if (windGain) windGain.gain.value = 0.02 + 0.10 * strength({ ...world.windBase, ...dayWind() }, state.t, cam.pos.x, cam.pos.z) * (1 - 0.6 * cam.inside);
  if (!stopped) requestAnimationFrame(frame);
}
let stopped = query.has('manual');
function render(dt = 0) { const s = view(state); world.apply(s); camTick(dt); post.render(world.scene, camera, { exposure: 0.96, focus: cam.pos.distanceTo(cam.target), aperture: quality === 'low' || calm.matches ? 0 : mode === 'orbit' ? 1.2 : 0.9, warm: 1, bloom: 0.28 }); }
addEventListener('resize', () => { const [w, h] = size(); r.setSize(w, h, false); post.setSize(w, h); });
// Hooks for checks: advance without a wall clock, read state, pose the camera.
window.__play = { get state() { return state; }, set state(s) { state = s; }, game, world, camera, look, cam, step: (n, input) => { for (let i = 0; i < n; i++) game.step(state, input ?? readInput()); render(n * DT); refresh(); }, settle: () => { cam.ready = false; render(0); cam.ready = false; render(0); }, setMode, setLift, interact, digest: () => digestState(state), info: () => post.info, quality, manifestText: text, memory: () => ({ geometries: r.info.memory.geometries, textures: r.info.memory.textures }) };
setMode('walk'); render(0); cam.ready = false; render(0); refresh(true);
document.body.classList.add('ready'); window.__info = post.info; window.__ready = true; if (!stopped) requestAnimationFrame(frame);
void inhabitant; void smooth;

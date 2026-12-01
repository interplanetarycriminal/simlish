// Entry for film.html. The play page has its own entry in play.js.
import { THREE, shared } from './kit.js';
import { loadManifest, buildWorld } from './world.js';
import { Post } from './post.js';
import { makeFilm } from './film.js';

const canvas = document.getElementById('c'), q = new URLSearchParams(location.search), num = (k, d) => (q.has(k) ? Number(q.get(k)) : d);
const r = new THREE.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFShadowMap; r.autoClear = false;
const ss = num('ss', 1), size = () => [Math.round(innerWidth * ss), Math.round(innerHeight * ss)];
const [w0, h0] = size(); r.setSize(w0, h0, false);
const { manifest, text } = await loadManifest();
const world = buildWorld(manifest, { quality: q.get('quality') || 'film' });
const timing = await (await fetch(new URL('../film/timing.json', import.meta.url))).json();
const direction = await (await fetch(new URL('../film/direction.json', import.meta.url))).json();
const film = makeFilm(world, timing, direction);
const post = new Post(r, w0, h0, { ao: !q.has('noao'), dof: !q.has('nodof') });
const camera = new THREE.PerspectiveCamera(35, w0 / h0, 0.06, 600);
let last = null;
const shift = num('from', 0); // a capture process may start later in the film
function draw(s) {
  camera.position.copy(s.cam.pos); camera.up.set(0, 1, 0); camera.lookAt(s.cam.target); camera.rotateZ(s.cam.roll || 0);
  camera.fov = s.cam.fov; camera.aspect = r.domElement.width / r.domElement.height; camera.updateProjectionMatrix(); camera.updateMatrixWorld();
  post.render(world.scene, camera, { exposure: s.exposure, focus: s.focus, aperture: s.aperture, warm: s.hour, bloom: 0.30 });
}
function setTime(t) { last = film.setTime(t); draw(last); return true; }

// ------------------------------------------------------------------ hooks for reviewers (kit/filmgate)
const SUBJECTS = { tilly: () => world.people.tilly.root, kite: () => world.kite.root, house: () => world.house.group };
const white = new THREE.MeshBasicMaterial({ color: '#ffffff', side: THREE.DoubleSide, fog: false, toneMapped: false }), black = new THREE.MeshBasicMaterial({ color: '#000000', side: THREE.DoubleSide, fog: false, toneMapped: false });
/** Paint the visible pixels of one subject white and everything else black, occlusion included. */
function maskDraw(id) {
  const root = SUBJECTS[id]?.(); if (!root) return false;
  const mine = new Set(); root.traverse((o) => mine.add(o));
  const saved = [];
  world.scene.traverse((o) => {
    if (!o.isMesh) return;
    saved.push([o, o.material, o.visible]);
    const air = /smoke|mist|ridge|sky/.test(o.name) || (o.material.transparent && !mine.has(o));
    if (air) { o.visible = false; return; }
    if (mine.has(o)) { o.material = white; return; }
    if (o.isInstancedMesh && /grass|flowers/.test(o.name)) { o.visible = false; return; }
    if (o.material.alphaTest > 0) { const b = black.clone(); b.map = o.material.map; b.alphaTest = o.material.alphaTest; b.color.set('#000'); o.material = b; return; }
    o.material = black;
  });
  const bg = world.scene.background; world.scene.background = new THREE.Color('#000'); const sh = r.shadowMap.enabled; r.shadowMap.enabled = false;
  r.setRenderTarget(null); r.clear(); r.render(world.scene, camera);
  r.shadowMap.enabled = sh; world.scene.background = bg; for (const [o, mat, v] of saved) { o.material = mat; o.visible = v; }
  return true;
}
window.__maskSeeks = true;
window.__mask = (id, t) => { if (id === null || id === undefined) { if (last) draw(last); return true; } if (t !== undefined) { last = film.setTime(t + shift); draw(last); } return maskDraw(id); };
window.__bounds = (id) => {
  const root = SUBJECTS[id]?.(); if (!root) return null; const v = new THREE.Vector3(); let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9; const W = innerWidth, H = innerHeight;
  root.updateMatrixWorld(true);
  root.traverse((o) => { if (!o.isMesh || !o.visible) return; const p = o.geometry.attributes.position; if (!p) return; for (let i = 0; i < p.count; i += 1 + (p.count > 3000 ? 3 : 0)) { v.fromBufferAttribute(p, i).applyMatrix4(o.matrixWorld).project(camera); if (v.z > 1) continue; const X = (v.x * 0.5 + 0.5) * W, Y = (0.5 - v.y * 0.5) * H; x0 = Math.min(x0, X); x1 = Math.max(x1, X); y0 = Math.min(y0, Y); y1 = Math.max(y1, Y); } });
  return [x0, y0, x1 - x0, y1 - y0];
};
/** Pose numbers for one subject: joints and places in metres and radians, free of the camera. */
window.__pose = (id, t) => {
  const keep = last ? last.t : 0; film.setTime(t + shift); world.scene.updateMatrixWorld(true); const out = [], v = new THREE.Vector3();
  if (id === 'tilly') { const f = world.people.tilly; for (const o of [f.root, f.hips, f.chest, f.head, f.arms[0].hand, f.arms[1].hand, f.arms[0].up, f.arms[1].up, f.boots[0], f.boots[1]]) { o.getWorldPosition(v); out.push(v.x, v.y, v.z); } out.push(f.head.rotation.x, f.head.rotation.y, f.mouth.scale.y, f.eyes[0].scale.y); const p = f.tailBack.mesh.geometry.attributes.position; out.push(p.getX(p.count - 3), p.getY(p.count - 3), p.getZ(p.count - 3)); } else if (id === 'kite') { const k = world.kite.root; k.getWorldPosition(v); out.push(v.x, v.y, v.z); const e = new THREE.Vector3(0, 0.4, 0).applyMatrix4(k.matrixWorld); out.push(e.x, e.y, e.z); const p = world.kite.patch.geometry.attributes.position; out.push(p.getX(0), p.getY(0), p.getZ(0)); } else if (id === 'house') out.push(world.house.door.rotation.y, shared.uLampOn.value);
  film.setTime(keep); return out.map((x) => Math.round(x * 1e5) / 1e5);
};
const round = (x) => Math.round(x * 1e5) / 1e5;
/** Rounded scene state, for comparing runs without pixels. */
function digest() {
  const out = []; world.scene.updateMatrixWorld(true);
  for (const o of [world.people.tilly.root, world.people.tilly.head, world.people.tilly.arms[0].hand, world.people.tilly.arms[1].hand, world.kite.root, world.house.door]) out.push(o.matrixWorld.elements.map(round).join());
  out.push(round(shared.uLampOn.value), round(world.sun.intensity), [camera.position.x, camera.position.y, camera.position.z, camera.fov].map(round).join());
  return out.join('|');
}
window.duration = film.duration;
window.seek = (t) => setTime(t + shift);
window.__scene = { seek: window.seek, setTime: window.seek, setBeat: (n) => setTime(film.beats[n].t), beats: film.beats, duration: film.duration, digest, frame: (i) => setTime(i / film.fps) };
window.__three = THREE;
window.__film = { world, film, camera, post, manifestText: text, state: () => last, info: () => post.info };
addEventListener('resize', () => { const [w, h] = size(); r.setSize(w, h, false); post.setSize(w, h); if (last) draw(last); });

// ------------------------------------------------------------------ live viewing: a wall clock drives setTime
const start = /#t=([\d.]+)/.exec(location.hash), t0 = start ? Number(start[1]) : 0;
setTime(t0); setTime(t0);
if (!start && q.get('play') === '1') { const a = performance.now(); const tick = () => { setTime(((performance.now() - a) / 1000) % film.duration); requestAnimationFrame(tick); }; tick(); }
window.__info = post.info;
window.__ready = true;

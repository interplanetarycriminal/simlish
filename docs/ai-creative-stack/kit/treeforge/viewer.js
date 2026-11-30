// Preview page. ?trees=oak:3:summer,birch:2:autumn  &lod=0  &t=1.5  &wind=0.6  &cols=5  &gap=6.4
import * as THREE from 'three';
import { makeTree } from './lib/tree.mjs';
import { buildLevel, windUniforms } from './lib/three-tree.mjs';

const q = new URLSearchParams(location.search), num = (k, d) => (q.has(k) ? Number(q.get(k)) : d);
const list = (q.get('trees') || 'hawthorn:1:autumn').split(',').map((s) => { const [species, seed, season, lod] = s.split(':'); return { species, seed: seed || 1, season: season || 'summer', lod }; });
const canvas = document.getElementById('c');
const r = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
r.setSize(innerWidth, innerHeight, false); r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFShadowMap;
r.toneMapping = THREE.NeutralToneMapping;
const scene = new THREE.Scene(); scene.background = new THREE.Color('#e8eee6');
scene.add(new THREE.HemisphereLight('#e8f1ff', '#b7ab86', 1.5));
const sun = new THREE.DirectionalLight('#fff0d6', 2.6); scene.add(sun, sun.target);
const cols = num('cols', Math.ceil(Math.sqrt(list.length * 1.6))), gap = num('gap', 6.4);
const ground = new THREE.Mesh(new THREE.PlaneGeometry(200, 200), new THREE.MeshStandardMaterial({ color: '#dfe6d4', roughness: 1 }));
ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; scene.add(ground);
const wind = windUniforms(THREE), W = { dir: [0.94, 0.34], base: num('wind', 0), gusts: [], speed: 9 };
const rows = Math.ceil(list.length / cols);
list.forEach((o, i) => {
  const t = makeTree(o), x = ((i % cols) - (cols - 1) / 2) * gap, z = (Math.floor(i / cols) - (rows - 1) / 2) * gap * 1.25;
  const g = buildLevel(THREE, t, t.levels[Number(o.lod ?? num('lod', 0))], wind, { root: [x, z] });
  g.position.set(x, 0, z); scene.add(g);
});
const span = Math.max(cols * gap, 6);
sun.position.set(-span * 0.5, span * 0.9, span * 0.75);
Object.assign(sun.shadow.camera, { left: -span, right: span, top: span, bottom: -span, near: 0.1, far: span * 4 }); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.normalBias = 0.03;
const cam = new THREE.PerspectiveCamera(num('fov', 24), innerWidth / innerHeight, 0.1, 500);
const D = num('dist', span * 1.75), el = num('el', 0.16), az = num('az', 0.35);
cam.position.set(Math.sin(az) * D * Math.cos(el), Math.sin(el) * D + num('ty', 2.4), Math.cos(az) * D * Math.cos(el)); cam.lookAt(0, num('ty', 2.4), 0);
window.seek = (t) => { wind.set(W, t); r.render(scene, cam); };
window.seek(num('t', 0));
window.__info = { calls: r.info.render.calls, triangles: r.info.render.triangles };
window.__ready = true;

// The door as a three.js scene: a wall with a doorway, a panel on a hinge, a lever switch, and evening light outside.
// Contract frame: along = +X, up = +Y, swing = -Z (away from the viewer). Units are meters.
import * as THREE from 'three';

export const PANEL = { width: 0.9, height: 2.0, thickness: 0.05 };
const COLOR = { wall: 0xe9e1d3, trim: 0xf6f1e7, door: 0x2c6f79, inset: 0x245f68, brass: 0xc0903f, floor: 0x8a6242, outside: 0xd9b48a, post: 0xb4532a };

function canvasTexture(width, height, draw, repeat) {
  const canvas = document.createElement('canvas');
  Object.assign(canvas, { width, height });
  draw(canvas.getContext('2d'));
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 4;
  if (repeat) {
    texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
    texture.repeat.set(...repeat);
  }
  return texture;
}

/** Oak boards. A fixed integer sequence keeps every render identical. */
function boards() {
  let seed = 7;
  const random = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  return canvasTexture(512, 512, (g) => {
    for (let row = 0; row < 8; row++) {
      let x = -random() * 200;
      while (x < 512) {
        const length = 150 + random() * 190;
        const light = 34 + random() * 9;
        g.fillStyle = `hsl(${25 + random() * 5} 34% ${light}%)`;
        g.fillRect(x, row * 64, length - 2, 62);
        g.fillStyle = `hsl(25 36% ${light - 5}% / .5)`;
        for (let k = 0; k < 7; k++) g.fillRect(x + 4, row * 64 + random() * 60, length - 10, 0.8);
        x += length;
      }
    }
  }, [4.1, 2.5]);
}

function dusk() {
  return canvasTexture(16, 512, (g) => {
    const sky = g.createLinearGradient(0, 0, 0, 512);
    for (const [stop, color] of [[0, '#7fa7bd'], [0.4, '#cfcbb7'], [0.62, '#f3cf97'], [0.74, '#f0b273'], [0.745, '#6f7d5c'], [1, '#4d5a41']]) sky.addColorStop(stop, color);
    g.fillStyle = sky;
    g.fillRect(0, 0, 16, 512);
  });
}

const part = (name, node) => Object.assign(node, { name });
const solid = (w, h, d, material, x, y, z, { cast = true, receive = true } = {}) => {
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), material);
  mesh.position.set(x, y, z);
  mesh.castShadow = cast;
  mesh.receiveShadow = receive;
  return mesh;
};

/** Only what the contract names: frame, hinge, panel, leverpivot, lever. The asset check saves and reloads this group. */
export function buildDoor({ hingeOffset = 0 } = {}) {
  const doorMaterial = new THREE.MeshStandardMaterial({ color: COLOR.door, roughness: 0.55 });
  const insetMaterial = new THREE.MeshStandardMaterial({ color: COLOR.inset, roughness: 0.6 });
  const brass = new THREE.MeshStandardMaterial({ color: COLOR.brass, roughness: 0.38, metalness: 0.2 });

  const frame = part('frame', new THREE.Group());
  const hinge = part('hinge', new THREE.Group());
  hinge.position.x = hingeOffset;
  frame.add(hinge);

  const { width, height, thickness } = PANEL;
  const panel = part('panel', solid(width, height, thickness, doorMaterial, width / 2 - hingeOffset, height / 2, 0));
  hinge.add(panel);
  for (const [cy, h] of [[0.52, 0.72], [-0.42, 0.9]]) {
    for (const cx of [-0.2, 0.2]) {
      for (const side of [1, -1]) panel.add(part('inset', solid(0.3, h, 0.006, insetMaterial, cx, cy, side * 0.025, { cast: false })));
    }
  }
  for (const side of [1, -1]) {
    const knob = part('knob', new THREE.Mesh(new THREE.SphereGeometry(0.03, 20, 14), brass));
    knob.position.set(0.39, 0.0, side * 0.06);
    const stem = part('stem', new THREE.Mesh(new THREE.CylinderGeometry(0.01, 0.014, 0.05, 14), brass));
    stem.rotation.x = Math.PI / 2;
    stem.position.set(0.39, 0.0, side * 0.04);
    panel.add(knob, stem);
  }

  const leverPivot = part('leverpivot', new THREE.Group());
  leverPivot.position.set(1.15, 1.1, 0.06);
  leverPivot.rotation.x = THREE.MathUtils.degToRad(30);
  frame.add(leverPivot);
  const lever = part('lever', solid(0.02, 0.02, 0.12, brass, 0, 0, 0.06));
  const grip = part('grip', new THREE.Mesh(new THREE.SphereGeometry(0.022, 18, 12), brass));
  grip.position.z = 0.055;
  grip.castShadow = true;
  lever.add(grip);
  leverPivot.add(lever);
  return { frame, hinge, panel, leverPivot, lever };
}

/** The room around it. Decorative, apart from the wall that makes a doorway. */
export function buildRoom(frame) {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(COLOR.wall);
  // The frame stands turned and off the origin, so a measurement taken in world axes by mistake would be wrong.
  const site = new THREE.Group();
  site.position.set(1.4, 0, -0.8);
  site.rotation.y = THREE.MathUtils.degToRad(23);
  scene.add(site);
  site.add(frame);

  const wall = new THREE.MeshStandardMaterial({ color: COLOR.wall, roughness: 0.95 });
  const trim = new THREE.MeshStandardMaterial({ color: COLOR.trim, roughness: 0.7 });
  const brassPlate = new THREE.MeshStandardMaterial({ color: 0x8c6a34, roughness: 0.5, metalness: 0.15 });
  const left = -4.4;
  const right = 4.2;
  const top = 2.85;
  const depth = 0.12;
  const open = { x0: -0.012, x1: PANEL.width + 0.012, y: PANEL.height + 0.012 };
  site.add(
    solid(open.x0 - left, top, depth, wall, (left + open.x0) / 2, top / 2, 0),
    solid(right - open.x1, top, depth, wall, (right + open.x1) / 2, top / 2, 0),
    solid(open.x1 - open.x0, top - open.y, depth, wall, (open.x0 + open.x1) / 2, (top + open.y) / 2, 0),
    solid(open.x0 - left - 0.09, 0.11, 0.02, trim, (left + open.x0 - 0.09) / 2, 0.055, depth / 2 + 0.01),
    solid(right - open.x1 - 0.09, 0.11, 0.02, trim, (right + open.x1 + 0.09) / 2, 0.055, depth / 2 + 0.01),
    solid(0.09, open.y + 0.09, 0.03, trim, open.x0 - 0.045, (open.y + 0.09) / 2, depth / 2 + 0.015),
    solid(0.09, open.y + 0.09, 0.03, trim, open.x1 + 0.045, (open.y + 0.09) / 2, depth / 2 + 0.015),
    solid(open.x1 - open.x0, 0.09, 0.03, trim, (open.x0 + open.x1) / 2, open.y + 0.045, depth / 2 + 0.015),
    solid(0.1, 0.17, 0.012, brassPlate, 1.15, 1.1, depth / 2 + 0.006),
  );

  const oak = new THREE.MeshStandardMaterial({ map: boards(), roughness: 0.72 });
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(right - left, 5.2), oak);
  floor.rotation.x = -Math.PI / 2;
  floor.position.set((left + right) / 2, 0, 2.6 - depth / 2);
  floor.receiveShadow = true;
  const terrace = new THREE.Mesh(new THREE.PlaneGeometry(12, 5), new THREE.MeshStandardMaterial({ color: COLOR.outside, roughness: 1 }));
  terrace.rotation.x = -Math.PI / 2;
  terrace.position.set(0.5, -0.002, -2.5 - depth / 2);
  terrace.receiveShadow = true;
  const sky = new THREE.Mesh(new THREE.PlaneGeometry(16, 6), new THREE.MeshBasicMaterial({ map: dusk(), toneMapped: false }));
  sky.position.set(0.5, 1.2, -5);
  site.add(floor, terrace, sky);

  scene.add(new THREE.HemisphereLight(0xfaf3e6, 0xa98a6c, 2.1));
  const sun = new THREE.DirectionalLight(0xffc98a, 4.2);
  sun.position.set(-1.1, 2.5, -4.2);
  sun.target.position.set(0.55, 0, 1.2);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  sun.shadow.radius = 4;
  sun.shadow.bias = -0.0006;
  Object.assign(sun.shadow.camera, { left: -3.4, right: 3.4, top: 3.2, bottom: -2.2, near: 0.2, far: 12 });
  site.add(sun, sun.target);
  const lamp = new THREE.DirectionalLight(0xfff4e2, 1.5);
  lamp.position.set(3.2, 3.4, 4.6);
  site.add(lamp);

  const post = part('obstacle', new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.05, 0.34, 20), new THREE.MeshStandardMaterial({ color: COLOR.post, roughness: 0.6 })));
  post.castShadow = true;
  post.visible = false;
  site.add(post);

  const camera = new THREE.PerspectiveCamera(34, 16 / 9, 0.1, 40);
  site.add(camera);
  camera.position.set(2.05, 1.55, 4.2);
  camera.lookAt(site.localToWorld(new THREE.Vector3(0.66, 0.9, 0)));
  return { scene, site, camera, post };
}

/** Shows the obstacle so that the panel's face touches it at the given angle. `closing` puts it on the closing side. */
export function placeObstacle(post, angleDeg, closing) {
  post.visible = angleDeg !== null;
  if (angleDeg === null) return;
  const a = THREE.MathUtils.degToRad(angleDeg);
  const gap = (closing ? -1 : 1) * (PANEL.thickness / 2 + 0.05);
  post.position.set(0.78 * Math.cos(a) - gap * Math.sin(a), 0.17, -(0.78 * Math.sin(a) + gap * Math.cos(a)));
}

export function makeRenderer(canvas, width, height, shadows = true) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
  renderer.setSize(width, height, false);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.0;
  renderer.shadowMap.enabled = shadows;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  return renderer;
}

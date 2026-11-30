// Loads the delivery GLB and puts it in an exact pose: pose(action, seconds) is a pure function.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

export const CLIPS = ['liftoff', 'hover', 'landing'];
const LUT_HZ = 60;
/** Trims and glowing parts that would only add shadow triangles. Their hosts already cast. */
const NO_SHADOW = new Set(['brass', 'vermilion', 'verdigris', 'rope', 'soot', 'ember', 'lens', 'lens_prism']);

export async function loadCharacter(url) {
  const gltf = await new GLTFLoader().loadAsync(url);
  return new Character(gltf);
}

export class Character {
  constructor(gltf) {
    this.gltf = gltf;
    this.root = gltf.scene;
    this.actor = new THREE.Group();   // the runtime owns this node: horizontal position, heading and lean
    this.lean = new THREE.Group();
    this.lean.position.y = 0;
    this.actor.add(this.lean);
    this.lean.add(this.root);
    this.mixer = new THREE.AnimationMixer(this.root);
    this.clips = Object.fromEntries(gltf.animations.map((a) => [a.name, a]));
    this.actions = {};
    for (const name of CLIPS) {
      const a = this.mixer.clipAction(this.clips[name]);
      a.setLoop(THREE.LoopOnce, 1);
      a.clampWhenFinished = true;
      a.play();
      a.paused = true;
      a.setEffectiveWeight(0);
      this.actions[name] = a;
    }
    this.sockets = {};
    this.materials = {};
    this.bones = {};
    this.root.traverse((o) => {
      if (o.name.startsWith('socket_')) this.sockets[o.name] = o;
      if (o.isBone) this.bones[o.name] = o;
      if (o.isMesh) {
        o.castShadow = !NO_SHADOW.has(o.material.name) || o.parent?.name.startsWith('body_pod') || o.name.startsWith('body_pod');
        o.receiveShadow = true;
        o.frustumCulled = false;
        this.materials[o.material.name] = o.material;
      }
    });
    // Bones that the grounded idle layer touches. Their clip values are saved so the layer never accumulates.
    this.idleBones = ['spine', 'chest', 'head', ...Array.from({ length: 6 }, (_, k) => `vane_0${k + 1}`)].map((n) => this.bones[n]);
    this.saved = new Map();
    this.buildTracks();
  }

  duration(name) { return this.clips[name].duration; }

  /**
   * weights: [[action, seconds, weight], ...]. Grounded uses landing at its end. idle > 0 adds breathing at story time t.
   * act is optional { bone: [x, y, z] } in radians, added last: a film's acting for a shot that has no clip of its own.
   */
  pose(weights, idle = 0, t = 0, act = null) {
    for (const [b, q] of this.saved) b.quaternion.copy(q);
    this.saved.clear();
    for (const name of CLIPS) { this.actions[name].setEffectiveWeight(0); this.actions[name].enabled = false; }
    for (const [name, time, w] of weights) {
      const a = this.actions[name];
      a.enabled = true;
      a.paused = true;
      a.time = Math.min(Math.max(time, 0), this.clips[name].duration);
      a.setEffectiveWeight(w);
      // Seek rule: an interpolant remembers its last key. At a time that is exactly a key it may then use either neighbor,
      // which differs in the last bit and moves edge pixels. Forget the index, so a pose depends only on its time.
      for (const it of a._interpolants) if (it) it._cachedIndex = 0;
    }
    this.mixer.update(0);
    if (idle > 0) this.idleLayer(idle, t);
    if (act) this.actLayer(act);
    this.actor.updateMatrixWorld(true);
  }

  idleLayer(k, t) {
    const rot = (bone, axis, angle) => {
      this.saved.set(bone, bone.quaternion.clone());
      bone.quaternion.multiply(new THREE.Quaternion().setFromAxisAngle(axis, angle));
    };
    const X = new THREE.Vector3(1, 0, 0), Z = new THREE.Vector3(0, 0, 1), Y = new THREE.Vector3(0, 1, 0);
    const [spine, chest, head, ...vane] = this.idleBones;
    rot(spine, X, k * 0.010 * Math.sin(t * 1.9));
    rot(chest, X, k * 0.014 * Math.sin(t * 1.9 - 0.5));
    rot(head, Y, k * (0.10 * Math.sin(t * 0.55) + 0.03 * Math.sin(t * 1.3)));
    vane.forEach((b, i) => rot(b, Z, k * (0.06 + 0.05 * i) * Math.sin(t * 5.2 - i * 0.95) * (0.75 + 0.25 * Math.sin(t * 0.8))));
  }

  actLayer(act) {
    const q = new THREE.Quaternion(), e = new THREE.Euler();
    for (const [name, r] of Object.entries(act)) {
      const bone = this.bones[name];
      if (!this.saved.has(bone)) this.saved.set(bone, bone.quaternion.clone());
      bone.quaternion.multiply(q.setFromEuler(e.set(r[0], r[1], r[2], 'YXZ')));
    }
  }

  /** Socket positions and thrust directions in actor space, sampled once, so particles can look up their birth place. */
  buildTracks() {
    this.tracks = {};
    const keep = this.actor.matrixWorld.clone();
    const names = Object.keys(this.sockets);
    for (const c of CLIPS) {
      const n = Math.round(this.duration(c) * LUT_HZ) + 1;
      const T = Object.fromEntries(names.map((s) => [s, { p: new Float32Array(n * 3), d: new Float32Array(n * 3) }]));
      for (let i = 0; i < n; i++) {
        this.pose([[c, i / LUT_HZ, 1]]);
        for (const s of names) {
          const e = this.sockets[s].matrixWorld.elements;
          T[s].p.set([e[12], e[13], e[14]], i * 3);
          T[s].d.set([-e[4], -e[5], -e[6]], i * 3);
        }
      }
      this.tracks[c] = T;
    }
    this.actor.matrixWorld.copy(keep);
  }

  /** Socket in actor space at a time on an action's clock. */
  socketLocal(name, action, time, out = { p: new THREE.Vector3(), d: new THREE.Vector3() }) {
    const clip = action === 'grounded' ? 'landing' : action;
    let t = action === 'grounded' ? this.duration('landing') : time;
    if (clip === 'hover') t = t - Math.floor(t / this.duration('hover')) * this.duration('hover');
    const T = this.tracks[clip][name], n = T.p.length / 3;
    const x = Math.min(Math.max(t * LUT_HZ, 0), n - 1), i = Math.min(n - 2, Math.floor(x)), f = x - i;
    for (const k of ['p', 'd']) {
      const a = T[k];
      out[k].set(a[i * 3] + (a[i * 3 + 3] - a[i * 3]) * f, a[i * 3 + 1] + (a[i * 3 + 4] - a[i * 3 + 1]) * f, a[i * 3 + 2] + (a[i * 3 + 5] - a[i * 3 + 2]) * f);
    }
    return out;
  }
}

/** Place a point from actor space: lean about the hover center, then heading, then horizontal position. */
export const LEAN_Y = 3.2;
const _e = new THREE.Euler(), _q = new THREE.Quaternion(), _v = new THREE.Vector3();
export function actorPoint(a, p, out = new THREE.Vector3()) {
  _q.setFromEuler(_e.set(a.p || 0, 0, a.r || 0, 'XYZ'));
  out.copy(p); out.y -= LEAN_Y; out.applyQuaternion(_q); out.y += LEAN_Y;
  _q.setFromAxisAngle(_v.set(0, 1, 0), a.h || 0);
  out.applyQuaternion(_q);
  out.x += a.x; out.z += a.z;
  return out;
}
export function actorDir(a, d, out = new THREE.Vector3()) {
  _q.setFromEuler(_e.set(a.p || 0, 0, a.r || 0, 'XYZ'));
  out.copy(d).applyQuaternion(_q);
  _q.setFromAxisAngle(_v.set(0, 1, 0), a.h || 0);
  return out.applyQuaternion(_q);
}
export function placeActor(ch, a) {
  ch.actor.position.set(a.x, 0, a.z);
  ch.actor.rotation.set(0, a.h || 0, 0);
  _q.setFromEuler(_e.set(a.p || 0, 0, a.r || 0, 'XYZ'));
  ch.lean.quaternion.copy(_q);
  ch.lean.position.set(0, LEAN_Y, 0).sub(_v.set(0, LEAN_Y, 0).applyQuaternion(_q));
}

// Page glue: the live exhibit, and the harness that runs contract scenarios on the same scene code.
import * as THREE from 'three';
import { measureAsset, measureBlocked, measureLever, measurePanelAngle, measureTip } from './probe.mjs';
import { buildDoor, buildRoom, makeRenderer, placeObstacle } from './scene.mjs';
import { VARIANTS } from './variants.mjs';

const STATES = ['closed', 'opening', 'open', 'closing'];
const canvas = document.getElementById('view');
const harness = new URLSearchParams(location.search).has('harness');
const round = (v, d) => Math.round(v * 10 ** d) / 10 ** d;
let renderer = null;

/** [value, count] pairs for channels that rarely change. */
function runs(values) {
  const out = [];
  for (const v of values) {
    if (out.length && Object.is(out.at(-1)[0], v)) out.at(-1)[1]++;
    else out.push([v, 1]);
  }
  return out;
}

function open(variant, width, height, shadows) {
  const { Door, options, scene } = VARIANTS[variant];
  const parts = buildDoor(scene);
  const room = buildRoom(parts.frame);
  renderer ??= makeRenderer(canvas, width, height, shadows);
  renderer.setSize(width, height, false);
  room.camera.aspect = width / height;
  room.camera.updateProjectionMatrix();
  const world = { time: 0 };
  const events = [];
  const door = new Door(parts, world, (name) => events.push([world.time, name]), options);
  const solids = [];
  room.site.traverse((n) => { if (n.isMesh) solids.push(n); });
  return { parts, room, world, events, door, solids, render: () => renderer.render(room.scene, room.camera) };
}

/** The current pose as an observer sees it, after the renderer updated the world matrices. */
function observe(s) {
  const [along, swing] = measureTip(s.parts);
  return { angle: measurePanelAngle(s.parts), along, swing, lever: measureLever(s.parts), blocked: measureBlocked(s.parts, s.solids), state: s.door.state };
}

function apply(s, input) {
  if (input.action === 'press') s.door.press();
  else if (input.action === 'reset') s.door.reset();
  else if (input.action === 'obstruct') {
    s.door.obstruct(input.angle_deg);
    placeObstacle(s.room.post, input.angle_deg, input.angle_deg < 45);
  } else throw new Error(`unknown input ${input.action}`);
}

/** Runs one scenario tick by tick. `visit` sees the scene after every tick. */
function play(variant, spec, size, visit, every = true) {
  const s = open(variant, ...size);
  for (let tick = 0; tick <= spec.ticks; tick++) {
    if (tick) {
      const [a, b] = spec.dt_pattern[(tick - 1) % spec.dt_pattern.length];
      s.world.time += a / b;
      s.door.update();
    }
    if (every) {
      s.render();
      visit(s, tick);
    }
    for (const input of spec.inputs) if (input.tick === tick) apply(s, input);
  }
  return s;
}

window.door = {
  revision: THREE.REVISION,
  variants: Object.keys(VARIANTS),

  record(variant, spec) {
    const out = { id: spec.id, samples: 0, t: [], angle: [], tip_along: [], tip_swing: [], lever: [], doorway_blocked: [], state: [] };
    const s = play(variant, spec, [160, 90, false], (scene) => {
      const o = observe(scene);
      out.t.push(round(scene.world.time, 6));
      out.angle.push(round(o.angle, 5));
      out.tip_along.push(round(o.along, 5));
      out.tip_swing.push(round(o.swing, 5));
      out.lever.push(round(o.lever, 3));
      out.doorway_blocked.push(o.blocked);
      out.state.push(STATES.indexOf(o.state));
    });
    out.samples = out.t.length;
    for (const channel of ['lever', 'doorway_blocked', 'state']) out[channel] = { rle: runs(out[channel]) };
    out.events = s.events.map(([t, name]) => [round(t, 6), name]);
    const error = renderer.getContext().getError();
    if (error) console.error(`WebGL error ${error}`);
    console.log(`scenario ${variant} ${spec.id}: ${out.samples} samples, ${out.events.length} events`);
    return out;
  },

  /** Plays up to a tick at presentation size and reports the observed pose. */
  show(variant, spec, tick, width, height) {
    const s = play(variant, { ...spec, ticks: tick, inputs: spec.inputs.filter((i) => i.tick < tick) }, [width, height, true], null, false);
    s.render();
    return { ...observe(s), time: s.world.time, events: s.events };
  },

  save(variant) {
    const { frame } = buildDoor(VARIANTS[variant].scene);
    frame.updateMatrixWorld(true); // toJSON stores local matrices, which are stale until the first update
    return JSON.stringify(frame.toJSON());
  },

  async reopen(url) {
    let errors = 0;
    let frame = null;
    const complain = console.error;
    console.error = (...args) => { errors++; complain(...args); };
    try {
      const response = await fetch(url, { cache: 'no-store' });
      frame = new THREE.ObjectLoader().parse(await response.json());
      return measureAsset(frame, errors, response.ok);
    } finally {
      console.error = complain;
    }
  },
};

function live() {
  const $ = (id) => document.getElementById(id);
  const size = () => [innerWidth, innerHeight, true];
  const s = open('threejs', ...size());
  let last = null;
  let seen = 0;
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  const fit = () => {
    const { camera } = s.room;
    renderer.setSize(innerWidth, innerHeight, false);
    camera.aspect = innerWidth / innerHeight;
    // A narrow window keeps the door and the switch in view by widening the angle.
    camera.fov = 2 * THREE.MathUtils.radToDeg(Math.atan(Math.tan(THREE.MathUtils.degToRad(17)) * Math.max(1, 1.15 / camera.aspect)));
    // Room for the card: lift the picture on tall windows.
    if (camera.aspect < 1) camera.setViewOffset(innerWidth, innerHeight, 0, innerHeight * 0.12, innerWidth, innerHeight);
    else camera.clearViewOffset();
    camera.updateProjectionMatrix();
  };
  addEventListener('resize', fit);
  fit();
  $('press').onclick = () => s.door.press();
  $('reset').onclick = () => { s.door.reset(); placeObstacle(s.room.post, null); $('obstacle').setAttribute('aria-pressed', 'false'); };
  $('obstacle').onclick = (e) => {
    const on = s.door.obstacle === null && s.door.state === 'open';
    s.door.obstruct(on ? 14.0625 : null);
    placeObstacle(s.room.post, on ? 14.0625 : null, true);
    e.currentTarget.setAttribute('aria-pressed', String(on));
  };
  renderer.setAnimationLoop((now) => {
    s.world.time += last === null ? 0 : Math.min((now - last) / 1000, 0.25);
    last = now;
    s.door.update();
    s.render();
    const o = observe(s);
    $('angle').textContent = `${o.angle.toFixed(1)}°`;
    $('state').textContent = o.state;
    $('way').textContent = o.blocked ? 'blocked' : 'clear';
    $('obstacle').disabled = o.state !== 'open' && s.door.obstacle === null;
    if (s.events.length !== seen) {
      seen = s.events.length;
      $('log').replaceChildren(...s.events.slice(-4).map(([t, name]) => Object.assign(document.createElement('li'), { textContent: `${t.toFixed(2)} s  ${name.replace('_', ' ')}` })));
    }
  });
}

document.body.classList.toggle('harness', harness);
if (!harness) live();
window.__ready = true;

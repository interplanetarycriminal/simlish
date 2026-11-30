// Observations of the running scene graph. Everything is measured from world matrices and a ray cast, never from door state.
import * as THREE from 'three';
import { PANEL } from './scene.mjs';

const deg = THREE.MathUtils.radToDeg;

/** The contract's axes, taken from the frame node as it stands in the world. */
function basis(frame) {
  const e = frame.matrixWorld.elements;
  const axis = (i, sign) => new THREE.Vector3(e[i], e[i + 1], e[i + 2]).normalize().multiplyScalar(sign);
  return { origin: new THREE.Vector3().setFromMatrixPosition(frame.matrixWorld), along: axis(0, 1), up: axis(4, 1), swing: axis(8, -1) };
}

export function measurePanelAngle(door) {
  const b = basis(door.frame);
  const e = door.panel.matrixWorld.elements;
  const x = new THREE.Vector3(e[0], e[1], e[2]);
  return deg(Math.atan2(x.dot(b.swing), x.dot(b.along)));
}

export function measureTip(door) {
  const b = basis(door.frame);
  const tip = new THREE.Vector3(PANEL.width / 2, 0, 0).applyMatrix4(door.panel.matrixWorld).sub(b.origin);
  return [tip.dot(b.along), tip.dot(b.swing)];
}

export function measureLever(door) {
  const b = basis(door.frame);
  const end = new THREE.Vector3(0, 0, 0.06).applyMatrix4(door.lever.matrixWorld).sub(new THREE.Vector3().setFromMatrixPosition(door.leverPivot.matrixWorld));
  return deg(Math.atan2(end.dot(b.up), -end.dot(b.swing)));
}

const ray = new THREE.Raycaster();

/** Does a straight line through the middle of the doorway meet the panel first? */
export function measureBlocked(door, solids) {
  const from = door.frame.localToWorld(new THREE.Vector3(0.45, 1, 1));
  const to = door.frame.localToWorld(new THREE.Vector3(0.45, 1, -1));
  ray.set(from, to.clone().sub(from).normalize());
  ray.near = 0;
  ray.far = from.distanceTo(to);
  const hit = ray.intersectObjects(solids, true)[0];
  for (let node = hit?.object; node; node = node.parent) if (node === door.panel) return true;
  return false;
}

/** Measurements of the saved and reloaded door group, under the ids the contract uses. */
export function measureAsset(frame, reloadErrors, reopened) {
  frame.updateMatrixWorld(true);
  const get = (name) => frame.getObjectByName(name);
  const door = { frame, hinge: get('hinge'), panel: get('panel'), leverPivot: get('leverpivot'), lever: get('lever') };
  const box = new THREE.Box3();
  door.panel.geometry.computeBoundingBox();
  box.copy(door.panel.geometry.boundingBox);
  const toHinge = door.hinge.matrixWorld.clone().invert().multiply(door.panel.matrixWorld);
  box.applyMatrix4(toHinge);
  let missing = 0;
  frame.traverse((n) => { if (n.isMesh && (!n.geometry?.attributes?.position?.count || !n.material)) missing++; });
  const value = (v, unit) => ({ value: v, unit });
  const round = (v) => Math.round(v * 1e6) / 1e6;
  return {
    'asset.panel_width': value(round(box.max.x - box.min.x), 'm'),
    'asset.panel_height': value(round(box.max.y - box.min.y), 'm'),
    'asset.panel_thickness': value(round(box.max.z - box.min.z), 'm'),
    'asset.hinge_to_near_edge': value(round(Math.abs(box.min.x)), 'm'),
    'asset.panel_parent': value(door.panel.parent.name, 'name'),
    'asset.hinge_parent': value(door.hinge.parent.name, 'name'),
    'asset.lever_parent': value(door.lever.parent.name, 'name'),
    'asset.rest_angle': value(round(measurePanelAngle(door)), 'deg'),
    'asset.rest_lever': value(round(measureLever(door)), 'deg'),
    'asset.missing_references': value(missing, 'count'),
    'asset.reload_errors': value(reloadErrors, 'count'),
    'asset.panel_solid': value(measureBlocked(door, [door.panel]), 'bool'),
    'asset.reopened_from_disk': value(reopened, 'bool'),
  };
}

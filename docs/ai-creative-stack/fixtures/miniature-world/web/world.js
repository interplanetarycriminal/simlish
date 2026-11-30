// One manifest in, one world out. apply(state) poses everything from plain numbers; nothing here keeps its own clock.
import { THREE, enu, col, clamp, mix, smooth, stream, makeTextures, surface, shared, triangleCount } from './kit.js';
import { sampler, buildLand, buildMeadow } from './land.js';
import { readRoom, buildHouse, roofOf } from './house.js';
import { GENERATORS } from './props.js';
import { Figure } from './figure.js';
import { Kite } from './kite.js';
import { buildSky } from './sky.js';
import { makeTree } from '../../../kit/treeforge/lib/tree.mjs';
import { buildLevel, windUniforms } from '../../../kit/treeforge/lib/three-tree.mjs';
import { strength } from '../../../kit/treeforge/lib/wind.mjs';

export function deepFreeze(o) { if (o && typeof o === 'object' && !Object.isFrozen(o)) { Object.freeze(o); Object.values(o).forEach(deepFreeze); } return o; }
export async function loadManifest(url = new URL('../world/manifest.json', import.meta.url)) { const r = await fetch(url); const text = await r.text(); return { manifest: deepFreeze(JSON.parse(text)), text }; }
export const QUALITY = { film: { grass: 1, lod: 0, shadow: 4096, tex: 1 }, high: { grass: 1, lod: 0, shadow: 2048, tex: 1 }, low: { grass: 0.45, lod: 1, shadow: 1024, tex: 1 }, export: { grass: 0.01, lod: 2, shadow: 256, tex: 1 } };
const RAD = Math.PI / 180;

/** World transform of a placement, in the runtime frame. */
export function placementMatrix(m, room, ground, id) {
  const p = m.placements.find((q) => q.id === id), [x, y, z] = p.position, rd = Array.isArray(p.rotation_deg) ? p.rotation_deg : [0, 0, p.rotation_deg || 0];
  // Manifest rotations are about x, then y, then z in the parent frame (east, north, up); up is the runtime's y, north its -z.
  const M = new THREE.Matrix4().makeRotationY(rd[2] * RAD).multiply(new THREE.Matrix4().makeRotationZ(-rd[1] * RAD)).multiply(new THREE.Matrix4().makeRotationX(rd[0] * RAD)), s = p.scale || 1; M.scale(new THREE.Vector3(s, s, s));
  if (p.parent === 'world') { const h = p.support === 'terrain' && p.snap ? ground(x, y) + z - (p.embed_m || 0) : z; M.setPosition(enu(x, y, h)); return M; }
  if (p.parent === room.id) { M.setPosition(enu(room.origin[0] + x, room.origin[1] + y, room.z0 + z)); return M; }
  M.setPosition(enu(x, y, z)); return placementMatrix(m, room, ground, p.parent).multiply(M);
}

export function buildWorld(manifest, { quality = 'film', instancing = true } = {}) {
  const seed = manifest.seed, room = readRoom(manifest), tex = makeTextures(seed), wind = windUniforms(THREE), Q = QUALITY[quality];
  const ctx = { manifest, seed, room, tex, wind, quality: Q, pal: (k) => col(manifest.palette[k] || k), instancing };
  const cache = new Map(), memo = (k, f) => { if (!cache.has(k)) cache.set(k, f()); return cache.get(k); };
  const maps = { wood: tex.wood, plaster: tex.plaster, cloth: tex.cloth, stone: tex.stone };
  const opt = { wood: { roughness: 0.68 }, matte: { roughness: 0.85 }, cloth: { roughness: 0.95 }, metal: { roughness: 0.42, metalness: 0.55 }, stone: { roughness: 0.95 }, plaster: { roughness: 0.95 } };
  const glow = memo('glow', () => new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.6, emissive: '#ffffff', emissiveIntensity: 0.0 })); glow.onBeforeCompile = (s) => { s.uniforms.uGlow = ctx.glowLevel; s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform float uGlow;').replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance = diffuseColor.rgb * uGlow;'); };
  ctx.glowLevel = { value: 0.8 };
  const glass = memo('glass', () => { const g = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.12, metalness: 0, transparent: true, opacity: 0.22, depthWrite: false, emissive: '#ffb765', emissiveIntensity: 0 }); return g; });
  ctx.glass = glass;
  const factory = (variant) => (kind) => (kind === 'glow' ? glow : kind === 'glass' ? glass : memo(`${variant}:${kind}`, () => surface({ map: maps[kind] || null, ...opt[kind], ...(variant === 'in' ? { inside: 1, bake: true } : variant === 'move' ? { inside: 2 } : {}) })));
  ctx.materialIn = factory('in'); ctx.materialOut = factory('out'); ctx.materialMove = factory('move');
  ctx.instancedIn = (k, side) => memo(`inst-in:${k}:${side}`, () => surface({ map: maps[k] || null, ...opt[k], inside: 1, side: side || THREE.FrontSide }));
  ctx.instancedMove = (k, side) => memo(`inst-mv:${k}:${side}`, () => surface({ map: maps[k] || null, ...opt[k], inside: 2, side: side || THREE.FrontSide }));
  ctx.clothDouble = memo('clothDouble', () => surface({ map: tex.cloth, roughness: 0.95, inside: 2, side: THREE.DoubleSide, wrap: 0.12 }));
  ctx.sail = (t) => surface({ map: t, roughness: 0.85, inside: 2, side: THREE.DoubleSide, wrap: 0.30 });
  ctx.plain = (c) => surface({ roughness: 0.9, inside: 2, vertexColors: false, color: c });
  ctx.material = ctx.materialMove; ctx.instanced = ctx.instancedMove;

  const scene = new THREE.Scene(); scene.fog = new THREE.Fog('#e9ede2', 34, 230);
  const objects = new Map(), world = { scene, manifest, room, objects, ctx };
  const land = buildLand(ctx); scene.add(land.group); const ground = land.ground; world.ground = ground; world.land = land;
  const house = buildHouse(ctx); scene.add(house.group); world.house = house; world.roof = roofOf(room);
  scene.add(buildMeadow(ctx, land));
  const bakeMesh = (o) => { if (!o.isMesh || o.isInstancedMesh || !o.material.userData?.bake) return; o.updateWorldMatrix(true, false); const g = o.geometry.clone().applyMatrix4(o.matrixWorld); ctx.bake(g); o.geometry.setAttribute('aBake', g.attributes.aBake); };
  const assetOf = (id) => manifest.assets.find((a) => a.id === id);
  // Trees are grown here from the manifest's seed, by the same modules that export their GLB.
  const trees = new Map();
  for (const p of manifest.placements) {
    const a = assetOf(p.asset), gen = a.extras.generator, M = placementMatrix(manifest, room, ground, p.id); let g = null;
    if (gen === 'treeforge') {
      const t = memo(`tree:${a.id}`, () => makeTree(a.extras.params)); const at = new THREE.Vector3().setFromMatrixPosition(M), yaw = (p.rotation_deg || 0) * RAD;
      // The wind shader works in tree space, so turn the wind's root into a phase and counter-rotate its direction below.
      g = buildLevel(THREE, t, t.levels[Q.lod], windFor(yaw), { root: [at.x, at.z] }); trees.set(p.id, { tree: t, group: g });
      for (const c of g.children) { const mat = c.material, prev = mat.onBeforeCompile; if (c.name !== 'leaves') continue; mat.roughness = 1; mat.onBeforeCompile = (s, r) => { prev(s, r); s.uniforms.uSunDir = shared.uSunDir; s.uniforms.uSunCol = shared.uSunCol; s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform vec3 uSunDir, uSunCol;').replace('#include <aomap_fragment>', '#include <aomap_fragment>\n{ vec3 nw = inverseTransformDirection(normal, viewMatrix); vec3 vd = inverseTransformDirection(normalize(vViewPosition), viewMatrix); float th = pow(clamp(dot(-vd, uSunDir) * .5 + .5, 0., 1.), 2.); reflectedLight.directDiffuse += diffuseColor.rgb * uSunCol * (.05 + .20 * th * clamp(dot(-nw, uSunDir) * .6 + .5, 0., 1.)); }'); }; mat.customProgramCacheKey = () => 'lull-leaves'; }
    } else if (gen === 'kite') { world.kite = new Kite(ctx, a.extras.params); world.kite.benchMatrix = M; scene.add(world.kite.root, world.kite.world); objects.set(p.id, world.kite.root); continue; } else {
      const inside = (() => { let q = p; while (q.parent !== 'world' && q.parent !== room.id) q = manifest.placements.find((x) => x.id === q.parent); return q.parent === room.id; })();
      const c = { ...ctx, material: inside ? ctx.materialIn : ctx.materialMove, instanced: inside ? ctx.instancedIn : ctx.instancedMove };
      if (['hanging_kite', 'wind_chime', 'bunting', 'pendant_lamp'].includes(gen)) { c.material = ctx.materialMove; c.instanced = ctx.instancedMove; }
      g = GENERATORS[gen](c, a.extras.params, p);
    }
    g.name = p.id; g.applyMatrix4(M); scene.add(g); g.updateMatrixWorld(true); g.traverse(bakeMesh); objects.set(p.id, g);
    g.traverse((o) => { o.userData.placement = p.id; });
  }
  function windFor(yaw) { // per-tree uniforms that rotate the wind into the tree's frame
    const w = windUniforms(THREE); (world.treeWinds ||= []).push({ w, yaw }); return w;
  }
  ctx.leafSources = ['hawthorn', 'birch'].map((id) => { const o = objects.get(id), t = trees.get(id).tree, c = t.skel.center; return new THREE.Vector3(c[0], c[1], c[2]).applyMatrix4(o.matrixWorld); });
  const sky = buildSky(ctx); scene.add(sky.group); world.sky = sky;
  // Curtains in the open east window.
  const ew = room.openings.find((o) => o.id === 'east-window');
  const curtains = [0, 1].map((k) => {
    const cols = 14, rows = 14, w = k === 0 ? 0.24 : 0.40, n = (cols + 1) * (rows + 1), g = new THREE.BufferGeometry(), idx = []; for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) { const a = j * (cols + 1) + i; idx.push(a, a + cols + 1, a + 1, a + 1, a + cols + 1, a + cols + 2); }
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 3), 3)); g.setAttribute('normal', new THREE.BufferAttribute(new Float32Array(n * 3), 3)); g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(n * 2), 2)); const c = ctx.pal('ivory').lerp(ctx.pal('apricot'), 0.25), cc = new Float32Array(n * 3); for (let i = 0; i < n; i++) { cc[i * 3] = c.r; cc[i * 3 + 1] = c.g; cc[i * 3 + 2] = c.b; } g.setAttribute('color', new THREE.BufferAttribute(cc, 3)); g.setIndex(idx);
    const mesh = new THREE.Mesh(g, ctx.clothDouble); mesh.name = `curtain${k}`; mesh.castShadow = mesh.receiveShadow = true; mesh.frustumCulled = false; scene.add(mesh);
    return { mesh, set: (s, t) => { const p = g.attributes.position, y0 = k === 0 ? ew.p0[1] - 0.10 : ew.p1[1] + 0.10, dir = k === 0 ? 1 : -1; for (let j = 0; j <= rows; j++) for (let i = 0; i <= cols; i++) { const u = i / cols, f = j / rows, fold = 0.028 * Math.sin(u * Math.PI * 7 + k) * (0.6 + 0.4 * f), b = s * f * f * (0.16 + 0.24 * u) * (1 + 0.35 * Math.sin(t * 3.1 + u * 2 + k * 1.3 - f * 2)), y = y0 + dir * u * w * (1 - 0.10 * s * f) + dir * 0.05 * s * f * f * Math.sin(t * 2.3 + k), z = 2.22 - f * 1.02 + b * 0.35; p.setXYZ(j * (cols + 1) + i, room.ix1 - 0.075 + fold - b, z, -y); } p.needsUpdate = true; g.computeVertexNormals(); } };
  });
  world.people = {
    tilly: new Figure({ ...ctx, instanced: ctx.instancedMove }, { id: 'tilly', dress: 'slate', top: 'mustard', hair: 'silver_hair', apron: true, bun: true, glasses: true, scarf: true }),
    visitor: new Figure({ ...ctx, instanced: ctx.instancedMove }, { id: 'visitor', dress: 'teal', top: 'teal', hair: 'walnut', cap: 'slate', scale: 0.82 }),
  };
  scene.add(world.people.tilly.root, world.people.visitor.root); world.people.visitor.root.visible = false;
  // Lights
  const L = Object.fromEntries(manifest.lights.map((l) => [l.id, l])), sunDir = enu(...L.sun.direction).negate().normalize();
  const sun = new THREE.DirectionalLight('#fff', 1), hemi = new THREE.HemisphereLight('#fff', '#888', 1); sun.castShadow = true; sun.shadow.mapSize.set(Q.shadow, Q.shadow); sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.025; sun.shadow.radius = 2.2;
  scene.add(sun, sun.target, hemi); world.sun = sun;
  shared.uLampPos.value.copy(enu(...L['pendant-light'].position)); shared.uLampColor.value.set(L['pendant-light'].color); shared.uSunDir.value.copy(sunDir);
  const base = { dir: [manifest.extras.wind.dir[0], -manifest.extras.wind.dir[1]], speed: manifest.extras.wind.speed, base: manifest.extras.wind.base, gusts: [] };
  world.windBase = base;
  const windDir3 = new THREE.Vector3(base.dir[0], 0, base.dir[1]).normalize(); world.windDir3 = windDir3;
  const anchors = (world.anchors = {});
  anchors.benchTop = new THREE.Vector3().setFromMatrixPosition(objects.get('workbench').matrixWorld).add(new THREE.Vector3(0, assetOf('workbench').extras.params.size[2], 0));
  const chimeO = objects.get('chime'), bun = objects.get('bunting').getObjectByName('flags'), bulb = objects.get('pendant').getObjectByName('bulb');
  const Mx = new THREE.Matrix4(), Qx = new THREE.Quaternion(), Ex = new THREE.Euler(0, 0, 0, 'YXZ');

  /**
   * state: { t, hour, wind: {base, gusts}, door 0..1, lamp 0..1, chimes: [times], shadow: {center, radius}, people: {tilly, visitor}, kite, cutaway }
   */
  world.apply = (s) => {
    const t = s.t, W = { ...base, ...s.wind }; world.wind = W;
    wind.set(W, t);
    for (const { w, yaw } of world.treeWinds) { const c = Math.cos(yaw), n = Math.sin(yaw), d = [W.dir[0] * c - W.dir[1] * n, W.dir[0] * n + W.dir[1] * c]; w.set({ ...W, dir: d }, t); w.uniforms.uWindDir.value.set(...d); }
    const h = clamp(s.hour);
    sun.color.copy(col(L.sun.extras.dawn.color).lerp(col(L.sun.color), smooth(0, 0.8, h))); sun.intensity = mix(L.sun.extras.dawn.intensity, L.sun.intensity, smooth(0.05, 1, h));
    hemi.color.copy(col(L.sky.extras.dawn.color).lerp(col(L.sky.color), h)); hemi.groundColor.copy(col(L.sky.extras.dawn.ground_color).lerp(col(L.sky.ground_color), h)); hemi.intensity = mix(L.sky.extras.dawn.intensity, L.sky.intensity, h) * 1.02;
    shared.uSunCol.value.copy(sun.color).multiplyScalar(sun.intensity);
    const sh = s.shadow || { center: [0, 0, 1], radius: 13 }, c = enu(...sh.center); sun.target.position.copy(c); sun.position.copy(c).addScaledVector(sunDir, 40); const sc = sun.shadow.camera; sc.left = sc.bottom = -sh.radius; sc.right = sc.top = sh.radius; sc.near = 1; sc.far = 90; sc.updateProjectionMatrix(); sun.target.updateMatrixWorld(); sun.shadow.normalBias = 0.012 + 0.0014 * sh.radius;
    shared.uDoor.value = s.door; const lamp = s.lamp; shared.uLampOn.value = lamp * L['pendant-light'].intensity * (1 + 0.012 * Math.sin(t * 9.1)); bulb.material.emissiveIntensity = lamp * 5.5;
    glass.emissiveIntensity = lamp * mix(1.05, 0.14, smooth(0, 0.5, h)); glass.opacity = 0.22 + 0.26 * lamp * (1 - 0.75 * h);
    ctx.glowLevel.value = mix(1.5, 0.75, h);
    const day = sun.intensity / L.sun.intensity; shared.uBounce.value.set(0.30, 0.235, 0.165).multiplyScalar(0.20 + 0.95 * day + 0.10 * s.door).add(new THREE.Color(0.20, 0.135, 0.07).multiplyScalar(lamp * 0.55));
    const { mist } = sky.set(t, h, sunDir, W); scene.fog.color.copy(mist); scene.fog.near = mix(22, 34, h); scene.fog.far = mix(150, 240, h);
    house.door.rotation.y = house.swing * s.door;
    const insideWind = clamp(0.25 * s.door * strength(W, t, -1.5, 3) + 0.55 * strength(W, t, 2.9, 0));
    curtains.forEach((q) => q.set(clamp(strength(W, t, 2.9, 0) * 1.15), t));
    for (const id of ['kite-a', 'kite-b', 'kite-c', 'kite-d']) { const g = objects.get(id).getObjectByName('swing'), k = id.charCodeAt(5); g.rotation.set(insideWind * 0.16 * Math.sin(t * 2.1 + k), 0.10 * Math.sin(t * 0.7 + k * 1.9) * (0.3 + insideWind), insideWind * 0.13 * Math.sin(t * 1.7 + k * 0.7)); }
    // Chime: pushed by the wind, struck by hand or by a gust.
    const cw = strength(W, t, chimeO.position.x, chimeO.position.z), piv = chimeO.getObjectByName('swing'); let ring = 0; for (const tr of s.chimes || []) if (t >= tr) ring += Math.exp(-(t - tr) / 1.1) * Math.sin((t - tr) * 11); piv.rotation.set(0.05 * cw * Math.sin(t * 2.7) + ring * 0.10, 0.25 * cw * Math.sin(t * 1.3), 0.06 * cw * Math.sin(t * 2.2 + 1) + cw * 0.05 + ring * 0.20);
    for (let i = 0; i < 5; i++) piv.getObjectByName(`tube${i}`).rotation.set((ring * 0.35 + cw * 0.10) * Math.sin(t * (6 + i * 0.7) + i), 0, (ring * 0.35 + cw * 0.10) * Math.cos(t * (5.3 + i * 0.9) + i * 2)); const cl = piv.getObjectByName('clapper'); cl.rotation.set(ring * 0.6, cw * 2.0 * Math.sin(t * 1.9), ring * 0.8 + cw * 0.35);
    // Bunting
    const bp = objects.get('bunting').position; bun.userData.spots.forEach((q, i) => { const s2 = strength(W, t, bp.x + q.p.x, bp.z + q.p.z), side = Math.sign(Math.sin(q.yaw) * W.dir[0] + Math.cos(q.yaw) * W.dir[1]) || 1, a = side * (clamp(s2 * 1.25) * 1.15 + (0.04 + 0.30 * clamp(s2)) * Math.sin(t * (5.1 + (i % 3)) + q.ph)); Ex.set(-a, q.yaw, 0, 'YXZ'); Qx.setFromEuler(Ex); Mx.compose(q.p, Qx, new THREE.Vector3(1, 1, 1)); bun.setMatrixAt(i, Mx); }); bun.instanceMatrix.needsUpdate = true;
    for (const [id, f] of Object.entries(world.people)) { const p = s.people?.[id]; f.root.visible = !!p; if (p) { f.reachError = 0; f.pose({ t, windDir: windDir3, ...p }); } }
    if (s.kite) world.poseKite(s.kite, t, W);
    house.lid.visible = !(s.cutaway > 0.5);
    for (const id of ['kite-a', 'kite-b', 'kite-c', 'kite-d']) objects.get(id).visible = !(s.cutaway > 0.5 && s.hideHanging);
  };

  // ------------------------------------------------------------------ kite
  const K = world.kite, V = (x, y, z) => new THREE.Vector3(x, y, z);
  /** On the bench: nose to the north, tipped toward the seat. */
  anchors.kiteBench = () => world.kite.benchMatrix;
  world.poseKite = (k, t, W) => {
    K.root.visible = K.world.visible = k.mode !== 'hidden'; if (k.mode === 'hidden') return;
    const s = strength(W, t, 0, 0);
    if (k.mode === 'bench') { K.root.matrixAutoUpdate = false; K.root.matrix.copy(anchors.kiteBench()); K.root.matrixWorldNeedsUpdate = true; K.setBelly(0.012); } else { K.root.matrixAutoUpdate = true; K.root.position.copy(k.at); K.root.quaternion.copy(k.quat); K.setBelly(k.belly ?? 0.06, t, k.flutter ?? 0); }
    K.setPatch(k.lift ?? 0, k.done ?? 1);
    K.root.updateMatrixWorld(true);
    if (k.needle) K.setNeedle(true, k.needle.tip, k.needle.dir, k.needle.from); else K.setNeedle(false);
    K.setTail(k.tail || null, k.tailFace || V(0, 0, 1));
    if (k.string) K.setString(k.string[0], k.string[1], k.sag ?? 0.35, k.stringR ?? 0.0045); else K.setString(null);
    void s;
  };
  world.kiteToWorld = (p) => p.clone().applyMatrix4(K.root.matrixWorld);
  world.measure = () => ({ triangles: triangleCount(scene) });
  void stream;
  return world;
}

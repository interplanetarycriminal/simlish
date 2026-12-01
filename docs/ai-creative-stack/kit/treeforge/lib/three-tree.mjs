// Three.js side: geometry, materials and wind for a tree made by tree.mjs. The caller passes its own THREE.
import { GLSL, uniformsFor } from './wind.mjs';

const attr = (THREE, a, n) => new THREE.BufferAttribute(Float32Array.from(a), n);

export function geometryOf(THREE, mesh) {
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', attr(THREE, mesh.position, 3));
  g.setAttribute('normal', attr(THREE, mesh.normal, 3));
  g.setAttribute('uv', attr(THREE, mesh.uv, 2));
  g.setAttribute('color', attr(THREE, mesh.color, 4));
  g.setAttribute('_wind', attr(THREE, mesh.wind, 4));
  g.setIndex(mesh.position.length / 3 > 65535 ? new THREE.Uint32BufferAttribute(mesh.index, 1) : new THREE.Uint16BufferAttribute(mesh.index, 1));
  return g;
}

export function textureOf(THREE, img, { srgb = true, clamp = false, anisotropy = 4 } = {}) {
  let data = img.data;
  if (img.channels === 3) {
    data = new Uint8Array(img.width * img.height * 4);
    for (let i = 0; i < img.width * img.height; i++) { for (let q = 0; q < 3; q++) data[i * 4 + q] = img.data[i * 3 + q]; data[i * 4 + 3] = 255; }
  }
  const t = new THREE.DataTexture(data, img.width, img.height, THREE.RGBAFormat);
  t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  t.wrapS = t.wrapT = clamp ? THREE.ClampToEdgeWrapping : THREE.RepeatWrapping;
  t.magFilter = THREE.LinearFilter; t.minFilter = THREE.LinearMipmapLinearFilter; t.generateMipmaps = true; t.anisotropy = anisotropy; t.flipY = false; t.needsUpdate = true;
  return t;
}

/** Shared wind uniforms. Call set(wind, t) once per frame; every material that used this object follows. */
export function windUniforms(THREE) {
  const u = { uWindT: { value: 0 }, uWindBase: { value: 0 }, uWindSpeed: { value: 9 }, uWindDir: { value: new THREE.Vector2(1, 0) }, uGustA: { value: [0, 1, 2, 3].map(() => new THREE.Vector4(1e6, 1, 0, 1)) }, uGustG: { value: [0, 0, 0, 0] }, uOm: { value: [0, 0, 0, 0, 0, 0] } };
  return {
    uniforms: u,
    set(wind, t) {
      const q = uniformsFor(wind, t);
      u.uWindT.value = t; u.uWindBase.value = q.uWindBase; u.uWindSpeed.value = q.uWindSpeed; u.uWindDir.value.set(...q.uWindDir);
      q.uGustA.forEach((g, i) => u.uGustA.value[i].set(...g)); u.uGustG.value = q.uGustG; u.uOm.value = q.uOm;
    },
  };
}

/** Patch a material so its vertices move with the wind. root is where the tree stands (instanced meshes use their matrix). */
export function applyWind(material, wind, { root = [0, 0], height = 6, gain = 1, flipBack = true } = {}) {
  const own = { uWindHeight: { value: height }, uWindGain: { value: gain }, uWindRoot: { value: root } };
  const prev = material.onBeforeCompile;
  material.onBeforeCompile = (shader, r) => {
    prev?.(shader, r);
    Object.assign(shader.uniforms, wind.uniforms, own);
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', `#include <common>\nattribute vec4 _wind;\nuniform vec2 uWindRoot;\n${GLSL}`)
      .replace('#include <begin_vertex>', `#include <begin_vertex>
#ifdef USE_INSTANCING
  { vec2 wr = vec2(instanceMatrix[3].x, instanceMatrix[3].z); vec3 wd = treeWind(position, _wind, wr); mat3 im = mat3(instanceMatrix); transformed += transpose(im) * wd / dot(im[0], im[0]); }
#else
  transformed += treeWind(position, _wind, uWindRoot);
#endif`);
    // Leaf normals point away from the foliage mass on purpose, so back faces must not flip them.
    if (!flipBack) shader.fragmentShader = shader.fragmentShader.replace('#include <normal_fragment_begin>', '#include <normal_fragment_begin>\n#ifdef DOUBLE_SIDED\n  normal = normalize(vNormal);\n#endif');
  };
  material.customProgramCacheKey = () => `treeforge-wind-${flipBack}`;
  return own;
}

/** One level of a tree as a Group of two meshes (bark, leaves). Instanced when instances are given. */
export function buildLevel(THREE, tree, level, wind, { root = [0, 0], instances = null, shadows = true, gain = 1, alphaToCoverage = false, tint = null } = {}) {
  const group = new THREE.Group(), H = tree.sp.height;
  const bark = new THREE.MeshStandardMaterial({ map: textureOf(THREE, tree.barkTexture.color), normalMap: textureOf(THREE, tree.barkTexture.normal, { srgb: false }), vertexColors: true, roughness: 0.95 });
  const parts = [[level.wood.mesh, bark, null]];
  if (level.leaves.cards) {
    const map = textureOf(THREE, tree.leafTexture, { clamp: true });
    const leaf = new THREE.MeshStandardMaterial({ map, vertexColors: true, roughness: 0.8, alphaTest: 0.42, side: THREE.DoubleSide, alphaToCoverage });
    if (tint) leaf.color.set(tint);
    parts.push([level.leaves, leaf, new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, map, alphaTest: 0.42, side: THREE.DoubleSide })]);
  }
  for (const [mesh, mat, depthMat] of parts) {
    const g = geometryOf(THREE, mesh);
    applyWind(mat, wind, { root, height: H, gain, flipBack: false });
    const depth = depthMat || new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking });
    applyWind(depth, wind, { root, height: H, gain });
    let m;
    if (instances) {
      m = new THREE.InstancedMesh(g, mat, instances.length);
      const M = new THREE.Matrix4(), q = new THREE.Quaternion(), up = new THREE.Vector3(0, 1, 0);
      instances.forEach((o, i) => { M.compose(new THREE.Vector3(o.x, o.y, o.z), q.setFromAxisAngle(up, o.yaw), new THREE.Vector3(o.scale, o.scale, o.scale)); m.setMatrixAt(i, M); });
      m.computeBoundingSphere();
    } else m = new THREE.Mesh(g, mat);
    m.customDepthMaterial = depth; m.castShadow = shadows; m.receiveShadow = shadows; m.frustumCulled = false;
    m.name = depthMat ? 'leaves' : 'bark';
    group.add(m);
  }
  return group;
}

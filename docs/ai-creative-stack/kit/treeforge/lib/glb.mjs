// PNG and GLB 2.0 writers from the file format specifications. Node only (zlib).
import { deflateSync } from 'node:zlib';

const CRC = (() => { const t = new Uint32Array(256); for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
const crc = (buf) => { let c = 0xffffffff; for (const b of buf) c = CRC[(c ^ b) & 255] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; };

export function encodePng({ width, height, channels, data }) {
  const type = { 1: 0, 3: 2, 4: 6 }[channels], stride = width * channels;
  const raw = Buffer.alloc((stride + 1) * height);
  for (let y = 0; y < height; y++) {
    let best = null, bestSum = Infinity, bestF = 0;
    for (const f of [0, 1, 2, 4]) {
      const line = Buffer.alloc(stride); let sum = 0;
      for (let x = 0; x < stride; x++) {
        const v = data[y * stride + x], a = x >= channels ? data[y * stride + x - channels] : 0, b = y ? data[(y - 1) * stride + x] : 0, c = x >= channels && y ? data[(y - 1) * stride + x - channels] : 0;
        let p = 0;
        if (f === 1) p = a; else if (f === 2) p = b; else if (f === 4) { const q = a + b - c, pa = Math.abs(q - a), pb = Math.abs(q - b), pc = Math.abs(q - c); p = pa <= pb && pa <= pc ? a : pb <= pc ? b : c; }
        const d = (v - p) & 255; line[x] = d; sum += d < 128 ? d : 256 - d;
      }
      if (sum < bestSum) { bestSum = sum; best = line; bestF = f; }
    }
    raw[y * (stride + 1)] = bestF; best.copy(raw, y * (stride + 1) + 1);
  }
  const chunk = (name, body) => { const out = Buffer.alloc(12 + body.length); out.writeUInt32BE(body.length, 0); out.write(name, 4, 'latin1'); body.copy(out, 8); out.writeUInt32BE(crc(out.subarray(4, 8 + body.length)), 8 + body.length); return out; };
  const head = Buffer.alloc(13); head.writeUInt32BE(width, 0); head.writeUInt32BE(height, 4); head[8] = 8; head[9] = type;
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', head), chunk('IDAT', deflateSync(raw, { level: 9 })), chunk('IEND', Buffer.alloc(0))]);
}

const FLOAT = 5126, USHORT = 5123, UINT = 5125, UBYTE = 5121, BYTE = 5120;
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));

/**
 * scenes: [{ name, nodes: [{ name, translation?, rotation?, scale?, extras?, parts: [{ mesh, material }] , instances? }] }]
 * mesh: { position, normal, uv, color, wind, index } as flat arrays. Attributes are packed tightly:
 * float positions, byte normals (KHR_mesh_quantization), ubyte colors, ushort _WIND.
 */
export function writeGlb({ scenes, materials, images, asset = {}, lod = null }) {
  const bin = []; let size = 0;
  const views = [], accessors = [], meshes = [], nodes = [];
  const push = (buf, target) => { const pad = (4 - (size % 4)) % 4; if (pad) { bin.push(Buffer.alloc(pad)); size += pad; } views.push({ buffer: 0, byteOffset: size, byteLength: buf.length, ...(target ? { target } : {}) }); bin.push(buf); size += buf.length; return views.length - 1; };
  const acc = (o) => { accessors.push(o); return accessors.length - 1; };
  const floats = (a, n, type, minmax = false) => {
    const f = Float32Array.from(a), o = { bufferView: push(Buffer.from(f.buffer), 34962), componentType: FLOAT, count: a.length / n, type };
    if (minmax) { o.min = Array(n).fill(Infinity); o.max = Array(n).fill(-Infinity); for (let i = 0; i < f.length; i++) { const k = i % n; o.min[k] = Math.min(o.min[k], f[i]); o.max[k] = Math.max(o.max[k], f[i]); } }
    return acc(o);
  };
  const seen = new Map();
  const meshOf = (parts, name) => {
    const prims = parts.map(({ mesh: m, material }) => {
      const nv = m.position.length / 3;
      const nb = Buffer.alloc(nv * 4), cb = Buffer.alloc(nv * 4), wb = Buffer.alloc(nv * 8);
      for (let i = 0; i < nv; i++) {
        for (let k = 0; k < 3; k++) nb.writeInt8(clamp(Math.round(m.normal[i * 3 + k] * 127), -127, 127), i * 4 + k);
        for (let k = 0; k < 4; k++) cb[i * 4 + k] = clamp(Math.round(m.color[i * 4 + k] * 255), 0, 255);
        for (let k = 0; k < 4; k++) wb.writeUInt16LE(clamp(Math.round(m.wind[i * 4 + k] * 65535), 0, 65535), i * 8 + k * 2);
      }
      const strided = (buf, stride, o) => { const v = push(buf, 34962); views[v].byteStride = stride; return acc({ bufferView: v, count: nv, ...o }); };
      const attributes = {
        POSITION: floats(m.position, 3, 'VEC3', true),
        NORMAL: strided(nb, 4, { componentType: BYTE, normalized: true, type: 'VEC3' }),
        TEXCOORD_0: floats(m.uv, 2, 'VEC2'),
        COLOR_0: strided(cb, 4, { componentType: UBYTE, normalized: true, type: 'VEC4' }),
        _WIND: strided(wb, 8, { componentType: USHORT, normalized: true, type: 'VEC4' }),
      };
      const big = nv > 65535, idx = big ? Uint32Array.from(m.index) : Uint16Array.from(m.index);
      const indices = acc({ bufferView: push(Buffer.from(idx.buffer, idx.byteOffset, idx.byteLength), 34963), componentType: big ? UINT : USHORT, count: idx.length, type: 'SCALAR' });
      return { attributes, indices, material };
    });
    meshes.push({ name, primitives: prims });
    return meshes.length - 1;
  };
  const ext = new Set(['KHR_mesh_quantization']);
  const outScenes = scenes.map((s) => ({
    name: s.name,
    nodes: s.nodes.map((n) => {
      const key = n.meshKey || n.name;
      if (!seen.has(key)) seen.set(key, meshOf(n.parts, key));
      const node = { name: n.name, mesh: seen.get(key) };
      for (const k of ['translation', 'rotation', 'scale', 'extras']) if (n[k]) node[k] = n[k];
      if (n.instances) {
        ext.add('EXT_mesh_gpu_instancing');
        node.extensions = { EXT_mesh_gpu_instancing: { attributes: { TRANSLATION: floats(n.instances.translation, 3, 'VEC3'), ROTATION: floats(n.instances.rotation, 4, 'VEC4'), SCALE: floats(n.instances.scale, 3, 'VEC3') } } };
      }
      nodes.push(node); return nodes.length - 1;
    }),
  }));
  if (lod) { // LOD node names, finest first, then the screen coverage at which each takes over
    ext.add('MSFT_lod');
    const ids = lod.names.map((nm) => nodes.findIndex((n) => n.name === nm));
    nodes[ids[0]].extensions = { ...(nodes[ids[0]].extensions || {}), MSFT_lod: { ids: ids.slice(1) } };
    nodes[ids[0]].extras = { ...(nodes[ids[0]].extras || {}), MSFT_screencoverage: lod.coverage };
  }
  const textures = [], gltfImages = images.map((img) => ({ name: img.name, mimeType: 'image/png', bufferView: push(img.png) }));
  gltfImages.forEach((_, i) => textures.push({ source: i, sampler: images[i].clamp ? 1 : 0 }));
  const json = {
    asset: { version: '2.0', generator: 'treeforge', ...asset },
    extensionsUsed: [...ext], extensionsRequired: ['KHR_mesh_quantization', ...(ext.has('EXT_mesh_gpu_instancing') ? ['EXT_mesh_gpu_instancing'] : [])],
    scene: 0, scenes: outScenes, nodes, meshes, materials, textures,
    samplers: [{ magFilter: 9729, minFilter: 9987, wrapS: 10497, wrapT: 10497 }, { magFilter: 9729, minFilter: 9987, wrapS: 33071, wrapT: 33071 }],
    images: gltfImages, accessors, bufferViews: views, buffers: [{ byteLength: size + ((4 - (size % 4)) % 4) }],
  };
  let jb = Buffer.from(JSON.stringify(json)); if (jb.length % 4) jb = Buffer.concat([jb, Buffer.alloc(4 - (jb.length % 4), 32)]);
  let bb = Buffer.concat(bin); if (bb.length % 4) bb = Buffer.concat([bb, Buffer.alloc(4 - (bb.length % 4))]);
  const head = Buffer.alloc(12); head.writeUInt32LE(0x46546c67, 0); head.writeUInt32LE(2, 4); head.writeUInt32LE(12 + 8 + jb.length + 8 + bb.length, 8);
  const ch = (len, type) => { const b = Buffer.alloc(8); b.writeUInt32LE(len, 0); b.writeUInt32LE(type, 4); return b; };
  return Buffer.concat([head, ch(jb.length, 0x4e4f534a), jb, ch(bb.length, 0x004e4942), bb]);
}

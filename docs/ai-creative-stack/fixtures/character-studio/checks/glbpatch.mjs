// Minimal GLB reader and writer used to plant defects in copies of the delivery GLB. The original is never changed.
import { readFileSync, writeFileSync } from 'node:fs';

export function readGlb(path) {
  const b = readFileSync(path), n = b.readUInt32LE(12);
  const json = JSON.parse(b.subarray(20, 20 + n).toString());
  const o = 20 + n, bin = Buffer.from(b.subarray(o + 8, o + 8 + b.readUInt32LE(o)));
  return { json, bin };
}

export function writeGlb(path, { json, bin }) {
  let head = Buffer.from(JSON.stringify(json));
  head = Buffer.concat([head, Buffer.alloc((4 - (head.length % 4)) % 4, 0x20)]);
  const out = Buffer.alloc(28);
  out.write('glTF', 0); out.writeUInt32LE(2, 4); out.writeUInt32LE(28 + head.length + bin.length, 8);
  out.writeUInt32LE(head.length, 12); out.write('JSON', 16);
  const mid = Buffer.alloc(8);
  mid.writeUInt32LE(bin.length, 0); mid.write('BIN', 4); mid[7] = 0;
  writeFileSync(path, Buffer.concat([out.subarray(0, 20), head, mid, bin]));
}

/** A live Float32 view of an animation channel: { times, values } for a node and path in a clip. */
export function channel({ json, bin }, clip, node, path) {
  const a = json.animations.find((x) => x.name === clip);
  const c = a.channels.find((x) => json.nodes[x.target.node].name === node && x.target.path === path);
  const s = a.samplers[c.sampler];
  const view = (i) => { const ac = json.accessors[i], bv = json.bufferViews[ac.bufferView]; return { acc: ac, f: new Float32Array(bin.buffer, bin.byteOffset + (bv.byteOffset || 0) + (ac.byteOffset || 0), bv.byteLength / 4) }; };
  return { times: view(s.input), values: view(s.output) };
}

export const nodeNamed = ({ json }, name) => json.nodes.find((n) => n.name === name);

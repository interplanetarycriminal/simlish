"""GLB (glTF 2.0 binary) reader and writer: node tree, skins, skinned meshes, animation append.

Appending an animation never rewrites existing bytes: the original BIN chunk is kept as an exact prefix.
"""
import json
import struct

import numpy as np

from . import BadInput
from . import quat as Q
from .skeleton import Skeleton

CTYPE = {5120: ("i1", 1), 5121: ("u1", 1), 5122: ("<i2", 2), 5123: ("<u2", 2), 5125: ("<u4", 4), 5126: ("<f4", 4)}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
NORM = {5120: 127.0, 5121: 255.0, 5122: 32767.0, 5123: 65535.0}


class Glb:
    def __init__(self, js, bin_=b""):
        self.js, self.bin = js, bin_

    @classmethod
    def read(cls, path):
        try:
            with open(path, "rb") as fh:
                raw = fh.read()
        except OSError as e:
            raise BadInput(f"cannot read {path}: {e}")
        if len(raw) < 20 or raw[:4] != b"glTF":
            raise BadInput("not a GLB file")
        _, version, total = struct.unpack("<4sII", raw[:12])
        if version != 2 or total > len(raw):
            raise BadInput(f"GLB version {version}, declared length {total}, file length {len(raw)}")
        pos, js, bin_ = 12, None, b""
        while pos + 8 <= total:
            n, kind = struct.unpack("<II", raw[pos:pos + 8])
            body = raw[pos + 8:pos + 8 + n]
            if kind == 0x4E4F534A:
                js = json.loads(body.decode("utf-8"))
            elif kind == 0x004E4942:
                bin_ = body
            pos += 8 + n + (-n % 4)
        if js is None:
            raise BadInput("GLB has no JSON chunk")
        for b in js.get("buffers", [])[:1]:
            if "uri" in b:
                raise BadInput("external buffers are not supported; pack the file as one GLB")
            bin_ = bin_[:b["byteLength"]]
        return cls(js, bin_)

    def accessor(self, k):
        a = self.js["accessors"][k]
        if "sparse" in a:
            raise BadInput("sparse accessors are not supported")
        dt, size = CTYPE[a["componentType"]]
        n, c = a["count"], NCOMP[a["type"]]
        if "bufferView" not in a:
            return np.zeros((n, c))
        v = self.js["bufferViews"][a["bufferView"]]
        start = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        stride = v.get("byteStride") or c * size
        buf = np.frombuffer(self.bin, np.uint8, count=stride * (n - 1) + c * size, offset=start)
        idx = np.arange(n)[:, None] * stride + np.arange(c * size)[None]
        arr = buf[idx].copy().view(dt).reshape(n, c)
        if a.get("normalized"):
            return np.maximum(arr.astype(float) / NORM[a["componentType"]], -1.0)
        return arr

    def add_view(self, data, target=None):
        self.bin += bytes(-len(self.bin) % 4)
        v = {"buffer": 0, "byteOffset": len(self.bin), "byteLength": len(data)}
        if target:
            v["target"] = target
        self.bin += data
        self.js.setdefault("bufferViews", []).append(v)
        return len(self.js["bufferViews"]) - 1

    def add_accessor(self, arr, ctype, kind, minmax=False, normalized=False, target=None):
        arr = np.ascontiguousarray(arr, dtype=CTYPE[ctype][0])
        flat = arr.reshape(len(arr), -1)
        a = {"bufferView": self.add_view(arr.tobytes(), target), "componentType": ctype, "count": len(arr), "type": kind}
        if normalized:
            a["normalized"] = True
        if minmax:
            a["min"], a["max"] = flat.min(0).tolist(), flat.max(0).tolist()
        self.js.setdefault("accessors", []).append(a)
        return len(self.js["accessors"]) - 1

    def write(self, path):
        self.js["buffers"] = [{"byteLength": len(self.bin)}] if self.bin else []
        if not self.bin:
            self.js.pop("buffers")
        body = json.dumps(self.js, separators=(",", ":"), allow_nan=False).encode("utf-8")
        body += b" " * (-len(body) % 4)
        bin_ = self.bin + bytes(-len(self.bin) % 4)
        chunks = struct.pack("<II", len(body), 0x4E4F534A) + body
        if bin_:
            chunks += struct.pack("<II", len(bin_), 0x004E4942) + bin_
        with open(path, "wb") as fh:
            fh.write(struct.pack("<4sII", b"glTF", 2, 12 + len(chunks)) + chunks)

    # ------------------------------------------------------------------ node tree

    def skeleton(self):
        """Every node as a Skeleton, parents first. Returns (Skeleton, node index per joint)."""
        nodes = self.js.get("nodes", [])
        parent = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}
        order, todo = [], [i for i in range(len(nodes)) if i not in parent]
        while todo:
            i = todo.pop(0)
            order.append(i)
            todo = list(nodes[i].get("children", [])) + todo
        if len(order) != len(nodes):
            raise BadInput("the node graph has a cycle")
        at = {n: k for k, n in enumerate(order)}
        t, r, s, names = [], [], [], []
        for i in order:
            n = nodes[i]
            names.append(n.get("name", f"node{i}"))
            tt, rr, ss = trs(n, names[-1])
            t.append(tt)
            r.append(rr)
            s.append(ss)
        sk = Skeleton(names, [at[parent[i]] if i in parent else -1 for i in order], np.array(t, float).reshape(-1, 3),
                      np.array(r, float).reshape(-1, 4), np.array(s, float))
        return sk, order

    def skinned(self):
        """Yield (skin, primitive) for every skinned primitive."""
        for n in self.js.get("nodes", []):
            if "mesh" in n and "skin" in n:
                for p in self.js["meshes"][n["mesh"]]["primitives"]:
                    yield self.js["skins"][n["skin"]], p

    def add_animation(self, name, times, rotations, translation=None):
        """rotations {node index: (F,4)}; translation (node index, (F,3)) or None. LINEAR sampling."""
        for node in list(rotations) + ([translation[0]] if translation else []):
            n = self.js["nodes"][node]
            if "matrix" in n:  # an animated node may not carry a matrix
                tt, rr, ss = trs(n, n.get("name", node))
                n.pop("matrix")
                n["translation"], n["rotation"], n["scale"] = [float(x) for x in tt], [float(x) for x in rr], [float(ss)] * 3
        tin = self.add_accessor(np.asarray(times, "<f4")[:, None], 5126, "SCALAR", minmax=True)
        samplers, channels = [], []

        def add(node, path, arr, kind):
            samplers.append({"input": tin, "output": self.add_accessor(arr, 5126, kind), "interpolation": "LINEAR"})
            channels.append({"sampler": len(samplers) - 1, "target": {"node": node, "path": path}})

        for node, q in rotations.items():
            add(node, "rotation", q, "VEC4")
        if translation:
            add(translation[0], "translation", translation[1], "VEC3")
        self.js.setdefault("animations", []).append({"name": name, "channels": channels, "samplers": samplers})


def trs(n, name):
    """Local translation, rotation and uniform scale of a node. Non-uniform or negative scale is refused."""
    if "matrix" in n:
        m = np.array(n["matrix"], float).reshape(4, 4).T
        lens = np.linalg.norm(m[:3, :3], axis=0)
        if np.ptp(lens) > 1e-4 * lens.max() or np.linalg.det(m[:3, :3]) <= 0:
            raise BadInput(f"node {name!r} has non-uniform, sheared or negative scale in its matrix; apply scale first")
        rot = m[:3, :3] / lens.mean()
        if np.abs(rot.T @ rot - np.eye(3)).max() > 1e-4:
            raise BadInput(f"node {name!r} has shear in its matrix; apply transforms first")
        return m[:3, 3], Q.from_matrix(rot), lens.mean()
    s = np.array(n.get("scale", [1, 1, 1]), float)
    if np.ptp(s) > 1e-4 * np.abs(s).max() or s.min() <= 0:
        raise BadInput(f"node {name!r} has non-uniform or negative scale {s.tolist()}; apply scale first")
    return np.array(n.get("translation", [0, 0, 0]), float), Q.normalize(n.get("rotation", [0, 0, 0, 1])), s.mean()

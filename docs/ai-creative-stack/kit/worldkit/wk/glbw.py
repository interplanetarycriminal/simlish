"""GLB writer. Geometry comes in as world or asset ENU meters and leaves as glTF Y-up: (x, y, z) -> (x, z, -y)."""
import json
import math
import struct

import numpy as np

A = np.array([[1.0, 0, 0], [0, 0, 1], [0, -1, 0]])      # ENU to Y-up. A proper rotation: det +1, so handedness is kept


def to_yup(V):
    return np.asarray(V, float) @ A.T


def quat(R):
    """Unit quaternion (x, y, z, w) of a rotation matrix."""
    t = np.trace(R)
    if t > 0:
        s = math.sqrt(t + 1) * 2
        q = [(R[2, 1] - R[1, 2]) / s, (R[0, 2] - R[2, 0]) / s, (R[1, 0] - R[0, 1]) / s, s / 4]
    else:
        i = int(np.argmax(np.diag(R)))
        j, k = (i + 1) % 3, (i + 2) % 3
        s = math.sqrt(max(R[i, i] - R[j, j] - R[k, k] + 1, 1e-30)) * 2
        q = [0, 0, 0, (R[k, j] - R[j, k]) / s]
        q[i], q[j], q[k] = s / 4, (R[j, i] + R[i, j]) / s, (R[k, i] + R[i, k]) / s
    q = np.array(q)
    return (q / np.linalg.norm(q) * (1 if q[3] >= 0 else -1)).tolist()


def srgb_linear(h):
    c = np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def crease_normals(V, F, deg=38.0):
    """Split vertices so faces within deg of each other share a smooth normal. Returns V, N, F."""
    T = V[F]
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    ar = np.linalg.norm(n, axis=1)
    keep = ar > 1e-18
    F, n, ar = F[keep], n[keep], ar[keep]
    u = n / ar[:, None]
    _, pos = np.unique(np.round(V, 7), axis=0, return_inverse=True)
    pos = pos.ravel()
    at = {}
    for f, tri in enumerate(F):
        for v in tri:
            at.setdefault(pos[v], []).append(f)
    c = math.cos(math.radians(deg))
    out, P, N, G = {}, [], [], []
    for f, tri in enumerate(F):
        g = []
        for v in tri:
            fs = at[pos[v]]
            s = n[f].copy() if len(fs) == 1 else n[fs][u[fs] @ u[f] >= c].sum(0)
            s /= max(np.linalg.norm(s), 1e-30)
            k = (pos[v], *np.round(s, 4))
            if k not in out:
                out[k] = len(P)
                P.append(V[v])
                N.append(s)
            g.append(out[k])
        G.append(g)
    return np.array(P), np.array(N), np.array(G)


class Glb:
    def __init__(self, generator="ai-creative-stack kit/worldkit"):
        self.js = {"asset": {"version": "2.0", "generator": generator}, "scene": 0, "scenes": [{"nodes": []}], "nodes": [], "meshes": [], "materials": [], "accessors": [], "bufferViews": [], "buffers": []}
        self.bin = bytearray()
        self.mats = {}

    def _view(self, data, target=None):
        while len(self.bin) % 4:
            self.bin.append(0)
        v = {"buffer": 0, "byteOffset": len(self.bin), "byteLength": len(data)}
        if target:
            v["target"] = target
        self.bin += data
        self.js["bufferViews"].append(v)
        return len(self.js["bufferViews"]) - 1

    def _acc(self, a, kind, ctype, target, minmax=False):
        rec = {"bufferView": self._view(a.tobytes(), target), "componentType": ctype, "count": len(a), "type": kind}
        if minmax:
            rec["min"], rec["max"] = a.min(0).tolist(), a.max(0).tolist()
        self.js["accessors"].append(rec)
        return len(self.js["accessors"]) - 1

    def texture(self, data, mime="image/png"):
        js = self.js
        js.setdefault("images", []).append({"bufferView": self._view(data), "mimeType": mime})
        js.setdefault("samplers", []) or js["samplers"].append({"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071})
        js.setdefault("textures", []).append({"source": len(js["images"]) - 1, "sampler": 0})
        return len(js["textures"]) - 1

    def material(self, key, color="#ffffff", roughness=0.9, metallic=0.0, emissive=None, opacity=1.0, double=False, texture=None, name=None):
        if key not in self.mats:
            m = {"name": name or str(key), "pbrMetallicRoughness": {"baseColorFactor": [*map(float, srgb_linear(color)), float(opacity)], "metallicFactor": float(metallic), "roughnessFactor": float(roughness)}}
            if texture is not None:
                m["pbrMetallicRoughness"]["baseColorTexture"] = {"index": texture}
            if emissive:
                m["emissiveFactor"] = list(map(float, srgb_linear(emissive)))
            if opacity < 1:
                m["alphaMode"] = "BLEND"
            if double:
                m["doubleSided"] = True
            self.js["materials"].append(m)
            self.mats[key] = len(self.js["materials"]) - 1
        return self.mats[key]

    def mesh(self, name, parts, smooth=38.0):
        """parts: list of dicts with V (ENU), F, material index, optional N (ENU), uv, crease=False to keep vertices."""
        prims = []
        for p in parts:
            V, F, N, uv = np.asarray(p["V"], float), np.asarray(p["F"], int), p.get("N"), p.get("uv")
            if N is None and uv is None:
                V, N, F = crease_normals(V, F, smooth)
            elif N is None:
                T = V[F]
                n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
                N = np.zeros_like(V)
                for k in range(3):
                    np.add.at(N, F[:, k], n)
                N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-30)
            if not len(F):
                continue
            if not np.isfinite(V).all():
                raise ValueError(f"mesh {name}: coordinates are not finite")
            at = {"POSITION": self._acc(to_yup(V).astype("<f4"), "VEC3", 5126, 34962, True), "NORMAL": self._acc(to_yup(N).astype("<f4"), "VEC3", 5126, 34962)}
            if uv is not None:
                at["TEXCOORD_0"] = self._acc(np.asarray(uv, "<f4"), "VEC2", 5126, 34962)
            ix = F.astype("<u2" if len(V) < 65535 else "<u4").ravel()
            prims.append({"attributes": at, "indices": self._acc(ix, "SCALAR", 5123 if ix.dtype.itemsize == 2 else 5125, 34963), "material": p["material"]})
        if not prims:
            return None
        self.js["meshes"].append({"name": name, "primitives": prims})
        return len(self.js["meshes"]) - 1

    def node(self, name, parent=None, mesh=None, position=None, R=None, scale=None, extras=None):
        n = {"name": name}
        if mesh is not None:
            n["mesh"] = mesh
        if position is not None and np.abs(position).max() > 0:
            n["translation"] = to_yup(position).tolist()
        if R is not None and np.abs(R - np.eye(3)).max() > 1e-12:
            n["rotation"] = quat(A @ R @ A.T)
        if scale is not None and tuple(scale) != (1.0, 1.0, 1.0):
            n["scale"] = [float(scale[0]), float(scale[2]), float(scale[1])]
        if extras:
            n["extras"] = {"worldkit": extras}
        self.js["nodes"].append(n)
        i = len(self.js["nodes"]) - 1
        if parent is None:
            self.js["scenes"][0]["nodes"].append(i)
        else:
            self.js["nodes"][parent].setdefault("children", []).append(i)
        return i

    def save(self, path):
        while len(self.bin) % 4:
            self.bin.append(0)
        js = {k: v for k, v in self.js.items() if v != []}
        if len(self.bin):
            js["buffers"] = [{"byteLength": len(self.bin)}]
        j = json.dumps(js, separators=(",", ":"), allow_nan=False).encode()
        j += b" " * (-len(j) % 4)
        body = struct.pack("<II", len(j), 0x4E4F534A) + j
        if len(self.bin):
            body += struct.pack("<II", len(self.bin), 0x004E4942) + bytes(self.bin)
        data = struct.pack("<III", 0x46546C67, 2, 12 + len(body)) + body
        with open(path, "wb") as fh:
            fh.write(data)
        return len(data)

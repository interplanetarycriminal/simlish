"""A second reading of every file, kept apart from the solver on purpose.

Nothing here imports the solver, its parsers or its quaternion code. BVH is read by regular expressions, GLB by struct,
rotations go through scipy, and forward kinematics multiplies 4x4 matrices. The gate measures with this module only.
"""
import json
import re
import struct
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation, Slerp


def mat(rot=None, pos=None, scale=1.0, n=None):
    shape = (4, 4) if n is None else (n, 4, 4)
    m = np.zeros(shape)
    m[..., 3, 3] = 1
    m[..., :3, :3] = (np.eye(3) if rot is None else rot) * scale
    if pos is not None:
        m[..., :3, 3] = pos
    return m


# ---------------------------------------------------------------------------------------------- BVH

class Clip:
    """Global 4x4 matrices per frame for a named tree, with the rest pose."""

    def __init__(self, names, parents, local, rest_local, fps):
        self.names, self.parents, self.local, self.rest_local, self.fps = names, parents, local, rest_local, fps

    def world(self, local=None):
        local = self.local if local is None else local
        out = np.empty_like(local)
        for j, p in enumerate(self.parents):
            out[:, j] = local[:, j] if p < 0 else out[:, p] @ local[:, j]
        return out

    def rest_world(self):
        return self.world(self.rest_local[None])[0]

    @property
    def duration(self):
        return (len(self.local) - 1) / self.fps

    def local_at(self, times):
        """Interpolated local matrices: scipy Slerp for rotations, linear for translations."""
        times = np.clip(np.asarray(times, float), 0, self.duration)
        grid = np.arange(len(self.local)) / self.fps
        out = np.empty((len(times),) + self.local.shape[1:])
        for j in range(self.local.shape[1]):
            rot = Slerp(grid, Rotation.from_matrix(self.local[:, j, :3, :3]))(times).as_matrix()
            pos = np.stack([np.interp(times, grid, self.local[:, j, a, 3]) for a in range(3)], 1)
            out[:, j] = mat(rot, pos, n=len(times))
        return out


def read_bvh(path):
    text = Path(path).read_text(encoding="utf-8")
    head, _, tail = text.partition("MOTION")
    toks = re.findall(r"ROOT|JOINT|End\s+Site|\{|\}|OFFSET[^\n]*|CHANNELS[^\n]*|[^\s{}]+", head, flags=re.I)
    names, parents, offsets, channels, path_stack, i = [], [], [], [], [], 0
    end = False
    while i < len(toks):
        t = toks[i]
        up = t.upper()
        if up in ("ROOT", "JOINT"):
            label = []
            while toks[i + 1] != "{":
                i += 1
                label.append(toks[i])
            names.append(" ".join(label))
            parents.append(path_stack[-1] if path_stack else -1)
            offsets.append(None), channels.append([])
            nxt = len(names) - 1
        elif up.startswith("END"):
            end, nxt = True, None
        elif t == "{":
            path_stack.append(nxt)
        elif t == "}":
            if path_stack.pop() is None:
                end = False
        elif up.startswith("OFFSET") and not end:
            offsets[path_stack[-1]] = [float(x) for x in t.split()[1:4]]
        elif up.startswith("CHANNELS"):
            channels[path_stack[-1]] = t.split()[2:]
        i += 1
    frames = int(re.search(r"Frames:\s*(\d+)", tail).group(1))
    ft = float(re.search(r"Frame Time:\s*(\S+)", tail).group(1))
    nums = np.array(tail[re.search(r"Frame Time:\s*\S+", tail).end():].split(), float).reshape(frames, -1)
    J = len(names)
    local = np.empty((frames, J, 4, 4))
    col = 0
    for j in range(J):
        pos = np.tile(np.array(offsets[j], float), (frames, 1))
        rot = np.tile(np.eye(3), (frames, 1, 1))
        for c in channels[j]:
            axis = "xyz".index(c[0].lower())
            if c.lower().endswith("position"):
                pos[:, axis] = nums[:, col]
            else:  # Rodrigues about one coordinate axis
                a = np.radians(nums[:, col])
                k = np.zeros((3, 3))
                k[(axis + 2) % 3, (axis + 1) % 3], k[(axis + 1) % 3, (axis + 2) % 3] = 1, -1
                r = np.eye(3) + np.sin(a)[:, None, None] * k + (1 - np.cos(a))[:, None, None] * (k @ k)
                rot = rot @ r
            col += 1
        local[:, j] = mat(rot, pos, n=frames)
    rest = np.stack([mat(None, o) for o in offsets])
    return Clip(names, parents, local, rest, 1.0 / ft)


def read_track_positions(path):
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    return d["joints"], d["parents"], np.array(d["rest"], float), np.array(d["frames"], float), float(d["fps"])


# ---------------------------------------------------------------------------------------------- GLB

class GlbClip:
    TYPES = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
    WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}

    def __init__(self, path, clip=None):
        raw = Path(path).read_bytes()
        magic, _, _ = struct.unpack_from("<III", raw, 0)
        assert magic == 0x46546C67, "not a GLB"
        jlen, _ = struct.unpack_from("<II", raw, 12)
        self.g = json.loads(raw[20:20 + jlen])
        self.blob = raw[20 + jlen + 8:] if len(raw) > 20 + jlen + 8 else b""
        nodes = self.g.get("nodes", [])
        self.names = [n.get("name", f"node{i}") for i, n in enumerate(nodes)]
        self.parents = [-1] * len(nodes)
        for i, n in enumerate(nodes):
            for c in n.get("children", []):
                self.parents[c] = i
        self.order = sorted(range(len(nodes)), key=self._depth)
        anims = self.g.get("animations", [])
        self.anim = None
        if anims:
            hits = [a for a in anims if clip is None or a.get("name") == clip]
            self.anim = hits[-1] if hits else None
        self.channels, self.times = {}, np.zeros(0)
        if self.anim:
            for c in self.anim["channels"]:
                s = self.anim["samplers"][c["sampler"]]
                self.channels[(c["target"]["node"], c["target"]["path"])] = (
                    self.array(s["input"])[:, 0].astype(float), self.array(s["output"]).astype(float), s.get("interpolation", "LINEAR"))
            self.times = max((v[0] for v in self.channels.values()), key=len)

    def _depth(self, i):
        d = 0
        while self.parents[i] >= 0:
            i, d = self.parents[i], d + 1
        return d

    def array(self, k):
        a = self.g["accessors"][k]
        bv = self.g["bufferViews"][a["bufferView"]]
        dt, w = np.dtype(self.TYPES[a["componentType"]]).newbyteorder("<"), self.WIDTH[a["type"]]
        out = np.ndarray((a["count"], w), dt, self.blob, bv.get("byteOffset", 0) + a.get("byteOffset", 0),
                         (bv.get("byteStride", dt.itemsize * w), dt.itemsize)).copy()
        if a.get("normalized"):
            out = out / float(np.iinfo(self.TYPES[a["componentType"]]).max)
        return out

    def rest_local(self, i):
        n = self.g["nodes"][i]
        if "matrix" in n:
            return np.array(n["matrix"], float).reshape(4, 4).T
        s = np.diag(list(n.get("scale", [1, 1, 1])) + [1.0])
        m = mat(Rotation.from_quat(n.get("rotation", [0, 0, 0, 1])).as_matrix(), n.get("translation", [0, 0, 0]))
        return m @ s

    def local_at(self, i, times):
        n = self.g["nodes"][i]
        F = len(times)
        out = np.tile(self.rest_local(i), (F, 1, 1))
        rot, pos, sc = self.channels.get((i, "rotation")), self.channels.get((i, "translation")), self.channels.get((i, "scale"))
        if rot is None and pos is None and sc is None:
            return out
        R = (Rotation.from_quat(np.tile(n.get("rotation", [0, 0, 0, 1]), (F, 1))) if rot is None else
             Slerp(rot[0], Rotation.from_quat(rot[1]))(np.clip(times, rot[0][0], rot[0][-1]))).as_matrix()
        P = (np.tile(n.get("translation", [0, 0, 0]), (F, 1)).astype(float) if pos is None else
             np.stack([np.interp(times, pos[0], pos[1][:, a]) for a in range(3)], 1))
        S = (np.tile(n.get("scale", [1, 1, 1]), (F, 1)).astype(float) if sc is None else
             np.stack([np.interp(times, sc[0], sc[1][:, a]) for a in range(3)], 1))
        out = mat(R, P, n=F)
        out[:, :3, :3] *= S[:, None, :]
        return out

    def world(self, times=None, rest=False):
        times = np.zeros(1) if rest else (self.times if times is None else np.asarray(times, float))
        out = np.empty((len(times), len(self.names), 4, 4))
        for i in self.order:
            loc = np.tile(self.rest_local(i), (len(times), 1, 1)) if rest else self.local_at(i, times)
            out[:, i] = loc if self.parents[i] < 0 else out[:, self.parents[i]] @ loc
        return out

    def skinned(self):
        """[(skin, joints (V,4), weights (V,4), positions (V,3), inverse binds (J,4,4))] for every skinned primitive."""
        out = []
        for n in self.g.get("nodes", []):
            if "mesh" not in n or "skin" not in n:
                continue
            sk = self.g["skins"][n["skin"]]
            for p in self.g["meshes"][n["mesh"]]["primitives"]:
                at = p["attributes"]
                ib = (self.array(sk["inverseBindMatrices"]).reshape(-1, 4, 4).swapaxes(1, 2).astype(float)
                      if "inverseBindMatrices" in sk else np.tile(np.eye(4), (len(sk["joints"]), 1, 1)))
                w = self.array(at["WEIGHTS_0"]).astype(float)
                out.append((sk, self.array(at["JOINTS_0"]).astype(int), w / w.sum(1, keepdims=True),
                            self.array(at["POSITION"]).astype(float), ib))
        return out

    def skin(self, world):
        """Linear blend skinning: (F, V, 3) positions and the dominant node per vertex."""
        allp, dom = [], []
        for sk, ji, w, v, ib in self.skinned():
            node = np.array(sk["joints"])
            M = world[:, node] @ ib[None]  # (F, J, 4, 4)
            h = np.concatenate([v, np.ones((len(v), 1))], 1)
            p = np.zeros((len(world), len(v), 3))
            for c in range(4):
                p += w[None, :, c, None] * np.einsum("fvij,vj->fvi", M[:, ji[:, c]], h)[..., :3]
            allp.append(p)
            dom.append(node[ji[np.arange(len(v)), w.argmax(1)]])
        if not allp:
            return np.zeros((len(world), 0, 3)), np.zeros(0, int)
        return np.concatenate(allp, 1), np.concatenate(dom)


# ---------------------------------------------------------------------------------------------- frames

def axes(spec):
    """3x3 matrix taking file axes to canonical ones (left +X, up +Y, forward +Z), and meters per unit."""
    vec = {"X": [1, 0, 0], "Y": [0, 1, 0], "Z": [0, 0, 1]}
    get = lambda k: np.array(vec[spec[k][1]], float) * (-1 if spec[k][0] == "-" else 1)
    u, f = get("up"), get("forward")
    lft = np.cross(u, f)
    if spec.get("handedness", "right") == "left":
        lft = -lft
    unit = {"m": 1, "cm": .01, "mm": .001, "in": .0254, "ft": .3048}
    return np.vstack([lft, u, f]), float(unit.get(spec["units"], spec["units"]))


def canonical(world, C, unit):
    """Change of basis on global matrices: positions scaled, rotations conjugated (scale in the 3x3 is divided out)."""
    out = np.array(world, float)
    r = world[..., :3, :3]
    s = np.cbrt(np.abs(np.linalg.det(r)))[..., None, None]
    out[..., :3, :3] = C @ (r / s) @ C.T
    out[..., :3, 3] = unit * (world[..., :3, 3] @ C.T)
    return out

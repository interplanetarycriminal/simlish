"""A node tree with translation, rotation and uniform scale per node, plus motion on it."""
from dataclasses import dataclass, field

import numpy as np

from . import BadInput
from . import quat as Q


@dataclass
class Skeleton:
    names: list
    parents: list  # index of the parent, -1 for a root; parents always come before children
    t: np.ndarray  # (J, 3) rest local translation
    r: np.ndarray  # (J, 4) rest local rotation
    s: np.ndarray  # (J,) rest local uniform scale
    ends: dict = field(default_factory=dict)  # joint index -> list of end-site offsets, local

    def __post_init__(self):
        for j, p in enumerate(self.parents):
            if p >= j:
                raise BadInput(f"joint {self.names[j]!r} comes before its parent")

    def index(self, name):
        hits = [i for i, n in enumerate(self.names) if n == name]
        if not hits:
            raise BadInput(f"no joint named {name!r}; joints are: {', '.join(map(str, self.names))}")
        if len(hits) > 1:
            raise BadInput(f"{len(hits)} joints are named {name!r}; the map needs unique names")
        return hits[0]

    def ancestors(self, j):
        out = []
        while self.parents[j] >= 0:
            j = self.parents[j]
            out.append(j)
        return out

    def rest_motion(self, frames=1):
        return np.tile(self.t, (frames, 1, 1)), np.tile(self.r, (frames, 1, 1))

    def fk(self, lt, lr):
        """lt (F,J,3), lr (F,J,4) to global position, rotation, scale. Scale is uniform and constant."""
        F, J = lr.shape[:2]
        gp, gr, gs = np.empty((F, J, 3)), np.empty((F, J, 4)), np.empty(J)
        for j, p in enumerate(self.parents):
            if p < 0:
                gp[:, j], gr[:, j], gs[j] = lt[:, j], lr[:, j], self.s[j]
            else:
                gp[:, j] = gp[:, p] + Q.rotate(gr[:, p], lt[:, j] * gs[p])
                gr[:, j] = Q.mul(gr[:, p], lr[:, j])
                gs[j] = gs[p] * self.s[j]
        return gp, gr, gs

    def rest_fk(self):
        gp, gr, gs = self.fk(*self.rest_motion())
        return gp[0], gr[0], gs


@dataclass
class Motion:
    skel: Skeleton
    lt: np.ndarray  # (F, J, 3)
    lr: np.ndarray  # (F, J, 4)
    fps: float

    @property
    def frames(self):
        return len(self.lr)

    @property
    def duration(self):
        return (self.frames - 1) / self.fps

    def fk(self):
        return self.skel.fk(self.lt, self.lr)

    def slice(self, a, b):
        return Motion(self.skel, self.lt[a:b], self.lr[a:b], self.fps)

    def resample(self, times):
        """Slerp rotations and interpolate translations linearly at the given times in seconds."""
        x = np.clip(np.asarray(times, float) * self.fps, 0, self.frames - 1)
        i = np.minimum(np.floor(x + 1e-9).astype(int), max(self.frames - 2, 0))
        j = np.minimum(i + 1, self.frames - 1)
        u = np.clip(x - i, 0, 1)
        lr = Q.slerp(self.lr[i], self.lr[j], np.broadcast_to(u[:, None], (len(x), self.lr.shape[1])))
        lt = self.lt[i] * (1 - u)[:, None, None] + self.lt[j] * u[:, None, None]
        return lt, lr


AXES = {"+X": (1, 0, 0), "-X": (-1, 0, 0), "+Y": (0, 1, 0), "-Y": (0, -1, 0), "+Z": (0, 0, 1), "-Z": (0, 0, -1)}
UNITS = {"m": 1.0, "cm": 0.01, "mm": 0.001, "in": 0.0254, "ft": 0.3048}


class Frame:
    """Conversion between a file's own frame and the canonical one: meters, +Y up, facing +Z, left is +X."""

    def __init__(self, spec, what):
        missing = [k for k in ("units", "up", "forward") if k not in spec]
        if missing:
            raise BadInput(f"{what}: units, up and forward must be stated; missing {', '.join(missing)}")
        u, f = AXES.get(spec["up"]), AXES.get(spec["forward"])
        if u is None or f is None:
            raise BadInput(f"{what}: up and forward must be one of {', '.join(AXES)}")
        if np.dot(u, f) != 0:
            raise BadInput(f"{what}: up {spec['up']} and forward {spec['forward']} are not perpendicular")
        hand = spec.get("handedness", "right")
        if hand not in ("right", "left"):
            raise BadInput(f"{what}: handedness must be right or left")
        units = spec["units"]
        ok_number = isinstance(units, (int, float)) and not isinstance(units, bool) and units > 0
        if units not in UNITS and not ok_number:
            raise BadInput(f"{what}: units must be one of {', '.join(UNITS)} or a positive number of meters per unit")
        self.scale = float(UNITS.get(units, units))
        left = np.cross(u, f) * (1 if hand == "right" else -1)
        self.C = np.array([left, u, f], float)  # rows: canonical X, Y, Z in file axes
        self.det = float(round(np.linalg.det(self.C)))

    def vec_in(self, v):
        return np.asarray(v, float) @ self.C.T

    def pos_in(self, v):
        return self.scale * self.vec_in(v)

    def pos_out(self, v):
        return (np.asarray(v, float) @ self.C) / self.scale

    def rot_in(self, q):  # R' = C R C^T: the axis is a pseudovector, so a reflection also flips it
        q = np.asarray(q, float)
        return np.concatenate([self.det * self.vec_in(q[..., :3]), q[..., 3:]], -1)

    def rot_out(self, q):
        q = np.asarray(q, float)
        return np.concatenate([self.det * (q[..., :3] @ self.C), q[..., 3:]], -1)

    def skel_in(self, sk):
        return Skeleton(list(sk.names), list(sk.parents), self.pos_in(sk.t), self.rot_in(sk.r), sk.s.copy(),
                        {j: [self.pos_in(e) for e in v] for j, v in sk.ends.items()})

    def motion_in(self, m):
        return Motion(self.skel_in(m.skel), self.pos_in(m.lt), self.rot_in(m.lr), m.fps)

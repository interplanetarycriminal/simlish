"""Load source motion (BVH or joint-track JSON), target rigs (skinned GLB or rig JSON) and the retarget spec."""
import json
from pathlib import Path

import numpy as np

from . import BadInput, bvh
from . import quat as Q
from .gltf import Glb
from .skeleton import Frame, Motion, Skeleton

CONSENT = ("documented", "not_applicable_synthetic", "unknown", "denied", "withdrawn")
KINDS = ("text", "footage", "capture", "hand", "procedural")
BASES = ("hips", "spine", "chest", "neck", "head", "clavicle", "upperarm", "forearm", "hand", "thigh", "shin", "foot", "toe")
NEXT = {"upperarm": "forearm", "forearm": "hand", "thigh": "shin", "shin": "foot", "foot": "toe"}
DEFAULT_ALIGN = {"hips": "none", "spine": "none", "chest": "none", "neck": "none", "head": "none", "clavicle": "none",
                 "upperarm": "direction", "forearm": "direction", "hand": "inherit", "thigh": "direction",
                 "shin": "direction", "foot": "yaw", "toe": "inherit"}


def read_json(path, what):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as e:
        raise BadInput(f"cannot read {what} {path}: {e}")
    except (ValueError, UnicodeDecodeError) as e:
        raise BadInput(f"{what} {path} is not valid JSON: {e}")
    if not isinstance(data, dict):
        raise BadInput(f"{what} must be a JSON object")
    return data


def split_role(role):
    base, _, side = role.partition(".")
    return base.rstrip("0123456789"), side


def read_spec(path):
    spec = read_json(path, "spec")
    if spec.get("format") != "retarget-spec/1":
        raise BadInput("spec format must be retarget-spec/1")
    for key in ("source", "target"):
        if not isinstance(spec.get(key), dict) or not spec[key].get("file"):
            raise BadInput(f"spec.{key}.file is required")
    if not isinstance(spec.get("map"), list) or not spec["map"]:
        raise BadInput("spec.map must list bone pairs; there is no automatic mapping")
    seen = {}
    for e in spec["map"]:
        if not all(isinstance(e.get(k), str) and e[k] for k in ("role", "source")):
            raise BadInput(f"map entry {e!r} needs role, source and target")
        base, side = split_role(e["role"])
        if base not in BASES or side not in ("", "L", "R"):
            raise BadInput(f"unknown role {e['role']!r}; use {', '.join(BASES)} with an optional number and .L or .R")
        if not (isinstance(e.get("target"), str) and e["target"]) and not (base == "toe" and e.get("target") is None):
            raise BadInput(f"map entry {e['role']} needs a target; only a toe may have null (contact evidence only)")
        for k in ("role", "target"):
            if e.get(k) is None:
                continue
            if e[k] in seen.setdefault(k, set()):
                raise BadInput(f"{k} {e[k]!r} appears twice in the map")
            seen[k].add(e[k])
    consent = spec.get("consent", {}).get("status", "unknown")
    if consent not in CONSENT:
        raise BadInput(f"consent.status must be one of {', '.join(CONSENT)}, not {consent!r}")
    kind = spec.get("motion_source", {}).get("kind")
    if kind not in KINDS:
        raise BadInput(f"motion_source.kind must be stated: one of {', '.join(KINDS)}")
    if "hips" not in seen["role"]:
        raise BadInput("the map needs a hips entry; it carries the root motion")
    return spec, Path(path).resolve().parent


def load_track(path):
    d = read_json(path, "joint track")
    if d.get("format") != "joint-track/1":
        raise BadInput("joint track format must be joint-track/1")
    try:
        names, parents = list(d["joints"]), [int(p) for p in d["parents"]]
        rest, pos, fps = np.array(d["rest"], float), np.array(d["frames"], float), float(d["fps"])
    except (KeyError, ValueError, TypeError) as e:
        raise BadInput(f"joint track needs joints, parents, rest, frames and fps: {e}")
    J = len(names)
    if len(parents) != J or rest.shape != (J, 3) or pos.ndim != 3 or pos.shape[1:] != (J, 3) or len(pos) < 1:
        raise BadInput(f"joint track shapes disagree: {J} joints, rest {rest.shape}, frames {pos.shape}")
    if not (np.isfinite(pos).all() and np.isfinite(rest).all() and fps > 0):
        raise BadInput("joint track has non-finite numbers or a bad fps")
    return fit_rotations(names, parents, rest, pos, fps), {"frames": len(pos), "frame_time": 1.0 / fps}


def fit_rotations(names, parents, rest, pos, fps):
    """Rotations from joint positions. A joint with two or more children gets a rigid (Kabsch) fit. A joint with one
    child gets the shortest swing from its parent's rotation, so twist along a limb is not recovered."""
    J, F = len(names), len(pos)
    off = np.array([rest[j] - (rest[p] if p >= 0 else 0) for j, p in enumerate(parents)])
    skel = Skeleton(names, parents, off, np.tile(Q.IDENTITY, (J, 1)), np.ones(J))
    g = np.empty((F, J, 4))
    for j in range(J):
        base = g[:, parents[j]] if parents[j] >= 0 else np.tile(Q.IDENTITY, (F, 1))
        kids = [k for k in range(J) if parents[k] == j]
        a = off[kids] if kids else np.zeros((0, 3))
        if len(kids) >= 2 and np.linalg.matrix_rank(a, tol=1e-3 * max(np.abs(a).max(), 1e-12)) >= 2:
            b = pos[:, kids] - pos[:, [j]]
            u, _, vt = np.linalg.svd(np.einsum("fki,kj->fij", b, a))
            d = np.ones((F, 3))
            d[:, 2] = np.sign(np.linalg.det(u @ vt))
            g[:, j] = Q.from_matrix((u * d[:, None, :]) @ vt)
        elif kids and np.linalg.norm(a[0]) > 1e-9:
            g[:, j] = Q.mul(Q.between(Q.rotate(base, a[0]), pos[:, kids[0]] - pos[:, j]), base)
        else:
            g[:, j] = base
    lr = np.stack([g[:, j] if p < 0 else Q.mul(Q.conj(g[:, p]), g[:, j]) for j, p in enumerate(parents)], 1)
    lr = np.stack([Q.continuous(lr[:, j]) for j in range(J)], 1)
    lt = np.tile(off, (F, 1, 1))
    for j, p in enumerate(parents):
        if p < 0:
            lt[:, j] = pos[:, j]
    return Motion(skel, lt, lr, fps)


class Source:
    def __init__(self, spec, base):
        s = spec["source"]
        self.spec, self.path = s, base / s["file"]
        self.frame = Frame(s, "source")
        if self.path.suffix.lower() == ".bvh":
            self.kind, (native, self.info) = "bvh", bvh.read(self.path)
        elif self.path.suffix.lower() == ".json":
            self.kind, (native, self.info) = "joint-track", load_track(self.path)
        else:
            raise BadInput("source must be a .bvh file or a joint-track .json file")
        if not isinstance(s.get("fps"), (int, float)) or not s["fps"] > 0:
            raise BadInput("source.fps must be stated; it is checked against the file's own frame time")
        motion = self.frame.motion_in(native)
        motion.fps = float(s["fps"])
        self.frames = clip_frames(spec, motion.frames, motion.fps)
        self.motion = motion.slice(self.frames[0], self.frames[1] + 1)
        rest = s.get("rest", "offsets")
        if rest == "offsets":
            self.ref_p, self.ref_r, _ = motion.skel.rest_fk()
        elif isinstance(rest, dict) and isinstance(rest.get("frame"), int) and 0 <= rest["frame"] < motion.frames:
            gp, gr, _ = motion.fk()
            self.ref_p, self.ref_r = gp[rest["frame"]], gr[rest["frame"]]
        else:
            raise BadInput('source.rest must be "offsets" or {"frame": N}')


def clip_frames(spec, frames, fps):
    a, b = 0, frames - 1
    if "range" in spec.get("clip", {}):
        t0, t1 = spec["clip"]["range"]
        a, b = int(round(t0 * fps)), int(round(t1 * fps))
        if not 0 <= a < b < frames:
            raise BadInput(f"clip.range {t0} to {t1} s is outside the source ({(frames - 1) / fps:.3f} s)")
    if b <= a:
        raise BadInput("the clip needs at least two frames")
    return a, b


class Target:
    def __init__(self, spec, base):
        t = spec["target"]
        self.spec, self.path = t, base / t["file"]
        if self.path.suffix.lower() == ".glb":
            self.kind, self.glb = "glb", Glb.read(self.path)
        elif self.path.suffix.lower() == ".json":
            self.kind, self.glb = "rig-json", rig_to_glb(read_json(self.path, "rig"))
        else:
            raise BadInput("target must be a .glb file or a rig .json file")
        self.frame = Frame(t, "target")
        self.native, self.nodes = self.glb.skeleton()
        self.skel = self.frame.skel_in(self.native)
        self.ref_p, self.ref_r, self.ref_s = self.skel.rest_fk()
        self.verts, self.vert_joint = self._vertices()
        self.ground, self.ground_from = self._ground()

    def _vertices(self):
        """Rest positions (skinned at the node rest pose) in canonical space, with each vertex's dominant joint."""
        out, dom = [], []
        at = {n: k for k, n in enumerate(self.nodes)}
        gp, gr, gs = self.native.rest_fk()
        for skin, prim in self.glb.skinned():
            att = prim["attributes"]
            v = self.glb.accessor(att["POSITION"]).astype(float)
            ji = self.glb.accessor(att["JOINTS_0"]).astype(int)
            w = self.glb.accessor(att["WEIGHTS_0"]).astype(float)
            w = w / np.maximum(w.sum(1, keepdims=True), 1e-12)
            n = len(skin["joints"])
            ibm = np.tile(np.eye(4), (n, 1, 1))
            if "inverseBindMatrices" in skin:
                ibm = self.glb.accessor(skin["inverseBindMatrices"]).reshape(n, 4, 4).transpose(0, 2, 1).astype(float)
            p = np.zeros_like(v)
            for c in range(ji.shape[1]):
                for b in np.unique(ji[:, c]):
                    sel = ji[:, c] == b
                    k = at[skin["joints"][b]]
                    q = v[sel] @ ibm[b][:3, :3].T + ibm[b][:3, 3]
                    p[sel] += w[sel, c:c + 1] * (Q.rotate(gr[k], q * gs[k]) + gp[k])
            out.append(self.frame.pos_in(p))
            dom.append(np.array([at[skin["joints"][b]] for b in ji[np.arange(len(v)), w.argmax(1)]]))
        return (np.concatenate(out), np.concatenate(dom)) if out else (np.zeros((0, 3)), np.zeros(0, int))

    def _ground(self):
        if "ground" in self.spec:
            return float(self.spec["ground"]), "spec"
        if len(self.verts):
            return float(self.verts[:, 1].min()), "lowest skinned vertex at rest"
        return float(self.ref_p[:, 1].min()), "lowest joint at rest"


def rig_to_glb(d):
    if d.get("format") != "rig/1" or not isinstance(d.get("joints"), list) or not d["joints"]:
        raise BadInput("rig format must be rig/1 with a list of joints")
    nodes, at, roots = [], {}, []
    for k, j in enumerate(d["joints"]):
        try:
            n = {"name": j["name"], "translation": [float(x) for x in j["translation"]]}
            if "rotation" in j:
                n["rotation"] = [float(x) for x in Q.normalize(j["rotation"])]
        except (KeyError, TypeError, ValueError) as e:
            raise BadInput(f"rig joint {k} needs name and translation: {e}")
        nodes.append(n)
        p = j.get("parent")
        if p is None:
            roots.append(k)
        elif p not in at:
            raise BadInput(f"rig joint {j['name']!r}: parent {p!r} must come first")
        else:
            nodes[at[p]].setdefault("children", []).append(k)
        at[j["name"]] = k
    return Glb({"asset": {"version": "2.0", "generator": "retarget"}, "scene": 0, "scenes": [{"nodes": roots}], "nodes": nodes})

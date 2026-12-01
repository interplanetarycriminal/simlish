#!/usr/bin/env python3
"""Test retarget on synthetic motion with known answers, two unlike rigs, planted failures and three outside readers.

  python test.py            needs Blender and Chrome (BLENDER and CHROME env vars, or the usual places)
"""
import contextlib
import copy
import hashlib
import io
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.spatial.transform import Rotation as R

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
sys.path.insert(0, str(HERE))
import fixtures as X  # noqa: E402
import retarget as RT  # noqa: E402
from rt import BadInput, bvh, independent as I, load, measure as M, quat as Q, sheet, solve, viewer  # noqa: E402
from rt.contacts import detect, DEFAULTS  # noqa: E402

CHECKS, T0 = [], time.time()
NUM = {}


def check(name, ok, detail=""):
    CHECKS.append({"name": name, "pass": bool(ok), "detail": str(detail)})
    print(("PASS " if ok else "FAIL ") + name + (f"  {detail}" if detail else ""), flush=True)


def blender_path():
    for c in (os.environ.get("BLENDER"), shutil.which("blender"), "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe"):
        if c and Path(c).exists():
            return c
    return None


def status(rep, name):
    return next(c["status"] for c in rep["checks"] if c["name"] == name)


def failed(rep):
    return [c["name"] for c in rep["checks"] if c["status"] == "FAIL"]


def cli(*args):
    return subprocess.run([sys.executable, "-B", str(HERE / "retarget.py"), *map(str, args)], capture_output=True, text=True, encoding="utf-8")


# ----------------------------------------------------------------- raw GLB tampering (own bytes, no tool code)

class Raw:
    def __init__(self, path):
        raw = Path(path).read_bytes()
        n = struct.unpack_from("<I", raw, 12)[0]
        self.js = json.loads(raw[20:20 + n])
        self.bin = bytearray(raw[28 + n:])

    def slot(self, node, path):
        """(numpy view, accessor) of one animation channel's output."""
        at = {x.get("name"): i for i, x in enumerate(self.js["nodes"])}[node]
        an = self.js["animations"][-1]
        ch = next(c for c in an["channels"] if c["target"] == {"node": at, "path": path})
        return self.view(an["samplers"][ch["sampler"]]["output"])

    def view(self, k):
        a = self.js["accessors"][k]
        v = self.js["bufferViews"][a["bufferView"]]
        w = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}[a["type"]]
        return np.frombuffer(self.bin, "<f4", a["count"] * w, v.get("byteOffset", 0)).reshape(a["count"], w)

    def times(self):
        an = self.js["animations"][-1]
        return self.view(an["samplers"][0]["input"])

    def add_channel(self, node, path, values):
        at = {x.get("name"): i for i, x in enumerate(self.js["nodes"])}[node]
        self.bin += bytes(-len(self.bin) % 4)
        data = np.asarray(values, "<f4")
        self.js["bufferViews"].append({"buffer": 0, "byteOffset": len(self.bin), "byteLength": data.nbytes})
        self.bin += data.tobytes()
        self.js["accessors"].append({"bufferView": len(self.js["bufferViews"]) - 1, "componentType": 5126, "count": len(data), "type": "VEC3"})
        an = self.js["animations"][-1]
        an["samplers"].append({"input": an["samplers"][0]["input"], "output": len(self.js["accessors"]) - 1, "interpolation": "LINEAR"})
        an["channels"].append({"sampler": len(an["samplers"]) - 1, "target": {"node": at, "path": path}})

    def save(self, path):
        self.js["buffers"][0]["byteLength"] = len(self.bin)
        body = json.dumps(self.js).encode()
        body += b" " * (-len(body) % 4)
        b = bytes(self.bin) + bytes(-len(self.bin) % 4)
        raw = struct.pack("<II", len(body), 0x4E4F534A) + body + struct.pack("<II", len(b), 0x004E4942) + b
        Path(path).write_bytes(struct.pack("<III", 0x46546C67, 2, 12 + len(raw)) + raw)
        return path


def glb_world(path):
    g = I.GlbClip(path)
    return g, g.world()


def schema_errors(value, schema, where="$"):
    """The draft 2020-12 keywords the contract uses."""
    known = {"type", "const", "enum", "pattern", "minimum", "maximum", "exclusiveMinimum", "minLength", "minItems", "maxItems", "items", "required",
             "properties", "additionalProperties", "anyOf", "$schema", "$id", "title", "description"}
    errs = [f"{where}: validator does not know {k}" for k in set(schema) - known]
    if "anyOf" in schema and all(schema_errors(value, s, where) for s in schema["anyOf"]):
        errs.append(f"{where}: matches none of the alternatives")
    kinds = {"object": dict, "array": list, "string": str, "integer": int, "number": (int, float), "boolean": bool, "null": type(None)}
    if "type" in schema:
        names = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(isinstance(value, kinds[n]) and not (n in ("integer", "number") and isinstance(value, bool)) for n in names):
            return [f"{where}: not {schema['type']}"]
    if "const" in schema and value != schema["const"]:
        errs.append(f"{where}: not {schema['const']!r}")
    if "enum" in schema and value not in schema["enum"]:
        errs.append(f"{where}: {value!r} not allowed")
    if isinstance(value, str) and ("pattern" in schema and not re.search(schema["pattern"], value) or len(value) < schema.get("minLength", 0)):
        errs.append(f"{where}: {value!r} does not match")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if value < schema.get("minimum", -math.inf) or value > schema.get("maximum", math.inf) or value <= schema.get("exclusiveMinimum", -math.inf):
            errs.append(f"{where}: out of range")
    if isinstance(value, list):
        if not schema.get("minItems", 0) <= len(value) <= schema.get("maxItems", 1 << 30):
            errs.append(f"{where}: {len(value)} items")
        for i, v in enumerate(value):
            errs += schema_errors(v, schema.get("items", {}), f"{where}[{i}]")
    if isinstance(value, dict):
        errs += [f"{where}: missing {k}" for k in schema.get("required", []) if k not in value]
        if schema.get("additionalProperties") is False:
            errs += [f"{where}: unexpected {k}" for k in value if k not in schema["properties"]]
        for k, s in schema.get("properties", {}).items():
            if k in value:
                errs += schema_errors(value[k], s, f"{where}.{k}")
    return errs


# ----------------------------------------------------------------- foot slide against analytic contact times

def truth_slide(glb, motion, clip, rig, fps):
    """Excursion and path per contact, using the generator's exact contact times, never the detector's."""
    b = X.MOTIONS[motion](fps)
    g = I.GlbClip(glb, clip)
    W = g.world()
    t = g.times
    foot = {"hero": ("foot_l", "foot_r", "ball_l", "ball_r"), "bean": ("b_foot_l", "b_foot_r", None, None)}[rig]
    verts, dom = g.skin(W)
    rest_v, _ = g.skin(g.world(rest=True))
    out = []
    for k, side in enumerate(("Left", "Right")):
        pts = {"ankle": W[:, g.names.index(foot[k]), :3, 3]}
        if foot[2 + k]:
            pts["toe"] = W[:, g.names.index(foot[2 + k]), :3, 3]
        else:
            sel = np.flatnonzero((dom == g.names.index(foot[k])) & (rest_v[0, :, 1] < 0.004))
            pts["toe"] = verts[:, sel[rest_v[0, sel, 2].argmax()]]
        for kind, p in pts.items():
            for a, e in b.contacts[side][kind]:
                i = np.flatnonzero((t >= a - 1e-5) & (t <= e + 1e-5))
                if len(i) > 2:
                    q = p[i][:, [0, 2]]
                    d = np.linalg.norm(q[:, None] - q[None], axis=-1).max()
                    out.append((d * 1000, np.linalg.norm(np.diff(q, axis=0), axis=1).sum() * 1000))
    e, p = np.array(out).T
    return {"contacts": len(e), "max_mm": round(float(e.max()), 2), "mean_mm": round(float(e.mean()), 2), "mean_path_mm": round(float(p.mean()), 2)}


def main():
    OUT.mkdir(exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="retarget-test-"))
    fx = tmp / "fx"
    X.write_all(fx)
    rng = np.random.default_rng(3)

    # ============================================================= 1. math and formats, against closed forms
    q = Q.normalize(rng.normal(size=(400, 4)))
    worst = max(float(np.abs(Q.to_matrix(q) - R.from_quat(q).as_matrix()).max()),
                *(float(Q.angle(Q.mul(Q.from_euler(o, Q.to_euler(o, q)), Q.conj(q))).max()) for o in ("XYZ", "XZY", "YXZ", "YZX", "ZXY", "ZYX")))
    check("quaternion_math_matches_scipy", worst < 1e-10, f"matrices and six Euler orders, worst {worst:.1e}")

    H = rng.normal(size=(300, 3))
    la, lb = rng.uniform(0.2, 0.6, 300), rng.uniform(0.2, 0.6, 300)
    u = X.unit(rng.normal(size=(300, 3)))
    w = X.unit(rng.normal(size=(300, 3)))
    K, A = H + la[:, None] * u, H + la[:, None] * u + lb[:, None] * w
    d = np.abs(la - lb) + (la + lb - np.abs(la - lb)) * rng.uniform(0.05, 0.95, 300)
    T = H + d[:, None] * X.unit(rng.normal(size=(300, 3)))
    knee, ankle, miss = solve.two_bone(H, K, A, T, rng.normal(size=(300, 3)))
    lens = np.abs(np.linalg.norm(knee - H, axis=1) - la).max(), np.abs(np.linalg.norm(ankle - knee, axis=1) - lb).max()
    got = np.arccos(np.clip(((H - knee) * (ankle - knee)).sum(1) / la / lb, -1, 1))
    law = np.arccos((la ** 2 + lb ** 2 - d ** 2) / (2 * la * lb))
    check("two_bone_ik_hits_target", np.abs(ankle - T).max() < 1e-9 and max(lens) < 1e-9 and np.abs(got - law).max() < 1e-6,
          f"300 random limbs: target {np.abs(ankle - T).max():.1e} m, lengths {max(lens):.1e} m, knee against the law of cosines {np.abs(got - law).max():.1e} rad")
    far = H + (la + lb)[:, None] * 2 * X.unit(T - H)
    _, _, miss = solve.two_bone(H, K, A, far, rng.normal(size=(300, 3)))
    check("two_bone_ik_reports_out_of_reach", (miss > 0.9 * (la + lb)).all(), f"smallest reported miss {miss.min():.2f} m")

    still = 0.0
    for m, fn in X.MOTIONS.items():
        b = fn(240)
        for side in ("Left", "Right"):
            for kind, jn in (("ankle", "Foot"), ("toe", "ToeBase")):
                p = b.pos[:, X.NAMES.index(side + jn)]
                for a, e in b.contacts[side][kind]:
                    i = (b.t >= a - 1e-9) & (b.t <= e + 1e-9)
                    still = max(still, float(np.ptp(p[i], axis=0).max()))
    check("source_contacts_are_exact", still < 1e-9, f"feet move at most {still:.1e} m inside the stated contacts, at 240 fps")

    convs = [("cm +Y +Z ZXY", dict(units=100.0), {"units": "cm", "up": "+Y", "forward": "+Z"}),
             ("m +Z -Y XYZ", dict(units=1.0, up="+Z", forward="-Y", order="XYZ"), {"units": "m", "up": "+Z", "forward": "-Y"}),
             ("mm +Y -X YXZ", dict(units=1000.0, forward="-X", order="YXZ"), {"units": "mm", "up": "+Y", "forward": "-X"}),
             ("in -X +Z left-handed ZYX", dict(units=1 / 0.0254, up="-X", forward="+Z", hand="left", order="ZYX"), {"units": "in", "up": "-X", "forward": "+Z", "handedness": "left"})]
    b = X.turn(30)
    worst = [0.0, 0.0]
    for i, (label, kw, sp) in enumerate(convs):
        X.write_bvh(fx / f"conv{i}.bvh", b, 30, **kw)
        src = load.Source({"source": {"file": f"conv{i}.bvh", "fps": 30, **sp}, "clip": {}}, fx)
        worst[0] = max(worst[0], float(np.abs(src.motion.fk()[0] - b.pos).max()))
        C, un = I.axes(sp)
        worst[1] = max(worst[1], float(np.abs(I.canonical(I.read_bvh(fx / f"conv{i}.bvh").world(), C, un)[:, :, :3, 3] - b.pos).max()))
    check("bvh_readers_match_closed_form", max(worst) < 2e-6, f"4 unit, axis, handedness and Euler conventions: solver reader {worst[0]:.1e} m, checker reader {worst[1]:.1e} m")

    # ============================================================= 2. retargets with a known answer
    res = []
    for scale, arm, axes in ((1.0, 0.0, False), (1.5, 0.0, True), (0.4, 50.0, True)):
        X.write_twin_rig(fx / "twin.json", scale, arm, axes)
        for m in X.MOTIONS:
            sp = X.spec_for(m, "twin", f"{m}.bvh", "twin.json", lock=False)
            sp["target"]["ground"] = 0.0
            sp["target"]["stature_m"] = [0.3, 3]
            rep, paths = RT.run_bake(sp, fx, tmp / "twin")
            g, W = glb_world(paths["glb"])
            P = np.stack([W[:, g.names.index(n), :3, 3] for n in X.NAMES], 1)
            c = I.read_bvh(paths["bvh"])
            PB = np.stack([c.world()[:, c.names.index(n), :3, 3] for n in X.NAMES], 1)
            want = scale * X.MOTIONS[m](30).pos
            res.append((float(np.abs(P - want).max()), float(np.abs(PB - want).max()), f"{m} x{scale} arms {arm}"))
    g_w, b_w = max(r[0] for r in res), max(r[1] for r in res)
    check("closed_form_retarget", g_w < 2e-5 and b_w < 2e-5, f"source proportions at 1.0, 1.5 and 0.4 scale, T-pose and A-pose, arbitrary bone axes, 3 motions: GLB {g_w:.1e} m, BVH {b_w:.1e} m from scale x source")
    NUM["closed_form_max_error_m"] = {"glb": g_w, "bvh": b_w}

    bakes = []
    for i, (label, kw, sp_) in enumerate(convs):
        sp = X.spec_for("turn", "hero", f"conv{i}.bvh", "hero.glb")
        sp["source"] = {"file": f"conv{i}.bvh", "fps": 30, **sp_}
        rep, paths = RT.run_bake(sp, fx, tmp / f"conv{i}")
        bakes.append((glb_world(paths["glb"])[1][..., :3, 3], rep["overall_status"]))
    diff = max(float(np.abs(x - bakes[0][0]).max()) for x, _ in bakes[1:])
    check("same_bake_from_every_convention", diff < 5e-6 and all(s == "PASS" for _, s in bakes), f"4 encodings of one motion onto hero: largest difference {diff:.1e} m, all PASS")

    X.write_twin_rig(fx / "twin1.json", 1.0, 0.0, True)
    out = {}
    for m in ("walk", "turn"):
        b30 = X.MOTIONS[m](30)
        for f_out in (24, 60):
            sp = X.spec_for(m, "twin", f"{m}.bvh", "twin1.json", out_fps=f_out, lock=False)
            sp["target"]["ground"] = 0.0
            _, paths = RT.run_bake(sp, fx, tmp / "rs")
            g, W = glb_world(paths["glb"])
            P = np.stack([W[:, g.names.index(n), :3, 3] for n in X.NAMES], 1)
            truth = X.MOTIONS[m](f_out)
            # a second implementation: scipy Slerp on the generator's own local rotations, then a plain FK
            from scipy.spatial.transform import Slerp
            loc = np.stack([Slerp(b30.t, R.from_matrix(b30.L[:, j]))(np.minimum(truth.t, b30.t[-1])).as_matrix() for j in range(len(X.NAMES))], 1)
            root = np.stack([np.interp(truth.t, b30.t, b30.pos[:, 0, a]) for a in range(3)], 1)
            PP, GG = np.empty_like(truth.pos), loc.copy()
            for j, p in enumerate(X.PARENT):
                if p >= 0:
                    GG[:, j] = GG[:, p] @ loc[:, j]
                PP[:, j] = root if p < 0 else PP[:, p] + GG[:, p] @ X.OFFSET[j]
            hold = np.abs(b30.pos[np.clip(np.round(truth.t * 30).astype(int), 0, len(b30.t) - 1)] - truth.pos).max()
            out[f"{m} 30 to {f_out}"] = (float(np.abs(P - PP).max()), float(np.abs(P - truth.pos).max()), float(hold), len(W) == len(truth.t))
    check("resampling_matches_scipy_and_truth", all(s < 2e-5 and e < h / 4 and n for s, e, h, n in out.values()),
          "; ".join(f"{k}: {s:.0e} m from scipy, {e * 1000:.1f} mm from the exact motion (nearest frame: {h * 1000:.0f})" for k, (s, e, h, _) in out.items()))
    NUM["resampling_mm"] = {k: {"against_exact_motion": round(e * 1000, 2), "nearest_frame_would_give": round(h * 1000, 2)} for k, (_, e, h, _) in out.items()}

    # the same motion stored on a source whose own rest pose is an A-pose, and one whose reference pose is a frame
    worst = 0.0
    base_w = None
    for i, kw in enumerate(({}, {"arm_down_deg": 50.0}, {"arm_down_deg": 35.0, "lead_frame": True})):
        X.write_bvh(fx / f"rest{i}.bvh", X.wave(30), 30, **kw)
        sp = X.spec_for("wave", "hero", f"rest{i}.bvh", "hero.glb", lock=False)
        if kw.get("lead_frame"):
            sp["source"]["rest"] = {"frame": 0}
            sp["clip"] = {"name": "wave", "range": [1 / 30, 1 / 30 + 2.0], "loop": True}
        rep, paths = RT.run_bake(sp, fx, tmp / f"rest{i}")
        W = glb_world(paths["glb"])[1][..., :3, 3]
        base_w = W if base_w is None else base_w
        worst = max(worst, float(np.abs(W - base_w).max()), 0 if rep["overall_status"] == "PASS" else 9)
    check("source_rest_pose_does_not_matter", worst < 2e-6, f"T-pose offsets, A-pose offsets and a reference frame give the same joints on hero within {worst:.1e} m")

    b = X.walk(30)
    hero_walk, hp = RT.run_bake(X.spec_for("walk", "hero", "walk.bvh", "hero.glb"), fx, tmp / "lock")
    g, W = glb_world(hp["glb"])
    worst = 0.0
    for side, s, sg in (("Left", "l", 1), ("Right", "r", -1)):
        sw, bd, ph = b.arm[side]["swing"], b.arm[side]["bend"], b.t
        yaw = np.radians(6) * np.cos(2 * np.pi * ph)
        hang = np.radians(76)
        for jn, kid, a in ((f"upperarm_{s}", f"lowerarm_{s}", sw), (f"lowerarm_{s}", f"hand_{s}", sw - bd)):
            v = np.stack([sg * np.cos(hang) * np.ones_like(a), -np.sin(hang) * np.cos(a), -np.sin(hang) * np.sin(a)], 1)  # Rx(a) Rz(-hang) X
            v = np.stack([v[:, 0] * np.cos(yaw) + v[:, 2] * np.sin(yaw), v[:, 1], -v[:, 0] * np.sin(yaw) + v[:, 2] * np.cos(yaw)], 1)
            got = W[:, g.names.index(kid), :3, 3] - W[:, g.names.index(jn), :3, 3]
            worst = max(worst, float(M.dir_deg(got, v).max()))
    check("arm_angles_match_the_formula", worst < 0.01, f"hero's A-pose arms against the swing and bend formulas: worst {worst:.4f} deg")

    # detector against the generator's contact times
    det = {}
    for m in X.MOTIONS:
        b = X.MOTIONS[m](30)
        edges, hit, tot = [0], 0, 0
        for side in ("Left", "Right"):
            for kind, jn in (("ankle", "Foot"), ("toe", "ToeBase")):
                fl, _ = detect(b.pos[:, X.NAMES.index(side + jn)], 30, 0.82, DEFAULTS)
                tr = np.zeros(len(b.t), bool)
                for a, e in b.contacts[side][kind]:
                    tr |= (b.t >= a - 1e-6) & (b.t <= e + 1e-6)
                if kind == "toe":  # the stance as a whole: detection may run past the exact end while the foot is still slow
                    hit += int((fl & tr).sum())
                    tot += int((fl | tr).sum())
                edges.append(int(max(np.abs(np.flatnonzero(tr)[:, None] - np.flatnonzero(fl)[None]).min(1))))
                early = np.flatnonzero(fl & ~tr)
                edges.append(int(max((np.abs(early[:, None] - np.flatnonzero(tr)[None]).min(1)), default=0)) if kind == "toe" else 0)
        det[m] = (hit / tot, max(edges))
    check("contact_detector_against_truth", all(i > 0.85 and e <= 2 for i, e in det.values()), "; ".join(f"{m}: overlap {i:.3f}, edges within {e} frames" for m, (i, e) in det.items()))

    # joint positions only
    X.write_track(fx / "walk.json", X.walk(20), 20)
    sp = X.spec_for("walk", "hero", "walk.json", "hero.glb", fps=20)
    sp["source"].update({"units": "m", "fps": 20})
    rep, tp = RT.run_bake(sp, fx, tmp / "track")
    X.write_bvh(fx / "walk20.bvh", X.walk(20), 20)
    rep2, tp2 = RT.run_bake(X.spec_for("walk", "hero", "walk20.bvh", "hero.glb", fps=20, lock=False), fx, tmp / "t20")
    sp_free = copy.deepcopy(sp)
    sp_free["contacts"]["lock"] = False
    _, tp3 = RT.run_bake(sp_free, fx, tmp / "trackfree")
    (ga, Wa), (gb, Wb) = glb_world(tp3["glb"]), glb_world(tp2["glb"])
    dirs, twist = 0.0, {}
    for n, kid in (("thigh_l", "calf_l"), ("calf_l", "foot_l"), ("foot_l", "ball_l"), ("upperarm_r", "lowerarm_r"), ("lowerarm_r", "hand_r"), ("pelvis", "spine_01"), ("spine_02", "neck_01")):
        dirs = max(dirs, float(M.dir_deg(Wa[:, ga.names.index(kid), :3, 3] - Wa[:, ga.names.index(n), :3, 3], Wb[:, gb.names.index(kid), :3, 3] - Wb[:, gb.names.index(n), :3, 3]).max()))
    for n in ("pelvis", "spine_02", "thigh_l", "upperarm_r", "foot_l"):
        twist[n] = round(float(M.rot_deg(Wa[:, ga.names.index(n), :3, :3] / 0.01, Wb[:, gb.names.index(n), :3, :3] / 0.01).max()), 2)
    NUM["joint_track_orientation_error_deg"] = twist
    check("joint_track_matches_bvh", dirs < 0.1 and twist["pelvis"] < 0.1 and twist["spine_02"] < 0.1 and status(rep, "pose_error") == "PASS" and rep["overall_status"] == "PASS",
          f"bone directions within {dirs:.4f} deg of the BVH route, torso exact; twist is not recovered: {twist}; overall {rep['overall_status']} {failed(rep)}")
    sp_toes = copy.deepcopy(sp)
    sp_toes["contacts"]["flatten_toes"] = False
    rep_t, _ = RT.run_bake(sp_toes, fx, tmp / "tracktoes")
    NUM["joint_track_toe_penetration_mm"] = {"toes_follow_foot": rep_t["numbers"]["penetration_mm"], "toes_flattened": rep["numbers"]["penetration_mm"]}
    check("positions_have_no_toe_rotation", "ground_penetration" in failed(rep_t), f"without flattening the toes go {rep_t['numbers']['penetration_mm']} mm into the floor and the gate fails; with it {rep['numbers']['penetration_mm']} mm")

    # ============================================================= 3. clean bakes: nothing may be flagged
    clean, slide = [], {}
    for m, fn in X.MOTIONS.items():
        X.write_bvh(fx / f"{m}60.bvh", fn(60), 60, units=1.0, up="+Z", forward="-Y", order="XYZ")
    kept = {}
    for rig in ("hero", "bean"):
        for m in X.MOTIONS:
            for label, over in (("30 to 30", {}), ("30 to 24", {"out_fps": 24}), ("60 to 30, Z-up meters", {"hi": True})):
                sp = X.spec_for(m, rig, f"{m}.bvh", f"{rig}.glb", out_fps=over.get("out_fps"))
                if over.get("hi"):
                    sp["source"] = {"file": f"{m}60.bvh", "units": "m", "up": "+Z", "forward": "-Y", "fps": 60}
                rep, paths = RT.run_bake(sp, fx, tmp / f"clean_{label[:8].replace(' ', '')}")
                flagged = [c["name"] + " " + c["status"] for c in rep["checks"] if c["status"] in ("FAIL", "UNKNOWN")]
                clean.append((f"{rig} {m} {label}", rep["overall_status"], flagged))
                if label == "30 to 30":
                    kept[(rig, m)] = (sp, rep, paths)
                    free_rep, free_paths = RT.run_bake(sp, fx, tmp / "free", lock=False)
                    kept[(rig, m, "free")] = (sp, free_rep, free_paths)
                    slide[f"{rig} {m}"] = {"leg_mm": round(rep["numbers"]["leg_target_m"] * 1000), "no_lock": truth_slide(free_paths["glb"], m, m, rig, 30), "locked": truth_slide(paths["glb"], m, m, rig, 30),
                                           "penetration_mm": [free_rep["numbers"]["penetration_mm"], rep["numbers"]["penetration_mm"]], "pelvis_drop_mm": round(rep["lock"]["pelvis_drop_max_m"] * 1000, 2),
                                           "leg_change_deg_max": max(v["max"] for k, v in rep["numbers"]["pose_error_deg"].items() if k.split(".")[0] in ("thigh", "shin"))}
    bad = [c for c in clean if c[1] != "PASS" or c[2]]
    check("clean_bakes_pass_every_check", not bad, f"{len(clean) - len(bad)} of {len(clean)} bakes clean (2 rigs, 3 motions, 30 to 30, 30 to 24, 60 to 30)" + (f"; flagged {bad}" if bad else ""))
    NUM["foot_slide_analytic_contacts"] = slide
    check("locking_removes_slide", all(v["locked"]["max_mm"] < 0.1 * v["no_lock"]["max_mm"] for v in slide.values()),
          "; ".join(f"{k} {v['no_lock']['max_mm']:g} to {v['locked']['max_mm']:g} mm" for k, v in slide.items()))
    check("locking_leaves_the_upper_body_alone", all(max(v["max"] for k, v in kept[key][1]["numbers"]["pose_error_deg"].items() if k.split(".")[0] not in ("thigh", "shin")) < 0.01 for key in kept if len(key) == 2),
          "arms, torso, head, feet within 0.01 deg of the source in every locked bake")

    # a stride too long for the legs: the pelvis must come down far enough, smoothly, and the feet must still hold
    sp = X.spec_for("walk", "hero", "walk.bvh", "hero.glb", root={"scale": 1.5})
    rep, pl = RT.run_bake(sp, fx, tmp / "long")
    hold = truth_slide(pl["glb"], "walk", "walk", "hero", 30)
    drop = rep["lock"]["pelvis_drop_max_m"]
    check("pelvis_lowers_when_a_foot_is_out_of_reach", drop > 0.01 and rep["lock"]["unreached_max_m"] < 1e-6 and hold["max_mm"] < 0.5 and status(rep, "joint_flips") == "PASS" and "root_scale" in failed(rep),
          f"root scale 1.5 instead of 1.148: pelvis drops up to {drop * 1000:.0f} mm, unreached {rep['lock']['unreached_max_m'] * 1000:.2f} mm, slide {hold['max_mm']} mm; the gate still fails root_scale")

    sp = X.spec_for("walk", "bean", "walk.bvh", "bean.glb", lock=False)
    sp["map"] = [{k: v for k, v in e.items() if k != "tilt_gain"} for e in sp["map"]]
    rep, _ = RT.run_bake(sp, fx, tmp / "bigfeet")
    NUM["bean_full_foot_tilt_penetration_mm"] = rep["numbers"]["penetration_mm"]
    check("big_feet_need_a_tilt_gain", "ground_penetration" in failed(rep) and status(kept[("bean", "walk", "free")][1], "ground_penetration") == "PASS",
          f"without tilt_gain the bean's feet go {rep['numbers']['penetration_mm']} mm into the floor and the gate fails; with 0.3 {kept[('bean', 'walk', 'free')][1]['numbers']['penetration_mm']} mm")

    # foot slide is also seen by the tool's own detector
    check("bean_without_lock_fails_the_gate", all("foot_slide" in failed(kept[("bean", m, "free")][1]) for m in X.MOTIONS),
          ", ".join(f"{m} {kept[('bean', m, 'free')][1]['numbers']['slide']['max_excursion_legs'] * 100:.1f} percent of leg" for m in X.MOTIONS))

    # ============================================================= 4. files are valid and originals are kept
    sp, rep, paths = kept[("hero", "walk")]
    raw0, raw1 = Raw(fx / "hero.glb"), Raw(paths["glb"])
    n0 = raw0.js["buffers"][0]["byteLength"]
    same_bin = hashlib.sha256(bytes(raw0.bin[:n0])).hexdigest() == hashlib.sha256(bytes(raw1.bin[:n0])).hexdigest()
    same_js = all(raw0.js[k] == raw1.js[k][:len(raw0.js[k])] if isinstance(raw0.js[k], list) else True for k in raw0.js if k not in ("buffers",)) and raw0.js["nodes"] == raw1.js["nodes"]
    check("target_glb_is_preserved", same_bin and same_js and len(raw1.js["animations"]) == 1, f"{n0} original bytes unchanged, nodes, meshes, skins and materials unchanged, one clip added")
    again = Raw(paths["glb"])
    again.save(tmp / "again_rig.glb")
    sp2 = X.spec_for("wave", "hero", "wave.bvh", str(tmp / "again_rig.glb"))
    _, p2 = RT.run_bake(sp2, fx, tmp / "two")
    names = [a["name"] for a in Raw(p2["glb"]).js["animations"]]
    check("clips_accumulate", names == ["walk", "wave"], f"a second bake onto the baked file keeps both clips: {names}")

    schema = json.loads((HERE.parents[1] / "registry" / "contracts" / "performance-manifest.schema.json").read_text(encoding="utf-8"))
    errs, n_man = [], 0
    for key, (_, _, ps) in list(kept.items()):
        man = json.loads(ps["manifest"].read_text(encoding="utf-8"))
        errs += schema_errors(man, schema)
        n_man += 1
        sha = lambda p_: hashlib.sha256(p_.read_bytes()).hexdigest()
        errs += [f"hash of {o['file']}" for o in man["baked_action"]["files"] if o["sha256"] != sha(ps["glb"].parent / o["file"])]
        errs += [] if man["motion_source"]["sha256"] == sha(fx / man["motion_source"]["raw_file"]) else ["source hash"]
        errs += [] if man["skeleton_map"]["bone_map_sha256"] == sha(ps["glb"].parent / man["skeleton_map"]["bone_map_file"]) else ["bone map hash"]
        errs += [] if man["clip_range"]["frame_count"] == man["baked_action"]["frame_range"][1] + 1 == len(I.GlbClip(ps["glb"], man["baked_action"]["name"]).times) else ["frame count"]
    broken = json.loads(kept[("hero", "walk")][2]["manifest"].read_text(encoding="utf-8"))
    broken["motion_source"]["kind"] = "guess"
    del broken["clip_range"]["source_fps"]
    broken["contacts"][0]["start_frame"] = -1
    broken["tests"][0]["result"] = "ok"
    n_broken = len(schema_errors(broken, schema))
    check("manifests_match_the_v8_contract", not errs and n_broken == 4, f"{n_man} manifests against registry/contracts/performance-manifest.schema.json, hashes and frame counts recomputed; 4 planted errors give {n_broken}" + (f"; {errs[:3]}" if errs else ""))
    off = 0
    for (rig, m, *fr), (_, _, ps) in kept.items():
        if fr:
            continue
        man = json.loads(ps["manifest"].read_text(encoding="utf-8"))
        for side in ("left", "right"):
            for a, e in X.MOTIONS[m](30).contacts[side.capitalize()]["toe"]:
                off = max(off, min((max(abs(c["start_frame"] - a * 30), abs(c["end_frame"] - e * 30)) for c in man["contacts"] if c["foot"] == side and c["point"] == "toe"), default=99) if e - a > 0.1 else 0)
    check("manifest_contacts_match_truth", off <= 2, f"start and end frames of every toe contact longer than 0.1 s within {off:.1f} frames of the generator's times")
    man = json.loads(kept[("bean", "walk")][2]["manifest"].read_text(encoding="utf-8"))
    p_, _, _ = X.bean_joints()
    ln = lambda a, b_: float(np.linalg.norm(np.subtract(p_[a], p_[b_])))
    kk = (ln("b_leg_l", "b_knee_l") + ln("b_knee_l", "b_foot_l")) / (X.THIGH + X.SHIN)
    dy = p_["b_foot_l"][1] - kk * X.ANKLE  # planted ankle height on the bean minus the scaled one on the source
    check("root_transform_is_recorded", abs(man["root_transform"]["scale"] - kk) < 1e-5 and abs(man["root_transform"]["offset"][1] - dy) < 1e-4 and man["root_transform"]["authority"] == "source",
          f"scale {man['root_transform']['scale']} (leg ratio {kk:.6f}), offset {man['root_transform']['offset']} (expected height {dy:.5f})")
    by = {m["role"]: m for m in json.loads(kept[("hero", "walk")][2]["map"].read_text(encoding="utf-8"))["bones"]}
    # hero's arms hang at 50 degrees at rest, the source's are level: the correction must be 50 degrees about the Z axis
    qz = by["upperarm.L"]["rest_offset_quat"]
    check("rest_offsets_are_recorded", abs(by["upperarm.L"]["rest_offset_deg"] - 50) < 1e-3 and abs(qz[2] - math.sin(math.radians(25))) < 1e-5 and abs(by["upperarm.R"]["rest_offset_quat"][2] + math.sin(math.radians(25))) < 1e-5,
          f"upperarm.L {by['upperarm.L']['rest_offset_deg']} deg, quaternion {qz}")

    # an explicit offset gives the same bake as the automatic one; a wrong one does not
    sp = X.spec_for("walk", "hero", "walk.bvh", "hero.glb")
    for e in sp["map"]:
        if e["role"].startswith("upperarm"):
            e["rest_offset"] = {"euler_deg": [0, 0, 50 if e["role"].endswith("L") else -50], "order": "XYZ"}
    _, pe = RT.run_bake(sp, fx, tmp / "explicit")
    dmax = float(np.abs(glb_world(pe["glb"])[1] - glb_world(hp["glb"])[1]).max())
    sp["map"] = [{**e, **({"rest_offset": {"euler_deg": [0, 0, 20]}} if e["role"] == "upperarm.L" else {})} for e in sp["map"]]
    _, pw = RT.run_bake(sp, fx, tmp / "wrongoffset")
    dw = float(np.abs(glb_world(pw["glb"])[1][..., :3, 3] - glb_world(hp["glb"])[1][..., :3, 3]).max())
    check("explicit_rest_offset", dmax < 1e-5 and dw > 0.05, f"stated 50 deg offset reproduces the automatic bake ({dmax:.1e}); a 20 deg offset moves a joint by {dw * 1000:.0f} mm")

    # ============================================================= 5. planted failures
    planted = []

    def plant(name, expect, spec, glb=None, bvh_file=None, base=fx):
        if glb is None:
            rep, _ = RT.run_bake(spec, base, tmp / "plant" / name)
        else:
            rep = M.measure(spec, base, glb, bvh_file, spec["clip"]["name"])
        f = failed(rep)
        ok = rep["overall_status"] == "FAIL" and all(e in f for e in expect)
        planted.append({"name": name, "expected": expect, "failed": f, "caught": ok})
        check("planted_" + name, ok, f"caught by {', '.join(f) or 'nothing'}" + ("" if ok else f"; expected {expect}"))
        return rep

    for rig in ("hero", "bean"):
        base_sp = kept[(rig, "walk")][0]
        sp = copy.deepcopy(base_sp)
        swap = {"L": "R", "R": "L"}
        tgt_of = {e["role"]: e["target"] for e in sp["map"]}
        for e in sp["map"]:
            if e["role"][-2:-1] == ".":
                e["target"] = tgt_of[e["role"][:-1] + swap[e["role"][-1]]]
        plant(f"swapped_left_right_{rig}", ["laterality", "contact_timing"], sp)
    sp = copy.deepcopy(kept[("hero", "walk")][0])
    tgt_of = {e["role"]: e["target"] for e in sp["map"]}
    for e in sp["map"]:
        if e["role"].split(".")[0] in ("clavicle", "upperarm", "forearm", "hand"):
            e["target"] = tgt_of[e["role"][:-1] + {"L": "R", "R": "L"}[e["role"][-1]]]
    plant("swapped_arms_only", ["laterality", "rest_alignment"], sp)
    sp = copy.deepcopy(kept[("hero", "walk")][0])
    for e in sp["map"]:  # swapped inside the roles as well: L roles point at right bones on both rigs, so names agree
        if e["role"][-2:-1] == ".":
            e["role"] = e["role"][:-1] + {"L": "R", "R": "L"}[e["role"][-1]]
    plant("sides_named_backwards", ["laterality"], sp)

    W0 = kept[("hero", "walk")][0]
    plant("wrong_up_axis", ["source_upright"], X.spec_for("walk", "hero", "walk.bvh", "hero.glb", source={"up": "+Z", "forward": "-Y"}))
    plant("wrong_up_axis_bean", ["source_upright"], X.spec_for("walk", "bean", "walk.bvh", "bean.glb", source={"up": "+X", "forward": "+Z"}))
    plant("facing_backwards", ["facing"], X.spec_for("walk", "hero", "walk.bvh", "hero.glb", source={"forward": "-Z"}))
    plant("mirrored_handedness", ["facing", "laterality"], X.spec_for("walk", "hero", "walk.bvh", "hero.glb", source={"handedness": "left"}))
    rep = plant("cm_treated_as_m", ["source_stature"], X.spec_for("walk", "hero", "walk.bvh", "hero.glb", source={"units": "m"}))
    NUM["cm_as_m_other_checks_failed"] = [c for c in failed(rep) if c != "source_stature"]
    rep = plant("cm_treated_as_m_no_root_scale", ["source_stature", "root_scale", "foot_slide"], X.spec_for("walk", "hero", "walk.bvh", "hero.glb", lock=False, source={"units": "m"}, root={"scale": "none"}))
    for rig in ("hero", "bean"):
        rep = plant(f"missing_root_scale_{rig}", ["root_scale", "foot_slide"], X.spec_for("walk", rig, "walk.bvh", f"{rig}.glb", lock=False, root={"scale": "none"}))
        NUM[f"missing_root_scale_{rig}_slide_mm"] = rep["numbers"]["slide"]["max_excursion_mm"]

    _, _, hw = kept[("hero", "walk")]
    r_ = Raw(hw["glb"])
    r_.slot("lowerarm_l", "rotation")[30] *= -1
    plant("quaternion_sign_flip", ["quaternion_continuity"], W0, r_.save(tmp / "p_sign.glb"), hw["bvh"])
    r_ = Raw(hw["glb"])
    v = r_.slot("lowerarm_l", "rotation")
    v[30] = (R.from_quat(v[30]) * R.from_rotvec([0, np.pi, 0])).as_quat()
    plant("joint_flipped_180", ["joint_flips", "pose_error"], W0, r_.save(tmp / "p_flip.glb"), hw["bvh"])
    r_ = Raw(hw["glb"])
    v = r_.slot("calf_r", "rotation")
    v[:] = (R.from_quat(v) * R.from_rotvec([0, np.radians(1.5), 0])).as_quat()
    plant("small_twist_on_one_shin", ["bvh_matches_glb"], W0, r_.save(tmp / "p_twist.glb"), hw["bvh"])
    r_ = Raw(hw["glb"])
    v = r_.slot("upperarm_r", "rotation")
    v[:] = (R.from_quat(v) * R.from_rotvec([np.radians(1.5), 0, 0])).as_quat()
    plant("arm_off_by_1_5_degrees", ["pose_error"], W0, r_.save(tmp / "p_arm.glb"), None)
    r_ = Raw(hw["glb"])
    v = r_.slot("head", "rotation")
    v[:] = (R.from_quat(v) * R.from_rotvec(np.radians(3.0) * np.where(np.arange(len(v)) % 2, 1, -1)[:, None] * np.array([[0, 0, 1.0]]))).as_quat()
    plant("jitter_on_the_head", ["jitter", "pose_error"], W0, r_.save(tmp / "p_jit.glb"), None)
    r_ = Raw(hw["glb"])
    r_.slot("spine_01", "rotation")[10] *= 1.02
    plant("non_unit_quaternion", ["keys_valid"], W0, r_.save(tmp / "p_unit.glb"), None)

    X.write_bvh(fx / "inv.bvh", X.walk(30), 30, frame_time=30)
    plant("frame_time_inverted", ["source_frame_rate"], X.spec_for("walk", "hero", "inv.bvh", "hero.glb"))
    plant("declared_60_on_a_30_fps_file", ["source_frame_rate"], X.spec_for("walk", "hero", "walk.bvh", "hero.glb", fps=60))
    for rig, m in (("hero", "walk"), ("bean", "turn")):
        r_ = Raw(kept[(rig, m)][2]["glb"])
        an = r_.js["animations"][-1]
        for s in an["samplers"]:
            r_.view(s["output"])[:] = r_.view(s["output"])[::-1].copy()
        plant(f"time_mirrored_{rig}_{m}", ["timing", "pose_error"], kept[(rig, m)][0], r_.save(tmp / f"p_rev_{rig}.glb"), None)
    r_ = Raw(hw["glb"])
    r_.times()[:] *= 30 / 24
    plant("keys_written_at_24_fps", ["timing"], W0, r_.save(tmp / "p_24.glb"), None)

    r_ = Raw(hw["glb"])
    node = next(x for x in r_.js["nodes"] if x.get("name") == "lowerarm_l")
    n = len(r_.times())
    r_.add_channel("lowerarm_l", "translation", np.array(node["translation"]) * (1 + 0.03 * np.linspace(0, 1, n))[:, None])
    plant("stretched_forearm", ["bone_lengths", "keys_valid"], W0, r_.save(tmp / "p_len.glb"), None)
    for rig, sink in (("hero", 3.0), ("bean", 0.012)):  # hero's pelvis lives in a centimeter Z-up space
        r_ = Raw(kept[(rig, "walk")][2]["glb"])
        v = r_.slot("pelvis" if rig == "hero" else "b_hips", "translation")
        v[:, 2 if rig == "hero" else 1] -= sink
        plant(f"sunk_into_the_floor_{rig}", ["ground_penetration"], kept[(rig, "walk")][0], r_.save(tmp / f"p_sink_{rig}.glb"), None)
        v[:, 2 if rig == "hero" else 1] += 3 * sink
        plant(f"floating_{rig}", ["contact_float"], kept[(rig, "walk")][0], r_.save(tmp / f"p_float_{rig}.glb"), None)
    r_ = Raw(hw["glb"])
    v = r_.slot("pelvis", "translation")
    v[:, 0] += np.linspace(0, 12, len(v))
    plant("root_drifts_sideways", ["root_drift", "foot_slide"], W0, r_.save(tmp / "p_drift.glb"), None)
    r_ = Raw(hw["glb"])
    v = r_.slot("neck_01", "rotation")
    v[-1] = (R.from_quat(v[-1]) * R.from_rotvec([0, 0, np.radians(5)])).as_quat()
    plant("loop_seam_pops", ["loop_seam"], W0, r_.save(tmp / "p_seam.glb"), None)
    lines = hw["bvh"].read_text(encoding="utf-8").splitlines()
    k = next(i for i, ln in enumerate(lines) if ln.startswith("Frame Time")) + 40
    vals = lines[k].split()
    vals[6] = str(float(vals[6]) + 5)
    lines[k] = " ".join(vals)
    (tmp / "p.bvh").write_text("\n".join(lines) + "\n", encoding="utf-8")
    plant("bvh_differs_from_glb", ["bvh_matches_glb"], W0, hw["glb"], tmp / "p.bvh")
    r_ = Raw(fx / "hero.glb")
    node = next(x for x in r_.js["nodes"] if x.get("name") == "upperarm_l")
    node["rotation"] = (R.from_quat(node["rotation"]) * R.from_rotvec([0.3, 0, 0])).as_quat().tolist()
    r_.save(fx / "posed.glb")
    plant("rig_saved_in_a_pose", ["rest_is_bind_pose"], X.spec_for("walk", "hero", "walk.bvh", "posed.glb"))
    sp = X.spec_for("walk", "hero", "walk.bvh", "hero.glb")
    sp["map"] = [{**e, "target": {"thigh_l": "calf_l", "calf_l": "thigh_l"}.get(e["target"], e["target"])} for e in sp["map"]]
    plant("thigh_and_shin_swapped", ["map_hierarchy"], sp)
    r_ = Raw(hw["glb"])
    v = r_.slot("calf_l", "rotation")
    k = 30  # at a straight-leg frame, fold the shin forward about the rig's own lateral axis
    g_, W_ = glb_world(hw["glb"])
    lat = (W_[k, g_.names.index("calf_l"), :3, :3] / 0.01).T @ [1, 0, 0]
    v[k] = (R.from_quat(v[k]) * R.from_rotvec(lat * np.radians(-40))).as_quat()
    plant("knee_bent_backwards", ["joint_limits", "joint_flips"], W0, r_.save(tmp / "p_knee.glb"), None)
    plant("consent_withdrawn", ["rights"], X.spec_for("walk", "hero", "walk.bvh", "hero.glb", consent={"status": "withdrawn"}))
    check("every_planted_failure_caught", all(p["caught"] for p in planted), f"{sum(p['caught'] for p in planted)} of {len(planted)}")

    # ============================================================= 6. unknown is not a pass, and exit codes
    def run(spec, *extra, name="s"):
        p = fx / f"cli_{name}.json"
        p.write_text(json.dumps(spec), encoding="utf-8")
        return cli("bake", p, "--out", tmp / "cli" / name, *extra)

    r0 = run(X.spec_for("turn", "bean", "turn.bvh", "bean.glb"), name="ok")
    r1 = run(X.spec_for("turn", "bean", "turn.bvh", "bean.glb"), "--no-lock", name="nolock")
    r2 = run(X.spec_for("turn", "bean", "turn.bvh", "bean.glb", consent={"status": "unknown"}), name="consent")
    check("exit_codes_0_1_2", (r0.returncode, r1.returncode, r2.returncode) == (0, 1, 2) and "NEEDS_REVIEW" in r2.stdout, f"clean {r0.returncode}, no lock {r1.returncode}, consent unknown {r2.returncode}")
    rc = cli("check", fx / "cli_ok.json", "--glb", tmp / "p_rev_bean.glb", "--clip", "turn", "--report", tmp / "rep.json")
    check("check_command_gates_a_foreign_bake", rc.returncode == 1 and json.loads((tmp / "rep.json").read_text())["overall_status"] == "FAIL", f"exit {rc.returncode}")
    sp = X.spec_for("wave", "hero", "wave.bvh", "hero.glb", lock=False, root={"scale": 1.0})
    sp["map"] = [e for e in sp["map"] if e["role"].split(".")[0] not in ("thigh", "shin", "foot", "toe")]
    ru = run(sp, name="upper")
    rep = json.loads((tmp / "cli" / "upper" / "hero_wave.report.json").read_text())
    unk = [c["name"] for c in rep["checks"] if c["status"] == "UNKNOWN"]
    check("missing_legs_are_unknown_not_pass", ru.returncode == 2 and "foot_slide" in unk and "root_scale" in unk and "source_upright" in unk, f"exit {ru.returncode}, UNKNOWN: {', '.join(unk)}")

    def bad(name, mutate, text):
        sp = X.spec_for("walk", "hero", "walk.bvh", "hero.glb")
        mutate(sp)
        (fx / "cli_bad.json").write_text(json.dumps(sp), encoding="utf-8")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = RT.main(["bake", str(fx / "cli_bad.json"), "--out", str(tmp / "cli" / "bad")])
        return (name, code, code == 3 and text in err.getvalue(), err.getvalue().strip()[-90:])

    (fx / "trunc.bvh").write_text((fx / "walk.bvh").read_text()[:-400], encoding="utf-8")
    (fx / "nan.bvh").write_text(re.sub(r"(Frame Time: \S+\n)\S+", r"\1nan", (fx / "walk.bvh").read_text()), encoding="utf-8")
    (fx / "junk.glb").write_bytes(b"glTF" + bytes(40))
    nonuni = Raw(fx / "hero.glb")
    nonuni.js["nodes"][3]["scale"] = [1, 1.2, 1]
    nonuni.save(fx / "nonuni.glb")
    bads = [bad("up parallel to forward", lambda s: s["source"].update(up="+Z", forward="+Z"), "not perpendicular"),
            bad("no units", lambda s: s["source"].pop("units"), "missing units"),
            bad("no fps", lambda s: s["source"].pop("fps"), "fps must be stated"),
            bad("unknown joint", lambda s: s["map"][0].update(source="Hipz"), "no joint named"),
            bad("no map", lambda s: s.update(map=[]), "no automatic mapping"),
            bad("target twice", lambda s: s["map"][1].update(target="pelvis"), "appears twice"),
            bad("truncated BVH", lambda s: s["source"].update(file="trunc.bvh"), "motion block has"),
            bad("NaN in BVH", lambda s: s["source"].update(file="nan.bvh"), "non-finite"),
            bad("junk GLB", lambda s: s["target"].update(file="junk.glb"), "GLB"),
            bad("non-uniform scale", lambda s: s["target"].update(file="nonuni.glb"), "non-uniform"),
            bad("odd consent", lambda s: s["consent"].update(status="sure"), "consent"),
            bad("no motion kind", lambda s: s.pop("motion_source"), "motion_source.kind"),
            bad("range past the end", lambda s: s["clip"].update(range=[0, 99]), "outside the source"),
            bad("lock without legs", lambda s: s.update(map=[e for e in s["map"] if "shin" not in e["role"]]), "not mapped")]
    real = cli("bake", fx / "cli_bad.json", "--out", tmp / "cli" / "bad2")  # once as a real process
    usage = cli("bake")
    check("bad_input_exits_3", all(b[2] for b in bads) and real.returncode == 3 and "Traceback" not in real.stderr and usage.returncode == 3, f"{sum(b[2] for b in bads)} of {len(bads)}" + "".join(f"; {b[0]}: exit {b[1]} {b[3]}" for b in bads if not b[2]))

    sp = X.spec_for("walk", "bean", "walk.bvh", "bean.glb")
    sp["clip"] = {"name": "one_cycle", "range": [1.0, 2.0], "loop": True}
    rep, pr = RT.run_bake(sp, fx, tmp / "range")
    man = json.loads(pr["manifest"].read_text())
    full = glb_world(kept[("bean", "walk")][2]["glb"])[1][30:61, :, :3, 3]
    cut = glb_world(pr["glb"])[1][:, :, :3, 3]
    check("clip_range", rep["overall_status"] == "PASS" and man["clip_range"]["source_frames"] == [30, 60] and man["clip_range"]["start"] == 1.0 and np.abs(full - cut).max() < 1e-4,
          f"1.0 to 2.0 s cut from the walk equals frames 30 to 60 of the full bake within {np.abs(full - cut).max() * 1000:.3f} mm, loop seam {rep['numbers']['loop_seam']['max_deg']} deg")

    # ============================================================= 7. outside readers: Blender and Three.js
    blender = blender_path()
    worst, ver, named = {}, None, True
    if blender:
        for rig, m in (("hero", "walk"), ("bean", "turn"), ("hero", "wave")):
            p = kept[(rig, m)][2]
            g, W = glb_world(p["glb"])
            fr = [0, 7, 20, len(W) - 1]
            r = subprocess.run([blender, "--background", "--factory-startup", "--disable-autoexec", "--python-exit-code", "1", "--python", str(HERE / "crosscheck_blender.py"),
                                "--", str(p["glb"]), str(p["bvh"]), json.dumps(fr), "30", str(tmp / "bl.json")], capture_output=True, text=True)
            if r.returncode:
                worst[f"{rig} {m}"] = (9.0, 9.0)
                continue
            rj = json.loads((tmp / "bl.json").read_text())
            ver = rj["version"]
            named = named and rj["actions"] == [m]
            worst[f"{rig} {m}"] = tuple(max(float(np.linalg.norm(W[int(f_), g.names.index(n), :3, 3] - q)) for f_, bb in rj[kind].items() for n, q in bb.items() if n in g.names) for kind in ("glb", "bvh"))
            NUM.setdefault("blender_first_frame", {})[f"{rig} {m}"] = {"glb": rj["glb_first_frame"], "bvh": rj["bvh_first_frame"]}
    check("blender_agrees", bool(worst) and named and max(max(v) for v in worst.values()) < 2e-4, f"Blender {ver}, clip names kept: " + ("; ".join(f"{k} GLB {a * 1000:.3f} mm, BVH {b_ * 1000:.3f} mm" for k, (a, b_) in worst.items()) or "not found"))

    def spec_file(rig, m):
        p = fx / f"view_{rig}_{m}.json"
        p.write_text(json.dumps(kept[(rig, m)][0]), encoding="utf-8")
        return p

    order = [("hero", "walk", False), ("bean", "walk", False), ("bean", "walk", True), ("bean", "turn", False), ("bean", "turn", True), ("hero", "wave", False)]
    items = []
    for rig, m, fr in order:
        items.append((f"{m.capitalize()} on {rig} :: {'no lock' if fr else 'locked'}", *load.read_spec(spec_file(rig, m)), kept[(rig, m, "free")][2]["glb"] if fr else kept[(rig, m)][2]["glb"]))
        if fr:
            items[-1] = (items[-1][0], {**items[-1][1], "contacts": {"lock": False}}, items[-1][2], items[-1][3])
    viewer.write(OUT / "viewer.html", items)
    job = {"page": str(OUT / "viewer.html"), "takes": [], "out": str(tmp / "three.json"),
           "shots": [{"index": 0, "time": 0.37, "cam": "three", "file": str(tmp / "v0.png")}, {"index": 2, "time": 1.2, "cam": "three", "file": str(tmp / "v1.png")},
                     {"index": 4, "time": 2.4, "cam": "feet", "file": str(tmp / "v2.png"), "hideSource": True}, {"index": 3, "time": 2.4, "cam": "feet", "file": str(tmp / "v3.png")},
                     {"index": 5, "time": 0.5, "cam": "front", "file": str(tmp / "v4.png"), "width": 390, "height": 844, "hideSource": False}]}
    for i, (rig, m, fr) in enumerate(order):
        g = I.GlbClip(items[i][3])
        job["takes"].append({"index": i, "times": [0.0, 0.4, 1.0333333], "names": [n for n in g.names if n not in ("Armature", "Body")], "verts": [0, 100, 700, 1500]})
    (tmp / "job.json").write_text(json.dumps(job), encoding="utf-8")
    r = subprocess.run(["node", str(HERE / "crosscheck_three.mjs"), str(tmp / "job.json")], capture_output=True, text=True)
    jw = vw = 9.0
    browser = None
    if r.returncode == 0:
        th = json.loads((tmp / "three.json").read_text())
        browser, jw, vw = th["browser"], 0.0, 0.0
        for k, spec_ in zip(th["takes"], job["takes"]):
            g = I.GlbClip(items[k["index"]][3])
            W = g.world([row["t"] for row in k["rows"]])
            V, _ = g.skin(W)
            for i, row in enumerate(k["rows"]):
                jw = max(jw, float(np.abs(W[i, [g.names.index(n) for n in spec_["names"]]][:, :3, 3] - row["joints"]).max()))
                vw = max(vw, float(np.abs(V[i, spec_["verts"]] - row["verts"]).max()))
        NUM["viewer_overflow_at_390px"] = th["overflow"]
    check("three_js_agrees", jw < 2e-4 and vw < 2e-4, f"{browser}: {len(order)} takes at 3 times, joints {jw * 1000:.4f} mm, skinned vertices {vw * 1000:.4f} mm" if r.returncode == 0 else r.stderr[-200:])
    if r.returncode == 0:
        stds = [float(np.asarray(Image.open(tmp / f"v{i}.png").convert("L"), float).std()) for i in range(5)]
        check("viewer_renders", min(stds) > 12 and not th["overflow"], f"five views, gray spread {min(stds):.1f} to {max(stds):.1f}, no sideways scroll at 390 px")
        ims = [Image.open(tmp / f"v{i}.png").convert("RGB").resize((560, 332), Image.LANCZOS) for i in range(4)]
        mont = Image.new("RGB", (1120, 664))
        for i, im in enumerate(ims):
            mont.paste(im, ((i % 2) * 560, (i // 2) * 332))
        mont.save(OUT / "viewer.png", optimize=True)
        if os.environ.get("RETARGET_KEEP_SHOTS"):
            Image.open(tmp / "v4.png").save(Path(os.environ["RETARGET_KEEP_SHOTS"]) / "phone.png")

    # ============================================================= 8. contact sheets for a person
    sizes = {}
    sheets = (("hero", "walk"), ("bean", "walk"), ("bean", "turn"), ("hero", "wave"))
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(sheet.write, [OUT / f"sheet_{r_}_{m}.png" for r_, m in sheets], [kept[k][0] for k in sheets], [fx] * 4,
                      [kept[k][2]["glb"] for k in sheets], [kept[(*k, "free")][2]["glb"] for k in sheets]))
    for rig, m in sheets:
        p = OUT / f"sheet_{rig}_{m}.png"
        Image.open(p).convert("RGB").quantize(200, kmeans=1, dither=Image.Dither.NONE).save(p, optimize=True)
        a = np.asarray(Image.open(p).convert("RGB"), float)
        # each of the 24 pose tiles must hold a figure: non-background pixels well above the line art
        tiles = [float((np.abs(a[70 + r_i * 258:70 + r_i * 258 + 232, 132 + c * 168:300 + c * 168] - [242, 244, 241]).max(-1) > 40).mean()) for r_i in range(3) for c in range(8)]
        sizes[p.name] = (round(min(tiles), 3), p.stat().st_size)
    check("contact_sheets_show_a_figure_in_every_tile", all(v[0] > 0.015 for v in sizes.values()), str(sizes))

    # deliverables kept as an example
    for old in OUT.glob("bean_walk.*"):
        old.unlink()
    for k in ("glb", "bvh", "map", "manifest", "report"):
        shutil.copyfile(kept[("bean", "walk")][2][k], OUT / kept[("bean", "walk")][2][k].name)
    sp = copy.deepcopy(kept[("bean", "walk")][0])
    (HERE / "spec.example.json").write_text(json.dumps(sp, indent=1) + "\n", encoding="utf-8", newline="\n")
    total = sum(f_.stat().st_size for f_ in OUT.rglob("*") if f_.is_file() and f_.name != "result.json")
    bad_text = [f_.name for f_ in OUT.rglob("*") if f_.suffix in (".json", ".bvh") and re.search(r"[A-Za-z]:[\\/]|/Users/|\\\\Users", f_.read_text(encoding="utf-8"))]
    check("outputs_small_and_portable", total < 1_950_000 and not bad_text, f"{total / 1e6:.2f} MB in out/, no absolute paths")

    shutil.rmtree(tmp, ignore_errors=True)
    result = {"tool": "retarget", "pass": all(c["pass"] for c in CHECKS), "checks": CHECKS, "numbers": NUM, "planted": planted, "seconds": round(time.time() - T0, 1)}
    (OUT / "result.json").write_text(json.dumps(result, indent=1, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    print(f"{sum(c['pass'] for c in CHECKS)}/{len(CHECKS)} checks, {result['seconds']} s")
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())

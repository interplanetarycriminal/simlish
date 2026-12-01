"""Armor clearance in test poses and through every action.

  blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python checks/clearance.py -- \
      ANIM_BLEND OUT_JSON [--step 4] [--tolerance 0.004] [--defect PART:dx,dy,dz]

Pairs are rigid solids on different bones. A pair that touches is measured by its separation depth: the shortest
move, over 26 directions, that frees the two surfaces (bisected to 0.1 mm). Unlike vertex depth, this does not
understate a thin plate that passes right through another one. Parts fully inside another part are found with a
signed ray count. Two overlapping boxes with a known 10 mm overlap calibrate the measure on every run.
"""
import itertools
import json
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index("--") + 1:]
blend, out = argv[0], argv[1]
opt = lambda k, d: argv[argv.index(k) + 1] if k in argv else d
STEP, TOL = int(opt("--step", "4")), float(opt("--tolerance", "0.004"))
DEFECT = opt("--defect", None)
MAX_DEPTH = 0.12
# Joints that nest by design: a pod hangs on its yoke, a yoke turns on its knuckle.
DESIGNED = [("yoke_", "pod_"), ("yoke_knuckles", "yoke_"), ("yoke_knuckles", "pack_body"), ("hand_", "fingers_")]
CLASSES = ("armor", "mechanism")
SOLID_EXTRA = ("hand_", "fingers_")

DIRS = [Vector(d).normalized() for d in itertools.product((-1, 0, 1), repeat=3) if any(d)]


def tree(v, f):
    return BVHTree.FromPolygons(v.tolist(), f, all_triangles=False)


def depth(va, fa, vb, fb, tb=None):
    """Shortest separating move in meters, 0 when the surfaces do not cross."""
    if len(va) > len(vb):
        va, fa, vb, fb, tb = vb, fb, va, fa, None
    tb = tb or tree(vb, fb)
    if not tree(va, fa).overlap(tb):
        return 0.0
    best = MAX_DEPTH
    for d in DIRS:
        d = np.array(d)
        hit = lambda s: bool(tree(va + d * s, fa).overlap(tb))
        s, lo = 0.0005, 0.0
        while s < best and hit(s):
            lo, s = s, s * 2
        if s >= best:
            if hit(best):
                continue
            s = best
        while s - lo > 1e-4:
            m = (s + lo) / 2
            if hit(m):
                lo = m
            else:
                s = m
        best = min(best, s)
    return best


RAYS = [Vector((0.137, 0.291, 0.947)), Vector((-0.611, 0.533, 0.585)), Vector((0.702, -0.655, 0.279))]


def contained(p, t):
    """Signed ray count along three directions: inside only when every direction agrees."""
    for d in RAYS:
        o, n = Vector(p), 0
        for _ in range(64):
            loc, nrm, _, _ = t.ray_cast(o, d)
            if loc is None:
                break
            n += 1 if nrm.dot(d) > 0 else -1
            o = loc + d * 1e-5
        if n <= 0:
            return False
    return True


def box(cx, s):
    v = np.array([(cx + x * s, y * s, z * s) for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)])
    return v, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]


# Calibration against a closed form: 0.1 m boxes 0.09 m apart overlap by exactly 10 mm, 0.11 m apart by none.
va, fa = box(0, 0.1)
vb, fb = box(0.09, 0.1)
vb = vb + np.array([0, 0.013, 0.017])
vc, fc = box(0.11, 0.1)
calib = {"overlap_10mm_measured": round(depth(va, fa, vb, fb), 5), "gap_measured": round(depth(va, fa, vc, fc), 5)}

bpy.ops.wm.open_mainfile(filepath=blend)
scene = bpy.context.scene
arm = next(o for o in scene.objects if o.type == "ARMATURE")
parts = [o for o in scene.objects if o.type == "MESH" and (o.get("part_class") in CLASSES or o.name.startswith(SOLID_EXTRA))]
bone_of = {o.name: o.parent_bone for o in parts}
bones = arm.data.bones
local = {o.name: (np.array([v.co for v in o.data.vertices]), [tuple(p.vertices) for p in o.data.polygons]) for o in parts}
if DEFECT:
    nm, xyz = DEFECT.split(":")
    local[nm] = (local[nm][0] + np.array([float(x) for x in xyz.split(",")]), local[nm][1])


def designed(a, b):
    return any((a.startswith(x) and b.startswith(y)) or (b.startswith(x) and a.startswith(y)) for x, y in DESIGNED)


pairs = [(a.name, b.name) for a, b in itertools.combinations(parts, 2)
         if bone_of[a.name] != bone_of[b.name] and not designed(a.name, b.name)]
if not (arm.animation_data and arm.animation_data.nla_tracks):
    raise SystemExit("no actions")
actions = {t.name: t.strips[0].action for t in arm.animation_data.nla_tracks}
frames = [("bind", None, 0)]
named = {("liftoff", 0): "idle", ("liftoff", 30): "crouch", ("liftoff", 36): "launch", ("hover", 48): "hover", ("landing", 33): "touchdown", ("landing", 39): "absorb", ("landing", 60): "stow"}
for n, act in actions.items():
    last = int(act.frame_range[1])
    fs = sorted(set(range(0, last + 1, STEP)) | {f for (c, f) in named if c == n})
    frames += [(named.get((n, f), f"{n}@{f}"), n, f) for f in fs]

worst, hits, per_pose = {}, 0, {}
for label, clip, f in frames:
    if clip is None:
        arm.animation_data.action = None
        for pb in arm.pose.bones:
            pb.matrix_basis.identity()
        bpy.context.view_layer.update()
    else:
        arm.animation_data.action = actions[clip]
        arm.animation_data.action_slot = actions[clip].slots[0]
        scene.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    world = {}
    for o in parts:
        M = np.array(o.evaluated_get(dg).matrix_world)
        v = local[o.name][0] @ M[:3, :3].T + M[:3, 3]
        world[o.name] = (v, v.min(0), v.max(0))
    trees = {}

    def T(n):
        if n not in trees:
            trees[n] = tree(world[n][0], local[n][1])
        return trees[n]
    top = 0.0
    for a, b in pairs:
        va, la, ha = world[a]
        vb, lb, hb = world[b]
        if (la > hb).any() or (lb > ha).any():
            continue
        dep = 0.0
        if T(a).overlap(T(b)):
            dep = depth(va, local[a][1], vb, local[b][1])
        elif contained(va[0], T(b)) or contained(vb[0], T(a)):
            dep = MAX_DEPTH
        if dep > 0:
            hits += 1
            top = max(top, dep)
            k = f"{a}|{b}"
            if dep > worst.get(k, (0, ""))[0]:
                worst[k] = (dep, label)
    per_pose[label] = round(top, 5)

ranked = sorted(worst.items(), key=lambda kv: -kv[1][0])
res = {"tolerance_m": TOL, "parts": len(parts), "pairs": len(pairs), "poses": len(frames), "calibration": calib,
       "max_depth_m": round(ranked[0][1][0], 5) if ranked else 0.0,
       "pairs_over_tolerance": [{"pair": k, "depth_m": round(d, 5), "pose": p} for k, (d, p) in ranked if d > TOL],
       "pairs_touching_within_tolerance": [{"pair": k, "depth_m": round(d, 5), "pose": p} for k, (d, p) in ranked if d <= TOL],
       "named_poses_m": {k: v for k, v in per_pose.items() if "@" not in k}, "designed_contacts": DESIGNED, "defect": DEFECT}
json.dump(res, open(out, "w", encoding="utf-8", newline="\n"), indent=1)
print("CLEARANCE", json.dumps({k: res[k] for k in ("pairs", "poses", "max_depth_m", "calibration")}))
for e in res["pairs_over_tolerance"]:
    print("  over", e)
for e in res["pairs_touching_within_tolerance"]:
    print("  touch", e)

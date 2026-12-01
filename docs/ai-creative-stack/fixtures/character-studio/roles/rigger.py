"""Rigger: skeleton, rigid parenting, one skinned part, bakeable control constraints, bind pose and bone map.

  blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python roles/rigger.py

Reads handoff/modeler/. Writes only handoff/rigger/. Rigid armor is parented to bones. Only the pennant is
skinned. Constraints are limited to kinds that bake to plain bone transforms: leg IK with a pole, and
Copy Rotation for the feet and for the thruster gimbals.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

from lib.common import HANDOFF, bible, r, read_json, rel, sha256, write_json  # noqa: E402

SRC, OUT = HANDOFF / "modeler", HANDOFF / "rigger"
VANE_N, VANE_LEN = 6, 0.66


def bone_table(P):
    """(name, parent, head, tail, deform)"""
    V = lambda k: Vector(P[k])
    up = Vector((0, 0, 1))
    T = [("root", None, V("root"), Vector((0, 0.25, 0)), True),
         ("hips", "root", V("hips"), V("spine"), True), ("spine", "hips", V("spine"), V("chest"), True),
         ("chest", "spine", V("chest"), V("neck"), True), ("neck", "chest", V("neck"), V("head"), True),
         ("head", "neck", V("head"), V("vane"), True)]
    for s in ("L", "R"):
        T.append((f"shutter_{s}", "head", V("shutter"), V("shutter") + up * 0.08, True))
    prev = "head"
    for k in range(VANE_N):
        a = V("vane") + Vector((0, VANE_LEN * k / VANE_N, 0.062))
        b = V("vane") + Vector((0, VANE_LEN * (k + 1) / VANE_N, 0.062))
        T.append((f"vane_{k + 1:02d}", prev, a, b, True))
        prev = f"vane_{k + 1:02d}"
    for s in ("L", "R"):
        T += [(f"clavicle_{s}", "chest", V(f"clavicle_{s}"), V(f"shoulder_{s}"), True),
              (f"upper_arm_{s}", f"clavicle_{s}", V(f"shoulder_{s}"), V(f"elbow_{s}"), True),
              (f"forearm_{s}", f"upper_arm_{s}", V(f"elbow_{s}"), V(f"wrist_{s}"), True),
              (f"hand_{s}", f"forearm_{s}", V(f"wrist_{s}"), V(f"knuckle_{s}"), True),
              (f"fingers_{s}", f"hand_{s}", V(f"knuckle_{s}"), V(f"hand_end_{s}"), True),
              (f"thigh_{s}", "hips", V(f"hip_{s}"), V(f"knee_{s}"), True),
              (f"shin_{s}", f"thigh_{s}", V(f"knee_{s}"), V(f"ankle_{s}"), True),
              (f"foot_{s}", f"shin_{s}", V(f"ankle_{s}"), V(f"toe_{s}"), True)]
    for q in ("UL", "UR", "LL", "LR"):
        T += [(f"yoke_{q}", "chest", V(f"yoke_{q}"), V(f"pod_{q}"), True),
              (f"pod_{q}", f"yoke_{q}", V(f"pod_{q}"), V(f"pod_{q}") - up * 0.15, True)]
    # Controls: never exported.
    for s in ("L", "R"):
        T.append((f"ctrl_foot_{s}", "root", V(f"ankle_{s}"), V(f"toe_{s}"), False))
        knee = V(f"knee_{s}")
        T.append((f"ctrl_knee_{s}", "root", knee + Vector((0.10 if s == "L" else -0.10, -0.55, 0)), knee + Vector((0.10 if s == "L" else -0.10, -0.55, 0.08)), False))
    for q in ("UL", "UR", "LL", "LR"):
        T.append((f"ctrl_gimbal_{q}", "root", V(f"pod_{q}"), V(f"pod_{q}") - up * 0.15, False))
    return T


def main():
    H = read_json(SRC / "handoff.json")
    assert sha256(SRC / "model.blend") == H["blend_sha256"], "model.blend does not match its handoff"
    bpy.ops.wm.open_mainfile(filepath=str(SRC / "model.blend"))
    scene = bpy.context.scene
    fr = bible()["frame_rate"]
    scene.render.fps, scene.render.fps_base = fr["num"], fr["den"]
    table = bone_table(H["pivots"])
    arm_data = bpy.data.armatures.new("skerry_skeleton")
    arm = bpy.data.objects.new("skerry_rig", arm_data)
    scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for name, parent, head, tail, deform in table:
        b = arm_data.edit_bones.new(name)
        b.head, b.tail, b.use_deform = head, tail, deform
        if name.startswith(("thigh", "shin", "foot", "ctrl_foot")):
            b.align_roll(Vector((0, -1, 0)) if not name.endswith(("foot_L", "foot_R")) else Vector((0, 0, 1)))
        elif name.startswith(("upper_arm", "forearm", "hand", "fingers")):
            b.align_roll(Vector((0, -1, 0)))
        elif name.startswith("vane"):
            b.align_roll(Vector((0, 0, 1)))
        else:
            b.align_roll(Vector((0, -1, 0)) if abs((tail - head).normalized().y) < 0.9 else Vector((0, 0, 1)))
        if parent:
            b.parent = arm_data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"

    # Rigid parenting: every part follows the bone named after its group.
    before = {o.name: o.matrix_world.copy() for o in scene.objects if o != arm}
    group_bone = {g: g for g in (b.name for b in arm_data.bones)}
    group_bone["vane"] = "vane_01"
    part_bone = {}
    for o in [o for o in scene.objects if "group" in o]:
        bone = group_bone[o["group"]]
        part_bone[o.name] = bone
        if o.get("part_class") == "cloth":
            continue
        mw = o.matrix_world.copy()
        o.parent, o.parent_type, o.parent_bone = arm, "BONE", bone
        bpy.context.view_layer.update()
        o.matrix_world = mw

    # The pennant: smooth weights along its length, at most two bones per vertex.
    pen = scene.objects["vane_pennant"]
    pen_loc = pen.location.copy()
    for k in range(VANE_N):
        pen.vertex_groups.new(name=f"vane_{k + 1:02d}")
    worst = 0.0
    for v in pen.data.vertices:
        s = max(0.0, (v.co.y + pen_loc.y - H["pivots"]["vane"][1]) / VANE_LEN) * VANE_N
        k = min(VANE_N - 1, int(s))
        f = s - k
        w = {k: 1.0}
        if f > 0.5 and k < VANE_N - 1:
            t = (f - 0.5)
            w = {k: 1 - t, k + 1: t}
        elif f < 0.5 and k > 0:
            t = (0.5 - f)
            w = {k: 1 - t, k - 1: t}
        for bk, ww in w.items():
            pen.vertex_groups[f"vane_{bk + 1:02d}"].add([v.index], ww, "REPLACE")
        worst = max(worst, abs(sum(w.values()) - 1))
    mod = pen.modifiers.new("Armature", "ARMATURE")
    mod.object = arm
    pen.parent = arm

    # Constraints.
    cons = []
    for s in ("L", "R"):
        shin = arm.pose.bones[f"shin_{s}"]
        ik = shin.constraints.new("IK")
        ik.name, ik.target, ik.subtarget, ik.chain_count = "leg_ik", arm, f"ctrl_foot_{s}", 2
        ik.pole_target, ik.pole_subtarget = arm, f"ctrl_knee_{s}"
        ik.use_stretch, ik.iterations = False, 200
        cons.append({"bone": shin.name, "type": "IK", "target": ik.subtarget, "pole": ik.pole_subtarget, "chain": 2})
        cr = arm.pose.bones[f"foot_{s}"].constraints.new("COPY_ROTATION")
        cr.name, cr.target, cr.subtarget = "foot_rot", arm, f"ctrl_foot_{s}"
        cons.append({"bone": f"foot_{s}", "type": "COPY_ROTATION", "target": cr.subtarget})
    for q in ("UL", "UR", "LL", "LR"):
        cr = arm.pose.bones[f"pod_{q}"].constraints.new("COPY_ROTATION")
        cr.name, cr.target, cr.subtarget = "gimbal", arm, f"ctrl_gimbal_{q}"
        cons.append({"bone": f"pod_{q}", "type": "COPY_ROTATION", "target": cr.subtarget})

    # Pole angle: choose by measurement, so the rest pose does not twist.
    bpy.context.view_layer.update()
    rest = {b.name: b.matrix_local.copy() for b in arm_data.bones}

    def rest_error(names):
        bpy.context.view_layer.update()
        ev = arm.evaluated_get(bpy.context.evaluated_depsgraph_get())
        return max(((ev.pose.bones[n].matrix.to_3x3() @ Vector((1, 0, 0))) - (rest[n].to_3x3() @ Vector((1, 0, 0)))).length for n in names)
    for s in ("L", "R"):
        ik = arm.pose.bones[f"shin_{s}"].constraints["leg_ik"]
        best = min((_err(ik, a, rest_error, s), a) for a in np.radians(np.arange(-180, 180, 5)))
        lo = best[1]
        for step in (1.0, 0.1, 0.01):
            best = min((_err(ik, a, rest_error, s), a) for a in lo + np.radians(np.arange(-6, 7) * step))
            lo = best[1]
        ik.pole_angle = float(lo)
        next(c for c in cons if c["bone"] == f"shin_{s}")["pole_angle_deg"] = round(math.degrees(lo), 3)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ev = arm.evaluated_get(dg)
    rest_dev = max((ev.pose.bones[n].matrix.translation - m.translation).length for n, m in rest.items())
    moved = max((o.matrix_world.translation - before[o.name].translation).length for o in scene.objects if o.name in before)
    turned = max(max(abs(a - b) for ra, rb in zip(o.matrix_world.to_3x3(), before[o.name].to_3x3()) for a, b in zip(ra, rb)) for o in scene.objects if o.name in before)

    # Test poses: IK must reach its target, and the foot must keep the control's rotation.
    tests = {}
    for label, hips_dz, foot in (("crouch", -0.12, (0, 0, 0)), ("stride", -0.06, (0.02, -0.08, 0.04)), ("tuck", 0.0, (0.0, 0.07, 0.10))):
        for pb in arm.pose.bones:
            pb.matrix_basis = Matrix()
        arm.pose.bones["hips"].location = rest["hips"].to_3x3().inverted() @ Vector((0, 0, hips_dz))
        for s in ("L", "R"):
            arm.pose.bones[f"ctrl_foot_{s}"].location = rest[f"ctrl_foot_{s}"].to_3x3().inverted() @ Vector((foot[0] * (1 if s == "L" else -1), foot[1], foot[2]))
        bpy.context.view_layer.update()
        ev = arm.evaluated_get(bpy.context.evaluated_depsgraph_get())
        err = max((ev.pose.bones[f"foot_{s}"].head - ev.pose.bones[f"ctrl_foot_{s}"].head).length for s in ("L", "R"))
        sym = abs(ev.pose.bones["shin_L"].head.x + ev.pose.bones["shin_R"].head.x)
        det = min(ev.pose.bones[b.name].matrix.to_3x3().determinant() for b in arm_data.bones)
        tests[label] = {"ik_error_m": round(err, 6), "knee_symmetry_m": round(sym, 6), "min_determinant": round(det, 6),
                        "knee_forward_m": round(float(-ev.pose.bones["shin_L"].head.y), 5)}
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix()
    bpy.context.view_layer.update()

    OUT.mkdir(parents=True, exist_ok=True)
    blend = OUT / "rig.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend), compress=True, check_existing=False)
    for extra in OUT.glob("*.blend1"):
        extra.unlink()
    write_json(OUT / "handoff.json", {
        "schema_version": "1.0", "role": "rigger", "blend": rel(blend), "blend_sha256": sha256(blend),
        "input": {"model_blend_sha256": H["blend_sha256"]}, "armature": arm.name,
        "bone_map": {n: {"parent": p, "head": r(h, 5), "tail": r(t, 5), "export": d} for n, p, h, t, d in table},
        "export_bones": [n for n, _, _, _, d in table if d], "control_bones": [n for n, _, _, _, d in table if not d],
        "part_bone": {k: v for k, v in part_bone.items() if scene.objects[k].type == "MESH"},
        "socket_bone": {k: v for k, v in part_bone.items() if scene.objects[k].type == "EMPTY"},
        "skinned_parts": ["vane_pennant"], "constraints": cons, "constraint_policy": "Only constraints that bake to bone transforms. Controls are never exported.",
        "measurements": {"parts_moved_m": round(moved, 9), "parts_turned": round(turned, 9), "rest_pose_deviation_m": round(rest_dev, 6),
                         "weight_sum_error": round(worst, 9), "max_influences": 2, "test_poses": tests},
    })
    print("RIGGER", len(arm_data.bones), "bones", "rest dev", rest_dev, tests)


def _err(ik, a, rest_error, s):
    ik.pole_angle = float(a)
    return rest_error([f"thigh_{s}"])


main()

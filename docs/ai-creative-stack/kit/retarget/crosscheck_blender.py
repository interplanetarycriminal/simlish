"""Run inside Blender: import a baked GLB and BVH and write every bone head's world position at some frames.

  blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python crosscheck_blender.py -- \
      GLB BVH '[0, 10]' FPS OUT.json

Positions are written in glTF axes (Blender's x, z, -y). Frames count from the first key of each action.
"""
import json
import sys

import bpy

glb, bvh, frames, fps, out = sys.argv[sys.argv.index("--") + 1:]
frames = json.loads(frames)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = int(fps)


def grab(arm):
    start = int(round(arm.animation_data.action.frame_range[0]))
    res = {}
    for f in frames:
        scene.frame_set(start + f)
        ev = arm.evaluated_get(bpy.context.evaluated_depsgraph_get())
        res[str(f)] = {b.name: [p.x, p.z, -p.y] for b in ev.pose.bones for p in [ev.matrix_world @ b.head]}
    return res, start


bpy.ops.import_scene.gltf(filepath=glb)
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
report = {"version": bpy.app.version_string, "actions": [a.name for a in bpy.data.actions]}
report["glb"], report["glb_first_frame"] = grab(arm)
have = set(bpy.data.objects)
bpy.ops.import_anim.bvh(filepath=bvh, axis_forward="-Z", axis_up="Y", global_scale=1.0, frame_start=0)
report["bvh"], report["bvh_first_frame"] = grab(next(o for o in bpy.data.objects if o not in have and o.type == "ARMATURE"))
with open(out, "w", encoding="utf-8") as fh:
    json.dump(report, fh)

"""Blender-made fixtures for meshgate's test. Runs inside Blender.

  blender --background --factory-startup --python-exit-code 1 --python fixtures_blender.py -- OUT_DIR

Writes OUT_DIR/skinned_ok.glb: a closed 20 x 20 x 80 mm column with two bones, weights blended along its height
(each vertex sums to 1), exported with skins. The test corrupts a copy of it for the bad-weights fixture.
"""
import os
import sys

import bpy

out_dir = sys.argv[sys.argv.index("--") + 1:][0]
os.makedirs(out_dir, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

h, s, rings = 0.08, 0.01, 5
verts, faces = [], []
for k in range(rings):
    z = h * k / (rings - 1)
    verts += [(-s, -s, z), (s, -s, z), (s, s, z), (-s, s, z)]
for k in range(rings - 1):
    a, b = 4 * k, 4 * (k + 1)
    for i in range(4):
        j = (i + 1) % 4
        faces.append((a + i, a + j, b + j, b + i))
faces.append((3, 2, 1, 0))
top = 4 * (rings - 1)
faces.append((top, top + 1, top + 2, top + 3))
me = bpy.data.meshes.new("body")
me.from_pydata(verts, [], faces)
me.update()
body = bpy.data.objects.new("body", me)
scene.collection.objects.link(body)

arm_data = bpy.data.armatures.new("rig")
arm = bpy.data.objects.new("rig", arm_data)
scene.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="EDIT")
lower = arm_data.edit_bones.new("lower")
lower.head, lower.tail = (0, 0, 0), (0, 0, h / 2)
upper = arm_data.edit_bones.new("upper")
upper.head, upper.tail = (0, 0, h / 2), (0, 0, h)
upper.parent, upper.use_connect = lower, True
bpy.ops.object.mode_set(mode="OBJECT")

body.parent = arm
mod = body.modifiers.new("rig", "ARMATURE")
mod.object = arm
g_lo, g_hi = body.vertex_groups.new(name="lower"), body.vertex_groups.new(name="upper")
for v in me.vertices:
    t = v.co.z / h
    w_hi = min(max((t - 0.25) / 0.5, 0.0), 1.0)
    if w_hi < 1.0:
        g_lo.add([v.index], 1.0 - w_hi, "REPLACE")
    if w_hi > 0.0:
        g_hi.add([v.index], w_hi, "REPLACE")

bpy.ops.object.select_all(action="SELECT")
bpy.ops.export_scene.gltf(filepath=os.path.join(out_dir, "skinned_ok.glb"), export_format="GLB", use_selection=False,
                          export_skins=True, export_animations=False, export_yup=True, export_apply=False)
print("wrote", os.path.join(out_dir, "skinned_ok.glb"))

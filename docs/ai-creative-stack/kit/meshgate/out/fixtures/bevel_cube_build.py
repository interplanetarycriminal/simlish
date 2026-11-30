"""A 20 mm cube with a bevel modifier: the evaluated mesh differs from the base mesh."""
import bpy
import bmesh

me = bpy.data.meshes.new("cube")
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=0.02)
bm.to_mesh(me)
bm.free()
ob = bpy.data.objects.new("cube", me)
bpy.context.scene.collection.objects.link(ob)
ob.location = (0.0, 0.0, 0.01)
mod = ob.modifiers.new("bevel", "BEVEL")
mod.width = 0.002
mod.segments = 3
mod.limit_method = "NONE"

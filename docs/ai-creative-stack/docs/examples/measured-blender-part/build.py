"""Workflow 21 example: a 20 mm cube, 1.5 mm bevel, 6 mm through-hole. Data API plus two modifiers; meters throughout."""
import bpy
import bmesh

MM = 0.001
SIZE, BEVEL, SEGMENTS, HOLE_D = 20.0 * MM, 1.5 * MM, 3, 6.0 * MM


def mesh_object(name, build):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    try:
        build(bm)
        bm.to_mesh(me)
    finally:
        bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


part = mesh_object("part", lambda bm: bmesh.ops.create_cube(bm, size=SIZE))
part.location = (0.0, 0.0, SIZE / 2)  # sits on the ground plane

# The cutter is longer than the part so the hole goes all the way through; it never renders or exports.
cutter = mesh_object("cutter", lambda bm: bmesh.ops.create_cone(
    bm, cap_ends=True, segments=48, radius1=HOLE_D / 2, radius2=HOLE_D / 2, depth=SIZE * 1.5))
cutter.location = part.location
cutter.hide_render = True
cutter.hide_viewport = True

bevel = part.modifiers.new("bevel", "BEVEL")
bevel.width, bevel.segments, bevel.limit_method = BEVEL, SEGMENTS, "NONE"
hole = part.modifiers.new("hole", "BOOLEAN")
hole.operation, hole.object, hole.solver = "DIFFERENCE", cutter, "EXACT"

import bpy, json
from mathutils import Vector
out = {"version": bpy.app.version_string, "materials": [], "lights": []}
for m in bpy.data.materials:
    if "designmd_role" not in m:
        continue
    n = next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
    i = n.inputs
    out["materials"].append({"name": m.name, "base": list(i["Base Color"].default_value)[:3], "roughness": i["Roughness"].default_value, "metallic": i["Metallic"].default_value, "coat": i["Coat Weight"].default_value if "Coat Weight" in i else None, "emission": i["Emission Strength"].default_value})
for o in bpy.data.objects:
    if "designmd_light" in o:
        d = o.matrix_world.to_3x3() @ Vector((0, 0, -1))
        out["lights"].append({"name": o["designmd_light"], "type": o.data.type, "energy": o.data.energy, "color": list(o.data.color), "toOrigin": d.dot(-o.location.normalized())})
print("READBACK " + json.dumps(out))

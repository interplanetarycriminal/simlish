"""Integrator, export step: the delivery GLB and the Blender-evaluated reference poses the runtime is checked against.

  blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python roles/export_glb.py

Reads handoff/animator/. Writes only out/skerry.glb and handoff/export/ (reference.json, handoff.json). The control bones and constraints stay in the authoring file; the GLB holds export bones only.
"""
import struct
import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
import bpy  # noqa: E402
import numpy as np  # noqa: E402

from lib.common import HANDOFF, ROOT, bible, r, read_json, rel, sha256, write_json  # noqa: E402

SRC, OUT = HANDOFF / "animator", HANDOFF / "export"


def to_gltf(v):
    """Blender (x, y, z) with Z up to glTF (x, z, -y) with Y up."""
    return [float(v[0]), float(v[2]), float(-v[1])]


def glb_chunks(path):
    data = Path(path).read_bytes()
    magic, ver, total = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF" and ver == 2 and total == len(data)
    n, kind = struct.unpack_from("<I4s", data, 12)
    js = json.loads(data[20:20 + n])
    off = 20 + n
    bn = struct.unpack_from("<I", data, off)[0] if off < len(data) else 0
    return js, data[off + 8:off + 8 + bn]


def pack_glb(path):
    """Smaller vertices: normals as signed bytes (KHR_mesh_quantization) and colors as unsigned bytes (core glTF).

    Positions, UVs, weights and animation stay exactly as exported. Returns bytes before and after.
    """
    js, blob = glb_chunks(path)
    acc, bvs = js["accessors"], js["bufferViews"]
    normals = {p["attributes"]["NORMAL"] for m in js["meshes"] for p in m["primitives"] if "NORMAL" in p["attributes"]}
    colors = {p["attributes"]["COLOR_0"] for m in js["meshes"] for p in m["primitives"] if "COLOR_0" in p["attributes"]}
    new, out = {}, bytearray()
    for i, a in enumerate(acc):
        if i not in normals and i not in colors:
            continue
        start = bvs[a["bufferView"]]["byteOffset"] + a.get("byteOffset", 0)
        n = a["count"]
        if i in normals:
            v = np.frombuffer(blob, "<f4", n * 3, start).reshape(n, 3)
            q = np.zeros((n, 4), np.int8)
            q[:, :3] = np.round(np.clip(v, -1, 1) * 127)
            a.update(componentType=5120, normalized=True)
        else:
            v = np.frombuffer(blob, "<u2", n * 4, start).reshape(n, 4)
            q = np.round(v / 257.0).astype(np.uint8)
            a.update(componentType=5121, normalized=True)
        a.pop("min", None)
        a.pop("max", None)
        new[a["bufferView"]] = (q.tobytes(), 4 if i in normals else None)
    for k, bv in enumerate(bvs):
        data, stride = new.get(k, (blob[bv["byteOffset"]:bv["byteOffset"] + bv["byteLength"]], None))
        while len(out) % 4:
            out += b"\0"
        bv["byteOffset"], bv["byteLength"] = len(out), len(data)
        if stride:
            bv["byteStride"] = stride
        out += data
    while len(out) % 4:
        out += b"\0"
    js["buffers"] = [{"byteLength": len(out)}]
    js["extensionsUsed"] = sorted(set(js.get("extensionsUsed", [])) | {"KHR_mesh_quantization"})
    js["extensionsRequired"] = sorted(set(js.get("extensionsRequired", [])) | {"KHR_mesh_quantization"})
    head = json.dumps(js, separators=(",", ":")).encode()
    head += b" " * (-len(head) % 4)
    before = path.stat().st_size
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(head) + len(out)) + struct.pack("<I4s", len(head), b"JSON") + head
                     + struct.pack("<I4s", len(out), b"BIN\0") + bytes(out))
    return before, path.stat().st_size


def main():
    H, RG = read_json(SRC / "handoff.json"), read_json(HANDOFF / "rigger" / "handoff.json")
    assert sha256(SRC / "anim.blend") == H["blend_sha256"], "anim.blend does not match its handoff"
    bpy.ops.wm.open_mainfile(filepath=str(SRC / "anim.blend"))
    scene = bpy.context.scene
    arm = scene.objects[RG["armature"]]
    for pb in arm.pose.bones:
        for c in list(pb.constraints):
            pb.constraints.remove(c)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for n in RG["control_bones"]:
        arm.data.edit_bones.remove(arm.data.edit_bones[n])
    bpy.ops.object.mode_set(mode="OBJECT")

    # Reference poses: evaluated by Blender, independent of the glTF exporter and of Three.js.
    fps = H["frame_rate"]["num"] / H["frame_rate"]["den"]
    sockets = [o for o in scene.objects if o.type == "EMPTY" and o.get("attachment")]
    boots = [scene.objects[f"boot_{s}"] for s in ("L", "R")]
    ref = {}
    for c, info in H["actions"].items():
        act = bpy.data.actions[c]
        arm.animation_data.action, arm.animation_data.action_slot = act, act.slots[0]
        rows = []
        for f in sorted(set(range(0, info["frames"] + 1, 8)) | {m["frame"] for m in info["markers"]} | {info["frames"]}):
            scene.frame_set(f)
            dg = bpy.context.evaluated_depsgraph_get()
            ev = arm.evaluated_get(dg)
            row = {"frame": f, "time": f / fps, "sockets": {}, "bones": {}, "sole_min_y": {}}
            for o in sockets:
                m = o.evaluated_get(dg).matrix_world
                row["sockets"][o.name] = {"p": r(to_gltf(m.translation)), "thrust": r(to_gltf(-(m.to_3x3().col[2])))}
            for b in RG["export_bones"]:
                row["bones"][b] = r(to_gltf((ev.matrix_world @ ev.pose.bones[b].matrix).translation), 5)
            for b in boots:
                eo = b.evaluated_get(dg)
                co = np.array([v.co for v in b.data.vertices])
                M = np.array(eo.matrix_world)
                w = co @ M[:3, :3].T + M[:3, 3]
                low = w[:, 2].min()
                row["sole_min_y"][b.name] = r(low)
            rows.append(row)
        ref[c] = rows
    arm.animation_data.action = None
    scene.frame_set(0)
    for pb in arm.pose.bones:
        pb.matrix_basis.identity()

    # Delivery optimization: parts that share a bone become one mesh node, so draws follow bones x materials.
    # The four pods keep their one shared mesh. Part names stay in the modeler handoff.
    merged = {}
    for b in RG["export_bones"]:
        obs = [o for o in scene.objects if o.type == "MESH" and o.parent_type == "BONE" and o.parent_bone == b]
        if not obs:
            continue
        merged[b] = sorted(o.name for o in obs)
        if len(obs) > 1:
            with bpy.context.temp_override(active_object=obs[0], selected_objects=obs, selected_editable_objects=obs):
                bpy.ops.object.join()
        obs[0].name = f"body_{b}"  # a mesh node never repeats a bone name

    OUT.mkdir(parents=True, exist_ok=True)
    glb = ROOT / "out" / "skerry.glb"
    glb.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(glb), export_format="GLB", export_yup=True, export_animations=True, export_animation_mode="ACTIONS",
                              export_skins=True, export_def_bones=False, export_force_sampling=False, export_optimize_animation_size=False, export_frame_range=False,
                              export_anim_single_armature=True, export_image_format="JPEG", export_image_quality=90, export_vertex_color="ACTIVE",
                              export_extras=False, export_apply=False, export_tangents=False, export_normals=True, export_texcoords=True, export_materials="EXPORT")
    sizes = pack_glb(glb)
    js, _ = glb_chunks(glb)
    acc, bv = js["accessors"], js["bufferViews"]
    tri = sum(acc[p["indices"]]["count"] // 3 for m in js["meshes"] for p in m["primitives"])
    prim_by_mesh = [len(m["primitives"]) for m in js["meshes"]]
    tri_by_mesh = [sum(acc[p["indices"]]["count"] // 3 for p in m["primitives"]) for m in js["meshes"]]
    inst = [n["mesh"] for n in js["nodes"] if "mesh" in n]
    tex = {im.get("name", str(i)): bv[im["bufferView"]]["byteLength"] for i, im in enumerate(js.get("images", []))}
    write_json(OUT / "reference.json", {"schema_version": "1.0", "space": "glTF (Y up, meters), character at the origin facing +Z", "fps": fps, "glb_sha256": sha256(glb), "actions": ref})
    write_json(OUT / "handoff.json", {
        "schema_version": "1.0", "role": "integrator", "step": "export", "glb": rel(glb), "glb_sha256": sha256(glb), "glb_bytes": glb.stat().st_size, "glb_bytes_before_packing": sizes[0],
        "input": {"animator_blend_sha256": H["blend_sha256"]},
        "sockets": {n["name"]: {"translation_m": r(n.get("translation", [0, 0, 0])), "rotation_xyzw": r(n.get("rotation", [0, 0, 0, 1])), "scale": r(n.get("scale", [1, 1, 1]))} for n in js["nodes"] if n["name"].startswith("socket_")},
        "exporter": js["asset"].get("generator"), "extensions_used": js.get("extensionsUsed", []),
        "merged_parts": merged,
        "census": {"nodes": len(js["nodes"]), "meshes": len(js["meshes"]), "mesh_nodes": len(inst), "primitives_drawn": sum(prim_by_mesh[i] for i in inst),
                   "triangles_stored": tri, "triangles_drawn": sum(tri_by_mesh[i] for i in inst), "materials": len(js["materials"]),
                   "texture_bytes": tex, "texture_bytes_total": sum(tex.values()), "joints": len(js["skins"][0]["joints"]) if js.get("skins") else 0,
                   "animations": {a["name"]: round(max(acc[s["input"]]["max"][0] for s in a["samplers"]), 6) for a in js["animations"]}},
        "budget": bible()["budget"],
    })
    print("EXPORT", glb.stat().st_size, "bytes", tri, "tris", js.get("extensionsUsed"), sum(tex.values()), [a["name"] for a in js["animations"]])


main()

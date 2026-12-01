#!/usr/bin/env python3
"""Test charbudget: hand-packed parser fixtures, closed-form measurements, planted defects, clean variants,
a second reader (trimesh) and Blender as a third. Writes out/result.json."""
import base64
import copy
import io
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
sys.path.insert(0, str(HERE))
import charbudget as cb  # noqa: E402
import gltfio as gl  # noqa: E402
import lamplighter as lamp  # noqa: E402

CHECKS = []
BUDGET = json.loads((HERE / "budget.example.json").read_text(encoding="utf-8"))
NOSRC = json.loads(json.dumps(BUDGET))          # without the source comparison, which needs a second file
del NOSRC["limits"]["source_reduction_min"]
EVENTS = json.loads((HERE / "events.example.json").read_text(encoding="utf-8"))


def ok(name, cond, detail=""):
    CHECKS.append({"name": name, "pass": bool(cond), "detail": str(detail)})
    print(("PASS " if cond else "FAIL ") + name + (f"  {detail}" if detail != "" else ""), flush=True)


def blender_path():
    roots = [Path(p) for p in (os.environ.get("ProgramFiles", ""), "/usr/bin", "/Applications/Blender.app/Contents/MacOS") if p]
    found = sorted((p for r in roots[:1] for p in r.glob("Blender Foundation/Blender */blender.exe")), reverse=True)
    for c in [os.environ.get("BLENDER"), shutil.which("blender"), *found, *(r / "blender" for r in roots[1:]), "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe"]:
        if c and Path(c).is_file():
            return str(c)
    return None


# ------------------------------------------------------------------ parser fixtures, packed by hand with struct

def raw_gltf(buf, views, accessors):
    return {"asset": {"version": "2.0"}, "buffers": [{"byteLength": len(buf), "uri": "data:application/octet-stream;base64," + base64.b64encode(buf).decode()}],
            "bufferViews": views, "accessors": accessors}


def parser_tests(tmp):
    def load(js, name="p.gltf"):
        p = tmp / name
        p.write_text(json.dumps(js), encoding="utf-8")
        return gl.Gltf.load(p)
    # interleaved: float position (12), u8x4 normalized color (4), u16x2 normalized uv (4)
    pos = [(0.5, 1.5, -2.0), (3.25, 4.0, 5.0), (6.0, 7.0, 8.5)]
    col = [(255, 0, 51, 255), (0, 128, 255, 0), (1, 2, 3, 4)]
    uv = [(0, 65535), (32768, 13107), (1, 2)]
    buf = b"\xaa" * 8 + b"".join(struct.pack("<3f4B2H", *p, *c, *u) for p, c, u in zip(pos, col, uv))
    g = load(raw_gltf(buf, [{"buffer": 0, "byteOffset": 8, "byteLength": 60, "byteStride": 20}], [
        {"bufferView": 0, "byteOffset": 0, "componentType": 5126, "type": "VEC3", "count": 3},
        {"bufferView": 0, "byteOffset": 12, "componentType": 5121, "normalized": True, "type": "VEC4", "count": 3},
        {"bufferView": 0, "byteOffset": 16, "componentType": 5123, "normalized": True, "type": "VEC2", "count": 3}]))
    ok("parser_interleaved", np.allclose(g.accessor(0), pos) and np.allclose(g.accessor(1), np.array(col) / 255) and np.allclose(g.accessor(2), np.array(uv) / 65535))
    # signed normalized: -128 clamps to -1
    buf = struct.pack("<4b", -128, -127, 0, 127) + struct.pack("<4h", -32768, -32767, 0, 32767)
    g = load(raw_gltf(buf, [{"buffer": 0, "byteLength": 12}], [
        {"bufferView": 0, "componentType": 5120, "normalized": True, "type": "SCALAR", "count": 4},
        {"bufferView": 0, "byteOffset": 4, "componentType": 5122, "normalized": True, "type": "SCALAR", "count": 4}]))
    ok("parser_signed_normalized", np.allclose(g.accessor(0), [-1, -1, 0, 1]) and np.allclose(g.accessor(1), [-1, -1, 0, 1]))
    # every component type, unnormalized
    buf, accs, want, off = b"", [], [], 0
    for ct, code, vals in ((5120, "b", (-5, 6, 7)), (5121, "B", (250, 6, 7)), (5122, "h", (-500, 6, 7)), (5123, "H", (65000, 6, 7)), (5125, "I", (4000000000, 6, 7)), (5126, "f", (0.25, -6.5, 7.0))):
        while len(buf) % 4:
            buf += b"\0"
        accs.append({"bufferView": 0, "byteOffset": len(buf), "componentType": ct, "type": "SCALAR", "count": 3})
        buf += struct.pack("<3" + code, *vals)
        want.append(vals)
    g = load(raw_gltf(buf, [{"buffer": 0, "byteLength": len(buf)}], accs))
    ok("parser_all_component_types", all(np.allclose(g.accessor(i), w) for i, w in enumerate(want)))
    # MAT2/MAT3 of bytes pad each column to 4 bytes; MAT4 float is column-major
    m2 = struct.pack("<2B2x2B2x", 1, 2, 3, 4) + struct.pack("<2B2x2B2x", 5, 6, 7, 8)
    m3 = struct.pack("<3Bx3Bx3Bx", *range(1, 10))
    m4 = struct.pack("<16f", *range(16))
    buf = m2 + m3 + m4
    g = load(raw_gltf(buf, [{"buffer": 0, "byteLength": len(buf)}], [
        {"bufferView": 0, "componentType": 5121, "type": "MAT2", "count": 2}, {"bufferView": 0, "byteOffset": 16, "componentType": 5121, "type": "MAT3", "count": 1},
        {"bufferView": 0, "byteOffset": 28, "componentType": 5126, "type": "MAT4", "count": 1}]))
    ok("parser_matrix_padding", g.accessor(0).tolist() == [[1, 2, 3, 4], [5, 6, 7, 8]] and g.accessor(1).tolist() == [list(range(1, 10))] and g.matrices(2)[0, 0].tolist() == [0, 4, 8, 12])
    # sparse: over a base view, and over implicit zeros
    base = struct.pack("<6f", 1, 2, 3, 4, 5, 6)
    sidx, sval = struct.pack("<2H", 1, 2), struct.pack("<4f", 10, 20, 30, 40)
    buf = base + sidx + sval
    v = [{"buffer": 0, "byteLength": 24}, {"buffer": 0, "byteOffset": 24, "byteLength": 4}, {"buffer": 0, "byteOffset": 28, "byteLength": 16}]
    sp = {"count": 2, "indices": {"bufferView": 1, "componentType": 5123}, "values": {"bufferView": 2}}
    g = load(raw_gltf(buf, v, [{"bufferView": 0, "componentType": 5126, "type": "VEC2", "count": 3, "sparse": sp}, {"componentType": 5126, "type": "VEC2", "count": 4, "sparse": sp}]))
    ok("parser_sparse", g.accessor(0).tolist() == [[1, 2], [10, 20], [30, 40]] and g.accessor(1).tolist() == [[0, 0], [10, 20], [30, 40], [0, 0]])
    # strips and fans keep the winding
    P = struct.pack("<15f", *range(15))
    ix = struct.pack("<5H", 0, 1, 2, 3, 4)
    js = raw_gltf(P + ix, [{"buffer": 0, "byteLength": 60}, {"buffer": 0, "byteOffset": 60, "byteLength": 10}],
                  [{"bufferView": 0, "componentType": 5126, "type": "VEC3", "count": 5}, {"bufferView": 1, "componentType": 5123, "type": "SCALAR", "count": 5}])
    g = load(js)
    ok("parser_strip_and_fan", g.primitive_indices({"mode": 5, "indices": 1, "attributes": {"POSITION": 0}}).tolist() == [[0, 1, 2], [2, 1, 3], [2, 3, 4]]
       and g.primitive_indices({"mode": 6, "indices": 1, "attributes": {"POSITION": 0}}).tolist() == [[0, 1, 2], [0, 2, 3], [0, 3, 4]]
       and g.primitive_indices({"mode": 1, "attributes": {"POSITION": 0}}) is None)
    # errors
    bad = raw_gltf(b"\0" * 8, [{"buffer": 0, "byteLength": 8}], [{"bufferView": 0, "componentType": 5126, "type": "VEC3", "count": 1}, {"bufferView": 7, "componentType": 5126, "type": "SCALAR", "count": 1}])
    g = load(bad)
    caught = 0
    for i in (0, 1, 9):
        try:
            g.accessor(i)
        except gl.GltfError:
            caught += 1
    ok("parser_rejects_overruns", caught == 3)
    (tmp.parent / "outside.bin").write_bytes(b"\0" * 64)
    g = load({"asset": {"version": "2.0"}, "buffers": [{"byteLength": 4, "uri": "../outside.bin"}, {"byteLength": 4, "uri": "https://example.com/x.bin"}], "bufferViews": [{"buffer": 0, "byteLength": 4}, {"buffer": 1, "byteLength": 4}]})
    (tmp.parent / "outside.bin").unlink()
    n = 0
    for i in (0, 1):
        try:
            g.view_bytes(i)
        except gl.Unreadable:
            n += 1
    ok("parser_refuses_paths_outside_the_folder_and_remote", n == 2)


# ------------------------------------------------------------------ closed-form measurements

def plane(tmp, w=2.0, h=1.0, tex=(256, 256), uvs=None, quads=1, offsets=None):
    """Quads with known UVs, one material, one texture."""
    d = gl.Gltf()
    img = d.add_image(gl.png(np.full((tex[1], tex[0], 3), 128)))
    t = d.push("textures", {"source": img})
    m = d.push("materials", {"name": "m", "pbrMetallicRoughness": {"baseColorTexture": {"index": t}}})
    P, T, F = [], [], []
    for k in range(quads):
        o = len(P)
        P += [(0, 0, k), (w, 0, k), (w, h, k), (0, h, k)]
        T += list(uvs[k] if uvs else [(0, 1), (1, 1), (1, 0), (0, 0)])
        F += [(o, o + 1, o + 2), (o, o + 2, o + 3)]
    mesh = d.push("meshes", {"name": "plane", "primitives": [lamp.add_prim(d, np.array(P, float), np.array(F), np.array(T, float), m)]})
    d.add_node("plane", None, mesh=mesh)
    p = tmp / "plane.glb"
    d.save(p)
    return p


def closed_form_tests(tmp):
    c = cb.census(plane(tmp, 2.0, 1.0, (256, 256)))[2]
    ok("texel_density_closed_form", abs(c["texel_density"]["median"] - 256 / np.sqrt(2)) < 1e-6, f"{c['texel_density']['median']:.4f} vs {256 / np.sqrt(2):.4f} px/m")
    # two unit-height strips overlapping: A covers u 0..0.4, B covers 0.3..0.7 -> overlap 0.1 / union 0.7
    q = lambda a, b: [(a, 1), (b, 1), (b, 0), (a, 0)]
    c = cb.census(plane(tmp, uvs=[q(0, 0.4), q(0.3, 0.7)], quads=2))[2]["uv"]["overlap_by_material"][0]
    ok("uv_overlap_closed_form", abs(c["overlap_fraction"] - 1 / 7) < 0.003 and c["mirrored_overlap_fraction"] == 0, f"{c['overlap_fraction']:.4f} vs {1 / 7:.4f}")
    c = cb.census(plane(tmp, uvs=[q(0, 0.5), q(0.5, 0)], quads=2))[2]["uv"]["overlap_by_material"][0]
    ok("uv_mirrored_overlap", c["overlap_fraction"] > 0.999 and c["mirrored_overlap_fraction"] > 0.999)
    c = cb.census(plane(tmp, uvs=[q(0, 1 / 3), q(1 / 3, 2 / 3)], quads=2))[2]["uv"]["overlap_by_material"][0]
    ok("uv_shared_edge_is_not_overlap", c["overlap_fraction"] == 0)
    # the span counter against the edge-function rasterizer, on a jittered mesh
    from softras import coverage, raster
    rng, n = np.random.default_rng(0), 24
    gx, gy = np.meshgrid(np.linspace(0.1, 0.9, n), np.linspace(0.1, 0.9, n))
    Q = np.stack([gx, gy], -1)
    Q[1:-1, 1:-1] += rng.uniform(-0.012, 0.012, (n - 2, n - 2, 2))
    Q, F = Q.reshape(-1, 2), lamp.grid_faces(n, n)
    a = coverage(Q, F, 512)[0]
    z = sum(np.bincount(p, minlength=512 * 512) for p, *_ in raster(Q * 512, None, F, 512, 512)).reshape(512, 512)
    ok("two_rasterizers_agree", (a == z).all() and a.max() == 1, f"{int(a.sum())} texels covered once, {int((a > 1).sum())} twice")
    # texture memory against independent sums
    ok("mips_rgba8_square", cb.texture_bytes(512, 512, "RGBA8") == 4 * (4**10 - 1) // 3)
    ok("mips_bc1_square", cb.texture_bytes(512, 512, "BC1") == 8 * ((4**8 - 1) // 3 + 2), "128..1 blocks, then 2 and 1 px mips")
    ok("mips_npot", cb.texture_bytes(5, 3, "RGBA8") == 4 * (15 + 2 + 1) and cb.texture_bytes(5, 3, "BC7") == 16 * (2 + 1 + 1) and cb.texture_bytes(12, 12, "ASTC_6x6") == 16 * (4 + 1 + 1 + 1))


# ------------------------------------------------------------------ planted defects on the character

def rewrite(doc, ai, arr, ctype=None, atype=None, normalized=False, target=34962):
    """Replace accessor ai's data in place."""
    a = doc.js["accessors"][ai]
    n = doc.add_accessor(arr, atype or a["type"], ctype or a["componentType"], normalized, target)
    doc.js["accessors"][ai] = doc.js["accessors"].pop(n)


def prim(doc, mesh="cloak", k=0):
    m = next(m for m in doc.js["meshes"] if m["name"] == mesh)
    return m["primitives"][k]


def node(doc, name):
    return next(i for i, n in enumerate(doc.js["nodes"]) if n.get("name") == name)


def clip(doc, name):
    return next(a for a in doc.js["animations"] if a["name"] == name)


def edit_weights(doc, f, mesh="cloak"):
    ai = prim(doc, mesh)["attributes"]["WEIGHTS_0"]
    w = doc.accessor(ai).astype(np.float32)
    f(w)
    rewrite(doc, ai, w)


def edit_joints(doc, f, mesh="cloak"):
    ai = prim(doc, mesh)["attributes"]["JOINTS_0"]
    j = doc.accessor(ai)
    f(j)
    rewrite(doc, ai, j)


def edit_ibm(doc, f):
    sk = doc.js["skins"][0]
    M = doc.matrices(sk["inverseBindMatrices"])
    f(M)
    sk["inverseBindMatrices"] = doc.add_matrices(M)


def channel_values(doc, cname, nname, path, f):
    a = clip(doc, cname)
    for c in a["channels"]:
        if doc.js["nodes"][c["target"]["node"]]["name"] == nname and c["target"]["path"] == path:
            s = a["samplers"][c["sampler"]]
            v = doc.accessor(s["output"])
            t = doc.accessor(s["input"])
            s["output"] = doc.add_accessor(f(v, t), "VEC4" if path == "rotation" else "VEC3")


def defects():
    D = {}

    def d(name, *expect, allow=()):
        def reg(f):
            D[name] = (f, set(expect), set(allow))
            return f
        return reg

    @d("weights_unnormalized", "weight_normalization")
    def _(x, b, e): edit_weights(x, lambda w: w.__setitem__(slice(400, 420), w[400:420] * 0.8))

    @d("vertex_without_weights", "unweighted_vertices")
    def _(x, b, e): edit_weights(x, lambda w: w.__setitem__(700, 0))

    @d("negative_weight", "weights_finite", allow={"weight_normalization"})
    def _(x, b, e): edit_weights(x, lambda w: w.__setitem__((900, 0), -0.25))

    @d("joint_out_of_range", "joint_indices")
    def _(x, b, e): edit_joints(x, lambda j: j.__setitem__((800, 0), 200))

    @d("joint_listed_twice", "duplicate_influences")
    def _(x, b, e):
        def f(j):
            j[800, 1] = j[800, 0]
        edit_joints(x, f)

    @d("inverse_bind_moved_5cm", "inverse_bind_matrices")
    def _(x, b, e): edit_ibm(x, lambda M: M.__setitem__((lamp.JNAME.index("forearm_L"), 0, 3), M[lamp.JNAME.index("forearm_L"), 0, 3] + 0.05))

    @d("inverse_bind_rotated", "inverse_bind_matrices")
    def _(x, b, e):
        def f(M):
            k = lamp.JNAME.index("shin_R")
            M[k, :3, :3] = gl.quat_matrix(gl.axis_quat((1, 0, 0), 12))
            M[k, :3, 3] = -M[k, :3, :3] @ lamp.JPOS["shin_R"]   # keeps the joint head in place, turns everything around it
        edit_ibm(x, f)

    @d("inverse_bind_singular", "inverse_bind_matrices", allow={"texel_density_spread", "dimensions"})
    def _(x, b, e): edit_ibm(x, lambda M: M[3, :3, :3].__imul__(0))

    @d("six_influences", "influences_per_vertex")
    def _(x, b, e):
        p = prim(x)
        w = x.accessor(p["attributes"]["WEIGHTS_0"]) * 0.8
        j = x.accessor(p["attributes"]["JOINTS_0"])
        w1, j1 = np.zeros_like(w), np.zeros_like(j)
        w1[:, :2], j1[:, 0], j1[:, 1] = 0.1, lamp.JNAME.index("hips"), lamp.JNAME.index("spine")
        rewrite(x, p["attributes"]["WEIGHTS_0"], w)
        p["attributes"]["JOINTS_1"] = x.add_accessor(j1, "VEC4", 5121, target=34962)
        p["attributes"]["WEIGHTS_1"] = x.add_accessor(w1, "VEC4", target=34962)

    @d("too_many_joints_per_primitive", "joints_per_primitive")
    def _(x, b, e): b["limits"]["joints_per_primitive"] = 24

    @d("duplicate_joint_name", "skeleton_tree")
    def _(x, b, e): x.js["nodes"][node(x, "cloak_2_3")]["name"] = "cloak_1_3"

    @d("nan_position", "geometry_numeric", allow={"dimensions"})
    def _(x, b, e):
        ai = prim(x)["attributes"]["POSITION"]
        P = x.accessor(ai)
        P[5] = np.nan
        rewrite(x, ai, P)

    @d("index_out_of_range", "geometry_numeric")
    def _(x, b, e):
        ai = prim(x)["indices"]
        I = x.accessor(ai)
        I[10] = 60000
        rewrite(x, ai, I, target=34963)

    @d("degenerate_triangles", "degenerate_triangles", allow={"unreferenced_vertices"})
    def _(x, b, e):
        ai = prim(x)["indices"]
        I = x.accessor(ai)
        I[0:3] = I[0]
        rewrite(x, ai, I, target=34963)

    @d("wrong_scale", "dimensions", allow={"texel_density", "texel_density_spread"})
    def _(x, b, e):
        x.js["nodes"][node(x, "root")]["scale"] = [1.1, 1.1, 1.1]
        b["ibm"] = {"allow_rest_pose_differs": True}

    @d("extra_material_slot", "material_slots", "primitives", "draw_calls_main_estimate")
    def _(x, b, e):
        x.js["materials"].append({"name": "stray"})
        p = copy.deepcopy(prim(x))
        p["material"] = len(x.js["materials"]) - 1
        I = x.accessor(p["indices"])[:30]
        p["indices"] = x.add_accessor(I, "SCALAR", 5123, target=34963)
        next(m for m in x.js["meshes"] if m["name"] == "cloak")["primitives"].append(p)

    @d("huge_texture", "texture_dimension", "texture_memory", allow={"texel_density_spread"})
    def _(x, b, e): x.js["images"][0] = x.js["images"][x.add_image(gl.png(np.full((2048, 2048, 3), 90)))]

    @d("normal_shares_color_image", "texture_color_space")
    def _(x, b, e): x.js["materials"][0]["normalTexture"]["index"] = x.js["materials"][0]["pbrMetallicRoughness"]["baseColorTexture"]["index"]

    @d("corrupt_image", "textures_decode", allow={"uv_range"})
    def _(x, b, e): x.js["images"][1] = x.js["images"][x.add_image(b"\x89PNG but not really")]

    @d("alpha_mode_not_allowed", "alpha_modes")
    def _(x, b, e): b["alpha_modes_allowed"] = ["OPAQUE", "MASK"]

    @d("uv_islands_overlap", "uv_overlap")
    def _(x, b, e):
        p = prim(x, "body", 1)   # leather
        T = x.accessor(p["attributes"]["TEXCOORD_0"])
        T[T[:, 0] > 0.505, 0] -= 0.25
        rewrite(x, p["attributes"]["TEXCOORD_0"], T)

    @d("uv_out_of_range", "uv_range", allow={"uv_overlap"})
    def _(x, b, e):
        p = prim(x, "body", 1)
        T = x.accessor(p["attributes"]["TEXCOORD_0"])
        rewrite(x, p["attributes"]["TEXCOORD_0"], T + [0.3, 0])

    @d("uv_set_missing", "uv_sets")
    def _(x, b, e): x.js["materials"][2]["normalTexture"]["texCoord"] = 1

    @d("texel_density_stretched", "texel_density_spread", allow={"uv_overlap"})
    def _(x, b, e):
        p = prim(x, "body", 1)
        T = x.accessor(p["attributes"]["TEXCOORD_0"])
        rewrite(x, p["attributes"]["TEXCOORD_0"], T * [1, 0.05])

    @d("clip_missing", "clips_required", allow={"event_markers"})
    def _(x, b, e): x.js["animations"] = [a for a in x.js["animations"] if a["name"] != "turn"]

    @d("clip_too_short", "clip_durations")
    def _(x, b, e): b["clips"]["required"][0]["min_s"] = 2.5

    @d("clip_static", "clips_animate", allow={"root_motion"})
    def _(x, b, e):
        for n, p in (("root", "rotation"), ("head", "rotation"), ("spine", "rotation")):
            channel_values(x, "turn", n, p, lambda v, t: np.tile(v[:1], (len(v), 1)))

    @d("clip_moves_only_a_control", "clips_animate", allow={"root_motion"})
    def _(x, b, e):
        a = clip(x, "idle")
        for c in a["channels"]:
            c["target"]["node"] = node(x, "ik_hand_L")
        a["channels"] = a["channels"][:1]

    @d("clip_quaternions_not_unit", "clip_integrity")
    def _(x, b, e): channel_values(x, "idle", "head", "rotation", lambda v, t: v * 1.5)

    @d("clip_times_go_back", "clip_integrity", allow={"clip_sampling"})
    def _(x, b, e):
        a = clip(x, "walk")
        t = x.accessor(a["samplers"][0]["input"])
        t[[4, 5]] = t[[5, 4]]
        a["samplers"][0]["input"] = x.add_accessor(t, "SCALAR")

    @d("channel_driven_twice", "clip_integrity")
    def _(x, b, e):
        a = clip(x, "walk")
        a["channels"].append(copy.deepcopy(a["channels"][0]))

    @d("key_count_mismatch", "clip_integrity")
    def _(x, b, e):
        a = clip(x, "walk")
        a["samplers"][0]["output"] = x.add_accessor(x.accessor(a["samplers"][0]["output"])[:-2], "VEC4")

    @d("wrong_frame_rate", "clip_sampling")
    def _(x, b, e):
        a = clip(x, "idle")
        ti = x.add_accessor(np.arange(61) / 60 * 2.0 * 0.97, "SCALAR", minmax=True)
        for s in a["samplers"]:
            s["input"] = ti

    @d("loop_does_not_close", "clip_loops")
    def _(x, b, e): channel_values(x, "idle", "spine", "rotation", lambda v, t: gl.quat_mul(v, gl.axis_quat((0, 0, 1), 6 * t / t[-1])))

    @d("drift_in_an_in_place_clip", "root_motion", allow={"clip_loops"})
    def _(x, b, e): channel_values(x, "walk", "hips", "translation", lambda v, t: v + np.stack([0 * t, 0 * t, 0.3 * t], 1))

    @d("root_motion_on_the_hips", "root_motion", allow={"clip_loops"})
    def _(x, b, e):
        channel_values(x, "walk_rm", "root", "translation", lambda v, t: v * 0)
        channel_values(x, "walk_rm", "hips", "translation", lambda v, t: v + np.stack([0 * t, 0 * t, 1.25 * t], 1))

    @d("socket_missing", "sockets", allow={"event_markers"})
    def _(x, b, e): x.js["nodes"][node(x, "socket_lantern")]["name"] = "socket_lanturn"

    @d("socket_wrong_parent", "sockets", allow={"dimensions"})
    def _(x, b, e):
        s = node(x, "socket_back")
        x.js["nodes"][node(x, "chest")]["children"].remove(s)
        x.js["nodes"][node(x, "spine")]["children"].append(s)

    @d("socket_moved_2cm", "sockets", allow={"dimensions"})
    def _(x, b, e): x.js["nodes"][node(x, "socket_thruster_L")]["translation"][1] += 0.02

    @d("socket_scaled", "sockets")
    def _(x, b, e): x.js["nodes"][node(x, "socket_back")]["scale"] = [2, 2, 2]

    @d("socket_duplicated", "sockets")
    def _(x, b, e): x.js["nodes"][node(x, "pole_elbow_L")]["name"] = "socket_back"

    @d("event_after_the_clip", "event_markers")
    def _(x, b, e): e["events"][2]["time"] = 9.0

    @d("event_unknown_socket", "event_markers")
    def _(x, b, e): e["events"][2]["socket"] = "socket_nowhere"

    @d("event_unknown_clip", "event_markers")
    def _(x, b, e): e["events"][2]["action"] = "backflip"

    @d("event_never_stopped", "event_markers")
    def _(x, b, e): e["events"].pop(1)

    @d("event_required_missing", "event_markers")
    def _(x, b, e): e["events"].pop(3)

    @d("event_id_repeated", "event_markers")
    def _(x, b, e): e["events"][3]["id"] = "lantern_flare"
    return D


def clean_variants():
    """Equivalent rewrites of the clean character. None may be flagged."""
    V = {}

    def v(f):
        V[f.__name__] = f
        return f

    @v
    def weights_u8_normalized(x):
        for m in ("body", "cloak"):
            for p in next(q for q in x.js["meshes"] if q["name"] == m)["primitives"]:
                w = x.accessor(p["attributes"]["WEIGHTS_0"])
                q = np.floor(w * 255 + 0.5)
                q[np.arange(len(q)), q.argmax(1)] += 255 - q.sum(1)
                p["attributes"]["WEIGHTS_0"] = x.add_accessor(q, "VEC4", 5121, True, 34962)

    @v
    def interleaved_vertices(x):
        for m in x.js["meshes"]:
            for p in m["primitives"]:
                P, N, T = (x.accessor(p["attributes"][k]) for k in ("POSITION", "NORMAL", "TEXCOORD_0"))
                data = np.concatenate([P, N, T], 1).astype("<f4").tobytes()
                vi = x.add_view(data, 34962)
                x.js["bufferViews"][vi]["byteStride"] = 32
                for k, (o, ty) in {"POSITION": (0, "VEC3"), "NORMAL": (12, "VEC3"), "TEXCOORD_0": (24, "VEC2")}.items():
                    p["attributes"][k] = x.push("accessors", {"bufferView": vi, "byteOffset": o, "componentType": 5126, "count": len(P), "type": ty,
                                                              **({"min": P.min(0).tolist(), "max": P.max(0).tolist()} if k == "POSITION" else {})})

    @v
    def sparse_positions(x):
        p = prim(x)
        P = x.accessor(p["attributes"]["POSITION"]).astype("<f4")
        B = P.copy()
        idx = np.arange(0, len(P), 37)
        B[idx] = 99
        base = x.add_view(B.tobytes(), 34962)
        iv, vv = x.add_view(idx.astype("<u2").tobytes()), x.add_view(P[idx].tobytes())
        p["attributes"]["POSITION"] = x.push("accessors", {"bufferView": base, "componentType": 5126, "count": len(P), "type": "VEC3", "min": P.min(0).tolist(), "max": P.max(0).tolist(),
                                                           "sparse": {"count": len(idx), "indices": {"bufferView": iv, "componentType": 5123}, "values": {"bufferView": vv}}})

    @v
    def cubic_spline_clip(x):
        a = clip(x, "idle")
        for c in a["channels"]:
            s = a["samplers"][c["sampler"]]
            val = x.accessor(s["output"])
            s["output"] = x.add_accessor(np.stack([np.zeros_like(val), val, np.zeros_like(val)], 1).reshape(-1, 4), "VEC4")
            s["interpolation"] = "CUBICSPLINE"
    return V


def run(x, b, e, tmp, name="case"):
    p = tmp / f"{name}.glb"
    x.save(p)
    rep, _ = cb.check(p, b, e)
    return rep


def main():
    OUT.mkdir(exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="charbudget_"))
    sub = tmp / "parser"
    sub.mkdir()
    parser_tests(sub)
    closed_form_tests(tmp)

    doc, exp = lamp.build(1)
    clean = tmp / "lamplighter.glb"
    doc.save(clean)
    hi = tmp / "lamplighter_high.glb"
    lamp.build(3, with_clips=False)[0].save(hi)
    rep, art = cb.check(clean, BUDGET, EVENTS, hi)
    ok("clean_character_passes_every_check", rep["verdict"] == "PASS" and rep["counts"]["FAIL"] == 0 and rep["counts"]["UNKNOWN"] == 0, rep["counts"])
    ok("planted_defects_start_from_a_clean_sheet", all(r["verdict"] in ("PASS", "N/A") for r in rep["checks"]))

    # counts against the generator's closed forms and a second reader
    g = rep["geometry"]
    parts = lamp.build_parts(1)
    cloak = next(p for p in parts if p[0] == "cloak")
    by_formula = 2 * 48 * 25
    ok("cloak_grid_formula", len(cloak[3]) == by_formula == 2400 and len(cloak[2]) == 26 * 49)
    ok("counts_match_the_generator", g["triangles_rendered"] == exp["triangles"] and g["vertices_rendered"] == exp["vertices"] and g["primitives_rendered"] == exp["primitives"], exp)
    sc = trimesh.load(clean, process=False)
    tt = sum(len(m.faces) for m in sc.geometry.values())
    tv = sum(len(m.vertices) for m in sc.geometry.values())
    ok("counts_match_trimesh", (tt, tv) == (g["triangles_rendered"], g["vertices_rendered"]), f"{tt} triangles, {tv} vertices")
    ok("bounds_match_trimesh", np.abs(sc.bounds - np.array([rep["dimensions_m"]["min"], rep["dimensions_m"]["max"]])).max() < 1e-5)
    src = next(r for r in rep["checks"] if r["check"] == "source_vs_delivered")["detail"]
    ok("source_reduction", abs(src["reduction"] - (1 - 7588 / 72180)) < 1e-4, f"{src['source_triangles']:,} to {src['delivered_triangles']:,}, {src['ratio']:.2f}x")
    s = rep["skinning"]["skins"][0]
    ok("joint_census", s["joints_total"] == len(lamp.JOINTS) == 63 and s["joints_deform"] == sum(j[3] for j in lamp.JOINTS) == 58
       and set(s["joints_not_deforming"]) == {j[0] for j in lamp.JOINTS if not j[3]}, f"63 total, 58 deform, not deforming {s['joints_not_deforming']}")
    ok("cloak_share_of_bones", sum(n.startswith("cloak") for n in lamp.JNAME) == 35, "35 of 58 deforming joints serve the cloak")
    sizes = [im.size for im in (Image.open(io.BytesIO(doc.image_bytes(i)[0])) for i in range(len(doc.js["images"])))]
    want = sum(4 * sum((max(w >> k, 1)) * (max(h >> k, 1)) for k in range(max(w, h).bit_length())) for w, h in sizes)
    ok("texture_memory_independent_sum", rep["textures"]["gpu_bytes_with_mips"]["RGBA8"] == want, f"{want / 2**20:.3f} MiB")
    rm = rep["root_motion"]["clips"]
    ok("root_motion_closed_form", abs(rm["walk_rm"]["root"]["net_horizontal_m"] - 1.25) < 1e-4 and rm["walk"]["root"]["net_horizontal_m"] == 0 and abs(abs(rm["turn"]["root"]["net_yaw_deg"]) - 140) < 1e-3 and abs(rm["lift_off"]["root"]["net_vertical_m"] - 0.9) < 1e-4)
    d = rep["draw_estimate"]
    ok("draws_are_an_estimate", d["kind"] == "estimate" and d["measured_draw_calls"] is None and (d["main_opaque"], d["main_mask"], d["main_transparent"], d["shadow_per_light_or_cascade"]) == (6, 1, 1, 7), d["main_total"])
    ok("unmeasured_is_null", all(v is None for k, v in rep["unmeasured"].items() if k != "note"))
    ibm = {c["name"]: c for c in rep["clips"]}
    ok("clip_table", ibm["run_stop"]["duration_s"] == 3.6 and ibm["run_stop"]["fps_estimate"] == 30 and ibm["idle"]["keyframes"] == 61 * 5)

    # planted defects
    table, D = {}, defects()
    for name, (f, expect, allow) in D.items():
        x, b, e = copy.deepcopy(doc), copy.deepcopy(NOSRC), copy.deepcopy(EVENTS)
        f(x, b, e)
        r = run(x, b, e, tmp)
        fails = {c["check"] for c in r["checks"] if c["verdict"] == "FAIL"}
        unk = {c["check"] for c in r["checks"] if c["verdict"] == "UNKNOWN"}
        extra = fails - expect - allow - {"file_readable"}
        # nothing outside the expected and allowed checks may fail
        table[name] = {"caught": sorted(expect & fails), "also": sorted(extra), "unknown": sorted(unk), "verdict": r["verdict"]}
        ok(f"defect_{name}", expect <= fails and not extra and r["verdict"] == "FAIL", f"FAIL on {sorted(fails)}")
    x, b, e = copy.deepcopy(doc), copy.deepcopy(NOSRC), copy.deepcopy(EVENTS)
    D["inverse_bind_moved_5cm"][0](x, b, e)
    r = run(x, b, e, tmp)
    w = r["skinning"]["skins"][0]["ibm"]
    ok("inverse_bind_residual_size", abs(w["rest_vs_bind_max_residual_m"] - 0.05) < 1e-4 and w["worst_joints"][0][0] == "forearm_L", w["worst_joints"])

    # clean rewrites
    ref = {k: rep[k] for k in ("geometry",)}
    for name, f in clean_variants().items():
        x = copy.deepcopy(doc)
        f(x)
        x.compact()
        r = run(x, NOSRC, EVENTS, tmp)
        same = all(r["geometry"][k] == ref["geometry"][k] for k in ("triangles_rendered", "vertices_rendered", "unique_positions"))
        ok(f"clean_{name}", r["verdict"] == "PASS" and same, [c["check"] for c in r["checks"] if c["verdict"] in ("FAIL", "UNKNOWN")])
    # .gltf with external buffer and images
    ext = tmp / "external"
    ext.mkdir()
    x = copy.deepcopy(doc).single_buffer()
    js = copy.deepcopy(x.js)
    for i in range(len(js["images"])):
        (ext / f"img {i}.png").write_bytes(x.image_bytes(i)[0])
        js["images"][i] = {"uri": f"img%20{i}.png", "name": js["images"][i]["name"]}
    (ext / "data.bin").write_bytes(bytes(x.buffers[0]))
    js["buffers"] = [{"byteLength": len(x.buffers[0]), "uri": "data.bin"}]
    (ext / "a.gltf").write_text(json.dumps(js), encoding="utf-8")
    r, _ = cb.check(ext / "a.gltf", NOSRC, EVENTS)
    ok("clean_external_gltf", r["verdict"] == "PASS" and r["textures"]["images"][0]["storage"] == "external", [c["check"] for c in r["checks"] if c["verdict"] in ("FAIL", "UNKNOWN")])
    (ext / "img 3.png").unlink()
    r, _ = cb.check(ext / "a.gltf", NOSRC, EVENTS)
    ok("defect_external_image_missing", next(c for c in r["checks"] if c["check"] == "textures_decode")["verdict"] == "FAIL")

    # UNKNOWN never passes
    x = copy.deepcopy(doc)
    p = prim(x)
    p["extensions"] = {"KHR_draco_mesh_compression": {"bufferView": 0, "attributes": {"POSITION": 0}}}
    x.js["extensionsUsed"] = ["KHR_draco_mesh_compression"]
    r = run(x, NOSRC, EVENTS, tmp)
    v = {c["check"]: c["verdict"] for c in r["checks"]}
    ok("draco_is_unknown_not_pass", v["file_readable"] == "UNKNOWN" and v["weight_normalization"] == "UNKNOWN" and v["joints_deform"] == "UNKNOWN" and v["dimensions"] == "UNKNOWN" and v["uv_overlap"] == "UNKNOWN" and r["verdict"] == "NEEDS_REVIEW" and r["geometry"]["triangles_rendered"] == 7588, r["verdict"])
    e = copy.deepcopy(EVENTS)
    del e["time_units"]
    r = run(copy.deepcopy(doc), NOSRC, e, tmp)
    ok("event_units_missing_is_unknown", r["verdict"] == "NEEDS_REVIEW")
    b = copy.deepcopy(NOSRC)
    b["runtime"] = {"frame_time_ms": 16.6, "draw_calls": 12}
    r = run(copy.deepcopy(doc), b, EVENTS, tmp)
    rt = {c["check"]: c for c in r["checks"] if c["check"].startswith("runtime_")}
    ok("frame_time_is_null_and_unknown", r["verdict"] == "NEEDS_REVIEW" and all(c["measured"] is None and c["verdict"] == "UNKNOWN" for c in rt.values()) and len(rt) == 2)
    m = {"device": "test device", "tool": "test profiler", "metrics": {"frame_time_ms": 9.1, "draw_calls": 14}}
    r, _ = cb.check(clean, b, EVENTS, None, m)
    rt = {c["check"]: c for c in r["checks"] if c["check"].startswith("runtime_")}
    ok("supplied_measurements_are_labeled", rt["runtime_frame_time_ms"]["verdict"] == "PASS" and rt["runtime_draw_calls"]["verdict"] == "FAIL" and "not measured here" in rt["runtime_draw_calls"]["note"])
    r, _ = cb.check(clean, b, EVENTS, None, {"metrics": m["metrics"]})
    ok("anonymous_measurements_are_unknown", all(c["verdict"] == "UNKNOWN" and c["measured"] is None for c in r["checks"] if c["check"].startswith("runtime_")))

    # malformed files: random damage to the JSON must end in a verdict or exit 3, never in a traceback
    rng, codes = np.random.default_rng(20261130), {}
    base = copy.deepcopy(doc).single_buffer()
    blob = bytes(base.buffers[0]) + b"\0" * (-len(base.buffers[0]) % 4)
    base.js["buffers"] = [{"byteLength": len(blob)}]

    def leaves(o, path=()):
        if isinstance(o, dict):
            for k, v in o.items():
                yield from leaves(v, path + (k,))
        elif isinstance(o, list):
            for k, v in enumerate(o):
                yield from leaves(v, path + (k,))
        else:
            yield path
    where = [p for p in leaves(base.js) if p[0] not in ("asset",)]
    crashed = []
    for n in range(40):
        js = json.loads(json.dumps(base.js))
        p = where[rng.integers(len(where))]
        o = js
        for k in p[:-1]:
            o = o[k]
        act = rng.integers(4)
        if act == 0 and isinstance(o, dict):
            del o[p[-1]]
        else:
            o[p[-1]] = [-1, 10**6, "x", None][rng.integers(4)]
        text = json.dumps(js).encode()
        text += b" " * (-len(text) % 4)
        body = struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(blob), 0x004E4942) + blob
        (tmp / "fuzz.glb").write_bytes(struct.pack("<III", 0x46546C67, 2, 12 + len(body)) + body)
        try:
            sys.stdout, keep, sys.stderr, keep2 = io.StringIO(), sys.stdout, io.StringIO(), sys.stderr
            code = cb.main(["check", str(tmp / "fuzz.glb"), "--budget", str(HERE / "budget.example.json"), "--events", str(HERE / "events.example.json")])
        except Exception as e:  # the point of the test
            code = f"{type(e).__name__} at {'.'.join(map(str, p))}"
            crashed.append(code)
        finally:
            sys.stdout, sys.stderr = keep, keep2
        codes[str(code)] = codes.get(str(code), 0) + 1
    ok("damaged_files_never_crash_the_gate", not crashed and set(codes) <= {"0", "1", "2", "3"}, codes if not crashed else crashed[:4])

    # compare mode
    lo = tmp / "lod.glb"
    x = lamp.build(0.6, 0.5)[0]
    x.save(lo)
    c = cb.compare(clean, lo, NOSRC, EVENTS)
    tr = next(m for m in c["metrics"] if m["metric"] == "triangles")
    ok("compare_lod", tr["after"] < tr["before"] and next(m for m in c["metrics"] if m["metric"] == "frame_time_ms")["after"] is None
       and next(k for k in c["checks"] if k["check"] == "kept_joints")["verdict"] == "PASS", f"{tr['before']} to {tr['after']} triangles, verdict {c['verdict']}")
    x = copy.deepcopy(doc)
    x.js["animations"] = [a for a in x.js["animations"] if a["name"] != "lift_off"]
    x.js["nodes"][node(x, "socket_back")]["name"] = "renamed"
    x.save(tmp / "lost.glb")
    c = cb.compare(clean, tmp / "lost.glb", NOSRC, EVENTS)
    v = {k["check"]: k for k in c["checks"]}
    ok("compare_reports_losses", v["kept_clips"]["lost"] == ["lift_off"] and "socket_back" in v["kept_named_nodes"]["lost"] and c["verdict"] == "FAIL" and v["no_regressions"]["verdict"] == "FAIL")
    c = cb.compare(clean, clean, NOSRC, EVENTS)
    ok("compare_identical_passes", c["verdict"] == "PASS" and all(m["delta"] in (0, None) for m in c["metrics"]))

    # exit codes through the command line
    def cli(*a):
        return subprocess.run([sys.executable, str(HERE / "charbudget.py"), *map(str, a)], capture_output=True, text=True).returncode
    (tmp / "b.json").write_text(json.dumps(BUDGET), encoding="utf-8")
    (tmp / "e.json").write_text(json.dumps(EVENTS), encoding="utf-8")
    (tmp / "b2.json").write_text(json.dumps(b), encoding="utf-8")
    (tmp / "bad.json").write_text("{not json", encoding="utf-8")
    (tmp / "trunc.glb").write_bytes(clean.read_bytes()[:5000])
    codes = [cli("check", clean, "--budget", tmp / "b.json", "--events", tmp / "e.json", "--source", hi, "--out", OUT / "report.json", "--sheet", OUT / "sheet.png"),
             cli("check", tmp / "lost.glb", "--budget", tmp / "b.json", "--events", tmp / "e.json"), cli("check", clean, "--budget", tmp / "b2.json", "--events", tmp / "e.json", "--source", hi),
             cli("check", clean, "--budget", tmp / "bad.json"), cli("check", tmp / "trunc.glb", "--budget", tmp / "b.json"), cli("check", tmp / "nothing.glb", "--budget", tmp / "b.json")]
    ok("exit_codes", codes == [0, 1, 2, 3, 3, 3], codes)
    json.loads((OUT / "report.json").read_text(encoding="utf-8"), parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)))
    ok("sheet_written", Image.open(OUT / "sheet.png").size == (1680, 1080))

    # Blender as a third reader
    exe = blender_path()
    if exe:
        script = tmp / "probe.py"
        script.write_text("""
import bpy, json, sys
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=sys.argv[-1])
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE']
tris = 0
for o in bpy.data.objects:
    if o.type == 'MESH' and o.data.materials:
        o.data.calc_loop_triangles(); tris += len(o.data.loop_triangles)
fps = bpy.context.scene.render.fps / bpy.context.scene.render.fps_base
print('PROBE ' + json.dumps({'bones': len(arm[0].data.bones), 'actions': {a.name: [a.frame_range[0] / fps, a.frame_range[1] / fps] for a in bpy.data.actions}, 'triangles': tris,
  'materials': len([m for m in bpy.data.materials if m.users]), 'lantern_parent': bpy.data.objects['lantern'].parent.name}))
""", encoding="utf-8")
        r = subprocess.run([exe, "--background", "--factory-startup", "--disable-autoexec", "--python-exit-code", "1", "--python", str(script), "--", str(clean)], capture_output=True, text=True)
        line = next((ln for ln in r.stdout.splitlines() if ln.startswith("PROBE ")), None)
        if line:
            bl = json.loads(line[6:])
            durs = {c["name"]: c["duration_s"] for c in rep["clips"]}
            ok("blender_agrees", (bl["bones"], bl["triangles"], bl["materials"]) == (63, 7588, 7), {k: bl[k] for k in ("bones", "triangles", "materials")})
            ok("blender_clip_lengths", all(any(abs(v[1] - v[0] - t) < 0.02 for k, v in bl["actions"].items() if k.startswith(n)) for n, t in durs.items()), {k: round(v[1] - v[0], 3) for k, v in list(bl["actions"].items())[:8]})
        else:
            ok("blender_agrees", False, (r.stdout + r.stderr)[-300:])
    else:
        print("SKIP Blender not found (not counted as a pass)")
    res = {"tool": "charbudget", "pass": all(c["pass"] for c in CHECKS), "checks": CHECKS, "defects": table,
           "character": {"triangles": g["triangles_rendered"], "vertices": g["vertices_rendered"], "source_triangles": src["source_triangles"], "joints": 63, "joints_deform": 58,
                         "texture_mib": {k: round(rep["textures"]["gpu_bytes_with_mips"][k] / 2**20, 3) for k in ("RGBA8", "BC7", "ASTC_6x6")}, "frame_time_ms": None, "measured_draw_calls": None}}
    (OUT / "result.json").write_text(json.dumps(res, indent=1, allow_nan=False) + "\n", encoding="utf-8")
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"{sum(c['pass'] for c in CHECKS)}/{len(CHECKS)}")
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())

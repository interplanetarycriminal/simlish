"""Fixture meshes and specs for meshgate's test and crosscheck. Each fixture is built from scratch with trimesh.

build_python_fixtures(folder) writes the meshes and their specs and returns a list of fixture records:
  name, file, spec (path), expect (gate -> status, plus "overall"), defect (what a gate should catch, or None).
The skinned GLBs are made in Blender by fixtures_blender.py; see build_skinned().
"""
import json
import struct
from pathlib import Path

import numpy as np
import trimesh

MM = 0.001


def box(size, centre=(0, 0, 0)):
    m = trimesh.creation.box(extents=np.broadcast_to(np.asarray(size, float), (3,)))
    return trimesh.Trimesh(m.vertices + np.asarray(centre, float), m.faces, process=False)


def merge(*meshes, invert=()):
    V, F, off = [], [], 0
    for i, m in enumerate(meshes):
        f = np.asarray(m.faces)
        if i in invert:
            f = f[:, ::-1]
        V.append(np.asarray(m.vertices))
        F.append(f + off)
        off += len(m.vertices)
    return trimesh.Trimesh(np.concatenate(V), np.concatenate(F), process=False)


def save_scene(path, parts):
    """parts: list of (name, mesh, 4x4 transform)."""
    s = trimesh.Scene()
    for name, m, T in parts:
        s.add_geometry(m, node_name=name, geom_name=name + "_mesh", transform=T)
    Path(path).write_bytes(s.export(file_type="glb"))


def subdivided_box(size, times=2):
    m = trimesh.creation.box(extents=[size] * 3)
    for _ in range(times):
        m = m.subdivide()
    return trimesh.Trimesh(m.vertices, m.faces, process=False)


def build_python_fixtures(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    fx = []

    def add(name, file, spec, expect, defect=None, starter=None):
        sp = folder / f"{name}.spec.json"
        sp.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
        fx.append({"name": name, "file": str(folder / file), "spec": str(sp), "expect": expect, "defect": defect,
                   "starter": starter or {"expected_m": [0.02] * 3, "metres_per_unit": spec.get("metres_per_unit", 1.0),
                                          "profile": "open" if spec.get("profile") == "open" else "closed"}})

    cube = box(20 * MM)
    base = {"asset_id": None, "profile": "closed", "bounds_m": [0.02, 0.02, 0.02], "tolerance_abs_m": 1e-6,
            "expected_components": 1, "min_wall_m": 0.001}

    save_scene(folder / "cube20.glb", [("cube", cube, np.eye(4))])
    add("cube20", "cube20.glb", dict(base, asset_id="cube20", parts={"cube": {"profile": "closed"}}),
        {g: "PASS" for g in ("numeric_hygiene", "dimensions", "edge_incidence", "winding", "degeneracy", "connectivity",
                             "self_intersection", "thickness_clearance", "solid", "delivery")} | {"overall": "PASS"})

    mm_cube = box(20.0)
    mm_cube.export(folder / "cube20_mm_split.stl")  # STL stores three vertices per face: split vertices
    add("cube20_split_stl", "cube20_mm_split.stl", dict(base, asset_id="cube20-stl-mm", metres_per_unit=0.001, up_axis="+Z"),
        {"edge_incidence": "PASS", "winding": "PASS", "solid": "PASS", "dimensions": "PASS", "delivery": "PASS", "overall": "PASS"},
        defect=None, starter={"expected_m": [0.02] * 3, "metres_per_unit": 0.001, "profile": "closed"})

    keep = ~np.all(np.isclose(cube.vertices[cube.faces][:, :, 2], 0.01), axis=1)
    open_box = trimesh.Trimesh(cube.vertices, cube.faces[keep], process=False)
    open_box.export(folder / "open_box.ply")
    add("open_box", "open_box.ply", dict(base, asset_id="open-box", profile="open", metres_per_unit=1.0, min_wall_m=None),
        {"edge_incidence": "PASS", "winding": "PASS", "solid": "N/A", "thickness_clearance": "N/A", "overall": "PASS"})
    add("open_box_as_closed", "open_box.ply", dict(base, asset_id="open-box-closed", metres_per_unit=1.0),
        {"edge_incidence": "FAIL", "solid": "FAIL", "overall": "FAIL"}, defect="edge_incidence")

    rev = cube.faces.copy()
    rev[0] = rev[0][::-1]
    trimesh.Trimesh(cube.vertices, rev, process=False).export(folder / "cube_reversed.ply")
    add("cube_reversed_face", "cube_reversed.ply", dict(base, asset_id="cube-reversed", metres_per_unit=1.0),
        {"winding": "FAIL", "solid": "FAIL", "overall": "FAIL"}, defect="winding")

    overlap = merge(cube, box(20 * MM, (10 * MM, 5 * MM, 5 * MM)))
    overlap.export(folder / "overlap_boxes.ply")
    add("overlap_boxes", "overlap_boxes.ply", dict(base, asset_id="overlap", metres_per_unit=1.0, bounds_m=[0.03, 0.025, 0.025],
                                                    expected_components=2, min_wall_m=None),
        {"edge_incidence": "PASS", "solid": "PASS", "self_intersection": "FAIL", "overall": "FAIL"}, defect="self_intersection",
        starter={"expected_m": [0.03, 0.025, 0.025], "metres_per_unit": 1.0, "profile": "closed"})

    sb = subdivided_box(20 * MM, 2)
    V = sb.vertices.copy()
    top = np.isclose(V[:, 2], 0.01) & (np.abs(V[:, 0]) < 0.006) & (np.abs(V[:, 1]) < 0.006)
    V[top, 2] = -0.015
    trimesh.Trimesh(V, sb.faces, process=False).export(folder / "pushed_through.ply")
    add("pushed_through", "pushed_through.ply", dict(base, asset_id="pushed", metres_per_unit=1.0, bounds_m=[0.02, 0.02, 0.025],
                                                      min_wall_m=None),
        {"edge_incidence": "PASS", "winding": "PASS", "self_intersection": "FAIL", "overall": "FAIL"}, defect="self_intersection",
        starter={"expected_m": [0.02, 0.02, 0.025], "metres_per_unit": 1.0, "profile": "closed"})

    touch = merge(cube, box(10 * MM, (15 * MM, 0, 0)))
    touch.export(folder / "touching_one_mesh.ply")
    add("touching_one_mesh", "touching_one_mesh.ply", dict(base, asset_id="touch-one-mesh", metres_per_unit=1.0,
                                                            bounds_m=[0.03, 0.02, 0.02], expected_components=2, min_wall_m=None),
        {"self_intersection": "UNKNOWN", "overall": "NEEDS_REVIEW"}, defect=None,
        starter={"expected_m": [0.03, 0.02, 0.02], "metres_per_unit": 1.0, "profile": "closed"})

    sph = trimesh.creation.icosphere(subdivisions=3, radius=10 * MM)
    trimesh.Trimesh(sph.vertices, sph.faces, process=False).export(folder / "sphere.ply")
    add("sphere", "sphere.ply", dict(base, asset_id="sphere", metres_per_unit=1.0, tolerance_abs_m=2e-4),
        {"self_intersection": "PASS", "solid": "PASS", "overall": "PASS"})
    tor = trimesh.creation.torus(major_radius=10 * MM, minor_radius=3 * MM, major_sections=48, minor_sections=24)
    trimesh.Trimesh(tor.vertices, tor.faces, process=False).export(folder / "torus.ply")
    add("torus", "torus.ply", dict(base, asset_id="torus", metres_per_unit=1.0, bounds_m=None, min_wall_m=0.001),
        {"self_intersection": "PASS", "solid": "PASS", "dimensions": "UNKNOWN", "overall": "NEEDS_REVIEW"},
        starter={"expected_m": [0.026, 0.026, 0.006], "metres_per_unit": 1.0, "profile": "closed"})

    hollow = merge(cube, box(19.2 * MM), invert=(1,))
    hollow.export(folder / "hollow_thin.ply")
    add("hollow_thin_wall", "hollow_thin.ply", dict(base, asset_id="hollow-0.4mm", metres_per_unit=1.0, expected_components=2,
                                                     min_wall_m=0.001, expected_volume_m3=0.02 ** 3 - 0.0192 ** 3),
        {"winding": "PASS", "solid": "PASS", "self_intersection": "PASS", "thickness_clearance": "FAIL", "overall": "FAIL"},
        defect="thickness_clearance")

    left_T = trimesh.transformations.translation_matrix([-10.1 * MM, 0, 0])
    right_T = trimesh.transformations.translation_matrix([10.1 * MM, 0, 0])
    save_scene(folder / "assembly_gap.glb", [("left", cube, left_T), ("right", box(20 * MM), right_T)])
    add("assembly_gap", "assembly_gap.glb", {"asset_id": "gap-0.2mm", "profile": "closed", "tolerance_abs_m": 1e-6,
                                             "bounds_m": [0.0402, 0.02, 0.02], "expected_components": 1,
                                             "parts": {"left": {"bounds_m": [0.02] * 3}, "right": {"bounds_m": [0.02] * 3}},
                                             "min_clearance_m": 0.0005},
        {"dimensions": "PASS", "thickness_clearance": "FAIL", "overall": "FAIL"}, defect="thickness_clearance")

    cap_T = trimesh.transformations.translation_matrix([15 * MM, 0, 0])
    save_scene(folder / "assembly_touch.glb", [("base", cube, np.eye(4)), ("cap", box(10 * MM), cap_T)])
    touch_spec = {"asset_id": "touch-allowed", "profile": "closed", "tolerance_abs_m": 1e-6, "bounds_m": [0.03, 0.02, 0.02],
                  "expected_components": 1, "parts": {"base": {"bounds_m": [0.02] * 3}, "cap": {"bounds_m": [0.01] * 3}},
                  "min_clearance_m": 0.0005, "allowed_contacts": [["base", "cap"]]}
    add("assembly_touch_allowed", "assembly_touch.glb", touch_spec,
        {"thickness_clearance": "PASS", "self_intersection": "PASS", "overall": "PASS"})
    add("assembly_touch_not_allowed", "assembly_touch.glb", dict(touch_spec, asset_id="touch-not-allowed", allowed_contacts=[]),
        {"thickness_clearance": "FAIL", "overall": "FAIL"}, defect="thickness_clearance")

    block = box([30 * MM, 20 * MM, 10 * MM])
    R = trimesh.transformations.rotation_matrix(np.radians(30), [0, 1, 0])
    save_scene(folder / "rotated_block.glb", [("block", block, R)])
    rot = {"asset_id": "rotated-block", "profile": "closed", "tolerance_abs_m": 1e-6, "expected_components": 1,
           "parts": {"block": {"bounds_m": [0.03, 0.02, 0.01], "frame": "oriented"}}}
    add("rotated_block_oriented", "rotated_block.glb", rot, {"dimensions": "PASS", "overall": "PASS"})
    add("rotated_block_world_aabb", "rotated_block.glb",
        dict(rot, asset_id="rotated-block-aabb", parts={"block": {"bounds_m": [0.03, 0.02, 0.01], "frame": "world_aabb"}}),
        {"dimensions": "FAIL", "overall": "FAIL"}, defect="dimensions")

    add("cube20_target_engine_no_evidence", "cube20.glb", dict(base, asset_id="cube20-engine", target_engine="three.js r187"),
        {"delivery": "UNKNOWN", "overall": "NEEDS_REVIEW"})
    ev = folder / "cube20_threejs_evidence.json"
    ev.write_text(json.dumps({"engine": "three.js r187", "status": "PASS", "observed": "illustrative evidence written by the test"}) + "\n",
                  encoding="utf-8")
    add("cube20_target_engine_with_evidence", "cube20.glb", dict(base, asset_id="cube20-engine-ev", target_engine="three.js r187",
                                                                  target_evidence=ev.name),
        {"delivery": "PASS", "overall": "PASS"})
    return fx


def skinned_fixture_records(folder):
    folder = Path(folder)
    spec = {"asset_id": "skinned-column", "profile": "character", "tolerance_abs_m": 1e-5, "bounds_m": [0.02, 0.08, 0.02],
            "expected_components": 1, "character": {"expected_joints": 2}}
    recs = []
    for name, file, expect, defect in (
            ("skinned_ok", "skinned_ok.glb", {"delivery": "PASS", "solid": "N/A", "overall": "PASS"}, None),
            ("skinned_bad_weights", "skinned_bad.glb", {"delivery": "FAIL", "edge_incidence": "PASS", "overall": "FAIL"}, "delivery")):
        sp = folder / f"{name}.spec.json"
        sp.write_text(json.dumps(dict(spec, asset_id=name), indent=2) + "\n", encoding="utf-8")
        recs.append({"name": name, "file": str(folder / file), "spec": str(sp), "expect": expect, "defect": defect,
                     "starter": {"expected_m": [0.02, 0.08, 0.02], "metres_per_unit": 1.0, "profile": "closed"}})
    return recs


def corrupt_weights(src, dst, halve=(0, 1, 2), zero=(3,)):
    """Copy a skinned GLB, halving the weights of some vertices and zeroing one vertex. Only the BIN bytes change."""
    data = bytearray(Path(src).read_bytes())
    jl = struct.unpack_from("<I", data, 12)[0]
    js = json.loads(bytes(data[20:20 + jl]).decode("utf-8"))
    bin_start = 20 + jl + 8
    sizes = {5126: ("<f", 4), 5121: ("<B", 1), 5123: ("<H", 2)}
    done = 0
    for mesh in js["meshes"]:
        for prim in mesh["primitives"]:
            if "WEIGHTS_0" not in prim["attributes"]:
                continue
            acc = js["accessors"][prim["attributes"]["WEIGHTS_0"]]
            bv = js["bufferViews"][acc["bufferView"]]
            fmt, size = sizes[acc["componentType"]]
            stride = bv.get("byteStride") or 4 * size
            base = bin_start + bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
            for v in list(halve) + list(zero):
                for c in range(4):
                    off = base + v * stride + c * size
                    val = struct.unpack_from(fmt, data, off)[0]
                    new = 0 if v in zero else (val * 0.5 if fmt == "<f" else int(val // 2))
                    struct.pack_into(fmt, data, off, new)
            done += 1
    Path(dst).write_bytes(bytes(data))
    return done

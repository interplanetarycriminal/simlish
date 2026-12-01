#!/usr/bin/env python3
"""Tests for worldkit: one planted defect per rule, clean controls that must not be flagged, closed-form geometry."""
import copy
import hashlib
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import trimesh

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "kit/meshgate"))
import meshgate as mg  # noqa: E402
from wk import build, gen, jschema, manifest, measure, poly, readback, shell, walk  # noqa: E402

OUT = HERE / "out"
TMP = OUT / f"work{os.getpid()}"
EXAMPLE = ROOT / "templates/manifests/world-manifest.json"
COVE = HERE / "examples/cove/world.json"
checks, T0 = [], time.time()


def check(name, ok, detail=""):
    checks.append({"name": name, "pass": bool(ok), "detail": str(detail)[:400]})
    print(("PASS  " if ok else "FAIL  ") + name + (f"  {str(detail)[:240]}" if detail != "" else ""), flush=True)


# ----------------------------------------------------------------------------- a small world to break

SRC = {"kind": "procedural", "name": "test", "license": "CC0-1.0", "redistribution": True}


def flat(x0, nx, z=-0.1):
    return [[z] * nx for _ in range(14)]


def proc(i, g, role="prop", collider="mesh", **params):
    return {"id": i, "representation": "procedural", "role": role, "source": dict(SRC), "procedural": {"generator": g, "params": params}, "collider": {"kind": collider}}


def mini():
    return copy.deepcopy({
        "schema_version": "1.0", "world_id": "mini", "units": "m", "axes": "ENU", "target": {"runtime": "three.js", "axes": "Y-up", "transform": "(x,y,z)->(east,up,-north)"}, "origin": {"kind": "fictional"}, "seed": 3,
        "palette": {"a": "#aa8866"}, "materials": {"wood": {"color": "a"}}, "agent": {"radius_m": 0.25, "height_m": 1.75, "max_step_m": 0.2, "max_slope_deg": 35}, "levels": [{"id": "l0", "elevation": 0.0}],
        "rooms": [{"id": "hall", "level": "l0", "polygon": [[0, 0], [4, 0], [4, 3], [0, 3]], "wall_thickness": 0.2, "height": 2.5, "floor_thickness": 0.1, "foundation_depth": 0.5,
                   "openings": [{"id": "door", "kind": "door", "edge": 0, "offset": 1.5, "width": 0.9, "height": 2.05, "hinge": "start", "swing": "in"}, {"id": "win", "kind": "window", "edge": 1, "offset": 0.8, "width": 1.2, "height": 1.0, "sill": 0.9}]}],
        "connections": [{"id": "way-in", "from": "hall", "to": "outside", "via": "door"}],
        "terrain": {"id": "land", "representation": "heightfield", "tiles": [{"id": "tw", "origin": [-5, -6], "spacing": [1, 1], "size": [7, 14], "row_order": "south_first", "heights": flat(-5, 7)}, {"id": "te", "origin": [1, -6], "spacing": [1, 1], "size": [9, 14], "row_order": "south_first", "heights": flat(1, 9)}],
                    "seams": [{"a": "tw", "b": "te", "tolerance_m": 0.001}], "nodata": {"policy": "fail"}, "vertical_exaggeration": 1.0, "source": dict(SRC)},
        "assets": [proc("table", "table", size=[1.0, 0.6, 0.72], material="wood"), proc("crate", "box", size=[0.5, 0.5, 0.5], material="wood"), proc("post", "box", size=[0.2, 0.2, 2.0], material="wood"), proc("pic", "picture", size=[0.6, 0.4], frame="wood", canvas="wood")],
        "placements": [{"id": "t1", "asset": "table", "parent": "hall", "position": [3.2, 2.5, 0], "support": "floor"}, {"id": "c1", "asset": "crate", "parent": "t1", "position": [0, 0, 0.72], "support": "surface", "scale": 0.4},
                       {"id": "p1", "asset": "pic", "parent": "hall", "position": [1.5, 3.0, 1.5], "support": "wall"}, {"id": "o1", "asset": "crate", "parent": "world", "position": [6.5, -3, -0.1], "support": "terrain"}],
        "paths": [{"id": "walkway", "from": [1.95, -4.5, -0.1], "to": "hall", "width": 0.6, "max_slope_deg": 20, "max_step": 0.2, "points": [[1.95, -4.5], [1.95, -0.6]], "through": ["way-in"]}],
        "cameras": [{"id": "cam", "kind": "perspective", "position": [9, -9, 7], "target": [2, 1, 0], "fov_deg": 35}], "lights": [{"id": "sun", "kind": "sun", "direction": [0.5, 0.6, -0.8], "color": "#ffffff", "intensity": 3}],
        "rights": {"license": "CC0-1.0", "redistribution": True}})


def codes(m, base=None, level="FAIL"):
    rep, w = manifest.validate(m, base or TMP)
    return rep.codes(level)


_n = [0]


def make(m, base=None):
    """Validate, build, return (world, folder)."""
    rep, w = manifest.validate(m, base or TMP)
    if rep.status == "FAIL":
        raise AssertionError(f"not a clean manifest: {rep.items[:2]}")
    _n[0] += 1
    d = TMP / f"b{_n[0]}"
    build.build(w, d, inline=False)
    return w, d


def bad_names(ck):
    return [c["name"] for c in ck.items if c["status"] == "FAIL"]


def measured(m, tamper=None, base=None):
    w, d = make(m, base)
    if tamper:
        g = Glb(d / "world.glb")
        tamper(g)
        g.save()
    return measure.measure(w, d / "world.glb")[0]


def walked(m, base=None, **k):
    w, d = make(m, base)
    return walk.walk(w, d, **k)


class Glb:
    """Raw GLB editor for planting defects; shares nothing with the writer or the reader under test."""

    def __init__(self, path):
        self.path = path
        raw = path.read_bytes()
        n = struct.unpack_from("<I", raw, 12)[0]
        self.js = json.loads(raw[20:20 + n])
        self.bin = bytearray(raw[20 + n + 8:])

    def node(self, name):
        return next(n for n in self.js["nodes"] if n["name"] == name)

    def positions(self, name, edit):
        """edit(array of Y-up positions) in place, for every primitive of a node's mesh."""
        for p in self.js["meshes"][self.node(name)["mesh"]]["primitives"]:
            a = self.js["accessors"][p["attributes"]["POSITION"]]
            o = self.js["bufferViews"][a["bufferView"]]["byteOffset"]
            v = np.frombuffer(self.bin, "<f4", a["count"] * 3, o).reshape(-1, 3).copy()
            edit(v)
            self.bin[o:o + v.nbytes] = v.tobytes()

    def indices(self, name, edit):
        p = self.js["meshes"][self.node(name)["mesh"]]["primitives"][0]
        a = self.js["accessors"][p["indices"]]
        o = self.js["bufferViews"][a["bufferView"]]["byteOffset"]
        dt = "<u2" if a["componentType"] == 5123 else "<u4"
        v = np.frombuffer(self.bin, dt, a["count"], o).reshape(-1, 3).copy()
        edit(v)
        self.bin[o:o + v.nbytes] = v.tobytes()

    def save(self):
        j = json.dumps(self.js).encode()
        j += b" " * (-len(j) % 4)
        self.path.write_bytes(struct.pack("<III", 0x46546C67, 2, 28 + len(j) + len(self.bin)) + struct.pack("<II", len(j), 0x4E4F534A) + j + struct.pack("<II", len(self.bin), 0x004E4942) + bytes(self.bin))


def setp(*path, to):
    def f(m):
        x = m
        for k in path[:-1]:
            x = x[k]
        x[path[-1]] = to
    return f


def place(i, a, parent, pos, support="floor", **k):
    return lambda m: m["placements"].append({"id": i, "asset": a, "parent": parent, "position": pos, "support": support, **k})


def edited(*fns):
    m = mini()
    for f in fns:
        f(m)
    return m


# ----------------------------------------------------------------------------- schema and validation

def test_schema():
    schema = json.loads(manifest.SCHEMA.read_text(encoding="utf-8"))
    files = [mini(), json.loads(EXAMPLE.read_text(encoding="utf-8")), json.loads(COVE.read_text(encoding="utf-8"))]
    check("the template, the cove and the test world match the schema", not any(jschema.errors(f, schema) for f in files))
    muts = [setp("units", to="cm"), setp("axes", to="ESU"), setp("target", "transform", to="(x,y,z)->(x,z,y)"), setp("seed", to=1.5), setp("seed", to=True), setp("rooms", 0, "height", to=-1), setp("rooms", 0, "openings", 0, "kind", to="gate"), lambda m: m.pop("rights"), lambda m: m.update(colour=1),
            setp("origin", to={"kind": "geographic"}), lambda m: m["rooms"][0].update(width=4, depth=3), lambda m: m["rooms"][0]["openings"][0].update(wall="south"), setp("placements", 0, "support", to="magic"), setp("placements", 0, "position", to=[1, 2]), setp("terrain", "vertical_exaggeration", to=0),
            setp("terrain", "nodata", "policy", to="guess"), setp("assets", 0, "representation", to="cloud"), setp("palette", "a", to="red"), setp("cameras", 0, "fov_deg", to=180), setp("materials", "wood", "channels", to={"base_color": {"file": "C:/x.png", "sha256": "0" * 64, "color_space": "srgb"}}),
            setp("assets", 0, "source", to={"kind": "dem", "name": "x"}), setp("paths", 0, "from", to=[1, 2]), setp("rooms", 0, "wall_thickness", to=[0.1]), setp("lights", 0, "direction", to=None), setp("seed", to=3.0), lambda m: m.update(extras={"anything": 1}), setp("terrain", to=None), lambda m: m["placements"][0].update(scale=[1, 2, 3]),
            setp("budgets", to={"triangles": 10}), lambda m: m["rooms"][0].update(extras={"note": "kept"}), setp("origin", to={"kind": "geographic", "crs": "EPSG:4326", "lat": 1, "lon": 2, "height": 0, "horizontal_datum": "WGS84", "vertical_datum": "EGM96", "local_crs": {"kind": "utm"}})]
    try:
        import jsonschema
        v = jsonschema.Draft202012Validator(schema)
        dis, inv = [], 0
        for i, f in enumerate(muts):
            m = edited(f)
            a, b = bool(jschema.errors(m, schema)), bool(list(v.iter_errors(m)))
            inv += b
            if a != b:
                dis.append(i)
        check("our schema checker agrees with the jsonschema package", not dis and 20 <= inv < len(muts), f"{len(muts)} edited manifests, {inv} invalid, disagreements {dis}")
    except ImportError:
        check("our schema checker agrees with the jsonschema package", False, "jsonschema is not installed, so this is unproven")
    (TMP / "nan.json").write_text('{"seed": NaN}', encoding="utf-8")
    try:
        manifest.load(TMP / "nan.json")
        ok = False
    except manifest.BadInput:
        ok = True
    check("NaN in the file is refused", ok)


def test_validate():
    rep, w = manifest.validate(mini(), TMP)
    check("control: the small world is clean", rep.status == "PASS" and not rep.items, rep.items[:2])
    room2 = {"id": "den", "origin": [4.2, 0], "polygon": [[0, 0], [2, 0], [2, 3], [0, 3]], "wall_thickness": 0.2, "height": 2.5, "openings": [], "floor_z": 0.0}
    geo = {"kind": "geographic", "crs": "EPSG:4326", "lat": 47.0, "lon": 8.0, "height": 400, "horizontal_datum": "WGS84", "vertical_datum": "EGM96", "local_crs": {"kind": "enu_tangent"}}
    dem = {"kind": "dem", "name": "Some DEM", "license": "CC-BY-4.0", "attribution": "Some agency"}
    two = lambda m: m["rooms"].append(copy.deepcopy(room2))
    plant = [
        ("two things share an id", "ID_DUPLICATE", setp("placements", 0, "id", to="hall")), ("reserved id", "ID_RESERVED", setp("placements", 0, "id", to="outside")), ("unknown level", "LEVEL", setp("rooms", 0, "level", to="roof")),
        ("bow-tie outline", "POLYGON", setp("rooms", 0, "polygon", to=[[0, 0], [4, 3], [4, 0], [0, 3]])), ("clockwise outline", "POLYGON", setp("rooms", 0, "polygon", to=[[0, 3], [4, 3], [4, 0], [0, 0]])), ("repeated corner", "POLYGON", setp("rooms", 0, "polygon", to=[[0, 0], [0, 0], [4, 0], [4, 3]])),
        ("three thicknesses for four walls", "THICKNESS", setp("rooms", 0, "wall_thickness", to=[0.2, 0.2, 0.2])), ("needle corner", "WALLS", setp("rooms", 0, "polygon", to=[[0, 0], [4, 0], [4, 0.6]])),
        ("rooms overlap", "ROOM_OVERLAP", lambda m: m["rooms"].append({**copy.deepcopy(room2), "origin": [3, 1]})), ("room inside a room", "ROOM_OVERLAP", lambda m: m["rooms"].append({**copy.deepcopy(room2), "origin": [1, 1], "polygon": [[0, 0], [1, 0], [1, 1], [0, 1]]})),
        ("door past the wall end", "OPENING_OUTSIDE", setp("rooms", 0, "openings", 0, "offset", to=3.5)), ("window above the wall", "OPENING_OUTSIDE", setp("rooms", 0, "openings", 1, "sill", to=1.8)), ("opening on edge 7", "OPENING_EDGE", setp("rooms", 0, "openings", 0, "edge", to=7)), ("opening in the corner", "OPENING_CORNER", setp("rooms", 0, "openings", 0, "offset", to=0.0)),
        ("openings overlap", "OPENING_OVERLAP", lambda m: m["rooms"][0]["openings"].append({"id": "d2", "kind": "opening", "edge": 0, "offset": 2.0, "width": 0.8, "height": 1})), ("window without a sill", "SILL", lambda m: m["rooms"][0]["openings"][1].pop("sill")), ("window that swings", "SWING", setp("rooms", 0, "openings", 1, "swing", to="in")), ("door without a hinge", "HINGE", lambda m: m["rooms"][0]["openings"][0].pop("hinge")),
        ("wall name on a polygon room", "OPENING_EDGE", lambda m: m["rooms"][0]["openings"].append({"id": "d2", "kind": "opening", "wall": "north", "offset": 1, "width": 0.8, "height": 1})),
        ("opening runs into a cross wall", "OPENING_DEPTH", lambda m: (m["rooms"].append({**copy.deepcopy(room2), "polygon": [[0, 0], [2, 0], [2, 1.4], [0, 1.4]]}), m["rooms"].append({**copy.deepcopy(room2), "id": "den2", "origin": [4.2, 1.6], "polygon": [[0, 0], [2, 0], [2, 1.4], [0, 1.4]]}))),
        ("connection to no room", "CONNECTION_ROOM", setp("connections", 0, "from", to="attic")), ("connection through a window", "CONNECTION_WINDOW", setp("connections", 0, "via", to="win")), ("door that leads elsewhere", "CONNECTION_MISMATCH", lambda m: (two(m), m["connections"].append({"id": "x", "from": "hall", "to": "den", "via": "door"}))), ("connection through nothing", "CONNECTION_VIA", setp("connections", 0, "via", to="hole")),
        ("seam heights differ", "SEAM_HEIGHT", setp("terrain", "tiles", 1, "heights", 4, to=[0.2] * 9)), ("seam posts apart in plan", "SEAM_POSITION", setp("terrain", "tiles", 1, "origin", to=[1.5, -6])), ("seam to an unknown tile", "SEAM_TILE", setp("terrain", "seams", 0, "b", to="zz")), ("seam not declared", "SEAM_UNDECLARED", setp("terrain", "seams", to=[])),
        ("grid smaller than promised", "TERRAIN_SIZE", setp("terrain", "tiles", 0, "size", to=[8, 14])), ("no row order", "TERRAIN_ROW_ORDER", lambda m: m["terrain"]["tiles"][0].pop("row_order")), ("nodata under policy fail", "NODATA", setp("terrain", "tiles", 0, "heights", 2, 2, to=None)), ("nodata value under policy fail", "NODATA", lambda m: (setp("terrain", "nodata", "value", to=-9999)(m), setp("terrain", "tiles", 0, "heights", 2, 2, to=-9999)(m))),
        ("fill without a record", "NODATA_FILL", setp("terrain", "nodata", to={"policy": "fill", "fill_method": "nearest"})), ("hole on one side of a seam", "SEAM_HOLE", lambda m: (setp("terrain", "nodata", to={"policy": "hole"})(m), setp("terrain", "tiles", 0, "heights", 3, 6, to=None)(m))),
        ("geographic terrain spaced in degrees", "TERRAIN_DEGREES", lambda m: (m.update(origin=geo), m["terrain"].update(source=dem), m["rights"].update(attribution=["Some agency"]), m["terrain"].update(tiles=[{**m["terrain"]["tiles"][0], "spacing": [0.0003, 0.0003]}], seams=[]))),
        ("splat offered as a collision mesh", "REP_SPLAT_COLLISION", lambda m: m["assets"].append({"id": "s", "representation": "splat", "source": dict(SRC), "collider": {"kind": "mesh"}})), ("splat as a convex collider", "REP_SPLAT_COLLISION", lambda m: m["assets"].append({"id": "s", "representation": "splat", "source": dict(SRC), "collider": {"kind": "convex"}})),
        ("splat with a box collider but no bounds", "REP_SPLAT_COLLISION", lambda m: m["assets"].append({"id": "s", "representation": "splat", "source": dict(SRC), "collider": {"kind": "box"}})), ("splat as the building", "REP_SPLAT_AS_BUILDING", lambda m: m["assets"].append({"id": "s", "representation": "splat", "role": "building", "source": dict(SRC)})),
        ("mesh as the semantic building", "REP_MESH_AS_BUILDING", lambda m: m["assets"].append({"id": "s", "representation": "mesh", "role": "building", "source": dict(SRC)})), ("voxel without spacing", "REP_VOXEL_SPACING", lambda m: m["assets"].append({"id": "v", "representation": "voxel", "source": dict(SRC)})), ("solid without units", "REP_SOLID_UNITS", lambda m: m["assets"].append({"id": "v", "representation": "solid", "source": dict(SRC)})),
        ("proxy that is a splat", "COLLIDER_PROXY", lambda m: m["assets"].append({"id": "s", "representation": "splat", "source": dict(SRC), "collider": {"kind": "proxy", "asset": "s"}})), ("voxel palette overrun", "VOXEL_PALETTE", lambda m: m["assets"].append({"id": "v", "representation": "voxel", "source": dict(SRC), "voxel": {"spacing_m": 0.1, "palette": ["a"], "cells": [[0, 0, 0, 3]]}})),
        ("bad generator parameter", "PROCEDURAL", setp("assets", 0, "procedural", "params", "size", to=[1, -1, 1])), ("unknown material", "MATERIAL", setp("assets", 0, "procedural", "params", "material", to="gold")), ("unknown palette key", "COLOR", setp("materials", "wood", "color", to="zinc")), ("normal map marked srgb", "COLOR_SPACE", setp("materials", "wood", "channels", to={"normal": {"file": "n.png", "sha256": "0" * 64, "color_space": "srgb"}})),
        ("missing asset file", "FILE_MISSING", lambda m: m["assets"].append({"id": "g", "representation": "mesh", "source": dict(SRC), "file": "nope.glb", "sha256": "0" * 64})), ("placement of nothing", "PLACEMENT_ASSET", setp("placements", 0, "asset", to="sofa")), ("placement in no room", "PLACEMENT_PARENT", setp("placements", 0, "parent", to="attic")), ("placements that carry each other", "PLACEMENT_CYCLE", lambda m: (setp("placements", 0, "parent", to="c1")(m), setp("placements", 0, "support", to="surface")(m))),
        ("pivot outside the room", "PLACEMENT_OUTSIDE", setp("placements", 0, "position", to=[9, 1, 0])), ("pivot above the ceiling", "PLACEMENT_OUTSIDE", setp("placements", 0, "position", to=[2, 1, 3])), ("floor support outdoors", "SUPPORT", setp("placements", 3, "support", to="floor")), ("hung from a ceiling that is not there", "SUPPORT", setp("placements", 0, "support", to="ceiling")), ("in the air without a reason", "SUPPORT", setp("placements", 3, "support", to="none")),
        ("contact with nothing", "CONTACT", setp("placements", 0, "allowed_contacts", to=["ghost"])), ("path to nowhere", "PATH_END", setp("paths", 0, "to", to="barn")), ("path through nothing", "PATH_THROUGH", setp("paths", 0, "through", to=["gate"])), ("camera looking at itself", "CAMERA", setp("cameras", 0, "target", to=[9, -9, 7])), ("sun without a direction", "LIGHT", lambda m: m["lights"][0].pop("direction")),
        ("world without a license", "RIGHTS_LICENSE", setp("rights", "license", to="unknown")), ("placed asset without a license", "RIGHTS_LICENSE", setp("assets", 0, "source", "license", to="TBD")), ("asset that may not be passed on", "RIGHTS_REDISTRIBUTION", setp("assets", 0, "source", "redistribution", to=False)), ("capture without permission", "RIGHTS_CAPTURE", setp("assets", 0, "source", "kind", to="capture")), ("private scan marked for redistribution", "RIGHTS_PRIVATE", setp("rights", "private_data", to=True)),
        ("elevation data without attribution", "RIGHTS_ATTRIBUTION", lambda m: (m.update(origin=geo), m["terrain"].update(source={"kind": "dem", "name": "x", "license": "CC-BY-4.0"}))), ("attribution nobody sees", "RIGHTS_ATTRIBUTION", lambda m: (m.update(origin=geo), m["terrain"].update(source=dem))), ("OSM without its credit", "RIGHTS_ATTRIBUTION", lambda m: (m.update(origin=geo), m["rights"].update(attribution=["me"]), m["terrain"].update(source={"kind": "osm", "name": "x", "license": "ODbL-1.0", "attribution": "me"}))),
        ("OSM under the wrong license", "RIGHTS_LICENSE", lambda m: (m.update(origin=geo), m["rights"].update(attribution=["OpenStreetMap contributors"]), m["terrain"].update(source={"kind": "osm", "name": "x", "license": "MIT", "attribution": "OpenStreetMap contributors"}))), ("real elevation under a fictional origin", "RIGHTS_ORIGIN", lambda m: (m["terrain"].update(source=dem), m["rights"].update(attribution=["Some agency"]))),
        ("invented ground at a real address", "RIGHTS_ORIGIN", lambda m: m.update(origin=geo)), ("CC-BY pack without credit", "RIGHTS_ATTRIBUTION", setp("assets", 0, "source", to={"kind": "asset_pack", "name": "Pack", "license": "CC-BY-4.0"}))]
    missed = []
    for name, code, fn in plant:
        c = codes(edited(fn))
        if code not in c:
            missed.append((name, code, sorted(c)))
    check("every planted manifest defect is refused for its own reason", not missed, f"{len(plant)} defects" if not missed else missed[:4])
    clean = [("rooms that share a wall", two), ("room-to-room door", lambda m: (two(m), m["rooms"][0]["openings"].append({"id": "d2", "kind": "door", "edge": 1, "offset": 2.1, "width": 0.8, "height": 2.0, "hinge": "end", "swing": "out"}), m["connections"].append({"id": "c2", "from": "den", "to": "hall", "via": "d2"}))),
             ("two windows on one wall, one above the other", lambda m: m["rooms"][0]["openings"].append({"id": "w2", "kind": "window", "edge": 1, "offset": 0.8, "width": 1.2, "height": 0.3, "sill": 2.0})), ("nodata with policy hole", lambda m: (setp("terrain", "nodata", to={"policy": "hole"})(m), setp("terrain", "tiles", 0, "heights", 2, 2, to=None)(m))), ("declared fill", lambda m: (setp("terrain", "nodata", to={"policy": "fill", "fill_method": "nearest", "record": "one lost post"})(m), setp("terrain", "tiles", 0, "heights", 2, 2, to=None)(m))),
             ("splat with a proxy", lambda m: m["assets"].append({"id": "s", "representation": "splat", "source": dict(SRC), "collider": {"kind": "proxy", "asset": "crate"}})), ("credited real terrain", lambda m: (m.update(origin=geo), m["terrain"].update(source=dem, z_reference=0.0), m["rights"].update(attribution=["Some agency"]))), ("north first rows", lambda m: [t.update(row_order="north_first") for t in m["terrain"]["tiles"]]),
             ("an asset and a placement with the same name", setp("placements", 3, "id", to="crate")), ("a room without terrain", lambda m: (m.pop("terrain"), m["placements"].pop(), m["paths"].clear())), ("diagonal walls", lambda m: (setp("rooms", 0, "polygon", to=[[0, 0], [4, 0], [4, 2], [3, 3], [0, 3]])(m), setp("rooms", 0, "openings", 1, "offset", to=0.3)(m), m["placements"].clear()))]
    flagged = [(n, sorted(codes(edited(f)))) for n, f in clean if codes(edited(f))]
    check("clean variations are not flagged", not flagged, f"{len(clean)} controls" if not flagged else flagged)
    c = codes(edited(lambda m: m["rooms"].append({**copy.deepcopy(room2), "origin": [4.1, 0]})), level="WARN")
    check("a shared wall thinner than declared is pointed out", "SHARED_WALL" in c)
    c = codes(edited(setp("terrain", "vertical_exaggeration", to=2.0)), level="WARN")
    check("declared exaggeration is pointed out", "EXAGGERATION" in c)
    c = codes(edited(setp("assets", 0, "procedural", "generator", to="someone.elses")), level="UNKNOWN")
    check("a generator of another runtime is unknown, not passed", c == {"PROCEDURAL_EXTERNAL"})
    # files that lie about what they are
    (TMP / "cloud.ply").write_bytes(b"ply\nformat ascii 1.0\nelement vertex 1\nproperty float x\nproperty float y\nproperty float z\nend_header\n0 0 0\n")
    sha = lambda f: hashlib.sha256((TMP / f).read_bytes()).hexdigest()
    f = lambda i, rp, fn, **k: (lambda m: m["assets"].append({"id": i, "representation": rp, "source": dict(SRC), "file": fn, "sha256": sha(fn), **k}))
    res = [codes(edited(f("x", "mesh", "splat.ply", units="m"))), codes(edited(f("x", "mesh", "cloud.ply", units="m"))), codes(edited(f("x", "splat", "cloud.ply"))), codes(edited(lambda m: m["assets"].append({"id": "x", "representation": "mesh", "source": dict(SRC), "file": "cloud.ply", "sha256": "0" * 64, "units": "m"})))]
    check("a splat or point cloud passed off as a mesh is found in the file", res[0] == {"REP_SPLAT_AS_MESH"} and res[1] == {"REP_POINTS_AS_MESH"} and res[2] == {"REP_NOT_A_SPLAT"} and "FILE_HASH" in res[3], res)


# ----------------------------------------------------------------------------- upgrade

def test_upgrade():
    pkg = {"units": "m", "axes": "ENU", "rooms": [{"id": "room-1", "width": 4.0, "depth": 3.0, "height": 2.8, "openings": [{"id": "door-1", "wall": "south", "offset": 1.0, "width": 0.9, "height": 2.1}, {"id": "o-2", "wall": "north", "offset": 0.5, "width": 1.0, "height": 1.0}]}],
           "assets": [{"id": "chair-1", "room": "room-1", "position": [2, 1, 0], "source": "synthetic fixture", "representation": "mesh"}], "terrain_tiles": [{"id": "a", "east": [0, 1, 2], "west": [0, 0, 0]}, {"id": "b", "east": [2, 2, 2], "west": [0, 1, 2]}], "seams": [{"a": "a", "b": "b", "tolerance_m": 0.001}]}
    u = manifest.upgrade(pkg)
    c = codes(u)
    check("an upgraded package manifest keeps its content and admits what it lacks", u["rooms"][0]["width"] == 4.0 and c == {"RIGHTS_LICENSE"} and {"TERRAIN_EDGES_ONLY", "ASSET_NO_FILE"} <= codes(u, level="UNKNOWN"), sorted(c))
    rep, w = manifest.validate(u, TMP)
    o = {x["id"]: x for x in w.rooms[0]["openings"]}
    check("north wall offsets count from the west end", o["o-2"]["edge"] == 2 and abs(o["o-2"]["offset"] - 2.5) < 1e-12 and o["door-1"]["edge"] == 0 and o["door-1"]["offset"] == 1.0)
    pkg["terrain_tiles"][1]["west"][1] = 3
    check("a package seam defect is still caught after the upgrade", "SEAM_HEIGHT" in codes(manifest.upgrade(pkg)))
    check("a package manifest given to validate is sent to upgrade", codes(pkg) == {"PACKAGE"})
    a, b = mini(), mini()
    r = b["rooms"][0]
    r.pop("polygon")
    r.update(width=4, depth=3)
    r["openings"][0].update(wall="south")
    r["openings"][0].pop("edge")
    r["openings"][1].update(wall="east")
    r["openings"][1].pop("edge")
    (_, da), (_, db) = make(a), make(b)
    check("rectangle sugar builds the same file as the polygon", (da / "world.glb").read_bytes() == (db / "world.glb").read_bytes())


# ----------------------------------------------------------------------------- built geometry against closed forms

def shell_of(m):
    rep, w = manifest.validate(m, TMP)
    assert rep.status != "FAIL", rep.items
    out = []
    for g in shell.clusters(w.rooms):
        faces, info = shell.build(g, m.get("voids", []))
        P = next(iter(faces.values()))[0]
        out.append(trimesh.Trimesh(*shell.compact(P, np.concatenate([f for _, f in faces.values()])), process=False))
    return out, w


def test_shells():
    base = {**mini(), "placements": [], "paths": [], "connections": []}
    base.pop("terrain")

    def rooms(*rs, **k):
        return {**copy.deepcopy(base), "rooms": list(rs), **k}
    rect = lambda i, x, y, w, d, ops=(), **k: {"id": i, "origin": [x, y], "polygon": [[0, 0], [w, 0], [w, d], [0, d]], "wall_thickness": 0.2, "height": 2.5, "floor_thickness": 0.1, "openings": list(ops), **k}
    door = {"id": "d", "kind": "opening", "edge": 1, "offset": 1.0, "width": 0.9, "height": 2.0}
    win = {"id": "w", "kind": "window", "edge": 0, "offset": 1.0, "width": 1.0, "height": 1.0, "sill": 0.8}
    ring = lambda w, d, t: (w + 2 * t) * (d + 2 * t) - w * d
    L = [[0, 0], [4, 0], [4, 1.5], [2, 1.5], [2, 3], [0, 3]]
    lo = [[-.2, -.2], [4.2, -.2], [4.2, 1.7], [2.2, 1.7], [2.2, 3.2], [-.2, 3.2]]
    R = math.radians(27)
    rotp = [[round(x * math.cos(R) - y * math.sin(R), 9), round(x * math.sin(R) + y * math.cos(R), 9)] for x, y in ((0, 0), (4, 0), (4, 3), (0, 3))]
    cases = {
        "one room": (rooms(rect("a", 0, 0, 4, 3)), ring(4, 3, .2) * 2.6 + 12 * .1), "a door and a window cut out": (rooms(rect("a", 0, 0, 4, 3, [door, win])), ring(4, 3, .2) * 2.6 + 12 * .1 - .2 * (.9 * 2 + 1)),
        "ceiling slab": (rooms(rect("a", 0, 0, 4, 3, ceiling=True, ceiling_thickness=.15)), ring(4, 3, .2) * 2.6 + 12 * .1 + 4.4 * 3.4 * .15), "foundation": (rooms(rect("a", 0, 0, 4, 3, foundation_depth=.6)), ring(4, 3, .2) * 3.1 + 12 * .6),
        "L-shaped room": (rooms({**rect("a", 0, 0, 1, 1), "polygon": L}), (poly.area(lo) - poly.area(L)) * 2.6 + poly.area(L) * .1), "turned 27 degrees": (rooms({**rect("a", 0, 0, 4, 3, [door]), "polygon": rotp}), ring(4, 3, .2) * 2.6 + 12 * .1 - .2 * .9 * 2),
        "per-wall thickness": (rooms({**rect("a", 0, 0, 4, 3), "wall_thickness": [.1, .2, .3, .4]}), (4.6 * 3.4 - 12) * 2.6 + 12 * .1), "two rooms sharing a wall": (rooms(rect("a", 0, 0, 4, 3), rect("b", 4.2, 0, 2, 3)), (6.6 * 3.4 - 18) * 2.6 + 18 * .1),
        "door between two rooms": (rooms(rect("a", 0, 0, 4, 3, [door]), rect("b", 4.2, 0, 2, 3)), (6.6 * 3.4 - 18) * 2.6 + 18 * .1 - .2 * .9 * 2), "T-junction of three rooms": (rooms(rect("a", 0, 0, 6, 3), rect("b", 0, 3.2, 2.9, 2), rect("c", 3.1, 3.2, 2.9, 2)), (6.4 * 5.6 - 18 - 11.6) * 2.6 + 29.6 * .1),
        "rooms at two floor heights": (rooms(rect("a", 0, 0, 4, 3), rect("b", 4.2, 0, 2, 3, floor_z=.4)), None), "upper floor with a stairwell": (rooms(rect("a", 0, 0, 4, 3, ceiling=True), rect("b", 0, 0, 4, 3, floor_z=2.7), voids=[{"id": "v", "polygon": [[1, 1], [2, 1], [2, 2.5], [1, 2.5]], "z_min": 2.45, "z_max": 2.75}]), ring(4, 3, .2) * 5.3 + 12 * .1 + (12 - 1.5) * .2)}
    bad = []
    for name, (m, vol) in cases.items():
        ms, w = shell_of(m)
        t = ms[0]
        gates = mg.check_arrays(t.vertices, t.faces, {"profile": "closed", "bounds_m": [float(v) for v in np.ptp(t.vertices, axis=0)], "expected_components": None, "up_axis": "+Z", "required_checks": ["edge_incidence", "winding", "degeneracy", "self_intersection", "solid"]})["gates"]
        st = {g: gates[g]["status"] for g in ("edge_incidence", "winding", "degeneracy", "self_intersection", "solid")}
        if len(ms) != 1 or not t.is_watertight or not t.is_winding_consistent or (vol is not None and abs(t.volume - vol) > 1e-9 * 10) or set(st.values()) != {"PASS"}:
            bad.append((name, t.is_watertight, round(t.volume, 6), vol and round(vol, 6), st))
    check("shells are closed, clean under meshgate, and have the closed-form volume", not bad, f"{len(cases)} plans" if not bad else bad)
    m = rooms(rect("a", 0, 0, 4, 3, [door, win]))
    ms, _ = shell_of(m)
    check("a room with a door and a window takes few triangles", len(ms[0].faces) <= 80, f"{len(ms[0].faces)} triangles")
    try:
        # two openings at the same corner column must not leave a pinched edge
        ms, _ = shell_of(rooms(rect("a", 0, 0, 4, 3, [{**win, "id": "w1", "offset": 3.0, "width": 0.9}, {**win, "id": "w2", "edge": 1, "offset": 0.1}])))
        check("windows close to both sides of a corner stay closed", ms[0].is_watertight and ms[0].is_winding_consistent)
    except ValueError as e:
        check("windows close to both sides of a corner stay closed", False, e)


def test_glb():
    w, d = make(mini())
    s = trimesh.load(d / "world.glb", process=False)
    lo, hi = s.bounds
    check("another reader sees Y-up meters", np.abs(lo - [-5, lo[1], -7]).max() < 1e-5 and abs(lo[1] + 0.5) < 1e-5 and np.abs(hi - [9, 2.5, 6]).max() < 1e-5, f"{lo.round(3).tolist()} to {hi.round(3).tolist()}")
    js = Glb(d / "world.glb").js
    names = {n["name"] for n in js["nodes"]}
    check("nodes are named and carry their identity", {"world:mini", "room:hall", "shell:hall", "exterior:hall", "door:door", "window:win", "terrain:tw", "placement:t1"} <= names and all("worldkit" in n.get("extras", {}) for n in js["nodes"]))
    crate = {n["mesh"] for n in js["nodes"] if n["name"] in ("placement:c1", "placement:o1")}
    check("repeated assets share one mesh", len(crate) == 1)
    _, d2 = make(mini())
    check("the same manifest builds the same bytes", (d / "world.glb").read_bytes() == (d2 / "world.glb").read_bytes() and (d / "viewer.html").read_bytes() == (d2 / "viewer.html").read_bytes())
    m = mini()
    m["assets"][0] = proc("table", "tree", "vegetation", height=2.0, crown_radius=0.6, trunk="wood", leaves="wood")
    a = make(m)[1]
    m["seed"] = 4
    b = make(m)[1]
    check("the seed changes generated assets", (a / "world.glb").read_bytes() != (b / "world.glb").read_bytes())
    open_parts = []
    for g in gen.GENERATORS:
        for V, F, _ in gen.make(g, {}, 5):
            t = trimesh.Trimesh(V, F, process=False)
            if not (t.is_watertight and t.is_winding_consistent and t.volume > 0):
                open_parts.append(g)
    check("every part of every generator is a closed solid, right side out", not open_parts, f"{len(gen.GENERATORS)} generators" if not open_parts else sorted(set(open_parts)))
    lows = {g: min(V[:, 2].min() for V, _, _ in gen.make(g, {}, 5)) for g in gen.GENERATORS if g not in ("picture", "gable_roof")}
    check("free-standing generators stand on z = 0", all(abs(v) < 1e-9 for k, v in lows.items() if k not in ("bush",)) and lows["bush"] < 0.1, {k: round(v, 4) for k, v in lows.items() if abs(v) > 1e-9})
    v = gen.voxel_mesh([[x, y, z, 0] for x in range(3) for y in range(3) for z in range(3)], 0.25, ["a"])
    t = trimesh.Trimesh(v[0][0], v[0][1], process=False)
    check("a 3 x 3 x 3 voxel block is a 0.75 m cube with 54 quads", t.is_watertight and abs(t.volume - 0.75 ** 3) < 1e-12 and len(t.faces) == 108)
    # files with units and axes
    box = trimesh.creation.box((0.4, 0.2, 1.0))
    (TMP / "b.glb").write_bytes(trimesh.Scene([box]).export(file_type="glb"))
    mm = trimesh.Trimesh(box.vertices * 1000, box.faces)
    (TMP / "b.stl").write_bytes(mm.export(file_type="stl"))
    sha = lambda f: hashlib.sha256((TMP / f).read_bytes()).hexdigest()
    m = mini()
    m["assets"] += [{"id": "g", "representation": "mesh", "source": dict(SRC), "file": "b.glb", "sha256": sha("b.glb"), "pivot": "base_center", "bounds_m": {"min": [-0.2, -0.5, 0], "max": [0.2, 0.5, 0.2]}}, {"id": "s", "representation": "solid", "source": dict(SRC), "file": "b.stl", "sha256": sha("b.stl"), "units": "mm", "up": "Z", "pivot": "base_center", "bounds_m": {"min": [-0.2, -0.1, 0], "max": [0.2, 0.1, 1.0]}},
                    {"id": "vx", "representation": "voxel", "source": dict(SRC), "voxel": {"spacing_m": 0.1, "palette": ["a", "#ffffff"], "cells": [[0, 0, 0, 0], [1, 0, 0, 1], [0, 1, 0, 0], [0, 0, 1, 1]]}, "pivot": "base_center", "bounds_m": {"min": [-0.1, -0.1, 0], "max": [0.1, 0.1, 0.2]}}]
    for i, (a, x) in enumerate((("g", 0.5), ("s", 1.2), ("vx", 0.5))):
        place(f"f{i}", a, "hall", [x, 2.4 if i < 2 else 0.4, 0])(m)
    ck = measured(m)
    check("GLB (Y-up), STL (mm, Z-up) and voxels arrive at the right size and stand on the floor", ck.status == "PASS", bad_names(ck))
    m["assets"][-2]["units"] = "cm"
    ck = measured(m)
    check("an STL read in the wrong unit is caught by its declared bounds", "asset s: bounds" in bad_names(ck) and next(c for c in ck.items if c["name"] == "asset s: bounds")["hint"] == "unit scale is off")


# ----------------------------------------------------------------------------- measure

def test_measure_clean():
    ck = measured(mini())
    check("control: the small world measures clean", ck.status == "PASS" and len(ck.items) >= 20, f"{len(ck.items)} checks")
    g = {c["name"]: c for c in ck.items}
    check("measured numbers are the closed-form ones", g["room hall: floor area"]["measured_m2"] == 12.0 and g["building:0: closed shell"]["volume_m3"] == round(2.96 * 3.0 + 12 * 0.5 - 0.2 * (0.9 * 2.05 + 1.2), 4) and g["opening door on hall"]["width_m"] == 0.9 and g["opening win on hall"]["sill_m"] == 0.9 and g["passage door"]["free_width_m"] == round(0.9 - 0.04 - 0.005, 4) and g["passage door"]["free_height_m"] == 2.05, g["passage door"])
    # clean controls: things boxes would call collisions
    tight = [("a chair tucked under a table", lambda m: (m["assets"].append(proc("chair", "chair", seat_height=0.42, size=[0.4, 0.4, 0.6], material="wood")), place("ch", "chair", "hall", [3.2, 2.5, 0])(m))), ("two crates turned 45 degrees, 4 mm apart", lambda m: (place("x1", "crate", "hall", [0.6, 0.6, 0], rotation_deg=45)(m), place("x2", "crate", "hall", [0.6 + 0.5 + 0.004 / math.sqrt(2) * math.sqrt(2) * 0.71, 0.6 + 0.5 + 0.004 * 0.71, 0], rotation_deg=45)(m))),
             ("a crate against the wall", place("x1", "crate", "hall", [0.25, 0.25, 0])), ("a crate on a crate", lambda m: (place("x1", "crate", "hall", [0.5, 0.5, 0])(m), place("x2", "crate", "x1", [0, 0, 0.5], "surface", rotation_deg=30)(m))), ("a box a quarter over the table edge", place("x", "crate", "t1", [0.45, 0, 0.72], "surface", scale=0.4)), ("a declared overlap", lambda m: (place("x1", "crate", "hall", [0.5, 0.5, 0])(m), place("x2", "crate", "hall", [0.7, 0.5, 0], allowed_contacts=["x1"])(m))), ("a post sunk as declared", place("x1", "post", "world", [7, 2, -0.5], "terrain", embed_m=0.4)),
             ("a picture on a diagonal wall", lambda m: (setp("rooms", 0, "polygon", to=[[0, 0], [4, 0], [4, 2], [3, 3], [0, 3]])(m), setp("rooms", 0, "openings", 1, "offset", to=0.3)(m), m["placements"].__delitem__(slice(0, 2)), place("x1", "pic", "hall", [3.5, 2.5, 1.5], "wall", rotation_deg=-45)(m))), ("a piece hung from a ceiling", lambda m: (m["rooms"][0].update(ceiling=True), place("x1", "crate", "hall", [2, 1.5, 2.0], "ceiling")(m)))]
    wrong = [(n, bad_names(c), [x for x in c.items if x["status"] == "FAIL"][:1]) for n, f in tight for c in [measured(edited(f))] if c.status != "PASS"]
    check("clean scenes that boxes would flag are not flagged", not wrong, f"{len(tight)} controls" if not wrong else wrong)


def test_measure_planted():
    plant = [
        ("floats 3 cm", "support x (floor)", place("x", "crate", "hall", [1, 1, 0.03])), ("sinks 3 cm into the floor", "support x (floor)", place("x", "crate", "hall", [1, 1, 0.0]), lambda g: g.node("placement:x")["translation"].__setitem__(1, -0.03)), ("floats over the ground", "support x (terrain)", place("x", "crate", "world", [7, 3, 0.0], "terrain")), ("sinks into the ground", "support x (terrain)", place("x", "crate", "world", [7, 3, -0.3], "terrain")),
        ("hangs over a table edge", "support x (surface)", place("x", "crate", "t1", [0.53, 0, 0.72], "surface", scale=0.4)), ("picture 3 cm off the wall", "support x (wall)", place("x", "pic", "hall", [2.6, 2.97, 1.5], "wall")), ("picture over the window", "support x (wall)", place("x", "pic", "hall", [4.0, 1.4, 1.4], "wall", rotation_deg=-90)), ("lamp 5 cm under the ceiling", "support x (ceiling)", lambda m: (m["rooms"][0].update(ceiling=True), place("x", "crate", "hall", [2, 1.5, 1.95], "ceiling")(m))),
        ("two crates share space", "no unintended intersections", lambda m: (place("x", "crate", "hall", [0.6, 0.6, 0])(m), place("y", "crate", "hall", [0.9, 0.8, 0], rotation_deg=20)(m))), ("a crate 4 mm into a crate", "no unintended intersections", lambda m: (place("x", "crate", "hall", [0.6, 0.6, 0])(m), place("y", "crate", "hall", [1.096, 0.6, 0])(m))), ("a crate inside a bigger crate", "no unintended intersections", lambda m: (place("x", "crate", "hall", [1, 1, 0], scale=1.5)(m), place("y", "crate", "x", [0, 0, 0.1], "none", scale=0.3, reason="test")(m))),
        ("a post through a table", "no unintended intersections", place("x", "post", "hall", [3.2, 2.5, 0])), ("a crate in the wall", "no unintended intersections", place("x", "crate", "hall", [0.15, 1.5, 0])), ("a crate buried inside the wall", "no unintended intersections", lambda m: (m["rooms"][0].update(wall_thickness=[0.2, 0.2, 0.2, 0.8]), place("x", "crate", "world", [-0.4, 1.5, 0.5], "none", scale=0.4, reason="test")(m))), ("the open door hits a crate", "no unintended intersections", place("x", "crate", "hall", [1.5, 0.6, 0])),
        ("too close to the wall", "clearance x", place("x", "crate", "hall", [0.3, 1.5, 0], clearance_m=0.1)), ("too close to a crate", "clearance x", lambda m: (place("x", "crate", "hall", [1.0, 1.5, 0], clearance_m=0.2)(m), place("y", "crate", "hall", [1.0, 0.85, 0])(m))), ("declared bounds are wrong", "asset crate: bounds", lambda m: m["assets"][1].update(bounds_m={"min": [-0.25, -0.25, 0], "max": [0.25, 0.25, 0.6]})), ("over the triangle budget", "budget triangles", lambda m: m.update(budgets={"triangles": 100})), ("over the draw call budget", "budget draw_calls", lambda m: m.update(budgets={"draw_calls": 5})),
        ("ground through the floor", "room hall: sits on the ground", lambda m: [t.update(heights=flat(0, t["size"][0], 0.05)) for t in m["terrain"]["tiles"]] and m["placements"].pop() and m["paths"].clear()), ("walls end above the ground", "room hall: sits on the ground", lambda m: [t.update(heights=flat(0, t["size"][0], -0.8)) for t in m["terrain"]["tiles"]] and m["placements"].pop() and m["paths"].clear()), ("door narrower than required", "passage door", setp("rooms", 0, "openings", 0, "min_clear_width", to=0.88)), ("doorway lower than required", "passage door", setp("rooms", 0, "openings", 0, "min_clear_height", to=2.1)),
        ("a crate in the doorway", "passage door", lambda m: (setp("rooms", 0, "openings", 0, "min_clear_width", to=0.8)(m), place("x", "crate", "world", [2.1, -0.1, 0], "none", reason="test")(m)))]

    def root(**k):
        def f(g):
            g.node("world:mini").update(k)
        return f

    def narrow(v):           # move the door jamb at x = 2.4 inward by 3 cm
        k = (np.abs(v[:, 0] - 2.4) < 1e-4) & (v[:, 2] > -0.01) & (v[:, 2] < 0.21)
        v[k, 0] -= 0.03

    def thick(v):            # push the outside of the north wall out by 2 cm
        v[v[:, 2] < -3.15, 2] -= 0.02

    def inner(v):            # bring the inside of the west wall 5 mm into the room
        v[np.abs(v[:, 0]) < 1e-4, 0] += 0.005

    def post(v):
        v[(np.abs(v[:, 0] + 2) < 1e-4) & (np.abs(v[:, 2] - 3) < 1e-4), 1] += 0.02

    def seam(v):
        v[(np.abs(v[:, 0] - 1) < 1e-4) & (np.abs(v[:, 2] - 2) < 1e-4), 1] += 0.02

    def turn(name, deg):
        def f(g):
            n = g.node(name)
            x, y, z, w = n.get("rotation", [0, 0, 0, 1])
            s, c = math.sin(math.radians(deg) / 2), math.cos(math.radians(deg) / 2)
            n["rotation"] = [c * x + s * z, c * y + s * w, c * z - s * x, c * w - s * y]
        return f

    def flip(v):
        v[3] = v[3][::-1]

    def drop(v):
        v[2] = v[2][0]
    tampered = [
        ("file mirrored east-west", "buildings: extent, scale and axes", root(scale=[-1, 1, 1])), ("file mirrored north-south", "buildings: extent, scale and axes", root(scale=[1, 1, -1])), ("file in centimeters", "buildings: extent, scale and axes", root(scale=[100, 100, 100])), ("file left Z-up", "buildings: extent, scale and axes", root(rotation=[0.7071067811865476, 0, 0, 0.7071067811865476])), ("file turned a quarter", "buildings: extent, scale and axes", root(rotation=[0, 0.7071067811865476, 0, 0.7071067811865476])), ("file moved 5 cm", "buildings: extent, scale and axes", root(translation=[0.05, 0, 0])),
        ("door jamb 3 cm in", "opening door on hall", lambda g: (g.positions("shell:hall", narrow), g.positions("exterior:hall", narrow))), ("north wall 2 cm thicker", "room hall: wall thickness", lambda g: g.positions("exterior:hall", thick)), ("west wall face 5 mm in", "room hall: wall faces", lambda g: g.positions("shell:hall", inner)), ("a wall triangle missing", "building:0: closed shell", lambda g: g.indices("exterior:hall", drop)), ("a wall triangle inside out", "building:0: closed shell", lambda g: g.indices("exterior:hall", flip)), ("a ground post 2 cm high", "terrain tw: post heights", lambda g: g.positions("terrain:tw", post)),
        ("a crack in the seam", "seam tw-te", lambda g: g.positions("terrain:te", seam)), ("a ground triangle upside down", "terrain tw: faces up", lambda g: g.indices("terrain:tw", flip)), ("table moved 5 cm", "placements: position, rotation and scale after the axis change", lambda g: g.node("placement:t1")["translation"].__setitem__(0, 3.25)), ("table turned 10 degrees", "placements: position, rotation and scale after the axis change", turn("placement:t1", 10)), ("table 5 percent larger", "placements: position, rotation and scale after the axis change", lambda g: g.node("placement:t1").update(scale=[1.05, 1.05, 1.05])),
        ("table mirrored", "placements: position, rotation and scale after the axis change", lambda g: g.node("placement:t1").update(scale=[-1, 1, 1])), ("a placement left out", "placements: position, rotation and scale after the axis change", lambda g: g.node("placement:o1").update(name="stray", extras={})), ("door leaf swung outward", "door leaf door", turn("door:door", 180)), ("door leaf half open", "door leaf door", turn("door:door", -45)), ("no door leaf", "door leaf door", lambda g: g.node("door:door").update(extras={})), ("a coordinate that is not a number", "finite coordinates", lambda g: g.positions("placement:t1", lambda v: v.__setitem__((0, 0), np.nan)))]
    miss = []
    for row in plant:
        name, where, fn = row[:3]
        ck = measured(edited(fn), row[3] if len(row) > 3 else None)
        if where not in bad_names(ck):
            miss.append((name, where, bad_names(ck)))
    for name, where, fn in tampered:
        ck = measured(mini(), fn)
        if where not in bad_names(ck):
            miss.append((name, where, bad_names(ck)))
    check("every planted geometry defect is measured by the check that owns it", not miss, f"{len(plant) + len(tampered)} defects" if not miss else miss[:5])
    ck = measured(edited(place("x", "crate", "hall", [1, 1, 0.03])))
    c = next(c for c in ck.items if c["name"] == "support x (floor)")
    d = next(c for c in measured(edited(lambda m: (place("x", "crate", "hall", [0.6, 0.6, 0])(m), place("y", "crate", "hall", [1.05, 0.63, 0])(m)))).items if c["name"] == "no unintended intersections")
    check("the numbers are right: 30.0 mm of air, 50.0 mm of overlap", c["lowest_gap_mm"] == 30.0 and abs(d["found"][0]["depth_mm"] - 50.0) < 0.2, (c["lowest_gap_mm"], d["found"][0]["depth_mm"]))
    ck = measured(mini(), root(scale=[100, 100, 100]))
    h = next(c for c in ck.items if c["name"].startswith("buildings"))
    check("a wrong unit is named as a scale problem", h["hint"] == "scale is off" and h["scale"] == [100.0, 100.0, 100.0])
    m = edited(setp("terrain", "vertical_exaggeration", to=3.0), setp("terrain", "pads", to=[{"id": "pad", "polygon": [[-1, -1], [5, -1], [5, 4], [-1, 4]], "z": -0.1, "blend_m": 1.0}]), lambda m: (m["placements"].pop(), m["paths"].clear()))
    for t in m["terrain"]["tiles"]:
        t["heights"] = [[round(-0.1 + 0.01 * (i + t["origin"][0]) * (j - 6), 4) for i in range(t["size"][0])] for j in range(14)]
    w, dd = make(m)
    V = np.concatenate([i.T.reshape(-1, 3) for i in readback.load(dd / "world.glb")[0] if i.kind == "terrain_tile"])
    k = np.abs(V[:, :2] - [8, 6]).max(1) < 1e-4
    ck = measure.measure(w, dd / "world.glb")[0]
    check("exaggeration is applied once, before pads, and measured", np.abs(V[k, 2] - 3 * (-0.1 + 0.01 * 8 * 6)).max() < 1e-5 and ck.status == "PASS", bad_names(ck))
    m = edited(setp("terrain", "nodata", to={"policy": "hole"}), setp("terrain", "tiles", 0, "heights", 2, 2, to=None), lambda m: m["paths"].clear())
    ck = measured(m)
    c = next(c for c in ck.items if c["name"] == "terrain tw: nodata")
    check("a nodata hole stays a hole in the file", ck.status == "PASS" and c["posts_with_ground"] == 0 and c["nodata_posts"] == 1)
    ck = measured(edited(lambda m: (m["assets"].append({"id": "s", "representation": "splat", "source": dict(SRC), "file": "splat.ply", "sha256": hashlib.sha256((TMP / "splat.ply").read_bytes()).hexdigest(), "collider": {"kind": "proxy", "asset": "crate"}}), place("x", "s", "hall", [1, 1, 0])(m))))
    check("a splat is unknown to the mesh checks, never passed", ck.status == "UNKNOWN" and [c["name"] for c in ck.items if c["status"] == "UNKNOWN"] == ["x: geometry"])


# ----------------------------------------------------------------------------- walk

def stat(ck, name):
    return next((c for c in ck.items if c["name"] == name), {"status": "missing"})


def test_walk():
    ck, out, sf = walked(mini())
    c = stat(ck, "connection way-in")
    check("control: the small world can be walked", ck.status == "PASS", bad_names(ck))
    check("tightest point of the doorway is its free width", abs(c["tightest_width_m"] - 0.855) < 2e-3 and c["tightest_between"] == "door door" and abs(c["largest_step_m"] - 0.1) < 1e-6, {k: c[k] for k in ("tightest_width_m", "tightest_at", "tightest_between", "largest_step_m")})
    d = lambda **k: lambda m: m["rooms"][0]["openings"][0].update(k)
    noleaf = d(swing="none")
    nopath = lambda m: m["paths"].clear()
    stairs = lambda rise, steps: (lambda m: (m["rooms"][0].update(floor_z=rise, foundation_depth=rise + 0.6), m["assets"].append(proc("st", "stairs", "stairs", width=1.4, rise=rise, run=1.8, steps=steps, material="wood")), place("steps", "st", "world", [1.95, -2.0, -0.1], "terrain", rotation_deg=0, allowed_contacts=["walls"])(m), m["assets"][-1]["procedural"]["params"].update(rise=rise + 0.1), nopath(m)))
    ramp = lambda deg: (lambda m: (m["rooms"][0].update(floor_z=0.6, foundation_depth=1.2), m["assets"].append(proc("rp", "ramp", width=1.4, rise=0.7, run=round(0.7 / math.tan(math.radians(deg)), 4), material="wood")), place("ramp", "rp", "world", [1.95, round(-0.2 - 0.7 / math.tan(math.radians(deg)), 4), -0.1], "terrain", allowed_contacts=["walls"])(m), nopath(m)))
    slope = lambda g: (lambda m: [t.update(heights=[[round(-0.1 + g * min(0, j - 6 + 1), 4)] * t["size"][0] for j in range(14)]) for t in m["terrain"]["tiles"]] and m["placements"].pop() and setp("paths", 0, "from", to=[1.95, -4.5, -0.1 - g * 3.5])(m))
    den = lambda m: (m["rooms"].append({"id": "den", "origin": [4.2, 0], "polygon": [[0, 0], [2.5, 0], [2.5, 3], [0, 3]], "wall_thickness": 0.2, "height": 2.5, "floor_z": 0.0, "foundation_depth": 0.5, "openings": []}), m["rooms"][0]["openings"].__setitem__(1, {"id": "mid", "kind": "opening", "edge": 1, "offset": 1.0, "width": 0.9, "height": 2.05}), m["connections"].append({"id": "to-den", "from": "hall", "to": "den", "via": "mid"}))
    bars = lambda gap: (lambda m: (place("x", "crate", "world", [1.95 - gap / 2 - 0.25, -3, -0.1], "terrain")(m), place("y", "crate", "world", [1.95 + gap / 2 + 0.25, -3, -0.1], "terrain")(m), m["assets"].append(proc("wall", "box", size=[3.0, 0.2, 1.0], material="wood")), place("xw", "wall", "world", [1.95 - gap / 2 - 0.5 - 1.5, -3, -0.1], "terrain", allowed_contacts=["x"])(m), place("yw", "wall", "world", [1.95 + gap / 2 + 0.5 + 1.5, -3, -0.1], "terrain", allowed_contacts=["y"])(m), [m["assets"].append(proc("long", "box", size=[0.2, 6, 1.0], material="wood"))]))
    plant = [("doorway 0.45 m for a 0.5 m agent", "connection way-in", "FAIL", (noleaf, d(width=0.45, offset=1.8))), ("doorway 0.51 m for a 0.5 m agent", "connection way-in", "PASS", (noleaf, d(width=0.51, offset=1.8), nopath)), ("doorway narrowed by its own leaf", "connection way-in", "FAIL", (d(width=0.53, offset=1.8, open_deg=60), nopath)),
             ("doorway 1.60 m high for a 1.75 m agent", "connection way-in", "FAIL", (d(height=1.6),)), ("doorway 1.76 m high", "connection way-in", "PASS", (d(height=1.76),)), ("doorway lower than the connection asks", "connection way-in", "FAIL", (setp("connections", 0, "min_height", to=2.1),)), ("door built shut", "connection way-in", "FAIL", (d(open_deg=0.0),)), ("crate in the doorway", "connection way-in", "FAIL", (place("x", "crate", "world", [1.95, -0.1, 0], "none", reason="test"),)),
             ("sill 0.35 m above the ground", "connection way-in", "FAIL", (lambda m: [t.update(heights=flat(0, t["size"][0], -0.35)) for t in m["terrain"]["tiles"]] and m["placements"].pop() and nopath(m),)), ("sill 0.19 m above the ground", "connection way-in", "PASS", (lambda m: [t.update(heights=flat(0, t["size"][0], -0.19)) for t in m["terrain"]["tiles"]] and m["placements"].pop() and nopath(m),)), ("no ground outside the door", "connection way-in", "FAIL", (lambda m: (m.pop("terrain"), m["placements"].pop(), nopath(m)),)),
             ("crate in the way of the swing", "door swing door", "FAIL", (d(open_deg=20.0), place("x", "crate", "hall", [1.9, 0.75, 0], scale=0.6), nopath)), ("crate beside the swing", "door swing door", "PASS", (place("x", "crate", "hall", [2.95, 0.6, 0]),)), ("door that swings into a side wall", "door swing door", "FAIL", (d(offset=0.02, swing_deg=120.0, open_deg=80.0), nopath)), ("outward door against rising ground", "door swing door", "FAIL", (d(swing="out", open_deg=10.0), lambda m: m["terrain"].update(pads=[{"id": "mound", "polygon": [[1, -2], [3, -2], [3, -0.6], [1, -0.6]], "z": 0.3, "blend_m": 0.1}]), nopath)),
             ("six steps to a floor 0.9 m up", "connection way-in", "PASS", (stairs(0.9, 6),)), ("three steps to a floor 0.9 m up", "connection way-in", "FAIL", (stairs(0.9, 3),)), ("ramp at 25 degrees", "connection way-in", "PASS", (ramp(25),)), ("ramp at 45 degrees", "connection way-in", "FAIL", (ramp(45),)),
             ("second room", "connection to-den", "PASS", (den,)), ("second room behind a crate", "connection to-den", "FAIL", (den, place("x", "crate", "hall", [3.7, 1.45, 0], scale=[1, 2.6, 1]), lambda m: m["placements"].__delitem__(slice(0, 2)))), ("rooms cut off from each other", "all connected rooms reach each other", "FAIL", (den, lambda m: (m["assets"].append(proc("wall", "box", size=[0.2, 2.98, 1.0], material="wood")), place("x", "wall", "hall", [3.0, 1.5, 0])(m), m["placements"].__delitem__(slice(0, 2))))), ("room nobody declares a way into", "room den: way in", "UNKNOWN", (den, lambda m: m["connections"].pop())),
             ("room filled to the walls", "room hall: standing room", "FAIL", (lambda m: (m["assets"].append(proc("big", "box", size=[3.9, 2.9, 1.2], material="wood")), m["placements"].__delitem__(slice(0, 3)), place("x", "big", "hall", [2, 1.5, 0])(m)), d(swing="out"))),
             ("path on 18 degrees of slope, 20 allowed", "path walkway", "PASS", (slope(math.tan(math.radians(18))),)), ("path on 24 degrees of slope, 20 allowed", "path walkway", "FAIL", (slope(math.tan(math.radians(24))),)), ("path over a nodata hole", "path walkway: as drawn", "FAIL", (setp("terrain", "nodata", to={"policy": "hole"}), setp("terrain", "tiles", 1, "heights", 3, 1, to=None))),
             ("0.63 m between two crates, 0.6 needed", "path walkway: as drawn", "PASS", (bars(0.63), setp("paths", 0, "through", to=[]))), ("0.40 m between two crates, 0.6 needed", "path walkway: as drawn", "FAIL", (bars(0.40),)), ("drawn course through a crate", "path walkway: as drawn", "FAIL", (place("x", "crate", "world", [1.95, -3, -0.1], "terrain"),)), ("path with a longer way round", "path walkway", "PASS", (place("x", "crate", "world", [1.95, -3, -0.1], "terrain"),)), ("path from outside the ground", "path walkway", "FAIL", (setp("paths", 0, "from", to=[40, 40, 0]),)),
             ("splat with no proxy", "collision geometry", "UNKNOWN", (lambda m: (m["assets"].append({"id": "s", "representation": "splat", "source": dict(SRC), "file": "splat.ply", "sha256": hashlib.sha256((TMP / "splat.ply").read_bytes()).hexdigest()}), place("x", "s", "hall", [1, 1, 0], collides=True)(m)) and m["assets"][-1].update(collider={"kind": "box"}, bounds_m={"min": [0, 0, 0], "max": [0, 0, 0]}) or m["assets"][-1].update(collider={"kind": "proxy", "asset": "ext"}) or m["assets"].append({"id": "ext", "representation": "mesh", "source": dict(SRC)}),))]
    miss, info = [], {}
    for name, where, want, fns in plant:
        try:
            ck, out, _ = walked(edited(*fns))
        except Exception as e:  # noqa: BLE001
            miss.append((name, f"{type(e).__name__}: {e}"))
            continue
        c = stat(ck, where)
        info[name] = c
        if c["status"] != want:
            miss.append((name, where, want, c["status"], c.get("reason")))
    n_bad = sum(p[2] != "PASS" for p in plant)
    check("every planted walking defect is found, and the close calls pass", not miss, f"{n_bad} defects, {len(plant) - n_bad} close calls" if not miss else miss[:5])
    for k in ("doorway 0.45 m for a 0.5 m agent", "sill 0.35 m above the ground", "crate in the way of the swing", "ramp at 45 degrees", "three steps to a floor 0.9 m up"):
        print("      ", k, "->", info.get(k, {}).get("reason"))
    c = info["0.63 m between two crates, 0.6 needed"]
    check("the gap between two crates is measured exactly", abs(c["narrowest_m"] - 0.63) < 2e-3, f"{c['narrowest_m']} m for 0.63 m")
    c = info["six steps to a floor 0.9 m up"]
    check("the stair riser is measured", abs(c["largest_step_m"] - 1.0 / 6) < 1e-3, f"{c['largest_step_m']} m for {1 / 6:.4f} m")
    # proxy colliders: a splat with a box in the doorway blocks it, though the splat itself has no triangles
    m = edited(lambda m: (m["assets"].append({"id": "s", "representation": "splat", "source": dict(SRC), "file": "splat.ply", "sha256": hashlib.sha256((TMP / "splat.ply").read_bytes()).hexdigest(), "collider": {"kind": "proxy", "asset": "crate"}}), place("x", "s", "world", [1.95, -0.1, 0], "none", reason="test")(m)))
    ck, _, _ = walked(m)
    check("a proxy collider blocks where its splat cannot", stat(ck, "connection way-in")["status"] == "FAIL")
    m = edited(place("x", "crate", "world", [1.95, -0.1, 0], "none", reason="test", collides=False))
    check("what is declared not to collide does not block", stat(walked(m)[0], "connection way-in")["status"] == "PASS")
    ck, out, _ = walked(mini(), agent={"radius_m": 0.45})
    check("a wider agent is refused the same door", stat(ck, "connection way-in")["status"] == "FAIL" and out["agent"]["radius_m"] == 0.45)
    ck, _, _ = walked(mini(), cell=0.2)
    check("cells too coarse for the agent give no verdict", ck.status == "UNKNOWN")


# ----------------------------------------------------------------------------- whole runs

def cli(*a):
    r = subprocess.run([sys.executable, str(HERE / "worldkit.py"), *map(str, a)], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def test_cli():
    (TMP / "ok.json").write_text(json.dumps(mini()), encoding="utf-8")
    (TMP / "bad.json").write_text(json.dumps(edited(setp("rights", "license", to="unknown"))), encoding="utf-8")
    (TMP / "unk.json").write_text(json.dumps(edited(setp("assets", 0, "procedural", "generator", to="elsewhere"))), encoding="utf-8")
    (TMP / "junk.json").write_text("{", encoding="utf-8")
    (TMP / "text.glb").write_text("not a glb", encoding="utf-8")
    (TMP / "brk").mkdir(exist_ok=True)
    (TMP / "brk/world.glb").write_bytes(b"glTFjunk")
    rc = [cli("check", TMP / "ok.json", "--out", TMP / "cli")[0], cli("validate", TMP / "bad.json")[0], cli("build", TMP / "bad.json", "--out", TMP / "x")[0], cli("validate", TMP / "unk.json")[0], cli("check", TMP / "unk.json", "--out", TMP / "cli2")[0], cli("validate", TMP / "junk.json")[0], cli("validate", TMP / "none.json")[0], cli("frobnicate")[0], cli("measure", TMP / "ok.json", "--build", TMP / "brk")[0]]
    check("exit codes: pass 0, fail 1, unknown 2, bad input 3", rc == [0, 1, 1, 2, 2, 3, 3, 3, 3], rc)
    r = json.loads((TMP / "cli/report.json").read_text(encoding="utf-8"))
    check("the report binds manifest and file hashes and leaves looking to a person", r["status"] == "PASS" and r["manifest_sha256"] == hashlib.sha256((TMP / "ok.json").read_bytes()).hexdigest() and r["build"]["glb"]["sha256"] == hashlib.sha256((TMP / "cli/world.glb").read_bytes()).hexdigest() and r["visual_review"] == "pending")
    c, o = cli("check", EXAMPLE, "--out", TMP / "ex")
    check("the template manifest passes all four stages", c == 0, o.strip().splitlines()[-1])


def test_cove():
    before = (HERE / "examples/cove/world.json").read_bytes()
    r = subprocess.run([sys.executable, str(HERE / "examples/cove/make.py")], capture_output=True, text=True)
    check("the cove script writes the committed files again", r.returncode == 0 and (HERE / "examples/cove/world.json").read_bytes() == before, r.stderr[-200:])
    c, o = cli("check", COVE, "--out", TMP / "cove")
    check("the cove passes all four stages", c == 0, o.strip().splitlines()[-1])
    rep = json.loads((TMP / "cove/report.json").read_text(encoding="utf-8"))
    (OUT / "cove_report.json").write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8", newline="\n")
    shutil.copy(TMP / "cove/walk.png", OUT / "cove_walk.png")
    node = shutil.which("node")
    r = subprocess.run([node, str(HERE / "render.mjs"), str(TMP / "cove"), "--out", str(TMP / "shots"), "--cameras", "hero", "--size", "1600x1000"], capture_output=True, text=True, timeout=600) if node else None
    if r is None or r.returncode:
        check("Three.js loads the cove", False, (r.stderr if r else "no node")[-300:])
        return
    shot = json.loads((TMP / "shots/render.json").read_text(encoding="utf-8"))
    # a third reader: every placement's world matrix as Three.js sees it, against the manifest's own numbers
    m = json.loads(COVE.read_text(encoding="utf-8"))
    pos = {p["id"]: p for p in m["placements"]}
    rooms = {r["id"]: [*r["origin"], next(lv["elevation"] for lv in m["levels"] if lv["id"] == r["level"])] for r in m["rooms"]}
    worst, n = 0.0, 0
    for nd in shot["nodes"]:
        if nd["kind"] != "placement":
            continue
        p = pos[nd["id"]]
        if p["parent"] in pos:
            continue
        o = np.array(rooms.get(p["parent"], [0, 0, 0])) + p["position"]
        got = np.array([nd["m"][12], -nd["m"][14], nd["m"][13]])
        k = 2 if p.get("snap") else 3
        worst, n = max(worst, np.abs(got - o)[:k].max()), n + 1
    check("Three.js places everything where the manifest says", n > 30 and worst < 1e-5, f"{n} placements, worst {worst:.1e} m; {shot['shots'][0]['info']['triangles']} triangles, {shot['shots'][0]['info']['calls']} calls")
    from PIL import Image
    im = Image.open(TMP / "shots/hero.png").convert("RGB")
    a = np.asarray(im).astype(int)
    check("the picture is not blank", len(np.unique(a.reshape(-1, 3), axis=0)) > 2000 and a.std() > 20, f"{len(np.unique(a.reshape(-1, 3), axis=0))} colors")
    im.save(OUT / "cove_three.png", optimize=True)


def main():
    OUT.mkdir(exist_ok=True)
    shutil.rmtree(TMP, ignore_errors=True)
    TMP.mkdir(parents=True)
    (TMP / "splat.ply").write_bytes(b"ply\nformat binary_little_endian 1.0\nelement vertex 1\n" + b"".join(b"property float " + p + b"\n" for p in (b"x", b"y", b"z", b"f_dc_0", b"f_dc_1", b"f_dc_2", b"opacity", b"scale_0", b"scale_1", b"scale_2", b"rot_0", b"rot_1", b"rot_2", b"rot_3")) + b"end_header\n" + b"\0" * 56)
    only = sys.argv[1:]
    for t in (test_schema, test_validate, test_upgrade, test_shells, test_glb, test_measure_clean, test_measure_planted, test_walk, test_cli, test_cove):
        if only and t.__name__ not in only:
            continue
        t1 = time.time()
        try:
            t()
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            check(f"{t.__name__} ran to the end", False, f"{type(e).__name__}: {e}")
        print(f"      {t.__name__}: {time.time() - t1:.0f} s", flush=True)
    shutil.rmtree(TMP, ignore_errors=True)
    ok = all(c["pass"] for c in checks)
    if not only:
        (OUT / "result.json").write_text(json.dumps({"pass": ok, "seconds": round(time.time() - T0, 1), "checks": checks}, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{sum(c['pass'] for c in checks)}/{len(checks)} checks passed")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

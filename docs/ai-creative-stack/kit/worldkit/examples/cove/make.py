#!/usr/bin/env python3
"""Writes the cove example: world.json and its two terrain tiles. Same script, same bytes."""
import hashlib
import json
import math
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "terrainkit"))
from tk.terrain import gradient_noise, smooth  # noqa: E402

SEED = 12
X0, Y0, X1, Y1, SP = -11.0, -9.0, 13.0, 9.0, 0.5


def ground(x, y):
    """A headland: high ground to the northwest, a shelf for the house, a beach and water to the southeast."""
    d = (x - 5.2) * 0.80 - (y + 0.5) * 0.50 + 0.9 * np.sin(y * 0.35 + 0.6)      # signed distance from the shore, positive at sea
    z = np.where(d < 0, 1.3 * smooth(-0.4, 6.0, -d), -0.95 * smooth(0.0, 4.5, d))
    z = z + 2.3 * np.exp(-((x + 9.0) ** 2 / 40 + (y - 8.5) ** 2 / 20))
    z = z + 0.7 * np.exp(-((x + 8.5) ** 2 / 18 + (y + 8.5) ** 2 / 14))
    land = smooth(0.4, 3.0, -d)
    return z + land * (0.16 * gradient_noise(x / 2.3, y / 2.3, SEED) + 0.05 * gradient_noise(x / 0.9, y / 0.9, SEED + 1))


def tile(tid, x0, x1):
    nx, ny = int(round((x1 - x0) / SP)) + 1, int(round((Y1 - Y0) / SP)) + 1
    X, Y = np.meshgrid(x0 + np.arange(nx) * SP, Y0 + np.arange(ny) * SP)
    z = np.round(ground(X, Y), 4).astype(np.float32)
    f = HERE / "terrain" / f"{tid}.npy"
    f.parent.mkdir(exist_ok=True)
    np.save(f, z)
    return {"id": tid, "origin": [x0, Y0], "spacing": [SP, SP], "size": [nx, ny], "row_order": "south_first", "samples": {"file": f"terrain/{tid}.npy", "sha256": hashlib.sha256(f.read_bytes()).hexdigest(), "format": "npy"}}


ORIG = {"kind": "procedural", "name": "worldkit generator", "license": "original, same license as the catalogue", "redistribution": True}


def asset(i, gen, params, role="prop", collider="mesh", seed=1):
    return {"id": f"a.{i}", "representation": "procedural", "role": role, "source": ORIG, "procedural": {"generator": gen, "params": params, "seed": seed}, "collider": {"kind": collider}}


def put(i, a, parent, pos, rot=0, support="floor", **k):
    return {"id": i, "asset": f"a.{a}", "parent": parent, "position": [float(v) for v in pos], "rotation_deg": rot, "support": support, **k}


def on_ground(i, a, x, y, rot=0, scale=1.0, embed=0.08, **k):
    return put(i, a, "world", [x, y, 0.0], rot, "terrain", scale=scale, snap=True, embed_m=embed, **k)


def main():
    Z = 1.36                                          # house floor
    voxel = [[x, y, z, 0 if z < 3 else 1] for z in range(5) for x in range(3) for y in range(3) if not (z == 4 and (x, y) != (1, 1)) and not (z == 3 and (x - 1) ** 2 + (y - 1) ** 2 > 1)]
    m = {
        "schema_version": "1.0", "world_id": "cove-cottage", "title": "The cove cottage", "units": "m", "axes": "ENU",
        "target": {"runtime": "three.js", "axes": "Y-up", "transform": "(x,y,z)->(east,up,-north)"}, "origin": {"kind": "fictional", "note": "An invented cove. Local frame only; sea level is z = 0."}, "seed": SEED,
        "palette": {"cream": "#f5eee2", "clay": "#cc8468", "oak": "#cbab82", "walnut": "#9c765c", "teal": "#3f7f83", "mustard": "#dba63f", "linen": "#efe3cf", "grass": "#a6ae82", "rock": "#b4a794", "sand": "#ecdcb6", "leaf": "#7f9b69", "pine": "#62866f",
                    "sea": "#8fbcc0", "slate": "#5b6770", "rose": "#c98a8a", "trim": "#fbf7ee", "door": "#3f7f83", "sky": "#eef0ea", "glow": "#ffdf9e"},
        "materials": {k: {"color": c, "roughness": r} for k, c, r in (("cream", "cream", 0.92), ("clay", "clay", 0.85), ("oak", "oak", 0.6), ("walnut", "walnut", 0.6), ("teal", "teal", 0.7), ("mustard", "mustard", 0.85), ("linen", "linen", 0.95), ("grass", "grass", 1.0), ("rock", "rock", 0.95),
                      ("sand", "sand", 1.0), ("leaf", "leaf", 0.95), ("pine", "pine", 0.95), ("slate", "slate", 0.9), ("rose", "rose", 0.95), ("stone", "rock", 0.9))},
        "agent": {"radius_m": 0.25, "height_m": 1.75, "max_step_m": 0.2, "max_slope_deg": 35},
        "levels": [{"id": "house", "elevation": Z}],
        "rooms": [
            {"id": "living", "name": "Living room", "level": "house", "origin": [-5.4, -2.2], "polygon": [[0, 0], [4.4, 0], [4.4, 2.6], [3.2, 3.8], [0, 3.8]], "wall_thickness": 0.18, "height": 2.35, "floor_thickness": 0.12, "foundation_depth": 0.9, "materials": {"floor": "oak", "wall": "cream", "exterior": "cream"},
             "openings": [{"id": "front-door", "kind": "door", "edge": 1, "offset": 0.75, "width": 1.0, "height": 2.05, "hinge": "end", "swing": "in", "swing_deg": 95, "open_deg": 88, "min_clear_width": 0.85, "min_clear_height": 2.0},
                          {"id": "south-window", "kind": "window", "edge": 0, "offset": 1.35, "width": 1.7, "height": 1.15, "sill": 0.85}, {"id": "bay-window", "kind": "window", "edge": 2, "offset": 0.45, "width": 0.8, "height": 1.15, "sill": 0.85}]},
            {"id": "bedroom", "name": "Bedroom", "level": "house", "origin": [-8.53, -2.2], "width": 2.95, "depth": 3.8, "wall_thickness": 0.18, "height": 2.35, "floor_thickness": 0.12, "foundation_depth": 0.9, "materials": {"floor": "walnut", "wall": "linen", "exterior": "cream"},
             "openings": [{"id": "inner-door", "kind": "door", "wall": "east", "offset": 1.2, "width": 0.9, "height": 2.05, "hinge": "end", "swing": "in", "swing_deg": 90, "open_deg": 86, "min_clear_width": 0.8}, {"id": "west-window", "kind": "window", "wall": "west", "offset": 0.95, "width": 1.2, "height": 1.15, "sill": 0.85}]}],
        "connections": [{"id": "living-outside", "from": "living", "to": "outside", "via": "front-door", "min_width": 0.85, "min_height": 2.0}, {"id": "living-bedroom", "from": "living", "to": "bedroom", "via": "inner-door", "min_width": 0.8}],
        "terrain": {"id": "headland", "representation": "heightfield", "tiles": [tile("west", X0, 1.0), tile("east", 1.0, X1)], "seams": [{"a": "west", "b": "east", "a_edge": "east", "b_edge": "west", "tolerance_m": 0.001}], "nodata": {"policy": "fail", "value": None}, "vertical_exaggeration": 1.0,
                    "pads": [{"id": "house-pad", "polygon": [[-9.1, -2.8], [-0.3, -2.8], [-0.3, 2.0], [-9.1, 2.0]], "z": 1.26, "blend_m": 3.0, "reason": "level ground around the cottage"}],
                    "materials": {"ground": "grass", "steep": "rock", "path": "sand"}, "skirt_m": 0.7, "source": {"kind": "procedural", "name": "examples/cove/make.py", "license": "original, same license as the catalogue", "redistribution": True}},
        "assets": [
            asset("table", "table", {"size": [1.25, 0.75, 0.74], "material": "walnut"}), asset("chair", "chair", {"size": [0.42, 0.44, 0.86], "material": "teal"}), asset("sofa", "sofa", {"size": [1.6, 0.78, 0.72], "cloth": "mustard", "accent": "linen", "trim": "walnut"}),
            asset("shelf", "shelf", {"size": [1.0, 0.28, 1.5], "shelves": 4, "material": "walnut", "accent": "clay", "cloth": "teal"}, seed=4), asset("rug", "rug", {"size": [2.0, 1.4], "cloth": "rose"}), asset("bed", "bed", {"size": [1.15, 2.0, 0.46], "material": "walnut", "cloth": "linen", "accent": "teal"}),
            asset("lamp", "lamp", {"height": 1.45, "radius": 0.17, "material": "slate", "shade": "linen"}), asset("stool", "cylinder", {"radius": 0.2, "height": 0.42, "material": "oak"}), asset("plant", "plant", {"height": 0.75, "radius": 0.15, "pot": "clay", "leaves": "leaf"}), asset("books", "books", {"length": 0.36, "material": "clay", "accent": "teal", "cloth": "mustard"}, seed=3),
            asset("picture", "picture", {"size": [0.7, 0.5], "frame": "walnut", "canvas": "teal"}), asset("crate", "crate", {"size": [0.5, 0.42, 0.38], "material": "oak", "trim": "walnut"}), asset("bench", "bench", {"size": [1.3, 0.38, 0.45], "material": "walnut"}), asset("fence", "fence", {"length": 2.4, "height": 0.75, "material": "cream"}),
            asset("lantern", "lantern", {"height": 1.0, "material": "slate", "glass": "mustard"}), asset("tree", "tree", {"height": 3.6, "crown_radius": 1.25, "trunk": "walnut", "leaves": "leaf", "blobs": 5}, "vegetation", seed=8), asset("tree-b", "tree", {"height": 2.9, "crown_radius": 1.0, "trunk": "walnut", "leaves": "leaf"}, "vegetation", seed=5),
            asset("pine", "conifer", {"height": 4.2, "radius": 1.0, "trunk": "walnut", "leaves": "pine", "tiers": 5}, "vegetation", seed=2), asset("bush", "bush", {"radius": 0.45, "leaves": "leaf"}, "vegetation", seed=6), asset("rock", "rock", {"size": [1.1, 0.8, 0.6], "material": "stone", "subdivide": 2}, seed=9),
            asset("jetty", "table", {"size": [1.3, 4.4, 1.3], "top_thickness": 0.09, "leg": 0.14, "material": "oak"}, "architecture"), asset("sea", "box", {"size": [23.98, 17.98, 0.94], "material": "sea"}, "backdrop", "none"),
            {"id": "a.buoy", "representation": "voxel", "role": "prop", "source": {"kind": "original", "name": "cove example", "license": "original, same license as the catalogue", "redistribution": True}, "voxel": {"spacing_m": 0.12, "palette": ["clay", "trim"], "cells": voxel}, "pivot": "base_center", "collider": {"kind": "box"}}],
        "placements": [
            put("dining-table", "table", "living", [1.15, 3.05, 0]), put("chair-a", "chair", "living", [0.85, 2.42, 0], 180, clearance_m=0.01, allowed_contacts=["dining-table"]), put("chair-b", "chair", "living", [1.95, 3.0, 0], -90, allowed_contacts=["dining-table"]),
            put("rug", "rug", "living", [2.3, 1.15, 0], 0, allowed_contacts=["stool"]), put("sofa", "sofa", "living", [2.3, 0.42, 0], 180, allowed_contacts=["rug"]), put("stool", "stool", "rug", [0.1, 0.3, 0.008], 0, "surface"), put("stool-books", "books", "stool", [0, 0, 0.42], 20, "surface"),
            put("book-shelf", "shelf", "living", [2.6, 3.66, 0], 0), put("floor-lamp", "lamp", "living", [3.4, 0.35, 0]), put("plant", "plant", "living", [4.1, 2.33, 0]), put("picture", "picture", "living", [1.1, 3.8, 1.55], 0, "wall"), put("table-plant", "plant", "dining-table", [-0.35, 0.05, 0.74], 0, "surface", scale=0.5),
            put("bed", "bed", "bedroom", [0.68, 2.72, 0], 0), put("bed-stool", "stool", "bedroom", [1.55, 3.5, 0]), put("bed-lamp", "lamp", "bed-stool", [0, 0, 0.42], 0, "surface", scale=0.42), put("bed-rug", "rug", "bedroom", [1.6, 0.75, 0], 0, scale=[0.8, 0.7, 1.0]), put("crate-in", "crate", "bedroom", [0.4, 0.35, 0], 8),
            on_ground("tree-1", "tree", -9.6, 4.6, 0, 1.0, 0.2), on_ground("tree-2", "tree-b", 1.5, 4.6, 80, 1.0, 0.15), on_ground("tree-3", "tree-b", -8.6, -5.4, 200, 1.15, 0.15), on_ground("pine-1", "pine", -6.6, 6.6, 0, 1.0, 0.2), on_ground("pine-2", "pine", -4.3, 5.4, 60, 0.78, 0.16), on_ground("pine-3", "pine", -9.2, 7.4, 120, 1.12, 0.25),
            on_ground("pine-4", "pine", -1.6, 7.3, 30, 0.9, 0.2), on_ground("bush-1", "bush", -0.35, 2.4, 0, 1.0, 0.1), on_ground("bush-2", "bush", -6.4, -3.1, 50, 0.9, 0.1), on_ground("bush-3", "bush", -3.0, -3.0, 110, 0.75, 0.1), on_ground("bush-4", "bush", 3.2, 6.6, 110, 1.2, 0.12),
            on_ground("rock-1", "rock", 6.6, 4.0, 20, 1.0, 0.25), on_ground("rock-2", "rock", 7.6, 4.7, 100, 0.55, 0.15), on_ground("rock-3", "rock", -1.2, -7.6, 60, 1.2, 0.3), on_ground("rock-4", "rock", 4.9, 5.8, 10, 0.7, 0.2), on_ground("rock-5", "rock", -10.0, -7.3, 130, 0.8, 0.25),
            on_ground("bench", "bench", -2.6, -3.75, 0, 1.0, 0.06), on_ground("lantern-1", "lantern", 1.25, 0.2, 0, 1.0, 0.08), on_ground("lantern-2", "lantern", 2.6, -2.9, 0, 1.0, 0.08), on_ground("planter-1", "plant", -0.5, -1.8, 0, 1.15, 0.05), on_ground("planter-2", "plant", -0.5, -0.1, 90, 1.15, 0.05), on_ground("crate-out", "crate", -9.15, -0.4, 14, 1.0, 0.06),
            on_ground("bush-5", "bush", -9.6, 1.4, 20, 1.0, 0.1), on_ground("bush-6", "bush", -7.3, 2.6, 80, 0.8, 0.1), on_ground("rock-6", "rock", 2.4, -4.9, 40, 0.6, 0.15), on_ground("rock-7", "rock", 1.5, -5.5, 160, 0.9, 0.22), on_ground("rock-8", "rock", 3.4, 1.9, 70, 0.5, 0.12),
            on_ground("fence-1", "fence", -7.9, -4.15, 0, 1.0, 0.16), on_ground("fence-2", "fence", -5.45, -4.15, 0, 1.0, 0.16),
            put("jetty", "jetty", "world", [6.0, -4.6, -1.13], 58, "terrain", embed_m=1.25, allowed_contacts=["sea"]), put("jetty-crate", "crate", "jetty", [-0.3, -1.7, 1.3], 12, "surface"), put("buoy", "buoy", "world", [9.3, 0.4, -0.18], 0, "none", reason="floats in the sea", allowed_contacts=["sea"]),
            put("sea", "sea", "world", [1.0, 0.0, -0.94], 0, "none", reason="the water surface at z = 0", collides=False)],
        "paths": [{"id": "shore-path", "from": [5.2, -4.1, 0.17], "to": "living", "width": 0.8, "max_slope_deg": 32, "max_step": 0.2, "points": [[3.9, -3.2], [3.2, -2.3], [2.2, -1.0], [0.9, -0.55], [-0.75, -0.95]], "through": ["living-outside"]},
                  {"id": "jetty-walk", "from": "jetty-crate", "to": [1.5, -0.8, 1.2], "width": 0.5, "max_slope_deg": 35, "max_step": 0.2}, {"id": "to-bed", "from": "dining-table", "to": "bedroom", "width": 0.5, "max_slope_deg": 5, "max_step": 0.05, "through": ["living-bedroom"]}],
        "cameras": [{"id": "hero", "kind": "perspective", "position": [20.5, -27.5, 18.5], "target": [0.9, -0.1, -0.2], "fov_deg": 34, "size": [1600, 1000], "use": "cinematic", "orbit": {"center": [0.9, 0.2, -0.1], "radius": 34.0, "height": 18.5, "frames": 180, "start_deg": -53, "sweep_deg": 360}},
                    {"id": "doorway", "kind": "perspective", "position": [4.6, -3.0, 2.6], "target": [-3.0, -0.2, 2.3], "fov_deg": 44, "size": [1280, 720], "use": "inspection"}, {"id": "plan", "kind": "orthographic", "position": [1.0, 0.0, 30.0], "target": [1.0, 0.0, 0.0], "height_m": 20.0, "size": [1200, 900], "use": "inspection"}],
        "lights": [{"id": "sun", "kind": "sun", "direction": [-0.48, 0.62, -0.8], "color": "#fff4e2", "intensity": 2.6, "casts_shadow": True}, {"id": "sky", "kind": "sky", "color": "#dbe7ee", "ground_color": "#c7b79a", "intensity": 1.7}],
        "budgets": {"triangles": 60000, "draw_calls": 160, "materials": 40, "nodes": 120, "glb_bytes": 1500000, "texture_bytes": 700000},
        "rights": {"license": "original, same license as the catalogue", "redistribution": True, "attribution": [], "private_data": False, "notes": "Everything here is generated by worldkit and this script."}}
    m["materials"]["sea"] = {"color": "sea", "roughness": 0.25, "opacity": 0.72}
    s = json.dumps(m, indent=1)
    s = re.sub(r"\[\s+((?:-?[\d.eE+]+)(?:,\s+-?[\d.eE+]+)*)\s+\]", lambda q: "[" + re.sub(r"\s+", " ", q.group(1)) + "]", s)
    (HERE / "world.json").write_text(s + "\n", encoding="utf-8", newline="\n")
    assert math.isfinite(Z)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Run the V16 package's own world_gate.py and worldkit on one list of planted defects, fixed before either was run.

  python crosscheck.py --starter path/to/examples/v16-world-contract

Part A: defects the package format can hold. Both tools get the same file (worldkit through its upgrade command).
Part B: defects the V16 text asks to check that the package format has no field for. The starter cannot see them by design;
they are listed apart so the score of part A stays fair.
Writes out/crosscheck.json.
"""
import argparse
import copy
import importlib.util
import json
import math
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def module(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def put(*path, to):
    def f(m):
        x = m
        for k in path[:-1]:
            x = x[k]
        x[path[-1]] = to
    return f


PART_A = [
    ("opening wider than its wall", put("rooms", 0, "openings", 0, "width", to=10)), ("opening taller than the room", put("rooms", 0, "openings", 0, "height", to=3.0)), ("negative offset", put("rooms", 0, "openings", 0, "offset", to=-0.2)), ("opening on a wall called up", put("rooms", 0, "openings", 0, "wall", to="up")), ("two openings overlap", lambda m: m["rooms"][0]["openings"].append({"id": "door-2", "wall": "south", "offset": 1.5, "width": 0.9, "height": 2.1})), ("opening leaves no wall at the corner", put("rooms", 0, "openings", 0, "offset", to=0)),
    ("room width below zero", put("rooms", 0, "width", to=-4)), ("room height is infinite", put("rooms", 0, "height", to=math.inf)), ("room width is true", put("rooms", 0, "width", to=True)), ("asset in an unknown room", put("assets", 0, "room", to="missing")), ("asset pivot outside the room", put("assets", 0, "position", 0, to=9)), ("asset pivot above the room", put("assets", 0, "position", 2, to=3)), ("asset position is not a number", put("assets", 0, "position", 1, to=math.nan)), ("asset position has two numbers", put("assets", 0, "position", to=[1, 1])),
    ("asset id equals room id", put("assets", 0, "id", to="room-1")), ("two openings share an id", lambda m: m["rooms"][0]["openings"].append({"id": "door-1", "wall": "north", "offset": 1.5, "width": 0.9, "height": 2.1})), ("unknown representation", put("assets", 0, "representation", to="cloud")), ("asset without a position", lambda m: m["assets"][0].pop("position")), ("wrong axes", put("axes", to="NED")), ("wrong units", put("units", to="cm")), ("no units at all", lambda m: m.pop("units")), ("unknown extra key (a typo)", lambda m: m["rooms"][0].update(heigth=2.8)),
    ("seam heights 2 m apart", put("terrain_tiles", 1, "west", 1, to=3)), ("seam 5 mm apart, 1 mm allowed", put("terrain_tiles", 1, "west", 1, to=1.005)), ("seam sample counts differ", put("terrain_tiles", 1, "west", to=[0, 1])), ("seam of a tile with itself", put("seams", 0, "b", to="a")), ("seam to an unknown tile", put("seams", 0, "b", to="zz")), ("negative seam tolerance", put("seams", 0, "tolerance_m", to=-1)), ("edge sample is not a number", put("terrain_tiles", 0, "east", 0, to=math.nan)), ("empty edge", put("terrain_tiles", 0, "east", to=[]))]


def part_b(t):
    """(name, stage, builder) using the test module's small world. Stage says which command must fail."""
    p, pl, ed = t.setp, t.place, t.edited
    root = lambda **k: (lambda g: g.node("world:mini").update(k))

    def post(v):
        k = (abs(v[:, 0] - 1) < 1e-4) & (abs(v[:, 2] - 2) < 1e-4)
        v[k, 1] += 0.02

    def thin(v):
        v[v[:, 2] < -3.15, 2] += 0.05
    geo = {"kind": "geographic", "crs": "EPSG:4326", "lat": 47.0, "lon": 8.0, "height": 400, "horizontal_datum": "WGS84", "vertical_datum": "EGM96", "local_crs": {"kind": "enu_tangent"}}
    V, M, W = "validate", "measure", "walk"
    d = lambda **k: lambda m: m["rooms"][0]["openings"][0].update(k)
    return [
        ("prop floats 3 cm", M, ed(pl("x", "crate", "hall", [1, 1, 0.03])), None), ("prop sinks 20 cm into the ground", M, ed(pl("x", "crate", "world", [7, 3, -0.3], "terrain")), None), ("two props overlap", M, ed(pl("x", "crate", "hall", [0.6, 0.6, 0]), pl("y", "crate", "hall", [0.9, 0.8, 0], rotation_deg=20)), None), ("prop stands in the wall", M, ed(pl("x", "crate", "hall", [0.15, 1.5, 0])), None),
        ("ground comes through the floor", M, ed(lambda m: [q.update(heights=t.flat(0, q["size"][0], 0.05)) for q in m["terrain"]["tiles"]] and m["placements"].pop() and m["paths"].clear()), None), ("house hangs above the ground", M, ed(lambda m: [q.update(heights=t.flat(0, q["size"][0], -0.8)) for q in m["terrain"]["tiles"]] and m["placements"].pop() and m["paths"].clear()), None),
        ("built file mirrored", M, t.mini(), root(scale=[-1, 1, 1])), ("built file in centimeters", M, t.mini(), root(scale=[100, 100, 100])), ("built file Z-up", M, t.mini(), root(rotation=[math.sqrt(0.5), 0, 0, math.sqrt(0.5)])), ("built wall 5 cm thinner than declared", M, t.mini(), lambda g: g.positions("exterior:hall", thin)), ("crack between built terrain tiles", M, t.mini(), lambda g: g.positions("terrain:te", post)), ("over budget", M, ed(lambda m: m.update(budgets={"triangles": 100})), None),
        ("doorway too narrow once the leaf is open", M, ed(d(min_clear_width=0.88)), None), ("door swing blocked", W, ed(d(open_deg=20.0), pl("x", "crate", "hall", [1.9, 0.75, 0], scale=0.6), lambda m: m["paths"].clear()), None), ("step at the door too high", W, ed(lambda m: [q.update(heights=t.flat(0, q["size"][0], -0.35)) for q in m["terrain"]["tiles"]] and m["placements"].pop() and m["paths"].clear()), None), ("doorway blocked by a prop", W, ed(pl("x", "crate", "world", [1.95, -0.1, 0], "none", reason="test")), None), ("path steeper than allowed", W, ed(lambda m: [q.update(heights=[[round(-0.1 + 0.45 * min(0, j - 5), 4)] * q["size"][0] for j in range(14)]) for q in m["terrain"]["tiles"]] and m["placements"].pop() and p("paths", 0, "from", to=[1.95, -4.5, -1.67])(m)), None), ("doorway too low", W, ed(d(height=1.6)), None),
        ("splat offered as a collision mesh", V, ed(lambda m: m["assets"].append({"id": "s", "representation": "splat", "source": dict(t.SRC), "collider": {"kind": "mesh"}})), None), ("mesh offered as the semantic building", V, ed(lambda m: m["assets"].append({"id": "s", "representation": "mesh", "role": "building", "source": dict(t.SRC)})), None), ("voxel model without grid spacing", V, ed(lambda m: m["assets"].append({"id": "v", "representation": "voxel", "source": dict(t.SRC)})), None), ("solid without units", V, ed(lambda m: m["assets"].append({"id": "v", "representation": "solid", "source": dict(t.SRC)})), None),
        ("asset without a license", V, ed(p("assets", 0, "source", "license", to="unknown")), None), ("elevation data without attribution", V, ed(lambda m: (m.update(origin=geo), m["terrain"].update(source={"kind": "dem", "name": "x", "license": "CC-BY-4.0"}))), None), ("terrain spacing in degrees", V, ed(lambda m: (m.update(origin=geo), m["terrain"].update(source={"kind": "dem", "name": "x", "license": "CC-BY-4.0", "attribution": "a"}), m["rights"].update(attribution=["a"]), m["terrain"].update(tiles=[{**m["terrain"]["tiles"][0], "spacing": [0.0003, 0.0003]}], seams=[]))), None),
        ("nodata posts with no policy to cover them", V, ed(p("terrain", "tiles", 0, "heights", 2, 2, to=None)), None), ("seam tiles apart in plan", V, ed(p("terrain", "tiles", 1, "origin", to=[1.5, -6])), None), ("asset file does not match its hash", V, ed(lambda m: m["assets"].append({"id": "g", "representation": "mesh", "source": dict(t.SRC), "file": "tri.obj", "sha256": "0" * 64, "units": "m"})), None)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--starter", required=True)
    a = ap.parse_args()
    gate = module("world_gate", Path(a.starter) / "world_gate.py")
    fixture = json.loads((Path(a.starter) / "fixture.json").read_text(encoding="utf-8"))
    t = module("worldkit_test", HERE / "test.py")
    from wk import manifest, measure, walk
    t.TMP.mkdir(parents=True, exist_ok=True)
    (t.TMP / "tri.obj").write_text("v 0 0 0" + chr(10) + "v 1 0 0" + chr(10) + "v 0 1 0" + chr(10) + "f 1 2 3" + chr(10), encoding="utf-8")

    def starter(m):
        try:
            e = gate.validate(m)
            return ("caught", e[0]) if e else ("missed", "")
        except Exception as x:  # noqa: BLE001
            return "crashed", f"{type(x).__name__}: {x}"

    def ours(m):
        try:
            rep, _ = manifest.validate(manifest.upgrade(copy.deepcopy(m)), t.TMP)
            f = [i for i in rep.items if i["level"] == "FAIL" and i["code"] != "RIGHTS_LICENSE"]     # the unknown license is true of every package file
            return ("caught", f"{f[0]['code']}: {f[0]['message']}") if f else ("missed", "")
        except manifest.BadInput as x:
            return "caught", f"refused: {x}"
        except Exception as x:  # noqa: BLE001
            return "crashed", f"{type(x).__name__}: {x}"
    rows = [{"defect": "none (clean control, must not be caught)", "starter": starter(copy.deepcopy(fixture)), "worldkit": ours(fixture)}]
    for name, fn in PART_A:
        m = copy.deepcopy(fixture)
        fn(m)
        rows.append({"defect": name, "starter": starter(copy.deepcopy(m)), "worldkit": ours(m)})
    rows_b = []
    for name, stage, m, tamper in part_b(t):
        rep, w = manifest.validate(m, t.TMP)
        got, why = "missed", ""
        if stage == "validate":
            f = [i for i in rep.items if i["level"] == "FAIL" and (name.startswith("asset file") == (i["code"] == "FILE_HASH"))]
            got, why = ("caught", f"{f[0]['code']}: {f[0]['message']}") if f else (got, why)
        else:
            _, d = t.make(m)
            if tamper:
                g = t.Glb(d / "world.glb")
                tamper(g)
                g.save()
            ck = measure.measure(w, d / "world.glb")[0] if stage == "measure" else walk.walk(w, d)[0]
            f = [c for c in ck.items if c["status"] == "FAIL"]
            if f:
                got, why = "caught", f"{f[0]['name']}: {f[0].get('reason') or f[0].get('hint') or (f[0].get('found') or [''])[0] or f[0].get('problems') or 'measured against the manifest'}"
        rows_b.append({"defect": name, "starter": "no field for it", "worldkit": got, "stage": stage, "why": str(why)[:220]})
    shutil.rmtree(t.TMP, ignore_errors=True)
    n = lambda who, what: sum(r[who][0] == what for r in rows[1:])
    out = {"part_a": {"defects": len(PART_A), "starter": {k: n("starter", k) for k in ("caught", "missed", "crashed")}, "worldkit": {k: n("worldkit", k) for k in ("caught", "missed", "crashed")}, "clean_control": {"starter": rows[0]["starter"][0], "worldkit": rows[0]["worldkit"][0]}, "rows": rows},
           "part_b": {"defects": len(rows_b), "starter": "0, no fields", "worldkit": {k: sum(r["worldkit"] == k for r in rows_b) for k in ("caught", "missed")}, "rows": rows_b}}
    (HERE / "out").mkdir(exist_ok=True)
    (HERE / "out/crosscheck.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    for r in rows:
        print(f"{r['defect']:46} starter {r['starter'][0]:8} worldkit {r['worldkit'][0]:8} {r['worldkit'][1][:70]}")
    for r in rows_b:
        print(f"{r['defect']:46} {r['worldkit']:8} {r['why'][:100]}")
    print(json.dumps({k: {q: v for q, v in x.items() if q != "rows"} for k, x in out.items()}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

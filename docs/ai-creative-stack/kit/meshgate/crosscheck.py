#!/usr/bin/env python3
"""Run the V12 starter (verification/mesh_gate.py) and meshgate on the same fixtures; write out/crosscheck.json.

  python crosscheck.py [--starter PATH/TO/verification]   (default: the V12 copy in augur/data/v12/verification, or MESHGATE_STARTER)

The starter is imported and called as its own CLI would (read_one, then check); it is never edited.
For each fixture the table says what is really there, what the starter reports and what meshgate reports.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "out" / "crosscheck"
sys.path.insert(0, str(HERE))
import meshgate as mg  # noqa: E402
from fixtures import build_python_fixtures, corrupt_weights, skinned_fixture_records  # noqa: E402

# Which starter checks speak to each meshgate gate.
STARTER_FOR = {"edge_incidence": ["edge_incidence"], "winding": ["winding", "closed_volume"], "dimensions": ["bounds"],
               "self_intersection": ["self_intersection"], "thickness_clearance": ["wall_thickness_and_clearance"],
               "delivery": ["rig_and_deformation", "target_import_and_playback"], "solid": ["closed_volume"]}
TRUTH = {
    "cube20": "clean 20 mm cube",
    "cube20_split_stl": "clean cube, STL in mm with split vertices",
    "open_box": "intentional open box (open profile)",
    "cube_reversed_face": "one face reversed",
    "overlap_boxes": "two boxes overlapping in one mesh",
    "pushed_through": "top face pushed through the bottom wall",
    "touching_one_mesh": "two cubes touching face to face (contact, no crossing)",
    "sphere": "clean sphere",
    "torus": "clean torus",
    "hollow_thin_wall": "hollow box, 0.4 mm wall vs 1 mm minimum",
    "assembly_gap": "two parts, 0.2 mm gap vs 0.5 mm clearance",
    "assembly_touch_allowed": "two parts touching, contact allowed",
    "rotated_block_oriented": "30 x 20 x 10 mm block rotated 30 degrees",
    "skinned_ok": "skinned column, valid weights",
    "skinned_bad_weights": "skinned column, 4 bad weight sums, 1 zero-influence vertex",
}


def run_starter(starter, f):
    s = f["starter"]
    try:
        mesh = starter.read_one(Path(f["file"]))
        res = starter.check(mesh, s["expected_m"], s["metres_per_unit"], s["profile"])
        return {"overall": res["overall_status"], "checks": {k: v["status"] for k, v in res["checks"].items()},
                "evidence": {k: v["evidence"] for k, v in res["checks"].items() if k in ("edge_incidence", "bounds")}}
    except Exception as e:  # noqa: BLE001
        return {"overall": "REFUSED", "error": f"{type(e).__name__}: {e}", "checks": {}}


def verdict(f, st, mgr):
    gate = f["defect"]
    row = {}
    if gate:
        names = STARTER_FOR.get(gate, [])
        sc = [st["checks"].get(n) for n in names]
        row["starter_on_defect"] = "REFUSED" if st["overall"] == "REFUSED" else ("FAIL" if "FAIL" in sc else
                                                                                  ("UNKNOWN" if "UNKNOWN" in sc or not sc else "PASS"))
        row["meshgate_on_defect"] = mgr["gates"][gate]["status"]
        row["starter_caught"] = row["starter_on_defect"] == "FAIL"
        row["meshgate_caught"] = row["meshgate_on_defect"] == "FAIL"
    else:
        row["starter_false_fail"] = st["overall"] == "FAIL"
        row["meshgate_false_fail"] = mgr["overall_status"] == "FAIL"
    return row


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--starter", default=os.environ.get("MESHGATE_STARTER", str(Path(__file__).resolve().parents[2] / "augur/data/v12/verification")), help="folder holding the starter's mesh_gate.py")
    a = ap.parse_args()
    if not a.starter or not (Path(a.starter) / "mesh_gate.py").is_file():
        print("crosscheck: pass --starter DIR (or set MESHGATE_STARTER) pointing at the folder with mesh_gate.py", file=sys.stderr)
        return 3
    sys.path.insert(0, str(Path(a.starter).resolve()))
    import mesh_gate as starter  # the supplied starter, unmodified
    fix_dir = OUT / "fixtures"
    fx = [f for f in build_python_fixtures(fix_dir) if f["name"] in TRUTH]
    if Path(mg.blender_path()).is_file():
        subprocess.run([mg.blender_path(), "--background", "--factory-startup", "--python-exit-code", "1", "--python",
                        str(HERE / "fixtures_blender.py"), "--", str(fix_dir)], capture_output=True, check=True)
        corrupt_weights(fix_dir / "skinned_ok.glb", fix_dir / "skinned_bad.glb")
        fx += skinned_fixture_records(fix_dir)
    rows = []
    for f in fx:
        st = run_starter(starter, f)
        mgr = mg.check_file(f["file"], f["spec"])
        first = list(mgr["parts"].values())[0]["gates"]
        key = {"edge_raw_boundary": first["edge_incidence"]["evidence"]["raw"]["boundary"],
               "edge_welded_boundary": first["edge_incidence"]["evidence"]["welded"]["boundary"],
               "crossing_pairs": sum(p["gates"]["self_intersection"]["evidence"].get("crossing_pairs", 0) for p in mgr["parts"].values()),
               "contact_pairs": sum(p["gates"]["self_intersection"]["evidence"].get("contact_pairs", 0) for p in mgr["parts"].values())}
        th = first["thickness_clearance"]["evidence"]
        if "min_m" in th:
            key["wall_min_mm"] = mg.mm(th["min_m"])
        pairs = mgr["assembly"]["gates"]["thickness_clearance"]["evidence"].get("pairs")
        if pairs:
            key["clearance_mm"] = mg.mm(pairs[0]["min_distance_m"])
        sk = mgr["assembly"]["gates"]["delivery"]["evidence"].get("skin", {})
        if sk.get("parts"):
            pr = list(sk["parts"].values())[0].get("primitives", [{}])[0]
            key["bad_weight_sums"], key["zero_influence"] = pr.get("vertices_bad_sum"), pr.get("vertices_zero_influence")
        row = {"fixture": f["name"], "truth": TRUTH[f["name"]], "defect_gate": f["defect"],
               "starter": st, "meshgate": {"overall": mgr["overall_status"], "gates": {k: v["status"] for k, v in mgr["gates"].items()},
                                           "key_numbers": key}}
        row.update(verdict(f, st, mgr))
        rows.append(row)
    defects = [r for r in rows if r["defect_gate"]]
    clean = [r for r in rows if not r["defect_gate"]]
    summary = {
        "fixtures": len(rows), "defect_fixtures": len(defects),
        "starter_caught": sum(r["starter_caught"] for r in defects), "meshgate_caught": sum(r["meshgate_caught"] for r in defects),
        "clean_fixtures": len(clean), "starter_false_fail": sum(r["starter_false_fail"] for r in clean),
        "meshgate_false_fail": sum(r["meshgate_false_fail"] for r in clean),
        "starter_refused": sum(r["starter"]["overall"] == "REFUSED" for r in rows),
        "starter_overall_pass_possible": False,
        "meshgate_overall_pass": sum(r["meshgate"]["overall"] == "PASS" for r in rows),
    }
    sm = Path(a.starter) / "mesh_gate.py"
    root = Path(__file__).resolve().parents[2]  # record a path inside the catalogue, or only the file name
    shown = sm.resolve().relative_to(root).as_posix() if sm.resolve().is_relative_to(root) else sm.name
    out = {"starter": {"path": shown, "sha256": hashlib.sha256(sm.read_bytes()).hexdigest(),
                       "note": "imported and called unmodified; its CLI never returns PASS (exit 2 at best)"},
           "meshgate_version": mg.TOOL_VERSION, "summary": summary, "rows": rows}
    mg.write_json(OUT.parent / "crosscheck.json", out)
    print("| Fixture | Truth | Starter | meshgate | Key numbers (meshgate) |")
    print("| --- | --- | --- | --- | --- |")
    for r in rows:
        s = r["starter"]["overall"]
        notes = [f"{r['defect_gate']}: {r['starter_on_defect']}"] if r["defect_gate"] else []
        failed = [k for k, v in r["starter"]["checks"].items() if v == "FAIL"]
        if failed:
            notes.append("failed: " + ", ".join(failed))
        if notes:
            s += " (" + "; ".join(notes) + ")"
        m = r["meshgate"]["overall"] + (f" ({r['defect_gate']}: {r['meshgate_on_defect']})" if r["defect_gate"] else "")
        k = ", ".join(f"{a}={b}" for a, b in r["meshgate"]["key_numbers"].items())
        print(f"| {r['fixture']} | {r['truth']} | {s} | {m} | {k} |")
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Test meshgate: build fixtures, run every subcommand, check each verdict, validate every report against the schema."""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from jsonschema import Draft202012Validator
from PIL import Image

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
FIX = OUT / "fixtures"
REP = OUT / "reports"
sys.path.insert(0, str(HERE))
import meshgate as mg  # noqa: E402
from fixtures import build_python_fixtures, corrupt_weights, skinned_fixture_records  # noqa: E402

BLENDER = mg.blender_path()
BEVEL_SCRIPT = '''"""A 20 mm cube with a bevel modifier: the evaluated mesh differs from the base mesh."""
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
'''


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def cli(*args):
    return subprocess.run([sys.executable, str(HERE / "meshgate.py"), *map(str, args)], capture_output=True, text=True)


def main():
    t_start = time.time()
    if OUT.exists():
        for old in OUT.iterdir():  # keep crosscheck.py's recorded comparison; this test does not rewrite it
            if not old.name.startswith("crosscheck"):
                shutil.rmtree(old) if old.is_dir() else old.unlink()
    REP.mkdir(parents=True)
    schema = json.loads((HERE / "meshgate.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    checks, measured, mismatches, schema_errors = {}, {}, {}, {}
    validated = []

    def validate(path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        errs = [f"{'/'.join(map(str, e.absolute_path))}: {e.message[:160]}" for e in validator.iter_errors(data)]
        validated.append(Path(path).name)
        if errs:
            schema_errors[Path(path).name] = errs[:5]
        return data

    def verdicts(name, rep, expect):
        bad = {}
        for k, v in expect.items():
            got = rep["overall_status"] if k == "overall" else rep["gates"][k]["status"]
            if got != v:
                bad[k] = {"expected": v, "got": got}
        if bad:
            mismatches[name] = bad
        return not bad

    # 1. Python-built fixtures through the CLI
    fixtures = build_python_fixtures(FIX)
    before = {p.name: sha(p) for p in FIX.iterdir()}
    reports = {}
    for f in fixtures:
        out = REP / f"{f['name']}.json"
        r = cli("check", f["file"], "--spec", f["spec"], "--out", out)
        rep = validate(out)
        reports[f["name"]] = rep
        checks[f"{f['name']}_verdicts"] = verdicts(f["name"], rep, f["expect"])
        checks[f"{f['name']}_exit_code"] = r.returncode == mg.EXIT[f["expect"]["overall"]]
    after = {p.name: sha(p) for p in FIX.iterdir()}
    checks["inputs_unchanged_and_nothing_written_beside_them"] = before == after

    def part(name, idx=0):
        return list(reports[name]["parts"].values())[idx]["gates"]

    si = {n: part(n)["self_intersection"]["evidence"] for n in
          ("cube20", "sphere", "torus", "overlap_boxes", "pushed_through", "touching_one_mesh")}
    measured["self_intersection"] = {n: {"crossing_pairs": e["crossing_pairs"], "contact_pairs": e["contact_pairs"],
                                         "candidate_pairs": e["candidate_pairs"], "faces": e["faces_tested"]} for n, e in si.items()}
    checks["si_clean_cube_sphere_torus_zero"] = all(si[n]["crossing_pairs"] == 0 and si[n]["contact_pairs"] == 0
                                                     for n in ("cube20", "sphere", "torus"))
    checks["si_overlapping_boxes_caught"] = si["overlap_boxes"]["crossing_pairs"] > 0
    checks["si_pushed_through_caught"] = si["pushed_through"]["crossing_pairs"] > 0
    checks["si_face_to_face_touch_is_contact_not_crossing"] = (si["touching_one_mesh"]["crossing_pairs"] == 0
                                                               and si["touching_one_mesh"]["contact_pairs"] > 0)
    e = part("cube20_split_stl")["edge_incidence"]["evidence"]
    measured["split_vertex_stl"] = {"raw_vertices": e["weld"]["raw_vertices"], "welded_vertices": e["weld"]["welded_vertices"],
                                    "raw_boundary_edges": e["raw"]["boundary"], "welded_boundary_edges": e["welded"]["boundary"]}
    checks["split_stl_weld_reads_closed"] = e["raw"]["boundary"] == 36 and e["welded"]["boundary"] == 0 and e["weld"]["welded_vertices"] == 8
    checks["split_stl_mm_units_scaled"] = reports["cube20_split_stl"]["assembly"]["gates"]["dimensions"]["status"] == "PASS"
    th = part("hollow_thin_wall")["thickness_clearance"]["evidence"]
    measured["hollow_wall_mm"] = {k[:-2]: mg.mm(th[k]) for k in ("min_m", "p01_m", "median_m")} | {"samples": th["samples"]}
    checks["thin_wall_measured_0.4mm"] = abs(th["min_m"] - 0.0004) < 1e-6
    th = part("cube20")["thickness_clearance"]["evidence"]
    measured["cube_wall_mm"] = {k[:-2]: mg.mm(th[k]) for k in ("min_m", "p01_m", "median_m")}
    pairs = reports["assembly_gap"]["assembly"]["gates"]["thickness_clearance"]["evidence"]["pairs"]
    measured["assembly_gap_clearance_mm"] = mg.mm(pairs[0]["min_distance_m"])
    checks["gap_clearance_measured_0.2mm"] = abs(pairs[0]["min_distance_m"] - 0.0002) < 1e-7
    tp = reports["assembly_touch_allowed"]["assembly"]["gates"]["thickness_clearance"]["evidence"]["pairs"][0]
    measured["assembly_touch"] = {"min_distance_mm": mg.mm(tp["min_distance_m"]), "contact_pairs": tp["contact_pairs"],
                                  "crossing_pairs": tp["crossing_pairs"], "verdict": tp["verdict"]}
    checks["touch_reported_as_contact"] = tp["contact_pairs"] > 0 and tp["crossing_pairs"] == 0
    rt = reports["cube20"]["assembly"]["gates"]["delivery"]["evidence"]["round_trip"]
    measured["cube_round_trip"] = {"max_residual_m": rt["max_residual_m"], "tolerance_m": rt["tolerance_m"]}
    checks["file_round_trip_within_tolerance"] = rt["status"] == "PASS" and rt["max_residual_m"] <= rt["tolerance_m"]
    dims = part("rotated_block_oriented")["dimensions"]["evidence"]
    measured["rotated_block"] = {"oriented_mm": [mg.mm(x) for x in dims["oriented_extents_sorted_m"]],
                                 "world_aabb_mm": [mg.mm(x) for x in dims["world_aabb_m"]]}

    # 2. Kernel cases the fixtures do not isolate
    s, _ = mg.classify_shared_edge(np.array([[0., 0, 0]]), np.array([[1., 0, 0]]), np.array([[0.2, 1, 0]]),
                                   np.array([[0.8, 0.5, 0]]), 1e-9)
    checks["adjacent_fold_through_caught"] = int(s[0]) == 5
    s, _ = mg.classify_shared_edge(np.array([[0., 0, 0]]), np.array([[1., 0, 0]]), np.array([[0.2, 1, 0]]),
                                   np.array([[0.8, -0.5, 0]]), 1e-9)
    checks["adjacent_flat_pair_not_flagged"] = int(s[0]) == 0
    s, _ = mg.classify_shared_vertex(np.array([[0., 0, 0]]), np.array([[1., -0.5, 0]]), np.array([[1., 0.5, 0]]),
                                     np.array([[0.5, 0, -0.5]]), np.array([[0.5, 0, 0.5]]), 1e-9)
    checks["shared_vertex_crossing_caught"] = int(s[0]) == 6
    s, _ = mg.classify_shared_vertex(np.array([[0., 0, 0]]), np.array([[1., -0.5, 0]]), np.array([[1., 0.5, 0]]),
                                     np.array([[-1., 0, -0.5]]), np.array([[-1., 0, 0.5]]), 1e-9)
    checks["shared_vertex_apart_not_flagged"] = int(s[0]) == 0
    box = mg.trimesh.creation.box(extents=[0.02] * 3)
    V = np.array(box.vertices)
    V[0, 0] = np.nan
    r1 = mg.check_arrays(V, box.faces, {"bounds_m": [0.02] * 3, "expected_components": 1})
    Fb = np.array(box.faces)
    Fb[0, 0] = 99
    r2 = mg.check_arrays(box.vertices, Fb, {"bounds_m": [0.02] * 3, "expected_components": 1})
    r3 = mg.check_arrays(np.zeros((0, 3)), np.zeros((0, 3), int), {})
    for i, r in enumerate((r1, r2, r3)):
        p = REP / f"hygiene_{i}.json"
        mg.write_json(p, r)
        validate(p)
    checks["hygiene_nan_out_of_range_empty_fail"] = all(r["gates"]["numeric_hygiene"]["status"] == "FAIL" and r["overall_status"] == "FAIL"
                                                        for r in (r1, r2, r3))

    # 3. Usage errors exit 3
    nonmesh = FIX / "nonmesh.spec.json"
    nonmesh.write_text(json.dumps({"profile": "nonmesh"}), encoding="utf-8")
    r = cli("check", FIX / "cube20.glb", "--spec", nonmesh, "--out", REP / "nonmesh.json")
    checks["nonmesh_refused_exit_3"] = r.returncode == 3 and "representation-specific" in r.stderr
    nounits = FIX / "nounits.spec.json"
    nounits.write_text(json.dumps({"bounds_m": [0.02] * 3}), encoding="utf-8")
    r = cli("check", FIX / "cube20_mm_split.stl", "--spec", nounits, "--out", REP / "nounits.json")
    checks["stl_without_units_refused_exit_3"] = r.returncode == 3
    r = cli("check", FIX / "missing.glb", "--spec", nounits, "--out", REP / "missing.json")
    checks["missing_input_exit_3"] = r.returncode == 3
    r = cli("check", FIX / "cube20.glb")
    checks["bad_arguments_exit_3"] = r.returncode == 3

    blender_ok = Path(BLENDER).is_file()
    checks["blender_present"] = blender_ok
    if blender_ok:
        # 4. Skinned fixtures made in Blender
        r = subprocess.run([BLENDER, "--background", "--factory-startup", "--python-exit-code", "1", "--python",
                            str(HERE / "fixtures_blender.py"), "--", str(FIX)], capture_output=True, text=True)
        checks["skinned_fixture_built"] = r.returncode == 0 and (FIX / "skinned_ok.glb").is_file()
        corrupt_weights(FIX / "skinned_ok.glb", FIX / "skinned_bad.glb")
        for f in skinned_fixture_records(FIX):
            out = REP / f"{f['name']}.json"
            r = cli("check", f["file"], "--spec", f["spec"], "--out", out)
            rep = validate(out)
            reports[f["name"]] = rep
            checks[f"{f['name']}_verdicts"] = verdicts(f["name"], rep, f["expect"])
            checks[f"{f['name']}_exit_code"] = r.returncode == mg.EXIT[f["expect"]["overall"]]
        sk = reports["skinned_bad_weights"]["assembly"]["gates"]["delivery"]["evidence"]["skin"]["parts"]["body"]["primitives"][0]
        ok_sk = reports["skinned_ok"]["assembly"]["gates"]["delivery"]["evidence"]["skin"]["parts"]["body"]
        measured["skin"] = {"ok_joints": ok_sk["joints"], "ok_max_sum_deviation": ok_sk["primitives"][0]["max_weight_sum_deviation"],
                            "bad_vertices_bad_sum": sk["vertices_bad_sum"], "bad_vertices_zero_influence": sk["vertices_zero_influence"]}
        checks["bad_weights_found"] = sk["vertices_bad_sum"] == 4 and sk["vertices_zero_influence"] == 1

        # 5. probe against the installed Blender, version read first
        v = subprocess.run([BLENDER, "--version"], capture_output=True, text=True).stdout
        m = re.search(r"Blender (\d+\.\d+\.\d+)", v)
        version = m.group(1) if m else "unknown"
        measured["blender_version"] = version
        r = cli("probe", "--expect-version", version, "--out", OUT / "runtime.json")
        rt_rep = validate(OUT / "runtime.json")
        checks["probe_matches_installed_version"] = r.returncode == 0 and rt_rep["overall_status"] == "PASS"
        checks["probe_engines_from_runtime"] = "CYCLES" in rt_rep["runtime"]["render_engines"] and len(rt_rep["runtime"]["render_engines"]) >= 2
        measured["probe"] = {"engines": rt_rep["runtime"]["render_engines"], "gpu_usable_in_background": rt_rep["runtime"]["gpu"]["usable"],
                             "build_hash": rt_rep["runtime"]["build_hash"], "python": rt_rep["runtime"]["python_version"].split()[0],
                             "addons": len(rt_rep["runtime"]["addons_enabled"]), "seconds": rt_rep["seconds"]}
        r = cli("probe", "--expect-version", "0.0.1", "--out", OUT / "runtime_mismatch.json")
        mis = validate(OUT / "runtime_mismatch.json")
        checks["probe_mismatch_fails_exit_1"] = r.returncode == 1 and mis["overall_status"] == "FAIL"

        # 6. check with runtime evidence required
        spec_rt = FIX / "cube20_runtime.spec.json"
        base = json.loads(Path(fixtures[0]["spec"]).read_text(encoding="utf-8"))
        spec_rt.write_text(json.dumps(dict(base, required_checks=mg.DEFAULT_REQUIRED + ["runtime"])), encoding="utf-8")
        r = cli("check", FIX / "cube20.glb", "--spec", spec_rt, "--out", REP / "cube20_runtime.json", "--runtime", OUT / "runtime.json")
        rep = validate(REP / "cube20_runtime.json")
        checks["check_with_runtime_evidence_passes"] = r.returncode == 0 and rep["gates"]["runtime"]["status"] == "PASS"
        r = cli("check", FIX / "cube20.glb", "--spec", spec_rt, "--out", REP / "cube20_runtime_missing.json")
        rep = validate(REP / "cube20_runtime_missing.json")
        checks["runtime_required_without_evidence_needs_review"] = r.returncode == 2 and rep["gates"]["runtime"]["status"] == "UNKNOWN"

        # 7. blender-check on a build script with a bevel modifier
        script = FIX / "bevel_cube_build.py"
        script.write_text(BEVEL_SCRIPT, encoding="utf-8")
        spec_b = FIX / "bevel_cube.spec.json"
        spec_b.write_text(json.dumps({"asset_id": "bevel-cube-20mm", "profile": "closed", "metres_per_unit": 1.0,
                                      "bounds_m": [0.02, 0.02, 0.02], "tolerance_abs_m": 1e-6, "expected_components": 1,
                                      "min_wall_m": 0.001, "required_checks": mg.DEFAULT_REQUIRED + ["runtime"],
                                      "blender": {"expect_version": version, "objects": ["cube"]}}, indent=2), encoding="utf-8")
        r = cli("blender-check", script, "--spec", spec_b, "--out", REP / "bevel_cube.json", "--work", OUT / "bevel_work")
        bc = validate(REP / "bevel_cube.json")
        obj = bc["objects"][0]
        rtb = bc["round_trip"]["evidence"]["objects"]["cube"]
        measured["blender_check"] = {"base_vertices": obj["base_vertices"], "evaluated_vertices": obj["evaluated_vertices"],
                                     "evaluated_triangles": obj["evaluated_triangles"], "bounds_residual_m": rtb["bounds_residual_m"],
                                     "volume_rel_diff": rtb["volume_rel_diff"], "area_rel_diff": rtb["area_rel_diff"],
                                     "evaluated_volume_mm3": rtb["volume_m3"][0] * 1e9,
                                     "stages": {k: v["overall_status"] for k, v in bc["stages"].items()}}
        checks["blender_check_passes"] = r.returncode == 0 and bc["overall_status"] == "PASS"
        checks["evaluated_differs_from_base"] = obj["evaluated_vertices"] > obj["base_vertices"] == 8
        checks["round_trip_within_tolerance"] = (bc["round_trip"]["status"] == "PASS"
                                                 and rtb["bounds_residual_m"] <= bc["round_trip"]["threshold"]["bounds_tolerance_m"])
        checks["stages_named"] = bc["stages"]["evaluated"]["stage"] == "evaluated" and bc["stages"]["exported"]["stage"] == "exported"
        checks["export_settings_recorded"] = bc["export_settings"]["applied"].get("export_apply") is True

        # 8. contact sheet of the cube
        sheet = OUT / "cube_sheet.png"
        r = cli("contact-sheet", FIX / "cube20.glb", "--out", sheet)
        side = validate(sheet.with_suffix(".json"))
        tiles_ok = []
        if sheet.is_file():
            img = np.asarray(Image.open(sheet).convert("L"), dtype=float)
            res, lab, pad = side["tile_px"], side["label_px"], side["pad_px"]
            for k in range(6):
                x = pad + (k % 3) * (res + pad)
                y = pad + (k // 3) * (res + lab + pad) + lab
                t = img[y:y + res, x:x + res]
                bg = np.median(np.concatenate([t[:4].ravel(), t[-4:].ravel()]))
                frac = float((np.abs(t - bg) > 8).mean())
                tiles_ok.append({"std": round(float(t.std()), 2), "object_fraction": round(frac, 3), "ok": t.std() > 3 and frac > 0.02})
        measured["contact_sheet"] = {"tiles": tiles_ok, "size": list(Image.open(sheet).size) if sheet.is_file() else None,
                                     "seconds": side.get("blender_seconds"), "device": side["render"]["device"]}
        checks["contact_sheet_png_six_nonblank_tiles"] = (r.returncode == 0 and sheet.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
                                                          and len(tiles_ok) == 6 and all(t["ok"] for t in tiles_ok))
        checks["contact_sheet_rendered_on_cpu"] = side["render"]["device"] == "CPU" and side["render"]["engine"] == "CYCLES"
        r = cli("check", FIX / "cube20.glb", "--spec", fixtures[0]["spec"], "--out", REP / "cube20_with_sheet.json", "--contact-sheet", sheet)
        rep = validate(REP / "cube20_with_sheet.json")
        checks["visual_review_pending_with_sheet"] = rep["visual_review"] == "pending" and rep["contact_sheet"]["exists"] is True

    checks["every_report_validates_against_schema"] = not schema_errors and len(validated) > 0
    secs = round(time.time() - t_start, 1)
    measured["test_seconds"] = secs
    checks["runs_under_3_minutes"] = secs < 180
    checks = {k: bool(v) for k, v in checks.items()}
    result = {"tool": "meshgate", "pass": all(checks.values()), "checks": checks, "measured": measured,
              "mismatches": mismatches, "schema_errors": schema_errors, "reports_validated": len(validated)}
    mg.write_json(OUT / "result.json", result)
    for k, v in checks.items():
        print(("PASS " if v else "FAIL ") + k)
    if mismatches:
        print(json.dumps(mismatches, indent=1))
    if schema_errors:
        print(json.dumps(schema_errors, indent=1))
    print(f"{sum(checks.values())}/{len(checks)} checks, {secs} s")
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())

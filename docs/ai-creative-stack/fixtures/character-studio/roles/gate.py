"""Acceptance gates, one per work package. Exit 0 pass, 1 fail, 3 bad input.

  python roles/gate.py model | rig | anim | export | vfx | integrate

Each gate reads the handoff, checks that it was made from the current input (by hash) and compares it with the bible.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
from lib.common import HANDOFF, ROOT, bible, read_json, sha256  # noqa: E402

B = bible()
BUD = B["budget"]
H = lambda k: read_json(HANDOFF / k / "handoff.json")


def model():
    h = H("modeler")
    thr = [k for k, a in h["attachment_points"].items() if "thruster" in k]
    yield "blend matches its hash", sha256(ROOT / h["blend"]) == h["blend_sha256"]
    yield "every part is closed", all(p["open_edges"] == 0 for p in h["parts"].values())
    yield "height", abs(h["height_m"] - B["dimensions_m"]["height"]) <= B["dimensions_m"]["height_tolerance"]
    yield "stands on the ground", abs(h["bounds_m"]["min"][2]) < 1e-3
    yield "triangle budget", h["triangles"] <= BUD["triangles_max"]
    yield "material budget", len(h["materials"]) <= BUD["materials_max"]
    yield "texture size", all(max(t["size"]) <= BUD["texture_edge_max"] for t in h["textures"].values())
    yield "color spaces", all((t["colorspace"] == "sRGB") == n.endswith("_albedo") for n, t in h["textures"].items())
    yield "four thruster sockets", len(thr) == 4


def rig():
    h, m = H("rigger"), H("modeler")
    x = h["measurements"]
    yield "made from the current model", h["input"]["model_blend_sha256"] == m["blend_sha256"]
    yield "blend matches its hash", sha256(ROOT / h["blend"]) == h["blend_sha256"]
    yield "every part is on an export bone", set(h["part_bone"]) == set(m["parts"]) and set(h["part_bone"].values()) <= set(h["export_bones"])
    yield "every attachment point is on a bone", set(h["socket_bone"]) == set(m["attachment_points"])
    yield "parts did not move", x["parts_moved_m"] < 1e-5 and x["parts_turned"] < 1e-3
    yield "rest pose unchanged by constraints", x["rest_pose_deviation_m"] < 5e-4
    yield "weights normalized, at most four", x["weight_sum_error"] < 1e-6 and x["max_influences"] <= 4
    yield "bone budget", len(h["export_bones"]) <= BUD["bones_max"]
    yield "one root", sum(1 for b in h["export_bones"] if h["bone_map"][b]["parent"] is None) == 1
    yield "test poses reach their targets", all(t["ik_error_m"] < 1e-3 and t["knee_symmetry_m"] < 1e-3 and t["min_determinant"] > 0.999 and t["knee_forward_m"] > 0.02 for t in x["test_poses"].values())


def anim():
    h, g = H("animator"), H("rigger")
    x = h["measurements"]
    yield "made from the current rig", h["input"]["rig_blend_sha256"] == g["blend_sha256"]
    yield "blend matches its hash", sha256(ROOT / h["blend"]) == h["blend_sha256"]
    yield "exactly three actions", sorted(h["actions"]) == ["hover", "landing", "liftoff"]
    yield "bake matches the constrained rig", max(x["bake_fidelity_m"].values()) < 1e-4
    yield "only root and hips translate", x["non_location_bone_drift_m"] < 1e-4 and x["scale_drift"] < 1e-3
    z = h["root_motion"]["start_end_z"]
    yield "root motion ends where the next action starts", z["liftoff"][0] == 0 and z["landing"][1] == 0 and abs(z["liftoff"][1] - z["hover"][0]) < 1e-6 and abs(z["hover"][1] - z["landing"][0]) < 1e-6
    yield "events inside their actions", all(0 <= m["frame"] <= a["frames"] for a in h["actions"].values() for m in a["markers"])


def export():
    h, a = H("export"), H("animator")
    c = h["census"]
    yield "made from the current animation", h["input"]["animator_blend_sha256"] == a["blend_sha256"]
    yield "GLB matches its hash", sha256(ROOT / h["glb"]) == h["glb_sha256"]
    yield "GLB size", h["glb_bytes"] <= BUD["glb_bytes_max"]
    yield "triangles drawn", c["triangles_drawn"] <= BUD["triangles_max"]
    yield "primitives drawn", c["primitives_drawn"] <= BUD["draw_calls_character_max"]
    yield "texture bytes", c["texture_bytes_total"] <= BUD["texture_bytes_max"]
    yield "clip names and durations", all(abs(c["animations"].get(k, -1) - v["seconds"]) < 1e-4 for k, v in a["actions"].items()) and len(c["animations"]) == 3
    yield "all sockets exported", set(h["sockets"]) == set(H("rigger")["socket_bone"])


def vfx():
    man, h = read_json(ROOT / "vfx-event-manifest.json"), H("vfx")
    yield "manifest matches its hash", sha256(ROOT / "vfx-event-manifest.json") == h["manifest_sha256"]
    yield "bound to the current GLB", man["source_glb"]["sha256"] == sha256(ROOT / man["source_glb"]["path"])
    yield "unique event ids", len({e["id"] for e in man["events"]}) == len(man["events"])
    yield "times come from the animator", all(abs(e["time"] - next(m["time"] for m in H("animator")["actions"][e["action"]]["markers"] if m["event"] == e["event"])) < 1e-9 for e in man["events"])
    yield "curves start at 0 and move forward", all(e["intensity_curve"]["keys"][0][0] == 0 and all(a[0] < b[0] for a, b in zip(e["intensity_curve"]["keys"], e["intensity_curve"]["keys"][1:])) for e in man["events"])
    yield "particle budget", sum(e["budget"]["max_particles"] for e in man["effects"]) <= man["particle_budget_max"]


def integrate():
    h = H("integrator")
    yield "no binding problems", h["problems"] == []
    yield "bundle is current", all(sha256(ROOT / f["path"]) == f["sha256"] for f in h["bundle"])


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("model", "rig", "anim", "export", "vfx", "integrate"):
        print(__doc__)
        return 3
    try:
        rows = list(globals()[sys.argv[1]]())
    except (OSError, KeyError, ValueError) as e:
        print("bad input:", e)
        return 3
    for name, ok in rows:
        print("PASS" if ok else "FAIL", name)
    return 0 if all(ok for _, ok in rows) else 1


if __name__ == "__main__":
    sys.exit(main())

"""VFX artist: the event manifest. Times come from the animator's markers, sockets from the rigger's bone map.

  python roles/vfx.py

Reads the rigger, animator and export handoffs. Writes handoff/vfx/ and vfx-event-manifest.json, bound to the
delivery GLB by hash. The runtime effects live in web/vfx.js and read this manifest; no event is keyed there.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
from lib.common import HANDOFF, ROOT, bible, read_json, rel, sha256, write_json  # noqa: E402

OUT = HANDOFF / "vfx"
THR = ["socket_thruster_UL", "socket_thruster_UR", "socket_thruster_LL", "socket_thruster_LR"]
IDENT = {"translation": [0, 0, 0], "rotation_xyzw": [0, 0, 0, 1], "scale": [1, 1, 1]}

# event -> list of (effect, sockets, lifecycle, intensity curve as [seconds after the event, value])
EFFECTS = {
    ("liftoff", "wake"): [("lens", ["socket_lens"], "set", [[0, 0.55], [0.25, 0.95]])],
    ("liftoff", "ignite"): [("plume", THR, "start", [[0, 0.0], [0.08, 0.34], [0.22, 0.16], [0.50, 0.24]]), ("ember_seam", ["socket_embers"], "start", [[0, 0.1], [0.5, 0.45]])],
    ("liftoff", "spool"): [("plume", THR, "set", [[0, 0.24], [0.25, 0.40], [0.40, 0.46]]), ("ember_seam", ["socket_embers"], "set", [[0, 0.45], [0.40, 0.8]]), ("ground_wash", ["socket_ground"], "start", [[0, 0.0], [0.40, 0.35]])],
    ("liftoff", "launch"): [("plume", THR, "set", [[0, 0.46], [0.06, 1.0], [0.70, 0.92], [1.08, 0.66]]), ("ember_seam", ["socket_embers"], "set", [[0, 1.0], [1.08, 0.7]]), ("ground_wash", ["socket_ground"], "stop", [[0, 0.35], [0.5, 0.0]]),
                            ("dust_ring", ["socket_contact_L", "socket_contact_R"], "oneshot", [[0, 1.0], [1.6, 0.0]]), ("sparks", THR, "oneshot", [[0, 1.0], [0.9, 0.0]])],
    ("liftoff", "cruise"): [("plume", THR, "set", [[0, 0.66], [0.40, 0.50]]), ("ember_seam", ["socket_embers"], "set", [[0, 0.7], [0.4, 0.55]])],
    ("hover", "sustain"): [("plume", THR, "loop", [[0, 0.50], [1.0, 0.54], [2.0, 0.50], [3.0, 0.54], [4.0, 0.50]]), ("ember_seam", ["socket_embers"], "loop", [[0, 0.55], [2.0, 0.65], [4.0, 0.55]]), ("lens", ["socket_lens"], "loop", [[0, 0.95], [4.0, 0.95]])],
    ("hover", "blink"): [("lens_blink", ["socket_lens"], "oneshot", [[0, 1.0], [0.083, 0.45], [0.333, 1.0]])],
    ("landing", "flare"): [("plume", THR, "set", [[0, 0.50], [0.20, 0.34], [0.60, 0.80], [0.98, 1.0]]), ("ground_wash", ["socket_ground"], "start", [[0, 0.0], [0.65, 0.0], [0.98, 0.55]])],
    ("landing", "touchdown"): [("dust_ring", ["socket_contact_L", "socket_contact_R"], "oneshot", [[0, 1.0], [1.6, 0.0]]), ("plume", THR, "set", [[0, 1.0], [0.16, 0.30]]), ("sparks", ["socket_contact_L", "socket_contact_R"], "oneshot", [[0, 0.6], [0.6, 0.0]])],
    ("landing", "cutoff"): [("plume", THR, "stop", [[0, 0.30], [0.12, 0.10], [0.45, 0.0]]), ("ground_wash", ["socket_ground"], "stop", [[0, 0.55], [0.3, 0.0]]), ("ember_seam", ["socket_embers"], "stop", [[0, 0.55], [1.2, 0.0]])],
    ("landing", "stow"): [("lens", ["socket_lens"], "set", [[0, 0.95], [0.9, 0.55]])],
}


KINDS = {"plume": "mesh", "ember_seam": "emissive", "ground_wash": "particles", "dust_ring": "particles", "sparks": "particles", "embers": "particles", "lens": "emissive", "lens_blink": "emissive"}
PARTICLES = {"sparks": {"count_per_burst": 26, "seed": 901, "max_particles": 104}, "dust_ring": {"count_per_burst": 56, "seed": 902, "max_particles": 112},
             "ground_wash": {"rate_per_second": 46, "seed": 903, "max_particles": 40}, "embers": {"rate_per_second_per_socket": 16, "seed": 904, "max_particles": 60}}


def main():
    RG, AN, EX = (read_json(HANDOFF / k / "handoff.json") for k in ("rigger", "animator", "export"))
    runtime = ROOT / "web" / "vfx.js"
    impl = {"runtime": "three-native", "asset": rel(runtime), "sha256": sha256(runtime)}
    events = []
    for action, info in AN["actions"].items():
        for mk in info["markers"]:
            for effect, socks, life, curve in EFFECTS[(action, mk["event"])]:
                for s in socks:
                    assert s in RG["socket_bone"], f"unknown socket {s}"
                events.append({
                    "id": f"{action}.{mk['event']}.{effect}", "action": action, "event": mk["event"], "time": mk["time"],
                    "socket": socks[0], "sockets": socks, "local_transform": IDENT, "effect": effect, "effect_id": effect, "lifecycle": life,
                    "intensity_curve": {"time_base": "seconds after the event", "interpolation": "linear", "keys": curve},
                    "fires": "every_cycle" if info["loop"] else "once_per_action",
                    "root_motion_authority": "gameplay" if info["loop"] else "clip", "targets": ["three", "film"], "target_runtime": ["three", "film"]})
    rm = AN["root_motion"]
    man = {
        "schema_version": "1.0", "character_id": bible()["id"],
        "source_glb": {"path": EX["glb"], "sha256": EX["glb_sha256"]},
        "time": {"unit": "seconds", "fps": AN["frame_rate"], "origin": "action start (frame 0)",
                 "root_motion_default": {"bone": rm["bone"], "vertical": "clip", "horizontal": "gameplay", "heading": "gameplay", "lean": "gameplay",
                                         "note": "Per event: clip means the clip moves the root vertically during that action; gameplay means only the runtime moves the actor."}},
        "input": {"animator_blend_sha256": AN["blend_sha256"], "rigger_blend_sha256": RG["blend_sha256"], "glb_sha256": EX["glb_sha256"]},
        "sockets": [{"name": n, "parent_bone": RG["socket_bone"][n], "local_transform": EX["sockets"][n],
                     "emit_axis": [0, -1, 0] if n in THR else [0, 0, 1] if n == "socket_lens" else [0, 0, -1] if n == "socket_embers" else [0, 1, 0]} for n in sorted(RG["socket_bone"])],
        "socket_convention": "emit_axis is a unit vector in the socket node's own glTF space. Thrusters emit along local -Y.",
        "lifecycles": {"start": "effect turns on and follows its curve", "set": "running effect takes a new curve", "loop": "curve repeats with the action loop", "stop": "effect follows its curve to zero and ends", "oneshot": "effect is born once and dies by itself"},
        "effects": [{"id": k, "kind": v, "implementation": impl, "budget": {"max_particles": PARTICLES.get(k, {}).get("max_particles", 0)}, **{a: b for a, b in PARTICLES.get(k, {}).items() if a != "max_particles"}} for k, v in KINDS.items()],
        "particle_budget_max": 420,
        "safe_readability": "Plumes stay below the hips, dust stays below the knees and no effect covers the lantern face. Nothing flashes the full screen.",
        "events": events,
    }
    write_json(ROOT / "vfx-event-manifest.json", man)
    write_json(OUT / "handoff.json", {"schema_version": "1.0", "role": "vfx", "manifest": "vfx-event-manifest.json", "manifest_sha256": sha256(ROOT / "vfx-event-manifest.json"), "events": len(events), "thruster_sockets": THR, "input": man["input"]})
    print("VFX", len(events), "events")


main()

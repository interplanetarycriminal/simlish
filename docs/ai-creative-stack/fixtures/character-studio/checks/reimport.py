"""Re-import the delivery GLB in Blender and compare bones, actions, durations and socket positions.

  python roles/blender.py checks/reimport.py -- GLB OUT_JSON

Expectations come from the rigger and animator handoffs and from reference.json, which Blender wrote before export.
"""
import json
import sys
from pathlib import Path

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
argv = sys.argv[sys.argv.index("--") + 1:]
glb, out = Path(argv[0]), Path(argv[1])
RG = json.loads((ROOT / "handoff/rigger/handoff.json").read_text(encoding="utf-8"))
AN = json.loads((ROOT / "handoff/animator/handoff.json").read_text(encoding="utf-8"))
REF = json.loads((ROOT / "handoff/export/reference.json").read_text(encoding="utf-8"))
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = AN["frame_rate"]["num"]
bpy.ops.import_scene.gltf(filepath=str(glb))
arms = [o for o in scene.objects if o.type == "ARMATURE"]
checks = {"one_armature": len(arms) == 1}
arm = arms[0]
got = {b.name: (b.parent.name if b.parent else None) for b in arm.data.bones}
want = {b: RG["bone_map"][b]["parent"] for b in RG["export_bones"]}
checks["same_bones"] = set(got) == set(want)
checks["same_parents"] = all(got.get(b) == p for b, p in want.items())
acts = {a.name: a for a in bpy.data.actions}
checks["same_actions"] = set(acts) == set(AN["actions"])
fps = scene.render.fps
dur = {n: (a.frame_range[1] - a.frame_range[0]) / fps for n, a in acts.items()}
checks["same_durations"] = all(abs(dur.get(n, -9) - i["seconds"]) < 1e-3 for n, i in AN["actions"].items())
checks["sockets_present"] = all(s in scene.objects for s in RG["socket_bone"])
worst = None
if checks["same_actions"] and checks["sockets_present"]:
    worst = 0.0
    arm.animation_data_create()
    for n, rows in REF["actions"].items():
        a = acts[n]
        arm.animation_data.action = a
        if a.slots:
            arm.animation_data.action_slot = a.slots[0]
        f0 = a.frame_range[0]
        for row in rows:
            f = f0 + row["time"] * fps
            scene.frame_set(int(f), subframe=f - int(f))
            dg = bpy.context.evaluated_depsgraph_get()
            for s, v in row["sockets"].items():
                p = scene.objects[s].evaluated_get(dg).matrix_world.translation
                worst = max(worst, float(np.linalg.norm(np.array([p[0], p[2], -p[1]]) - np.array(v["p"]))))
    checks["sockets_within_1mm"] = worst < 1e-3
tris = sum(len(p.vertices) - 2 for o in scene.objects if o.type == "MESH" for p in o.data.polygons)
res = {"checks": checks, "durations": {k: round(v, 4) for k, v in dur.items()}, "bones": len(got), "worst_socket_m": None if worst is None else round(worst, 6), "triangles": tris, "pass": all(checks.values())}
out.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8", newline="\n")
print("REIMPORT", json.dumps(res))

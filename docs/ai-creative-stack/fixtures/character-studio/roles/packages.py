"""Write character-work-packages.json: five roles, six bounded packages, for kit/workledger.

  python roles/packages.py [--status execution-ledger.jsonl]

Definitions live here once. Input revisions are the current hashes of the inputs. With --status, each package also
takes its final status from the ledger.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
from lib.common import ROOT, bible, sha256, write_json  # noqa: E402

BUD = bible()["budget"]
LIB = ["roles/lib/common.py", "bible.json"]

P = [
    dict(id="MODEL", role="modeler", deps=[], goal="Build helmet, body, rigid armor, PBR materials, pivots and attachment points",
         cmd="python roles/blender.py roles/modeler.py", gate="model", scope=["handoff/modeler/*"], inputs=["roles/modeler.py", "roles/lib/geo.py", *LIB],
         out=["handoff/modeler/model.blend", "handoff/modeler/handoff.json"], seconds=180,
         accept=["Every part is a closed mesh", "Height 2.08 m within 3 cm, soles on the ground", "Triangles, materials and textures inside the budget", "Four named thruster attachment points"]),
    dict(id="RIG", role="rigger", deps=["MODEL"], goal="Skeleton, rigid parenting, one skinned pennant, bakeable constraints, bind pose and bone map",
         cmd="python roles/blender.py roles/rigger.py", gate="rig", scope=["handoff/rigger/*"], inputs=["roles/rigger.py", "handoff/modeler/model.blend", "handoff/modeler/handoff.json", *LIB],
         out=["handoff/rigger/rig.blend", "handoff/rigger/handoff.json"], seconds=120,
         accept=["Parts keep their bind-pose transform", "Weights normalized, at most four influences", "IK test poses reach their targets within 1 mm", "One root bone"]),
    dict(id="ANIM", role="animator", deps=["RIG"], goal="Lift-off, hover loop and landing, baked, with event markers and a root-motion contract",
         cmd="python roles/blender.py roles/animator.py", gate="anim", scope=["handoff/animator/*"], inputs=["roles/animator.py", "handoff/rigger/rig.blend", "handoff/rigger/handoff.json", *LIB],
         out=["handoff/animator/anim.blend", "handoff/animator/handoff.json"], seconds=240,
         accept=["Exactly three actions", "Baked pose equals the constrained pose within 0.1 mm", "Root heights match at every transition", "Every marker lies inside its action"]),
    dict(id="EXPORT", role="integrator", deps=["ANIM"], goal="Delivery GLB with export bones only, and Blender-evaluated reference poses",
         cmd="python roles/blender.py roles/export_glb.py", gate="export", scope=["out/skerry.glb", "handoff/export/*"], inputs=["roles/export_glb.py", "handoff/animator/anim.blend", "handoff/animator/handoff.json", *LIB],
         out=["out/skerry.glb", "handoff/export/reference.json", "handoff/export/handoff.json"], seconds=180,
         accept=["Three clips with the animator's durations", "No control bones", "GLB, triangle, draw and texture budgets"]),
    dict(id="VFX", role="vfx", deps=["RIG", "ANIM", "EXPORT"], goal="Event manifest: which effect starts, loops and stops at which socket and time",
         cmd="python roles/vfx.py", gate="vfx", scope=["handoff/vfx/*", "vfx-event-manifest.json"], inputs=["roles/vfx.py", "web/vfx.js", "handoff/rigger/handoff.json", "handoff/animator/handoff.json", "handoff/export/handoff.json", *LIB],
         out=["vfx-event-manifest.json", "handoff/vfx/handoff.json"], seconds=30,
         accept=["Times come from the animator's markers", "Sockets come from the rigger's bone map", "Particle budget at most 420"]),
    dict(id="BIND", role="integrator", deps=["EXPORT", "VFX"], goal="Bind GLB, manifest and runtime; list the bundle by hash",
         cmd="python roles/integrate.py", gate="integrate", scope=["handoff/integrator/*"], inputs=["roles/integrate.py", "out/skerry.glb", "vfx-event-manifest.json", "handoff/rigger/handoff.json", *LIB],
         out=["handoff/integrator/handoff.json"], seconds=30,
         accept=["Every socket, action and effect id resolves in the GLB", "No stop before its start", "Bundle hashes are current"]),
]


def ref(path):
    f = ROOT / path
    return f"{path}@sha256:{sha256(f)}" if f.is_file() else f"{path}@missing"


def main():
    status = {}
    if "--status" in sys.argv:
        for line in Path(sys.argv[sys.argv.index("--status") + 1]).read_text(encoding="utf-8").splitlines():
            e = json.loads(line)
            status[e["work_package_id"]] = e["status"]
    packages = []
    for p in P:
        packages.append({
            "id": p["id"], "parent_id": "skerry-vane", "role": p["role"], "owner": p["role"], "goal": p["goal"],
            "depends_on": p["deps"], "dependencies": p["deps"],
            "input_refs": [ref(x) for x in p["inputs"]], "input_revisions": {x: ref(x).split("@", 1)[1] for x in p["inputs"]},
            "output_paths": p["out"], "edit_scope": p["scope"], "write_scope": p["scope"],
            "budget": {"seconds": p["seconds"], "tool_calls": 1, "cost": 0}, "retry_limit": 0,
            "character_budget": {"triangles": BUD["triangles_max"], "texture_px": BUD["texture_edge_max"], "bones": BUD["bones_max"], "influences": 4, "clips": 3, "sockets": 4},
            "command": p["cmd"], "acceptance_checks": [f"python roles/gate.py {p['gate']}"], "acceptance_criteria": p["accept"],
            "status": status.get(p["id"], "planned"), "evidence_refs": [x for x in p["out"] if x.endswith(".json")], "evidence": ["out/execution-ledger.jsonl"]})
    write_json(ROOT / "character-work-packages.json", {"schema_version": "1.0", "character_id": bible()["id"], "packages": packages})
    print("PACKAGES", [(p["id"], p["status"]) for p in packages])


main()

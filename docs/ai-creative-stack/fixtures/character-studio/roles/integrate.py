"""Integrator, binding step: prove the effect manifest and the delivery GLB agree, then list the runtime bundle.

  python roles/integrate.py

Reads out/skerry.glb, vfx-event-manifest.json and the handoffs. Writes only handoff/integrator/. It parses the GLB
itself, so a wrong exporter setting or a renamed node shows up here and not in the page.
"""
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
from lib.common import HANDOFF, ROOT, read_json, rel, sha256, write_json  # noqa: E402


def glb_json(path):
    data = Path(path).read_bytes()
    n = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20:20 + n])


def main():
    man, rig = read_json(ROOT / "vfx-event-manifest.json"), read_json(HANDOFF / "rigger" / "handoff.json")
    glb = ROOT / man["source_glb"]["path"]
    js = glb_json(glb)
    names = [n.get("name") for n in js["nodes"]]
    parent = {c: i for i, n in enumerate(js["nodes"]) for c in n.get("children", [])}
    dur = {a["name"]: max(js["accessors"][s["input"]]["max"][0] for s in a["samplers"]) for a in js["animations"]}
    problems = []
    if sha256(glb) != man["source_glb"]["sha256"]:
        problems.append("manifest was written against another GLB")
    for s in man["sockets"]:
        if s["name"] not in names:
            problems.append(f"socket {s['name']} is not in the GLB")
            continue
        up = names[parent[names.index(s["name"])]]
        if up != s["parent_bone"]:
            problems.append(f"socket {s['name']} hangs on {up}, not {s['parent_bone']}")
    ids = {e["id"] for e in man["effects"]}
    socks = {s["name"] for s in man["sockets"]}
    running = {}
    order = {"liftoff": 0, "hover": 1, "landing": 2}
    for e in sorted(man["events"], key=lambda e: (order[e["action"]], e["time"])):
        if e["action"] not in dur:
            problems.append(f"{e['id']}: action is not in the GLB")
        elif not 0 <= e["time"] <= dur[e["action"]] + 1e-6:
            problems.append(f"{e['id']}: time is outside the clip")
        if e["effect"] not in ids:
            problems.append(f"{e['id']}: unknown effect {e['effect']}")
        problems += [f"{e['id']}: unknown socket {s}" for s in e["sockets"] if s not in socks]
        k = e["effect"]
        if e["lifecycle"] in ("start", "set", "loop"):
            running[k] = e["id"]
        elif e["lifecycle"] == "stop":
            if k not in running:
                problems.append(f"{e['id']}: stop before start")
            running.pop(k, None)
    still = {k: v for k, v in running.items() if k != "lens"}  # the lens stays lit at its resting level by design
    if still:
        problems.append(f"effects never stopped: {still}")
    if sorted(n for n in names if n in rig["export_bones"]) != sorted(rig["export_bones"]):
        problems.append("GLB bones differ from the bone map")
    if any(n and n.startswith("ctrl_") for n in names):
        problems.append("control bones leaked into the delivery GLB")
    files = ["index.html", "film.html", "vfx-event-manifest.json", rel(glb)] + sorted(rel(p) for p in (ROOT / "web").glob("*.js"))
    write_json(HANDOFF / "integrator" / "handoff.json", {
        "schema_version": "1.0", "role": "integrator", "step": "bind", "problems": problems, "clips": dur,
        "bundle": [{"path": f, "sha256": sha256(ROOT / f)} for f in files], "runtime": "three@0.187.0 from jsDelivr, ES modules, no build step"})
    print("INTEGRATE", len(files), "files", problems)
    return 1 if problems else 0


sys.exit(main())

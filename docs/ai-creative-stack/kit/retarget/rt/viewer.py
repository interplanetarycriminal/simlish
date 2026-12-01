"""A self-contained viewer page (Three.js r187 from jsDelivr, every GLB embedded)."""
import base64
import gzip
import json
from pathlib import Path

import numpy as np

from . import measure as M

TEMPLATE = Path(__file__).with_name("viewer_template.html")


def take(title, spec, base, glb):
    name = spec.get("clip", {}).get("name")
    sc = M.Scene(spec, base, glb, name)
    rep = M.measure(spec, base, glb, None, name)
    group, _, variant = (p.strip() for p in title.partition("::"))
    k = sc.leg("t") / sc.leg("s") if sc.leg("s") and sc.leg("t") else 1.0
    used = [v[0] for v in sc.roles.values()]
    at = {j: i for i, j in enumerate(used)}
    bones = []
    for role, (j, _, _) in sc.roles.items():
        up = next((a for a in M.ancestors(sc.src_parents, j) if a in at), None)
        if up is not None:
            bones.append([at[up], at[j], M.base_side(role)[1]])
    sole = min(float(np.percentile(sc.src[:, sc.roles[f"toe.{s}"][0], 1, 3], 2)) for s in "LR" if f"toe.{s}" in sc.roles) if "toe.L" in sc.roles else 0.0
    src = sc.src[:, used][:, :, :3, 3] - [0, sole, 0]  # two steps: a list and an int around a slice would reorder axes
    feet = {}
    for s in "LR":
        pts = M.contact_points(sc, s)
        nm = "toe" if "toe" in pts else "ankle"
        _, tgt, fl = pts[nm]
        feet[s] = {"path": np.round(tgt[:, [0, 2]], 5).tolist(), "spans": M.spans(fl)}
    n, lim, leg = rep["numbers"], rep["limits"], sc.leg("t") or 1
    status = {c["name"]: c["status"] for c in rep["checks"]}
    cls = lambda c: "good" if status.get(c) == "PASS" else "bad" if status.get(c) == "FAIL" else ""
    slide = n.get("slide", {})
    numbers = [["Worst foot slide", f"{slide.get('max_excursion_mm', 0):g} mm", cls("foot_slide")],
               ["as share of leg", f"{slide.get('max_excursion_legs', 0) * 100:.2f} %", cls("foot_slide")],
               ["Limit", f"{lim['slide'] * 100:g} %", ""],
               ["Contacts measured", str(slide.get("contacts", 0)), ""],
               ["Deepest below ground", f"{n.get('penetration_mm', 0):g} mm", cls("ground_penetration")],
               ["Largest bone stretch", "none" if status.get("bone_lengths") == "PASS" else "see report", cls("bone_lengths")],
               ["Gate", rep["overall_status"].replace("_", " ").lower(), "good" if rep["overall_status"] == "PASS" else "bad"]]
    rest_y = sc.rest_v[:, 1] if len(sc.rest_v) else sc.rest[:, 1, 3]
    hj = sc.roles["head"][0] if "head" in sc.roles else sc.roles["hips"][0]
    up = next((a for a in M.ancestors(sc.src_parents, hj) if a in at), hj)  # the head ball sits along neck to head
    tall = k * float(np.ptp(sc.src_rest[used, 1, 3]))
    span = k * float(np.linalg.norm(sc.src_rest[hj, :3, 3] - sc.src_rest[up, :3, 3])) or 1.0
    head = {"a": at[up], "b": at[hj], "u": 1 + 0.06 * tall / span, "r": 0.062 * tall}
    return {"group": group, "srcHead": head, "variant": variant or "take", "clip": sc.g.anim.get("name"), "fps": round(1 / float(np.median(np.diff(sc.times))), 3),
            "duration": float(sc.times[-1]), "k": k, "height": float(np.ptp(rest_y)), "ground": sc.ground, "unit": sc.ut, "basis": sc.Ct.tolist(),
            "note": "The stick figure is the source, scaled by the leg ratio.",
            "bones": bones, "src": np.round(k * src, 4).reshape(len(src), -1).tolist(),
            "hips": np.round(sc.world[:, sc.roles["hips"][1], :3, 3], 4).tolist(), "feet": feet, "numbers": numbers,
            "glb": base64.b64encode(gzip.compress(Path(glb).read_bytes(), 9, mtime=0)).decode()}


def write(page, items):
    data = {"takes": [take(*i) for i in items]}
    text = json.dumps(data, separators=(",", ":"), allow_nan=False).replace("</", "<\\/")
    Path(page).write_text(TEMPLATE.read_text(encoding="utf-8").replace("__DATA__", text), encoding="utf-8", newline="\n")

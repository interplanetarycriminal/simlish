#!/usr/bin/env python3
"""retarget: body motion (BVH or joint tracks) onto a target rig, baked and measured.

  python retarget.py inspect FILE                          joints, rest pose, extents, frame rate
  python retarget.py bake SPEC --out DIR [--no-lock]       bake, measure, write GLB, BVH, bone map, manifest, report
  python retarget.py check SPEC --glb BAKED.glb [--bvh BAKED.bvh] [--clip NAME] [--report FILE]
  python retarget.py sheet SPEC --glb BAKED.glb --out SHEET.png [--compare OTHER.glb] [--frames N]
  python retarget.py viewer PAGE.html TITLE SPEC BAKED.glb [TITLE SPEC BAKED.glb ...]

Exit codes: 0 PASS, 1 FAIL, 2 NEEDS_REVIEW (a required check is UNKNOWN), 3 bad input.
Numbers come from a second reader and a second forward kinematics (rt/independent.py), never from the solver.
Visual acceptance is a separate human gate and is always "pending" here.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rt import BadInput  # noqa: E402

EXIT = {"PASS": 0, "FAIL": 1, "NEEDS_REVIEW": 2}


def write_json(path, data):
    Path(path).write_text(json.dumps(data, indent=1, allow_nan=False) + "\n", encoding="utf-8", newline="\n")


def run_bake(spec, base, out, lock=None):
    """Bake one spec. Returns (report, paths)."""
    from rt import load, measure, output, solve
    if lock is not None:
        spec = {**spec, "contacts": {**spec.get("contacts", {}), "lock": lock}}
    src, tgt = load.Source(spec, base), load.Target(spec, base)
    b = solve.bake(spec, src, tgt)
    name = spec.get("clip", {}).get("name", src.path.stem)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    stem = f"{tgt.path.stem}_{name}"
    glb, bv = out / f"{stem}.glb", out / f"{stem}.bvh"
    output.write_glb(glb, b, tgt, name)
    output.write_bvh(bv, b, tgt)
    rep = measure.measure(spec, base, glb, bv, name)
    rep = {"tool": "kit/retarget", "spec": {"source": spec["source"]["file"], "target": spec["target"]["file"], "clip": name}, "lock": b.lock, **rep}
    bmap = out / f"{stem}.bone-map.json"
    write_json(bmap, output.bone_map(spec, src, tgt, b))
    man = output.manifest(spec, src, tgt, b, [glb, bv], bmap, rep["checks"], rep["overall_status"])
    write_json(out / f"{stem}.performance-manifest.json", man)
    write_json(out / f"{stem}.report.json", rep)
    return rep, {"glb": glb, "bvh": bv, "map": bmap, "manifest": out / f"{stem}.performance-manifest.json", "report": out / f"{stem}.report.json", "clip": name}


def print_report(rep):
    for c in rep["checks"]:
        print(f"{c['status']:8}{c['name']:24}{c['detail']}")
    print(f"{rep['overall_status']}  visual review: {rep['visual_review']}")


def inspect(path):
    import numpy as np
    from rt import bvh, load
    from rt.gltf import Glb
    p = Path(path)
    if p.suffix.lower() == ".bvh":
        m, info = bvh.read(p)
        sk, extra = m.skel, {"frames": m.frames, "frame_time": info["frame_time"], "fps": m.fps, "rotation_orders": sorted(set(info["orders"]))}
    elif p.suffix.lower() == ".glb":
        sk, _ = Glb.read(p).skeleton()
        extra = {}
    else:
        d = load.read_json(p, "file")
        if d.get("format") == "rig/1":
            sk, _ = load.rig_to_glb(d).skeleton()
            extra = {}
        else:
            m, _ = load.load_track(p)
            sk, extra = m.skel, {"frames": m.frames, "fps": m.fps}
    gp, _, gs = sk.rest_fk()
    ext = np.ptp(gp, axis=0)
    print(json.dumps({"file": p.name, **extra, "rest_extent_xyz": [round(float(x), 4) for x in ext],
                      "hint": "the longest axis is usually up; state units, up, forward and fps in the spec, they are never guessed"}, indent=1))
    for j, n in enumerate(sk.names):
        depth = len(sk.ancestors(j))
        print(f"{'  ' * depth}{n:{max(1, 34 - 2 * depth)}} {gp[j][0]:9.4f} {gp[j][1]:9.4f} {gp[j][2]:9.4f}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("inspect")
    p.add_argument("file")
    p = sub.add_parser("bake")
    p.add_argument("spec")
    p.add_argument("--out", required=True)
    p.add_argument("--no-lock", action="store_true", help="bake without contact locking")
    p = sub.add_parser("check")
    p.add_argument("spec")
    p.add_argument("--glb", required=True)
    p.add_argument("--bvh")
    p.add_argument("--clip")
    p.add_argument("--report")
    p = sub.add_parser("sheet")
    p.add_argument("spec")
    p.add_argument("--glb", required=True)
    p.add_argument("--compare")
    p.add_argument("--out", required=True)
    p.add_argument("--frames", type=int, default=8)
    p = sub.add_parser("viewer")
    p.add_argument("page")
    p.add_argument("items", nargs="+", help="TITLE SPEC GLB, repeated")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 3 if e.code else 0
    try:
        from rt import load
        if a.cmd == "inspect":
            inspect(a.file)
            return 0
        if a.cmd == "viewer":
            from rt import viewer
            if len(a.items) % 3:
                raise BadInput("viewer takes TITLE SPEC GLB triples")
            viewer.write(a.page, [(a.items[i], *load.read_spec(a.items[i + 1]), Path(a.items[i + 2])) for i in range(0, len(a.items), 3)])
            return 0
        spec, base = load.read_spec(a.spec)
        if a.cmd == "bake":
            rep, paths = run_bake(spec, base, a.out, False if a.no_lock else None)
            print_report(rep)
            print("wrote " + ", ".join(p.name for k, p in paths.items() if k != "clip"))
            return EXIT[rep["overall_status"]]
        if a.cmd == "check":
            from rt import measure
            rep = measure.measure(spec, base, a.glb, a.bvh, a.clip)
            print_report(rep)
            if a.report:
                write_json(a.report, {"tool": "kit/retarget", **rep})
            return EXIT[rep["overall_status"]]
        from rt import sheet
        sheet.write(a.out, spec, base, Path(a.glb), Path(a.compare) if a.compare else None, a.frames)
        return 0
    except BadInput as e:
        print(f"bad input: {e}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())

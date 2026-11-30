#!/usr/bin/env python3
"""worldkit: one world manifest to a GLB, measured back from the file and walked.

  python worldkit.py validate world.json
  python worldkit.py upgrade package-manifest.json --out world.json
  python worldkit.py build world.json --out dir [--no-inline]
  python worldkit.py measure world.json --build dir
  python worldkit.py walk world.json --build dir [--radius 0.25 --height 1.75 --step 0.2 --slope 35 --cell 0.05]
  python worldkit.py check world.json --out dir        all four, one report

Exit codes: 0 pass, 1 fail, 2 needs review (a required fact is unknown), 3 bad input.
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wk import build as wbuild  # noqa: E402
from wk import manifest, measure, readback, walk as wwalk  # noqa: E402
from wk.manifest import BadInput, tkterrain  # noqa: E402

EXIT = {"PASS": 0, "FAIL": 1, "UNKNOWN": 2}


def worst(*s):
    return "FAIL" if "FAIL" in s else "UNKNOWN" if "UNKNOWN" in s else "PASS"


def write(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(tkterrain.jsonable(obj), indent=1, allow_nan=False) + "\n", encoding="utf-8", newline="\n")


def show(title, status, items, verbose=False):
    print(f"{status:8} {title}")
    for c in items:
        st = c.get("status") or c.get("level")
        if verbose or st not in ("PASS", "N/A"):
            extra = c.get("message") or c.get("reason") or {k: v for k, v in c.items() if k not in ("name", "status", "reason") and v is not None}
            print(f"  {st:8} {c.get('name') or c.get('code')}: {extra}")


def load(path):
    path = Path(path)
    m = manifest.load(path)
    rep, w = manifest.validate(m, path.parent)
    return m, rep, w


def do_validate(a):
    m, rep, w = load(a.manifest)
    show(f"validate {Path(a.manifest).name}", rep.status, rep.items, a.verbose)
    if a.out:
        write(a.out, {"status": rep.status, "items": rep.items})
    return EXIT[rep.status]


def do_upgrade(a):
    m = manifest.upgrade(manifest.load(a.manifest), a.world_id)
    write(a.out, m)
    for n in m["extras"]["upgrade_notes"]:
        print(f"  note: {n}")
    rep, _ = manifest.validate(m, Path(a.out).parent)
    show(f"upgraded to {Path(a.out).name}", rep.status, rep.items)
    return EXIT[rep.status]


def run_build(w, out, inline):
    t = time.time()
    rec = wbuild.build(w, out, inline)
    print(f"built {rec['glb']['bytes'] / 1000:.0f} kB in {time.time() - t:.1f} s" + (f", {len(rec['unbuilt'])} assets not built" if rec["unbuilt"] else ""))
    return rec


def do_build(a):
    m, rep, w = load(a.manifest)
    show(f"validate {Path(a.manifest).name}", rep.status, rep.items)
    if rep.status == "FAIL":
        return 1
    rec = run_build(w, Path(a.out), not a.no_inline)
    return 2 if rec["unbuilt"] or rep.status == "UNKNOWN" else 0


def run_measure(w, d):
    f = d / "build.json"
    ck, stats = measure.measure(w, d / "world.glb", json.loads(f.read_text(encoding="utf-8")) if f.is_file() else None)
    return ck, stats


def do_measure(a):
    m, rep, w = load(a.manifest)
    if rep.status == "FAIL":
        show("validate", rep.status, rep.items)
        return 1
    ck, stats = run_measure(w, Path(a.build))
    show("measure", ck.status, ck.items, a.verbose)
    write(a.out or Path(a.build) / "measure.json", {"status": ck.status, "stats": stats, "checks": ck.items})
    return EXIT[ck.status]


def agent_flags(a):
    return {k: v for k, v in (("radius_m", a.radius), ("height_m", a.height), ("max_step_m", a.step), ("max_slope_deg", a.slope)) if v is not None}


def run_walk(w, d, agent, cell):
    t = time.time()
    ck, out, sf = wwalk.walk(w, d, agent, cell)
    out["seconds"] = round(time.time() - t, 1)
    if sf is not None:
        wwalk.picture(sf, out, d / "walk.png", w)
    return ck, out


def do_walk(a):
    m, rep, w = load(a.manifest)
    if rep.status == "FAIL":
        show("validate", rep.status, rep.items)
        return 1
    ck, out = run_walk(w, Path(a.build), agent_flags(a), a.cell)
    show(f"walk ({out.get('nodes', 0)} nodes, {out['cell_m']} m cells)", ck.status, ck.items, a.verbose)
    write(a.out or Path(a.build) / "walk.json", {"status": ck.status, **out, "checks": ck.items})
    return EXIT[ck.status]


def do_check(a):
    m, rep, w = load(a.manifest)
    d = Path(a.out)
    show(f"validate {Path(a.manifest).name}", rep.status, rep.items, a.verbose)
    res = {"manifest": Path(a.manifest).name, "manifest_sha256": manifest.sha256(a.manifest), "validate": {"status": rep.status, "items": rep.items}}
    if rep.status == "FAIL":
        write(d / "report.json", {"status": "FAIL", **res})
        return 1
    rec = run_build(w, d, not a.no_inline)
    ck, stats = run_measure(w, d)
    show("measure", ck.status, ck.items, a.verbose)
    wk, out = run_walk(w, d, agent_flags(a), a.cell)
    show(f"walk ({out.get('nodes', 0)} nodes, {out['cell_m']} m cells)", wk.status, wk.items, a.verbose)
    st = worst(rep.status, ck.status, wk.status, "UNKNOWN" if rec["unbuilt"] else "PASS")
    write(d / "report.json", {"status": st, **res, "build": {"glb": rec["glb"], "unbuilt": rec["unbuilt"]}, "measure": {"status": ck.status, "stats": stats, "checks": ck.items}, "walk": {"status": wk.status, **out, "checks": wk.items}, "visual_review": "pending"})
    print(st)
    return EXIT[st]


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        print(f"error: {message}", file=sys.stderr)
        raise SystemExit(3)


def main(argv=None):
    p = Parser(prog="worldkit")
    s = p.add_subparsers(dest="cmd", required=True, parser_class=Parser)

    def cmd(name, fn, *flags):
        q = s.add_parser(name)
        q.add_argument("manifest")
        q.add_argument("--verbose", action="store_true")
        for f in flags:
            f(q)
        q.set_defaults(fn=fn)
    out = lambda req: lambda q: q.add_argument("--out", required=req)
    bd = lambda q: q.add_argument("--build", required=True)
    inl = lambda q: q.add_argument("--no-inline", action="store_true", help="viewer fetches world.glb instead of holding it")

    def ag(q):
        for k in ("radius", "height", "step", "slope", "cell"):
            q.add_argument(f"--{k}", type=float)
    cmd("validate", do_validate, out(False))
    cmd("upgrade", do_upgrade, out(True), lambda q: q.add_argument("--world-id", default="upgraded-world"))
    cmd("build", do_build, out(True), inl)
    cmd("measure", do_measure, bd, out(False))
    cmd("walk", do_walk, bd, out(False), ag)
    cmd("check", do_check, out(True), inl, ag)
    a = p.parse_args(argv)
    try:
        return a.fn(a)
    except (BadInput, readback.ReadError, wbuild.BuildError) as e:
        print(f"ERROR: {e}")
        return 3
    except (OSError, ValueError) as e:
        print(f"ERROR: {type(e).__name__}: {e}")
        return 3


if __name__ == "__main__":
    sys.exit(main())

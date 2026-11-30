#!/usr/bin/env python3
"""terrainkit: elevation grids to metric heightfields, terrain tiles and printable solids.

  python terrainkit.py info grid.tif
  python terrainkit.py convert grid.tif --out hf.npy [--crs EPSG:4326 --vertical-unit m --vertical-datum EGM96 --frame enu|utm --spacing 10 --nodata fail|hole|fill --fill-method nearest --exaggeration 1]
  python terrainkit.py generate --kind hills --size 129x129 --spacing 1 --seed 7 --out hf.npy
  python terrainkit.py shade hf.npy --out shade.png [--slope slope.png]
  python terrainkit.py tiles hf.npy --cells 32 --lod 1,2,4 --join stitch|skirt --out dir
  python terrainkit.py print hf.npy --scale 5000 --bed 200x200 --base 4 --out dir
  python terrainkit.py check-print dir --name terrain

Exit codes: 0 pass, 1 fail, 2 needs review (a fact is unknown), 3 bad input.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tk import grids, solid, terrain  # noqa: E402
from tk.grids import GridError, Unknown  # noqa: E402
from tk.terrain import Heightfield, jsonable  # noqa: E402


def wh(t, f=float):
    a = [f(v) for v in t.lower().split("x")]
    return a * 2 if len(a) == 1 else a


def load_grid(a):
    g = grids.read(a.input, getattr(a, "format", None), spacing=wh(a.grid_spacing) if getattr(a, "grid_spacing", None) else None,
                   origin=[float(v) for v in a.grid_origin.split(",")] if getattr(a, "grid_origin", None) else None, row_order=getattr(a, "row_order", None), nodata=getattr(a, "nodata_value", None))
    return g


def cmd_info(a):
    g = load_grid(a)
    d = g.data
    print(json.dumps(jsonable({"file": g.source["file"], "size": [g.shape[1], g.shape[0]], "northwest_post": [g.x0, g.y0], "spacing": [g.dx, g.dy], "extent_posts": g.extent(), "crs": g.crs,
                               "vertical": g.vertical, "looks_like_degrees": g.looks_like_degrees(), "source": g.source, "notes": g.notes,
                               "nodata_posts": int((~np.isfinite(d)).sum()), "min": np.nanmin(d) if np.isfinite(d).any() else None, "max": np.nanmax(d) if np.isfinite(d).any() else None}), indent=2))
    return 2 if g.crs["kind"] == "unknown" or g.vertical["to_m"] is None else 0


def cmd_convert(a):
    g = grids.declare_crs(load_grid(a), a.crs, a.vertical_unit, a.vertical_datum)
    origin = None
    if a.origin:
        v = [float(x) for x in a.origin.split(",")]
        origin = {"lat": v[0], "lon": v[1], "height": v[2] if len(v) > 2 else 0.0}
    elif a.height is not None:
        origin = {"height": a.height, **({"lat": (g.extent()[1] + g.extent()[3]) / 2, "lon": (g.extent()[0] + g.extent()[2]) / 2} if g.crs["kind"] == "geographic" else {})}
    hf = terrain.to_local(g, a.spacing, origin, a.frame, curvature=a.curvature)
    hf.z, rec = terrain.apply_nodata(hf.z, a.nodata, a.fill_method, a.fill_value, hf.spacing)
    hf.meta["nodata"] = rec
    if a.exaggeration != 1:
        hf = terrain.exaggerate(hf, a.exaggeration)
    for k in ("license", "attribution", "source_name"):
        if getattr(a, k):
            hf.meta.setdefault("rights", {})[k] = getattr(a, k)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    rec = hf.save(a.out)
    print(f"{rec['file']}: {rec['size'][0]} x {rec['size'][1]} posts, spacing {hf.spacing[0]:.4f} x {hf.spacing[1]:.4f} m, heights {np.nanmin(hf.z):.2f} to {np.nanmax(hf.z):.2f} m")
    if g.crs["kind"] in ("geographic", "projected") and not hf.meta.get("rights", {}).get("attribution"):
        print("UNKNOWN: geographic data without --license and --attribution; do not publish it")
        return 2
    return 0


def cmd_generate(a):
    hf = terrain.generate(a.kind, [int(v) for v in wh(a.size, int)], a.spacing, a.seed, scale=a.scale, amplitude=a.amplitude, octaves=a.octaves)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    rec = hf.save(a.out)
    print(f"{rec['file']}: sha256 {rec['sha256'][:16]}, heights {hf.z.min():.2f} to {hf.z.max():.2f} m")
    return 0


def cmd_shade(a):
    from PIL import Image
    hf = Heightfield.load(a.input)
    img = lambda v: Image.fromarray(np.nan_to_num(np.clip(v, 0, 255)).astype(np.uint8)[::-1])
    img(terrain.hillshade(hf, a.azimuth, a.altitude) * 255).save(a.out)
    if a.slope:
        img(terrain.slope_aspect(hf)[0] / 90 * 255).save(a.slope)
    return 0


def lod_plan(tiles, steps):
    """One LOD per tile: coarser away from the first corner, neighbors never more than one level apart."""
    return {(t["col"], t["row"]): steps[min(max(t["col"], t["row"]), len(steps) - 1)] for t in tiles}


def cmd_tiles(a):
    hf = Heightfield.load(a.input)
    steps = [int(v) for v in a.lod.split(",")]
    tiles = terrain.split_tiles(hf, a.cells)
    use = lod_plan(tiles, steps)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    meshes, rec = {}, {"tool": "terrainkit", "join": a.join, "vertical_exaggeration": hf.meta.get("vertical_exaggeration", 1.0), "tiles": [], "seams": []}
    for t in tiles:
        c, r, s = t["col"], t["row"], use[(t["col"], t["row"])]
        nb = {"west": use.get((c - 1, r)), "east": use.get((c + 1, r)), "south": use.get((c, r - 1)), "north": use.get((c, r + 1))}
        V, F = terrain.grid_mesh(t["hf"], s, {k: v for k, v in nb.items() if v} if a.join == "stitch" else None, a.skirt if a.join == "skirt" else 0.0)
        meshes[(c, r)] = (V, F, t)
        write_ply(out / f"{t['id']}_lod{s}.ply", V, F)
        rec["tiles"].append({"id": t["id"], "step": s, "triangles": len(F), "extent": t["hf"].extent(), "lod_error_m": terrain.lod_error(t["hf"], s)})
    bad = False
    for (c, r), (V, F, t) in meshes.items():
        for dc, dr, ax in ((1, 0, 0), (0, 1, 1)):
            o = meshes.get((c + dc, r + dr))
            if o:
                m = terrain.measure_seam((V, F), (o[0], o[1]), ax, t["hf"].extent()[2 + ax])
                m.update(a=t["id"], b=o[2]["id"])
                rec["seams"].append(m)
                bad |= m["gap_m"] is None or m["open_m"] > 1e-6
    (out / "tiles.json").write_text(json.dumps(jsonable(rec), indent=2) + "\n", encoding="utf-8", newline="\n")
    worst = max((s["open_m"] or 0 for s in rec["seams"]), default=0)
    print(f"{len(tiles)} tiles, {sum(t['triangles'] for t in rec['tiles'])} triangles, worst open crack {worst:.6f} m: {'FAIL' if bad else 'PASS'}")
    return 1 if bad else 0


def write_ply(path, V, F):
    f = np.zeros(len(F), np.dtype([("n", "u1"), ("i", "<i4", 3)]))
    f["n"], f["i"] = 3, F
    head = f"ply\nformat binary_little_endian 1.0\ncomment meters, ENU\nelement vertex {len(V)}\nproperty double x\nproperty double y\nproperty double z\nelement face {len(F)}\nproperty list uchar int vertex_indices\nend_header\n"
    Path(path).write_bytes(head.encode() + np.asarray(V, "<f8").tobytes() + f.tobytes())


def cmd_print(a):
    hf = Heightfield.load(a.input)
    asm = solid.print_tiles(hf, a.out, a.name, a.scale, wh(a.bed), a.base, a.min_thickness, a.exaggeration, not a.no_slots, rights=hf.meta.get("rights"))
    print(f"{asm['columns']} x {asm['rows']} tiles, {asm['size_mm'][0]:.1f} x {asm['size_mm'][1]:.1f} x {asm['size_mm'][2]:.1f} mm assembled")
    return report(solid.check_tiles(a.out, a.name), Path(a.out) / f"{a.name}_check.json")


def cmd_check_print(a):
    return report(solid.check_tiles(a.input, a.name), Path(a.input) / f"{a.name}_check.json")


def report(rep, path):
    path.write_text(json.dumps(rep, indent=2) + "\n", encoding="utf-8", newline="\n")
    for c in rep["checks"]:
        if c["status"] != "PASS":
            print(c["status"], c["name"], {k: v for k, v in c.items() if k not in ("name", "status")})
    print(f"{rep['status']}: {sum(c['status'] == 'PASS' for c in rep['checks'])}/{len(rep['checks'])} checks")
    return {"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[rep["status"]]


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        print(f"error: {message}", file=sys.stderr)
        raise SystemExit(3)


def main(argv=None):
    p = Parser(prog="terrainkit", description="Elevation grids to heightfields, tiles and printable solids")
    sub = p.add_subparsers(dest="cmd", required=True, parser_class=Parser)

    def gridargs(q):
        q.add_argument("input")
        q.add_argument("--format", choices=["asc", "csv", "npy", "tif"])
        q.add_argument("--grid-spacing")
        q.add_argument("--grid-origin")
        q.add_argument("--row-order", choices=["south_first", "north_first"])
        q.add_argument("--nodata-value", type=float)
    q = sub.add_parser("info")
    gridargs(q)
    q = sub.add_parser("convert")
    gridargs(q)
    q.add_argument("--out", required=True)
    q.add_argument("--crs")
    q.add_argument("--vertical-unit")
    q.add_argument("--vertical-datum")
    q.add_argument("--frame", choices=["enu", "utm"])
    q.add_argument("--origin", help="lat,lon[,height]")
    q.add_argument("--height", type=float, help="height that becomes z = 0")
    q.add_argument("--spacing", type=float)
    q.add_argument("--curvature", choices=["omit", "include"], default="omit")
    q.add_argument("--nodata", choices=["fail", "hole", "fill"], default="fail")
    q.add_argument("--fill-method", choices=["nearest", "linear", "constant"])
    q.add_argument("--fill-value", type=float)
    q.add_argument("--exaggeration", type=float, default=1.0)
    q.add_argument("--license")
    q.add_argument("--attribution")
    q.add_argument("--source-name")
    q = sub.add_parser("generate")
    q.add_argument("--kind", default="hills")
    q.add_argument("--size", default="129x129")
    q.add_argument("--spacing", type=float, default=1.0)
    q.add_argument("--seed", type=int, required=True)
    q.add_argument("--scale", type=float, default=40.0)
    q.add_argument("--amplitude", type=float, default=8.0)
    q.add_argument("--octaves", type=int, default=5)
    q.add_argument("--out", required=True)
    q = sub.add_parser("shade")
    q.add_argument("input")
    q.add_argument("--out", required=True)
    q.add_argument("--slope")
    q.add_argument("--azimuth", type=float, default=315)
    q.add_argument("--altitude", type=float, default=45)
    q = sub.add_parser("tiles")
    q.add_argument("input")
    q.add_argument("--out", required=True)
    q.add_argument("--cells", type=int, default=32)
    q.add_argument("--lod", default="1,2,4")
    q.add_argument("--join", choices=["stitch", "skirt", "none"], default="stitch")
    q.add_argument("--skirt", type=float, default=2.0)
    q = sub.add_parser("print")
    q.add_argument("input")
    q.add_argument("--out", required=True)
    q.add_argument("--name", default="terrain")
    q.add_argument("--scale", type=float, required=True, help="denominator: 5000 means 1:5000")
    q.add_argument("--bed", default="200x200")
    q.add_argument("--base", type=float, default=4.0)
    q.add_argument("--min-thickness", type=float, default=2.0)
    q.add_argument("--exaggeration", type=float, default=1.0)
    q.add_argument("--no-slots", action="store_true")
    q = sub.add_parser("check-print")
    q.add_argument("input")
    q.add_argument("--name", default="terrain")
    a = p.parse_args(argv)
    try:
        return {"info": cmd_info, "convert": cmd_convert, "generate": cmd_generate, "shade": cmd_shade, "tiles": cmd_tiles, "print": cmd_print, "check-print": cmd_check_print}[a.cmd](a)
    except Unknown as e:
        print(f"UNKNOWN: {e}")
        return 2
    except GridError as e:
        print(f"ERROR: {e}")
        return 3
    except (OSError, ValueError, KeyError) as e:
        print(f"ERROR: {type(e).__name__}: {e}")
        return 3


if __name__ == "__main__":
    sys.exit(main())

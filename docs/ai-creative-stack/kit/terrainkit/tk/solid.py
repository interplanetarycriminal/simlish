"""Printable terrain solids: a closed block under a heightfield, cut to a printer bed, with slots for loose joining keys.

Units are millimeters in the STL. An STL stores neither units nor a CRS, so every file gets a JSON sidecar.
"""
import json
import struct
import sys
from pathlib import Path

import numpy as np

from .grids import GridError
from .terrain import jsonable, sha256

KIT = Path(__file__).resolve().parents[2]


def block(top, dx, dy, level):
    """Closed mesh under a post grid. top: (ny, nx) heights; level: (ny-1, nx-1) bottom height of each cell.
    Every vertex is shared, so the mesh is watertight by index, steps in the bottom included."""
    ny, nx = top.shape
    ids, V = {}, []

    def vid(i, j, z=None):
        k = (i, j, z)
        if k not in ids:
            ids[k] = len(V)
            V.append((i * dx, j * dy, top[j, i] if z is None else z))
        return ids[k]
    F = []
    for j in range(ny - 1):
        for i in range(nx - 1):
            a, b, c, d = vid(i, j), vid(i + 1, j), vid(i + 1, j + 1), vid(i, j + 1)
            F += [(a, b, c), (a, c, d)]
            z = float(level[j, i])
            a, b, c, d = vid(i, j, z), vid(i + 1, j, z), vid(i + 1, j + 1, z), vid(i, j + 1, z)
            F += [(a, c, b), (a, d, c)]

    def rise(i, j, lo, hi):
        """Vertices of the vertical edge at post (i, j) from lo to hi (None = the top), with every step in between."""
        zs = {float(level[b, a]) for b in (j - 1, j) for a in (i - 1, i) if 0 <= a < nx - 1 and 0 <= b < ny - 1}
        end = np.inf if hi is None else hi
        mid = sorted(z for z in zs if lo < z < end)
        return [vid(i, j, lo)] + [vid(i, j, z) for z in mid] + [vid(i, j) if hi is None else vid(i, j, hi)]

    def wall(p, q, lo, hi):
        """Wall whose outward side is on the right of p to q seen from above."""
        L, R = rise(*p, lo, hi), rise(*q, lo, hi)
        a = b = 0
        while a < len(L) - 1 or b < len(R) - 1:
            if b < len(R) - 1 and (a == len(L) - 1 or b * (len(L) - 1) <= a * (len(R) - 1)):
                F.append((L[a], R[b], R[b + 1]))
                b += 1
            else:
                F.append((L[a], R[b], L[a + 1]))
                a += 1
    for i in range(nx - 1):
        wall((i, 0), (i + 1, 0), float(level[0, i]), None)
        wall((i + 1, ny - 1), (i, ny - 1), float(level[-1, i]), None)
    for j in range(ny - 1):
        wall((0, j + 1), (0, j), float(level[j, 0]), None)
        wall((nx - 1, j), (nx - 1, j + 1), float(level[j, -1]), None)
    for j in range(ny - 1):
        for i in range(nx - 1):
            z = float(level[j, i])
            if i + 1 < nx - 1 and level[j, i + 1] != z:
                w = float(level[j, i + 1])
                # solid on the low side, air on the high side
                (wall((i + 1, j), (i + 1, j + 1), z, w) if w > z else wall((i + 1, j + 1), (i + 1, j), w, z))
            if j + 1 < ny - 1 and level[j + 1, i] != z:
                w = float(level[j + 1, i])
                (wall((i + 1, j + 1), (i, j + 1), z, w) if w > z else wall((i, j + 1), (i + 1, j + 1), w, z))
    return np.array(V), np.array(F)


def write_stl(path, V, F):
    T = np.asarray(V, np.float32)[F]
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]).astype(np.float64)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-30)
    rec = np.zeros(len(F), np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))
    rec["n"], rec["v"] = n, T
    Path(path).write_bytes(b"terrainkit binary STL, millimeters, see the JSON sidecar".ljust(80, b" ") + struct.pack("<I", len(F)) + rec.tobytes())


def read_stl(path):
    raw = Path(path).read_bytes()
    n = struct.unpack_from("<I", raw, 80)[0]
    if len(raw) != 84 + 50 * n:
        raise GridError(f"{Path(path).name} is not a binary STL")
    T = np.frombuffer(raw, np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]), offset=84)["v"].astype(np.float64)
    V, inv = np.unique(T.reshape(-1, 3), axis=0, return_inverse=True)
    return V, inv.reshape(-1, 3)


def plan(hf, scale, bed, base_mm, exaggeration, slot=None):
    """Cells per tile and the print numbers, before any mesh is made."""
    k = 1000.0 / scale
    cell = (hf.spacing[0] * k, hf.spacing[1] * k)
    per = [int(np.floor(bed[a] / cell[a] + 1e-9)) for a in (0, 1)]
    if min(per) < 2:
        raise GridError(f"one cell prints {cell[0]:.1f} x {cell[1]:.1f} mm, too large for a {bed[0]} x {bed[1]} mm bed")
    return k, cell, per


def print_tiles(hf, out, name, scale, bed=(200.0, 200.0), base_mm=4.0, min_thickness_mm=2.0, exaggeration=1.0, slots=True, slot_mm=(8.0, 6.0, 2.0), key_clearance_mm=0.2, rights=None):
    """Write one STL and one JSON per tile, plus a joining key. Returns the assembly record.

    slot_mm: (width along the joint, depth into the tile, height). Widths snap to whole cells and the real size is recorded."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    if not np.isfinite(hf.z).all():
        raise GridError("nodata in a printable solid; fill it under a declared policy first")
    if scale <= 0 or base_mm <= 0 or exaggeration <= 0:
        raise GridError("scale, base and exaggeration must be positive")
    k, cell, per = plan(hf, scale, bed, base_mm, exaggeration)
    zmin = float(hf.z.min())
    top = (hf.z - zmin) * k * exaggeration + base_mm
    ny, nx = hf.shape
    cols, rows = int(np.ceil((nx - 1) / per[0])), int(np.ceil((ny - 1) / per[1]))
    cuts_x = np.round(np.linspace(0, nx - 1, cols + 1)).astype(int)      # even tiles, not one thin leftover
    cuts_y = np.round(np.linspace(0, ny - 1, rows + 1)).astype(int)
    use_slots = slots and (cols > 1 or rows > 1)
    sw, sd, sh = slot_mm
    if use_slots and base_mm - sh < min_thickness_mm - 1e-9:
        raise GridError(f"a {sh} mm slot in a {base_mm} mm base leaves {base_mm - sh} mm, under the {min_thickness_mm} mm minimum")
    if base_mm < min_thickness_mm - 1e-9:
        raise GridError(f"a {base_mm} mm base is under the {min_thickness_mm} mm minimum")
    nw = [max(1, int(round(sw / c))) for c in cell]    # slot width in cells along x and along y
    nd = [max(1, int(round(sd / c))) for c in cell]    # slot depth in cells into x and into y
    tiles = []
    for r in range(rows):
        for c in range(cols):
            i0, i1, j0, j1 = cuts_x[c], cuts_x[c + 1], cuts_y[r], cuts_y[r + 1]
            t = top[j0:j1 + 1, i0:i1 + 1]
            level = np.zeros((j1 - j0, i1 - i0))
            cut = []
            if use_slots:
                mj, mi = (j1 - j0 - nw[1]) // 2, (i1 - i0 - nw[0]) // 2
                if min(mj, mi) < 1 or nd[0] >= (i1 - i0) or nd[1] >= (j1 - j0):
                    raise GridError("a tile has too few cells for a joining slot; use a finer grid or slots=False")
                for edge, there, sl in (("west", c > 0, (slice(mj, mj + nw[1]), slice(0, nd[0]))), ("east", c < cols - 1, (slice(mj, mj + nw[1]), slice(-nd[0], None))),
                                        ("south", r > 0, (slice(0, nd[1]), slice(mi, mi + nw[0]))), ("north", r < rows - 1, (slice(-nd[1], None), slice(mi, mi + nw[0])))):
                    if there:
                        level[sl] = sh
                        cut.append(edge)
            V, F = block(t, cell[0], cell[1], level)
            fn = f"{name}_c{c}_r{r}.stl"
            write_stl(out / fn, V, F)
            rec = {"tool": "terrainkit", "file": fn, "sha256": sha256(out / fn), "units": "mm", "up_axis": "+Z", "x": "east", "y": "north", "handedness": "right",
                   "horizontal_scale": f"1:{scale:g}", "scale_denominator": float(scale), "vertical_exaggeration_print": float(exaggeration),
                   "vertical_exaggeration_source": hf.meta.get("vertical_exaggeration", 1.0), "base_mm": base_mm, "lowest_ground_m": zmin,
                   "tile": {"column": c, "row": r, "columns": cols, "rows": rows, "offset_mm": [float(i0 * cell[0]), float(j0 * cell[1]), 0.0]},
                   "size_mm": [float((i1 - i0) * cell[0]), float((j1 - j0) * cell[1]), float(t.max())], "bed_mm": list(bed), "slots": cut,
                   "expected_volume_mm3": column_volume(t, level, *cell), "min_thickness_mm": float(min((np.minimum.reduce([t[:-1, :-1], t[1:, :-1], t[:-1, 1:], t[1:, 1:]]) - level).min(), np.inf)),
                   "ground_extent_m": [float(hf.xs()[i0]), float(hf.ys()[j0]), float(hf.xs()[i1]), float(hf.ys()[j1])],
                   "georeference": {q: hf.meta[q] for q in ("crs", "local_crs", "origin", "vertical", "source_extent") if q in hf.meta},
                   "rights": rights or {}, "note": "STL has no units and no CRS. This sidecar is the only record of both."}
            (out / fn).with_suffix(".json").write_text(json.dumps(jsonable(rec), indent=2) + "\n", encoding="utf-8", newline="\n")
            tiles.append(rec)
    key = None
    if use_slots:
        cl = key_clearance_mm
        w, d = nw[1] * cell[1], nd[0] * cell[0]
        kx, ky, kz = 2 * d - 2 * cl, w - 2 * cl, sh - cl
        V, F = block(np.full((2, 2), kz), kx, ky, np.zeros((1, 1)))
        write_stl(out / f"{name}_key.stl", V, F)
        kx2, ky2 = nw[0] * cell[0] - 2 * cl, 2 * nd[1] * cell[1] - 2 * cl
        key = {"file": f"{name}_key.stl", "sha256": sha256(out / f"{name}_key.stl"), "units": "mm", "size_mm": [kx, ky, kz], "clearance_mm": cl,
               "slot_mm": {"width": w, "depth": d, "height": sh}, "fits": "both directions" if abs(kx - ky2) < 1e-9 and abs(ky - kx2) < 1e-9 else "east-west joints",
               "count": rows * (cols - 1) + cols * (rows - 1)}
        (out / f"{name}_key.json").write_text(json.dumps(jsonable(key), indent=2) + "\n", encoding="utf-8", newline="\n")
    asm = {"tool": "terrainkit", "name": name, "columns": cols, "rows": rows, "scale_denominator": float(scale), "size_mm": [(nx - 1) * cell[0], (ny - 1) * cell[1], float(top.max())],
           "min_thickness_required_mm": min_thickness_mm, "tiles": [t["file"] for t in tiles], "key": key}
    (out / f"{name}_assembly.json").write_text(json.dumps(jsonable(asm), indent=2) + "\n", encoding="utf-8", newline="\n")
    return {**asm, "records": tiles}


def column_volume(t, level, dx, dy):
    """Exact volume of the block: each cell is two triangular prisms with slanted tops."""
    lo = (t[:-1, :-1] + t[:-1, 1:] + t[1:, 1:]) / 3 + (t[:-1, :-1] + t[1:, 1:] + t[1:, :-1]) / 3
    return float(((lo / 2 - level) * dx * dy).sum())


# ----------------------------------------------------------------------------- measured from the files

def check_tiles(folder, name):
    """Measure the written files: sidecar hash, closed and consistent mesh, size, volume, thickness, bed, joints, self-intersection."""
    import trimesh
    sys.path.insert(0, str(KIT / "meshgate"))
    import meshgate as mg
    folder = Path(folder)
    asm = json.loads((folder / f"{name}_assembly.json").read_text(encoding="utf-8"))
    checks, loaded = [], {}

    def add(n, ok, **d):
        checks.append({"name": n, "status": "UNKNOWN" if ok is None else "PASS" if ok else "FAIL", **jsonable(d)})
    for fn in asm["tiles"]:
        side = folder / Path(fn).with_suffix(".json")
        if not side.is_file():
            add(f"{fn}: sidecar", False, reason="no JSON sidecar: the units and the scale of this STL are unknown")
            continue
        rec = json.loads(side.read_text(encoding="utf-8"))
        if not (folder / fn).is_file():
            add(f"{fn}: file", False, reason="missing")
            continue
        add(f"{fn}: sidecar", sha256(folder / fn) == rec["sha256"] and rec.get("units") == "mm" and rec.get("scale_denominator", 0) > 0, units=rec.get("units"), scale=rec.get("horizontal_scale"))
        V, F = read_stl(folder / fn)
        loaded[(rec["tile"]["column"], rec["tile"]["row"])] = (V, F, rec)
        size = np.ptp(V, axis=0)
        add(f"{fn}: size", bool(np.abs(size - rec["size_mm"]).max() < 2e-3), size_mm=size, declared_mm=rec["size_mm"])
        add(f"{fn}: bed", bool((size[:2] <= np.array(rec["bed_mm"]) + 1e-6).all()), bed_mm=rec["bed_mm"])
        m = trimesh.Trimesh(V, F, process=False)
        add(f"{fn}: watertight (trimesh)", bool(m.is_watertight and m.is_winding_consistent and m.volume > 0), volume_mm3=float(m.volume))
        add(f"{fn}: volume", abs(m.volume - rec["expected_volume_mm3"]) <= 1e-4 * rec["expected_volume_mm3"], measured_mm3=float(m.volume), column_sum_mm3=rec["expected_volume_mm3"])
        thick = vertical_thickness(V, F)
        add(f"{fn}: thickness", thick is not None and thick >= asm["min_thickness_required_mm"] - 1e-3, measured_mm=thick, required_mm=asm["min_thickness_required_mm"])
        rep = mg.check_file(folder / fn, {"metres_per_unit": 0.001, "up_axis": "+Z", "profile": "closed", "frame": "world_aabb", "bounds_m": [float(s) / 1000 for s in rec["size_mm"]],
                                          "tolerance_abs_m": 2e-6, "expected_components": 1, "expected_volume_m3": None,
                                          "required_checks": ["numeric_hygiene", "dimensions", "edge_incidence", "winding", "degeneracy", "connectivity", "self_intersection", "solid"]})
        gates = {g: rep["gates"][g]["status"] for g in ("edge_incidence", "winding", "degeneracy", "connectivity", "self_intersection", "solid")} if "gates" in rep else {}
        st = [v for v in gates.values()]
        add(f"{fn}: meshgate", None if not st else False if "FAIL" in st else None if "UNKNOWN" in st else True, gates=gates)
    for (c, r), (V, F, rec) in loaded.items():
        for dc, dr, axis in ((1, 0, 0), (0, 1, 1)):
            o = loaded.get((c + dc, r + dr))
            if not o:
                continue
            A = V + np.array(rec["tile"]["offset_mm"])
            B = o[0] + np.array(o[2]["tile"]["offset_mm"])
            plane = A[:, axis].max()
            pa = {tuple(np.round(p[[1 - axis, 2]], 3)) for p in A[np.abs(A[:, axis] - plane) < 1e-3]}
            pb = {tuple(np.round(p[[1 - axis, 2]], 3)) for p in B[np.abs(B[:, axis] - plane) < 1e-3]}
            from scipy.spatial import cKDTree
            if not pb or not pa:
                add(f"joint c{c}r{r}-c{c + dc}r{r + dr}", False, reason="the tiles do not meet on one plane")
                continue
            la, lb = np.array(sorted(pa)), np.array(sorted(pb))
            worst = max(cKDTree(la).query(lb)[0].max(), cKDTree(lb).query(la)[0].max())
            add(f"joint c{c}r{r}-c{c + dc}r{r + dr}", bool(worst < 5e-3), worst_mm=float(worst), face_vertices=[len(la), len(lb)])
    st = [c["status"] for c in checks]
    return {"status": "FAIL" if "FAIL" in st else "UNKNOWN" if "UNKNOWN" in st else "PASS", "checks": checks}


def vertical_thickness(V, F):
    """Smallest top minus bottom on the vertical through every vertex and every downward face center, from the triangles."""
    T = V[F]
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    flat = np.abs(n[:, 2]) > 1e-9 * np.linalg.norm(n, axis=1).max()
    up, dn = T[flat & (n[:, 2] > 0)], T[flat & (n[:, 2] < 0)]
    if not len(up) or not len(dn):
        return None
    cell = np.sqrt(2 * np.median(np.abs(n[flat, 2])))
    Q = dn.mean(1)
    # nudge the down-face vertices toward their own face so a step in the bottom is read on its own side
    Q = np.concatenate([Q] + [dn[:, k] + (Q[: len(dn)] - dn[:, k]) * 1e-4 for k in range(3)])
    best = np.inf
    order = {}
    for t, tri in enumerate(up):
        lo, hi = np.floor(tri[:, :2].min(0) / cell).astype(int), np.floor(tri[:, :2].max(0) / cell).astype(int)
        for a in range(lo[0], hi[0] + 1):
            for b in range(lo[1], hi[1] + 1):
                order.setdefault((a, b), []).append(t)
    for p in Q:
        for t in order.get((int(np.floor(p[0] / cell)), int(np.floor(p[1] / cell))), ()):
            a, b, c = up[t]
            d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
            u = ((p[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (p[1] - a[1])) / d
            v = ((b[0] - a[0]) * (p[1] - a[1]) - (p[0] - a[0]) * (b[1] - a[1])) / d
            if u >= -1e-9 and v >= -1e-9 and u + v <= 1 + 1e-9:
                best = min(best, a[2] + u * (b[2] - a[2]) + v * (c[2] - a[2]) - p[2])
    return float(best)

"""Measure a built world from its GLB and compare with the manifest. Nothing here reads what the builder believes."""
import math

import numpy as np

from . import poly, readback as rb
from .manifest import tkgrids, tkterrain

TOL = {"dim_m": 1e-3, "opening_m": 1e-3, "post_m": 1e-3, "place_m": 1e-3, "rot_deg": 0.05, "float_m": 5e-3, "foot_m": 2e-2, "sink_m": 5e-3, "cross_m": 2e-3, "bounds_m": 2e-3, "leaf_deg": 0.5}


class Checks:
    def __init__(self):
        self.items = []

    def add(self, name, ok, **d):
        st = ok if isinstance(ok, str) else "UNKNOWN" if ok is None else "PASS" if ok else "FAIL"
        self.items.append({"name": name, "status": st, **d})

    @property
    def status(self):
        s = {c["status"] for c in self.items}
        return "FAIL" if "FAIL" in s else "UNKNOWN" if "UNKNOWN" in s else "PASS"


def r4(v):
    return round(float(v), 4) + 0.0


def measure(w, glb, record=None):
    ck = Checks()
    items, stats, g = rb.load(glb)
    by = {}
    for it in items:
        if it.kind:
            by.setdefault(it.kind, {})[it.id if it.kind != "shell" else it.name] = it
    if record is not None:
        ck.add("file matches build record", rb_sha(glb) == record.get("glb", {}).get("sha256"))
    finite = all(np.isfinite(it.T).all() and np.isfinite(it.M).all() for it in items)
    ck.add("finite coordinates", bool(finite))
    if not finite:
        return ck, stats
    if "world" in by:
        ck.add("world id", w.m["world_id"] in by["world"])
    buildings = {}
    names = {it.name: it for it in items}
    parents = g.parents()
    nodes = g.get("nodes")
    for i, n in enumerate(nodes):
        e = n.get("extras", {}).get("worldkit", {})
        if e.get("kind") == "shell":
            buildings.setdefault(nodes[parents[i]]["name"], []).append(names[n["name"]].T)
    buildings = {k: np.concatenate(v) for k, v in buildings.items()}
    shell = np.concatenate(list(buildings.values())) if buildings else np.zeros((0, 3, 3))
    ctx = {"items": items, "by": by, "shell": shell, "buildings": buildings}
    _axes(ck, w, ctx)
    _shells(ck, w, ctx)
    for r in w.rooms:
        _room(ck, w, r, ctx)
    _terrain(ck, w, ctx)
    _grounded(ck, w, ctx)
    _placed(ck, w, ctx)
    _supports(ck, w, ctx)
    _intersections(ck, w, ctx)
    _clearances(ck, w, ctx)
    _bounds(ck, w, ctx)
    b = w.m.get("budgets", {})
    for k, v in b.items():
        if k in stats:
            ck.add(f"budget {k}", stats[k] <= v, measured=stats[k], limit=v)
    return ck, stats


def rb_sha(p):
    from .manifest import sha256
    return sha256(p)


# ----------------------------------------------------------------------------- frame, scale, handedness

def rotation_expected(deg):
    """Rodrigues rotations about the fixed x, y, z axes, in that order."""
    out = np.eye(3)
    for ax, d in zip(np.eye(3), (0, 0, deg) if np.isscalar(deg) else deg):
        K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
        a = math.radians(d)
        out = (np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K) @ out
    return out


def _axes(ck, w, ctx):
    """Room bounding boxes back in ENU: catches a swapped axis, a mirrored file or a wrong unit."""
    if not len(ctx["shell"]):
        return
    P = ctx["shell"].reshape(-1, 3)
    want_lo = np.array([min(r["outer"][:, 0].min() for r in w.rooms), min(r["outer"][:, 1].min() for r in w.rooms), min(r["z0"] - r["depth"] for r in w.rooms)])
    want_hi = np.array([max(r["outer"][:, 0].max() for r in w.rooms), max(r["outer"][:, 1].max() for r in w.rooms), max(r["z1"] + (r["ceiling_thickness"] if r["ceiling"] else 0) for r in w.rooms)])
    lo, hi = P.min(0), P.max(0)
    err = float(max(np.abs(lo - want_lo).max(), np.abs(hi - want_hi).max()))
    ratio = (hi - lo) / (want_hi - want_lo)
    hint = None
    if err > TOL["dim_m"]:
        hint = "scale is off" if np.ptp(ratio) < 1e-3 and abs(ratio.mean() - 1) > 1e-3 else "axes or handedness are off" if np.abs(np.sort(hi - lo) - np.sort(want_hi - want_lo)).max() < 0.01 or np.abs((hi - lo) - (want_hi - want_lo)).max() < 0.01 else None
    ck.add("buildings: extent, scale and axes", err <= TOL["dim_m"], error_m=r4(err), scale=[r4(v) for v in ratio], hint=hint)


def _shells(ck, w, ctx):
    for k, T in ctx["buildings"].items():
        e = rb.shell_edges(T)
        ok = e["boundary"] == 0 and e["inconsistent"] == 0 and e["volume_m3"] > 0
        ck.add(f"{k}: closed shell", ok, **{q: (r4(v) if isinstance(v, float) else v) for q, v in e.items()}, triangles=int(len(T)))


# ----------------------------------------------------------------------------- rooms

def wall_behind(w, r, q, n, limit=3.0, step=5e-4):
    """Thickness of wall the plan promises behind an inner-face point: march outward until air."""
    peers = [x for x in w.rooms if x["z0"] < r["z1"] - 1e-9 and r["z0"] < x["z1"] - 1e-9]
    t = np.arange(step / 2, limit, step)
    P = q + n * t[:, None]
    solid = np.zeros(len(t), bool)
    for x in peers:
        solid |= poly.inside(P, x["outer"])
    for x in peers:
        solid &= ~poly.inside(P, x["inner"])
    bad = np.nonzero(~solid)[0]
    return float(t[bad[0]] - step / 2) if len(bad) else limit


def face_tris(T, p, n, tol=5e-4):
    """Triangles lying on the vertical plane through p with the given facing."""
    d = ((T[..., :2] - p) * n).sum(2)
    k = np.abs(d).max(1) < tol
    T = T[k]
    nn = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    return T[(nn[:, 0] * n[0] + nn[:, 1] * n[1]) > 0] if len(T) else T


def section(tris2, axis, value):
    """Covered intervals of a set of 2-D triangles along the line axis = value."""
    out = []
    for t in tris2:
        v = t[:, axis] - value
        if v.min() > 0 or v.max() < 0:
            continue
        xs = []
        for i in range(3):
            j = (i + 1) % 3
            if v[i] == 0:
                xs.append(t[i, 1 - axis])
            if v[i] * v[j] < 0:
                xs.append(t[i, 1 - axis] + (t[j, 1 - axis] - t[i, 1 - axis]) * v[i] / (v[i] - v[j]))
        if len(xs) > 1:
            out.append((min(xs), max(xs)))
    return out


def clipped_area(tris2, lo, hi):
    tot = 0.0
    for t in tris2:
        p = t
        for ax in (0, 1):
            for s, d in ((1, lo[ax]), (-1, -hi[ax])):
                n = np.zeros(2)
                n[ax] = s
                p = poly.convex_clip(p, n, d)
                if not len(p):
                    break
            if not len(p):
                break
        if len(p) >= 3:
            tot += abs(poly.area(p))
    return tot


def edge_openings(w, r, i):
    """Openings that show on edge i of room r, its own and those cut from the neighbor: (opening, s0, s1, z0, z1, owner)."""
    a, b = r["inner"][i], r["inner"][(i + 1) % len(r["inner"])]
    L = np.linalg.norm(b - a)
    d = (b - a) / L
    out = [(o, o["offset"], o["offset"] + o["width"], r["z0"] + o["sill"], r["z0"] + o["sill"] + o["height"], r) for o in r["openings"] if o["edge"] == i]
    for q in w.rooms:
        if q is r:
            continue
        for o in q["openings"]:
            if o["beyond"] != r["id"]:
                continue
            c, e = q["inner"][o["edge"]], q["inner"][(o["edge"] + 1) % len(q["inner"])]
            f = (e - c) / np.linalg.norm(e - c)
            nn = np.array([f[1], -f[0]])
            p0, p1 = c + f * o["offset"] + nn * o["depth"], c + f * (o["offset"] + o["width"]) + nn * o["depth"]
            if max(abs((p - a) @ np.array([d[1], -d[0]])) for p in (p0, p1)) < 1e-6:
                s = sorted(((p0 - a) @ d, (p1 - a) @ d))
                if s[0] > -1e-6 and s[1] < L + 1e-6:
                    out.append((o, s[0], s[1], q["z0"] + o["sill"], q["z0"] + o["sill"] + o["height"], q))
    return out


def _room(ck, w, r, ctx):
    T, rid = ctx["shell"], r["id"]
    n = len(r["inner"])
    h = r["z1"] - r["z0"]
    # floor area and height of the floor surface
    nn = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    up = T[(nn[:, 2] > 0) & (np.abs(T[..., 2] - r["z0"]).max(1) < 2e-3)]
    k = poly.inside(up.mean(1)[:, :2], r["inner"]) if len(up) else np.zeros(0, bool)
    area = float(sum(abs(poly.area(t[:, :2])) for t in up[k]))
    want = poly.area(r["inner"])
    ck.add(f"room {rid}: floor area", abs(area - want) <= max(1e-3, 1e-4 * want), measured_m2=r4(area), expected_m2=r4(want))
    c = np.mean([np.mean(r["inner"][list(t)], axis=0) for t in poly.triangulate_simple(r["inner"])], axis=0)
    if not poly.inside(c, r["inner"])[0]:
        c = np.mean(r["inner"][list(poly.triangulate_simple(r["inner"])[0])], axis=0)
    t, _ = rb.mg.ray_cast(np.array([[*c, r["z0"] + 0.01]]), np.array([[0, 0, 1.0]]), T, 1e-6)
    if r["ceiling"]:
        got = float(t[0]) + 0.01
        ck.add(f"room {rid}: clear height", abs(got - h) <= TOL["dim_m"], measured_m=r4(got) if np.isfinite(got) else None, expected_m=r4(h))
    err_face, err_t, worst, thick, lengths = 0.0, 0.0, None, [], []
    area_bad = []
    for i in range(n):
        a, b = r["inner"][i], r["inner"][(i + 1) % n]
        L = float(np.linalg.norm(b - a))
        d = (b - a) / L
        out = np.array([d[1], -d[0]])
        ops = edge_openings(w, r, i)
        # thickness by rays through the built wall
        for s in np.linspace(0.04, 0.96, 12) * L:
            q = a + d * s
            off = next((x for x in (0.4, 0.2, 0.1, 0.05, 0.02) if poly.inside(q - out * x, r["inner"])[0] and poly.inside(q - out * x / 2, r["inner"])[0]), 0.01)
            for z in (r["z0"] + 0.06, r["z0"] + 0.53 * h, r["z1"] - 0.06):
                if any(s0 - 0.02 < s < s1 + 0.02 and z0 - 0.02 < z < z1 + 0.02 for _, s0, s1, z0, z1, _ in ops):
                    continue
                O = np.array([*(q - out * off), z])
                D = np.array([*out, 0.0])
                t1, f1 = rb.mg.ray_cast(O[None], D[None], T, 1e-9)
                if not np.isfinite(t1[0]):
                    err_face, worst = np.inf, f"edge {i}: no wall at {r4(s)} m"
                    continue
                e = abs(t1[0] - off)
                t2, _ = rb.mg.ray_cast((O + D * (t1[0] + 1e-6))[None], D[None], T, 1e-7)
                got = float(t2[0] + 1e-6) if np.isfinite(t2[0]) else np.inf
                exp = wall_behind(w, r, q, out)
                if e > err_face:
                    err_face = float(e)
                    worst = f"edge {i} at {r4(s)} m"
                err_t = max(err_t, abs(got - exp))
                thick.append((i, got))
        # the inner face itself: its area and extents against the edge minus its openings
        F = face_tris(T, a, -out)
        F2 = np.stack([((F[..., :2] - a) * d).sum(2), F[..., 2]], -1) if len(F) else np.zeros((0, 3, 2))
        got_area = clipped_area(F2, (0, r["z0"]), (L, r["z1"]))
        want_area = L * h - sum((s1 - s0) * (min(z1, r["z1"]) - max(z0, r["z0"])) for _, s0, s1, z0, z1, _ in ops)
        area_bad.append(abs(got_area - want_area))
        sec = section(F2, 1, r["z0"] + 0.5 * h + 1e-5)
        if sec:
            lengths.append(abs((min(L, max(x[1] for x in sec)) - max(0, min(x[0] for x in sec))) - L))
        for o, s0, s1, z0, z1, owner in ops:
            hs = rb.free_gaps(section(F2, 1, (z0 + z1) / 2 + 1e-5), 0, L)
            vs = rb.free_gaps(section(F2, 0, (s0 + s1) / 2 + 1e-5), r["z0"] - 1e-9, r["z1"])
            gh = next((x for x in hs if x[0] - 1e-6 <= (s0 + s1) / 2 <= x[1] + 1e-6), None)
            gv = next((x for x in vs if x[0] - 1e-6 <= (z0 + z1) / 2 <= x[1] + 1e-6), None)
            if gh is None or gv is None:
                ck.add(f"opening {o['id']} on {rid}", False, reason="the wall is solid there")
                continue
            e = max(abs(gh[0] - s0), abs(gh[1] - s1), abs(gv[0] - z0), abs(gv[1] - z1))
            ck.add(f"opening {o['id']} on {rid}", e <= TOL["opening_m"], offset_m=r4(gh[0]), width_m=r4(gh[1] - gh[0]), sill_m=r4(gv[0] - owner["z0"]), height_m=r4(gv[1] - gv[0]), error_m=r4(e))
    ck.add(f"room {rid}: wall faces", err_face <= TOL["dim_m"], error_m=r4(err_face) if np.isfinite(err_face) else None, worst=worst)
    per = {i: [t for j, t in thick if j == i] for i in range(n)}
    ck.add(f"room {rid}: wall thickness", bool(thick) and err_t <= TOL["dim_m"], error_m=r4(err_t) if np.isfinite(err_t) else None,
           measured_m=[[r4(min(v)), r4(max(v))] if v and np.isfinite(max(v)) else None for v in per.values()], rays=len(thick))
    ck.add(f"room {rid}: wall lengths and areas", max(area_bad) <= 2e-3 and max(lengths, default=0) <= TOL["dim_m"], worst_area_error_m2=r4(max(area_bad)), worst_length_error_m=r4(max(lengths, default=0)))
    for o in r["openings"]:
        _passage(ck, w, r, o, ctx)


def passage(w, r, o, ctx, extra=0.05):
    """Free width and height of an opening as built, from everything solid in and just around it (leaf, props, ground)."""
    a, b = r["inner"][o["edge"]], r["inner"][(o["edge"] + 1) % len(r["inner"])]
    d = (b - a) / np.linalg.norm(b - a)
    n = np.array([d[1], -d[0]])
    p0 = a + d * o["offset"]
    T = np.concatenate([it.T for it in ctx["items"] if len(it.T) and it.kind not in ("window",)])
    # into the opening's own frame: s along, t outward, z above the sill
    z0 = r["z0"] + o["sill"]
    L = np.stack([((T[..., :2] - p0) * d).sum(2), ((T[..., :2] - p0) * n).sum(2), T[..., 2] - z0], -1)
    W, H, D = o["width"], o["height"], o["depth"]
    eps = 1e-4
    nn = np.cross(L[:, 1] - L[:, 0], L[:, 2] - L[:, 0])
    flat = np.abs(nn[:, 2]) > 0.5 * np.linalg.norm(nn, axis=1)
    flip = np.sign(d[0] * n[1] - d[1] * n[0])              # (s, t, z) is left-handed here, so facing flips with it
    low = rb.clip_box(L[flat & (nn[:, 2] * flip > 0)], (eps, -extra, -0.3), (W - eps, D + extra, 0.45))
    floor_up = max([float(q[:, 2].max()) for q in low], default=0.0)
    band = rb.clip_box(L, (eps, -extra, max(floor_up, 0) + 0.05), (W - eps, D + extra, H - 0.02))
    gaps = rb.free_gaps([(float(q[:, 0].min()), float(q[:, 0].max())) for q in band], 0.0, W)
    best = max(gaps, key=lambda x: x[1] - x[0], default=(0.0, 0.0))
    top = H
    if best[1] - best[0] > 0.02:
        m = 0.01
        over = rb.clip_box(L, (best[0] + m, -extra, max(floor_up, 0) + 0.06), (best[1] - m, D + extra, H + 0.5))
        top = min([float(q[:, 2].min()) for q in over], default=H)
    return {"width": best[1] - best[0], "from": best[0], "to": best[1], "height": top - max(floor_up, 0.0), "threshold": floor_up, "frame": (p0, d, n, z0)}


def _passage(ck, w, r, o, ctx):
    if o["kind"] == "window":
        return
    p = passage(w, r, o, ctx)
    need_w, need_h = o.get("min_clear_width"), o.get("min_clear_height")
    for c in w.connections:
        if c["via"] == o["id"]:
            need_w, need_h = max(need_w or 0, c.get("min_width") or 0) or None, max(need_h or 0, c.get("min_height") or 0) or None
    ok = (need_w is None or p["width"] >= need_w - 1e-6) and (need_h is None or p["height"] >= need_h - 1e-6)
    ck.add(f"passage {o['id']}", ok if (need_w or need_h) else "PASS" if p["width"] > 0 else "FAIL", free_width_m=r4(p["width"]), free_height_m=r4(p["height"]), required_width_m=need_w, required_height_m=need_h)
    it = ctx["by"].get("door", {}).get(o["id"])
    if o["kind"] == "door" and o["swing"] in ("in", "out"):
        if it is None:
            ck.add(f"door leaf {o['id']}", False, reason="no leaf in the file")
            return
        p0, d, n = p["frame"][:3]
        V = np.unique(np.round(it.T.reshape(-1, 3)[:, :2], 6), axis=0)
        hinge = p0 + d * (0 if o["hinge"] == "start" else o["width"]) + (n * o["depth"] if o["swing"] == "out" else 0)
        along = d if o["hinge"] == "start" else -d
        inward = -n if o["swing"] == "in" else n
        # the long axis of the leaf as built, pointing away from the hinge jamb
        c = V - V.mean(0)
        ax = np.linalg.eigh(c.T @ c)[1][:, -1]
        ax = ax if ax @ (V.mean(0) - hinge) > 0 else -ax
        got = float(np.degrees(np.arctan2(ax @ inward, ax @ along)))
        wlen = float(np.linalg.norm(V - hinge, axis=1).max())
        ck.add(f"door leaf {o['id']}", abs(got - o["open_deg"]) < TOL["leaf_deg"] and abs(wlen - o["width"]) < 0.03, open_deg=r4(got), declared_deg=o["open_deg"], reach_m=r4(wlen))


# ----------------------------------------------------------------------------- terrain

def raw_posts(w, tile):
    """Declared samples as south-first rows, read again from the manifest or file, and the declared z formula."""
    if "heights" in tile:
        z = np.array([[np.nan if v is None else v for v in row] for row in tile["heights"]], float)
        return z if tile["row_order"] == "south_first" else z[::-1]
    f = w.base / tile["samples"]["file"]
    fmt = tile["samples"]["format"]
    if fmt == "npy":
        z = np.load(f, allow_pickle=False).astype(float)
        return z if tile["row_order"] == "south_first" else z[::-1]
    if fmt == "csv":
        z = np.genfromtxt(f, delimiter=",", comments="#")
        return z if tile["row_order"] == "south_first" else z[::-1]
    return tkgrids.read(f, fmt).data[::-1]


def _terrain(ck, w, ctx):
    t = w.terrain
    if not t:
        return
    zref = t.get("z_reference", w.m["origin"].get("height", 0.0))
    ex = t["vertical_exaggeration"]
    meshes = {}
    for tile in t["tiles"]:
        tid = tile["id"]
        it = ctx["by"].get("terrain_tile", {}).get(tid)
        if "heights" not in tile and "samples" not in tile:
            ck.add(f"terrain {tid}", None, reason="edge samples only, so there is no ground to measure")
            continue
        if it is None or not len(it.T):
            ck.add(f"terrain {tid}", False, reason="no ground in the file")
            continue
        V, F = rb._weld(it.T, 1e-6)
        meshes[tid] = (V, F)
        z = (raw_posts(w, tile) - zref) * ex
        if t["nodata"].get("value") is not None:
            z = np.where(np.isclose(raw_posts(w, tile), t["nodata"]["value"]), np.nan, z)
        ny, nx = z.shape
        X, Y = np.meshgrid(tile["origin"][0] + np.arange(nx) * tile["spacing"][0], tile["origin"][1] + np.arange(ny) * tile["spacing"][1])
        P = np.stack([X.ravel(), Y.ravel()], 1)
        from scipy.spatial import cKDTree
        dist, k = cKDTree(V[:, :2]).query(P)
        got = np.where(dist < 1e-3, V[k, 2], np.nan)
        want = z.ravel()
        free = np.ones(len(P), bool)
        pad_err = 0.0
        for p in t.get("pads", []):
            pg = np.array(p["polygon"], float)
            ins = poly.inside(P, pg) | (poly.edge_distance(P, pg) < 1e-6)
            near = poly.edge_distance(P, pg) <= p.get("blend_m", 0.0) + 1e-9
            free &= ~(ins | near)
            core = ins & np.isfinite(got)
            for q in t["pads"]:
                if q is not p:
                    qg = np.array(q["polygon"], float)
                    core &= ~(poly.inside(P, qg) | (poly.edge_distance(P, qg) <= q.get("blend_m", 0.0)))
            if core.any():
                pad_err = max(pad_err, float(np.abs(got[core] - p["z"]).max()))
        hole = ~np.isfinite(want)
        both = free & ~hole
        missing = int((both & ~np.isfinite(got)).sum())
        err = float(np.nanmax(np.abs(got[both] - want[both]))) if both.any() and np.isfinite(got[both]).any() else 0.0
        made_up = int((free & hole & np.isfinite(got)).sum())
        pol = t["nodata"]["policy"]
        ck.add(f"terrain {tid}: post heights", err <= TOL["post_m"] and missing == 0 and pad_err <= TOL["post_m"], posts=int(both.sum()), error_m=r4(err), missing=missing, pad_error_m=r4(pad_err), vertical_exaggeration=ex)
        if hole.any():
            ck.add(f"terrain {tid}: nodata", (made_up == 0) if pol == "hole" else (pol == "fill"), policy=pol, nodata_posts=int(hole.sum()), posts_with_ground=made_up)
        n = np.cross(it.T[:, 1] - it.T[:, 0], it.T[:, 2] - it.T[:, 0])
        ck.add(f"terrain {tid}: faces up", bool((n[:, 2] > 0).all()), down_facing=int((n[:, 2] <= 0).sum()))
    tiles = {x["id"]: x for x in t["tiles"]}
    for s in t.get("seams", []):
        if s["a"] in meshes and s["b"] in meshes:
            ea = s.get("a_edge", "east")
            ax = 0 if ea in ("east", "west") else 1
            tl = tiles[s["a"]]
            v = tl["origin"][ax] + (0 if ea in ("west", "south") else (tl["size"][ax] - 1) * tl["spacing"][ax])
            m = tkterrain.measure_seam(meshes[s["a"]], meshes[s["b"]], ax, v)
            ck.add(f"seam {s['a']}-{s['b']}", m["gap_m"] is not None and m["gap_m"] <= s["tolerance_m"] * ex + 1e-6 and m["t_junctions"] == 0, **{k: (r4(x) if isinstance(x, float) else x) for k, x in m.items()}, tolerance_m=s["tolerance_m"])


def _grounded(ck, w, ctx):
    """Lowest rooms on terrain: no gap under the walls, no ground through the floor."""
    G = [it.T for it in ctx["by"].get("terrain_tile", {}).values() if len(it.T)]
    if not G:
        return
    G = np.concatenate(G)
    for r in w.rooms:
        if any(q is not r and q["z0"] < r["z0"] - 1e-6 and poly.inside(poly.centroid(r["inner"]), q["outer"])[0] for q in w.rooms):
            continue                                             # an upper room stands on the one below
        ring = r["outer"]
        P = np.concatenate([a + (b - a) * np.linspace(0, 1, max(2, int(np.linalg.norm(b - a) / 0.2)))[:, None] for a, b in zip(ring, np.roll(ring, -1, 0))])
        g = rb.heights_at(G, P)
        if not np.isfinite(g).any():
            continue
        gap = float(np.nanmax(r["z0"] - r["depth"] - g))
        lo, hi = r["inner"].min(0), r["inner"].max(0)
        X, Y = np.meshgrid(np.arange(lo[0] + 0.05, hi[0], 0.15), np.arange(lo[1] + 0.05, hi[1], 0.15))
        Q = np.stack([X.ravel(), Y.ravel()], 1)
        Q = Q[poly.inside(Q, r["inner"])]
        gi = rb.heights_at(G, Q)
        rise = float(np.nanmax(gi) - r["z0"]) if np.isfinite(gi).any() else -np.inf
        why = f"the walls end {gap:.3f} m above the ground" if gap > TOL["float_m"] else f"the ground comes {rise:.3f} m through the floor" if rise > 1e-3 else None
        ck.add(f"room {r['id']}: sits on the ground", why is None, gap_under_walls_m=r4(gap), ground_above_floor_m=r4(rise) if np.isfinite(rise) else None, no_ground_under=int(np.isnan(g).sum()), reason=why)


# ----------------------------------------------------------------------------- placements

def _placed(ck, w, ctx):
    worst, bad, wrong = 0.0, [], []
    frames = {"world": np.eye(4)}
    for r in w.rooms:
        M = np.eye(4)
        M[:3, 3] = [*r["origin"], r["z0"]]
        frames[r["id"]] = M
    todo = list(w.m["placements"])
    while todo:
        rest = []
        for p in todo:
            if p["parent"] not in frames:
                rest.append(p)
                continue
            s = p.get("scale", 1.0)
            L = np.eye(4)
            L[:3, :3] = rotation_expected(p.get("rotation_deg", 0.0)) * np.array([s] * 3 if np.isscalar(s) else s, float)
            L[:3, 3] = p["position"]
            E = frames[p["parent"]] @ L
            it = ctx["by"].get("placement", {}).get(p["id"])
            if it is None:
                wrong.append(f"{p['id']}: not in the file")
                frames[p["id"]] = E
                continue
            # a snapped piece may only have moved along world up
            e = it.M[:3, 3] - E[:3, 3]
            if p.get("snap"):
                e[2] = 0.0
            e = float(np.abs(e).max())
            c = float(np.abs(it.M[:3, :3] - E[:3, :3]).max())
            worst = max(worst, e)
            if e > TOL["place_m"] or c > 2e-3:
                bad.append(f"{p['id']}: off by {r4(e)} m, orientation and scale by {r4(c)}")
            if np.linalg.det(it.M[:3, :3]) <= 0:
                bad.append(f"{p['id']}: mirrored")
            frames[p["id"]] = it.M
        if len(rest) == len(todo):
            break
        todo = rest
    ck.add("placements: position, rotation and scale after the axis change", not bad and not wrong, error_m=r4(worst), placements=len(w.m["placements"]), problems=(bad + wrong)[:8])
    for p in w.m["placements"]:
        it = ctx["by"].get("placement", {}).get(p["id"])
        if it is not None and not len(it.T):
            rp = w.assets[p["asset"]]["representation"]
            ck.add(f"{p['id']}: geometry", None, reason=f"a {rp} with no triangles in the file; nothing about it was measured")


def feet(T):
    """Underside sample points: vertices of the lowest centimeter, and its downward faces sampled evenly."""
    z = T[..., 2].min()
    V = np.unique(np.round(T.reshape(-1, 3), 6), axis=0)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    dn = T[(n[:, 2] < 0) & (T[..., 2].max(1) < z + 0.01)]
    out = [V[V[:, 2] < z + 0.01]]
    if len(dn):
        k = max(2, min(10, int(round(math.sqrt(400 / len(dn))))))
        uv = np.array([(i / k, j / k) for i in range(k + 1) for j in range(k + 1 - i)])
        out.append((dn[:, 0, None] + (dn[:, 1] - dn[:, 0])[:, None] * uv[None, :, :1] + (dn[:, 2] - dn[:, 0])[:, None] * uv[None, :, 1:]).reshape(-1, 3))
    return np.unique(np.round(np.concatenate(out), 6), axis=0)


def mass_center(it):
    """Center of mass of the closed pieces, uniform density; the box center when nothing is closed."""
    vol, c = 0.0, np.zeros(3)
    for C in it.components():
        v = (C[:, 0] * np.cross(C[:, 1], C[:, 2])).sum(1) / 6
        vol += v.sum()
        c += (v[:, None] * C.sum(1) / 4).sum(0)
    return c / vol if abs(vol) > 1e-12 else (it.lo + it.hi) / 2


def over_hull(p, pts):
    """Is the plan point p inside the convex hull of the plan points?"""
    from scipy.spatial import ConvexHull, QhullError
    q = np.unique(np.round(pts, 6), axis=0)
    if len(q) < 3:
        return bool(len(q) and np.linalg.norm(q - p, axis=1).min() < 0.005)
    try:
        h = ConvexHull(q)
    except QhullError:
        return False
    return bool((h.equations[:, :2] @ p + h.equations[:, 2] <= 1e-9).all())


def root_room(w, p):
    while p["parent"] in w.placements:
        p = w.placements[p["parent"]]
    return w.by_room.get(p["parent"])


def _supports(ck, w, ctx):
    ground = [it.T for it in ctx["by"].get("terrain_tile", {}).values() if len(it.T)]
    ground = np.concatenate(ground) if ground else np.zeros((0, 3, 3))
    for p in w.m["placements"]:
        it = ctx["by"].get("placement", {}).get(p["id"])
        if it is None or not len(it.T):
            continue
        s, embed = p["support"], p.get("embed_m", 0.0)
        name = f"support {p['id']} ({s})"
        if s == "none":
            ck.add(name, "N/A", reason=p.get("reason"))
            continue
        if s in ("floor", "terrain", "surface"):
            S = ctx["shell"] if s == "floor" else ground if s == "terrain" else ctx["by"]["placement"][p["parent"]].T
            if not len(S):
                ck.add(name, None, reason="its support has no geometry in the file")
                continue
            f = feet(it.T)
            h = rb.heights_at(S, f[:, :2], below=None if s == "terrain" else f[:, 2] + 0.3 + embed)
            d = f[:, 2] - h
            under = np.isfinite(d) & (d < 0.1)
            if not under.any():
                ck.add(name, False, reason="nothing under it" if np.isnan(d).all() else f"floats {np.nanmin(d) * 1000:.1f} mm above its support", lowest_gap_mm=None if np.isnan(d).all() else round(float(np.nanmin(d)) * 1000, 2), feet=len(d))
                continue
            lo, hi = float(d[under].min()), float(d[under].max())
            over = float((~under).mean())
            why = None
            if lo > TOL["float_m"]:
                why = f"floats {lo * 1000:.1f} mm above its support"
            elif lo < -embed - TOL["sink_m"]:
                why = f"sinks {-lo * 1000:.1f} mm into its support, {embed * 1000:.0f} mm declared"
            elif hi > TOL["foot_m"]:
                why = f"one side hangs {hi * 1000:.1f} mm above its support"
            elif over and not over_hull(mass_center(it)[:2], f[under & (d <= TOL["float_m"])][:, :2]):
                why = f"{over * 100:.0f} percent of its underside has nothing below and its center of mass is not over the rest: it would tip"
            ck.add(name, why is None, lowest_gap_mm=round(lo * 1000, 2) + 0.0, highest_gap_mm=round(hi * 1000, 2) + 0.0, embed_mm=round(embed * 1000, 1), overhang=round(over, 3), feet=len(d), reason=why)
        elif s == "ceiling":
            V = it.T.reshape(-1, 3)
            top = V[V[:, 2] > V[:, 2].max() - 0.01]
            h = rb.heights_at(ctx["shell"], top[:, :2], up=False)
            dn = ctx["shell"]
            n = np.cross(dn[:, 1] - dn[:, 0], dn[:, 2] - dn[:, 0])
            c = dn[n[:, 2] < 0]
            k = np.abs(c[..., 2] - root_room(w, p)["z1"]).max(1) < 0.2
            h = rb.heights_at(c[k], top[:, :2], up=False)
            d = h - top[:, 2]
            lo = float(np.nanmin(d)) if np.isfinite(d).any() else None
            why = "no ceiling above it" if lo is None else f"hangs {lo * 1000:.1f} mm below the ceiling" if lo > TOL["float_m"] else f"sinks {-lo * 1000:.1f} mm into the ceiling" if lo < -embed - TOL["sink_m"] else None
            ck.add(name, why is None, gap_mm=None if lo is None else round(lo * 1000, 2), reason=why)
        elif s == "wall":
            r = root_room(w, p)
            V = np.unique(np.round(it.T.reshape(-1, 3), 6), axis=0)
            best = None
            for i in range(len(r["inner"])):
                a, b = r["inner"][i], r["inner"][(i + 1) % len(r["inner"])]
                d = (b - a) / np.linalg.norm(b - a)
                n = np.array([d[1], -d[0]])
                F = face_tris(ctx["shell"], a, -n)
                if not len(F):
                    continue
                dist = (a - V[:, :2]) @ n            # positive inside the room
                back = V[dist < dist.min() + 0.005]
                ss = (back[:, :2] - a) @ d
                F2 = np.stack([((F[..., :2] - a) * d).sum(2), F[..., 2]], -1)
                on = np.array([_in_tris(F2, (x, z)) for x, z in zip(ss, back[:, 2])])
                if on.any() and (best is None or abs(dist.min()) < abs(best[0])):
                    best = (float(dist.min()), i, int((~on).sum()), len(on))
            why = "no wall behind it" if best is None else f"{best[0] * 1000:.1f} mm off the wall" if best[0] > TOL["float_m"] else f"sinks {-best[0] * 1000:.1f} mm into the wall" if best[0] < -embed - TOL["sink_m"] else f"{best[2]} of {best[3]} back points have no wall behind them" if best[2] else None
            ck.add(name, why is None, gap_mm=None if best is None else round(best[0] * 1000, 2), edge=None if best is None else best[1], reason=why)


def _in_tris(F2, p):
    a, b, c = F2[:, 0], F2[:, 1], F2[:, 2]
    cr = lambda o, q, r: (q[:, 0] - o[:, 0]) * (r[1] - o[:, 1]) - (q[:, 1] - o[:, 1]) * (r[0] - o[:, 0])
    s1, s2, s3 = cr(a, b, p), cr(b, c, p), cr(c, a, p)
    e = 1e-7
    return bool((((s1 >= -e) & (s2 >= -e) & (s3 >= -e)) | ((s1 <= e) & (s2 <= e) & (s3 <= e))).any())


def movers(w, ctx):
    """Placements and door leaves that take part in the intersection and clearance checks."""
    out = []
    for p in w.m["placements"]:
        it = ctx["by"].get("placement", {}).get(p["id"])
        if it is not None and len(it.T) and p.get("collides", True):
            out.append((p["id"], it, p))
    for o, it in ctx["by"].get("door", {}).items():
        if len(it.T):
            out.append((o, it, {"id": o, "support": "hinge", "parent": None, "allowed_contacts": []}))
    return out


def statics(w, ctx):
    out = [(k, T, "building") for k, T in ctx["buildings"].items()]
    for tid, it in ctx["by"].get("terrain_tile", {}).items():
        if len(it.T):
            out.append((f"terrain {tid}", it.T, "terrain"))
    for tid, it in ctx["by"].get("window", {}).items():
        out.append((f"window {tid}", it.T, "window"))
    return out


def allowed(a, b_id, w):
    return b_id in a.get("allowed_contacts", ())


def _near(A, B, pad):
    return (A.lo <= B.reshape(-1, 3).max(0) + pad).all() and (A.hi >= B.reshape(-1, 3).min(0) - pad).all() if not isinstance(B, rb.Item) else (A.lo <= B.hi + pad).all() and (A.hi >= B.lo - pad).all()


def _intersections(ck, w, ctx):
    mv, st = movers(w, ctx), statics(w, ctx)
    bad, tested = [], 0
    room_of_building = {}
    for k in ctx["buildings"]:
        n = next(i for i in ctx["items"] if i.name == k)
        room_of_building[k] = set(n.info.get("rooms", []))
    for i, (ia, A, pa) in enumerate(mv):
        for ib, Bt, pb in mv[:i]:
            if ib in pa.get("allowed_contacts", ()) or ia in pb.get("allowed_contacts", ()) or not _near(A, Bt, 0):
                continue
            tested += 1
            tol = TOL["cross_m"]
            if pa["parent"] == ib and pa["support"] == "surface":
                tol += pa.get("embed_m", 0.0)
            if pb["parent"] == ia and pb["support"] == "surface":
                tol += pb.get("embed_m", 0.0)
            d, at, n = rb.penetration(A.T, Bt.T)
            if d > tol:
                d = max(d, rb.contained(A.T, Bt.components(), tol), rb.contained(Bt.T, A.components(), tol))     # crossing depth is a lower bound
                bad.append({"a": ia, "b": ib, "depth_mm": round(d * 1000, 1), "at": [r4(v) for v in at], "triangle_pairs": n})
            else:
                q = max(rb.contained(A.T, Bt.components(), tol), rb.contained(Bt.T, A.components(), tol))
                if q:
                    bad.append({"a": ia, "b": ib, "depth_mm": round(q * 1000, 1), "at": [r4(v) for v in A.T.reshape(-1, 3).mean(0)], "reason": "one reaches inside the other"})
        for name, T, kind in st:
            ids = {"building": room_of_building.get(name, set()) | {"walls"}, "terrain": {w.terrain["id"]} if w.terrain else set(), "window": {name.split(" ", 1)[1]} if kind == "window" else set()}[kind]
            if ids & set(pa.get("allowed_contacts", ())) or not _near(A, T, 0):
                continue
            tested += 1
            tol = TOL["cross_m"]
            if kind == "terrain" and pa["support"] == "terrain" or kind == "building" and pa["support"] in ("floor", "wall", "ceiling"):
                tol += pa.get("embed_m", 0.0) + (TOL["sink_m"] if pa.get("embed_m") else 0.0)
            if kind == "terrain" and pa["support"] == "terrain":
                # on sloping ground the uphill side reaches deeper than the drop point; the support check owns the depth
                V = A.T.reshape(-1, 3)
                h = rb.heights_at(T, V[:, :2])
                deep = np.nanmax(h - V[:, 2]) if np.isfinite(h).any() else 0.0
                if deep > pa.get("embed_m", 0.0) + TOL["foot_m"]:
                    bad.append({"a": ia, "b": name, "depth_mm": round(float(deep) * 1000, 1), "at": [r4(v) for v in V[np.nanargmax(h - V[:, 2])]], "reason": "below the ground"})
                continue
            d, at, n = rb.penetration(A.T, T)
            if d > tol:
                bad.append({"a": ia, "b": name, "depth_mm": round(d * 1000, 1), "at": [r4(v) for v in at], "triangle_pairs": n})
            elif kind == "building" and (q := rb.contained(A.T, [T], tol)):
                bad.append({"a": ia, "b": name, "depth_mm": round(q * 1000, 1), "at": [r4(v) for v in A.T.reshape(-1, 3).mean(0)], "reason": "inside the wall"})
    ck.add("no unintended intersections", not bad, pairs_tested=tested, found=bad[:20])
    ctx["intersections"] = bad


def _clearances(ck, w, ctx):
    mv, st = movers(w, ctx), statics(w, ctx)
    for ia, A, pa in mv:
        c = pa.get("clearance_m", 0.0)
        if not c:
            continue
        best = (None, None, None)
        for ib, Bt, pb in mv:
            if ib == ia or ib in pa.get("allowed_contacts", ()) or ia in pb.get("allowed_contacts", ()) or (pa["parent"] == ib and pa["support"] == "surface") or (pb["parent"] == ia and pb["support"] == "surface") or not _near(A, Bt, c):
                continue
            d, at = rb.min_distance(A.T, Bt.T, c)
            if d is not None and (best[0] is None or d < best[0]):
                best = (d, ib, at)
        for name, T, kind in st:
            if kind == "terrain" and (pa["support"] == "terrain" or w.terrain and w.terrain["id"] in pa.get("allowed_contacts", ())) or "walls" in pa.get("allowed_contacts", ()) and kind != "terrain" or not _near(A, T, c):
                continue
            if kind == "building":
                r = root_room(w, pa)
                n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
                if pa["support"] == "floor" and r:
                    T = T[~((n[:, 2] > 0) & (np.abs(T[..., 2] - r["z0"]).max(1) < 0.01))]
                elif pa["support"] == "ceiling" and r:
                    T = T[~((n[:, 2] < 0) & (np.abs(T[..., 2] - r["z1"]).max(1) < 0.01))]
                elif pa["support"] == "wall":
                    continue
            d, at = rb.min_distance(A.T, T, c)
            if d is not None and (best[0] is None or d < best[0]):
                best = (d, name, at)
        ck.add(f"clearance {ia}", best[0] is None or best[0] >= c - 1e-6, required_m=c, measured_m=None if best[0] is None else r4(best[0]), nearest=best[1], at=None if best[2] is None else [r4(v) for v in best[2]], note=f"nothing within {c} m" if best[0] is None else None)


def _bounds(ck, w, ctx):
    done = set()
    for p in w.m["placements"]:
        a = w.assets[p["asset"]]
        it = ctx["by"].get("placement", {}).get(p["id"])
        if a["id"] in done or "bounds_m" not in a or it is None or not len(it.local_T):
            continue
        done.add(a["id"])
        V = it.local_T.reshape(-1, 3)
        e = float(max(np.abs(V.min(0) - a["bounds_m"]["min"]).max(), np.abs(V.max(0) - a["bounds_m"]["max"]).max()))
        size = np.ptp(V, axis=0)
        want = np.subtract(a["bounds_m"]["max"], a["bounds_m"]["min"])
        ratio = size / np.maximum(want, 1e-9)
        ck.add(f"asset {a['id']}: bounds", e <= max(TOL["bounds_m"], 0.005 * float(want.max())), measured_m=[[r4(v) for v in V.min(0)], [r4(v) for v in V.max(0)]], error_m=r4(e),
               hint="unit scale is off" if np.ptp(ratio) < 0.02 and abs(ratio.mean() - 1) > 0.02 else None)

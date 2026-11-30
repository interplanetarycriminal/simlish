"""Building shells: walls with real thickness and cut openings, floors, foundations and ceilings, as one closed solid.

The plan is cut into convex cells by every wall face and jamb line, heights into slabs. A cell-slab prism is solid or air.
The boundary between them is the shell. Faces are merged per plane and tag, and only vertices that sit on a straight run in
every plane are dropped, so the welded shell has no T-junctions and is watertight by construction (and measured later).
"""
import numpy as np

from . import poly


def clusters(rooms):
    """Rooms whose outer outlines overlap in plan belong to one building."""
    box = [(r["outer"].min(0) - 1e-6, r["outer"].max(0) + 1e-6) for r in rooms]
    group = list(range(len(rooms)))

    def find(i):
        while group[i] != i:
            i = group[i]
        return i
    for i in range(len(rooms)):
        for j in range(i):
            if (box[i][0] <= box[j][1]).all() and (box[j][0] <= box[i][1]).all():
                group[find(i)] = find(j)
    out = {}
    for i in range(len(rooms)):
        out.setdefault(find(i), []).append(rooms[i])
    return list(out.values())


def overlap_z(a, b):
    return a["z0"] < b["z1"] - 1e-9 and b["z0"] < a["z1"] - 1e-9


def opening_depth(room, o, rooms):
    """How far an opening must be cut: from the inner face until the wall region ends. Returns (depth, what is beyond)
    at three places across the opening, or raises when they disagree."""
    p, d, n = edge_frame(room, o["edge"])
    peers = [r for r in rooms if overlap_z(r, room)]
    found = []
    for f in (0.02, 0.5, 0.98):
        q = p + d * (o["offset"] + f * o["width"])
        ts = {0.0}
        for r in peers:
            for ring in (r["inner"], r["outer"]):
                a, b = ring, np.roll(ring, -1, 0)
                e = b - a
                den = n[0] * e[:, 1] - n[1] * e[:, 0]
                ok = np.abs(den) > 1e-12
                w = a[ok] - q
                t = (w[:, 0] * e[ok, 1] - w[:, 1] * e[ok, 0]) / den[ok]
                s = (w[:, 0] * n[1] - w[:, 1] * n[0]) / den[ok]
                ts |= {float(x) for x, y in zip(t, s) if x > 1e-7 and -1e-9 <= y <= 1 + 1e-9}
        ts = sorted(ts) + [1e9]
        for a, b in zip(ts, ts[1:]):
            m = q + n * (a + b) / 2 if b < 1e8 else q + n * (a + 1.0)
            if b - a < 1e-7:
                continue
            hit = [r["id"] for r in peers if poly.inside(m, r["inner"])[0]]
            wall = any(poly.inside(m, r["outer"])[0] for r in peers)
            if hit or not wall:
                found.append((a, hit[0] if hit else "outside"))
                break
    dep = [f[0] for f in found]
    if len(found) != 3 or max(dep) - min(dep) > 1e-6 or len({f[1] for f in found}) != 1:
        raise ValueError(f"the wall behind it ends at different depths: {[(round(a, 3), b) for a, b in found]}")
    return found[1]


def edge_frame(room, i):
    """Start point, unit direction and outward normal of wall edge i, in world x, y."""
    a, b = room["inner"][i], room["inner"][(i + 1) % len(room["inner"])]
    d = (b - a) / np.linalg.norm(b - a)
    return a, d, np.array([d[1], -d[0]])


def build(rooms, voids=()):
    """One cluster of rooms to (faces by tag). A tag is (kind, id): floor, wall, ceiling, reveal, exterior, top, under."""
    lines, zs = [], []

    def line(a, b):
        e = b - a
        n = np.array([e[1], -e[0]])
        lines.append((n, n @ a))
    ops = []
    for r in rooms:
        for ring in (r["inner"], r["outer"]):
            for i in range(len(ring)):
                line(ring[i], ring[(i + 1) % len(ring)])
        zs += [r["z0"] - r["depth"], r["z0"], r["z1"]] + ([r["z1"] + r["ceiling_thickness"]] if r["ceiling"] else [])
        for o in r["openings"]:
            p, d, n = edge_frame(r, o["edge"])
            a, b = p + d * o["offset"], p + d * (o["offset"] + o["width"])
            lines += [(d, d @ a), (d, d @ b)]
            quad = np.array([a, b, b + n * o["depth"], a + n * o["depth"]])
            lo, hi = r["z0"] + o["sill"], r["z0"] + o["sill"] + o["height"]
            zs += [lo, hi]
            ops.append((o, r, quad, lo, hi))
    for v in voids:
        pv = np.array(v["polygon"], float)
        for i in range(len(pv)):
            line(pv[i], pv[(i + 1) % len(pv)])
        zs += [v["z_min"], v["z_max"]]
    pts = np.concatenate([r["outer"] for r in rooms])
    arr = poly.Arrangement(lines, pts.min(0) - 0.5, pts.max(0) + 0.5)
    zs = sorted(zs)
    zs = np.array([z for i, z in enumerate(zs) if i == 0 or z - zs[i - 1] > 1e-6])
    mid = (zs[:-1] + zs[1:]) / 2
    C = arr.centers()
    nC, nZ = len(C), len(mid)
    inn = {r["id"]: poly.inside(C, r["inner"]) for r in rooms}
    out = {r["id"]: poly.inside(C, r["outer"]) for r in rooms}
    solid = np.zeros((nC, nZ), bool)
    air_room = np.full((nC, nZ), -1)                # index of the room whose air fills the prism
    for r in rooms:                                  # walls of r, not inside a peer on the same heights
        blocked = np.zeros(nC, bool)
        for q in rooms:
            if q is r or overlap_z(q, r):
                blocked |= inn[q["id"]]
        wall = out[r["id"]] & ~blocked
        solid[wall] |= (mid > r["z0"] - r["depth"]) & (mid < r["z1"])
        if r["ceiling"]:
            cap = (wall | inn[r["id"]])
            solid[cap] |= (mid > r["z1"]) & (mid < r["z1"] + r["ceiling_thickness"])
        solid[inn[r["id"]]] |= (mid > r["z0"] - r["depth"]) & (mid < r["z0"])
    for k, r in enumerate(rooms):
        z = (mid > r["z0"]) & (mid < r["z1"])
        sel = np.ix_(inn[r["id"]], z)
        solid[sel] = False
        air_room[sel] = k
    air_open = np.full((nC, nZ), -1)
    for k, (o, r, quad, lo, hi) in enumerate(ops):
        sel = np.ix_(poly.inside(C, quad), (mid > lo) & (mid < hi))
        solid[sel] = False
        air_open[sel] = k
    for v in voids:
        solid[np.ix_(poly.inside(C, np.array(v["polygon"], float)), (mid > v["z_min"]) & (mid < v["z_max"]))] = False
    edges = arr.neighbors()
    owner = np.array([next((r["id"] for r in rooms if out[r["id"]][c]), rooms[0]["id"]) for c in range(nC)])
    groups, nV = {}, len(arr.V)
    vid = lambda v, k: v + nV * k

    def add(tag, plane, loop):
        groups.setdefault((tag, plane), []).append(loop)
    line_cache = {}
    for c in np.nonzero(solid.any(1))[0]:
        cell = arr.cells[c]
        for k in np.nonzero(solid[c])[0]:
            if k + 1 == nZ or not solid[c, k + 1]:
                add(_flat_tag(c, k + 1, True, air_room, air_open, rooms, ops, zs, owner, nZ), ("z", k + 1, 1), [vid(v, k + 1) for v in cell])
            if k == 0 or not solid[c, k - 1]:
                add(_flat_tag(c, k, False, air_room, air_open, rooms, ops, zs, owner, nZ), ("z", k, -1), [vid(v, k) for v in cell][::-1])
            for a, b in zip(cell, cell[1:] + cell[:1]):
                n = edges.get((b, a))
                if n is not None and solid[n, k]:
                    continue
                if n is not None and air_open[n, k] >= 0:
                    tag = ("reveal", ops[air_open[n, k]][0]["id"])
                elif n is not None and air_room[n, k] >= 0:
                    tag = ("wall", rooms[air_room[n, k]]["id"])
                else:
                    tag = ("exterior", str(owner[c]))
                key = (min(a, b), max(a, b))
                if key not in line_cache:
                    line_cache[key] = arr.line_of(a, b)
                ln = line_cache[key]
                nrm = arr.lines[ln][0]
                e = arr.V[b] - arr.V[a]
                side = 1 if e[1] * nrm[0] - e[0] * nrm[1] > 0 else -1
                add(tag, ("l", ln, side), [vid(a, k), vid(b, k), vid(b, k + 1), vid(a, k + 1)])
    P = np.concatenate([np.column_stack([arr.V, np.full(nV, z)]) for z in zs])
    return _merge(groups, P, arr.lines, zs), {"cells": nC, "slabs": nZ, "prisms": int(solid.sum()), "faces_before_merge": sum(len(g) for g in groups.values()),
                                              "volume_m3": float(sum(abs(poly.area(arr.V[arr.cells[c]])) * (np.diff(zs) * solid[c]).sum() for c in range(nC) if solid[c].any()))}


def _flat_tag(c, k, up, air_room, air_open, rooms, ops, zs, owner, nZ):
    s = k if up else k - 1            # the air slab next to this face
    if 0 <= s < nZ:
        if air_open[c, s] >= 0:
            return ("reveal", ops[air_open[c, s]][0]["id"])
        if air_room[c, s] >= 0:
            return ("floor" if up else "ceiling", rooms[air_room[c, s]]["id"])
    return ("top" if up else "under", str(owner[c]))


def _merge(groups, P, lines, zs):
    """Merge coplanar faces of one tag, drop vertices that are straight everywhere, triangulate."""
    bounds, near = {}, {}
    for key, loops in groups.items():
        e = {}
        for lp in loops:
            for a, b in zip(lp, lp[1:] + lp[:1]):
                if (b, a) in e:
                    del e[(b, a)]
                else:
                    e[(a, b)] = True
        bounds[key] = list(e)
        for a, b in e:
            near.setdefault(a, set()).add(b)
            near.setdefault(b, set()).add(a)
    drop = set()
    for v, nb in near.items():
        if len(nb) == 2:
            a, b = (P[w] - P[v] for w in nb)
            if np.linalg.norm(np.cross(a, b)) < 1e-9 * max(np.linalg.norm(a) * np.linalg.norm(b), 1e-12) and a @ b < 0:
                drop.add(v)
    out = {}
    for (tag, plane), E in bounds.items():
        if plane[0] == "z":
            U, W = np.array([1.0, 0, 0]), np.array([0, plane[2] * 1.0, 0])
        else:
            n = lines[plane[1]][0] * plane[2]
            U, W = np.array([-n[1], n[0], 0.0]), np.array([0, 0, 1.0])
        xy = lambda v: (float(P[v] @ U), float(P[v] @ W))
        nxt = {}
        for a, b in E:
            nxt.setdefault(a, []).append(b)
        loops = []
        while nxt:
            start = next(iter(nxt))
            cur, lp, prev = start, [], None
            while True:
                opts = nxt[cur]
                if len(opts) == 1 or prev is None:
                    b = opts.pop(0)
                else:                                   # a pinch: take the sharpest left turn so the loops stay apart
                    q, p0 = np.array(xy(cur)), np.array(xy(prev))
                    din = np.arctan2(*(q - p0)[::-1])
                    turn = lambda w: (np.arctan2(*(np.array(xy(w)) - q)[::-1]) - din + np.pi) % (2 * np.pi)
                    b = max(opts, key=turn)
                    opts.remove(b)
                if not nxt[cur]:
                    del nxt[cur]
                lp.append(cur)
                prev, cur = cur, b
                if cur == start:
                    break
            lp = [v for v in lp if v not in drop]
            if len(lp) >= 3:
                loops.append([(v, *xy(v)) for v in lp])
        for grp in poly.classify_loops(loops):
            out.setdefault(tag, []).extend(poly.triangulate(grp))
    return {tag: (P, np.array(F)) for tag, F in out.items()}


def compact(P, F):
    used = np.unique(F)
    back = np.zeros(len(P), int)
    back[used] = np.arange(len(used))
    return P[used], back[F]

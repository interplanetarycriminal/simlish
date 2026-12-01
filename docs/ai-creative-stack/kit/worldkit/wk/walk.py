"""Walk a built world: a walkable surface from the built triangles, then every declared connection, path and door swing.

Columns are cast through all collision triangles. A node is an up-facing surface that is not too steep with enough head room
straight above. Each node gets the horizontal distance to the nearest geometry in the agent's height band, so a lintel, a
table top and a wall all count. Routes are found by threshold: the widest route decides, and the tightest point is measured
again exactly on the triangles. Grid error is stated: a route is refused only when even the grid's slack would not save it.
"""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

from . import measure, poly, readback as rb, shell
from .measure import Checks, r4

SAMPLE = 0.02


class Scene:
    """Collision triangles with the name of the thing each belongs to."""

    def __init__(self, w, build_dir):
        self.w = w
        items, self.stats, _ = rb.load(build_dir / "world.glb")
        self.ctx = {"items": items, "by": {}}
        for it in items:
            if it.kind:
                self.ctx["by"].setdefault(it.kind, {})[it.id if it.kind != "shell" else it.name] = it
        T, owner, self.names, self.notes = [], [], [], []
        cols = {}
        if (build_dir / "colliders.glb").is_file():
            cols = {it.id: it for it in rb.load(build_dir / "colliders.glb")[0]}

        def put(name, tri):
            if len(tri):
                self.names.append(name)
                T.append(tri)
                owner.append(np.full(len(tri), len(self.names) - 1))
        for it in items:
            if it.kind == "shell":
                put(f"room {it.id}", it.T)
            elif it.kind == "terrain_tile":
                put(f"terrain {it.id}", it.T)
            elif it.kind in ("door", "window"):
                put(f"{it.kind} {it.id}", it.T)
            elif it.kind == "placement":
                p = w.placements.get(it.id)
                if p is None:
                    self.notes.append(f"{it.id} is in the file but not in the manifest")
                    put(it.id, it.T)
                    continue
                kind = w.assets[p["asset"]].get("collider", {"kind": "mesh"})["kind"]
                if p.get("collides") is False or kind == "none":
                    continue
                if it.id in cols:
                    put(it.id, cols[it.id].T)
                elif len(it.T):
                    put(it.id, it.T)
                else:
                    self.notes.append(f"{it.id} has no collision geometry (a splat or missing asset without a proxy)")
        self.T = np.concatenate(T) if T else np.zeros((0, 3, 3))
        self.owner = np.concatenate(owner) if owner else np.zeros(0, int)
        n = np.cross(self.T[:, 1] - self.T[:, 0], self.T[:, 2] - self.T[:, 0])
        ln = np.maximum(np.linalg.norm(n, axis=1), 1e-30)
        self.nz = n[:, 2] / ln
        self.slope = np.degrees(np.arccos(np.clip(self.nz, -1, 1)))


class Surface:
    def __init__(self, sc, agent, cell, region, extra=()):
        self.sc, self.agent, self.c = sc, agent, cell
        self.lo = np.array(region[:2], float)
        self.nx, self.ny = (int(np.ceil((region[k + 2] - region[k]) / cell)) for k in (0, 1))
        if self.nx * self.ny > 3_000_000:
            raise ValueError(f"the region needs {self.nx * self.ny} columns at {cell} m; pass a larger --cell")
        ext = np.array(extra, float).reshape(-1, 2)
        xy, col, z, sl = self._cast(ext)
        self._nodes(xy, col, z, sl, len(ext))
        self._clearance()
        self._edges(len(ext))

    # ---- columns

    def _cast(self, ext):
        """Every crossing of every column with a non-vertical triangle."""
        sc, c = self.sc, self.c
        cols, zs, tri = [], [], []
        k = np.abs(sc.nz) > 1e-6
        idx = np.nonzero(k)[0]
        for t in idx:
            a, b, d = sc.T[t]
            lo = np.floor((sc.T[t][:, :2].min(0) - self.lo) / c - 0.5).astype(int)
            hi = np.ceil((sc.T[t][:, :2].max(0) - self.lo) / c - 0.5).astype(int)
            i0, i1, j0, j1 = max(lo[0], 0), min(hi[0], self.nx - 1), max(lo[1], 0), min(hi[1], self.ny - 1)
            if i1 < i0 or j1 < j0:
                continue
            X = self.lo[0] + (np.arange(i0, i1 + 1) + 0.5) * c
            Y = self.lo[1] + (np.arange(j0, j1 + 1) + 0.5) * c
            det = (b[0] - a[0]) * (d[1] - a[1]) - (d[0] - a[0]) * (b[1] - a[1])
            px, py = X[:, None] - a[0], Y[None, :] - a[1]
            u = (px * (d[1] - a[1]) - (d[0] - a[0]) * py) / det
            v = ((b[0] - a[0]) * py - px * (b[1] - a[1])) / det
            hit = (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9)
            if hit.any():
                ii, jj = np.nonzero(hit)
                cols.append((ii + i0) * self.ny + jj + j0)
                zs.append(a[2] + u[hit] * (b[2] - a[2]) + v[hit] * (d[2] - a[2]))
                tri.append(np.full(len(ii), t))
        ng = self.nx * self.ny
        if len(ext):
            A, B, D = sc.T[idx, 0], sc.T[idx, 1], sc.T[idx, 2]
            det = (B[:, 0] - A[:, 0]) * (D[:, 1] - A[:, 1]) - (D[:, 0] - A[:, 0]) * (B[:, 1] - A[:, 1])
            for q in range(len(ext)):
                px, py = ext[q, 0] - A[:, 0], ext[q, 1] - A[:, 1]
                u = (px * (D[:, 1] - A[:, 1]) - (D[:, 0] - A[:, 0]) * py) / det
                v = ((B[:, 0] - A[:, 0]) * py - px * (B[:, 1] - A[:, 1])) / det
                h = np.nonzero((u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9))[0]
                cols.append(np.full(len(h), ng + q))
                zs.append(A[h, 2] + u[h] * (B[h, 2] - A[h, 2]) + v[h] * (D[h, 2] - A[h, 2]))
                tri.append(idx[h])
        cols, zs, tri = (np.concatenate(x) if x else np.zeros(0) for x in (cols, zs, tri))
        o = np.lexsort((zs, cols))
        cols, zs, tri = cols[o].astype(np.int64), zs[o], tri[o].astype(int)
        g = np.arange(ng)
        xy = np.concatenate([np.stack([self.lo[0] + (g // self.ny + 0.5) * c, self.lo[1] + (g % self.ny + 0.5) * c], 1), ext])
        return xy, cols, zs, tri

    def _nodes(self, xy, col, z, tri, n_ext):
        sc, ag = self.sc, self.agent
        H = ag["height_m"]
        up = sc.nz[tri] > 0
        ok = up & (sc.slope[tri] <= ag["max_slope_deg"] + 1e-6)
        # merge repeated crossings (shared edges), keeping the steepest so an edge of a cliff is not a floor
        nxt_z = np.full(len(z), np.inf)
        j = np.full(len(z), -1)
        # next distinct surface above in the same column
        for k in range(len(z) - 2, -1, -1):
            if col[k + 1] == col[k]:
                if z[k + 1] - z[k] > 1e-4:
                    nxt_z[k] = z[k + 1]
                else:
                    nxt_z[k] = nxt_z[k + 1]
                    j[k] = k + 1
        ok &= nxt_z - z >= H - 1e-6
        first = np.ones(len(z), bool)
        first[1:] = (col[1:] != col[:-1]) | (z[1:] - z[:-1] > 1e-4)
        # a repeated crossing is a node when any of its triangles is walkable and it is the first of its run
        run = np.cumsum(first) - 1
        any_ok = np.zeros(run.max() + 1 if len(run) else 0, bool)
        sl = np.zeros(len(any_ok))
        if len(run):
            np.logical_or.at(any_ok, run, ok)
            np.maximum.at(sl, run, np.where(ok, sc.slope[tri], 0.0))
        keep = first & any_ok[run] if len(run) else first
        self.col, self.z, self.slope = col[keep], z[keep], sl[run[keep]] if len(run) else z
        self.head = np.where(np.isfinite(nxt_z[keep]), nxt_z[keep] - z[keep], np.inf)
        self.xy = xy[self.col]
        self.n = len(self.z)

    # ---- clearance

    def _clearance(self):
        """Distance from each node to the outlines of all triangles cut to its height band. A node under or inside such an
        outline has no head room and is gone already, so outlines are enough."""
        sc, ag = self.sc, self.agent
        reach = REACH
        self.clear = np.full(self.n, reach)
        self.near = np.full(self.n, -1)
        if not self.n:
            return
        lo, hi = self.lo - reach, self.lo + np.array([self.nx, self.ny]) * self.c + reach
        k = (sc.T[..., :2].max(1) >= lo).all(1) & (sc.T[..., :2].min(1) <= hi).all(1)
        walk = (sc.nz > 0) & (sc.slope <= ag["max_slope_deg"] + 1e-6)
        sets = [(low, np.nonzero(k & m)[0]) for low, m in ((ag["max_step_m"], ~walk), (lift_of(ag), walk))]
        order = np.argsort(self.z, kind="stable")
        s = 0
        while s < self.n:
            e = int(np.searchsorted(self.z[order], self.z[order[s]] + 0.02, side="right"))
            ids = order[s:e]
            zm = (self.z[ids[0]] + self.z[ids[-1]]) / 2
            box = self.xy[ids].min(0) - reach, self.xy[ids].max(0) + reach
            for low, tri in sets:
                P, who = outline_points(sc.T[tri], zm + low + 5e-3, zm + ag["height_m"] - 1e-4, box)
                if len(P):
                    d, i = cKDTree(P).query(self.xy[ids], distance_upper_bound=reach, workers=-1 if len(ids) > 20000 else 1)
                    better = d < self.clear[ids]
                    self.clear[ids[better]] = d[better]
                    self.near[ids[better]] = tri[who[i[better]]]
            s = e

    def exact(self, node):
        """Horizontal distance from a node to the triangles in its height band, without sampling. Returns (distance, owner)."""
        sc, ag = self.sc, self.agent
        x, y, z = *self.xy[node], self.z[node]
        lift = lift_of(ag)
        best, who = REACH, None
        walk = (sc.nz > 0) & (sc.slope <= ag["max_slope_deg"] + 1e-6)
        box = (sc.T[..., 0].max(1) > x - best) & (sc.T[..., 0].min(1) < x + best) & (sc.T[..., 1].max(1) > y - best) & (sc.T[..., 1].min(1) < y + best)
        for t in np.nonzero(box & (sc.T[..., 2].max(1) > z + ag["max_step_m"]) & (sc.T[..., 2].min(1) < z + ag["height_m"]))[0]:
            p = poly.convex_clip(sc.T[t], np.array([0, 0, 1.0]), z + (lift if walk[t] else ag["max_step_m"]) + 1e-3)
            p = poly.convex_clip(p, np.array([0, 0, -1.0]), -(z + ag["height_m"] - 1e-4))
            if len(p) < 2:
                continue
            q = p[:, :2]
            d = float(poly.edge_distance([[x, y]], q)[0])
            if len(q) >= 3 and abs(poly.area(q)) > 1e-10 and poly.inside([[x, y]], q)[0]:
                d = 0.0
            if d < best:
                best, who = d, sc.names[sc.owner[t]]
        return best, who

    # ---- graph

    def _edges(self, n_ext):
        ng = self.nx * self.ny
        step = self.agent["max_step_m"] + 1e-6
        on_grid = self.col < ng
        # layer number of each node within its column
        layer = np.zeros(self.n, int)
        for k in range(1, self.n):
            if self.col[k] == self.col[k - 1]:
                layer[k] = layer[k - 1] + 1
        nl = layer[on_grid].max() + 1 if on_grid.any() else 0
        grid = np.full((nl, self.nx, self.ny), -1)
        g = np.nonzero(on_grid)[0]
        grid[layer[g], self.col[g] // self.ny, self.col[g] % self.ny] = g
        I, J = [], []
        for di, dj in ((1, 0), (0, 1), (1, 1), (1, -1)):
            sa = (slice(0, self.nx - di), slice(max(0, -dj), self.ny - max(0, dj)))
            sb = (slice(di, self.nx), slice(max(0, dj), self.ny - max(0, -dj)))
            for la in range(nl):
                for lb in range(nl):
                    a, b = grid[la][sa].ravel(), grid[lb][sb].ravel()
                    k = (a >= 0) & (b >= 0)
                    a, b = a[k], b[k]
                    k = np.abs(self.z[a] - self.z[b]) <= step
                    I.append(a[k])
                    J.append(b[k])
        ext = np.nonzero(~on_grid)[0]
        if len(ext):
            tree = cKDTree(self.xy)
            for a, nb in zip(ext, tree.query_ball_point(self.xy[ext], 1.05 * self.c)):
                nb = np.array([b for b in nb if b != a and abs(self.z[b] - self.z[a]) <= step], int)
                I.append(np.full(len(nb), a))
                J.append(nb)
        I, J = (np.concatenate(x) if x else np.zeros(0, int) for x in (I, J))
        self.I, self.J = I.astype(int), J.astype(int)
        self.len = np.linalg.norm(np.column_stack([self.xy[self.I] - self.xy[self.J], self.z[self.I] - self.z[self.J]]), axis=1) if len(I) else np.zeros(0)

    def graph(self, ok, max_step=None):
        k = ok[self.I] & ok[self.J]
        if max_step is not None:
            k &= np.abs(self.z[self.I] - self.z[self.J]) <= max_step + 1e-6
        return coo_matrix((self.len[k] + 1e-9, (self.I[k], self.J[k])), shape=(self.n, self.n)).tocsr()

    def widest(self, A, B, allow, max_step=None):
        """Largest clearance t for which some node of A reaches some node of B through allowed nodes with clearance >= t."""
        A, B = A & allow, B & allow
        if not A.any() or not B.any():
            return None
        vals = np.unique(self.clear[allow])

        def joined(t):
            ok = allow & (self.clear >= t)
            a, b = A & ok, B & ok
            if not a.any() or not b.any():
                return False
            _, lab = connected_components(self.graph(ok, max_step), directed=False)
            return bool(np.intersect1d(lab[a], lab[b]).size)
        lo, hi = 0, len(vals) - 1
        if not joined(vals[0]):
            return None
        while lo < hi:
            m = (lo + hi + 1) // 2
            lo, hi = (m, hi) if joined(vals[m]) else (lo, m - 1)
        return float(vals[lo])

    def route(self, A, B, allow, t, max_step=None):
        """Shortest route at clearance >= t, pushed off the walls. Node ids from A to B."""
        ok = allow & (self.clear >= t - 1e-9)
        a, b = np.nonzero(A & ok)[0], np.nonzero(B & ok)[0]
        if not len(a) or not len(b):
            return []
        g = self.graph(ok, max_step).tocoo()
        pen = 1 + 0.6 * np.maximum(0, 0.6 - np.minimum(self.clear[g.row], self.clear[g.col])) / 0.6
        g = coo_matrix((g.data * pen, (g.row, g.col)), shape=g.shape).tocsr()
        dist, pre, _ = dijkstra(g, directed=False, indices=a, return_predecessors=True, min_only=True)
        end = b[np.argmin(dist[b])]
        if not np.isfinite(dist[end]):
            return []
        out = [int(end)]
        while pre[out[-1]] >= 0:
            out.append(int(pre[out[-1]]))
        return out[::-1]


REACH = 1.2


def lift_of(ag):
    """Ground that rises no faster than the agent can climb is ground, not an obstacle. Solids are caught by their sides."""
    return max(ag["max_step_m"], REACH * np.tan(np.radians(min(ag["max_slope_deg"], 80))) + 0.01)


def outline_points(T, lo, hi, box):
    """Plan points every 2 cm along the outlines of triangles cut to lo < z < hi, with the triangle each belongs to."""
    z = T[..., 2]
    k = np.nonzero((z.max(1) > lo) & (z.min(1) < hi) & (T[..., :2].max(1) >= box[0]).all(1) & (T[..., :2].min(1) <= box[1]).all(1))[0]
    T, z = T[k], z[k]
    A, B, W = [], [], []
    for i, j in ((0, 1), (1, 2), (2, 0)):                      # the edges, cut to the band
        a, b, za, zb = T[:, i], T[:, j], z[:, i], z[:, j]
        dz = zb - za
        with np.errstate(divide="ignore", invalid="ignore"):
            t0, t1 = (lo - za) / dz, (hi - za) / dz
        flat = np.abs(dz) < 1e-12
        s0 = np.where(flat, np.where((za > lo) & (za < hi), 0.0, 1.0), np.clip(np.minimum(t0, t1), 0, 1))
        s1 = np.where(flat, np.where((za > lo) & (za < hi), 1.0, 0.0), np.clip(np.maximum(t0, t1), 0, 1))
        q = s1 > s0
        A.append((a + (b - a) * s0[:, None])[q])
        B.append((a + (b - a) * s1[:, None])[q])
        W.append(k[q])
    for h in (lo, hi):                                          # the cuts
        for i, j, m in ((0, 1, 2), (1, 2, 0), (2, 0, 1)):
            # vertex i alone on one side: the cut joins edges i-j and i-m
            si, sj, sm = z[:, i] - h, z[:, j] - h, z[:, m] - h
            q = (si * sj < 0) & (si * sm < 0)
            if q.any():
                a, b, c = T[q, i], T[q, j], T[q, m]
                A.append(a + (b - a) * (si[q] / (si[q] - sj[q]))[:, None])
                B.append(a + (c - a) * (si[q] / (si[q] - sm[q]))[:, None])
                W.append(k[q])
            q = (np.abs(si) < 1e-12) & (sj * sm < 0)            # through a vertex
            if q.any():
                A.append(T[q, i])
                B.append(T[q, j] + (T[q, m] - T[q, j]) * (sj[q] / (sj[q] - sm[q]))[:, None])
                W.append(k[q])
    if not A:
        return np.zeros((0, 2)), np.zeros(0, int)
    A, B, W = np.concatenate(A)[:, :2], np.concatenate(B)[:, :2], np.concatenate(W)
    n = np.ceil(np.linalg.norm(B - A, axis=1) / SAMPLE).astype(int) + 1
    i = np.repeat(np.arange(len(A)), n + 1)
    t = (np.arange(len(i)) - np.repeat(np.cumsum(n + 1) - (n + 1), n + 1)) / n[i]
    P = A[i] + (B - A)[i] * t[:, None]
    keep = ((P >= box[0]) & (P <= box[1])).all(1)
    return P[keep], W[i][keep]


# ----------------------------------------------------------------------------- the checks

def region_of(w, sc):
    P = [r["outer"] for r in w.rooms]
    for p in w.m.get("paths", []):
        P += [np.array(p["points"], float)] if p.get("points") else []
        P += [np.array([e[:2]], float) for e in (p["from"], p["to"]) if not isinstance(e, str)]
        for e in (p["from"], p["to"]):
            it = sc.ctx["by"].get("placement", {}).get(e) if isinstance(e, str) else None
            if it is not None and len(it.T):
                P.append(it.T.reshape(-1, 3)[:, :2])
    if not P:
        return None
    P = np.concatenate(P)
    lo, hi = P.min(0) - 3.0, P.max(0) + 3.0
    if len(sc.T):
        g = sc.T.reshape(-1, 3)[:, :2]
        lo, hi = np.maximum(lo, g.min(0)), np.minimum(hi, g.max(0))
    return [*lo, *hi]


def portals(w, sc, cell):
    """Points on the center line of the free part of every connecting opening, so a tight doorway is tested on center."""
    out, info = [], {}
    for c in w.connections:
        if c["via"] not in w.openings:
            continue
        r, o = w.openings[c["via"]]
        if o["id"] in info:
            continue
        p = measure.passage(w, r, o, sc.ctx)
        p0, d, n, z0 = p["frame"]
        mid = p0 + d * (p["from"] + p["to"]) / 2
        ts = np.arange(-0.7, o["depth"] + 0.7 + 1e-9, cell * 0.9)
        out += [mid + n * t for t in ts]
        info[o["id"]] = p
    for p in w.m.get("paths", []):
        if p.get("points"):
            out += list(course(p, cell))          # the drawn line itself, not the nearest grid columns
    return np.array(out).reshape(-1, 2), info


def course(p, cell):
    from .build import smooth_line
    pts = smooth_line(p["points"])
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
    t = np.linspace(0, s[-1], max(2, int(s[-1] / (cell * 0.8)) + 1))
    return np.stack([np.interp(t, s, pts[:, k]) for k in (0, 1)], 1)


def walk(w, build_dir, agent=None, cell=None, refine=True):
    agent = {**w.agent, **(agent or {})}
    sc = Scene(w, build_dir)
    ck = Checks()
    cell = cell or min(0.05, agent["radius_m"] / 3)
    if not len(sc.T) or region_of(w, sc) is None:
        ck.add("walk", None, reason="no rooms and no paths, so nothing to walk")
        return ck, {"agent": agent, "cell_m": cell}, None
    if cell > agent["radius_m"] / 2:
        ck.add("cell size", None, reason=f"cells of {cell} m are too coarse for a radius of {agent['radius_m']} m")
        return ck, {"agent": agent, "cell_m": cell}, None
    pts, info = portals(w, sc, cell)
    sf = Surface(sc, agent, cell, region_of(w, sc), pts)
    out = {"agent": agent, "cell_m": cell, "grid_slack_m": r4(cell * 0.7072), "columns": sf.nx * sf.ny, "nodes": sf.n, "collision_triangles": int(len(sc.T)), "routes": {}}
    for note in sc.notes:
        ck.add("collision geometry", None, reason=note)
    inside = {r["id"]: poly.inside(sf.xy, r["inner"]) & (sf.z > r["z0"] - 0.05) & (sf.z < r["z1"]) for r in w.rooms}
    outside = np.ones(sf.n, bool)
    for r in w.rooms:
        outside &= ~(poly.inside(sf.xy, r["outer"]) & (sf.z > r["z0"] - r["depth"] - 0.05) & (sf.z < r["z1"] + 0.3))
    main = {}
    for r in w.rooms:
        main[r["id"]] = main_part(sf, inside[r["id"]], agent["radius_m"], r["z0"])
        if not main[r["id"]].any():
            ck.add(f"room {r['id']}: standing room", False, reason="no place in it where the agent fits")
    everything = np.ones(sf.n, bool)
    main["outside"] = main_part(sf, outside, agent["radius_m"])
    for c in w.connections:
        _connection(ck, w, sf, c, agent, inside, outside, main, info, out)
    _reach(ck, w, sf, agent, main, outside)
    for p in w.m.get("paths", []):
        _path(ck, w, sf, p, agent, main, everything, out)
    _swings(ck, w, sc)
    if refine and cell > 0.02 and any(c["status"] == "UNKNOWN" and c.get("slack") for c in ck.items):
        return walk(w, build_dir, agent, cell / 2, False)
    return ck, out, sf


def main_part(sf, sel, radius, floor=None):
    """Largest connected place where the agent fits. With a floor height, only places that include some of that floor."""
    ok = sel & (sf.clear >= radius - sf.c * 0.7072)
    if not ok.any():
        return ok
    _, lab = connected_components(sf.graph(ok), directed=False)
    at = ok if floor is None else ok & (np.abs(sf.z - floor) < 0.06)
    if not at.any():
        return at
    keep = np.unique(lab[at])
    u, n = np.unique(lab[ok], return_counts=True)
    k = np.isin(u, keep)
    return ok & (lab == u[k][n[k].argmax()])


def verdict(width, need, slack):
    """PASS, FAIL or UNKNOWN for a widest clearance found on the grid. The true value lies in [width, width + slack]."""
    if width is None:
        return False
    return True if width >= need - 1e-6 else False if width + slack < need else None


def _describe(sf, ids, need):
    """Numbers of a route, its tightest point measured exactly."""
    ids = np.array(ids)
    cand = ids[np.argsort(sf.clear[ids])[:12]]
    ex = [(sf.exact(i), i) for i in cand]
    (d, who), node = min(ex, key=lambda e: e[0][0])
    dz = np.abs(np.diff(sf.z[ids])) if len(ids) > 1 else np.zeros(1)
    L = np.linalg.norm(np.diff(np.column_stack([sf.xy[ids], sf.z[ids]]), axis=0), axis=1).sum() if len(ids) > 1 else 0.0
    head = sf.head[ids]
    return {"length_m": r4(L), "tightest_width_m": r4(2 * d), "needed_width_m": r4(2 * need), "tightest_at": [r4(v) for v in (*sf.xy[node], sf.z[node])], "tightest_between": who,
            "least_head_room_m": r4(head.min()) if np.isfinite(head.min()) else None, "largest_step_m": r4(dz.max()), "steepest_deg": r4(sf.slope[ids].max()), "climb_m": r4(np.abs(np.diff(sf.z[ids])).sum() if len(ids) > 1 else 0)}


def _line(sf, ids):
    step = max(1, len(ids) // 60)
    keep = [*ids[::step], ids[-1]] if len(ids) else []
    return [[r4(v) for v in (*sf.xy[i], sf.z[i])] for i in keep]


def opening_quad(r, o, grow=0.02):
    p, d, n = shell.edge_frame(r, o["edge"])
    a, b = p + d * (o["offset"] - grow), p + d * (o["offset"] + o["width"] + grow)
    return np.array([a - n * grow, a + n * (o["depth"] + grow), b + n * (o["depth"] + grow), b - n * grow])


def _connection(ck, w, sf, c, agent, inside, outside, main, info, out):
    name = f"connection {c['id']}"
    need = max(agent["radius_m"], (c.get("min_width") or 0) / 2)
    step = min(agent["max_step_m"], c.get("max_step", 9e9))
    A = main[c["from"]]
    if c["via"] in w.openings:
        r, o = w.openings[c["via"]]
        quad = opening_quad(r, o)
        z0 = r["z0"] + o["sill"]
        gate = poly.inside(sf.xy, quad) & (np.abs(sf.z - z0) < o["height"])
        mid = quad.mean(0)
        near = np.linalg.norm(sf.xy - mid, axis=1) < 2.5 + o["width"]
        p, d, n = shell.edge_frame(r, o["edge"])
        t = (sf.xy - p) @ n
        if c["to"] == "outside":
            # out means out: the largest walkable place outdoors, not a landing that leads nowhere
            near = np.linalg.norm(sf.xy - mid, axis=1) < 6.0 + o["width"]
            B = main["outside"] & near & (t > o["depth"] + 0.5)
            side = outside & near
        else:
            B, side = main[c["to"]], inside[c["to"]]
        allow = inside[c["from"]] | gate | side
    else:
        it = sf.sc.ctx["by"].get("placement", {}).get(c["via"])
        if it is None or not len(it.T):
            ck.add(name, None, reason=f"{c['via']} has no geometry")
            return
        lo, hi = it.lo - 0.4, it.hi + 0.4
        gate = ((sf.xy > lo[:2]) & (sf.xy < hi[:2])).all(1) & (sf.z > lo[2]) & (sf.z < hi[2] + 0.1)
        B = main["outside"] if c["to"] == "outside" else main[c["to"]]
        allow = inside[c["from"]] | gate | (outside if c["to"] == "outside" else inside[c["to"]])
    width = sf.widest(A, B, allow, step)
    slack = sf.c * 0.7072
    st = verdict(width, need, slack)
    if width is None:
        ck.add(name, False, reason=_why_not(sf, A, B, allow, gate, step, c, agent), from_=c["from"], to=c["to"])
        return
    ids = sf.route(A, B, allow, width, step)          # the widest way through, so its tightest point is the opening's own
    d = _describe(sf, ids, need)
    out["routes"][c["id"]] = _line(sf, ids)
    bad = None
    if c.get("min_height") and d["least_head_room_m"] is not None and d["least_head_room_m"] < c["min_height"] - 1e-6:
        st, bad = False, f"head room {d['least_head_room_m']} m, {c['min_height']} m required"
    if st is False and bad is None:
        bad = f"too narrow: {d['tightest_width_m']} m at {d['tightest_at']} beside {d['tightest_between']}, {d['needed_width_m']} m needed"
    if st is None:
        bad = f"the widest route on this grid is {r4(2 * width)} m, {r4(2 * need)} m is needed and the grid cannot tell"
    ck.add(name, st, **d, reason=bad, widest_m=r4(2 * width), slack=st is None)


def _why_not(sf, A, B, allow, gate, step, c, agent):
    if not A.any():
        return f"nobody can stand in {c['from']}"
    if not B.any():
        return f"there is no ground on the {c['to']} side" if c["to"] == "outside" else f"nobody can stand in {c['to']}"
    if not (gate & allow).any():
        return "there is no walkable surface in the opening (no floor, too steep, or too little head room)"
    if sf.widest(A, B, allow, 9e9) is not None:
        return f"a step higher than {r4(step)} m"
    # both sides exist but do not join: how far apart are they where they come closest?
    ok = allow & (sf.clear >= agent["radius_m"] - sf.c * 0.7072)
    _, lab = connected_components(sf.graph(ok), directed=False)
    sa, sb = ok & np.isin(lab, np.unique(lab[A & ok])), ok & np.isin(lab, np.unique(lab[B & ok]))
    if sa.any() and sb.any():
        d, i = cKDTree(sf.xy[sa]).query(sf.xy[sb], distance_upper_bound=0.25)
        k = np.isfinite(d)
        if k.any():
            dz = np.abs(sf.z[sb][k] - sf.z[sa][i[k]])
            j = int(dz.argmin())
            return f"a height change of {r4(dz[j])} m near {[r4(v) for v in sf.xy[sb][k][j]]}, the largest allowed step is {r4(step)} m"
    return f"the surfaces on the two sides do not join (too steep, too narrow or a gap); slopes up to {agent['max_slope_deg']} degrees and steps up to {r4(step)} m are allowed"


def _reach(ck, w, sf, agent, main, outside):
    """Every room that has a connection is reachable from every other one, walls, furniture and all."""
    ok = sf.clear >= agent["radius_m"] - 1e-6
    _, lab = connected_components(sf.graph(ok), directed=False)
    linked = {r for c in w.connections for r in (c["from"], c["to"]) if r != "outside"}
    comp = {}
    for r in w.rooms:
        sel = main[r["id"]] & ok
        if r["id"] not in linked:
            ck.add(f"room {r['id']}: way in", None, reason="no connection declares how to get in")
            continue
        if sel.any():
            u, n = np.unique(lab[sel], return_counts=True)
            comp[r["id"]] = u[n.argmax()]
    if len(comp) > 1:
        u, n = np.unique(list(comp.values()), return_counts=True)
        big = u[n.argmax()]
        cut = [k for k, v in comp.items() if v != big]
        ck.add("all connected rooms reach each other", not cut, cut_off=cut)


def _endpoint(sf, w, e, main, need):
    if isinstance(e, str):
        if e in main:
            return main[e], None
        it = sf.sc.ctx["by"].get("placement", {}).get(e)
        if it is None or not len(it.T):
            return np.zeros(sf.n, bool), f"{e} has no geometry"
        d = np.linalg.norm(np.maximum(np.maximum(it.lo[:2] - sf.xy, sf.xy - it.hi[:2]), 0), axis=1)
        return (d < need + 0.35) & (np.abs(sf.z - it.lo[2]) < 0.35) & (sf.clear >= need - sf.c * 0.7072), None
    d = np.linalg.norm(sf.xy - np.array(e[:2]), axis=1)
    k = d < 0.3
    if not k.any():
        return k, f"no walkable ground within 0.3 m of {e[:2]}"
    best = d + 0.2 * np.abs(sf.z - e[2])
    return k & (best <= best[k].min() + 0.15), None


def _path(ck, w, sf, p, agent, main, everything, out):
    name = f"path {p['id']}"
    need = max(agent["radius_m"], p["width"] / 2)
    A, ea = _endpoint(sf, w, p["from"], main, need)
    B, eb = _endpoint(sf, w, p["to"], main, need)
    if not A.any() or not B.any():
        ck.add(name, False, reason=ea or eb or "an end has no place to stand")
        return
    allow = everything & (sf.slope <= min(p["max_slope_deg"], agent["max_slope_deg"]) + 1e-6)
    step = min(p["max_step"], agent["max_step_m"])
    gates = []
    for cid in p.get("through", []):
        c = next(x for x in w.m["connections"] if x["id"] == cid)
        if c["via"] in w.openings:
            r, o = w.openings[c["via"]]
            gates.append((cid, poly.inside(sf.xy, opening_quad(r, o)) & (np.abs(sf.z - r["z0"] - o["sill"]) < o["height"])))
        else:
            it = sf.sc.ctx["by"]["placement"][c["via"]]
            gates.append((cid, ((sf.xy > it.lo[:2]) & (sf.xy < it.hi[:2])).all(1) & (sf.z > it.lo[2] - 0.05) & (sf.z < it.hi[2] + 0.1)))
    legs = [("start", A), *gates, ("end", B)]
    widths, ids, st = [], [], True
    for (na, a), (nb, b) in zip(legs, legs[1:]):
        wd = sf.widest(a, b, allow, step)
        if wd is None:
            why = f"no route from {na} to {nb} within {p['max_slope_deg']} degrees and steps of {r4(step)} m"
            if sf.widest(a, b, everything, step) is not None:
                steep = "a steeper stretch is in the way"
                why += f" ({steep})"
            elif sf.widest(a, b, allow, agent["max_step_m"]) is not None or sf.widest(a, b, allow, 9e9) is not None:
                why += " (a higher step is in the way)"
            ck.add(name, False, reason=why)
            return
        widths.append(wd)
        v = verdict(wd, need, sf.c * 0.7072)
        st = False if v is False or st is False else None if v is None or st is None else True
        ids += sf.route(a, b, allow, wd, step)
    d = _describe(sf, ids, need)
    out["routes"][p["id"]] = _line(sf, ids)
    why = None
    if st is False:
        why = f"too narrow: {d['tightest_width_m']} m at {d['tightest_at']} beside {d['tightest_between']}, {d['needed_width_m']} m needed"
    elif st is None:
        why = f"the widest route on this grid is {r4(2 * min(widths))} m, {r4(2 * need)} m is needed and the grid cannot tell"
    ck.add(name, st, **d, reason=why, widest_m=r4(2 * min(widths)), slack=st is None)
    if p.get("points"):
        _drawn(ck, w, sf, p, agent, need, out)


def _drawn(ck, w, sf, p, agent, need, out):
    """The course as drawn: ground under every point, width beside it, slope and steps along it."""
    q = course(p, sf.c)
    length = float(np.linalg.norm(np.diff(q, axis=0), axis=1).sum())
    tree = cKDTree(sf.xy)
    d, i = tree.query(q, k=min(6, sf.n))
    ids, miss = [], None
    prev = None
    for a in range(len(q)):
        c = [int(x) for x, e in zip(np.atleast_1d(i[a]), np.atleast_1d(d[a])) if e < 1e-6 and x < sf.n]
        if not c:
            miss = q[a]
            break
        c.sort(key=lambda x: abs(sf.z[x] - prev) if prev is not None else sf.z[x])
        ids.append(c[0])
        prev = sf.z[c[0]]
    name = f"path {p['id']}: as drawn"
    if miss is not None:
        ck.add(name, False, reason=f"no walkable ground at {[r4(v) for v in miss]} (a hole, an obstacle, a wall, or ground too steep)")
        return
    z = np.array([sf.z[k] for k in ids])
    cl = np.array([sf.clear[k] for k in ids])
    k = int(cl.argmin())
    ex, who = sf.exact(ids[k])
    steep = max(float(sf.slope[ids].max()), 0.0)
    jump = float(np.abs(np.diff(z)).max()) if len(z) > 1 else 0.0
    why = None
    if jump > p["max_step"] + 1e-6:
        why = f"a step of {r4(jump)} m, {p['max_step']} m allowed"
    elif steep > p["max_slope_deg"] + 1e-6:
        j = int(np.argmax(sf.slope[ids]))
        why = f"{r4(steep)} degrees at {[r4(v) for v in sf.xy[ids[j]]]}, {p['max_slope_deg']} allowed"
    elif ex < p["width"] / 2 - sf.c * 0.7072:
        why = f"{r4(2 * ex)} m wide at {[r4(v) for v in sf.xy[ids[k]]]} beside {who}, {p['width']} m needed"
    st = why is None if why or ex >= p["width"] / 2 - 1e-6 else None
    if st is None:
        why = f"{r4(2 * ex)} m wide at {[r4(v) for v in sf.xy[ids[k]]]} beside {who}; {p['width']} m needed, within the grid's slack"
    out["routes"][p["id"] + " drawn"] = _line(sf, ids)
    ck.add(name, st, length_m=r4(length), narrowest_m=r4(2 * ex), narrowest_at=[r4(v) for v in sf.xy[ids[k]]], beside=who, steepest_deg=r4(steep), largest_step_m=r4(jump), samples=len(ids), reason=why, slack=st is None)


# ----------------------------------------------------------------------------- door swings

def sector(h, along, inward, R, a0, a1):
    """Convex polygon of the swept floor between two angles (degrees from the closed leaf), counter-clockwise."""
    ang = np.radians(np.linspace(a0, a1, max(2, int((a1 - a0) / 3) + 1)))
    p = np.vstack([h, h + R * (np.cos(ang)[:, None] * along + np.sin(ang)[:, None] * inward)])
    return p if poly.area(p) > 0 else p[::-1]


def _swings(ck, w, sc):
    for oid, (r, o) in w.openings.items():
        if o["kind"] != "door" or o["swing"] not in ("in", "out"):
            continue
        p, d, n = shell.edge_frame(r, o["edge"])
        face = p if o["swing"] == "in" else p + n * o["depth"]
        inward = -n if o["swing"] == "in" else n
        h = face + d * (o["offset"] if o["hinge"] == "start" else o["offset"] + o["width"])
        along = d if o["hinge"] == "start" else -d
        R = o["width"] - 0.01
        z0, z1 = r["z0"] + o["sill"] + 0.015, r["z0"] + o["sill"] + o["height"] - 0.015
        mine = np.array([sc.names[k] == f"door {oid}" for k in sc.owner])
        T, own = sc.T[~mine], sc.owner[~mine]
        near = (T[..., 2].max(1) > z0) & (T[..., 2].min(1) < z1) & (np.linalg.norm(np.maximum(np.maximum(T[..., :2].min(1) - h, h - T[..., :2].max(1)), 0), axis=1) < R)
        hit = None
        for tri, ow in zip(T[near], own[near]):
            q = poly.convex_clip(tri, np.array([0, 0, 1.0]), z0)
            q = poly.convex_clip(q, np.array([0, 0, -1.0]), -z1)
            if not len(q):
                continue
            f = q[:, :2]
            for a0, a1 in ((1.0, min(o["swing_deg"], 90.0) - 0.3), (90.3, o["swing_deg"] - 0.3)):
                if a1 - a0 < 0.5:
                    continue
                S = sector(h + inward * 0.004, along, inward, R - 0.004, a0, a1)
                g = f
                for k in range(len(S)):
                    e = S[(k + 1) % len(S)] - S[k]
                    nn = np.array([-e[1], e[0]]) / np.linalg.norm(e)
                    g = poly.convex_clip(g, nn, nn @ S[k] + 1e-6)
                    if not len(g):
                        break
                if len(g):
                    v = g - h
                    ang = np.degrees(np.arctan2(v @ inward, v @ along))
                    j = int(ang.argmin())
                    if hit is None or ang[j] < hit[0]:
                        hit = (float(ang[j]), sc.names[ow], [r4(x) for x in g[j]], float(np.linalg.norm(v[j])))
        ck.add(f"door swing {oid}", hit is None, swing_deg=o["swing_deg"], leaf_radius_m=r4(R), blocked_at_deg=None if hit is None else r4(hit[0]), blocked_by=None if hit is None else hit[1], at=None if hit is None else hit[2],
               reason=None if hit is None else f"opens to about {hit[0]:.0f} of {o['swing_deg']:.0f} degrees before it meets {hit[1]}")


# ----------------------------------------------------------------------------- picture

def picture(sf, out, path, w, px=None):
    """Plan of the walkable surface: clearance as shade, obstacles dark, routes as lines."""
    from PIL import Image, ImageDraw
    k = max(2, min(10, int(1400 / max(sf.nx, sf.ny))))
    img = np.full((sf.ny, sf.nx, 3), 58, np.uint8)
    g = sf.col < sf.nx * sf.ny
    c = np.clip(sf.clear[g] / 0.9, 0, 1)
    ok = sf.clear >= sf.agent["radius_m"]
    _, lab = connected_components(sf.graph(ok), directed=False)
    u, cnt = np.unique(lab[ok], return_counts=True)
    main = ok & (lab == u[cnt.argmax()]) if len(u) else ok     # wall tops, tables and tree crowns are not part of the walk
    fits = main[g]
    near = cKDTree(sf.xy[main]).query(sf.xy[g], distance_upper_bound=sf.agent["radius_m"] * 1.6)[0] if main.any() else np.full(g.sum(), np.inf)
    floor = np.isfinite(near) & ~fits
    lo, hi = np.array([214, 190, 150]), np.array([246, 240, 226])
    col = np.where(fits[:, None], lo + (hi - lo) * c[:, None], np.where(floor[:, None], np.array([150, 122, 108]), np.array([92, 84, 80])))
    order = np.argsort(sf.z[g], kind="stable")
    ii, jj = sf.col[g] // sf.ny, sf.col[g] % sf.ny
    img[sf.ny - 1 - jj[order], ii[order]] = col[order].astype(np.uint8)
    im = Image.fromarray(img).resize((sf.nx * k, sf.ny * k), Image.NEAREST)
    dr = ImageDraw.Draw(im)
    at = lambda p: ((p[0] - sf.lo[0]) / sf.c * k, (sf.ny - (p[1] - sf.lo[1]) / sf.c) * k)
    pal = ["#1f6f8b", "#b4432f", "#4f7d3a", "#7b4fa0", "#a0701f", "#0f8f7a"]
    for q, (name, line) in enumerate(out["routes"].items()):
        if len(line) > 1:
            dr.line([at(p) for p in line], fill=pal[q % len(pal)], width=3)
    im.save(path, optimize=True)

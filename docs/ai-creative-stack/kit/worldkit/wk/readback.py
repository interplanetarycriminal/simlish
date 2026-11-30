"""Read a built GLB back with a parser that shares no code with the writer (kit/charbudget/gltfio), into ENU triangles."""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
for p in ("kit/charbudget", "kit/meshgate"):
    sys.path.insert(0, str(ROOT / p))
import gltfio  # noqa: E402
import meshgate as mg  # noqa: E402


class ReadError(Exception):
    pass


def enu(V):
    """Runtime (X, Y, Z) back to (east, north, up) = (X, -Z, Y)."""
    V = np.asarray(V, float)
    return np.stack([V[..., 0], -V[..., 2], V[..., 1]], -1)


# the same change of basis for matrices, written out instead of derived from the writer's
B = np.array([[1.0, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]])


class Item:
    def __init__(self, name, info, T, M, local_T, prims):
        self.name, self.info, self.T, self.M, self.local_T, self.prims = name, info, T, M, local_T, prims
        self.kind, self.id = info.get("kind"), info.get("id")
        self._comp = None

    @property
    def lo(self):
        return self.T.reshape(-1, 3).min(0)

    @property
    def hi(self):
        return self.T.reshape(-1, 3).max(0)

    def components(self):
        """Closed connected pieces of this item: list of triangle arrays. Open pieces are left out."""
        if self._comp is None:
            self._comp = closed_components(self.T)
        return self._comp


def closed_components(T, tol=1e-6):
    if not len(T):
        return []
    V, F = _weld(T, tol)
    ok = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0])
    F = F[ok]
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    n = len(V)
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    _, lab = connected_components(coo_matrix((np.ones(len(E)), (E[:, 0], E[:, 1])), shape=(n, n)), directed=False)
    out = []
    for c in np.unique(lab[F[:, 0]]):
        f = F[lab[F[:, 0]] == c]
        e = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1)
        _, cnt = np.unique(e, axis=0, return_counts=True)
        if (cnt % 2 == 0).all():
            out.append(V[f])
    return out


def _weld(T, tol):
    P = T.reshape(-1, 3)
    from scipy.spatial import cKDTree
    q = np.round(P / tol).astype(np.int64)
    _, first, inv = np.unique(q, axis=0, return_index=True, return_inverse=True)
    V = P[first]
    inv = inv.ravel()
    # grid rounding can split one point across two bins; join those too
    tree = cKDTree(V)
    pairs = tree.query_pairs(tol, output_type="ndarray")
    if len(pairs):
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        _, lab = connected_components(coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(V), len(V))), directed=False)
        inv = lab[inv]
        keep = np.zeros(lab.max() + 1, int)
        keep[lab[::-1]] = np.arange(len(V))[::-1]
        V = V[keep]
    return V, inv.reshape(-1, 3)


def shell_edges(T, tol=1e-5):
    """Boundary, over-connected and inconsistently wound edges of a welded triangle soup, and its signed volume."""
    V, F = _weld(T, tol)
    F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0])]
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    u, inv, cnt = np.unique(np.sort(E, 1), axis=0, return_inverse=True, return_counts=True)
    sign = np.where(E[:, 0] < E[:, 1], 1, -1)
    bal = np.zeros(len(u), int)
    np.add.at(bal, inv.ravel(), sign)
    W = V[F]
    return {"boundary": int((cnt == 1).sum()), "over_connected": int((cnt > 2).sum()), "inconsistent": int(((bal != 0) & (cnt == 2)).sum()),
            "volume_m3": float((W[:, 0] * np.cross(W[:, 1], W[:, 2])).sum() / 6)}


def load(path):
    try:
        g = gltfio.Gltf.load(path)
        par, items, worlds = g.parents(), [], {}
        for i in g.order():
            n = g.get("nodes")[i]
            if "matrix" in n:
                L = np.array(n["matrix"], float).reshape(4, 4).T
            else:
                x, y, z, w = n.get("rotation", [0, 0, 0, 1])
                R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
                L = np.eye(4)
                L[:3, :3] = R * np.array(n.get("scale", [1, 1, 1]), float)
                L[:3, 3] = n.get("translation", [0, 0, 0])
            M = worlds[par[i]] @ L if i in par else L
            worlds[i] = M
            T, LT, prims = [], [], 0
            if "mesh" in n:
                for p in g.get("meshes")[n["mesh"]]["primitives"]:
                    prims += 1
                    if p.get("mode", 4) != 4:
                        continue
                    V = np.asarray(g.accessor(p["attributes"]["POSITION"]), float)
                    F = np.asarray(g.accessor(p["indices"]), int).reshape(-1, 3) if "indices" in p else np.arange(len(V)).reshape(-1, 3)
                    if len(F) and (F.min() < 0 or F.max() >= len(V)):
                        raise ReadError(f"node {n.get('name')}: an index is out of range")
                    LT.append(enu(V)[F])
                    T.append(enu(V @ M[:3, :3].T + M[:3, 3])[F])
            cat = lambda a: np.concatenate(a) if a else np.zeros((0, 3, 3))
            items.append(Item(n.get("name", f"node {i}"), n.get("extras", {}).get("worldkit", {}), cat(T), B @ M @ np.linalg.inv(B), cat(LT), prims))
    except gltfio.GltfError as e:
        raise ReadError(str(e)) from None
    stats = {"triangles": int(sum(len(i.T) for i in items)), "draw_calls": int(sum(i.prims for i in items)), "materials": len(g.get("materials")), "nodes": len(g.get("nodes")),
             "glb_bytes": Path(path).stat().st_size, "texture_bytes": int(sum(g.get("bufferViews")[im["bufferView"]]["byteLength"] for im in g.get("images") if "bufferView" in im))}
    return items, stats, g


# ----------------------------------------------------------------------------- geometry used by measure and walk

def clip_box(T, lo, hi):
    """Triangles clipped to an axis-aligned box: list of polygons. Touching polygons (zero area) are kept."""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    k = (T.max(1) >= lo).all(1) & (T.min(1) <= hi).all(1)
    out = []
    for tri in T[k]:
        p = tri
        for ax in range(3):
            for s, d in ((1, lo[ax]), (-1, -hi[ax])):
                v = p[:, ax] * s - d
                if (v >= 0).all():
                    continue
                q = []
                for i in range(len(p)):
                    j = (i + 1) % len(p)
                    if v[i] >= 0:
                        q.append(p[i])
                    if (v[i] > 0 and v[j] < 0) or (v[i] < 0 and v[j] > 0):
                        q.append(p[i] + (p[j] - p[i]) * (v[i] / (v[i] - v[j])))
                p = np.array(q)
                if not len(p):
                    break
            if not len(p):
                break
        if len(p):
            out.append(p)
    return out


def free_gaps(intervals, lo, hi):
    """Gaps left in [lo, hi] by covering intervals, as (start, end)."""
    gaps, cur = [], lo
    for a, b in sorted(intervals):
        if a > cur:
            gaps.append((cur, min(a, hi)))
        cur = max(cur, b)
        if cur >= hi:
            break
    if cur < hi:
        gaps.append((cur, hi))
    return [(a, b) for a, b in gaps if b - a > 1e-9]


def heights_at(T, xy, up=True, below=None):
    """Highest up-facing (or lowest down-facing) surface at each point, optionally only surfaces below a height per point."""
    xy = np.atleast_2d(xy)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    T = T[n[:, 2] > 1e-12] if up else T[n[:, 2] < -1e-12]
    out = np.full(len(xy), np.nan)
    if not len(T):
        return out
    a, b, c = T[:, 0], T[:, 1], T[:, 2]
    det = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
    for s in range(0, len(xy), 4000):
        q = xy[s:s + 4000]
        px, py = q[:, 0, None] - a[:, 0], q[:, 1, None] - a[:, 1]
        u = (px * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * py) / det
        v = ((b[:, 0] - a[:, 0]) * py - px * (b[:, 1] - a[:, 1])) / det
        z = a[:, 2] + u * (b[:, 2] - a[:, 2]) + v * (c[:, 2] - a[:, 2])
        hit = (u >= -1e-7) & (v >= -1e-7) & (u + v <= 1 + 1e-7)
        if below is not None:
            hit &= z <= np.asarray(below)[s:s + 4000, None]
        z = np.where(hit, z, -np.inf if up else np.inf)
        z = z.max(1) if up else z.min(1)
        out[s:s + 4000] = np.where(np.isfinite(z), z, np.nan)
    return out


def penetration(A, B, tol=1e-6):
    """Deepest crossing between two triangle sets: (depth, location, crossing pairs). Contacts and grazes do not count.

    Depth of one crossing pair is the smaller of how far each triangle reaches through the other's plane on its short
    side, so a leg resting 0.001 mm into a floor reads as 0.001 mm and not as an intersection."""
    I, J = mg.candidate_pairs(A, B, tol)
    if not len(I):
        return 0.0, None, 0
    best, loc, total = 0.0, None, 0
    for s in range(0, len(I), 200_000):
        a, b = A[I[s:s + 200_000]], B[J[s:s + 200_000]]
        sub, at = mg.classify_general(a, b, tol)
        k = np.nonzero(sub == 2)[0]
        if not len(k):
            continue
        a, b = a[k], b[k]

        def reach(p, q):
            n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-30)
            d = ((p - q[:, :1]) * n[:, None]).sum(2)
            return np.minimum(d.max(1), -d.min(1))
        dep = np.minimum(reach(a, b), reach(b, a))
        total += int((dep > 1e-4).sum())
        j = int(dep.argmax())
        if dep[j] > best:
            best, loc = float(dep[j]), at[k[j]].tolist()
    return best, loc, total


def contained(A, B_components, margin=2e-3):
    """Deepest point of A found inside a closed piece of B, as a distance below its surface. 0 when none is deeper than margin."""
    pts = A[:: max(1, len(A) // 24)].mean(1)
    best = 0.0
    for C in B_components:
        lo, hi = C.reshape(-1, 3).min(0), C.reshape(-1, 3).max(0)
        k = ((pts > lo + margin) & (pts < hi - margin)).all(1)
        if not k.any():
            continue
        q = pts[k]
        q = q[mg.inside_solid(q, C, 1e-9)]
        for p in q:                         # a point resting on the surface is not inside
            c = mg.closest_point_triangle(np.broadcast_to(p, (len(C), 3)), C[:, 0], C[:, 1], C[:, 2])
            best = max(best, float(np.linalg.norm(c - p, axis=1).min()))
    return best if best > margin else 0.0


def min_distance(A, B, limit):
    """Exact smallest distance between two triangle sets, looked for up to limit. Returns (distance or None, point)."""
    I, J = mg.candidate_pairs(A, B, limit)
    if not len(I):
        return None, None
    best, at = np.inf, None
    for s in range(0, len(I), 100_000):
        sub, loc = mg.classify_general(A[I[s:s + 100_000]], B[J[s:s + 100_000]], 1e-7)
        if (sub > 0).any():
            return 0.0, loc[np.nonzero(sub > 0)[0][0]].tolist()
        d, pa, _ = mg.triangle_distance(A[I[s:s + 100_000]], B[J[s:s + 100_000]])
        k = int(d.argmin())
        if d[k] < best:
            best, at = float(d[k]), pa[k].tolist()
    return (best, at) if best <= limit else (None, None)

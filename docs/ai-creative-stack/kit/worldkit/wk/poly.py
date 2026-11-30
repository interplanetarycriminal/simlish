"""Plane geometry: polygons, wall offsets, a line arrangement and ear clipping with holes."""
import numpy as np


def area(p):
    p = np.asarray(p, float)
    x, y = p[:, 0], p[:, 1]
    return float((x * np.roll(y, -1) - np.roll(x, -1) * y).sum() / 2)


def centroid(p):
    p = np.asarray(p, float)
    q = np.roll(p, -1, 0)
    c = p[:, 0] * q[:, 1] - q[:, 0] * p[:, 1]
    a = c.sum() / 2
    return np.array([((p[:, 0] + q[:, 0]) * c).sum(), ((p[:, 1] + q[:, 1]) * c).sum()]) / (6 * a)


def inside(P, poly):
    """Even-odd test, vectorized over points. Points exactly on the border may go either way."""
    P = np.atleast_2d(np.asarray(P, float))
    a = np.asarray(poly, float)
    b = np.roll(a, -1, 0)
    x, y = P[:, 0, None], P[:, 1, None]
    cond = (a[:, 1] > y) != (b[:, 1] > y)
    with np.errstate(divide="ignore", invalid="ignore"):
        xi = a[:, 0] + (y - a[:, 1]) * (b[:, 0] - a[:, 0]) / (b[:, 1] - a[:, 1])
    return (cond & (x < xi)).sum(1) % 2 == 1


def edge_distance(P, poly):
    """Distance from each point to the polygon outline."""
    P = np.atleast_2d(np.asarray(P, float))
    a = np.asarray(poly, float)
    d = np.roll(a, -1, 0) - a
    t = np.clip(((P[:, None] - a) * d).sum(2) / np.maximum((d * d).sum(1), 1e-30), 0, 1)
    return np.linalg.norm(P[:, None] - (a + t[..., None] * d), axis=2).min(1)


def segments_cross(a, b, c, d, eps=1e-9):
    """True when two segments properly cross, or overlap along a line."""
    def o(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    o1, o2, o3, o4 = o(a, b, c), o(a, b, d), o(c, d, a), o(c, d, b)
    if (o1 > eps) != (o2 > eps) and (o3 > eps) != (o4 > eps) and min(abs(o1), abs(o2), abs(o3), abs(o4)) > eps:
        return True
    if max(abs(o1), abs(o2), abs(o3), abs(o4)) <= eps:   # collinear
        k = 0 if abs(b[0] - a[0]) >= abs(b[1] - a[1]) else 1
        lo, hi = max(min(a[k], b[k]), min(c[k], d[k])), min(max(a[k], b[k]), max(c[k], d[k]))
        return hi - lo > eps
    return False


def polygon_problem(p):
    """None for a simple, counter-clockwise polygon, else a sentence."""
    p = np.asarray(p, float)
    n = len(p)
    if n < 3:
        return "fewer than three points"
    if np.linalg.norm(np.roll(p, -1, 0) - p, axis=1).min() < 1e-6:
        return "two neighboring points coincide"
    for i in range(n):
        for j in range(i + 1, n):
            if j == i + 1 or (i == 0 and j == n - 1):
                continue
            if segments_cross(p[i], p[(i + 1) % n], p[j], p[(j + 1) % n]):
                return f"edges {i} and {j} cross"
            if edge_distance(p[j], np.array([p[i], p[(i + 1) % n]]))[0] < 1e-9:
                return f"point {j} lies on edge {i}"
    for i in range(n):
        a, b, c = p[i - 1], p[i], p[(i + 1) % n]
        u, v = (b - a) / np.linalg.norm(b - a), (c - b) / np.linalg.norm(c - b)
        if u @ v < -1 + 1e-9:
            return f"the outline folds back on itself at point {i}"
    if area(p) < 0:
        return "points run clockwise; list them counter-clockwise"
    return None


def offset_out(p, t):
    """Outline moved outward by a thickness per edge, with mitred corners. Counter-clockwise input."""
    p, t = np.asarray(p, float), np.broadcast_to(np.asarray(t, float), (len(p),))
    d = np.roll(p, -1, 0) - p
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    n = np.stack([d[:, 1], -d[:, 0]], 1)           # outward
    out = []
    for i in range(len(p)):
        a, b = i - 1, i
        cross = d[a][0] * d[b][1] - d[a][1] * d[b][0]
        if abs(cross) < 1e-9:
            out.append(p[i] + n[b] * t[b])
        else:
            M = np.array([n[a], n[b]])
            out.append(np.linalg.solve(M, [n[a] @ p[i] + t[a], n[b] @ p[i] + t[b]]))
    return np.array(out)


def convex_clip(poly, n, d):
    """Part of a polygon (k, dim) with n . p >= d. Works for degenerate polygons too."""
    poly = np.asarray(poly, float)
    if len(poly) == 0:
        return poly
    s = poly @ n - d
    out = []
    for i in range(len(poly)):
        j = (i + 1) % len(poly)
        if s[i] >= 0:
            out.append(poly[i])
        if (s[i] > 0 and s[j] < 0) or (s[i] < 0 and s[j] > 0):
            out.append(poly[i] + (poly[j] - poly[i]) * (s[i] / (s[i] - s[j])))
    return np.array(out) if out else np.zeros((0, poly.shape[1]))


# ----------------------------------------------------------------------------- arrangement of infinite lines

class Arrangement:
    """Convex cells of a set of lines inside a box. Neighboring cells always share whole edges."""

    def __init__(self, lines, lo, hi, eps=1e-7):
        self.eps = eps
        self.lines = []
        for n, d in lines:
            n = np.asarray(n, float)
            k = np.linalg.norm(n)
            n, d = n / k, d / k
            if n[0] < -1e-12 or (abs(n[0]) <= 1e-12 and n[1] < 0):
                n, d = -n, -d
            if not any(abs(m[0] * n[1] - m[1] * n[0]) < 1e-9 and abs(e - d) < 1e-6 and m @ n > 0 for m, e in self.lines):
                self.lines.append((n, d))
        self.V = [(lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1])]
        self.cells = [[0, 1, 2, 3]]
        for n, d in self.lines:
            self._split(n, d)
        self.V = np.array(self.V)

    def _split(self, n, d):
        s = np.array(self.V) @ n - d
        s[np.abs(s) < self.eps] = 0.0
        made, out = {}, []
        for cell in self.cells:
            v = s[cell]
            if v.max() <= 0 or v.min() >= 0:
                out.append(cell)
                continue
            pos, neg = [], []
            for a, b in zip(cell, cell[1:] + cell[:1]):
                if s[a] >= 0:
                    pos.append(a)
                if s[a] <= 0:
                    neg.append(a)
                if s[a] * s[b] < 0:
                    k = (min(a, b), max(a, b))
                    if k not in made:
                        t = s[k[0]] / (s[k[0]] - s[k[1]])
                        p, q = np.array(self.V[k[0]]), np.array(self.V[k[1]])
                        made[k] = len(self.V)
                        self.V.append(tuple(p + (q - p) * t))
                    pos.append(made[k])
                    neg.append(made[k])
            out += [pos, neg]
        self.cells = out

    def centers(self):
        return np.array([self.V[c].mean(0) for c in self.cells])

    def neighbors(self):
        """{directed edge: cell}. The neighbor across (a, b) owns (b, a)."""
        e = {}
        for k, c in enumerate(self.cells):
            for a, b in zip(c, c[1:] + c[:1]):
                if (a, b) in e:
                    raise ValueError("the arrangement is not conforming")
                e[(a, b)] = k
        return e

    def line_of(self, a, b):
        for k, (n, d) in enumerate(self.lines):
            if abs(self.V[a] @ n - d) < 5e-7 and abs(self.V[b] @ n - d) < 5e-7:
                return k
        return -1


# ----------------------------------------------------------------------------- triangulation

def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def triangulate(loops):
    """Ear clipping. loops[0] is the outer loop (counter-clockwise), the rest are holes (clockwise); items are (id, x, y).
    Returns id triples. Vertices on straight runs stay in the mesh and never make a zero-area triangle."""
    ring = [(i, (x, y)) for i, x, y in loops[0]]
    holes = [[(i, (x, y)) for i, x, y in h] for h in loops[1:]]
    holes.sort(key=lambda h: -max(p[1][0] for p in h))
    for h in holes:
        ring = _bridge(ring, h, [x for x in holes if x is not h])
    scale = max(max(abs(p[1][0]), abs(p[1][1])) for p in ring) + 1
    tol = 1e-12 * scale * scale
    out, guard = [], 0
    ring = list(ring)
    while len(ring) > 3:
        best = None
        n = len(ring)
        for i in range(n):
            a, b, c = ring[i - 1], ring[i], ring[(i + 1) % n]
            ar = _cross(a[1], b[1], c[1])
            if ar <= tol:
                continue
            if any(_in_ear(p[1], a[1], b[1], c[1], tol) for k, p in enumerate(ring) if k not in ((i - 1) % n, i, (i + 1) % n)):
                continue
            q = ar / max(_d2(a[1], c[1]), _d2(a[1], b[1]), _d2(b[1], c[1]))   # prefer well-shaped ears
            if best is None or q > best[0]:
                best = (q, i)
        if best is None:
            raise ValueError("the polygon does not triangulate (self-touching outline)")
        i = best[1]
        out.append((ring[i - 1][0], ring[i][0], ring[(i + 1) % n][0]))
        del ring[i]
        guard += 1
    if _cross(ring[0][1], ring[1][1], ring[2][1]) > tol:
        out.append(tuple(p[0] for p in ring))
    return out


def _d2(a, b):
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


def _in_ear(p, a, b, c, tol):
    """Inside the ear or on its border, but not at one of its corners (a bridge repeats vertices)."""
    if p == a or p == b or p == c:
        return False
    return _cross(a, b, p) >= -tol and _cross(b, c, p) >= -tol and _cross(c, a, p) >= -tol


def _bridge(ring, hole, others):
    """Join a hole to the ring at a mutually visible pair of vertices."""
    k = max(range(len(hole)), key=lambda i: hole[i][1][0])
    h = hole[k]
    edges = [(ring[i][1], ring[(i + 1) % len(ring)][1]) for i in range(len(ring))]
    for q in [hole] + others:
        edges += [(q[i][1], q[(i + 1) % len(q)][1]) for i in range(len(q))]
    for i in sorted(range(len(ring)), key=lambda i: _d2(ring[i][1], h[1])):
        p = ring[i]
        if any(_blocks(h[1], p[1], a, b) for a, b in edges):
            continue
        a, c = ring[i - 1][1], ring[(i + 1) % len(ring)][1]
        conv = _cross(a, p[1], c) >= 0
        into = (_cross(a, p[1], h[1]) > 0 and _cross(p[1], c, h[1]) > 0) if conv else not (_cross(a, p[1], h[1]) <= 0 and _cross(p[1], c, h[1]) <= 0)
        if not into:
            continue
        return ring[: i + 1] + hole[k:] + hole[: k + 1] + [p] + ring[i + 1:]
    raise ValueError("a hole has no visible bridge")


def _blocks(h, p, a, b):
    if a in (h, p) or b in (h, p):
        # a shared end blocks only when the edge runs back along the bridge
        o = b if a in (h, p) else a
        if o in (h, p):
            return False
        e = h if (a == h or b == h) else p
        f = p if e == h else h
        return abs(_cross(e, f, o)) < 1e-15 and (f[0] - e[0]) * (o[0] - e[0]) + (f[1] - e[1]) * (o[1] - e[1]) > 0 and _d2(e, o) < _d2(e, f)
    o1, o2, o3, o4 = _cross(h, p, a), _cross(h, p, b), _cross(a, b, h), _cross(a, b, p)
    return (o1 > 0) != (o2 > 0) and (o3 > 0) != (o4 > 0) or (o1 == 0 and _on(h, p, a)) or (o2 == 0 and _on(h, p, b))


def _on(a, b, p):
    return min(a[0], b[0]) <= p[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= p[1] <= max(a[1], b[1])


def triangulate_simple(p):
    """Triangles (indices) of one counter-clockwise polygon."""
    return triangulate([[(i, float(x), float(y)) for i, (x, y) in enumerate(p)]])


def classify_loops(loops2d):
    """Group signed loops into [outer, holes...]. loops2d: list of [(id, x, y)]."""
    A = [area([(x, y) for _, x, y in lp]) for lp in loops2d]
    outer = [i for i, a in enumerate(A) if a > 0]
    groups = {i: [loops2d[i]] for i in outer}
    for i, a in enumerate(A):
        if a >= 0:
            continue
        pts = np.array([(x, y) for _, x, y in loops2d[i]])
        best = None
        for o in outer:
            q = np.array([(x, y) for _, x, y in loops2d[o]])
            # vote with slightly inset samples so shared corners do not decide
            c = (pts + np.roll(pts, -1, 0)) / 2
            if inside(c, q).mean() > 0.5 and (best is None or A[o] < A[best]):
                best = o
        if best is None:
            raise ValueError("a hole has no outer loop")
        groups[best].append(loops2d[i])
    return list(groups.values())

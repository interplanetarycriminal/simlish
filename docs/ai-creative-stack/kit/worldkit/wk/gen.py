"""Built-in procedural assets. Every part is a closed solid in the asset frame: x east, y north, z up, meters.

Unless noted, the origin is the center of the base. Wall pieces (picture, shelf_wall) have their back face on y = 0 and
extend toward -y. Stairs and ramps start at the origin and climb toward +y. Same params and seed, same triangles.
"""
import math
import random

import numpy as np

MATERIAL_PARAMS = {"material", "trunk", "leaves", "cloth", "shade", "frame", "canvas", "pot", "glass", "trim", "accent"}


class GenError(Exception):
    pass


class UnknownGenerator(GenError):
    """The name is not one of ours; another runtime may own it."""


# ----------------------------------------------------------------------------- solids

def box(lo, hi):
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    c = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1]], float)
    q = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return lo + c * (hi - lo), np.array([t for a, b, c_, d in q for t in ((a, b, c_), (a, c_, d))])


def cbox(cx, cy, w, d, z0, z1):
    return box((cx - w / 2, cy - d / 2, z0), (cx + w / 2, cy + d / 2, z1))


def lathe(profile, seg=20):
    """Closed solid of revolution. profile: (radius, z) from bottom to top; end radii may be 0 (points) or not (caps)."""
    ang = np.arange(seg) * 2 * math.pi / seg
    V, rings, F = [], [], []
    for r, z in profile:
        if r <= 1e-12:
            rings.append([len(V)] * seg)
            V.append((0.0, 0.0, z))
        else:
            rings.append(list(range(len(V), len(V) + seg)))
            V += [(r * math.cos(a), r * math.sin(a), z) for a in ang]
    for a, b in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            for t in ((a[i], a[j], b[j]), (a[i], b[j], b[i])):
                if len(set(t)) == 3:
                    F.append(t)
    if profile[0][0] > 1e-12:
        F += [(rings[0][0], rings[0][i + 1], rings[0][i]) for i in range(1, seg - 1)]
    if profile[-1][0] > 1e-12:
        F += [(rings[-1][0], rings[-1][i], rings[-1][i + 1]) for i in range(1, seg - 1)]
    return np.array(V), np.array(F)


def prism(poly, z0, z1):
    """Vertical prism over a convex counter-clockwise polygon."""
    p = np.asarray(poly, float)
    n = len(p)
    V = np.concatenate([np.column_stack([p, np.full(n, z0)]), np.column_stack([p, np.full(n, z1)])])
    F = [(0, i + 1, i) for i in range(1, n - 1)] + [(n, n + i, n + i + 1) for i in range(1, n - 1)]
    for i in range(n):
        j = (i + 1) % n
        F += [(i, j, n + j), (i, n + j, n + i)]
    return V, np.array(F)


def extrude_x(poly_yz, x0, x1):
    """Prism along x over a simple polygon in (y, z), counter-clockwise seen from +x."""
    from .poly import triangulate_simple
    p = np.asarray(poly_yz, float)
    n = len(p)
    V = np.concatenate([np.column_stack([np.full(n, x0), p]), np.column_stack([np.full(n, x1), p])])
    T = triangulate_simple(p)
    F = [(a, c, b) for a, b, c in T] + [(n + a, n + b, n + c) for a, b, c in T]
    for i in range(n):
        j = (i + 1) % n
        F += [(i, j, n + j), (i, n + j, n + i)]
    return V, np.array(F)


def icosphere(sub=1):
    t = (1 + math.sqrt(5)) / 2
    V = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    F = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
         (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    V = [tuple(np.array(v) / np.linalg.norm(v)) for v in V]
    for _ in range(sub):
        mid, G = {}, []

        def m(a, b):
            k = (min(a, b), max(a, b))
            if k not in mid:
                p = np.array(V[a]) + np.array(V[b])
                mid[k] = len(V)
                V.append(tuple(p / np.linalg.norm(p)))
            return mid[k]
        for a, b, c in F:
            x, y, z = m(a, b), m(b, c), m(c, a)
            G += [(a, x, z), (b, y, x), (c, z, y), (x, y, z)]
        F = G
    return np.array(V), np.array(F)


def blob(rng, center, radius, squash=(1, 1, 1), rough=0.12, sub=2):
    V, F = icosphere(sub)
    phase = [(rng.uniform(1.5, 3.5), rng.uniform(0, 6.28), rng.randrange(3)) for _ in range(6)]
    k = np.ones(len(V))
    for f, p, ax in phase:
        k += rough / 2 * np.sin(f * V[:, ax] * 2 + p)
    return V * k[:, None] * radius * np.array(squash) + np.array(center), F


# ----------------------------------------------------------------------------- pieces

def _size(p, d):
    s = p.get("size", d)
    if not (isinstance(s, (list, tuple)) and len(s) == len(d) and all(isinstance(v, (int, float)) and v > 0 for v in s)):
        raise GenError(f"size must be {len(d)} positive numbers")
    return [float(v) for v in s]


def _num(p, k, d, lo=1e-6, hi=1e4):
    v = p.get(k, d)
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not lo <= v <= hi:
        raise GenError(f"{k} must be a number from {lo} to {hi}")
    return float(v)


def g_box(p, r):
    w, d, h = _size(p, [1, 1, 1])
    return [(*cbox(0, 0, w, d, 0, h), p.get("material"))]


def g_cylinder(p, r):
    R, h = _num(p, "radius", 0.2), _num(p, "height", 0.5)
    return [(*lathe([(R, 0), (R, h)], int(_num(p, "segments", 24, 3, 128))), p.get("material"))]


def g_sphere(p, r):
    R = _num(p, "radius", 0.3)
    V, F = icosphere(int(_num(p, "subdivide", 2, 0, 4)))
    return [(V * R + [0, 0, R], F, p.get("material"))]


def g_table(p, r):
    w, d, h = _size(p, [1.2, 0.7, 0.74])
    t, leg = _num(p, "top_thickness", 0.035), _num(p, "leg", 0.05)
    m = p.get("material")
    out = [(*cbox(0, 0, w, d, h - t, h), m)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            out.append((*cbox(sx * (w / 2 - leg), sy * (d / 2 - leg), leg, leg, 0, h - t), m))
    return out


def g_chair(p, r):
    w, d, h = _size(p, [0.42, 0.44, 0.86])
    s, t, leg = _num(p, "seat_height", 0.45), 0.03, 0.035
    m = p.get("material")
    out = [(*cbox(0, 0, w, d, s - t, s), m)]
    for sx in (-1, 1):
        out.append((*cbox(sx * (w / 2 - leg / 2), -(d / 2 - leg / 2), leg, leg, 0, s - t), m))
        out.append((*cbox(sx * (w / 2 - leg / 2), d / 2 - leg / 2, leg, leg, 0, s - t), m))
        out.append((*cbox(sx * (w / 2 - leg / 2), d / 2 - leg / 2, leg, leg, s, h), m))
    for z in (h - 0.14, h - 0.28):
        out.append((*cbox(0, d / 2 - leg / 2, w - 2 * leg, leg * 0.6, z, z + 0.08), m))
    return out


def g_bench(p, r):
    w, d, h = _size(p, [1.2, 0.36, 0.45])
    m = p.get("material")
    out = []
    for k in range(3):
        sd = (d - 0.04) / 3
        out.append((*cbox(0, -d / 2 + sd / 2 + k * (sd + 0.02), w, sd, h - 0.04, h), m))
    for sx in (-1, 1):
        out.append((*cbox(sx * (w / 2 - 0.12), 0, 0.06, d * 0.9, 0, h - 0.04), m))
    return out


def g_shelf(p, r):
    w, d, h = _size(p, [1.0, 0.28, 1.6])
    n, t = int(_num(p, "shelves", 4, 1, 20)), 0.025
    m = p.get("material")
    out = [(*cbox(sx * (w - t) / 2, 0, t, d, 0, h), m) for sx in (-1, 1)]
    out.append((*cbox(0, d / 2 - t / 4, w - 2 * t, t / 2, 0.06, h), m))
    zs = [0.06 + k * (h - t - 0.06) / max(n - 1, 1) for k in range(n)]
    out += [(*cbox(0, -t / 4, w - 2 * t, d - t / 2, z, z + t), m) for z in zs]
    if p.get("accent"):
        for z, z2 in zip(zs, zs[1:]):
            x = -w / 2 + t + 0.02
            while x < w / 2 - t - 0.09:
                bw, bh = r.uniform(0.02, 0.05), (z2 - z - t) * r.uniform(0.55, 0.9)
                if r.random() < 0.7:
                    out.append((*cbox(x + bw / 2, 0.0, bw, d * 0.6, z + t, z + t + bh), p["accent"] if r.random() < 0.6 else p.get("cloth", p["accent"])))
                x += bw + 0.004
    return out


def g_bed(p, r):
    w, d, h = _size(p, [1.0, 2.0, 0.5])
    m, c = p.get("material"), p.get("cloth", p.get("material"))
    return [(*cbox(0, 0, w, d, 0.0, h * 0.5), m), (*cbox(0, -0.01, w - 0.06, d - 0.1, h * 0.5, h), c),
            (*cbox(0, d / 2 - 0.02, w, 0.04, h * 0.5, h + 0.4), m), (*cbox(0, d / 2 - 0.28, w * 0.7, 0.34, h, h + 0.1), p.get("accent", c))]


def g_sofa(p, r):
    w, d, h = _size(p, [1.6, 0.8, 0.75])
    c = p.get("cloth", p.get("material"))
    s = h * 0.55
    return [(*cbox(0, 0, w, d, 0.06, s * 0.7), c), (*cbox(0, d / 2 - 0.1, w, 0.2, s * 0.7, h), c), (*cbox(-w / 2 + 0.08, -0.1, 0.16, d - 0.2, s * 0.7, s * 1.25), c),
            (*cbox(w / 2 - 0.08, -0.1, 0.16, d - 0.2, s * 0.7, s * 1.25), c), (*cbox(0, -0.1, w - 0.32, d - 0.2, s * 0.7, s), p.get("accent", c)), (*cbox(0, 0, w * 0.9, d * 0.8, 0, 0.06), p.get("trim", c))]


def g_lamp(p, r):
    h, R = _num(p, "height", 1.5), _num(p, "radius", 0.18)
    m = p.get("material")
    return [(*lathe([(R * 0.75, 0), (R * 0.75, 0.02), (0.015, 0.03), (0.015, h - 2 * R + 0.001)], 24), m), (*lathe([(R, h - 2 * R), (R * 0.6, h)], 24), p.get("shade", m))]


def g_rug(p, r):
    w, d = _size({"size": p.get("size", [1.6, 1.1])}, [1.6, 1.1])
    t = _num(p, "thickness", 0.008)
    return [(*cbox(0, 0, w, d, 0, t), p.get("cloth", p.get("material")))]


def g_picture(p, r):
    w, h = _size({"size": p.get("size", [0.6, 0.45])}, [0.6, 0.45])
    t, f = 0.03, 0.035
    fm = p.get("frame", p.get("material"))
    return [(*box((-w / 2 + f, -t * 0.6, -h / 2 + f), (w / 2 - f, 0, h / 2 - f)), p.get("canvas", fm)), (*box((-w / 2, -t, -h / 2), (-w / 2 + f, 0, h / 2)), fm), (*box((w / 2 - f, -t, -h / 2), (w / 2, 0, h / 2)), fm),
            (*box((-w / 2 + f, -t, -h / 2), (w / 2 - f, 0, -h / 2 + f)), fm), (*box((-w / 2 + f, -t, h / 2 - f), (w / 2 - f, 0, h / 2)), fm)]


def g_tree(p, r):
    h, R = _num(p, "height", 3.4), _num(p, "crown_radius", 1.1)
    tr = _num(p, "trunk_radius", 0.11)
    th = h - 1.35 * R
    if th < 0.2:
        raise GenError("crown_radius is too large for the height")
    out = [(*lathe([(tr * 1.35, 0), (tr, 0.25 * th), (tr * 0.75, th + 0.3 * R)], 10), p.get("trunk"))]
    n = int(_num(p, "blobs", 4, 1, 12))
    out.append((*blob(r, (0, 0, th + 0.62 * R), 0.78 * R, (1, 1, 0.88)), p.get("leaves")))
    for k in range(n - 1):
        a = 2 * math.pi * (k + r.uniform(-0.2, 0.2)) / max(n - 1, 1)
        out.append((*blob(r, (math.cos(a) * 0.5 * R, math.sin(a) * 0.5 * R, th + r.uniform(0.42, 0.72) * R), r.uniform(0.45, 0.55) * R, (1, 1, 0.9)), p.get("leaves")))
    return out


def g_conifer(p, r):
    h, R = _num(p, "height", 4.0), _num(p, "radius", 0.9)
    n = int(_num(p, "tiers", 4, 1, 8))
    out = [(*lathe([(0.09, 0), (0.07, h * 0.3)], 8), p.get("trunk"))]
    z0 = h * 0.16
    for k in range(n):
        a, b = z0 + (h - z0) * k / n * 0.92, z0 + (h - z0) * ((k + 1) / n * 0.92 + 0.08 + 0.1 * (k < n - 1))
        rk = R * (1 - 0.78 * k / n) * r.uniform(0.94, 1.06)
        out.append((*lathe([(rk * 0.35, a + 0.05), (rk, a), (0, b)], 11), p.get("leaves")))
    return out


def g_bush(p, r):
    R = _num(p, "radius", 0.4)
    out = []
    for k in range(3):
        a = 2.1 * k + r.uniform(0, 1)
        s = r.uniform(0.6, 0.75) * R
        out.append((*blob(r, (math.cos(a) * 0.4 * R, math.sin(a) * 0.4 * R, s * 0.72), s, (1, 1, 0.8), 0.15), p.get("leaves")))
    return out


def g_rock(p, r):
    """A sphere cut flat by random planes: always convex, never a horn."""
    w, d, h = _size(p, [0.6, 0.5, 0.35])
    V, F = icosphere(int(_num(p, "subdivide", 2, 0, 3)))
    for _ in range(int(_num(p, "cuts", 9, 0, 40))):
        a, z = r.uniform(0, 2 * math.pi), r.uniform(-0.6, 0.95)
        n = np.array([math.cos(a) * math.sqrt(1 - z * z), math.sin(a) * math.sqrt(1 - z * z), z])
        over = np.maximum(V @ n - r.uniform(0.68, 0.88), 0)
        V = V - over[:, None] * n
    V = V * np.array([w, d, h]) / np.ptp(V, axis=0)
    V[:, 2] = np.maximum(V[:, 2], V[:, 2].min() + 0.12 * h)
    V[:, 2] -= V[:, 2].min()
    return [(V, F, p.get("material"))]


def g_fence(p, r):
    L, h = _num(p, "length", 2.0), _num(p, "height", 0.8)
    m = p.get("material")
    n = max(2, int(round(L / _num(p, "spacing", 0.9))) + 1)
    out = [(*cbox(-L / 2 + 0.04 + (L - 0.08) * k / (n - 1), 0, 0.08, 0.08, 0, h), m) for k in range(n)]
    for z in (h * 0.4, h * 0.78):
        for k in range(n - 1):
            a, b = -L / 2 + 0.08 + (L - 0.08) * k / (n - 1), -L / 2 + (L - 0.08) * (k + 1) / (n - 1)
            out.append((*box((a, -0.015, z), (b, 0.015, z + 0.08)), m))
    return out


def g_stairs(p, r):
    w, rise, run = _num(p, "width", 0.9), _num(p, "rise", 1.0), _num(p, "run", 1.5)
    n = int(_num(p, "steps", 6, 1, 200))
    pts = [(0.0, 0.0)]
    pts = [(0, 0), (run, 0), (run, rise)]
    for k in range(n - 1, 0, -1):
        pts += [(run * k / n, rise * (k + 1) / n), (run * k / n, rise * k / n)]
    pts += [(0, rise / n)]
    return [(*extrude_x(pts, -w / 2, w / 2), p.get("material"))]


def g_ramp(p, r):
    w, rise, run = _num(p, "width", 0.9), _num(p, "rise", 0.3), _num(p, "run", 1.5)
    return [(*extrude_x([(0, 0), (run, 0), (run, rise)], -w / 2, w / 2), p.get("material"))]


def g_gable_roof(p, r):
    w, d = _size({"size": p.get("size", [4, 3])}, [4, 3])
    h, t, ov = _num(p, "ridge", 1.2), _num(p, "thickness", 0.1), _num(p, "overhang", 0.25, 0, 5)
    hy = d / 2
    k = h / hy
    out_y, drop = hy + ov, k * ov
    up = t * math.sqrt(1 + k * k)
    sec = [(-out_y, -drop), (0, h), (out_y, -drop), (out_y, -drop + up), (0, h + up), (-out_y, -drop + up)]
    out = [(*extrude_x(sec, -w / 2 - ov, w / 2 + ov), p.get("material"))]
    if p.get("trim"):
        g = _num(p, "gable_thickness", 0.12)
        e = 1e-4
        for sx in (-1, 1):
            x0, x1 = sorted((sx * w / 2, sx * (w / 2 - g)))
            out.append((*extrude_x([(-hy + e, 0), (hy - e, 0), (0, h - k * e)], x0, x1), p["trim"]))
    return out


def g_plant(p, r):
    h, R = _num(p, "height", 0.7), _num(p, "radius", 0.16)
    out = [(*lathe([(R * 0.75, 0), (R, h * 0.35), (R * 0.86, h * 0.35), (R * 0.84, h * 0.31)], 18), p.get("pot"))]
    for k in range(3):
        a = 2.1 * k + r.uniform(0, 1)
        out.append((*blob(r, (math.cos(a) * R * 0.5, math.sin(a) * R * 0.5, h * r.uniform(0.62, 0.76)), h * 0.23, (1, 1, 1.1), 0.2, 1), p.get("leaves")))
    out.append((*lathe([(0.02, h * 0.31), (0.015, h * 0.7)], 6), p.get("trunk", p.get("leaves"))))
    return out


def g_crate(p, r):
    w, d, h = _size(p, [0.5, 0.5, 0.45])
    b = min(w, d, h) * 0.1
    m, t = p.get("material"), p.get("trim", p.get("material"))
    out = [(*cbox(0, 0, w - 0.4 * b, d - 0.4 * b, 0.2 * b, h - 0.2 * b), m)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            out.append((*cbox(sx * (w - b) / 2, sy * (d - b) / 2, b, b, 0, h), t))
    return out


def g_lantern(p, r):
    h = _num(p, "height", 1.1)
    m = p.get("material")
    return [(*cbox(0, 0, 0.08, 0.08, 0, h - 0.24), m), (*cbox(0, 0, 0.13, 0.13, h - 0.24, h - 0.08), p.get("glass", m)), (*lathe([(0.12, h - 0.08), (0, h)], 4), m)]


def g_books(p, r):
    L = _num(p, "length", 0.4)
    out, x = [], -L / 2
    k = 0
    cols = [c for c in (p.get("material"), p.get("accent"), p.get("cloth")) if c]
    while x < L / 2 - 0.02:
        w = min(r.uniform(0.018, 0.04), L / 2 - x)
        out.append((*cbox(x + w / 2, 0, w - 0.002, 0.15, 0, r.uniform(0.17, 0.25)), cols[k % len(cols)] if cols else None))
        x += w
        k += 1
    return out


GENERATORS = {k[2:]: v for k, v in list(globals().items()) if k.startswith("g_")}


def make(name, params, seed, check_only=False):
    """List of (V, F, material name). Raises GenError on an unknown generator or a bad parameter."""
    if name not in GENERATORS:
        raise UnknownGenerator(f"no built-in generator {name!r} (there are {', '.join(sorted(GENERATORS))})")
    if not isinstance(params, dict):
        raise GenError("params must be an object")
    out = GENERATORS[name](params, random.Random(f"{name}:{int(seed)}"))
    return [(np.asarray(V, float), np.asarray(F, int), m) for V, F, m in out]


# ----------------------------------------------------------------------------- voxels

def voxel_mesh(cells, spacing, palette):
    """Outer faces of filled cells, one closed-surface part per palette color. Origin at the cell (0, 0, 0) corner."""
    filled = {tuple(c[:3]): c[3] for c in cells}
    D = [((1, 0, 0), [(1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)]), ((-1, 0, 0), [(0, 1, 0), (0, 0, 0), (0, 0, 1), (0, 1, 1)]),
         ((0, 1, 0), [(1, 1, 0), (0, 1, 0), (0, 1, 1), (1, 1, 1)]), ((0, -1, 0), [(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)]),
         ((0, 0, 1), [(0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]), ((0, 0, -1), [(0, 1, 0), (1, 1, 0), (1, 0, 0), (0, 0, 0)])]
    parts = {}
    for (x, y, z), c in sorted(filled.items()):
        for (dx, dy, dz), quad in D:
            if (x + dx, y + dy, z + dz) in filled:
                continue
            ids, V, F = parts.setdefault(c, ({}, [], []))
            q = []
            for a, b, e in quad:
                k = (x + a, y + b, z + e)
                if k not in ids:
                    ids[k] = len(V)
                    V.append(k)
                q.append(ids[k])
            F += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]
    return [(np.array(V, float) * spacing, np.array(F), c) for c, (_, V, F) in sorted(parts.items())]

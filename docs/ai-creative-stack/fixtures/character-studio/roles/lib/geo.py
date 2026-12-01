"""Small mesh kit for hard-surface parts. Pure math in, Blender mesh out through the data API (no bpy.ops).

Every generator returns a Geo: vertices, faces, a material name and UVs per face corner. UVs are meters of surface
times TILES_PER_M, so one tiling detail texture has the same density on every part.
Conventions: meters, Z up, character faces -Y, character left is +X.
"""
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.geometry import tessellate_polygon

TILES_PER_M = 3.0
TAU = math.tau
QUALITY = 0.64       # scales segment counts of medium and small revolved parts
QUALITY_LARGE = 0.76  # parts drawn with 40 or more segments (head, chest) keep a rounder outline


def q(seg):
    """Segment count after the quality scale, kept even and at least 6."""
    return max(6, 2 * round(seg * (QUALITY_LARGE if seg >= 40 else QUALITY) / 2))


class Geo:
    def __init__(self):
        self.v, self.f, self.m, self.uv = [], [], [], []

    def add(self, verts, faces, mats, uvs):
        o = len(self.v)
        self.v += [tuple(map(float, p)) for p in verts]
        self.f += [tuple(i + o for i in f) for f in faces]
        self.m += [mats] * len(faces) if isinstance(mats, str) else list(mats)
        self.uv += uvs
        return self

    def merge(self, *others):
        for g in others:
            o = len(self.v)
            self.v += g.v
            self.f += [tuple(i + o for i in f) for f in g.f]
            self.m += g.m
            self.uv += g.uv
        return self

    def apply(self, fn):
        self.v = [tuple(fn(Vector(p))) for p in self.v]
        return self

    def xform(self, M):
        flip = M.to_3x3().determinant() < 0
        self.v = [tuple(M @ Vector(p)) for p in self.v]
        if flip:
            self.f = [tuple(reversed(f)) for f in self.f]
            self.uv = [list(reversed(u)) for u in self.uv]
        return self

    def move(self, x=0, y=0, z=0):
        return self.xform(Matrix.Translation((x, y, z)))

    def copy(self):
        g = Geo()
        g.v, g.f, g.m, g.uv = list(self.v), list(self.f), list(self.m), [list(u) for u in self.uv]
        return g


def fillet(points, radii, segs=2):
    """Round the corners of an open polyline. radii: one number or one per point."""
    segs = min(segs, 2)
    pts = [np.array(p, float) for p in points]
    n = len(pts)
    rs = [radii] * n if np.isscalar(radii) else list(radii)
    out = [tuple(pts[0])]
    for i in range(1, n - 1):
        a, b, c = pts[i - 1], pts[i], pts[i + 1]
        u, w = a - b, c - b
        lu, lw = np.linalg.norm(u), np.linalg.norm(w)
        u, w = u / lu, w / lw
        ang = math.acos(max(-1, min(1, float(u @ w))))
        if rs[i] <= 0 or ang > math.pi - 0.05:
            out.append(tuple(b))
            continue
        d = min(rs[i] / math.tan(ang / 2), lu * 0.48, lw * 0.48)
        r = d * math.tan(ang / 2)
        bis = (u + w) / np.linalg.norm(u + w)
        center = b + bis * (r / math.sin(ang / 2))
        p0, p1 = b + u * d, b + w * d
        a0 = math.atan2(p0[1] - center[1], p0[0] - center[0])
        a1 = math.atan2(p1[1] - center[1], p1[0] - center[0])
        da = (a1 - a0 + math.pi) % TAU - math.pi
        for k in range(segs + 1):
            t = a0 + da * k / segs
            out.append((center[0] + r * math.cos(t), center[1] + r * math.sin(t)))
    out.append(tuple(pts[-1]))
    return out


def _arclen(prof):
    s = [0.0]
    for a, b in zip(prof, prof[1:]):
        s.append(s[-1] + math.dist(a, b))
    return s


def lathe(prof, seg=32, mat="ivory", sx=1.0, sy=1.0, n=2.0, mats=None, shear=0.0, phase=0.0, exact=False):
    """Revolve (r, z) points about Z. Poles (r == 0) become a fan. mats(i, j, frac_theta, zmid) may pick a material.

    shear twists the rows (radians per meter of z), so painted spiral bands follow mesh edges exactly.
    """
    g = Geo()
    seg = seg if exact else q(seg)
    s = _arclen(prof)
    rref = max(r for r, _ in prof)
    tiles_u = max(1, round(TAU * rref * TILES_PER_M))
    rows, verts = [], []
    for r, z in prof:
        if r < 1e-9:
            rows.append([len(verts)])
            verts.append((0, 0, z))
            continue
        row = []
        for j in range(seg):
            th = TAU * j / seg + shear * z + phase
            c, si = math.cos(th), math.sin(th)
            if n != 2.0:
                k = (abs(c) ** n + abs(si) ** n) ** (-1.0 / n)
                c, si = c * k, si * k
            row.append(len(verts))
            verts.append((r * sx * c, r * sy * si, z))
        rows.append(row)
    faces, fm, uvs = [], [], []
    for i in range(len(prof) - 1):
        A, B = rows[i], rows[i + 1]
        v0, v1 = s[i] * TILES_PER_M, s[i + 1] * TILES_PER_M
        zm = (prof[i][1] + prof[i + 1][1]) / 2
        for j in range(seg):
            j1 = (j + 1) % seg
            u0, u1 = j / seg * tiles_u, (j + 1) / seg * tiles_u
            if len(A) == 1 and len(B) == 1:
                continue
            if len(A) == 1:
                faces.append((A[0], B[j1], B[j])); uvs.append([((u0 + u1) / 2, v0), (u1, v1), (u0, v1)])
            elif len(B) == 1:
                faces.append((A[j], A[j1], B[0])); uvs.append([(u0, v0), (u1, v0), ((u0 + u1) / 2, v1)])
            else:
                faces.append((A[j], A[j1], B[j1], B[j])); uvs.append([(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
            fm.append(mats(i, j, (j + 0.5) / seg, zm) if mats else mat)
    return _outward(g.add(verts, faces, fm, uvs))


def thick_profile(line, t, cap=3):
    """Closed (r, z) loop around an open center line with thickness t and round ends."""
    pts = [np.array(p, float) for p in line]
    nrm = []
    for i in range(len(pts)):
        d = np.zeros(2)
        if i > 0:
            e = pts[i] - pts[i - 1]
            d += e / np.linalg.norm(e)
        if i < len(pts) - 1:
            e = pts[i + 1] - pts[i]
            d += e / np.linalg.norm(e)
        d /= np.linalg.norm(d)
        nrm.append(np.array([d[1], -d[0]]))  # right side: outward for a line running up
    h = t / 2
    out = [pts[i] + nrm[i] * h for i in range(len(pts))]
    inn = [pts[i] - nrm[i] * h for i in range(len(pts))]

    def arc(center, start):
        a0 = math.atan2(start[1] - center[1], start[0] - center[0])
        return [center + h * np.array([math.cos(a0 + math.pi * k / (cap + 1)), math.sin(a0 + math.pi * k / (cap + 1))])
                for k in range(1, cap + 1)]

    loop = out + arc(pts[-1], out[-1]) + inn[::-1] + arc(pts[0], inn[0])
    return [tuple(p) for p in loop]


def ring(line, t, seg=32, mat="ivory", sx=1.0, sy=1.0, cap=1, mats=None):
    """A full revolved shell of thickness t along an open (r, z) center line."""
    seg = q(seg)
    return _sweep_loop(thick_profile(line, t, cap), [TAU * j / seg for j in range(seg)], True, mat, sx, sy, mats)


def shell(line, t, th0, th1, seg=16, mat="ivory", sx=1.0, sy=1.0, cap=1, mats=None, round_ends=True):
    """A partial revolved plate from angle th0 to th1 (radians, 0 = +X, pi/2 = +Y) with rounded rims and ends."""
    loop = thick_profile(line, t, cap)
    thetas = [th0 + (th1 - th0) * j / seg for j in range(seg + 1)]
    if not round_ends:
        return _sweep_loop(loop, thetas, False, mat, sx, sy, mats)
    centers = _centers(line, loop)
    rmean = max(0.02, float(np.mean([p[0] for p in line])))
    da = min((t / 2) / rmean, (th1 - th0) * 0.2)
    secs, angs = [], []
    for frac, sc in ((0.0, 0.12), (0.18, 0.62), (0.55, 0.9)):
        angs.append(th0 + da * frac)
        secs.append(sc)
    for j in range(seg + 1):
        angs.append(th0 + da + (th1 - th0 - 2 * da) * j / seg)
        secs.append(1.0)
    for frac, sc in ((0.55, 0.9), (0.18, 0.62), (0.0, 0.12)):
        angs.append(th1 - da * frac)
        secs.append(sc)
    loops = [[(c[0] + (p[0] - c[0]) * sc, c[1] + (p[1] - c[1]) * sc) for p, c in zip(loop, centers)] for sc in secs]
    return _sweep_loop(loops, angs, False, mat, sx, sy, mats, varying=True)


def _centers(line, loop):
    """For every loop point, the nearest point on the center polyline (used to shrink thickness only)."""
    pts = np.array(line, float)
    res = []
    for p in loop:
        p = np.array(p)
        best, bd = None, 1e9
        for a, b in zip(pts, pts[1:]):
            ab = b - a
            t = max(0, min(1, float((p - a) @ ab / (ab @ ab))))
            q = a + ab * t
            d = np.linalg.norm(p - q)
            if d < bd:
                best, bd = q, d
        res.append(best)
    return res


def _sweep_loop(loop, thetas, closed, mat, sx, sy, mats, varying=False):
    g = Geo()
    L = len(loop[0]) if varying else len(loop)
    base = loop[len(loop) // 2] if varying else loop
    s = _arclen(list(base) + [base[0]])
    rref = max(p[0] for p in base)
    span = TAU if closed else (thetas[-1] - thetas[0])
    tiles = max(1, round(span * rref * TILES_PER_M)) if closed else span * rref * TILES_PER_M
    verts, faces, fm, uvs = [], [], [], []
    for k, th in enumerate(thetas):
        lp = loop[k] if varying else loop
        c, si = math.cos(th), math.sin(th)
        verts += [(p[0] * sx * c, p[0] * sy * si, p[1]) for p in lp]
    K = len(thetas)
    den = K if closed else K - 1
    for k in range(den):
        k1 = (k + 1) % K
        u0, u1 = k / den * tiles, (k + 1) / den * tiles
        for i in range(L):
            i1 = (i + 1) % L
            faces.append((k * L + i, k1 * L + i, k1 * L + i1, k * L + i1))
            v0, v1 = s[i] * TILES_PER_M, s[i + 1] * TILES_PER_M
            uvs.append([(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
            zm = (base[i][1] + base[i1][1]) / 2
            fm.append(mats(i, k, (k + 0.5) / den, zm) if mats else mat)
    if not closed:
        for k in (0, K - 1):  # end caps; to_mesh recalculates their winding
            lp = loop[k] if varying else loop
            tris = tessellate_polygon([[Vector((p[0], p[1], 0)) for p in lp]])
            for t in tris:
                faces.append(tuple(k * L + i for i in t))
                uvs.append([(lp[i][0] * TILES_PER_M, lp[i][1] * TILES_PER_M) for i in t])
                fm.append(mats(0, 0, 0.0, lp[t[0]][1]) if mats else mat)
    return _outward(g.add(verts, faces, fm, uvs))


def _outward(g):
    """Flip the whole part if its signed volume is negative."""
    vol = 0.0
    for f in g.f:
        p0 = Vector(g.v[f[0]])
        for a, b in zip(f[1:], f[2:]):
            vol += p0.dot(Vector(g.v[a]).cross(Vector(g.v[b])))
    if vol < 0:
        g.f = [tuple(reversed(f)) for f in g.f]
        g.uv = [list(reversed(u)) for u in g.uv]
    return g


def torus(R, r, seg=32, rs=8, mat="brass", sx=1.0, sy=1.0, z=0.0):
    seg, rs = q(seg), max(5, rs - 1)
    prof = [(R + r * math.cos(TAU * k / rs), z + r * math.sin(TAU * k / rs)) for k in range(rs)]
    return _sweep_loop(prof, [TAU * j / seg for j in range(seg)], True, mat, sx, sy, None)


def tube(path, radius, seg=8, mat="brass", closed_caps=True, radii=None):
    """Round tube along 3D points with rotation-minimizing frames and domed ends."""
    seg = max(5, round(seg * 0.8))
    P = [Vector(p) for p in path]
    T = []
    for i in range(len(P)):
        d = Vector((0, 0, 0))
        if i > 0:
            d += (P[i] - P[i - 1]).normalized()
        if i < len(P) - 1:
            d += (P[i + 1] - P[i]).normalized()
        T.append(d.normalized())
    ref = Vector((0, 0, 1)) if abs(T[0].z) < 0.9 else Vector((1, 0, 0))
    N = [(ref - T[0] * ref.dot(T[0])).normalized()]
    for i in range(1, len(P)):
        n = T[i - 1].rotation_difference(T[i]) @ N[-1]
        N.append((n - T[i] * n.dot(T[i])).normalized())
    R = radii or [radius] * len(P)
    caps = [(0.8, 0.6), (0.35, 0.93)] if closed_caps else []
    rings = [(P[0] - T[0] * (R[0] * o), N[0], T[0], R[0] * sc) for o, sc in caps]
    rings += [(P[i], N[i], T[i], R[i]) for i in range(len(P))]
    rings += [(P[-1] + T[-1] * (R[-1] * o), N[-1], T[-1], R[-1] * sc) for o, sc in reversed(caps)]
    verts, faces, uvs = [], [], []
    for c, n, t, r in rings:
        b = t.cross(n)
        for j in range(seg):
            a = TAU * j / seg
            verts.append(c + n * (r * math.cos(a)) + b * (r * math.sin(a)))
    s = [0.0]
    for a, b in zip(rings, rings[1:]):
        s.append(s[-1] + (a[0] - b[0]).length)
    tiles = max(1, round(TAU * radius * TILES_PER_M))
    for i in range(len(rings) - 1):
        for j in range(seg):
            j1 = (j + 1) % seg
            faces.append((i * seg + j, i * seg + j1, (i + 1) * seg + j1, (i + 1) * seg + j))
            u0, u1 = j / seg * tiles, (j + 1) / seg * tiles
            v0, v1 = s[i] * TILES_PER_M, s[i + 1] * TILES_PER_M
            uvs.append([(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
    faces.append(tuple(reversed(range(seg))))
    uvs.append([(0.0, 0.0)] * seg)
    o = (len(rings) - 1) * seg
    faces.append(tuple(o + j for j in range(seg)))
    uvs.append([(0.0, 0.0)] * seg)
    return _outward(Geo().add(verts, faces, mat, uvs))


def ball(r, mat="rubber", seg=16, rows=8, sx=1.0, sy=1.0, sz=1.0):
    prof = [(r * math.sin(math.pi * k / rows) if 0 < k < rows else 0.0, -r * math.cos(math.pi * k / rows) * sz)
            for k in range(rows + 1)]
    return lathe(prof, seg, mat, sx, sy)


def rounded_box(x, y, z, r, mat="ivory", segs=1):
    """Box with rounded edges and corners."""
    r = min(r, x / 2 - 1e-4, y / 2 - 1e-4, z / 2 - 1e-4)
    n = segs + 1
    ringpts = []
    for qi, (cx, cy) in enumerate(((x / 2 - r, y / 2 - r), (-x / 2 + r, y / 2 - r), (-x / 2 + r, -y / 2 + r), (x / 2 - r, -y / 2 + r))):
        for k in range(n + 1):
            a = math.pi / 2 * (qi + k / n)
            ringpts.append((cx, cy, math.cos(a), math.sin(a)))
    levels = [(-z / 2 + r - r * math.cos(math.pi / 2 * k / n), r * math.sin(math.pi / 2 * k / n)) for k in range(n + 1)]
    levels += [(-zz, rr) for zz, rr in reversed(levels)]
    L = len(ringpts)
    verts, faces, uvs = [], [], []
    for zz, rr in levels:
        verts += [(cx + rr * c, cy + rr * s, zz) for cx, cy, c, s in ringpts]
    per, mid = [0.0], L * (len(levels) // 2)
    for a in range(L):
        per.append(per[-1] + math.dist(verts[mid + a], verts[mid + (a + 1) % L]))
    for i in range(len(levels) - 1):
        for j in range(L):
            j1 = (j + 1) % L
            faces.append((i * L + j, i * L + j1, (i + 1) * L + j1, (i + 1) * L + j))
            v0, v1 = levels[i][0] * TILES_PER_M, levels[i + 1][0] * TILES_PER_M
            uvs.append([(per[j] * TILES_PER_M, v0), (per[j + 1] * TILES_PER_M, v0),
                        (per[j + 1] * TILES_PER_M, v1), (per[j] * TILES_PER_M, v1)])
    for base, rev in ((0, True), ((len(levels) - 1) * L, False)):
        idx = [base + j for j in range(L)]
        idx = idx[::-1] if rev else idx
        faces.append(tuple(idx))
        uvs.append([(verts[i][0] * TILES_PER_M, verts[i][1] * TILES_PER_M) for i in idx])
    return _outward(Geo().add(verts, faces, mat, uvs))


def align(axis):
    """3x3 rotation that sends +Z to axis."""
    return Vector((0, 0, 1)).rotation_difference(Vector(axis).normalized()).to_matrix()


def place(g, axis=(0, 0, 1), at=(0, 0, 0)):
    return g.xform(Matrix.Translation(at) @ align(axis).to_4x4())


def to_mesh(g, name, materials, sharp_deg=75.0, weld=1e-6):
    """Build a Blender mesh. Coincident vertices are welded; normals are smooth with sharp edges by angle."""
    import bmesh
    present = set(g.m)
    used = [m for m in materials if m in present]
    idx = {m: i for i, m in enumerate(used)}
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    bv = [bm.verts.new(p) for p in g.v]
    for f, m, uv in zip(g.f, g.m, g.uv):
        if len(set(f)) < 3:
            continue
        try:
            bf = bm.faces.new([bv[i] for i in f])
        except ValueError:
            continue
        bf.material_index = idx[m]
        bf.smooth = True
        for lp, t in zip(bf.loops, uv):
            lp[uvl].uv = t
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=weld)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-7, edges=bm.edges)
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    for m in used:
        me.materials.append(bpy.data.materials[m])
    me.set_sharp_from_angle(angle=math.radians(sharp_deg))
    me.update()
    return me

"""The test character: an original hooded lamplighter, built from lofts, with procedural textures, a rig and clips.

Everything is derived from the numbers in this file, so a test can compute the expected census by hand:
a loft with r rings and s segments has r * (s + 1) vertices and 2 * s * (r - 1) triangles.

  python lamplighter.py out.glb [--detail 1] [--tex 1]

Metres, +Y up, facing +Z. Returns the document and a dictionary of expected counts.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

import gltfio as gl

CLOAK_COLS, CLOAK_BONES = 7, 5      # 7 chains of 5 bones
PLUME_BONES = 3


# ---------------------------------------------------------------------------- skeleton
JOINTS = [  # name, parent, head position, deforming
    ("root", None, (0, 0, 0), False), ("hips", "root", (0, 0.92, 0), True), ("spine", "hips", (0, 1.08, 0), True),
    ("chest", "spine", (0, 1.24, 0), True), ("neck", "chest", (0, 1.42, 0.0), True), ("head", "neck", (0, 1.50, 0.015), True),
]
for _s, _x in (("L", 1), ("R", -1)):
    JOINTS += [(f"upperarm_{_s}", "chest", (_x * 0.165, 1.385, -0.005), True), (f"forearm_{_s}", f"upperarm_{_s}", (_x * 0.335, 1.185, -0.005), True),
               (f"hand_{_s}", f"forearm_{_s}", (_x * 0.470, 1.005, 0.03), True), (f"thigh_{_s}", "hips", (_x * 0.088, 0.88, 0), True),
               (f"shin_{_s}", f"thigh_{_s}", (_x * 0.096, 0.49, 0.015), True), (f"foot_{_s}", f"shin_{_s}", (_x * 0.10, 0.095, -0.01), True),
               (f"ik_hand_{_s}", "root", (_x * 0.470, 1.005, 0.03), False), (f"pole_elbow_{_s}", "root", (_x * 0.40, 1.185, -0.4), False)]


def cloak_point(u, t):
    """Cloak surface. u in [0, 1] across (left front edge to right front edge), t in [0, 1] collar to hem."""
    u, t = np.asarray(u, float), np.asarray(t, float)
    open_deg = 62 - 20 * t
    ang = np.radians(open_deg + u * (360 - 2 * open_deg))          # 0 is +Z
    sh = np.clip(t / 0.22, 0, 1)
    sh = sh * sh * (3 - 2 * sh)                                    # the shoulder curve
    rx = 0.085 + (0.215 - 0.085) * sh + 0.185 * np.clip(t - 0.2, 0, 1)
    rz = 0.085 + (0.150 - 0.085) * sh + 0.190 * np.clip(t - 0.2, 0, 1)
    fold = 1 + (0.05 + 0.11 * t) * np.clip(t - 0.12, 0, 1) * (np.sin(ang * 8 + 0.6) + 0.35 * np.sin(ang * 13))
    y = 1.505 - 0.115 * sh - 1.10 * t ** 1.04
    return np.stack([np.sin(ang) * rx * fold, y, np.cos(ang) * rz * fold - 0.012], -1)


for _c in range(CLOAK_COLS):
    _u = 0.04 + 0.92 * _c / (CLOAK_COLS - 1)
    for _b in range(CLOAK_BONES):
        _p = cloak_point(_u, 0.20 + 0.80 * _b / CLOAK_BONES)
        JOINTS.append((f"cloak_{_c}_{_b}", "chest" if _b == 0 else f"cloak_{_c}_{_b - 1}", tuple(_p), True))
for _s, _x in (("L", 1), ("R", -1)):
    for _b in range(PLUME_BONES):
        JOINTS.append((f"plume_{_s}_{_b}", "head" if _b == 0 else f"plume_{_s}_{_b - 1}",
                       (_x * (0.062 + 0.030 * _b + 0.012 * _b * _b), 1.665 + 0.066 * _b, -0.035 - 0.052 * _b - 0.012 * _b * _b), True))

JNAME = [j[0] for j in JOINTS]
JPOS = {j[0]: np.array(j[2], float) for j in JOINTS}
SOCKETS = {"socket_lantern": ("hand_R", (-0.014, -0.085, 0.045)), "socket_back": ("chest", (0.0, 0.02, -0.16)),
           "socket_thruster_L": ("foot_L", (0.0, -0.085, -0.05)), "socket_thruster_R": ("foot_R", (0.0, -0.085, -0.05))}


# ---------------------------------------------------------------------------- geometry
def normals(P, F, weld=True):
    """Area-weighted normals, welded across UV seams by position."""
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    N = np.zeros_like(P)
    for k in range(3):
        np.add.at(N, F[:, k], fn)
    if weld:
        _, inv = np.unique(np.round(P, 6), axis=0, return_inverse=True)
        inv = inv.ravel()
        S = np.zeros((inv.max() + 1, 3))
        np.add.at(S, inv, N)
        N = S[inv]
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-20)


def grid_faces(rows, cols):
    """Triangles of a rows x cols vertex grid; the front face has increasing column to the right, row downward."""
    r, c = np.meshgrid(np.arange(rows - 1), np.arange(cols - 1), indexing="ij")
    a = (r * cols + c).ravel()
    return np.concatenate([np.stack([a, a + cols, a + 1], 1), np.stack([a + 1, a + cols, a + cols + 1], 1)])


def loft(centers, rx, rz, seg, uv=(0, 0, 1, 1), axis=None, power=2.0, twist=0.0):
    """Rings along a path, first ring at the top. Superellipse cross-section in the plane normal to `axis`."""
    C = np.asarray(centers, float)
    n = len(C)
    rx, rz = np.broadcast_to(rx, n), np.broadcast_to(rz, n)
    d = np.gradient(C, axis=0) if axis is None else np.broadcast_to(np.asarray(axis, float), C.shape).copy()
    d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-12)
    ref = np.array([0, 0, 1.0])
    x = np.cross(d, ref)
    x /= np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-9)
    z = np.cross(x, d)
    a = np.linspace(0, 2 * np.pi, seg + 1) + twist
    ca, sa = np.cos(a), np.sin(a)
    ca, sa = np.sign(ca) * np.abs(ca) ** (2 / power), np.sign(sa) * np.abs(sa) ** (2 / power)
    # start the seam at the back (-z) and go round
    P = C[:, None] + x[:, None] * (rx[:, None, None] * sa[None, :, None]) - z[:, None] * (rz[:, None, None] * ca[None, :, None])
    vv = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
    vv = vv / max(vv[-1], 1e-9) if vv[-1] > 0 else np.linspace(0, 1, n)
    U, V = np.meshgrid(np.linspace(0, 1, seg + 1), vv)
    u0, v0, u1, v1 = uv
    T = np.stack([u0 + U * (u1 - u0), v0 + V * (v1 - v0)], -1).reshape(-1, 2)
    F = grid_faces(n, seg + 1)
    P = P.reshape(-1, 3)
    return P, orient(P, F, C.mean(0)), T


def orient(P, F, inside):
    """Flip so that faces point away from the inside point on average."""
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    cen = P[F].mean(1)
    # compare with the direction away from the local axis: use the nearest ring center implicitly through the mean
    return F[:, [0, 2, 1]] if ((cen - inside) * fn).sum() < 0 else F


def ellipsoid(c, r, rings, seg, uv=(0, 0, 1, 1)):
    th = np.linspace(0.02, np.pi - 0.02, rings)
    ph = np.linspace(0, 2 * np.pi, seg + 1)
    TH, PH = np.meshgrid(th, ph, indexing="ij")
    P = np.stack([-np.sin(TH) * np.sin(PH) * r[0], np.cos(TH) * r[1], -np.sin(TH) * np.cos(PH) * r[2]], -1).reshape(-1, 3) + np.asarray(c, float)
    U, V = np.meshgrid(np.linspace(0, 1, seg + 1), np.linspace(0, 1, rings))
    u0, v0, u1, v1 = uv
    F = grid_faces(rings, seg + 1)
    return P, orient(P, F, np.asarray(c, float)), np.stack([u0 + U * (u1 - u0), v0 + V * (v1 - v0)], -1).reshape(-1, 2)


def path(points, n):
    """Catmull-Rom resample of a polyline to n points."""
    P = np.asarray(points, float)
    Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    t = np.linspace(0, len(P) - 1 - 1e-9, n)
    i = t.astype(int)
    u = (t - i)[:, None]
    p0, p1, p2, p3 = Q[i], Q[i + 1], Q[i + 2], Q[i + 3]
    return 0.5 * (2 * p1 + (p2 - p0) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u**2 + (3 * p1 - p0 - 3 * p2 + p3) * u**3)


def curve(vals, n):
    return np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(vals)), vals)


def bone_weights(P, bones, power=4.0, keep=3):
    """Inverse-distance weights to bone segments (head to mean child head), `keep` nearest, normalized."""
    D = []
    for b in bones:
        kids = [JPOS[j[0]] for j in JOINTS if j[1] == b and not j[0].startswith(("cloak", "plume", "ik", "pole"))]
        a = JPOS[b]
        e = np.mean(kids, 0) if kids else a + np.array([0, 0.06 if b in ("head", "neck") else -0.06, 0.0])
        ab = e - a
        t = np.clip(((P - a) @ ab) / max(ab @ ab, 1e-12), 0, 1)
        D.append(np.linalg.norm(P - (a + t[:, None] * ab), axis=1))
    w = 1 / (np.stack(D, 1) + 1e-4) ** power
    if w.shape[1] > keep:
        cut = np.sort(w, 1)[:, -keep][:, None]
        w = np.where(w >= cut, w, 0)
    w /= w.sum(1, keepdims=True)
    w[w < 0.02] = 0
    w /= w.sum(1, keepdims=True)
    J = np.array([JNAME.index(b) for b in bones])
    o = np.argsort(-w, 1)[:, :4]
    ww = np.take_along_axis(w, o, 1)
    jj = J[o]
    pad = 4 - ww.shape[1]
    if pad > 0:
        ww, jj = np.pad(ww, ((0, 0), (0, pad))), np.pad(jj, ((0, 0), (0, pad)))
    return np.where(ww > 0, jj, 0), ww


def build_parts(detail=1):
    """[(name, material, P, F, uv, joints, weights)]"""
    q = lambda n: max(3, int(round(n * detail)))
    parts = []

    def add(name, mat, PFT, bones, power=4.0):
        P, F, T = PFT
        parts.append((name, mat, P, F, T, *bone_weights(P, bones, power)))

    # tunic: hips to neck, with a flared skirt. Its weave tiles, so the UVs run past 1.
    r = q(15)
    add("tunic", "tunic", loft(path([(0, 1.455, 0), (0, 1.40, 0), (0, 1.22, 0), (0, 1.03, 0.0), (0, 0.86, 0), (0, 0.64, 0)], r),
                               curve([0.06, 0.155, 0.168, 0.150, 0.172, 0.215], r), curve([0.06, 0.095, 0.115, 0.105, 0.128, 0.165], r), q(24), (0, 0, 4, 4), power=2.4),
        ["hips", "spine", "chest", "neck", "thigh_L", "thigh_R"])
    # head and mask
    add("mask", "mask", ellipsoid((0, 1.575, 0.015), (0.092, 0.122, 0.104), q(13), q(22)), ["head"])
    add("neck", "leather", loft(path([(0, 1.50, 0.008), (0, 1.45, 0.0), (0, 1.40, -0.005)], q(4)), 0.055, 0.055, q(14), (0.0, 0.86, 0.45, 0.98)), ["neck", "chest", "head"])
    # hood: the sphere of revolution around the head with an opening at the front
    hr, hs = q(11), q(20)
    th = np.linspace(0.05, 2.42, hr)
    Pr = []
    for k, a in enumerate(th):
        f = k / (hr - 1)
        half = np.radians(180 - (0 if f < 0.12 else 46 + 22 * np.clip((f - 0.12) / 0.5, 0, 1)))
        ph = np.linspace(-half, half, hs + 1) + np.pi
        rx, ry, rz = 0.128, 0.165, 0.148
        Pr.append(np.stack([np.sin(a) * np.sin(ph) * rx * (1 + 0.10 * f), np.full(len(ph), 1.585 + np.cos(a) * ry), np.sin(a) * np.cos(ph) * rz - 0.012], 1))
    P = np.concatenate(Pr)
    F = grid_faces(hr, hs + 1)
    U, V = np.meshgrid(np.linspace(0.02, 0.98, hs + 1), np.linspace(0.02, 0.28, hr))
    parts.append(("hood", "cloak", P, orient(P, F, np.array([0, 1.58, 0.0])), np.stack([U, V], -1).reshape(-1, 2), *bone_weights(P, ["head", "neck"], 3)))
    # cloak: a grid skinned to the chains by bilinear weights
    rows, cols = q(26), q(48)
    u, t = np.linspace(0, 1, cols + 1), np.linspace(0, 1, rows)
    TT, UU = np.meshgrid(t, u, indexing="ij")
    P = cloak_point(UU, TT).reshape(-1, 3)
    uv = np.stack([0.02 + 0.96 * UU, 0.32 + 0.66 * TT], -1).reshape(-1, 2)
    jj, ww = np.zeros((len(P), 4), int), np.zeros((len(P), 4))
    cu = np.clip((UU.ravel() - 0.04) / 0.92, 0, 1) * (CLOAK_COLS - 1)
    c0 = np.minimum(cu.astype(int), CLOAK_COLS - 2)
    fu = cu - c0
    bt = (TT.ravel() - 0.20) / 0.80 * CLOAK_BONES - 0.5      # bone centers
    chest = JNAME.index("chest")
    for i in range(len(P)):
        if bt[i] <= -0.5:       # collar, above the chains
            jj[i, 0], ww[i, 0] = chest, 1
            continue
        b = np.clip(bt[i], 0, CLOAK_BONES - 1)
        b0 = min(int(b), CLOAK_BONES - 2)
        fb = b - b0
        kc = np.clip(-bt[i] * 2, 0, 1)                         # fade from the chest into the first bone
        cand = {}
        for dc, wc in ((0, 1 - fu[i]), (1, fu[i])):
            for db, wb in ((0, 1 - fb), (1, fb)):
                j = JNAME.index(f"cloak_{c0[i] + dc}_{b0 + db}")
                cand[j] = cand.get(j, 0) + wc * wb * (1 - kc)
        if kc > 0:
            cand[chest] = kc
        best = sorted(((w, j) for j, w in cand.items() if w > 1e-4), reverse=True)[:4]
        s = sum(w for w, _ in best)
        for k, (w, j) in enumerate(best):
            jj[i, k], ww[i, k] = j, w / s
    parts.append(("cloak", "cloak", P, orient(P, grid_faces(rows, cols + 1), np.array([0, 1.0, 0.0])), uv, jj, ww))
    for s, x in (("L", 1), ("R", -1)):
        u0 = 0.0 if s == "L" else 0.5
        a, e, h = JPOS[f"upperarm_{s}"], JPOS[f"forearm_{s}"], JPOS[f"hand_{s}"]
        sleeve = path([a + (-x * 0.035, 0.012, 0), a + (e - a) * 0.35, e, e + (h - e) * 0.55, e + (h - e) * 0.93], q(11))
        add(f"sleeve_{s}", "tunic", loft(sleeve, curve([0.075, 0.072, 0.060, 0.058, 0.068], q(11)), curve([0.075, 0.072, 0.060, 0.058, 0.068], q(11)), q(14), (0, 0, 2, 2.5)),
            [f"upperarm_{s}", f"forearm_{s}", "chest"])
        d = (h - e) / np.linalg.norm(h - e)
        glove = path([e + (h - e) * 0.82, h, h + d * 0.045, h + d * 0.085, h + d * 0.102], q(7))
        add(f"glove_{s}", "leather", loft(glove, curve([0.040, 0.036, 0.042, 0.034, 0.0008], q(7)), curve([0.040, 0.036, 0.050, 0.038, 0.0008], q(7)), q(12), (u0 + 0.01, 0.02, u0 + 0.49, 0.26)), [f"hand_{s}", f"forearm_{s}"])
        th_, sh_, ft = JPOS[f"thigh_{s}"], JPOS[f"shin_{s}"], JPOS[f"foot_{s}"]
        add(f"leg_{s}", "leather", loft(path([th_ + (0, 0.02, 0), (th_ + sh_) / 2, sh_, (sh_ + ft) / 2], q(9)), curve([0.070, 0.076, 0.062, 0.056], q(9)), curve([0.078, 0.080, 0.064, 0.060], q(9)), q(14), (u0 + 0.01, 0.30, u0 + 0.49, 0.54)),
            [f"thigh_{s}", f"shin_{s}", "hips"])
        boot = path([(sh_ + ft) / 2 + (0, 0.075, 0), ft + (0, 0.10, 0.0), ft + (0, 0.0, 0.005), ft + (0, -0.040, 0.055), ft + (0, -0.055, 0.135), ft + (0, -0.062, 0.178), ft + (0, -0.064, 0.196)], q(12))
        add(f"boot_{s}", "leather", loft(boot, curve([0.072, 0.062, 0.056, 0.054, 0.052, 0.036, 0.0008], q(12)), curve([0.074, 0.066, 0.062, 0.050, 0.034, 0.022, 0.0008], q(12)), q(14), (u0 + 0.01, 0.58, u0 + 0.49, 0.83)), [f"shin_{s}", f"foot_{s}"])
        # pauldron: a flattened bowl over the shoulder
        add(f"pauldron_{s}", "bronze", ellipsoid(a + (x * 0.012, 0.024, 0.004), (0.078, 0.052, 0.082), q(8), q(16), (u0 + 0.02, 0.02, u0 + 0.48, 0.45)), [f"upperarm_{s}", "chest"])
        n = q(8)
        ps = [JPOS[f"plume_{s}_{b}"] for b in range(PLUME_BONES)]
        tip = 2 * ps[-1] - ps[-2]
        PFT = loft(path([*ps, tip], n), curve([0.016, 0.020, 0.013, 0.0006], n), curve([0.010, 0.012, 0.008, 0.0006], n), q(8), (u0 + 0.02, 0.76, u0 + 0.48, 0.98))
        Pp = PFT[0]
        jj, ww = np.zeros((len(Pp), 4), int), np.zeros((len(Pp), 4))
        seg = np.clip(np.linspace(0, PLUME_BONES, n) - 0.5, 0, PLUME_BONES - 1)
        for i in range(len(Pp)):
            b = seg[i // (q(8) + 1)]
            b0 = min(int(b), PLUME_BONES - 2)
            jj[i, :2] = [JNAME.index(f"plume_{s}_{b0}"), JNAME.index(f"plume_{s}_{b0 + 1}")]
            ww[i, :2] = [1 - (b - b0), b - b0]
        parts.append((f"plume_{s}", "bronze", Pp, PFT[1], PFT[2], np.where(ww > 0, jj, 0), ww))
    add("belt", "leather", loft(path([(0, 1.035, 0), (0, 1.0, 0), (0, 0.97, 0)], q(4)), curve([0.163, 0.172, 0.172], q(4)), curve([0.119, 0.126, 0.128], q(4)), q(24), (0.5, 0.86, 1.0, 0.98), power=2.4), ["hips", "spine"])
    add("buckle", "bronze", ellipsoid((0, 1.003, 0.128), (0.034, 0.030, 0.014), q(6), q(12), (0.02, 0.50, 0.48, 0.72)), ["hips", "spine"])
    return parts


def build_lantern(detail=1):
    """Rigid lantern in its own space, hung from its ring at the origin: [(name, material, P, F, uv)]"""
    q = lambda n: max(3, int(round(n * detail)))
    out = []
    out.append(("cap", "bronze", *loft(path([(0, 0.0, 0), (0, -0.018, 0), (0, -0.030, 0), (0, -0.052, 0), (0, -0.058, 0)], q(7)), curve([0.006, 0.010, 0.030, 0.058, 0.050], q(7)), curve([0.006, 0.010, 0.030, 0.058, 0.050], q(7)), q(12), (0.52, 0.50, 0.98, 0.72), axis=(0, -1, 0))))
    out.append(("base", "bronze", *loft(path([(0, -0.170, 0), (0, -0.178, 0), (0, -0.192, 0), (0, -0.196, 0)], q(5)), curve([0.050, 0.058, 0.052, 0.006], q(5)), curve([0.050, 0.058, 0.052, 0.006], q(5)), q(12), (0.52, 0.50, 0.98, 0.72), axis=(0, -1, 0))))
    for k in range(4):
        a = np.pi / 4 + k * np.pi / 2
        x, z = np.cos(a) * 0.047, np.sin(a) * 0.047
        out.append((f"post_{k}", "bronze", *loft(path([(x, -0.052, z), (x, -0.112, z), (x, -0.178, z)], 3), 0.0045, 0.0045, q(6), (0.52, 0.50, 0.98, 0.72), axis=(0, -1, 0))))
    out.append(("flame", "ember", *ellipsoid((0, -0.118, 0), (0.021, 0.036, 0.021), q(9), q(12))))
    out.append(("glass", "glass", *loft(path([(0, -0.055, 0), (0, -0.112, 0), (0, -0.172, 0)], q(5)), curve([0.042, 0.046, 0.042], q(5)), curve([0.042, 0.046, 0.042], q(5)), q(16), axis=(0, -1, 0))))
    return out


# ---------------------------------------------------------------------------- textures
def noise(n, freq, seed, octaves=4):
    """Tileable value noise in [0, 1]."""
    rng = np.random.default_rng(seed)
    out, amp, tot = np.zeros((n, n)), 1.0, 0.0
    for o in range(octaves):
        f = min(freq * 2**o, n)
        g = rng.random((f, f))
        x = np.arange(n) / n * f
        i = x.astype(int)
        u = x - i
        u = u * u * (3 - 2 * u)
        i1 = (i + 1) % f
        a = g[np.ix_(i, i)] * (1 - u)[None] + g[np.ix_(i, i1)] * u[None]
        b = g[np.ix_(i1, i)] * (1 - u)[None] + g[np.ix_(i1, i1)] * u[None]
        out += amp * (a * (1 - u)[:, None] + b * u[:, None])
        tot += amp
        amp *= 0.5
    return out / tot


def normal_from(h, depth):
    """Tangent-space normal (OpenGL green) from a tileable height field; depth is slope scale in texels."""
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2 * depth
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / 2 * depth
    n = np.stack([-dx, dy, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return np.clip(np.round(n * 127.5 + 127.5), 0, 255).astype(np.uint8)


def rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float)


def mix(a, b, t):
    return a + (b - a) * t[..., None]


def textures(scale=1.0):
    """{material: {role: uint8 array}}. Sizes differ on purpose, as real imported sets do."""
    S = lambda n: max(16, int(n * scale))
    out = {}
    # cloak: indigo cloth, woven ember border, ragged alpha hem
    n = S(512)
    y, x = np.mgrid[0:n, 0:n] / n
    f = noise(n, 6, 1)
    weave = 0.5 + 0.5 * np.sin(x * n * np.pi / 2) * np.sin(y * n * np.pi / 2)
    base = mix(rgb("#1c2342"), rgb("#33406f"), np.clip(f * 1.2 - 0.1 + 0.12 * weave, 0, 1))
    in_cloak = y > 0.31
    t = np.clip((y - 0.32) / 0.66, 0, 1)
    band = in_cloak & (((t > 0.845) & (t < 0.925)) | (((x < 0.055) | (x > 0.945)) & (t > 0.05) & (t < 0.925)))
    zz = np.abs(((x * 26 + (t - 0.845) * 60 * 0) % 1) - 0.5) * 2
    diamond = (np.abs((t - 0.885) / 0.034) + zz) < 0.85
    base = np.where(band[..., None], mix(rgb("#7d3416"), rgb("#b25320"), f), base)
    base = np.where((in_cloak & (t > 0.845) & (t < 0.925) & diamond)[..., None], mix(rgb("#e8b45c"), rgb("#f6d592"), f), base)
    hood_band = (y > 0.225) & (y < 0.28)
    base = np.where(hood_band[..., None], mix(rgb("#7d3416"), rgb("#b25320"), f), base)
    rag = 0.952 + 0.018 * np.sin(x * 2 * np.pi * 23 + 3 * np.sin(x * 2 * np.pi * 5)) + 0.030 * (noise(n, 24, 9, 3) - 0.5)
    alpha = np.where(in_cloak & (t > rag), 0, 255)
    h = 0.55 * weave + 0.8 * f + 0.5 * band
    out["cloak"] = {"base_color": np.dstack([np.clip(base, 0, 255), alpha]).astype(np.uint8), "normal": normal_from(h, 1.6),
                    "metallic_roughness": np.dstack([np.full((n, n), 255), np.where(band, 150, 205 + 30 * (f - 0.5)), np.where(band & diamond, 150, 0)]).astype(np.uint8)}
    # tunic: a tiling ochre twill
    n = S(256)
    y, x = np.mgrid[0:n, 0:n] / n
    f = noise(n, 4, 2)
    tw = 0.5 + 0.5 * np.sin((x + y) * 2 * np.pi * 16)
    out["tunic"] = {"base_color": np.clip(mix(rgb("#8a6a3a"), rgb("#c69c58"), np.clip(0.55 * tw + 0.55 * f - 0.05, 0, 1)), 0, 255).astype(np.uint8),
                    "normal": normal_from(tw * 1.2 + f, 2.2),
                    "metallic_roughness": np.dstack([np.clip(190 + 65 * tw, 0, 255), np.clip(200 + 40 * (f - 0.5), 0, 255), np.zeros((n, n))]).astype(np.uint8)}
    # leather
    n = S(256)
    y, x = np.mgrid[0:n, 0:n] / n
    f, g = noise(n, 5, 3), noise(n, 32, 4, 2)
    b = mix(rgb("#3a2415"), rgb("#6f4526"), np.clip(f * 1.1 + 0.25 * (g - 0.5), 0, 1))
    seam = (np.abs((y * 1.0) % 0.28 - 0.285) < 0.008)
    b = np.where((seam & ((x * 60) % 1 < 0.6))[..., None], rgb("#d7b987"), b)
    cuff = ((y > 0.58) & (y < 0.62)) | ((y > 0.02) & (y < 0.05))
    b = np.where(cuff[..., None], mix(rgb("#221409"), rgb("#3c2512"), f), b)
    out["leather"] = {"base_color": np.clip(b, 0, 255).astype(np.uint8), "normal": normal_from(g * 1.6 + f, 2.4),
                      "metallic_roughness": np.dstack([np.full((n, n), 255), np.clip(120 + 90 * g, 0, 255), np.zeros((n, n))]).astype(np.uint8),
                      "occlusion": np.clip(150 + 105 * g, 0, 255).astype(np.uint8)[..., None].repeat(3, 2)}
    # bronze
    n = S(128)
    y, x = np.mgrid[0:n, 0:n] / n
    f, g = noise(n, 4, 5), noise(n, 20, 6, 2)
    pat = np.clip((f - 0.56) * 6, 0, 1)
    out["bronze"] = {"base_color": np.clip(mix(mix(rgb("#b9803f"), rgb("#e9bd76"), f), rgb("#3f7f70"), pat * 0.8), 0, 255).astype(np.uint8),
                     "normal": normal_from(g + 0.6 * f, 1.4),
                     "metallic_roughness": np.dstack([np.full((n, n), 255), np.clip(70 + 90 * g + 60 * pat, 0, 255), np.clip(255 - 170 * pat, 0, 255)]).astype(np.uint8)}
    # mask: pale ceramic with painted marks and glowing eyes
    n = S(256)
    y, x = np.mgrid[0:n, 0:n] / n
    f = noise(n, 5, 7)
    b = mix(rgb("#d9d2c2"), rgb("#f3ede0"), f)
    cx = np.abs(x - 0.5)
    eye = ((cx - 0.085) / 0.048) ** 2 + ((y - 0.455 - 0.18 * (cx - 0.085)) / 0.030) ** 2 < 1
    rim = ((cx - 0.085) / 0.062) ** 2 + ((y - 0.455 - 0.18 * (cx - 0.085)) / 0.046) ** 2 < 1
    stripe = (np.abs(cx - 0.085) < 0.013) & (y > 0.50) & (y < 0.70)
    brow = (cx < 0.012) & (y > 0.24) & (y < 0.40)
    diamond_ = (cx / 0.022 + np.abs(y - 0.30) / 0.05) < 1
    b = np.where((stripe | brow)[..., None], rgb("#b25320"), b)
    b = np.where(diamond_[..., None], rgb("#e8b45c"), b)
    b = np.where(rim[..., None], rgb("#241a1a"), b)
    b = np.where(eye[..., None], rgb("#ffb04a"), b)
    em = np.where(eye[..., None], mix(rgb("#ff8a1e"), rgb("#ffd27a"), np.clip(1.2 - ((cx - 0.085) / 0.048) ** 2, 0, 1)), 0)
    out["mask"] = {"base_color": np.clip(b, 0, 255).astype(np.uint8), "emissive": np.clip(em, 0, 255).astype(np.uint8),
                   "normal": normal_from(f * 2 - 2.0 * rim - 0.6 * stripe, 2.0),
                   "metallic_roughness": np.dstack([np.full((n, n), 255), np.clip(95 + 60 * f, 0, 255), np.zeros((n, n))]).astype(np.uint8)}
    # ember and glass
    n = S(64)
    y, x = np.mgrid[0:n, 0:n] / n
    f = noise(n, 4, 8)
    out["ember"] = {"base_color": np.clip(mix(rgb("#ff9a3c"), rgb("#ffe2a0"), f), 0, 255).astype(np.uint8),
                    "emissive": np.clip(mix(rgb("#ff6a14"), rgb("#ffc860"), np.clip(1.3 - 1.6 * np.abs(y - 0.55) + 0.4 * (f - 0.5), 0, 1)), 0, 255).astype(np.uint8)}
    streak = np.clip(0.18 + 0.35 * (noise(n, 3, 10) - 0.4) + 0.25 * (np.abs(np.sin(x * 2 * np.pi * 4)) > 0.97), 0.05, 0.7)
    out["glass"] = {"base_color": np.dstack([np.full((n, n), 215), np.full((n, n), 235), np.full((n, n), 240), streak * 255]).astype(np.uint8)}
    return out


MATERIALS = {
    "cloak": dict(alphaMode="MASK", alphaCutoff=0.5, doubleSided=True, rough=1.0, metal=1.0),
    "tunic": dict(rough=1.0, metal=0.0, normal_scale=0.8),
    "leather": dict(rough=1.0, metal=0.0, base=(0.95, 0.9, 0.88, 1), occ_strength=0.7),
    "bronze": dict(rough=1.0, metal=1.0),
    "mask": dict(rough=1.0, metal=0.0, emissive=(1.0, 0.9, 0.8)),
    "ember": dict(rough=0.6, metal=0.0, emissive=(1.0, 1.0, 1.0)),
    "glass": dict(alphaMode="BLEND", rough=0.08, metal=0.0, base=(0.9, 0.97, 1.0, 0.9)),
}
MAT_ORDER = ["tunic", "leather", "bronze", "mask", "cloak", "ember", "glass"]


# ---------------------------------------------------------------------------- animation
def rot(axis, deg):
    return gl.axis_quat({"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[axis], deg)


def clips(fps=30):
    """{name: (times, {(node, path): values})}. Sampled LINEAR at fps."""
    out = {}

    def grid(T):
        return np.arange(int(round(T * fps)) + 1) / fps
    t = grid(2.0)
    w = 2 * np.pi * t / 2.0
    out["idle"] = (t, {("spine", "rotation"): rot("x", 1.2 * np.sin(w)), ("chest", "rotation"): rot("x", 1.6 * np.sin(w - 0.5)),
                       ("head", "rotation"): gl.quat_mul(rot("y", 4 * np.sin(w)), rot("x", -1.5 * np.sin(w))),
                       ("upperarm_R", "rotation"): rot("x", 2.5 * np.sin(w)), ("upperarm_L", "rotation"): rot("x", -2.0 * np.sin(w))})

    def stride(t, rate, amp):
        p = 2 * np.pi * rate * t
        ch = {}
        for s, o in (("L", 0.0), ("R", np.pi)):
            ch[(f"thigh_{s}", "rotation")] = rot("x", -amp * np.sin(p + o))
            ch[(f"shin_{s}", "rotation")] = rot("x", amp * 0.9 * np.clip(np.sin(p + o + 2.0), 0, 1) + 4)
            ch[(f"foot_{s}", "rotation")] = rot("x", 0.3 * amp * np.sin(p + o + 0.6))
            ch[(f"upperarm_{s}", "rotation")] = rot("x", (0.55 if s == "R" else 0.8) * amp * np.sin(p + o))
            ch[(f"forearm_{s}", "rotation")] = rot("x", -16 - 0.25 * amp * np.sin(p + o))
        ch[("spine", "rotation")] = gl.quat_mul(rot("y", 0.20 * amp * np.sin(p)), rot("x", 0.1 * amp + 0 * t))
        ch[("chest", "rotation")] = rot("y", -0.32 * amp * np.sin(p))
        ch[("head", "rotation")] = rot("y", 0.16 * amp * np.sin(p))
        return ch, p
    t = grid(1.0)
    ch, p = stride(t, 1.0, 26)
    ch[("hips", "translation")] = np.stack([0.012 * np.sin(p), 0.92 + 0.016 * np.cos(2 * p), 0 * t], 1)
    out["walk"] = (t, ch)
    ch, p = stride(t, 1.0, 26)
    ch[("hips", "translation")] = np.stack([0.012 * np.sin(p), 0.92 + 0.016 * np.cos(2 * p), 0 * t], 1)
    ch[("root", "translation")] = np.stack([0 * t, 0 * t, 1.25 * t], 1)
    out["walk_rm"] = (t, ch)
    # run, then stop dead at 1.2 s and stand
    t = grid(3.6)
    stop = 1.2
    on = np.where(t < stop, 1.0, np.exp(-np.clip(t - stop, 0, None) / 0.03))
    ch, p = stride(t, 1.6, 34)
    for k, v in list(ch.items()):
        rest = np.tile([0, 0, 0, 1.0], (len(t), 1))
        ch[k] = gl.slerp(rest, v, on[:, None])
    z = np.where(t < stop, 3.2 * t, 3.2 * stop + 3.2 * 0.04 * (1 - np.exp(-np.clip(t - stop, 0, None) / 0.04)))
    ch[("root", "translation")] = np.stack([0 * t, 0 * t, z], 1)
    ch[("hips", "translation")] = np.stack([0 * t, 0.92 + 0.02 * on * np.cos(2 * p), 0 * t], 1)
    out["run_stop"] = (t, ch)
    # turn on the spot
    t = grid(2.4)
    u = np.clip(t / 0.5, 0, 1)
    u = u * u * (3 - 2 * u)
    out["turn"] = (t, {("root", "rotation"): rot("y", 140 * u), ("head", "rotation"): rot("y", 14 * np.sin(np.pi * u)), ("spine", "rotation"): rot("y", 8 * np.sin(np.pi * u))})
    # lift off, hover, land (events and sockets)
    t = grid(1.2)
    u = np.clip((t - 0.35) / 0.85, 0, 1)
    out["lift_off"] = (t, {("root", "translation"): np.stack([0 * t, 0.9 * u * u * (3 - 2 * u), 0 * t], 1),
                           ("thigh_L", "rotation"): rot("x", -38 * np.sin(np.clip(t / 0.7, 0, 1) * np.pi)), ("thigh_R", "rotation"): rot("x", -38 * np.sin(np.clip(t / 0.7, 0, 1) * np.pi)),
                           ("shin_L", "rotation"): rot("x", 60 * np.sin(np.clip(t / 0.7, 0, 1) * np.pi)), ("shin_R", "rotation"): rot("x", 60 * np.sin(np.clip(t / 0.7, 0, 1) * np.pi))})
    return out


EVENTS = {"schema": "vfx-event-manifest", "time_units": "seconds", "root_motion_authority": "animation",
          "events": [
              {"id": "thruster_glow", "action": "lift_off", "time": 0.35, "socket": "socket_thruster_L", "effect": "thruster_glow", "lifecycle": "start", "target_runtime": "three.js"},
              {"id": "thruster_glow_end", "action": "lift_off", "time": 1.1, "socket": "socket_thruster_L", "effect": "thruster_glow", "lifecycle": "stop", "target_runtime": "three.js"},
              {"id": "lantern_flare", "action": "turn", "time": 0.5, "socket": "socket_lantern", "effect": "flare", "lifecycle": "oneshot", "target_runtime": "three.js"},
              {"id": "footstep", "action": "walk", "time": 0.25, "socket": "socket_thruster_R", "effect": "dust", "lifecycle": "oneshot", "target_runtime": "three.js"}]}


def build(detail=1, tex_scale=1.0, with_clips=True):
    doc = gl.Gltf()
    js = doc.js
    tx = textures(tex_scale)
    samp = doc.push("samplers", {"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497})
    midx = {}
    for name in MAT_ORDER:
        k = MATERIALS[name]
        tid = {}
        for role, arr in tx[name].items():
            img = doc.add_image(gl.png(arr), f"{name}_{role}")
            tid[role] = doc.push("textures", {"source": img, "sampler": samp, "name": f"{name}_{role}"})
        m = {"name": name, "pbrMetallicRoughness": {"baseColorTexture": {"index": tid["base_color"]}, "baseColorFactor": list(k.get("base", (1, 1, 1, 1))),
                                                    "metallicFactor": k.get("metal", 1.0), "roughnessFactor": k.get("rough", 1.0)}}
        if "metallic_roughness" in tid:
            m["pbrMetallicRoughness"]["metallicRoughnessTexture"] = {"index": tid["metallic_roughness"]}
        if "normal" in tid:
            m["normalTexture"] = {"index": tid["normal"], "scale": k.get("normal_scale", 1.0)}
        if "occlusion" in tid:
            m["occlusionTexture"] = {"index": tid["occlusion"], "strength": k.get("occ_strength", 1.0)}
        if "emissive" in tid:
            m["emissiveTexture"] = {"index": tid["emissive"]}
            m["emissiveFactor"] = list(k.get("emissive", (1, 1, 1)))
        for key in ("alphaMode", "alphaCutoff", "doubleSided"):
            if key in k:
                m[key] = k[key]
        midx[name] = doc.push("materials", m)
    # nodes
    nid = {}
    for name, parent, pos, _ in JOINTS:
        base = JPOS[parent] if parent else np.zeros(3)
        nid[name] = doc.add_node(name, nid[parent] if parent else None, translation=[float(v) for v in np.array(pos, float) - base])
    for name, (parent, off) in SOCKETS.items():
        nid[name] = doc.add_node(name, nid[parent], translation=[float(v) for v in off])
    ibm = np.tile(np.eye(4), (len(JOINTS), 1, 1))
    for i, j in enumerate(JOINTS):
        ibm[i, :3, 3] = -np.array(j[2], float)
    skin = doc.push("skins", {"name": "lamplighter", "joints": [nid[n] for n in JNAME], "skeleton": nid["root"], "inverseBindMatrices": doc.add_matrices(ibm)})
    # one mesh node per body group, one primitive per material, parts merged per material
    parts = build_parts(detail)
    expected = {"triangles": 0, "vertices": 0, "by_material": {}}
    groups = {"body": ["tunic", "leather", "bronze", "mask"], "cloak": ["cloak"]}
    for gname, mats in groups.items():
        prims = []
        for mname in mats:
            sel = [p for p in parts if p[1] == mname]
            off, Ps, Fs, Us, Js, Ws = 0, [], [], [], [], []
            for _, _, P, F, T, jj, ww in sel:
                Ps.append(P), Fs.append(F + off), Us.append(T), Js.append(jj), Ws.append(ww)
                off += len(P)
            prims.append(add_prim(doc, np.concatenate(Ps), np.concatenate(Fs), np.concatenate(Us), midx[mname], np.concatenate(Js), np.concatenate(Ws)))
            expected["by_material"][mname] = (sum(len(f) for f in Fs), off)
            expected["triangles"] += sum(len(f) for f in Fs)
            expected["vertices"] += off
        mesh = doc.push("meshes", {"name": gname, "primitives": prims})
        doc.add_node(gname, None, mesh=mesh, skin=skin)
    lan = build_lantern(detail)
    prims = []
    for mname in ("bronze", "ember", "glass"):
        sel = [p for p in lan if p[1] == mname]
        off, Ps, Fs, Us = 0, [], [], []
        for _, _, P, F, T in sel:
            Ps.append(P), Fs.append(F + off), Us.append(T)
            off += len(P)
        prims.append(add_prim(doc, np.concatenate(Ps), np.concatenate(Fs), np.concatenate(Us), midx[mname]))
        t0, v0 = expected["by_material"].get(mname, (0, 0))
        n = sum(len(f) for f in Fs)
        expected["by_material"][mname] = (t0 + n, v0 + off)
        expected["triangles"] += n
        expected["vertices"] += off
    mesh = doc.push("meshes", {"name": "lantern", "primitives": prims})
    doc.add_node("lantern", nid["socket_lantern"], mesh=mesh)
    expected["primitives"] = 8
    if with_clips:
        for cname, (t, ch) in clips().items():
            add_clip(doc, cname, t, ch, nid)
    return doc, expected


def add_prim(doc, P, F, T, material, J=None, W=None):
    N = normals(P, F)
    at = {"POSITION": doc.add_accessor(P, "VEC3", target=34962, minmax=True), "NORMAL": doc.add_accessor(N, "VEC3", target=34962),
          "TEXCOORD_0": doc.add_accessor(T, "VEC2", target=34962)}
    if J is not None:
        at["JOINTS_0"] = doc.add_accessor(J, "VEC4", 5121, target=34962)
        W = np.asarray(W, np.float32)
        at["WEIGHTS_0"] = doc.add_accessor(W / W.sum(1, keepdims=True), "VEC4", target=34962)
    return {"attributes": at, "indices": doc.add_accessor(F.ravel(), "SCALAR", 5123 if len(P) < 65535 else 5125, target=34963), "material": material}


def add_clip(doc, name, t, channels, nid):
    ti = doc.add_accessor(t, "SCALAR", minmax=True)
    samplers, chans = [], []
    for (node, pth), v in channels.items():
        v = np.array(v, float)
        if pth == "rotation":  # keep neighbors in the same hemisphere
            for k in range(1, len(v)):
                if v[k] @ v[k - 1] < 0:
                    v[k] = -v[k]
        samplers.append({"input": ti, "output": doc.add_accessor(v, "VEC4" if pth == "rotation" else "VEC3"), "interpolation": "LINEAR"})
        chans.append({"sampler": len(samplers) - 1, "target": {"node": nid[node] if isinstance(node, str) else node, "path": pth}})
    return doc.push("animations", {"name": name, "samplers": samplers, "channels": chans})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--detail", type=float, default=1)
    ap.add_argument("--tex", type=float, default=1.0)
    a = ap.parse_args()
    doc, exp = build(a.detail, a.tex)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    doc.save(a.out)
    print(json.dumps(exp), Path(a.out).stat().st_size, "bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""springbake: deterministic secondary motion for bone chains (cloaks, tails, hair, antennas), baked to a glTF clip.

  python springbake.py bake   IN.glb  --config cloak.json --out OUT.glb [--report r.json] [--strip strip.png]
  python springbake.py verify OUT.glb --config cloak.json [--source IN.glb] [--rates] [--report r.json]
  python springbake.py pendulum [--hz 480]

Solver: one point mass at every bone tail, Verlet steps at a fixed rate, rod constraints solved together per chain
(a tridiagonal system), joint springs and bend damping as torque couples with their reaction on the parent bone,
damping against the anchor's motion, air drag, side links between chains, cone limits, sphere and capsule colliders. The bake writes rotations only,
so bone lengths cannot change. `verify` measures the written file with its own code: it never reads solver state.
Exit codes: 0 pass, 1 fail, 2 needs review, 3 bad input. Needs kit/charbudget/gltfio.py beside it.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "charbudget"))
import gltfio as gl  # noqa: E402

VERSION = "1.0.0"
CHAIN_DEFAULTS = {"frequency_hz": 0.7, "damping_ratio": 0.5, "bend_damping": 1.0, "drag": 0.4, "limit_deg": None, "radius": 0.0, "gravity_scale": 1.0, "tip_length": None, "falloff": 1.0}
MEASURE_DEFAULTS = {"length_drift_max": 1e-5, "penetration_max_m": 0.002, "limit_excess_max_deg": 1.0, "jitter_rms_max_m": 0.0015, "jitter_hz": 10.0, "settle_max_s": None,
                    "overshoot_max": None, "settle_fraction": 0.05, "seek_max_deg": 0.05, "rate_shared_max_deg": 0.02, "rate_between_p99_deg": 6.0, "loop_max_deg": 0.5, "loop_rate_max_deg_s": 25.0,
                    "seam_ratio_max": 1.6, "stop_time_s": None, "mesh": None, "mesh_penetration_max_m": None}


class BadInput(Exception):
    pass


def unit(v, axis=-1):
    return v / np.maximum(np.linalg.norm(v, axis=axis, keepdims=True), 1e-30)


def cross(a, b):
    """np.cross for trailing 3-vectors, without its overhead."""
    out = np.empty(np.broadcast_shapes(a.shape, b.shape))
    out[..., 0] = a[..., 1] * b[..., 2] - a[..., 2] * b[..., 1]
    out[..., 1] = a[..., 2] * b[..., 0] - a[..., 0] * b[..., 2]
    out[..., 2] = a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]
    return out


def swing(a, b):
    """Rotation matrices taking unit vectors a to b by the shortest arc."""
    c = (a * b).sum(-1)
    v = cross(a, b)
    out = np.empty(a.shape[:-1] + (3, 3))
    k = 1 / np.maximum(1 + c, 1e-9)
    out[..., 0, 0], out[..., 1, 1], out[..., 2, 2] = c + v[..., 0] ** 2 * k, c + v[..., 1] ** 2 * k, c + v[..., 2] ** 2 * k
    out[..., 0, 1], out[..., 1, 0] = v[..., 0] * v[..., 1] * k - v[..., 2], v[..., 0] * v[..., 1] * k + v[..., 2]
    out[..., 0, 2], out[..., 2, 0] = v[..., 0] * v[..., 2] * k + v[..., 1], v[..., 0] * v[..., 2] * k - v[..., 1]
    out[..., 1, 2], out[..., 2, 1] = v[..., 1] * v[..., 2] * k - v[..., 0], v[..., 1] * v[..., 2] * k + v[..., 0]
    flip = c < -1 + 1e-9
    if flip.any():  # opposite vectors: half a turn about any perpendicular
        p = unit(cross(a[flip], np.where(np.abs(a[flip][..., :1]) < 0.9, [1.0, 0, 0], [0, 1.0, 0])))
        out[flip] = 2 * p[..., :, None] * p[..., None, :] - np.eye(3)
    return out


def mv(M, v):
    return (M @ v[..., None])[..., 0]


class Solver:
    """C chains of up to N bones. Arrays are (C, N, ...); chains shorter than N are padded with inactive bones.

    lengths (C, N), active (C, N) bool, axes (C, N, 3) bone direction in its own frame,
    per-bone stiffness k [1/s^2], damping c [1/s], bend damping b [1/s], drag [1/s], gravity scale, limit [rad], radius [m].
    The joint spring torque is k * inertia. The default inertia is that of one bone (L^2, unit mass at its tail); Rig
    passes the inertia of the whole chain past the joint, so that sqrt(k) is the frequency of the chain, not of one bone.
    Damping is relative to the anchor's rigid motion and drag is relative to the air; both are integrated exactly.
    Bend damping resists the turning of one bone against the next.
    """

    def __init__(self, lengths, active, axes, stiffness, damping, drag, gravity_scale, limit, radius, gravity=(0, -9.81, 0), bend=0.0, links=(), friction=0.0, segments=True, wind=(0, 0, 0), panels=True, inertia=None):
        self.L, self.active, self.axes = lengths, active, axes
        self.k, self.c, self.bend, self.drag, self.gs, self.limit, self.radius = stiffness, damping, np.broadcast_to(bend, lengths.shape), drag, gravity_scale, limit, radius
        self.g, self.links, self.friction, self.segments = np.asarray(gravity, float), list(links), friction, segments
        self.C, self.N = lengths.shape
        self.inertia = lengths**2 if inertia is None else inertia
        self.color_links()
        self.max_contact_iterations = 8
        self.wind, self.panels = np.asarray(wind, float), panels

    def frames(self, x, R0, qr):
        """Bone frames and target directions for positions x (C, N+1, 3)."""
        d = unit(x[:, 1:] - x[:, :-1])
        B, T = np.empty((self.C, self.N, 3, 3)), np.empty((self.C, self.N, 3))
        par = R0
        for k in range(self.N):
            F = par @ qr[:, k]
            T[:, k] = mv(F, self.axes[:, k])
            B[:, k] = swing(T[:, k], d[:, k]) @ F
            par = B[:, k]
        return d, B, T

    def rest(self, p0, R0, qr):
        x = np.empty((self.C, self.N + 1, 3))
        x[:, 0] = p0
        par = R0
        for k in range(self.N):
            par = par @ qr[:, k]
            x[:, k + 1] = x[:, k] + mv(par, self.axes[:, k]) * self.L[:, k, None]
        return x

    def start(self, p0, R0, qr):
        self.x = self.rest(p0, R0, qr)
        self.v = np.zeros((self.C, self.N, 3))
        self.R0 = R0.copy()
        self.x0 = p0.copy()
        self.w0 = np.zeros((self.C, 3))
        self.v_prev, self.v0_prev = self.v.copy(), np.zeros((self.C, 3))

    def forces(self, x, v, v0, R0, w0, qr):
        """Acceleration of every tail point (unit masses)."""
        d, _, T = self.frames(x, R0, qr)
        L = self.L[..., None]
        a = np.broadcast_to(self.g * self.gs[..., None], v.shape).copy()
        vh = np.concatenate([v0[:, None], v[:, :-1]], 1)
        w = cross(d, (v - vh) / L)                                  # angular velocity of each bone
        wp = np.concatenate([w0[:, None], w[:, :-1]], 1)
        rel = w - wp
        rel = rel - d * (rel * d).sum(-1, keepdims=True)
        tau = ((self.k * self.inertia)[..., None] * cross(d, T) - (self.bend * self.L**2)[..., None] * rel) * self.active[..., None]
        F = cross(tau, d) / L
        a += F
        a[:, :-1] -= F[:, 1:]                                        # head of bone k is the tail of bone k - 1
        G = -cross(tau[:, 1:], d[:, :-1]) / L[:, :-1]                # reaction couple on the parent bone
        a[:, :-1] += G
        a[:, :-2] -= G[:, 1:]
        for ia, ib, ks, cs, rest, both in self.colors:
            e = x[ib, 1:] - x[ia, 1:]
            ln = np.sqrt((e * e).sum(-1, keepdims=True))
            u = e / np.maximum(ln, 1e-9)
            f = (ks * (ln - rest) + cs * ((v[ib] - v[ia]) * u).sum(-1, keepdims=True)) * u * both
            a[ia] += f
            a[ib] -= f
        return a

    def color_links(self):
        """Group the links so that no chain appears twice in a group: each group is then one array operation."""
        groups = []
        for l in self.links:
            for g in groups:
                if all(l[0] not in (o[0], o[1]) and l[1] not in (o[0], o[1]) for o in g):
                    g.append(l)
                    break
            else:
                groups.append([l])
        self.colors = []
        for g in groups:
            ia, ib = np.array([l[0] for l in g]), np.array([l[1] for l in g])

            def arr(k):
                return np.array([l[k] for l in g], float)[:, None, None]
            rest = np.stack([np.asarray(l[4]) if l[4] is not None else np.zeros((self.N, 1)) for l in g])
            self.colors.append((ia, ib, arr(2), arr(3), rest, (self.active[ia] & self.active[ib])[..., None]))

    def step(self, h, p0, R0, qr, colliders, colliders_prev):
        """Advance to the next substep, where the driver has anchor p0, frame R0 and rest rotations qr."""
        v0 = (p0 - self.x0) / h
        dR = R0 @ np.swapaxes(self.R0, -1, -2)
        w0 = np.stack([dR[:, 2, 1] - dR[:, 1, 2], dR[:, 0, 2] - dR[:, 2, 0], dR[:, 1, 0] - dR[:, 0, 1]], -1) / (2 * h)
        # Verlet velocity lives half a step back; extrapolate it to now so that bend damping is second order
        old = self.x
        a = self.forces(old, 1.5 * self.v - 0.5 * self.v_prev, 0.5 * (v0 + self.v0_prev), self.R0, 0.5 * (w0 + self.w0), qr)
        rate = np.maximum(self.c + self.drag, 1e-12)[..., None]
        # the anchor's rigid motion now: the mean of the steps on both sides
        va, wa = 0.5 * (v0 + self.v0_prev), 0.5 * (w0 + self.w0)
        ua = va[:, None] + cross(np.broadcast_to(wa[:, None], self.v.shape), old[:, 1:] - old[:, :1])
        aim = (self.c[..., None] * ua + self.drag[..., None] * self.wind) / rate
        ed = np.exp(-rate * h)
        vel = aim + (self.v - aim) * ed + a * h * np.sqrt(ed)
        x = old.copy()
        x[:, 0] = p0
        x[:, 1:] = old[:, 1:] + vel * h
        x[:, 1:] = np.where(self.active[..., None], x[:, 1:], x[:, :1])
        grad = unit(old[:, 1:] - old[:, :-1])
        self.rods(x, grad)
        free = x[:, 1:].copy()
        if colliders and self.panels and self.links:
            self.push_panels(x, colliders)
            self.rods(x, grad, 1)
        self.project(x, old, R0, qr, colliders, colliders_prev)
        self.v_prev, self.v0_prev = self.v, v0
        # Contacts are inelastic. A corrected point keeps its free velocity, plus only as much of the correction as it
        # takes to follow the obstacle. Counting the whole correction as speed would turn a deep overlap into a launch.
        v = (free - old[:, 1:]) / h
        delta = x[:, 1:] - free
        dist = np.sqrt((delta * delta).sum(-1, keepdims=True))
        u = delta / np.maximum(dist, 1e-15)
        a0 = (v * u).sum(-1, keepdims=True)
        ref = np.broadcast_to(v0[:, None], v.shape)
        if self.hit is not None:
            ref = np.where(self.hit[..., None], self.hit_v / h, ref)
        v = v + u * (np.clip((ref * u).sum(-1, keepdims=True), a0, a0 + dist / h) - a0)
        if self.friction and self.hit is not None:
            rel = v - self.hit_v / h
            t = rel - self.hit_n * (rel * self.hit_n).sum(-1, keepdims=True)
            v = np.where(self.hit[..., None], v - self.friction * t, v)
        self.v = np.where(self.active[..., None], v, 0.0)
        self.x, self.x0, self.R0, self.w0 = x, p0.copy(), R0.copy(), w0

    def rods(self, x, grad, iterations=3):
        """Make every rod its length, all rods of a chain together. Gradients from the previous positions (SHAKE)."""
        C, N = self.C, self.N
        for _ in range(iterations):
            e = x[:, 1:] - x[:, :-1]
            res = ((e * e).sum(-1) - self.L**2) / 2
            res = np.where(self.active, res, 0)
            # d res_i / d lambda_j: rod j moves tail j by -grad_j and tail j-1 by +grad_j
            eg = (e * grad).sum(-1)
            diag = eg * np.concatenate([np.ones((C, 1)), np.full((C, N - 1), 2.0)], 1)
            low = -(e[:, 1:] * grad[:, :-1]).sum(-1)
            up = -(e[:, :-1] * grad[:, 1:]).sum(-1)
            diag = np.where(self.active, diag, 1.0)
            low, up = np.where(self.active[:, 1:], low, 0), np.where(self.active[:, 1:], up, 0)
            c, y = np.zeros((C, N)), np.zeros((C, N))
            c[:, 0] = up[:, 0] / diag[:, 0] if N > 1 else 0
            y[:, 0] = res[:, 0] / diag[:, 0]
            for i in range(1, N):
                m = diag[:, i] - low[:, i - 1] * c[:, i - 1]
                if i < N - 1:
                    c[:, i] = up[:, i] / m
                y[:, i] = (res[:, i] - low[:, i - 1] * y[:, i - 1]) / m
            lam = y
            for i in range(N - 2, -1, -1):
                lam[:, i] = y[:, i] - c[:, i] * lam[:, i + 1]
            lam = np.where(self.active, lam, 0)[..., None]
            x[:, 1:] -= grad * lam
            x[:, 1:-1] += grad[:, 1:] * lam[:, 1:]
            x[:, 1:] = np.where(self.active[..., None], x[:, 1:], x[:, :1])

    def push_panels(self, x, colliders):
        """Keep the cloth between linked chains out of colliders: test three points on each side link and push both ends."""
        A, B, R = colliders
        for ia, ib, _, _, _, both in self.colors:
            rad = 0.5 * (self.radius[ia] + self.radius[ib])
            for u in (0.25, 0.5, 0.75):
                p = x[ia, 1:] * (1 - u) + x[ib, 1:] * u
                v = p[:, :, None] - point_closest(p[:, :, None], A, B)
                dist = np.sqrt((v * v).sum(-1))
                gap = dist - R - rad[..., None]
                w = gap.argmin(-1)[..., None]
                gw, dw = np.take_along_axis(gap, w, -1), np.take_along_axis(dist, w, -1)
                depth = np.where(both & (dw > 1e-9), np.maximum(-gw, 0), 0)
                if depth.any():
                    push = np.take_along_axis(v, w[..., None], 2)[:, :, 0] / np.maximum(dw, 1e-9) * depth / (u * u + (1 - u) ** 2)
                    x[ia, 1:] += push * (1 - u)
                    x[ib, 1:] += push * u

    def project(self, x, old, R0, qr, colliders, prev):
        """Root to tip: exact lengths, then the cone limit, then collisions (collisions win)."""
        self.hit = np.zeros((self.C, self.N), bool) if colliders else None
        self.hit_n, self.hit_v = np.zeros((self.C, self.N, 3)), np.zeros((self.C, self.N, 3))
        par = R0
        use_limit = np.isfinite(self.limit).any()
        for k in range(self.N):
            head, L, act = x[:, k], self.L[:, k, None], self.active[:, k]
            d = unit(x[:, k + 1] - head)
            d = np.where(act[:, None], d, np.array([0, -1.0, 0]))
            if use_limit:
                F = par @ qr[:, k]
                t = mv(F, self.axes[:, k])
                ang = np.arctan2(np.linalg.norm(cross(t, d), axis=-1), (t * d).sum(-1))
                over = (ang > self.limit[:, k]) & act
                if over.any():
                    side = unit(d - t * (t * d).sum(-1, keepdims=True))
                    lim = np.where(np.isfinite(self.limit[:, k, None]), self.limit[:, k, None], 0.0)
                    d = np.where(over[:, None], t * np.cos(lim) + side * np.sin(lim), d)
            if colliders:
                d = self.collide(k, head, d, L, act, colliders, prev)
            if use_limit:
                par = swing(t, d) @ F
            x[:, k + 1] = np.where(act[:, None], head + d * L, head)

    def collide(self, k, head, d, L, act, colliders, prev):
        """Rotate bones out of sphere and capsule colliders about their fixed heads. Exact for one collider."""
        A, B, R = colliders
        for it in range(self.max_contact_iterations):
            # closest point on each collider axis to the bone segment (or to its tail)
            if self.segments:
                ca, cb = segment_closest(head[:, None], head[:, None] + d[:, None] * L[:, None], A[None], B[None])
            else:
                cb = point_closest(head[:, None] + d[:, None] * L[:, None], A[None], B[None])
                ca = head[:, None] + d[:, None] * L[:, None]
            gap = np.linalg.norm(ca - cb, axis=-1) - R[None] - self.radius[:, k, None]
            worst = gap.argmin(1)
            pen = gap[np.arange(len(gap)), worst]
            bad = (pen < -1e-9) & act
            if not bad.any():
                break
            c = cb[np.arange(len(gap)), worst]
            need = R[worst] + self.radius[:, k]
            e = c - head
            D = np.linalg.norm(e, axis=-1)
            free = D > need + 1e-9                # a head already inside cannot be rotated free
            u = e / np.maximum(D, 1e-12)[:, None]
            tangent = np.sqrt(np.maximum(D**2 - need**2, 0))
            l = L[:, 0]
            cos_tip = np.clip((l**2 + D**2 - need**2) / np.maximum(2 * l * D, 1e-12), -1, 1)
            alpha = np.where(l >= tangent if self.segments else np.zeros(len(l), bool), np.arcsin(np.clip(need / np.maximum(D, 1e-12), 0, 1)), np.arccos(cos_tip))
            side = d - u * (d * u).sum(-1, keepdims=True)
            sn = np.linalg.norm(side, axis=-1, keepdims=True)
            alt = unit(cross(u, np.where(np.abs(u[:, :1]) < 0.9, [1.0, 0, 0], [0, 1.0, 0])))
            side = np.where(sn > 1e-9, side / np.maximum(sn, 1e-12), alt)
            alpha = alpha + 1e-6
            nd = u * np.cos(alpha)[:, None] + side * np.sin(alpha)[:, None]
            do = bad & free
            d = np.where(do[:, None], nd, d)
            self.hit[:, k] |= do
            self.hit_n[:, k] = np.where(do[:, None], unit(head + d * L - c), self.hit_n[:, k])
            if prev is not None:
                ab = B[worst] - A[worst]
                f = np.clip(((c - A[worst]) * ab).sum(-1) / np.maximum((ab * ab).sum(-1), 1e-18), 0, 1)[:, None]
                move = (A - prev[0])[worst] * (1 - f) + (B - prev[1])[worst] * f
                self.hit_v[:, k] = np.where(do[:, None], move, self.hit_v[:, k])
            if not do.any():
                break
        return d


def point_closest(p, a, b):
    ab = b - a
    t = np.clip(((p - a) * ab).sum(-1) / np.maximum((ab * ab).sum(-1), 1e-18), 0, 1)
    return a + ab * t[..., None]


def segment_closest(p, q, a, b):
    """Closest points between segments pq and ab (broadcasting). Degenerate segments are points."""
    d1, d2, r = q - p, b - a, p - a
    A, E = (d1 * d1).sum(-1), (d2 * d2).sum(-1)
    f, c, bb = (d2 * r).sum(-1), (d1 * r).sum(-1), (d1 * d2).sum(-1)
    den = A * E - bb * bb
    s = np.where(den > 1e-14, np.clip((bb * f - c * E) / np.where(den > 1e-14, den, 1), 0, 1), 0.0)
    t = np.where(E > 1e-14, (bb * s + f) / np.where(E > 1e-14, E, 1), 0.0)
    tc = np.clip(t, 0, 1)
    s = np.where((t != tc) | (E <= 1e-14), np.clip((bb * tc - c) / np.maximum(A, 1e-18), 0, 1), s)
    return p + d1 * s[..., None], a + d2 * tc[..., None]


# ---------------------------------------------------------------------------- configuration

def load_config(path):
    try:
        c = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise BadInput(f"no such config: {Path(path).name}") from None
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise BadInput(f"config is not valid JSON: {e}") from None
    return c


class Rig:
    """The chains, links and colliders of a config, resolved against a document."""

    def __init__(self, doc, cfg):
        self.doc, self.cfg = doc, cfg
        nodes, par = doc.get("nodes"), doc.parents()
        self.clip = doc.clip_index(cfg.get("clip"))
        if self.clip is None:
            raise BadInput(f"no clip named {cfg.get('clip')}")
        hz, fps = cfg.get("substep_hz", 480), cfg.get("fps", 30)
        if abs(hz / fps - round(hz / fps)) > 1e-9:
            raise BadInput(f"substep_hz {hz} must be a whole multiple of fps {fps}")
        self.hz, self.fps, self.every = hz, fps, int(round(hz / fps))
        if not cfg.get("chains"):
            raise BadInput("the config has no chains")

        def one(name):
            hit = doc.node_by_name(name)
            if len(hit) != 1:
                raise BadInput(f"{'no node' if not hit else 'more than one node'} named {name}")
            return hit[0]
        self.names, self.bones, P = [], [], []
        for ch in cfg["chains"]:
            p = {**CHAIN_DEFAULTS, **cfg.get("defaults", {}), **ch}
            if "bones" in ch:
                b = [one(n) for n in ch["bones"]]
            elif "root" in ch:
                b = [one(ch["root"])]
                while len(nodes[b[-1]].get("children", [])) == 1 and "mesh" not in nodes[nodes[b[-1]]["children"][0]]:
                    b.append(nodes[b[-1]]["children"][0])
            else:
                raise BadInput("a chain needs bones or root")
            for u, v in zip(b[:-1], b[1:]):
                if par.get(v) != u:
                    raise BadInput(f"{nodes[v]['name']} is not a child of {nodes[u]['name']}")
            if b[0] not in par:
                raise BadInput(f"chain root {nodes[b[0]]['name']} has no parent to follow")
            self.names.append(ch.get("name") or nodes[b[0]]["name"])
            self.bones.append(b)
            P.append(p)
        flat = [i for b in self.bones for i in b]
        if len(set(flat)) != len(flat):
            raise BadInput("a bone belongs to two chains: one owner per bone")
        W = doc.world()[0]
        sc = np.linalg.norm(W[flat, :3, :3], axis=1)
        if np.ptp(sc) > 1e-3 * sc.mean():
            raise BadInput("chain bones have non-uniform or differing scale, which rotations cannot bake")
        self.scale = float(sc.mean())
        C, N = len(self.bones), max(map(len, self.bones))
        z = lambda: np.zeros((C, N))
        L, act, ax = np.ones((C, N)), np.zeros((C, N), bool), np.tile([0, -1.0, 0], (C, N, 1))
        k, c, bd, dr, gs, lim, rad = z(), z(), z(), z(), np.ones((C, N)), np.full((C, N), np.inf), z()
        for i, (b, p) in enumerate(zip(self.bones, P)):
            for j, n in enumerate(b):
                if j + 1 < len(b):
                    off = doc.trs(b[j + 1])[0]
                else:
                    kid = [m for m in nodes[n].get("children", []) if "mesh" not in nodes[m]]
                    if p["tip_length"]:
                        base = doc.trs(b[j])[0]
                        off = unit(base) * p["tip_length"] if j else np.array([0, -p["tip_length"], 0.0])
                    elif kid:
                        off = doc.trs(kid[0])[0]
                    elif j:
                        off = doc.trs(b[j])[0]           # repeat the last segment
                    else:
                        raise BadInput(f"chain {self.names[i]} has one bone and no tip_length")
                ln = np.linalg.norm(off)
                if ln < 1e-6:
                    raise BadInput(f"bone {nodes[n]['name']} has no length")
                L[i, j], act[i, j], ax[i, j] = ln * self.scale, True, off / ln
                wn = 2 * math.pi * p["frequency_hz"] * p["falloff"] ** j
                k[i, j], c[i, j] = p.get("stiffness", wn * wn), p.get("damping", 2 * p["damping_ratio"] * wn)
                bd[i, j] = p["bend_damping"]
                dr[i, j], gs[i, j], rad[i, j] = p["drag"], p["gravity_scale"], p["radius"]
                if p["limit_deg"] is not None:
                    lim[i, j] = math.radians(p["limit_deg"])
        h = 1 / hz
        g = np.asarray(cfg.get("gravity", (0, -9.81, 0)), float)
        n_max = act.sum(1).max()
        I = np.zeros((C, N))                       # inertia of the straight chain past each joint, unit masses at the tails
        for j in range(N):
            reach = np.cumsum(np.where(act[:, j:], L[:, j:], 0), 1)
            I[:, j] = (np.where(act[:, j:], reach, 0) ** 2).sum(1)
        I = np.where(act, I, 1.0)
        ratio = np.where(act, I / L**2, 0)
        w = math.sqrt(float((k * ratio).max() * 4 + np.linalg.norm(g) / L[act].min() * 4 * n_max + max([ln.get("stiffness", 60.0) for ln in cfg.get("links", [])], default=0) * 4))
        dmp = float(bd.max()) * 4
        if w * h > 1.2 or dmp * h > 0.7:
            raise BadInput(f"unstable: the stiffest mode turns {w * h:.2f} rad and damps {dmp * h:.2f} per substep (limits 1.2 and 0.7); raise substep_hz or lower frequency or bend damping")
        links = []
        for ln in cfg.get("links", []):
            if ln["a"] not in self.names or ln["b"] not in self.names:
                raise BadInput(f"link names an unknown chain: {ln['a']} or {ln['b']}")
            links.append([self.names.index(ln["a"]), self.names.index(ln["b"]), ln.get("stiffness", 60.0), ln.get("damping", 1.0), None])
        self.solver = Solver(L, act, ax, k, c, dr, gs, lim, rad, g, bd, links, cfg.get("friction", 0.0), cfg.get("collide_segments", True), cfg.get("wind", (0, 0, 0)), cfg.get("collide_panels", True), I)
        self.parent = np.array([par[b[0]] for b in self.bones])
        self.act, self.N, self.C = act, N, C
        self.col = []
        for cd in cfg.get("colliders", []):
            if cd.get("type") not in ("sphere", "capsule"):
                raise BadInput(f"collider {cd.get('name')} must be a sphere or a capsule")
            n = one(cd["bone"])
            if n in flat:
                raise BadInput(f"collider {cd.get('name')} sits on a simulated bone")
            a = np.array(cd.get("center", cd.get("a", (0, 0, 0))), float)
            self.col.append((n, a, np.array(cd["b"], float) if cd["type"] == "capsule" else a, cd["radius"], cd.get("name", cd["bone"])))
        t0 = doc.get("animations")[self.clip]
        self.duration = max(float(np.max(doc.accessor(s["input"]))) for s in t0["samplers"])
        if self.duration <= 0:
            raise BadInput("the driver clip has no duration")

    def driver(self, times):
        """Anchor positions, anchor frames, local rest rotations and collider axes at the given times."""
        doc = self.doc
        W = doc.world(self.clip, times)
        T = len(times)
        Rw = W[:, :, :3, :3] / np.maximum(np.linalg.norm(W[:, :, :3, :3], axis=-2, keepdims=True), 1e-20)
        p0 = np.stack([W[:, b[0], :3, 3] for b in self.bones], 1)
        R0 = Rw[:, self.parent]
        qr = np.tile(np.eye(3), (T, self.C, self.N, 1, 1))
        an = doc.get("animations")[self.clip]
        animated = {c["target"]["node"]: c["sampler"] for c in an["channels"] if c["target"]["path"] == "rotation"}
        for i, b in enumerate(self.bones):
            for j, n in enumerate(b):
                if n in animated:
                    s = an["samplers"][animated[n]]
                    qr[:, i, j] = gl.quat_matrix(gl.sample(doc.accessor(s["input"]), doc.accessor(s["output"]), s.get("interpolation", "LINEAR"), times, True))
                else:
                    qr[:, i, j] = gl.quat_matrix(doc.trs(n)[1])
        if self.col:
            A = np.stack([np.einsum("tij,j->ti", W[:, n, :3, :3], a) + W[:, n, :3, 3] for n, a, _, _, _ in self.col], 1)
            B = np.stack([np.einsum("tij,j->ti", W[:, n, :3, :3], b) + W[:, n, :3, 3] for n, _, b, _, _ in self.col], 1)
            R = np.array([c[3] for c in self.col]) * self.scale
        else:
            A = B = R = None
        return p0, R0, qr, A, B, R

    def link_rest(self, x):
        for l in self.solver.links:
            l[4] = np.linalg.norm(x[l[1], 1:] - x[l[0], 1:], axis=-1, keepdims=True)
        self.solver.color_links()


# ---------------------------------------------------------------------------- simulation

def simulate(rig, hz=None, fps=None, until=None):
    """Run the chains over the clip. Returns times, local bone rotations (T, C, N, 4), points (T, C, N+1, 3), info."""
    cfg, s = rig.cfg, rig.solver
    hz, fps = hz or rig.hz, fps or rig.fps
    every = int(round(hz / fps))
    h = 1.0 / hz
    dur = rig.duration if until is None else min(until, rig.duration)
    n = int(math.floor(dur * hz + 1e-3))          # clip ends are float32
    times = np.arange(n + 1) / hz
    p0, R0, qr, A, B, R = rig.driver(times)
    col = lambda i: None if A is None else (A[i], B[i], R)
    rest_x = s.rest(*[v[0] for v in rig.driver(np.zeros(1))[:3]])
    rig.link_rest(rest_x)
    s.start(p0[0], R0[0], qr[0])
    info = {"substep_hz": hz, "fps": fps, "substeps": n}
    settle = int(round(cfg.get("settle_in_s", 1.0) * hz))
    # Hang at the first pose before the clip starts. If the clip starts already moving, hang in the moving frame:
    # the same thing as standing still in a head wind, then giving every point the starting velocity.
    v_start = (p0[1] - p0[0]).mean(0) / h if cfg.get("settle_moving", True) and n > 0 else np.zeros(3)
    wind = s.wind
    s.wind = wind - v_start
    for _ in range(settle):
        s.step(h, p0[0], R0[0], qr[0], col(0), None)
    s.wind = wind
    s.v, s.v_prev, s.v0_prev = s.v + v_start * s.active[..., None], s.v_prev + v_start * s.active[..., None], s.v0_prev + v_start
    info["start_velocity"] = [float(x) for x in v_start]
    if cfg.get("loop"):
        G = loop_transform(rig, p0, R0, qr)
        cycles, hist = cfg.get("warmup_cycles", 12), []
        for c in range(cycles):
            before = to_local(s.x, p0[0], R0[0])
            for i in range(1, n + 1):
                s.step(h, p0[i], R0[i], qr[i], col(i), col(i - 1))
            after = to_local(s.x, p0[n], R0[n])
            hist.append(float(np.abs(after - before).max()))
            shift_state(s, G)
            if hist[-1] < cfg.get("warmup_tolerance_m", 1e-4):
                break
        info["warmup_cycles"], info["warmup_change_m"] = len(hist), hist
    Q, X, T = [], [], []

    def record(i):
        _, Bf, _ = s.frames(s.x, R0[i], qr[i])
        par = np.concatenate([R0[i][:, None], Bf[:, :-1]], 1)
        Q.append(gl.matrix_quat(np.swapaxes(par, -1, -2) @ Bf))
        X.append(s.x.copy())
        T.append(times[i])
    record(0)
    for i in range(1, n + 1):
        s.step(h, p0[i], R0[i], qr[i], col(i), col(i - 1))
        if i % every == 0:
            record(i)
    Q = np.array(Q)
    for i in range(1, len(Q)):                                       # neighboring keys in one hemisphere
        Q[i] = np.where((Q[i] * Q[i - 1]).sum(-1, keepdims=True) < 0, -Q[i], Q[i])
    return np.array(T), Q, np.array(X), info


def to_local(x, p0, R0):
    return np.einsum("cji,cnj->cni", R0, x - p0[:, None])


def loop_transform(rig, p0, R0, qr):
    """The rigid motion carrying the driver's last pose back to its first. Refuses drivers that do not repeat."""
    G = R0[0] @ np.swapaxes(R0[-1], -1, -2)
    if np.abs(G - G[0]).max() > 5e-3 or np.abs(qr[0] - qr[-1]).max() > 5e-3:
        raise BadInput("loop was asked for, but the driver clip does not end in its first pose")
    t = p0[0] - mv(G, p0[-1])
    if np.abs(t - t[0]).max() > 5e-3 or abs(G[0][1, 1] - 1) > 1e-4:
        raise BadInput("loop was asked for, but the driver clip does not end in its first pose (or tips the up axis)")
    return G[0], t.mean(0)


def shift_state(s, G):
    R, t = G
    s.x = s.x @ R.T + t
    s.v, s.v_prev, s.v0_prev = s.v @ R.T, s.v_prev @ R.T, s.v0_prev @ R.T
    s.x0 = s.x0 @ R.T + t
    s.R0 = R @ s.R0


def bake(src, cfg, out=None, hz=None, fps=None):
    doc = gl.Gltf.load(src)
    rig = Rig(doc, cfg)
    t, Q, X, info = simulate(rig, hz, fps)
    if cfg.get("loop"):
        info["loop_end_residual_deg"] = float(gl.quat_angle(Q[0], Q[-1])[rig.act].max())
    doc.single_buffer()
    an = doc.js["animations"][rig.clip]
    name = cfg.get("out_clip", f"{cfg['clip']}__spring")
    chain_nodes = {n for b in rig.bones for n in b}
    new = {"name": name, "samplers": [], "channels": []}
    replaced = 0
    for c in an["channels"]:
        if c["target"].get("node") in chain_nodes:
            replaced += 1
            continue
        new["samplers"].append(dict(an["samplers"][c["sampler"]]))
        new["channels"].append({"sampler": len(new["samplers"]) - 1, "target": dict(c["target"])})
    ti = doc.add_accessor(t, "SCALAR", minmax=True)
    for i, b in enumerate(rig.bones):
        for j, n in enumerate(b):
            new["samplers"].append({"input": ti, "output": doc.add_accessor(Q[:, i, j], "VEC4"), "interpolation": "LINEAR"})
            new["channels"].append({"sampler": len(new["samplers"]) - 1, "target": {"node": n, "path": "rotation"}})
    doc.js["animations"] = [a for a in doc.js["animations"] if a.get("name") != name] + [new]
    info.update(out_clip=name, chains=len(rig.bones), bones=int(rig.act.sum()), keys=len(t), channels_replaced=replaced, duration_s=float(t[-1]))
    if t[-1] < rig.duration - 1e-6:
        info["note"] = f"the clip lasts {rig.duration:.4f} s; the last whole frame is at {t[-1]:.4f} s"
    data = doc.glb()
    info["sha256"] = hashlib.sha256(data).hexdigest()
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_bytes(data)
    return doc, rig, t, Q, X, info


# ---------------------------------------------------------------------------- measurement of a baked file

def tip_offset(doc, rig, i):
    b = rig.bones[i]
    return rig.solver.axes[i, len(b) - 1] * rig.solver.L[i, len(b) - 1] / rig.scale


def chain_points(doc, rig, W):
    """World points of each chain from node matrices: heads plus the virtual tip. [(T, n+1, 3)]"""
    out = []
    for i, b in enumerate(rig.bones):
        P = [W[:, n, :3, 3] for n in b]
        P.append(np.einsum("tij,j->ti", W[:, b[-1], :3, :3], tip_offset(doc, rig, i)) + W[:, b[-1], :3, 3])
        out.append(np.stack(P, 1))
    return out


def highpass(x, fs, fc):
    from scipy.signal import butter, sosfiltfilt
    if len(x) < 24 or fc >= fs / 2:
        return None
    return sosfiltfilt(butter(4, fc / (fs / 2), "high", output="sos"), x, axis=0)


def settle_stats(e, t, stop, frac):
    """Overshoot ratio and settle time of a deviation series e (T, 3) after a stop.

    The reference is the mean of the last 10 percent. Overshoot is the farthest swing to the far side of the reference,
    over the first peak. Not settled if the last 10 percent still moves more than the tolerance."""
    tail = t >= t[-1] - 0.1 * (t[-1] - stop)
    ref = e[tail].mean(0)
    d = e - ref
    sel = t >= stop
    dd, tt = d[sel], t[sel]
    if len(dd) < 4:
        return None
    mag = np.linalg.norm(dd, axis=1)
    pk = int(mag.argmax())
    if mag[pk] < 1e-5:
        return {"peak_m": float(mag[pk]), "overshoot": 0.0, "settle_s": 0.0, "settled": True}
    u = dd[pk] / mag[pk]
    after = dd[pk:] @ u
    over = float(max(0.0, -after.min()) / mag[pk])
    tol = frac * mag[pk]
    out = np.nonzero(mag > tol)[0]
    settled = bool(np.linalg.norm(d[tail], axis=1).max() <= tol)
    return {"peak_m": float(mag[pk]), "peak_at_s": float(tt[pk] - stop), "overshoot": over, "settle_s": float(tt[min(out[-1] + 1, len(tt) - 1)] - stop) if len(out) else 0.0, "settled": settled}


def find_stop(W, rig):
    """Last time the anchors are still moving, if they move fast first and then stay put."""
    p = W["p0"]
    R = W["R0"]
    t = W["t"]
    sp = np.linalg.norm(np.diff(p, axis=0), axis=2).max(1) / np.diff(t)
    ang = np.degrees(np.arccos(np.clip((np.einsum("tcij,tcij->tc", R[1:], R[:-1]) - 1) / 2, -1, 1))).max(1) / np.diff(t)
    moving = (sp > 0.02 + 0.02 * sp.max()) | (ang > 2 + 0.02 * ang.max())
    if not moving.any() or moving[-1]:
        return None
    return float(t[np.nonzero(moving)[0][-1] + 1])


def verify(path, cfg, source=None, rates=False):
    """Measure the baked clip. Returns a report with one row per check."""
    doc = gl.Gltf.load(path)
    name = cfg.get("out_clip", f"{cfg.get('clip')}__spring")
    ci = doc.clip_index(name)
    if ci is None:
        raise BadInput(f"{Path(path).name} has no clip named {name}")
    rig = Rig(doc, cfg)
    lim = {**MEASURE_DEFAULTS, **cfg.get("measure", {})}
    nodes = doc.get("nodes")
    an = doc.get("animations")[ci]
    rows, m = [], {}

    def add(check, verdict, measured=None, target=None, note=None):
        rows.append({"check": check, "verdict": verdict, "measured": measured, "target": target, **({"note": note} if note else {})})

    # one owner per bone: exactly one rotation channel, nothing else
    own = {}
    for c in an["channels"]:
        own.setdefault(c["target"].get("node"), []).append(c["target"]["path"])
    bad = [nodes[n]["name"] for b in rig.bones for n in b if own.get(n) != ["rotation"]]
    add("channels", "FAIL" if bad else "PASS", bad, [], "each chain bone has one rotation channel and no translation or scale")
    key_t = [doc.accessor(an["samplers"][c["sampler"]]["input"]) for c in an["channels"] if c["target"].get("node") in {n for b in rig.bones for n in b}]
    if not key_t:
        raise BadInput("the baked clip drives no chain bone")
    tk = key_t[0]
    fps = (len(tk) - 1) / (tk[-1] - tk[0]) if len(tk) > 1 else 0
    grid = bool(len(tk) > 1 and np.abs(tk - np.round(tk * fps) / fps).max() < 1e-4 and all(len(k) == len(tk) and np.allclose(k, tk) for k in key_t))
    add("sampling", "PASS" if grid and abs(fps - rig.fps) < 0.01 else "FAIL", round(float(fps), 4), rig.fps, "uniform keys at the configured rate, shared by all chain bones")
    quats = np.stack([doc.accessor(an["samplers"][c["sampler"]]["output"]) for c in an["channels"] if c["target"].get("node") in {n for b in rig.bones for n in b} and c["target"]["path"] == "rotation"])
    norm = float(np.abs(np.linalg.norm(quats, axis=-1) - 1).max())
    add("finite_unit_rotations", "PASS" if np.isfinite(quats).all() and norm < 1e-3 else "FAIL", norm if np.isfinite(norm) else None, 1e-3)
    if not np.isfinite(quats).all():
        return finish(rows, m, path)
    n_fine = 4
    tf = np.linspace(tk[0], tk[-1], (len(tk) - 1) * n_fine + 1)
    W = doc.world(ci, tf)
    key = np.arange(0, len(tf), n_fine)
    pts = chain_points(doc, rig, W)
    rest = chain_points(doc, rig, doc.world())

    # bone lengths, from node positions
    drift = max(float(np.abs(np.linalg.norm(np.diff(p, axis=1), axis=2) / np.linalg.norm(np.diff(r, axis=1), axis=2) - 1).max()) for p, r in zip(pts, rest))
    add("bone_length_drift", "PASS" if drift <= lim["length_drift_max"] else "FAIL", drift, lim["length_drift_max"], "largest relative change, at and between keys")

    # penetration of bone capsules, at keys and between
    if rig.col:
        worst = (np.inf, None, None, None)
        per = {}
        for ci_, (n, a, b, rad, cname) in enumerate(rig.col):
            A = np.einsum("tij,j->ti", W[:, n, :3, :3], a) + W[:, n, :3, 3]
            Bp = np.einsum("tij,j->ti", W[:, n, :3, :3], b) + W[:, n, :3, 3]
            for i, p in enumerate(pts):
                r = rig.solver.radius[i, : p.shape[1] - 1]
                ca, cb = segment_closest(p[:, :-1], p[:, 1:], A[:, None], Bp[:, None])
                gap = np.linalg.norm(ca - cb, axis=-1) - rad * rig.scale - r[None]
                per[cname] = min(per.get(cname, np.inf), float(gap.min()))
                if gap.min() < worst[0]:
                    ti, bi = np.unravel_index(gap.argmin(), gap.shape)
                    worst = (float(gap.min()), cname, f"{rig.names[i]} bone {bi}", float(tf[ti]))
        inside = {}
        for n, a, b, rad, cname in rig.col:
            A = np.einsum("tij,j->ti", W[:, n, :3, :3], a) + W[:, n, :3, 3]
            Bp = np.einsum("tij,j->ti", W[:, n, :3, :3], b) + W[:, n, :3, 3]
            for i, p in enumerate(pts):
                g0 = float((np.linalg.norm(p[:, 0] - point_closest(p[:, 0], A, Bp), axis=1) - rad * rig.scale - rig.solver.radius[i, 0]).min())
                if g0 < 0:
                    inside[f"{rig.names[i]} in {cname}"] = -g0
        add("anchors_outside_colliders", "FAIL" if inside else "PASS", {k: v for k, v in sorted(inside.items())}, {}, "a fixed chain root inside a collider cannot be pushed out")
        depth = max(0.0, -worst[0])
        m["penetration"] = {"max_depth_m": depth, "where": worst[1:], "clearance_by_collider_m": per}
        add("collider_penetration", "PASS" if depth <= lim["penetration_max_m"] else "FAIL", depth, lim["penetration_max_m"], f"deepest: {worst[2]} in {worst[1]} at {worst[3]:.3f} s" if depth > 0 else "bone capsules, keys and between keys")
    else:
        add("collider_penetration", "N/A", None, lim["penetration_max_m"], "no colliders")
    if lim["mesh"]:
        depth = mesh_depth(doc, rig, W, lim["mesh"])
        depth["driver_clip_max_m"] = mesh_depth(doc, rig, doc.world(rig.clip, tf), lim["mesh"])["max_m"]
        m["mesh_penetration"] = depth
        t_ = lim["mesh_penetration_max_m"]
        add("mesh_penetration", "N/A" if t_ is None else "PASS" if depth["max_m"] <= t_ else "FAIL", depth, t_, "skinned vertices the chains carry, inside the bare colliders; driver_clip is the same without secondary motion")

    # cone limits
    if np.isfinite(rig.solver.limit).any():
        exc = 0.0
        for i, b in enumerate(rig.bones):
            for j, n in enumerate(b):
                if not np.isfinite(rig.solver.limit[i, j]):
                    continue
                ax = rig.solver.axes[i, j]
                pn = doc.parents()[n]
                Rp = W[:, pn, :3, :3]
                Rn = W[:, n, :3, :3]
                ref = np.einsum("tij,j->ti", Rp @ gl.quat_matrix(doc.trs(n)[1]), ax)
                cur = np.einsum("tij,j->ti", Rn, ax)
                ang = np.degrees(np.arctan2(np.linalg.norm(np.cross(ref, cur), axis=1), (ref * cur).sum(1)))
                exc = max(exc, float(ang.max() - math.degrees(rig.solver.limit[i, j])))
        add("cone_limits", "PASS" if exc <= lim["limit_excess_max_deg"] else "FAIL", max(exc, 0.0), lim["limit_excess_max_deg"], "degrees past the limit; collisions may win over limits")
    else:
        add("cone_limits", "N/A", None, None, "no limits set")

    # motion in the anchor frame
    Rw = W[:, rig.parent, :3, :3] / rig.scale
    p0 = np.stack([p[:, 0] for p in pts], 1)
    loc = [np.einsum("tji,tj->ti", Rw[:, i], p[:, -1] - p[:, 0]) for i, p in enumerate(pts)]
    jr, frac = 0.0, 0.0
    for i, x in enumerate(loc):
        hp = highpass(x[key], fps, min(lim["jitter_hz"], 0.45 * fps))
        if hp is None:
            jr = None
            break
        edge = max(2, len(hp) // 20)
        rms = float(np.sqrt((hp[edge:-edge] ** 2).sum(1).mean()))
        tot = float(((x[key] - x[key].mean(0)) ** 2).sum(1).mean())
        if rms > jr:
            jr, frac = rms, (rms**2 / tot if tot > 0 else 0.0)
    m["jitter"] = {"rms_m": jr, "energy_fraction": frac, "above_hz": lim["jitter_hz"]}
    add("jitter", "UNKNOWN" if jr is None else "PASS" if jr <= lim["jitter_rms_max_m"] else "FAIL", jr, lim["jitter_rms_max_m"], f"worst chain tip, RMS above {lim['jitter_hz']} Hz, in the anchor frame")
    mot = max(float(np.linalg.norm(x - x[0], axis=1).max()) for x in loc)
    m["tip_travel_m"] = mot
    add("moves", "PASS" if mot > 1e-3 else "FAIL", mot, 1e-3, "the chains do move relative to their anchors")

    # settling after a stop
    stop = lim["stop_time_s"]
    if stop is None and not cfg.get("loop"):
        stop = find_stop({"p0": p0[key], "R0": Rw[key], "t": tk}, rig)
    if stop is None:
        add("settle_time", "N/A" if lim["settle_max_s"] is None else "UNKNOWN", None, lim["settle_max_s"], "the driver does not come to a stop inside the clip")
        add("overshoot", "N/A" if lim["overshoot_max"] is None else "UNKNOWN", None, lim["overshoot_max"])
    else:
        st = {rig.names[i]: settle_stats(x, tf, stop, lim["settle_fraction"]) for i, x in enumerate(loc)}
        m["settle"] = {"stop_s": stop, "chains": st}
        good = [s for s in st.values() if s]
        ok_s = bool(good) and all(s["settled"] for s in good)
        ws = max((s["settle_s"] for s in good), default=None)
        wo = max((s["overshoot"] for s in good), default=None)
        add("settle_time", "UNKNOWN" if not good else "FAIL" if not ok_s else "N/A" if lim["settle_max_s"] is None else "PASS" if ws <= lim["settle_max_s"] else "FAIL", ws if ok_s else None, lim["settle_max_s"],
            f"after the stop at {stop:.3f} s, to {lim['settle_fraction'] * 100:.0f} percent of the peak" if ok_s else "still moving when the clip ends")
        add("overshoot", "UNKNOWN" if wo is None else "N/A" if lim["overshoot_max"] is None else "PASS" if wo <= lim["overshoot_max"] else "FAIL", wo, lim["overshoot_max"], "swing past the resting place, over the first peak")

    # side links: how far neighboring chains spread or bunch
    if rig.solver.links:
        lo, hi = np.inf, 0.0
        for a, b, *_ in rig.solver.links:
            k = min(pts[a].shape[1], pts[b].shape[1])
            d = np.linalg.norm(pts[a][:, 1:k] - pts[b][:, 1:k], axis=2) / np.linalg.norm(rest[a][:, 1:k] - rest[b][:, 1:k], axis=2)
            lo, hi = min(lo, float(d.min())), max(hi, float(d.max()))
        m["seam"] = {"min_ratio": lo, "max_ratio": hi}
        add("seam_spread", "PASS" if hi <= lim["seam_ratio_max"] else "FAIL", hi, lim["seam_ratio_max"], f"distance between linked chains over rest; smallest {lo:.3f}")

    # loop closure
    if cfg.get("loop"):
        first, last = quats[:, 0], quats[:, -1]
        cl = float(gl.quat_angle(first, last).max())
        va, vb = gl.quat_angle(quats[:, 1], first), gl.quat_angle(last, quats[:, -2])
        # rate across the seam: compare the steps on both sides as rotation vectors
        ra, rb = rotvec(first, quats[:, 1]) * fps, rotvec(quats[:, -2], last) * fps
        dv = float(np.degrees(np.linalg.norm(ra - rb, axis=1)).max())
        mid = float(np.degrees(np.linalg.norm(np.diff(np.stack([rotvec(quats[:, k], quats[:, k + 1]) for k in range(quats.shape[1] - 1)]), axis=0) * fps, axis=2)).max())
        m["loop"] = {"pose_deg": cl, "rate_jump_deg_s": dv, "largest_rate_change_inside_deg_s": mid}
        add("loop_closure", "PASS" if cl <= lim["loop_max_deg"] and dv <= max(lim["loop_rate_max_deg_s"], mid) else "FAIL", {"pose_deg": cl, "rate_jump_deg_s": dv}, {"pose_deg": lim["loop_max_deg"], "rate_jump_deg_s": lim["loop_rate_max_deg_s"]}, "first key against last, and the turn rate across the seam")
    else:
        add("loop_closure", "N/A", None, None, "loop not requested")

    # re-simulation
    if source:
        sdoc = gl.Gltf.load(source)
        srig = Rig(sdoc, cfg)
        t2, Q2, _, _ = simulate(srig)
        base = []
        for i, b in enumerate(rig.bones):
            for j, n in enumerate(b):
                c = next(c for c in an["channels"] if c["target"].get("node") == n and c["target"]["path"] == "rotation")
                s = an["samplers"][c["sampler"]]
                base.append((i, j, doc.accessor(s["input"]), doc.accessor(s["output"])))
        rng = np.random.default_rng(7)
        order = rng.permutation(len(t2))                             # seek in random order
        err = 0.0
        for k in order:
            for i, j, ts, vs in base:
                q = gl.sample(ts, vs, "LINEAR", [t2[k]], True)[0]
                err = max(err, float(gl.quat_angle(q, Q2[k, i, j])))
        m["seek"] = {"max_deg": err, "seeks": len(t2), "order": "random permutation, seed 7"}
        add("seek_determinism", "PASS" if err <= lim["seek_max_deg"] and len(t2) == len(tk) else "FAIL", err, lim["seek_max_deg"], "baked clip sought in random order against a fresh simulation from the start")
        if rates:
            m["rates"] = rate_study(source, cfg)
            rs = m["rates"]
            add("frame_rate_independence", "PASS" if rs["shared_max_deg"] <= lim["rate_shared_max_deg"] else "FAIL", rs["shared_max_deg"], lim["rate_shared_max_deg"], "bakes at 30, 60 and 120 fps from one substep rate, at the times they share")
            p = rs["between_keys_vs_120fps"]["30"]["p99_deg"]
            add("key_rate_is_enough", "PASS" if p <= lim["rate_between_p99_deg"] else "FAIL", p, lim["rate_between_p99_deg"], "interpolation error of the 30 fps clip between its keys, 99th percentile against 120 fps")
    else:
        add("seek_determinism", "UNKNOWN", None, lim["seek_max_deg"], "pass --source to re-simulate")
    return finish(rows, m, path)


def rotvec(a, b):
    """Rotation vectors (radians) taking quaternions a to b."""
    q = gl.quat_mul(b, a * np.array([-1, -1, -1, 1.0]))
    q = np.where(q[..., 3:4] < 0, -q, q)
    s = np.linalg.norm(q[..., :3], axis=-1, keepdims=True)
    return np.where(s > 1e-12, q[..., :3] / np.maximum(s, 1e-12) * 2 * np.arctan2(s, q[..., 3:4]), 2 * q[..., :3])


def rate_study(source, cfg, hz_for=None):
    """Bake at 30, 60 and 120 fps. hz_for maps fps to a substep rate (the default keeps the configured one)."""
    out = {}
    for fps in (30, 60, 120):
        rig = Rig(gl.Gltf.load(source), {**cfg, "fps": fps, "substep_hz": hz_for(fps) if hz_for else cfg.get("substep_hz", 480)})
        t, Q, _, _ = simulate(rig)
        out[fps] = (t, Q, rig.act)
    act = out[30][2]
    t120, Q120, _ = out[120]
    shared = 0.0
    for fps in (30, 60):
        t, Q, _ = out[fps]
        step = 120 // fps
        n = min(len(t), len(Q120[::step]))
        shared = max(shared, float(gl.quat_angle(Q[:n], Q120[::step][:n])[:, act].max()))
    between = {}
    for fps in (30, 60):
        t, Q, _ = out[fps]
        u = np.clip(t120 * fps, 0, len(t) - 1)
        k = np.minimum(u.astype(int), len(t) - 2)
        e = gl.quat_angle(gl.slerp(Q[k], Q[k + 1], (u - k)[:, None, None, None]), Q120)[:, act]
        between[str(fps)] = {"max_deg": float(e.max()), "p99_deg": float(np.quantile(e, 0.99))}
    return {"shared_max_deg": shared, "between_keys_vs_120fps": between, "keys": {str(f): len(out[f][0]) for f in out}}


def mesh_depth(doc, rig, W, mesh):
    """How deep skinned vertices of a mesh sit inside the collider shapes (without bone radii)."""
    worst, inside = 0.0, 0
    for ni, n in enumerate(doc.get("nodes")):
        if "mesh" not in n or doc.get("meshes")[n["mesh"]].get("name") != mesh:
            continue
        for pr in doc.get("meshes")[n["mesh"]]["primitives"]:
            inf = doc.influences(pr)
            jn = np.array(doc.get("skins")[n["skin"]]["joints"])
            chain = np.isin(jn, [x for b in rig.bones for x in b])
            carried = (inf[1] * chain[inf[0]]).sum(1) >= 0.5
            for ti in range(0, len(W), 4):
                P = doc.deformed(ni, pr, W[ti: ti + 1])[0][carried]
                deep = np.zeros(len(P))
                for c, a, b, rad, _ in rig.col:
                    A = W[ti, c, :3, :3] @ a + W[ti, c, :3, 3]
                    B = W[ti, c, :3, :3] @ b + W[ti, c, :3, 3]
                    deep = np.maximum(deep, rad * rig.scale - np.linalg.norm(P - point_closest(P, A[None], B[None]), axis=1))
                inside = max(inside, int((deep > 1e-4).sum()))
                worst = max(worst, float(deep.max()))
    return {"max_m": worst, "max_vertices_inside": inside}


def finish(rows, m, path):
    v = [r["verdict"] for r in rows]
    return {"tool": "springbake verify", "version": VERSION, "file": Path(path).name, "checks": rows, "measured": m,
            "verdict": "FAIL" if "FAIL" in v else "NEEDS_REVIEW" if "UNKNOWN" in v else "PASS"}


EXIT = {"PASS": 0, "FAIL": 1, "NEEDS_REVIEW": 2}


# ---------------------------------------------------------------------------- closed form

def pendulum(hz=480, theta0_deg=2.0, length=0.4, stiffness=6.0, damping=1.2, gravity=9.81, seconds=6.0):
    """One bone released from a small angle, against the closed-form damped pendulum."""
    s = Solver(np.array([[length]]), np.ones((1, 1), bool), np.array([[[0, -1.0, 0]]]), np.array([[stiffness]]), np.array([[damping]]), np.zeros((1, 1)), np.ones((1, 1)), np.full((1, 1), np.inf), np.zeros((1, 1)), (0, -gravity, 0))
    th0 = math.radians(theta0_deg)
    p0, R0, qr = np.zeros((1, 3)), np.eye(3)[None], np.eye(3)[None, None]
    s.start(p0, R0, qr)
    s.x[0, 1] = [length * math.sin(th0), -length * math.cos(th0), 0]
    # the Verlet velocity lives half a step back: start it there so the first step matches rest at t = 0
    w0 = math.sqrt(gravity / length + stiffness)
    h = 1 / hz
    s.v[0, 0] = 0
    a0 = s.forces(s.x, s.v, np.zeros((1, 3)), R0, np.zeros((1, 3)), qr)
    d = unit(s.x[:, 1:] - s.x[:, :-1])
    a0 = a0 - d * (a0 * d).sum(-1, keepdims=True)
    s.v, s.v_prev = -a0 * h / 2, -a0 * h * 1.5
    n = int(seconds * hz)
    th = np.empty(n + 1)
    th[0] = th0
    for i in range(1, n + 1):
        s.step(h, p0, R0, qr, None, None)
        th[i] = math.atan2(s.x[0, 1, 0], -s.x[0, 1, 1])
    t = np.arange(n + 1) * h
    wd = math.sqrt(w0**2 - damping**2 / 4)
    exact = th0 * np.exp(-damping * t / 2) * (np.cos(wd * t) + damping / (2 * wd) * np.sin(wd * t))
    return t, th, exact


# ---------------------------------------------------------------------------- pictures

def strip(doc, clip_names, times, dst, rig=None, size=(250, 400), labels=None, yaw=118, root="root", background=(0.40, 0.43, 0.46)):
    """One row per clip, one column per time. The camera follows the root, so the cloak is what moves."""
    import softras as sr
    from PIL import Image, ImageDraw
    from sheet import font
    W0 = doc.world()
    cam0 = None
    rows = []
    cache = {}
    ri = doc.node_by_name(root)
    for name in clip_names:
        ci = doc.clip_index(name)
        ims = []
        for t in times:
            W = doc.world(ci, [t])
            off = W[0, ri[0], :3, 3] - W0[0, ri[0], :3, 3] if ri else np.zeros(3)
            draws = sr.draws_from(doc, worlds=W, cache=cache)
            for d in draws:
                d["P"] = d["P"] - off * [1, 0, 1]
            if cam0 is None:
                cam0 = sr.camera(np.array([0, 1.0, 0]) + 5.1 * np.array([math.sin(math.radians(yaw)), 0.10, math.cos(math.radians(yaw))]), (0, 0.93, 0), 23)
            ims.append(sr.render(draws, cam0, size[0], size[1], ss=2, background=background))
        rows.append(np.hstack(ims))
    img = Image.fromarray(np.vstack(rows))
    dr = ImageDraw.Draw(img)
    for r, name in enumerate(clip_names):
        dr.text((10, r * size[1] + 8), (labels or {}).get(name, name), font=font(16, True), fill=(250, 250, 250))
        for c, t in enumerate(times):
            dr.text((c * size[0] + size[0] - 10, (r + 1) * size[1] - 26), f"{t:.2f} s", font=font(14), fill=(235, 238, 242), anchor="ra")
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    img.save(dst, optimize=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (bool, np.bool_)):
        return bool(o)
    if isinstance(o, (float, np.floating)):
        return float(f"{float(o):.6g}") if math.isfinite(o) else None
    if isinstance(o, np.integer):
        return int(o)
    return o


def show(rep):
    print(f"{rep['file']}: {rep['verdict']}")
    for r in rep["checks"]:
        print(f"  {r['verdict']:7} {r['check']:26} {str(clean(r['measured'])):42} target {r['target']}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("bake")
    b.add_argument("src")
    b.add_argument("--config", required=True)
    b.add_argument("--out", required=True)
    b.add_argument("--report")
    b.add_argument("--strip")
    v = sub.add_parser("verify")
    v.add_argument("src")
    v.add_argument("--config", required=True)
    v.add_argument("--source")
    v.add_argument("--rates", action="store_true")
    v.add_argument("--report")
    p = sub.add_parser("pendulum")
    p.add_argument("--hz", type=int, default=480)
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 3 if e.code else 0
    try:
        if a.cmd == "pendulum":
            t, th, ex = pendulum(a.hz)
            err = float(np.abs(th - ex).max() / abs(ex[0]))
            print(f"substep {a.hz} Hz: largest error {err * 100:.3f} percent of the release angle over {t[-1]:.0f} s")
            return 0 if err < 0.02 else 1
        cfg = load_config(a.config)
        if a.cmd == "bake":
            if Path(a.out).resolve() == Path(a.src).resolve():
                raise BadInput("the output would overwrite the source")
            doc, rig, t, Q, X, info = bake(a.src, cfg, a.out)
            rep = verify(a.out, cfg, a.src)
            rep["bake"] = info
            if a.strip:
                strip(gl.Gltf.load(a.out), [cfg["clip"], info["out_clip"]], np.linspace(0, t[-1], 6), a.strip)
        else:
            rep = verify(a.src, cfg, a.source, a.rates)
        show(rep)
        if a.report:
            Path(a.report).parent.mkdir(parents=True, exist_ok=True)
            Path(a.report).write_text(json.dumps(clean(rep), indent=1, allow_nan=False) + "\n", encoding="utf-8")
        return EXIT[rep["verdict"]]
    except (BadInput, gl.GltfError, KeyError, TypeError) as e:
        print(f"bad input: {e if isinstance(e, (BadInput, gl.GltfError)) else type(e).__name__ + ' ' + str(e)}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())

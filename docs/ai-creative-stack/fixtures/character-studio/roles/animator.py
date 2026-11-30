"""Animator: lift-off, hover loop and landing, baked to the export skeleton, with event markers and a root-motion contract.

  blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python roles/animator.py

Reads handoff/rigger/. Writes only handoff/animator/. Curves below are in plain character axes:
p (pitch, + leans forward), r (roll about the facing axis), w (yaw), in degrees; x out, y back, z up in meters.
Left-side values are mirrored to the right. The authoring rig's constraints are evaluated by Blender and baked, so
the delivered actions are plain bone transforms.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Euler, Matrix, Quaternion, Vector  # noqa: E402

from lib.common import HANDOFF, bible, r, read_json, rel, sha256, write_json  # noqa: E402

SRC, OUT = HANDOFF / "rigger", HANDOFF / "animator"
FPS = bible()["frame_rate"]["num"] / bible()["frame_rate"]["den"]
HOVER_H = 2.40
N_LIFT, N_HOVER, N_LAND = 72, 96, 72
TAU = math.tau
W = TAU / N_HOVER

# ------------------------------------------------------------------ curves


class Curve:
    """Monotone cubic through keys, with optional end slopes. A key given as (f, v, 'c') is a corner."""

    def __init__(self, keys, m0=0.0, m1=0.0):
        self.f = [k[0] for k in keys]
        self.v = [k[1] for k in keys]
        corner = [len(k) > 2 for k in keys]
        n = len(keys)
        d = [(self.v[i + 1] - self.v[i]) / (self.f[i + 1] - self.f[i]) for i in range(n - 1)]
        self.mo, self.mi = [0.0] * n, [0.0] * n  # outgoing and incoming slopes
        for i in range(n):
            if i == 0:
                m = m0
            elif i == n - 1:
                m = m1
            elif corner[i]:
                self.mi[i], self.mo[i] = d[i - 1] * 1.15, d[i]
                continue
            elif d[i - 1] * d[i] <= 0:
                m = 0.0
            else:
                h0, h1 = self.f[i] - self.f[i - 1], self.f[i + 1] - self.f[i]
                w0, w1 = 2 * h1 + h0, h1 + 2 * h0
                m = (w0 + w1) / (w0 / d[i - 1] + w1 / d[i])
            self.mi[i] = self.mo[i] = m

    def __call__(self, f):
        if f <= self.f[0]:
            return self.v[0]
        if f >= self.f[-1]:
            return self.v[-1]
        i = max(k for k in range(len(self.f)) if self.f[k] <= f)
        h = self.f[i + 1] - self.f[i]
        t = (f - self.f[i]) / h
        a, b = self.mo[i] * h, self.mi[i + 1] * h
        return ((2 * t ** 3 - 3 * t ** 2 + 1) * self.v[i] + (t ** 3 - 2 * t ** 2 + t) * a
                + (-2 * t ** 3 + 3 * t ** 2) * self.v[i + 1] + (t ** 3 - t ** 2) * b)


# Grounded pose shared by the first frame of lift-off and the last frame of landing.
IDLE = {"root.z": 0, "hips.x": 0, "hips.y": 0, "hips.z": -0.012, "hips.p": 0, "hips.r": 0, "hips.w": 0, "spine.p": 2, "spine.r": 0, "chest.p": 2, "chest.r": 0, "chest.w": 0,
        "neck.p": 0, "head.p": -2, "head.r": 0, "head.w": 0, "lid": 16, "clav.r": 2, "clav_R.r": 2, "arm.p": 4, "arm.r": 15, "arm_R.p": 4, "arm_R.r": 15, "arm.w": 0, "arm_R.w": 0,
        "fore.p": -14, "fore_R.p": -16, "fore.w": 0, "hand.p": 0, "hand.r": 4, "hand_R.r": 4, "fing.r": 16, "fing_R.r": 18,
        "ft.x": 0, "ft.y": 0, "ft.z": 0, "ft.p": 0, "ft_R.x": 0, "ft_R.y": 0, "ft_R.z": 0, "ft_R.p": 0,
        "yu": 62, "yl": 55, "gp": 0, "gr": 0, "gw": 0}


def bump(f, a, b, c, d):
    """0 to 1 to 0, smooth, rising a..b and falling c..d."""
    s = lambda t: t * t * (3 - 2 * t)
    if f <= a or f >= d:
        return 0.0
    if f < b:
        return s((f - a) / (b - a))
    if f <= c:
        return 1.0
    return s((d - f) / (d - c))


def _h(base, *terms):
    return lambda f: base + sum(a * math.sin(k * W * f + ph) for a, k, ph in terms)


HOVER = {
    "root.z": lambda f: HOVER_H + 0.030 * (1 - math.cos(2 * W * f)) + 0.014 * (1 - math.cos(W * f)),
    "hips.x": _h(0, (0.032, 1, 0)), "hips.y": _h(0, (0.010, 2, 1.2)), "hips.z": _h(0), "hips.p": _h(6, (2.2, 2, 1.0)), "hips.r": _h(0, (-3.2, 1, 0.3)), "hips.w": _h(0, (2.5, 1, 1.4)),
    "spine.p": _h(4, (1.6, 2, 0.4)), "spine.r": _h(0, (1.5, 1, -0.1)), "chest.p": _h(-4, (2.0, 2, -0.2)), "chest.r": _h(0, (1.8, 1, -0.5)), "chest.w": _h(0, (2.0, 1, 1.0)),
    "neck.p": _h(-2, (0.8, 2, 0.1)), "head.p": _h(-3, (-2.4, 2, 0.5)), "head.r": _h(0, (2.2, 1, -0.6)), "head.w": _h(0, (9.0, 1, 0.5)),
    "lid": lambda f: 4 + 78 * bump(f, 57, 61, 62, 67) + 10 * bump(f, 8, 20, 30, 46),
    "clav.r": _h(-3, (2.0, 2, -0.7)), "clav_R.r": _h(-3, (2.0, 2, -0.5)),
    "arm.p": _h(12, (4.0, 1, 2.0)), "arm_R.p": _h(8, (4.0, 1, 2.6)), "arm.r": _h(-8, (5.0, 2, -1.0)), "arm_R.r": _h(-11, (5.0, 2, -1.3)), "arm.w": _h(0), "arm_R.w": _h(0),
    "fore.p": _h(-27, (6.0, 2, -1.6)), "fore_R.p": _h(-33, (6.0, 2, -1.9)), "fore.w": _h(0), "hand.p": _h(-4, (5, 2, -2.2)), "hand.r": _h(-8, (6.0, 2, -2.3)), "hand_R.r": _h(-8, (6.0, 2, -2.5)),
    "fing.r": _h(5, (4, 2, -2.8)), "fing_R.r": _h(5, (4, 2, -3.0)),
    "ft.x": _h(-0.012, (0.012, 1, 0.8)), "ft.y": _h(0.045, (0.024, 2, -1.2)), "ft.z": _h(0.050, (0.012, 2, -0.8)), "ft.p": _h(24, (6, 2, -1.7)),
    "ft_R.x": _h(-0.012, (0.012, 1, -2.2)), "ft_R.y": _h(0.095, (0.026, 2, -1.7)), "ft_R.z": _h(0.105, (0.014, 2, -1.3)), "ft_R.p": _h(32, (7, 2, -2.2)),
    "yu": _h(0, (2.6, 2, 2.4)), "yl": _h(0, (2.6, 2, 2.0)), "gp": _h(3, (-3.5, 2, 1.0)), "gr": _h(0, (5.0, 1, 0.2)), "gw": _h(0),
}

# Lift-off. Wake and unfold (0-22), crouch and hold (14-30), launch (31), ascend, settle into the hover loop.
LIFT = {
    "root.z": [(0, 0), (31.5, 0, "c"), (34, 0.10), (38, 0.50), (43, 1.22), (48, 1.95), (53, 2.43), (58, 2.555), (65, 2.45)],
    "hips.z": [(6, -0.002), (13, 0.0), (22, -0.108), (30, -0.118), (32.5, -0.004), (36, 0.0)],
    "hips.y": [(12, -0.006), (22, 0.030), (30, 0.034), (34, -0.012), (42, 0.0)],
    "hips.p": [(6, -2), (13, -3), (22, 11), (30, 13), (34, -4), (41, -7), (51, 11), (61, 9)],
    "spine.p": [(8, -2), (14, -3), (23, 13), (30, 15), (35, -6), (43, -8), (53, 8), (63, 5)],
    "chest.p": [(9, -3), (15, -4), (24, 8), (30, 9), (36, -10), (45, -10), (55, 1), (65, -5)],
    "chest.w": [(5, -2), (10, 2), (18, 0), (30, 0), (46, 3)], "head.w": [(3, -7), (7, -9), (12, 7), (17, 0), (30, 0), (46, 0), (58, 5)],
    "neck.p": [(8, -2), (15, -2), (24, -4), (30, -4), (36, 3), (45, 4), (56, -3)],
    "head.p": [(6, -8), (14, -9), (24, -8), (30, -8), (36, -4), (45, -2), (56, 5), (66, -4)],
    "lid": [(4, 0), (13, 2), (21, 36), (30, 42), (33, 0), (46, 8), (60, 3)],
    "clav.r": [(9, 0), (24, 2), (30, 2), (35, -5), (46, -1), (57, -5)], "arm.p": [(9, 0), (24, 19), (30, 22), (36, -20), (45, 10), (56, 26), (66, 9)],
    "arm.r": [(9, 11), (24, 0), (30, -2), (37, 9), (46, 15), (57, -13), (66, -7)], "fore.p": [(10, -10), (25, -32), (30, -34), (37, -46), (46, -12), (58, -36), (68, -27)],
    "hand.r": [(25, 10), (38, -14), (48, 8), (60, -14)], "hand.p": [(25, 8), (31, 10), (38, -12), (48, 4), (60, -8)], "fing.r": [(22, 42), (31, 44), (36, 4), (48, 0), (60, 8)],
    "ft.p": [(29, 0), (31.5, 12), (34, 40), (42, 54), (52, 38), (60, 14), (66, 22)], "ft.y": [(31.5, 0), (40, 0.05), (48, 0.10), (57, -0.055), (65, 0.07)],
    "ft.z": [(33, 0.0), (42, 0.004), (50, 0.03), (57, 0.11), (65, 0.045)], "ft.x": [(33, 0), (42, -0.008), (57, 0.012)],
    "ft_R.p": [(29, 0), (31.5, 12), (34, 42), (43, 58), (53, 44), (62, 20), (68, 30)], "ft_R.y": [(31.5, 0), (41, 0.06), (50, 0.12), (59, -0.02), (67, 0.11)],
    "ft_R.z": [(33, 0.0), (43, 0.01), (52, 0.06), (60, 0.14), (67, 0.10)], "ft_R.x": [(33, 0), (43, -0.008), (58, 0.012)],
    "yu": [(3, 66), (12, -9), (16, 5), (20, 0), (26, -3), (31.5, -2), (36, -15), (42, 5), (49, -2)], "yl": [(5, 60), (15, -8), (19, 5), (23, 0), (28, 2), (31.5, 2), (36, 15), (42, -5), (49, 2)],
    "gp": [(14, 0), (16.5, -16), (19, 16), (22, 0), (30, -3), (36, 0), (46, 5), (55, -15), (64, 6)], "gr": [(13, 0), (16, 12), (19, -12), (22, 0), (46, 0)],
    "hips.r": [(5, 1.2), (11, -1.0), (18, 0), (30, 0), (45, 2)], "hips.w": [(30, 0), (44, -2)], "hips.x": [(5, 0.008), (11, -0.006), (18, 0), (31, 0), (45, 0)],
}

# Landing. Look and flare (0-20), drop, touch at frame 33, absorb, rise with overshoot, fold the pods.
TOUCH = 33
LAND = {
    "root.z": [(4, HOVER_H + 0.012), (9, 2.26), (14, 1.89), (19, 1.35), (24, 0.79), (28, 0.36), (31, 0.112), (TOUCH, 0, "c"), (TOUCH + 1, 0)],
    "hips.z": [(26, 0.0), (TOUCH, -0.004, "c"), (37, -0.114), (39.5, -0.123), (47, -0.030), (52, 0.0), (57, -0.016), (63, -0.012)], "hips.y": [(12, 0.0), (33, 0.0), (39, 0.034), (49, -0.006), (58, 0)],
    "hips.p": [(10, -6), (24, -9), (33, -2), (38, 14), (46, 6), (52, -3), (60, 0)], "spine.p": [(12, 0), (28, -2), (33, 4), (39, 17), (47, 6), (53, -1), (62, 2)],
    "chest.p": [(12, -2), (28, -3), (33, 0), (40, 11), (48, 3), (55, -2), (64, 2)], "neck.p": [(10, 4), (28, 4), (33, 2), (41, 5), (49, -3), (58, 0)],
    "head.p": [(9, 8), (24, 9), (33, 5), (41.5, 9), (49.5, -9), (57, -1), (64, -2)], "head.w": [(8, 0), (24, 0), (33, 0)], "lid": [(8, 12), (22, 20), (33, 46), (36.5, 62), (45, 24), (51, 4), (60, 16)],
    "clav.r": [(12, -5), (28, -5), (33, -4), (39, -2), (48, 0)], "arm.r": [(12, -19), (28, -22), (33, -18), (39.5, 8), (46, 15), (53, 9), (61, 16)],
    "arm.p": [(14, 4), (30, -6), (38.5, -22), (46, 0), (54, 9), (63, 3)], "fore.p": [(14, -20), (30, -22), (40, -46), (49, -9), (58, -17)],
    "hand.r": [(14, -16), (30, -16), (40, 12), (50, 0)], "hand.p": [(14, -10), (32, -12), (41, 14), (50, -4), (58, 0)], "fing.r": [(14, -6), (32, -8), (40, 30), (52, 12)],
    "ft.p": [(9, 0), (19, -13), (27, -7), (31, 0), (TOUCH, 0)], "ft.y": [(10, 0.01), (19, -0.045), (27, -0.012), (31, 0), (TOUCH, 0)], "ft.z": [(10, 0.03), (19, 0.04), (27, 0.012), (31, 0), (TOUCH, 0)],
    "ft.x": [(16, 0.008), (28, 0), (TOUCH, 0)],
    "yu": [(8, 0), (20, 4), (33, 2), (36.5, -15), (41, -2), (45, -5), (57, 68), (62, 59), (67, 63)], "yl": [(8, 0), (20, -3), (33, -2), (36.5, 15), (41, 2), (43, 0), (54, 60), (59, 52), (64, 56)],
    "gp": [(9, -15), (24, -12), (31, 0), (38, 0)], "gr": [(10, 0), (22, 0), (33, 0)],
    "hips.r": [(14, 0), (33, 0)], "hips.x": [(16, 0), (33, 0)], "hips.w": [(16, 0), (33, 0)], "spine.r": [(16, 0), (33, 0)], "chest.r": [(16, 0), (33, 0)], "chest.w": [(16, 0), (33, 0)], "head.r": [(16, 0), (33, 0)],
}

EVENTS = {
    "liftoff": [("wake", 4), ("ignite", 10), ("spool", 22), ("launch", 32), ("cruise", 58)],
    "hover": [("sustain", 0), ("blink", 59)],
    "landing": [("flare", 9), ("touchdown", TOUCH), ("cutoff", 37), ("stow", 46)],
}


def clip_curves(name):
    if name == "hover":
        return HOVER
    n, keys, a, b = (N_LIFT, LIFT, "idle", "hover") if name == "liftoff" else (N_LAND, LAND, "hover", "idle")
    end = lambda which, ch: IDLE[ch] if which == "idle" else HOVER[ch](0)
    slope = lambda which, ch: 0.0 if which == "idle" else (HOVER[ch](0.5) - HOVER[ch](-0.5))
    out = {}
    for ch in IDLE:
        src = ch if ch in keys else ch.replace("_R", "") if ch.replace("_R", "") in keys else None
        ks = list(keys[src]) if src else []
        if src and src != ch:  # right side follows the left two thirds of a frame later
            ks = [(k[0] + (0.7 if 2 < k[0] < n - 3 and not ch.startswith("ft") else 0), *k[1:]) for k in ks]
        if not ks or ks[0][0] > 0:
            ks = [(0, end(a, ch))] + ks
        ks = ks + [(n, end(b, ch))]
        out[ch] = Curve(ks, slope(a, ch), slope(b, ch))
    return out


# ------------------------------------------------------------------ posing
class Rig:
    def __init__(self, arm):
        self.arm = arm
        self.rest = {b.name: b.matrix_local.copy() for b in arm.data.bones}
        self.rest3 = {k: m.to_3x3() for k, m in self.rest.items()}

    def rot(self, bone, p=0.0, rl=0.0, w=0.0, extra=None):
        """Rotate a bone by pitch, roll, yaw given in character axes at the rest pose."""
        D = Euler((math.radians(p), math.radians(rl), math.radians(w)), "XYZ").to_matrix()
        if extra is not None:
            D = extra @ D
        R = self.rest3[bone]
        self.arm.pose.bones[bone].rotation_quaternion = (R.inverted() @ D @ R).to_quaternion()

    def loc(self, bone, v):
        self.arm.pose.bones[bone].location = self.rest3[bone].inverted() @ Vector(v)

    def pose(self, c, f):
        g = lambda ch: c[ch](f)
        self.loc("root", (0, 0, g("root.z")))
        self.loc("hips", (g("hips.x"), g("hips.y"), g("hips.z")))
        self.rot("hips", g("hips.p"), g("hips.r"), g("hips.w"))
        self.rot("spine", g("spine.p"), g("spine.r"))
        self.rot("chest", g("chest.p"), g("chest.r"), g("chest.w"))
        self.rot("neck", g("neck.p"))
        self.rot("head", g("head.p"), g("head.r"), g("head.w"))
        for s, k in (("L", 1), ("R", -1)):
            q = "" if s == "L" else "_R"
            G = lambda n: g(n.replace(".", q + ".")) if n.replace(".", q + ".") in c else g(n)
            self.rot(f"shutter_{s}", 0, 0, -k * g("lid"))
            self.rot(f"clavicle_{s}", 0, k * G("clav.r"))
            self.rot(f"upper_arm_{s}", G("arm.p"), k * G("arm.r"), k * G("arm.w"))
            self.rot(f"forearm_{s}", G("fore.p"), 0, k * G("fore.w"))
            self.rot(f"hand_{s}", G("hand.p"), k * G("hand.r"))
            self.rot(f"fingers_{s}", 0, k * G("fing.r"))
            p = G("ft.p")
            # Toe roll: while the root is on the ground, pitching the foot pivots on the front edge of the sole.
            dy, dz = 0.0, 0.0
            if p > 0 and g("root.z") < 0.05:
                a, ay, az = math.radians(p), 0.23, 0.235
                dy, dz = ay * math.cos(a) - az * math.sin(a) - ay, ay * math.sin(a) + az * math.cos(a) - az
            self.loc(f"ctrl_foot_{s}", (k * G("ft.x"), G("ft.y") + dy, G("ft.z") + dz))
            self.rot(f"ctrl_foot_{s}", p)
            self.rot(f"yoke_U{s}", 0, -k * g("yu"))
            self.rot(f"yoke_L{s}", 0, k * g("yl"))
            for lv, sg in (("U", 1), ("L", -1)):
                self.rot(f"ctrl_gimbal_{lv}{s}", g("gp") * (1 if lv == "U" else 0.8), g("gr") + k * 0.0 + sg * 0.0, 0)

    def evaluated(self):
        bpy.context.view_layer.update()
        ev = self.arm.evaluated_get(bpy.context.evaluated_depsgraph_get())
        return {b.name: b.matrix.copy() for b in ev.pose.bones}


# ------------------------------------------------------------------ pennant simulation
SEG, NP = 0.11, 7


def wind_at(t, kind):
    """Wind in m/s in character space, as a pure function of time. Hover wind repeats every hover loop."""
    T = N_HOVER / FPS
    if kind == "calm":
        return np.array([0.35, 2.4, 0.25])
    return np.array([0.35 + 0.9 * math.sin(TAU * 2 * t / T + 0.4), 2.6 + 0.5 * math.sin(TAU * t / T), 0.25])


def simulate(anchors, dirs, kind, P=None, V=None, flutter=1.0, sub=12):
    """Chain of particles behind a moving anchor. anchors: one point per frame. Returns positions per frame and the end state."""
    dt = 1 / FPS / sub
    if P is None:
        P = anchors[0] + np.outer(np.arange(NP) * SEG, np.array([0.1, 0.95, -0.2]) / np.linalg.norm([0.1, 0.95, -0.2]))
        V = np.zeros_like(P)
    frames = [P.copy()]
    for f in range(1, len(anchors)):
        for s in range(sub):
            t = (f - 1 + s / sub) / FPS
            a = anchors[f - 1] + (anchors[f] - anchors[f - 1]) * ((s + 1) / sub)
            w = wind_at(t, kind)
            old = P.copy()
            for i in range(1, NP):
                tan = P[i] - P[i - 1]
                tan /= max(1e-6, np.linalg.norm(tan))
                side = np.array([math.sin(TAU * 1.5 * t - 1.05 * i), 0, 0.35 * math.sin(TAU * 1.0 * t - 0.8 * i)]) * (2.6 * flutter * i / NP)
                rel_w = w + side - V[i]
                along = tan * (rel_w @ tan)
                acc = np.array([0, 0, -3.6]) + 5.2 * (rel_w - along) + 1.6 * along
                V[i] = V[i] + acc * dt
            P = P + V * dt
            P[0] = a
            d0 = dirs[min(f, len(dirs) - 1)]
            stiff = P[0] + d0 * SEG
            P[1] += (stiff - P[1]) * 0.05  # the hoist resists folding back over the rod
            for _ in range(10):
                for i in range(1, NP):
                    d = P[i] - P[i - 1]
                    L = np.linalg.norm(d)
                    e = d * ((L - SEG) / L)
                    if i == 1:
                        P[i] -= e
                    else:
                        P[i] -= e * 0.5
                        P[i - 1] += e * 0.5
                P[0] = a
            V = (P - old) / dt * 0.9985
        frames.append(P.copy())
    return frames, P, V


def seg_dirs(frames):
    out = []
    for P in frames:
        d = np.diff(P, axis=0)
        out.append(d / np.linalg.norm(d, axis=1, keepdims=True))
    return out


def blend_dirs(a, b, t):
    t = t * t * (3 - 2 * t)
    d = a * (1 - t) + b * t
    return d / np.linalg.norm(d, axis=1, keepdims=True)


# ------------------------------------------------------------------ main
def main():
    H = read_json(SRC / "handoff.json")
    assert sha256(SRC / "rig.blend") == H["blend_sha256"], "rig.blend does not match its handoff"
    bpy.ops.wm.open_mainfile(filepath=str(SRC / "rig.blend"))
    scene = bpy.context.scene
    arm = scene.objects[H["armature"]]
    rig = Rig(arm)
    clips = {"liftoff": N_LIFT, "hover": N_HOVER, "landing": N_LAND}
    curves = {c: clip_curves(c) for c in clips}

    # Pass 1: evaluate constraints for every frame.
    mats = {c: [] for c in clips}
    for c, n in clips.items():
        for f in range(n + 1):
            rig.pose(curves[c], f)
            mats[c].append(rig.evaluated())

    # Pennant: simulate against the baked head motion.
    head_rest_inv = rig.rest["head"].inverted()
    base = rig.rest["vane_01"].translation

    def anchor_dir(M):
        A = M["head"] @ head_rest_inv
        return np.array(A @ base), np.array((A.to_3x3() @ Vector((0, 1, 0))).normalized())
    track = {c: [anchor_dir(M) for M in mats[c]] for c in clips}
    A = {c: [t[0] for t in track[c]] for c in clips}
    Dd = {c: [t[1] for t in track[c]] for c in clips}
    still, Pi, Vi = simulate([A["liftoff"][0]] * 240, [Dd["liftoff"][0]] * 240, "calm", flutter=0.0)
    canon = seg_dirs(still)[-1]
    P = V = None
    for _ in range(5):  # run the hover loop until it repeats
        hov, P, V = simulate(A["hover"], Dd["hover"], "hover", P, V)
    hd = seg_dirs(hov)
    seam_before = float(np.abs(hd[0] - hd[-1]).max())
    gap = hd[0] - hd[-1]
    hd = [(lambda d: d / np.linalg.norm(d, axis=1, keepdims=True))(d + gap * (f / N_HOVER) ** 2) for f, d in enumerate(hd)]
    hd[-1] = hd[0].copy()
    P0, V0 = hov[-1].copy(), V.copy()
    shift = A["landing"][0] - P0[0]
    ld = seg_dirs(simulate(A["landing"], Dd["landing"], "hover", P0 + shift, V0)[0])
    ld[0] = hd[0].copy()
    k1 = N_LAND - 26
    ld = [blend_dirs(hd[0], d, min(1, f / 6)) if f < 6 else (blend_dirs(d, canon, (f - k1) / (N_LAND - k1)) if f > k1 else d) for f, d in enumerate(ld)]
    td = seg_dirs(simulate(A["liftoff"], Dd["liftoff"], "hover", Pi.copy(), Vi.copy())[0])
    k0 = N_LIFT - 22
    td = [blend_dirs(canon, d, min(1, f / 10)) if f < 10 else (blend_dirs(d, hd[(f - N_LIFT) % N_HOVER], (f - k0) / (N_LIFT - k0)) if f > k0 else d) for f, d in enumerate(td)]
    vane = {"liftoff": td, "hover": hd, "landing": ld}

    def vane_matrices(M, dirs):
        """Armature-space matrices of the pennant bones for one frame."""
        G = (M["head"] @ head_rest_inv).to_3x3()
        prev = M["head"]
        out, prest = {}, rig.rest["head"]
        for k in range(NP - 1):
            name = f"vane_{k + 1:02d}"
            want = Vector(dirs[k])
            cur = G @ Vector((0, 1, 0))
            G = cur.rotation_difference(want).to_matrix() @ G
            head = prev @ (prest.inverted() @ rig.rest[name].translation)
            m = (G @ rig.rest3[name]).to_4x4()
            m.translation = head
            out[name] = m
            prev, prest = m, rig.rest[name]
        return out

    # Pass 2: bake to actions on the export bones.
    export = H["export_bones"]
    parent = {b: H["bone_map"][b]["parent"] for b in export}
    loc_ok = {"root", "hips"}
    worst_loc, worst_scale = 0.0, 0.0
    report = {}
    final = {}
    for c, n in clips.items():
        frames = []
        for f in range(n + 1):
            M = dict(mats[c][f])
            M.update(vane_matrices(M, vane[c][f]))
            frames.append(M)
        frames_full = frames
        final[c] = frames_full
        act = bpy.data.actions.new(c)
        act.use_fake_user = True
        slot = act.slots.new(id_type="OBJECT", name=arm.name)
        strip = act.layers.new("baked").strips.new(type="KEYFRAME")
        bag = strip.channelbag(slot, ensure=True)
        for b in export:
            q_prev, Q, L = None, [], []
            for M in frames:
                if parent[b]:
                    local = (rig.rest[parent[b]].inverted() @ rig.rest[b]).inverted() @ (M[parent[b]].inverted() @ M[b])
                else:
                    local = rig.rest[b].inverted() @ M[b]
                lo, q, sc = local.decompose()
                worst_scale = max(worst_scale, max(abs(x - 1) for x in sc))
                if b not in loc_ok:
                    worst_loc = max(worst_loc, lo.length)
                if q_prev is not None and q_prev.dot(q) < 0:
                    q = -q
                q_prev = q
                Q.append(q)
                L.append(lo)
            if c == "hover":  # the loop is periodic by construction; make the last key identical to the first
                Q[-1] = Q[0] if Q[-1].dot(Q[0]) > 0 else -Q[0]
                L[-1] = L[0]
            sets = [("rotation_quaternion", 4, Q)] + ([("location", 3, L)] if b in loc_ok else [])
            for path, dim, vals in sets:
                for i in range(dim):
                    fc = bag.fcurves.new(f'pose.bones["{b}"].{path}', index=i)
                    fc.keyframe_points.add(n + 1)
                    co = np.empty((n + 1) * 2)
                    co[0::2] = np.arange(n + 1)
                    co[1::2] = [v[i] for v in vals]
                    fc.keyframe_points.foreach_set("co", co)
                    fc.keyframe_points.foreach_set("interpolation", [1] * (n + 1))  # LINEAR
                    fc.update()
        for ev, fr in EVENTS[c]:
            mk = act.pose_markers.new(ev)
            mk.frame = fr
        report[c] = {"frames": n, "seconds": n / FPS}

    # Delivered rig: constraints off, controls at rest, actions bound through muted NLA tracks.
    for pb in arm.pose.bones:
        for con in pb.constraints:
            con.mute = True
        pb.matrix_basis = Matrix()
    arm.animation_data_create()
    for c in clips:
        tr = arm.animation_data.nla_tracks.new()
        tr.name = c
        st = tr.strips.new(c, 0, bpy.data.actions[c])
        st.action_slot = bpy.data.actions[c].slots[0]
        tr.mute = True

    # Bake fidelity: play the baked actions without constraints and compare with the constrained evaluation.
    fid = {}
    for c, n in clips.items():
        act = bpy.data.actions[c]
        arm.animation_data.action = act
        arm.animation_data.action_slot = act.slots[0]
        worst = 0.0
        for f in range(0, n + 1):
            scene.frame_set(f)
            ev = arm.evaluated_get(bpy.context.evaluated_depsgraph_get())
            for b in export:
                worst = max(worst, (ev.pose.bones[b].matrix.translation - final[c][f][b].translation).length)
        fid[c] = round(worst, 7)
    arm.animation_data.action = None
    scene.frame_start, scene.frame_end = 0, max(clips.values())
    scene.frame_set(0)
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix()

    OUT.mkdir(parents=True, exist_ok=True)
    blend = OUT / "anim.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend), compress=True, check_existing=False)
    for extra in OUT.glob("*.blend1"):
        extra.unlink()
    write_json(OUT / "handoff.json", {
        "schema_version": "1.0", "role": "animator", "blend": rel(blend), "blend_sha256": sha256(blend), "input": {"rig_blend_sha256": H["blend_sha256"]},
        "time_unit": "seconds from action start; frame = seconds x frame_rate", "frame_rate": bible()["frame_rate"],
        "actions": {c: {**report[c], "loop": c == "hover", "markers": [{"event": e, "frame": f, "time": round(f / FPS, 6)} for e, f in EVENTS[c]]} for c in clips},
        "hover_height_m": HOVER_H, "touchdown_frame": TOUCH,
        "contacts": {"liftoff": {"planted_frames": [0, 29], "both_feet": True}, "landing": {"planted_frames": [TOUCH, N_LAND], "both_feet": True}},
        "root_motion": {
            "bone": "root", "vertical_authority": "animation", "horizontal_authority": "runtime", "heading_authority": "runtime", "lean_authority": "runtime",
            "contract": "The root bone moves only in z. Ground height is 0 at lift-off frame 0 and from the touchdown frame to the end of landing. Lift-off ends and landing starts at hover_height_m. The runtime moves and turns the actor node and never writes the root bone.",
            "start_end_z": {c: [round(curves[c]["root.z"](0), 6), round(curves[c]["root.z"](n), 6)] for c, n in clips.items()}},
        "pose_matching": {"liftoff.start": "landing.end", "liftoff.end": "hover.start", "hover.end": "hover.start", "landing.start": "hover.start"},
        "measurements": {"bake_fidelity_m": fid, "non_location_bone_drift_m": round(worst_loc, 7), "scale_drift": round(worst_scale, 7), "pennant_loop_gap_before_closing": round(seam_before, 5)},
    })
    print("ANIMATOR", report, "fidelity", fid, "drift", worst_loc, worst_scale, "seam", seam_before)


main()

#!/usr/bin/env python3
"""Synthetic source motion and target rigs. Nothing here uses the retarget code, so the test can trust it.

  python fixtures.py OUT_DIR

Motion (closed form, with known contacts): walk (3 cycles, loopable), wave (feet planted throughout, loopable),
turn (360 degrees on the spot in 12 steps). Rigs: hero (other proportions, A-pose, bone-local axes, a Z-up
centimeter armature node, as many FBX conversions produce) and bean (stylized: big head, short legs, no toes,
no neck, one spine bone). OUT_DIR also gets a ready retarget spec per motion and rig.
"""
import json
import struct
import sys
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation as R

# ------------------------------------------------------------------------------------------ source skeleton
# Canonical frame: meters, +Y up, facing +Z, the character's left is +X. Rest is a T-pose standing on y = 0.
THIGH, SHIN, ANKLE, TOE = 0.42, 0.40, 0.08, np.array([0.0, -0.06, 0.13])
SRC = [  # name, parent, offset
    ("Hips", None, (0, 0.96, 0)), ("Spine", "Hips", (0, 0.10, -0.01)), ("Spine1", "Spine", (0, 0.14, 0)),
    ("Neck", "Spine1", (0, 0.24, 0.0)), ("Head", "Neck", (0, 0.10, 0.02)),
    ("LeftShoulder", "Spine1", (0.05, 0.19, 0)), ("LeftArm", "LeftShoulder", (0.13, 0, 0)),
    ("LeftForeArm", "LeftArm", (0.28, 0, 0)), ("LeftHand", "LeftForeArm", (0.25, 0, 0)),
    ("RightShoulder", "Spine1", (-0.05, 0.19, 0)), ("RightArm", "RightShoulder", (-0.13, 0, 0)),
    ("RightForeArm", "RightArm", (-0.28, 0, 0)), ("RightHand", "RightForeArm", (-0.25, 0, 0)),
    ("LeftUpLeg", "Hips", (0.095, -0.06, 0)), ("LeftLeg", "LeftUpLeg", (0, -THIGH, 0)),
    ("LeftFoot", "LeftLeg", (0, -SHIN, 0)), ("LeftToeBase", "LeftFoot", tuple(TOE)),
    ("RightUpLeg", "Hips", (-0.095, -0.06, 0)), ("RightLeg", "RightUpLeg", (0, -THIGH, 0)),
    ("RightFoot", "RightLeg", (0, -SHIN, 0)), ("RightToeBase", "RightFoot", tuple(TOE))]
ENDS = {"Head": (0, 0.19, 0), "LeftHand": (0.17, 0, 0), "RightHand": (-0.17, 0, 0), "LeftToeBase": (0, 0, 0.07), "RightToeBase": (0, 0, 0.07)}
NAMES = [n for n, _, _ in SRC]
PARENT = [NAMES.index(p) if p else -1 for _, p, _ in SRC]
OFFSET = np.array([o for _, _, o in SRC], float)
SIDES = {"Left": 1.0, "Right": -1.0}


def rx(a):
    return R.from_rotvec(np.outer(np.atleast_1d(a), [1, 0, 0])).as_matrix()


def ry(a):
    return R.from_rotvec(np.outer(np.atleast_1d(a), [0, 1, 0])).as_matrix()


def rz(a):
    return R.from_rotvec(np.outer(np.atleast_1d(a), [0, 0, 1])).as_matrix()


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def smooth(u):
    u = np.clip(u, 0, 1)
    return u * u * u * (u * (6 * u - 15) + 10)


def leg(hip, ankle, pole):
    """Closed-form leg: knee angle by the law of cosines, frames from the bend plane. Rest bones point down (-Y)."""
    d = ankle - hip
    L = np.linalg.norm(d, axis=1)
    if L.max() > THIGH + SHIN - 1e-6:
        raise ValueError(f"leg over-reach: {L.max():.4f}")
    u = d / L[:, None]
    n = unit(pole - (pole * u).sum(1, keepdims=True) * u)
    c = (THIGH ** 2 + L ** 2 - SHIN ** 2) / (2 * THIGH * L)
    knee = hip + THIGH * (c[:, None] * u + np.sqrt(1 - c ** 2)[:, None] * n)
    h = np.cross(-u, n)
    out = []
    for a, b in ((hip, knee), (knee, ankle)):
        y = unit(a - b)
        out.append(np.stack([h, y, np.cross(h, y)], -1))
    interior = np.arccos((THIGH ** 2 + SHIN ** 2 - L ** 2) / (2 * THIGH * SHIN))
    return out[0], out[1], np.pi - interior


class Built:
    pass


def assemble(t, hips, G):
    """Global rotations (per joint name) and hips position to a Built clip with positions by closed-form FK."""
    b = Built()
    F = len(t)
    b.t, b.G = t, np.stack([np.broadcast_to(G[n], (F, 3, 3)) for n in NAMES], 1)
    b.pos = np.empty((F, len(NAMES), 3))
    for j, p in enumerate(PARENT):
        b.pos[:, j] = hips if p < 0 else b.pos[:, p] + np.einsum("fij,j->fi", b.G[:, p], OFFSET[j])
    b.L = np.empty_like(b.G)
    for j, p in enumerate(PARENT):
        b.L[:, j] = b.G[:, j] if p < 0 else np.einsum("fji,fjk->fik", b.G[:, p], b.G[:, j])
    b.knee, b.contacts = {}, {}
    return b


# ------------------------------------------------------------------------------------------ walk

WALK = {"speed": 1.05, "cycle": 1.0, "stance": 0.62, "heel_off": 0.42, "ahead": 0.26, "cycles": 3}


def walk(fps):
    W = WALK
    T, v = W["cycle"], W["speed"]
    t = np.arange(int(round(W["cycles"] * T * fps)) + 1) / fps
    ph = t / T
    c = lambda shift: np.cos(2 * np.pi * (ph - shift))
    hc = np.stack([0.018 * c(0.31), 0.860 + 0.015 * np.cos(4 * np.pi * (ph - 0.31)), v * t], 1)
    pelvis = ry(np.radians(-5) * c(0)) @ rz(np.radians(3) * c(0.31)) @ rx(np.full_like(t, np.radians(3)))
    hips = hc - np.einsum("fij,j->fi", pelvis, [0, -0.06, 0])
    chest_yaw = ry(np.radians(6) * c(0))
    G = {"Hips": pelvis, "Spine": ry(np.radians(1) * c(0)) @ rx(np.full_like(t, np.radians(3))),
         "Spine1": chest_yaw @ rx(np.full_like(t, np.radians(2))), "Neck": ry(np.radians(2) * c(0)), "Head": np.eye(3)}
    angles = {}
    for name, sg, sh in (("Left", 1, 0.0), ("Right", -1, 0.5)):
        swing = np.radians(24) * c(-sh)
        bend = np.radians(26) - np.radians(13) * c(-sh)
        hang = rz(np.full_like(t, -sg * np.radians(76)))
        G[name + "Shoulder"] = G["Spine1"]
        G[name + "Arm"] = chest_yaw @ rx(swing) @ hang
        G[name + "ForeArm"] = chest_yaw @ rx(swing - bend) @ hang
        G[name + "Hand"] = G[name + "ForeArm"]
        angles[name] = {"swing": swing, "bend": bend}
    knees, contacts = {}, {}
    for name, sg, sh in (("Left", 1, 0.0), ("Right", -1, 0.5)):
        p = ph + sh
        n = np.floor(p + 1e-9)
        u = p - n
        z0 = v * T * (n - sh) + W["ahead"]  # ankle at strike of this cycle
        x0 = sg * 0.085
        ankle, pitch = foot_cycle(u, z0, v * T, W)
        ankle[:, 0] += x0
        f = rx(pitch)
        sw = np.clip((u - W["stance"]) / (1 - W["stance"]), 0, 1)
        toe = rx(np.where(u > W["stance"], pitch * smooth(sw / 0.6), 0.0))
        hip = hc + np.einsum("fij,j->fi", pelvis, [sg * 0.095, 0, 0])
        th, sn, knee = leg(hip, ankle, np.tile([sg * 0.06, 0, 1.0], (len(t), 1)))
        G[name + "UpLeg"], G[name + "Leg"], G[name + "Foot"], G[name + "ToeBase"] = th, sn, f, toe
        knees[name] = knee
        contacts[name] = {"ankle": spans(u, n, sh, T, 0, W["heel_off"], t[-1]), "toe": spans(u, n, sh, T, 0, W["stance"], t[-1])}
    b = assemble(t, hips, G)
    b.knee, b.contacts, b.arm = knees, contacts, angles
    return b


def spans(u, n, sh, T, a, e, end):
    out = []
    for k in range(int(n.min()) - 1, int(n.max()) + 1):
        s0, s1 = (k + a - sh) * T, (k + e - sh) * T
        if s1 > 0 and s0 < end:
            out.append((max(s0, 0.0), min(s1, end)))
    return out


def foot_cycle(u, z0, stride, W):
    """Ankle position (x = 0) and foot pitch over one gait cycle. Stance is exact: flat, then a roll about the toe."""
    st, ho = W["stance"], W["heel_off"]
    top = np.radians(40)
    pitch_roll = lambda q: top * np.clip((q - ho) / (st - ho), 0, 1) ** 2

    def roll(q):
        th = pitch_roll(q)
        back = np.stack([0 * th, -TOE[1] * np.cos(th) + TOE[2] * np.sin(th), -TOE[1] * np.sin(th) - TOE[2] * np.cos(th)], -1)
        return np.array([0, ANKLE + TOE[1], TOE[2]]) + back  # relative to (0, 0, z0)

    e = 1e-5
    p0, v0 = roll(np.array(st)), (roll(np.array(st)) - roll(np.array(st - e))) / e
    s = np.clip((u - st) / (1 - st), 0, 1)[:, None]
    span = 1 - st
    p1 = np.array([0, ANKLE, stride])
    h = (2 * s ** 3 - 3 * s ** 2 + 1) * p0 + (s ** 3 - 2 * s ** 2 + s) * span * v0 + (-2 * s ** 3 + 3 * s ** 2) * p1
    h[:, 1] += 0.048 * np.sin(np.pi * s[:, 0]) ** 2
    pos = np.where((u <= st)[:, None], roll(u), h)
    q = s[:, 0]
    w0 = 2 * top / (st - ho)
    swing_pitch = (2 * q ** 3 - 3 * q ** 2 + 1) * top + (q ** 3 - 2 * q ** 2 + q) * span * w0 * 0.6 - np.radians(14) * 6.75 * q ** 2 * (1 - q)
    pitch = np.where(u <= st, pitch_roll(u), swing_pitch)
    pos = pos + np.stack([0 * z0, 0 * z0, z0], 1)
    return pos, pitch


# ------------------------------------------------------------------------------------------ wave and turn

def wave(fps):
    t = np.arange(int(round(2.0 * fps)) + 1) / fps
    w = 2 * np.pi * t / 2.0
    hc = np.stack([0.022 * np.sin(w), 0.892 - 0.006 * (1 - np.cos(2 * w)) / 2, 0.006 * np.cos(w)], 1)
    pelvis = rz(np.radians(-2.0) * np.sin(w)) @ ry(np.radians(4) * np.cos(w))
    chest = rz(np.radians(3) * np.sin(w)) @ ry(np.radians(-6) * np.cos(w))
    G = {"Hips": pelvis, "Spine": rz(np.radians(1) * np.sin(w)), "Spine1": chest, "Neck": chest,
         "Head": rz(np.radians(-7) * np.sin(2 * w)) @ ry(np.radians(-10) * np.ones_like(t)), "LeftShoulder": chest,
         "RightShoulder": chest @ rz(np.radians(-12) * np.ones_like(t))}
    hang = rz(np.radians(-74) * np.ones_like(t))
    G["LeftArm"] = chest @ rx(np.radians(4) * np.sin(w)) @ hang
    G["LeftForeArm"] = chest @ rx(np.radians(-16) * np.ones_like(t)) @ hang
    G["LeftHand"] = G["LeftForeArm"]
    G["RightArm"] = chest @ ry(np.radians(18) * np.ones_like(t)) @ rz(np.radians(-18) * np.ones_like(t))
    swing = np.radians(-88) + np.radians(26) * np.sin(4 * w)
    G["RightForeArm"] = chest @ ry(np.radians(18) * np.ones_like(t)) @ rz(swing)
    G["RightHand"] = chest @ ry(np.radians(18) * np.ones_like(t)) @ rz(np.radians(-88) + np.radians(38) * np.sin(4 * w - 0.5))
    knees, contacts = {}, {}
    for name, sg in SIDES.items():
        ankle = np.tile([sg * 0.11, ANKLE, 0.0], (len(t), 1))
        yaw = ry(np.full_like(t, sg * np.radians(8)))
        hip = hc + np.einsum("fij,j->fi", pelvis, [sg * 0.095, 0, 0])
        th, sn, knees[name] = leg(hip, ankle, yaw[:, :, 2] + 0)
        G[name + "UpLeg"], G[name + "Leg"], G[name + "Foot"], G[name + "ToeBase"] = th, sn, yaw, yaw
        contacts[name] = {"ankle": [(0.0, float(t[-1]))], "toe": [(0.0, float(t[-1]))]}
    b = assemble(t, hc - np.einsum("fij,j->fi", pelvis, [0, -0.06, 0]), G)
    b.knee, b.contacts = knees, contacts
    return b


def turn(fps):
    steps, per = 12, 0.4
    t = np.arange(int(round(steps * per * fps)) + 1) / fps
    total = steps * per
    heading = 2 * np.pi * (0.35 * smooth(t / total) + 0.65 * t / total)
    hc = np.stack([0.012 * np.sin(np.pi * t / per), 0.876 - 0.010 * np.cos(2 * np.pi * t / per), 0 * t], 1)
    hc[:, [0, 2]] = np.einsum("fij,fj->fi", ry(heading)[:, [0, 2]][:, :, [0, 2]], hc[:, [0, 2]])
    body = ry(heading)
    lead = ry(heading + np.radians(8) * np.sin(np.pi * t / total))
    G = {"Hips": body, "Spine": body, "Spine1": lead, "Neck": lead, "Head": ry(heading + np.radians(22) * np.sin(np.pi * t / total))}
    sway = np.radians(9) * np.sin(np.pi * t / per)
    for name, sg in SIDES.items():
        hang = rz(np.full_like(t, -sg * np.radians(70)))
        G[name + "Shoulder"] = lead
        G[name + "Arm"] = lead @ rx(sg * sway) @ hang
        G[name + "ForeArm"] = lead @ rx(sg * sway - np.radians(24)) @ hang
        G[name + "Hand"] = G[name + "ForeArm"]
    knees, contacts = {}, {}
    for k, (name, sg) in enumerate(SIDES.items()):
        # foot i of this side steps during [2i + k, 2i + k + 1] * per; it swings in the middle 80 percent
        yaw = np.zeros_like(t)
        lift = np.zeros_like(t)
        planted, last = [], 0.0
        for i in range(steps // 2):
            a, e = (2 * i + k + 0.1) * per, (2 * i + k + 0.9) * per
            s = (t - a) / (e - a)
            yaw += np.radians(60) * smooth(s)
            lift += np.where((s > 0) & (s < 1), 0.07 * np.sin(np.pi * np.clip(s, 0, 1)) ** 2, 0)
            planted.append((last, a))
            last = e
        planted.append((last, float(t[-1])))
        ankle = np.einsum("fij,j->fi", ry(yaw), [sg * 0.10, 0, 0])
        ankle[:, 1] = ANKLE + lift
        f = ry(yaw)
        hip = hc + np.einsum("fij,j->fi", body, [sg * 0.095, 0, 0])
        pole = f[:, :, 2] + body[:, :, 2] * 0.5
        th, sn, knees[name] = leg(hip, ankle, pole)
        G[name + "UpLeg"], G[name + "Leg"], G[name + "Foot"], G[name + "ToeBase"] = th, sn, f, f
        spans_ = [(round(a, 9), round(e, 9)) for a, e in planted if e - a > 1e-6]
        contacts[name] = {"ankle": spans_, "toe": spans_}
    b = assemble(t, hc - np.einsum("fij,j->fi", body, [0, -0.06, 0]), G)
    b.knee, b.contacts = knees, contacts
    return b


MOTIONS = {"walk": walk, "wave": wave, "turn": turn}


# ------------------------------------------------------------------------------------------ source writers

def basis(up, forward, hand="right"):
    """3x3 whose columns are the file axes of canonical X (left), Y (up), Z (forward)."""
    ax = lambda s: np.eye(3)["XYZ".index(s[1])] * (1 if s[0] == "+" else -1)
    u, f = ax(up), ax(forward)
    return np.stack([np.cross(u, f) * (1 if hand == "right" else -1), u, f], 1)


def write_bvh(path, b, fps, units=100.0, up="+Y", forward="+Z", hand="right", order="ZXY", frame_time=None, arm_down_deg=0.0,
              lead_frame=False):
    """A BVH in any unit and axis convention, written with scipy Euler angles. arm_down_deg stores the same motion on an
    A-pose hierarchy. lead_frame puts the T-pose before the motion as frame 0."""
    B = basis(up, forward, hand)
    offs, G = OFFSET.copy(), b.G.copy()
    for side, sg in SIDES.items():
        m = rz(-sg * np.radians(arm_down_deg))[0]
        for n in ("Arm", "ForeArm", "Hand"):
            G[:, NAMES.index(side + n)] = G[:, NAMES.index(side + n)] @ m.T
        for n in ("ForeArm", "Hand"):
            offs[NAMES.index(side + n)] = m @ offs[NAMES.index(side + n)]
    root = b.pos[:, 0]
    if lead_frame:
        rest = np.tile(np.eye(3), (len(NAMES), 1, 1))
        for side, sg in SIDES.items():
            rest[[NAMES.index(side + n) for n in ("Arm", "ForeArm", "Hand")]] = rz(sg * np.radians(arm_down_deg))[0]
        G, root = np.concatenate([rest[None], G]), np.concatenate([OFFSET[:1], root])
    L = G.copy()
    for j, p in enumerate(PARENT):
        if p >= 0:
            L[:, j] = np.swapaxes(G[:, p], 1, 2) @ G[:, j]
    off = offs @ B.T * units
    L = B @ L @ B.T
    pos = root @ B.T * units
    names = NAMES
    out, seq = ["HIERARCHY"], []

    def emit(j, d):
        tab = "  " * d
        seq.append(j)
        out.append(f"{tab}{'ROOT' if d == 0 else 'JOINT'} {names[j]}")
        out.append(tab + "{")
        out.append(tab + "  OFFSET " + " ".join(f"{x:.8f}" for x in (off[j] if d else off[j] * 0)))
        rot = " ".join(f"{a}rotation" for a in order)
        out.append(tab + ("  CHANNELS 6 Xposition Yposition Zposition " if d == 0 else "  CHANNELS 3 ") + rot)
        kids = [k for k in range(len(NAMES)) if PARENT[k] == j]
        for k in kids:
            emit(k, d + 1)
        if NAMES[j] in ENDS and not kids:
            e = np.array(ENDS[NAMES[j]]) @ B.T * units
            out.extend([tab + "  End Site", tab + "  {", tab + "    OFFSET " + " ".join(f"{x:.8f}" for x in e), tab + "  }"])
        out.append(tab + "}")

    emit(0, 0)
    out += ["MOTION", f"Frames: {len(L)}", f"Frame Time: {frame_time if frame_time is not None else 1.0 / fps:.9f}"]
    e = np.stack([R.from_matrix(L[:, j]).as_euler(order, degrees=True) for j in range(len(NAMES))], 1)
    for f in range(len(L)):
        out.append(" ".join(f"{x:.7f}" for x in list(pos[f]) + [a for j in seq for a in e[f, j]]))
    Path(path).write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")


def write_track(path, b, fps):
    rest = np.empty((len(NAMES), 3))
    for j, p in enumerate(PARENT):
        rest[j] = OFFSET[j] + (rest[p] if p >= 0 else 0)
    Path(path).write_text(json.dumps({"format": "joint-track/1", "fps": fps, "joints": NAMES, "parents": PARENT,
                                      "rest": rest.round(9).tolist(), "frames": b.pos.round(9).tolist()}, separators=(",", ":")) + "\n",
                          encoding="utf-8", newline="\n")


# ------------------------------------------------------------------------------------------ target rigs

def mirror(d):
    out = {}
    for n, v in d.items():
        out[n] = v
        if n.endswith("_l"):
            out[n[:-2] + "_r"] = np.array(v, float) * [-1, 1, 1]
    return out


def hero_joints():
    down = lambda deg, z=0.0: unit(np.array([np.cos(np.radians(deg)), -np.sin(np.radians(deg)), z]))
    up = np.array([0.185, 1.555, -0.01])
    el = up + 0.31 * down(50)
    ha = el + 0.27 * down(50, 0.16)
    p = mirror({"pelvis": (0, 1.10, 0), "spine_01": (0, 1.22, -0.01), "spine_02": (0, 1.39, -0.015), "neck_01": (0, 1.63, -0.005),
                "head": (0, 1.72, 0.01), "clavicle_l": (0.03, 1.56, 0.0), "upperarm_l": up, "lowerarm_l": el, "hand_l": ha,
                "thigh_l": (0.10, 1.04, 0), "calf_l": (0.118, 0.54, 0.012), "foot_l": (0.132, 0.10, -0.012), "ball_l": (0.14, 0.028, 0.145)})
    parent = {"pelvis": None, "spine_01": "pelvis", "spine_02": "spine_01", "neck_01": "spine_02", "head": "neck_01"}
    for s in "lr":
        parent.update({f"clavicle_{s}": "spine_02", f"upperarm_{s}": f"clavicle_{s}", f"lowerarm_{s}": f"upperarm_{s}",
                       f"hand_{s}": f"lowerarm_{s}", f"thigh_{s}": "pelvis", f"calf_{s}": f"thigh_{s}", f"foot_{s}": f"calf_{s}",
                       f"ball_{s}": f"foot_{s}"})
    tips = mirror({"head": (0, 1.97, 0.02), "hand_l": ha + 0.17 * down(52, 0.1), "ball_l": (0.142, 0.02, 0.22)})
    return p, parent, tips


def bean_joints():
    d = lambda deg: np.array([np.cos(np.radians(deg)), -np.sin(np.radians(deg)), 0])
    up = np.array([0.135, 0.50, 0.0])
    el = up + 0.115 * d(28)
    ha = el + 0.10 * d(28)
    p = mirror({"b_hips": (0, 0.335, 0), "b_chest": (0, 0.43, -0.005), "b_head": (0, 0.565, 0.0), "b_arm_l": up, "b_elbow_l": el,
                "b_hand_l": ha, "b_leg_l": (0.085, 0.30, 0), "b_knee_l": (0.088, 0.178, 0.006), "b_foot_l": (0.09, 0.06, -0.008)})
    parent = {"b_hips": None, "b_chest": "b_hips", "b_head": "b_chest"}
    for s in "lr":
        parent.update({f"b_arm_{s}": "b_chest", f"b_elbow_{s}": f"b_arm_{s}", f"b_hand_{s}": f"b_elbow_{s}",
                       f"b_leg_{s}": "b_hips", f"b_knee_{s}": f"b_leg_{s}", f"b_foot_{s}": f"b_knee_{s}"})
    tips = mirror({"b_head": (0, 1.03, 0), "b_hand_l": ha + 0.08 * d(28), "b_foot_l": (0.09, 0.02, 0.13)})
    return p, parent, tips


COLORS = {"L": "#16867c", "R": "#c46a1c", "body": "#5d6f8a", "skin": "#e0b48f", "dark": "#20262f", "pelvis": "#48566d", "shoe": "#39445a"}


class Mesh:
    def __init__(self, joints):
        self.joints = joints
        self.v, self.f, self.w, self.c = [], [], [], []

    def add(self, v, f, weights, color):
        base = sum(len(x) for x in self.v)
        self.v.append(np.asarray(v, float))
        self.f.append(np.asarray(f, int) + base)
        W = np.zeros((len(v), len(self.joints)))
        for j, w in weights.items():
            W[:, self.joints.index(j)] = w
        self.w.append(W / W.sum(1, keepdims=True))
        rgb = np.array([int(color[i:i + 2], 16) for i in (1, 3, 5)]) / 255
        self.c.append(np.tile(np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4), (len(v), 1)))

    def grid(self, rings, weights, color):
        """rings (R, S, 3), closed around S, capped at both ends by single points."""
        Rn, S = rings.shape[:2]
        v = rings.reshape(-1, 3)
        f = []
        for r in range(Rn - 1):
            for s in range(S):
                a, b = r * S + s, r * S + (s + 1) % S
                f += [(a, b, b + S), (a, b + S, a + S)]
        self.add(v, f, weights(v) if callable(weights) else weights, color)

    def limb(self, a, b, r0, r1, bone, parent, color, S=12, child=None, bulge=0.06):
        a, b = np.asarray(a, float), np.asarray(b, float)
        ax = unit(b - a)
        L = np.linalg.norm(b - a)
        ref = np.array([0, 0, 1.0]) if abs(ax[2]) < 0.8 else np.array([1.0, 0, 0])
        e1 = unit(np.cross(ref, ax))
        e2 = np.cross(ax, e1)
        ang = np.arange(S) * 2 * np.pi / S
        circ = np.cos(ang)[:, None] * e1 + np.sin(ang)[:, None] * e2
        prof = []
        for k in range(4):
            q = np.pi / 2 * k / 4
            prof.append((-r0 * np.cos(q), r0 * np.sin(q) + 1e-5))
        for k in range(5):
            u = k / 4
            prof.append((u * L, (r0 + (r1 - r0) * u) * (1 + bulge * np.sin(np.pi * u))))
        for k in range(1, 5):
            q = np.pi / 2 * k / 4
            prof.append((L + r1 * np.sin(q), r1 * np.cos(q) + 1e-5))
        rings = np.array([a + ax * h + circ * r for h, r in prof])

        def weights(v):
            u = ((v - a) @ ax) / L
            wp = 0.5 * (1 - smooth((u + 0.12) / 0.24)) if parent else np.zeros(len(v))
            wc = 0.5 * smooth((u - 0.88) / 0.24) if child else np.zeros(len(v))
            out = {bone: 1 - wp - wc}
            if parent:
                out[parent] = wp
            if child:
                out[child] = wc
            return out

        self.grid(rings, weights, color)

    def blob(self, center, radii, bone, color, S=16, Rn=11, flat=None, power=1.0, to=np.pi - 1e-3, tilt=0.0):
        th = np.linspace(1e-3, to, Rn)  # to < pi leaves a cap, tilt leans its pole back
        ang = np.arange(S) * 2 * np.pi / S
        sgn = lambda x: np.sign(x) * np.abs(x) ** power
        y = sgn(np.cos(th))
        rings = np.stack([np.stack([np.sin(t) ** power * sgn(np.sin(ang)), np.full(S, yy), np.sin(t) ** power * sgn(np.cos(ang))], 1)
                          for t, yy in zip(th, y)])
        if tilt:
            rings = rings @ rx(-tilt)[0].T
        v = np.asarray(center, float) + rings * np.asarray(radii, float)
        if flat is not None:
            v[..., 1] = np.maximum(v[..., 1], flat)
        self.grid(v[::-1], {bone: 1.0}, color)

    def loft(self, sections, bones, color, S=16):
        """sections [(y, z, half width, half depth)], weights blend linearly between bones [(y, name)]."""
        ang = np.arange(S) * 2 * np.pi / S
        rings = np.array([[(w * np.sin(a), y, z + d * np.cos(a)) for a in ang] for y, z, w, d in sections])

        def weights(v):
            ys = [y for y, _ in bones]
            out = {}
            for i, (y, n) in enumerate(bones):
                e = np.eye(len(bones))[i]
                out[n] = out.get(n, 0) + np.interp(v[:, 1], ys, e)
            return out

        self.grid(rings, weights, color)

    def arrays(self):
        v, f, w, c = np.concatenate(self.v), np.concatenate(self.f), np.concatenate(self.w), np.concatenate(self.c)
        n = np.zeros_like(v)
        fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
        for k in range(3):
            np.add.at(n, f[:, k], fn)
        return v, f, w, c, n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def hero_mesh(p, parent, tips):
    m = Mesh(list(p))
    m.loft([(0.93, 0.0, 0.03, 0.03), (0.95, 0, 0.10, 0.085), (1.02, 0, 0.155, 0.105), (1.10, 0, 0.15, 0.10), (1.20, 0, 0.125, 0.088), (1.30, 0, 0.14, 0.095),
            (1.42, 0, 0.175, 0.11), (1.52, 0, 0.17, 0.105), (1.58, 0, 0.10, 0.075), (1.62, 0, 0.055, 0.055)],
           [(1.0, "pelvis"), (1.14, "pelvis"), (1.24, "spine_01"), (1.36, "spine_01"), (1.44, "spine_02"), (1.56, "spine_02"), (1.63, "neck_01")], COLORS["body"])
    m.limb(p["neck_01"], p["head"], 0.052, 0.05, "neck_01", "spine_02", COLORS["skin"], child="head")
    m.blob((0, 1.835, 0.02), (0.085, 0.125, 0.105), "head", COLORS["skin"])
    m.blob((0, 1.835, 0.02), (0.090, 0.131, 0.110), "head", COLORS["dark"], to=np.radians(80), tilt=np.radians(35))
    for s in (1, -1):
        m.blob((s * 0.034, 1.835, 0.117), (0.012, 0.015, 0.009), "head", COLORS["dark"], S=8, Rn=6)
    m.blob((0, 1.805, 0.128), (0.014, 0.02, 0.016), "head", COLORS["skin"], S=8, Rn=6)
    for s, side in (("l", "L"), ("r", "R")):
        c = COLORS[side]
        m.limb(p[f"clavicle_{s}"], p[f"upperarm_{s}"], 0.06, 0.062, f"clavicle_{s}", "spine_02", COLORS["body"], child=f"upperarm_{s}")
        m.limb(p[f"upperarm_{s}"], p[f"lowerarm_{s}"], 0.056, 0.042, f"upperarm_{s}", f"clavicle_{s}", c, child=f"lowerarm_{s}")
        m.limb(p[f"lowerarm_{s}"], p[f"hand_{s}"], 0.043, 0.03, f"lowerarm_{s}", f"upperarm_{s}", c, child=f"hand_{s}")
        h, t = p[f"hand_{s}"], tips[f"hand_{s}"]
        m.limb(h, h + (t - h) * 0.75, 0.032, 0.026, f"hand_{s}", None, COLORS["skin"], bulge=0.25)
        m.limb(p[f"thigh_{s}"], p[f"calf_{s}"], 0.086, 0.056, f"thigh_{s}", "pelvis", c, child=f"calf_{s}")
        m.limb(p[f"calf_{s}"], p[f"foot_{s}"], 0.056, 0.036, f"calf_{s}", f"thigh_{s}", c, child=f"foot_{s}", bulge=0.16)
        a, b, e = p[f"foot_{s}"], p[f"ball_{s}"], tips[f"ball_{s}"]
        m.blob((a[0], 0.055, 0.045), (0.052, 0.055, 0.125), f"foot_{s}", COLORS["shoe"], flat=0.0, power=0.75)
        m.blob((b[0], 0.034, 0.175), (0.054, 0.034, 0.075), f"ball_{s}", COLORS["shoe"], flat=0.0, power=0.75)
    return m


def bean_mesh(p, parent, tips):
    m = Mesh(list(p))
    m.loft([(0.235, 0, 0.02, 0.02), (0.24, 0, 0.09, 0.08), (0.29, 0, 0.145, 0.12), (0.36, 0, 0.16, 0.135), (0.43, 0, 0.15, 0.125), (0.50, 0, 0.125, 0.10), (0.55, 0, 0.08, 0.07), (0.575, 0, 0.03, 0.03)],
           [(0.26, "b_hips"), (0.34, "b_hips"), (0.44, "b_chest"), (0.53, "b_chest"), (0.60, "b_head")], COLORS["body"], S=20)
    m.blob((0, 0.80, 0.0), (0.235, 0.225, 0.22), "b_head", COLORS["skin"], S=22, Rn=15)
    m.blob((0, 0.80, 0.0), (0.243, 0.233, 0.228), "b_head", COLORS["dark"], S=22, Rn=11, to=np.radians(82), tilt=np.radians(32))
    for s in (1, -1):
        m.blob((s * 0.078, 0.775, 0.197), (0.027, 0.04, 0.018), "b_head", COLORS["dark"], S=10, Rn=8)
    m.blob((0, 0.725, 0.215), (0.02, 0.018, 0.018), "b_head", "#c98d66", S=8, Rn=6)
    for s, side in (("l", "L"), ("r", "R")):
        c = COLORS[side]
        m.limb(p[f"b_arm_{s}"], p[f"b_elbow_{s}"], 0.048, 0.04, f"b_arm_{s}", "b_chest", c, child=f"b_elbow_{s}")
        m.limb(p[f"b_elbow_{s}"], p[f"b_hand_{s}"], 0.04, 0.036, f"b_elbow_{s}", f"b_arm_{s}", c, child=f"b_hand_{s}")
        m.blob((p[f"b_hand_{s}"] + tips[f"b_hand_{s}"]) / 2, (0.05, 0.046, 0.046), f"b_hand_{s}", COLORS["skin"], S=12, Rn=9)
        m.limb(p[f"b_leg_{s}"], p[f"b_knee_{s}"], 0.072, 0.054, f"b_leg_{s}", "b_hips", c, child=f"b_knee_{s}")
        m.limb(p[f"b_knee_{s}"], p[f"b_foot_{s}"], 0.054, 0.046, f"b_knee_{s}", f"b_leg_{s}", c, child=f"b_foot_{s}")
        m.blob((p[f"b_foot_{s}"][0], 0.045, 0.035), (0.064, 0.05, 0.11), f"b_foot_{s}", COLORS["shoe"], flat=0.0, power=0.8)
    return m


def bone_frames(p, parent, tips, along):
    """Global rest rotation per joint. along=True: local +Y points down the bone (Blender style); else identity."""
    out = {}
    for n in p:
        if not along:
            out[n] = np.eye(3)
            continue
        kid = [k for k in p if parent[k] == n]
        main = {"pelvis": "spine_01", "spine_02": "neck_01"}.get(n, kid[0] if kid else None)
        d = unit(np.asarray(tips[n] if main is None else p[main], float) - np.asarray(p[n], float))
        ref = np.array([0, 0, 1.0]) if abs(d[2]) < 0.8 else np.array([0, 1.0, 0])
        x = unit(np.cross(d, ref))
        out[n] = np.stack([x, d, np.cross(x, d)], 1)
    return out


def write_rig_glb(path, joints, mesh_fn, along, armature):
    p, parent, tips = joints()
    names = list(p)
    frames = bone_frames(p, parent, tips, along)
    v, f, w, c, nrm = mesh_fn(p, parent, tips).arrays()
    # Armature node: identity, or a Z-up centimeter space (rotate -90 degrees about X, scale 0.01)
    arm_r = R.from_rotvec([-np.pi / 2, 0, 0]) if armature else R.identity()
    arm_s = 0.01 if armature else 1.0
    nodes = [{"name": "Armature", "children": []}]
    if armature:
        nodes[0]["rotation"], nodes[0]["scale"] = arm_r.as_quat().tolist(), [arm_s] * 3
    for n in names:
        pr = R.from_matrix(frames[parent[n]]) if parent[n] else arm_r
        pp = np.asarray(p[parent[n]], float) if parent[n] else np.zeros(3)
        t = pr.inv().apply(np.asarray(p[n], float) - pp) / arm_s
        node = {"name": n, "translation": t.tolist()}
        q = (pr.inv() * R.from_matrix(frames[n])).as_quat()
        if np.abs(q[:3]).max() > 1e-12:
            node["rotation"] = q.tolist()
        nodes.append(node)
    for i, n in enumerate(names):
        par = 0 if parent[n] is None else names.index(parent[n]) + 1
        nodes[par].setdefault("children", []).append(i + 1)
    nodes.append({"name": "Body", "mesh": 0, "skin": 0})
    ibm = []
    for n in names:
        M = np.eye(4)
        M[:3, :3], M[:3, 3] = frames[n] * arm_s, p[n]
        ibm.append(np.linalg.inv(M).T)
    top = np.argsort(-w, axis=1)[:, :4]
    tw = np.take_along_axis(w, top, 1)
    tw = np.round(tw / tw.sum(1, keepdims=True) * 255).astype(int)
    tw[:, 0] += 255 - tw.sum(1)  # normalized bytes that sum to exactly 255
    blobs, views, acc = b"", [], []

    def put(arr, ctype, kind, minmax=False, norm=False, target=34962):
        nonlocal blobs
        blobs += bytes(-len(blobs) % 4)
        views.append({"buffer": 0, "byteOffset": len(blobs), "byteLength": arr.nbytes, **({"target": target} if target else {})})
        blobs += arr.tobytes()
        a = {"bufferView": len(views) - 1, "componentType": ctype, "count": len(arr), "type": kind}
        if minmax:
            a["min"], a["max"] = arr.min(0).tolist(), arr.max(0).tolist()
        if norm:
            a["normalized"] = True
        acc.append(a)
        return len(acc) - 1

    col = np.concatenate([np.round(c * 255), np.full((len(c), 1), 255)], 1).astype("u1")
    prim = {"attributes": {"POSITION": put(v.astype("<f4"), 5126, "VEC3", True), "NORMAL": put(nrm.astype("<f4"), 5126, "VEC3"),
                           "COLOR_0": put(col, 5121, "VEC4", norm=True), "JOINTS_0": put(top.astype("u1"), 5121, "VEC4"),
                           "WEIGHTS_0": put(tw.astype("u1"), 5121, "VEC4", norm=True)},
            "indices": put(f.ravel().astype("<u2"), 5123, "SCALAR", target=34963), "material": 0, "mode": 4}
    ib = put(np.array(ibm).reshape(-1, 16).astype("<f4"), 5126, "MAT4", target=None)
    js = {"asset": {"version": "2.0", "generator": "retarget fixtures"}, "scene": 0,
          "scenes": [{"nodes": [0, len(nodes) - 1]}], "nodes": nodes,
          "meshes": [{"name": "Body", "primitives": [prim]}], "skins": [{"joints": list(range(1, len(names) + 1)), "skeleton": 1, "inverseBindMatrices": ib}],
          "materials": [{"name": "Painted", "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 0.65}}],
          "accessors": acc, "bufferViews": views, "buffers": [{"byteLength": len(blobs)}]}
    body = json.dumps(js, separators=(",", ":")).encode()
    body += b" " * (-len(body) % 4)
    blobs += bytes(-len(blobs) % 4)
    raw = struct.pack("<II", len(body), 0x4E4F534A) + body + struct.pack("<II", len(blobs), 0x004E4942) + blobs
    Path(path).write_bytes(struct.pack("<III", 0x46546C67, 2, 12 + len(raw)) + raw)
    return len(v), len(f)


def write_hero(path):
    return write_rig_glb(path, hero_joints, hero_mesh, True, True)


def write_bean(path):
    return write_rig_glb(path, bean_joints, bean_mesh, False, False)


def write_twin_rig(path, scale=1.0, arm_down_deg=0.0, yaw_axes=False):
    """A rig JSON with the source's own proportions, uniformly scaled, in T-pose or A-pose. The retarget of this rig
    has a closed-form answer: source joint positions times scale."""
    g = np.empty((len(NAMES), 3))
    for j, p in enumerate(PARENT):
        o = OFFSET[j].copy()
        for side, sg in SIDES.items():
            if NAMES[j] in (f"{side}ForeArm", f"{side}Hand"):
                o = rz(-sg * np.radians(arm_down_deg))[0] @ o
        g[j] = o * scale + (g[p] if p >= 0 else 0)
    rng = np.random.default_rng(7)
    Gr = [R.from_rotvec(rng.normal(size=3)) if yaw_axes else R.identity() for _ in NAMES]  # arbitrary bone-local axes
    joints = []
    for j, p in enumerate(PARENT):
        pr = Gr[p] if p >= 0 else R.identity()
        joints.append({"name": NAMES[j], "parent": NAMES[p] if p >= 0 else None,
                       "translation": pr.inv().apply(g[j] - (g[p] if p >= 0 else 0)).tolist(), "rotation": (pr.inv() * Gr[j]).as_quat().tolist()})
    Path(path).write_text(json.dumps({"format": "rig/1", "joints": joints}, indent=1) + "\n", encoding="utf-8", newline="\n")


# ------------------------------------------------------------------------------------------ maps

def hero_map():
    m = [("hips", "Hips", "pelvis"), ("spine", "Spine", "spine_01"), ("chest", "Spine1", "spine_02"), ("neck", "Neck", "neck_01"), ("head", "Head", "head")]
    for S, side, s in (("L", "Left", "l"), ("R", "Right", "r")):
        m += [(f"clavicle.{S}", f"{side}Shoulder", f"clavicle_{s}"), (f"upperarm.{S}", f"{side}Arm", f"upperarm_{s}"),
              (f"forearm.{S}", f"{side}ForeArm", f"lowerarm_{s}"), (f"hand.{S}", f"{side}Hand", f"hand_{s}"),
              (f"thigh.{S}", f"{side}UpLeg", f"thigh_{s}"), (f"shin.{S}", f"{side}Leg", f"calf_{s}"),
              (f"foot.{S}", f"{side}Foot", f"foot_{s}"), (f"toe.{S}", f"{side}ToeBase", f"ball_{s}")]
    return [{"role": a, "source": b, "target": c} for a, b, c in m]


def bean_map():
    m = [("hips", "Hips", "b_hips"), ("chest", "Spine1", "b_chest"), ("head", "Head", "b_head")]
    for S, side, s in (("L", "Left", "l"), ("R", "Right", "r")):
        m += [(f"upperarm.{S}", f"{side}Arm", f"b_arm_{s}"), (f"forearm.{S}", f"{side}ForeArm", f"b_elbow_{s}"), (f"hand.{S}", f"{side}Hand", f"b_hand_{s}"),
              (f"thigh.{S}", f"{side}UpLeg", f"b_leg_{s}"), (f"shin.{S}", f"{side}Leg", f"b_knee_{s}"), (f"foot.{S}", f"{side}Foot", f"b_foot_{s}"),
              (f"toe.{S}", f"{side}ToeBase", None)]
    # the bean's feet are 0.64 of its leg, the source's 0.17: a full heel lift would tip it over, so scale the tilt
    return [{"role": a, "source": b, "target": c, **({"tilt_gain": 0.3} if a.startswith("foot") else {})} for a, b, c in m]


def twin_map():
    return [{**e, "target": e["source"]} for e in hero_map()]


RIGHTS = {"owner": "this catalogue", "license": "same as the catalogue", "evidence": "generated by kit/retarget/fixtures.py"}
CONSENT = {"status": "not_applicable_synthetic", "subject": "none: closed-form synthetic motion", "scope": "any use under the catalogue license", "record": None}
LIMITS = {"shin.L": [-3, 150], "shin.R": [-3, 150], "forearm.L": [0, 160], "forearm.R": [0, 160]}


def spec_for(motion, rig, source_file, target_file, fps=30, out_fps=None, lock=True, **over):
    maps = {"hero": hero_map, "bean": bean_map, "twin": twin_map}
    s = {"format": "retarget-spec/1", "clip": {"name": f"{motion}", "loop": motion in ("walk", "wave")},
         "source": {"file": str(source_file), "units": "cm", "up": "+Y", "forward": "+Z", "fps": fps},
         "target": {"file": str(target_file), "units": "m", "up": "+Y", "forward": "+Z"},
         "output": {"fps": out_fps or fps}, "map": maps[rig](), "root": {"scale": "leg_length"}, "contacts": {"lock": lock},
         "motion_source": {"kind": "procedural", "tool": "kit/retarget/fixtures.py", "version": "1"}, "consent": dict(CONSENT), "rights": dict(RIGHTS),
         "performance": {"performance_id": f"{rig}.{motion}", "character_id": rig, "character_version": 1}, "joint_limits": dict(LIMITS)}
    if motion == "wave":
        s["sheet"] = {"window": [0.0, 0.6]}  # the hand swings twice a second; a whole-clip sheet would alias it
    for k, v in over.items():
        s[k] = {**s.get(k, {}), **v} if isinstance(v, dict) else v
    return s


def write_all(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for name, fn in MOTIONS.items():
        write_bvh(out / f"{name}.bvh", fn(30), 30)
    write_hero(out / "hero.glb")
    write_bean(out / "bean.glb")
    for rig in ("hero", "bean"):
        for m in MOTIONS:
            (out / f"{m}_{rig}.spec.json").write_text(json.dumps(spec_for(m, rig, f"{m}.bvh", f"{rig}.glb"), indent=1) + "\n", encoding="utf-8", newline="\n")
    return out


if __name__ == "__main__":
    write_all(sys.argv[1] if len(sys.argv) > 1 else "out/fixtures")

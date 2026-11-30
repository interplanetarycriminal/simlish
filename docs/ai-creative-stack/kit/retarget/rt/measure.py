"""The gate. Reads the source file and the baked files again through independent.py and measures them.

It never sees the solver's state. It gets the spec, the source file, the baked GLB and optionally the baked BVH.
Every check is PASS, FAIL, UNKNOWN or N/A. FAIL if a required check fails, NEEDS_REVIEW if a required one is UNKNOWN.
"""
import re

import numpy as np
from scipy import ndimage
from scipy.spatial.distance import pdist
from scipy.spatial.transform import Rotation

from . import BadInput
from . import independent as I

LIMITS = {"slide": 0.01, "penetration": 0.015, "float": 0.025, "root_scale": 0.02, "root_drift": 0.02, "pose_deg": 0.5,
          "locked_leg_deg": 25.0, "flip_deg_s": 1800.0, "bone_length": 1e-4, "contact_iou": 0.75, "seam_deg": 1.0,
          "align_deg": 100.0, "bvh_m": 1e-4}
CHAIN = {"upperarm": "forearm", "forearm": "hand", "thigh": "shin", "shin": "foot"}
ALIGN = {"upperarm": "direction", "forearm": "direction", "thigh": "direction", "shin": "direction", "foot": "yaw", "hand": "inherit", "toe": "inherit"}


def base_side(role):
    b, _, s = role.partition(".")
    return re.sub(r"\d+$", "", b), s


def swing(a, b):
    """Shortest rotation matrix from direction a to b (Rodrigues)."""
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    v, c = np.cross(a, b), a @ b
    if c < -1 + 1e-9:
        p = np.cross(a, [1, 0, 0] if abs(a[0]) < 0.9 else [0, 1, 0])
        p /= np.linalg.norm(p)
        return 2 * np.outer(p, p) - np.eye(3)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K / (1 + c)


def rot_deg(A, B):
    """Angle between rotation matrices, degrees, over leading axes."""
    M = np.swapaxes(A, -1, -2) @ B
    v = np.stack([M[..., 2, 1] - M[..., 1, 2], M[..., 0, 2] - M[..., 2, 0], M[..., 1, 0] - M[..., 0, 1]], -1)
    return np.degrees(np.arctan2(np.linalg.norm(v, axis=-1), np.trace(M, axis1=-2, axis2=-1) - 1))


def dir_deg(a, b):
    return np.degrees(np.arctan2(np.linalg.norm(np.cross(a, b), axis=-1), (a * b).sum(-1)))


def f(x, n=4):
    return round(float(x), n) + 0.0


class Scene:
    """Source and baked target as canonical global matrices at the baked key times."""

    def __init__(self, spec, base, glb_path, clip=None):
        self.spec = spec
        s, t = spec["source"], spec["target"]
        self.Cs, self.us = I.axes(s)
        self.Ct, self.ut = I.axes(t)
        path = base / s["file"]
        fps = float(s["fps"])
        self.rot_known = path.suffix.lower() == ".bvh"
        if self.rot_known:
            c = I.read_bvh(path)
            self.file_fps, c.fps = c.fps, fps
            rest = c.rest_world()
            ref = s.get("rest", "offsets")
            self.src_rest_offsets = I.canonical(rest, self.Cs, self.us)
            if isinstance(ref, dict):
                rest = c.world()[ref["frame"]]
            self.src_names, self.src_parents, self.src_clip = c.names, c.parents, c
            self.src_rest = I.canonical(rest, self.Cs, self.us)
            full = I.canonical(c.world(), self.Cs, self.us)
        else:
            names, parents, rest, pos, self.file_fps = I.read_track_positions(path)
            self.src_names, self.src_parents, self.src_clip = names, parents, None
            self.src_rest = np.tile(np.eye(4), (len(names), 1, 1))
            self.src_rest[:, :3, 3] = self.us * rest @ self.Cs.T
            self.src_rest_offsets = self.src_rest
            full = np.tile(np.eye(4), pos.shape[:2] + (1, 1))
            full[..., :3, 3] = self.us * pos @ self.Cs.T
        n = len(full)
        a, b = 0, n - 1
        if "range" in spec.get("clip", {}):
            a, b = (int(round(x * fps)) for x in spec["clip"]["range"])
        self.src_fps, self.src_full = fps, full[a:b + 1]
        self.src_t0, self.src_dur = a / fps, (b - a) / fps
        self.src_times = np.arange(b - a + 1) / fps
        self.g = I.GlbClip(glb_path, clip)
        if self.g.anim is None:
            raise BadInput(f"{glb_path} has no animation" + (f" named {clip!r}" if clip else ""))
        self.times = self.g.times
        self.native = self.g.world()
        self.world = I.canonical(self.native, self.Ct, self.ut)
        self.rest = I.canonical(self.g.world(rest=True)[0], self.Ct, self.ut)
        self.roles = {}
        for e in spec["map"]:
            if e["source"] not in self.src_names or (e.get("target") and e["target"] not in self.g.names):
                raise BadInput(f"map entry {e['role']} names a joint that does not exist")
            self.roles[e["role"]] = (self.src_names.index(e["source"]), self.g.names.index(e["target"]) if e.get("target") else None, e)
        self.src = self.source_at(self.times)
        verts, self.dom = self.g.skin(np.concatenate([self.g.world(rest=True), self.native]))
        verts = self.ut * verts @ self.Ct.T
        self.rest_v, self.verts = verts[0], verts[1:]
        if "ground" in t:
            self.ground = float(t["ground"])
        else:
            self.ground = float(self.rest_v[:, 1].min()) if len(self.rest_v) else float(self.rest[:, 1, 3].min())

    def source_at(self, times):
        """Source global matrices at clip times: local slerp for BVH, linear positions for joint tracks."""
        if self.src_clip is not None:
            return I.canonical(self.src_clip.world(self.src_clip.local_at(np.asarray(times) + self.src_t0)), self.Cs, self.us)
        out = np.tile(np.eye(4), (len(times),) + self.src_full.shape[1:2] + (1, 1))
        for j in range(out.shape[1]):
            for a in range(3):
                out[:, j, a, 3] = np.interp(times, self.src_times, self.src_full[:, j, a, 3])
        return out

    def leg(self, which):
        k, rest = (0, self.src_rest) if which == "s" else (1, self.rest)
        tot = []
        for s in "LR":
            j = [self.roles.get(f"{b}.{s}", (None, None))[k] for b in ("thigh", "shin", "foot")]
            if None in j:
                return None
            p = [rest[x, :3, 3] for x in j]
            tot.append(np.linalg.norm(p[1] - p[0]) + np.linalg.norm(p[2] - p[1]))
        return float(np.mean(tot))


def planted(p, fps, leg, min_s=0.08):
    """Strict, hysteresis-free contact flags for one point (F,3): low, slow, and lasting."""
    d = np.sqrt((np.diff(p, axis=0) ** 2).sum(1)) * fps
    v = np.array([min(d[max(i - 1, 0)], d[min(i, len(d) - 1)]) for i in range(len(p))])
    low = p[:, 1] - np.percentile(p[:, 1], 2) < 0.02 * leg
    flags = low & (v < 0.25 * leg)
    n = max(2, int(round(min_s * fps)))
    pad = np.pad(flags, n, mode="edge")
    return ndimage.binary_opening(ndimage.binary_closing(pad, np.ones(3)), np.ones(n))[n:-n]


def spans(flags):
    lab, n = ndimage.label(flags)
    return [(int(np.flatnonzero(lab == k)[0]), int(np.flatnonzero(lab == k)[-1])) for k in range(1, n + 1)]


def slide_of(p, frames):
    """Horizontal path length and largest horizontal excursion of a point over frames (inclusive)."""
    q = p[frames[0]:frames[1] + 1][:, [0, 2]]
    if len(q) < 2:
        return 0.0, 0.0
    return float(np.linalg.norm(np.diff(q, axis=0), axis=1).sum()), float(pdist(q).max())


def contact_points(sc, side):
    """{name: (source track at key times, target track, contact flags at key times)} for one foot."""
    out = {}
    sf, tf, _ = sc.roles[f"foot.{side}"]
    leg = sc.leg("s")
    x = sc.times * sc.src_fps
    lo, hi = np.floor(x + 1e-4).astype(int), np.ceil(x - 1e-4).astype(int)
    last = len(sc.src_full) - 1

    def flags(j):
        fl = planted(sc.src_full[:, j, :3, 3], sc.src_fps, leg)
        return fl[np.clip(lo, 0, last)] & fl[np.clip(hi, 0, last)]

    out["ankle"] = (sc.src[:, sf, :3, 3], sc.world[:, tf, :3, 3], flags(sf))
    toe = sc.roles.get(f"toe.{side}")
    if toe:
        fl = flags(toe[0])
        if toe[1] is not None:
            out["toe"] = (sc.src[:, toe[0], :3, 3], sc.world[:, toe[1], :3, 3], fl)
        else:
            own = [i for i in range(len(sc.g.names)) if i == tf or is_under(sc.g.parents, i, tf)]
            sel = np.flatnonzero(np.isin(sc.dom, own))
            if len(sel):
                low = sel[sc.rest_v[sel, 1] < sc.ground + 0.2 * (sc.rest[tf, 1, 3] - sc.ground)]
                tip = low[np.argmax(sc.rest_v[low, 2])]
                out["toe"] = (sc.src[:, toe[0], :3, 3], sc.verts[:, tip], fl)
    return out


def is_under(parents, i, top):
    while parents[i] >= 0:
        i = parents[i]
        if i == top:
            return True
    return False


def measure(spec, base, glb_path, bvh_path=None, clip=None):
    lim = {**LIMITS, **spec.get("limits", {})}
    sc = Scene(spec, base, glb_path, clip)
    checks, num = [], {}

    def add(name, status, detail, required=True, **ev):
        checks.append({"name": name, "status": status, "required": required, "detail": detail, **({"evidence": ev} if ev else {})})

    ok = lambda c: "PASS" if c else "FAIL"
    roles, out_fps = sc.roles, float(spec.get("output", {}).get("fps", sc.src_fps))
    leg_s, leg_t = sc.leg("s"), sc.leg("t")
    num["leg_source_m"], num["leg_target_m"] = leg_s and f(leg_s), leg_t and f(leg_t)

    # ---------------------------------------------------------------- rights
    r, cn = spec.get("rights", {}), spec.get("consent", {})
    c = cn.get("status", "unknown")
    if c in ("documented", "not_applicable_synthetic"):
        need = {"license": r.get("license"), "subject": cn.get("subject"), "scope": cn.get("scope"),
                **({"record": cn.get("record")} if c == "documented" else {"evidence": r.get("evidence")})}
        gone = [k for k, v in need.items() if not v]
        add("rights", "UNKNOWN" if gone else "PASS", f"consent {c}; " + (f"missing {', '.join(gone)}" if gone else f"{', '.join(need)} stated (recorded, not verified)"))
    else:
        add("rights", "FAIL" if c in ("denied", "withdrawn") else "UNKNOWN", f"consent is {c}")

    # ---------------------------------------------------------------- source sanity
    fps = sc.src_fps
    plaus = 8 <= sc.file_fps <= 250
    same = abs(sc.file_fps - fps) <= 0.005 * fps
    add("source_frame_rate", ok(plaus and same), f"file {f(sc.file_fps, 3)} fps, spec {f(fps, 3)} fps, clip {f(sc.src_dur, 3)} s"
        + ("" if plaus else "; outside 8 to 250 fps (Frame Time is seconds per frame, not frames per second)"))
    pts = sc.src_rest_offsets[:, :3, 3]
    size = float(np.ptp(pts, axis=0).max())
    lo_m, hi_m = spec["source"].get("stature_m", [0.9, 2.4])
    add("source_stature", ok(lo_m <= size <= hi_m), f"joint extent at rest {f(size, 3)} m, allowed {lo_m} to {hi_m} m")
    top = next((roles[x][0] for x in ("head", "neck", "chest", "spine") if x in roles), None)
    feet = [roles[x][0] for x in ("foot.L", "foot.R") if x in roles]
    if top is not None and feet:
        up = sc.src_rest[top, :3, 3] - np.mean([sc.src_rest[j, :3, 3] for j in feet], axis=0)
        ang = float(dir_deg(up, np.array([0, 1.0, 0])))
        mv = np.median(dir_deg(sc.src_full[:, top, :3, 3] - np.mean([sc.src_full[:, j, :3, 3] for j in feet], axis=0), np.array([0, 1.0, 0])))
        add("source_upright", ok(ang < 30), f"feet to {'head' if 'head' in roles else 'top joint'} leans {f(ang, 1)} deg from up at rest, {f(mv, 1)} deg (median) in motion")
    else:
        add("source_upright", "UNKNOWN", "needs a head, neck, chest or spine role and both feet")
    if "thigh.L" in roles and "thigh.R" in roles:
        lr = sc.src_rest[roles["thigh.L"][0], :3, 3] - sc.src_rest[roles["thigh.R"][0], :3, 3]
        lt = sc.rest[roles["thigh.L"][1], :3, 3] - sc.rest[roles["thigh.R"][1], :3, 3]
        a, b = float(dir_deg(lr, np.array([1.0, 0, 0]))), float(dir_deg(lt, np.array([1.0, 0, 0])))
        toes = []
        for s in "LR":
            if f"toe.{s}" in roles:
                d = sc.src_rest[roles[f"toe.{s}"][0], :3, 3] - sc.src_rest[roles[f"foot.{s}"][0], :3, 3]
                toes.append(float(dir_deg(d * [1, 0, 1], np.array([0, 0, 1.0]))))
        fwd = f", toes {f(max(toes), 1)} deg from forward" if toes else ""
        add("facing", ok(a < 25 and b < 25 and (not toes or max(toes) < 60)),
            f"right-to-left hip axis is {f(a, 1)} deg (source) and {f(b, 1)} deg (target) from the stated left{fwd}")
    else:
        add("facing", "UNKNOWN", "needs both thighs")

    # ---------------------------------------------------------------- map sanity
    bad = []
    for role, (sj, tj, _) in roles.items():
        if tj is None:
            continue
        anc = next((x for x in ancestors(sc.g.parents, tj) if any(v[1] == x for v in roles.values())), None)
        if anc is not None:
            up_role = next(k for k, v in roles.items() if v[1] == anc)
            if roles[up_role][0] not in ancestors(sc.src_parents, sj):
                bad.append(f"{role} hangs under {up_role} on the target but not on the source")
    add("map_hierarchy", ok(not bad), "; ".join(bad) or f"{sum(v[1] is not None for v in roles.values())} bones, ancestor order agrees")
    bad, sided = [], 0
    eps_s, eps_t = 0.005 * size, 0.005 * float(np.ptp(sc.rest[[v[1] for v in roles.values() if v[1] is not None], :3, 3], axis=0).max())
    hs, ht = sc.src_rest[roles["hips"][0], 0, 3], sc.rest[roles["hips"][1], 0, 3]
    for role, (sj, tj, e) in roles.items():
        _, s = base_side(role)
        if not s:
            continue
        sided += 1
        want = 1 if s == "L" else -1
        if (sc.src_rest[sj, 0, 3] - hs) * want < eps_s:
            bad.append(f"{role}: source {e['source']} is not on the {'left' if want > 0 else 'right'}")
        if tj is not None and (sc.rest[tj, 0, 3] - ht) * want < eps_t:
            bad.append(f"{role}: target {e['target']} is not on the {'left' if want > 0 else 'right'}")
    add("laterality", ok(not bad) if sided else "UNKNOWN", "; ".join(bad[:4]) + (f" (+{len(bad) - 4} more)" if len(bad) > 4 else "") or f"{sided} sided bones are on their stated side on both rigs",
        wrong=len(bad))

    # rest offsets, computed again here
    A = {}
    for role, (sj, tj, e) in sorted(((k, v) for k, v in roles.items() if v[1] is not None), key=lambda kv: sc.g._depth(kv[1][1])):
        base_, s = base_side(role)
        mode = e.get("align", ALIGN.get(base_, "none"))
        nxt = roles.get({**CHAIN, "foot": "toe"}.get(base_, "-") + "." + s)
        M = np.eye(3)
        if e.get("rest_offset") is not None:
            o = e["rest_offset"]
            M = (Rotation.from_quat(o["quat"]) if "quat" in o else Rotation.from_euler(o.get("order", "XYZ"), o["euler_deg"], degrees=True)).as_matrix()
        elif mode == "inherit":
            up = next((x for x in ancestors(sc.g.parents, tj) if any(v[1] == x for v in roles.values())), None)
            M = A[next(k for k, v in roles.items() if v[1] == up)] if up is not None else M
        elif mode in ("direction", "yaw") and nxt and nxt[1] is not None:
            ds = sc.src_rest[nxt[0], :3, 3] - sc.src_rest[sj, :3, 3]
            dt = sc.rest[nxt[1], :3, 3] - sc.rest[tj, :3, 3]
            if mode == "yaw":
                ds, dt = ds * [1, 0, 1], dt * [1, 0, 1]
            M = swing(dt, ds)
        A[role] = M
    worst = max(((float(rot_deg(np.eye(3), M)), k) for k, M in A.items()))
    add("rest_alignment", ok(worst[0] <= lim["align_deg"]), f"largest rest-pose correction {f(worst[0], 1)} deg on {worst[1]}, limit {lim['align_deg']} deg")
    dev = []
    rest_native = sc.g.world(rest=True)[0]
    for sk, _, _, _, ib in sc.g.skinned():
        for n, m in zip(sk["joints"], ib):
            dev.append(float(np.abs(rest_native[n] @ m - rest_native[sk["joints"][0]] @ ib[0]).max()))
    if dev:
        add("rest_is_bind_pose", ok(max(dev) < 1e-3), f"node rest pose against inverse bind matrices: largest deviation {max(dev):.2e}")
    else:
        add("rest_is_bind_pose", "N/A", "no skin")

    # ---------------------------------------------------------------- key data
    g, issues, flips, steps = sc.g, [], {}, {}
    hips_node = roles["hips"][1]
    for (node, path), (tk, vals, interp) in g.channels.items():
        nm = f"{g.names[node]}.{path}"
        if not (np.isfinite(tk).all() and np.isfinite(vals).all()):
            issues.append(f"{nm} has non-finite keys")
        if (np.diff(tk) <= 0).any() or len(tk) != len(vals):
            issues.append(f"{nm} key times are not increasing")
        if interp != "LINEAR":
            issues.append(f"{nm} uses {interp}")
        if path == "rotation":
            off = np.abs(np.linalg.norm(vals, axis=1) - 1).max()
            if off > 1e-3:
                issues.append(f"{nm} is not unit length (off by {off:.3g})")
            flips[g.names[node]] = int(((vals[1:] * vals[:-1]).sum(1) < 0).sum())
        elif path == "translation" and node != hips_node:
            spread = np.ptp(vals, axis=0).max()
            if spread > 1e-6:
                issues.append(f"{nm} translates a bone that is not the root")
        elif path == "scale":
            issues.append(f"{nm} animates scale")
    add("keys_valid", ok(not issues), "; ".join(issues[:3]) or f"{len(g.channels)} channels, {len(sc.times)} keys, all finite, unit and increasing")
    nflip = sum(flips.values())
    add("quaternion_continuity", ok(nflip == 0), f"{nflip} sign flips" + (": " + ", ".join(f"{k} x{v}" for k, v in flips.items() if v) if nflip else f" in {len(flips)} rotation tracks"))

    dt = np.diff(sc.times)
    uniform = len(dt) > 0 and np.abs(dt - 1 / out_fps).max() < 2e-4 and abs(sc.times[0]) < 1e-6
    short = sc.src_dur - sc.times[-1]
    fits = -1e-3 <= short <= 1 / out_fps + 1e-3
    # the same clip must match best at real time: not reversed, not shifted, not at another rate
    feats = [(roles[r][0], roles[CHAIN[b] + "." + s][0], roles[r][1], roles[CHAIN[b] + "." + s][1]) for r in roles
             for b, s in [base_side(r)] if b in CHAIN and f"{CHAIN[b]}.{s}" in roles and roles[r][1] is not None and roles[f"{CHAIN[b]}.{s}"][1] is not None]
    best = None
    if feats:
        few = np.unique(np.linspace(0, len(sc.times) - 1, min(len(sc.times), 48)).round().astype(int))  # enough to tell hypotheses apart
        ts = sc.times[few]
        td = np.stack([sc.world[few, d, :3, 3] - sc.world[few, c_, :3, 3] for _, _, c_, d in feats], 1)

        def err(tt):
            S = sc.source_at(np.clip(tt, 0, sc.src_dur))
            sd = np.stack([S[:, b_, :3, 3] - S[:, a_, :3, 3] for a_, b_, _, _ in feats], 1)
            return float(dir_deg(sd, td).mean())

        D = sc.times[-1]
        hyp = {"as stated": ts, "reversed": D - ts, "half speed": ts * 0.5, "double speed": np.minimum(ts * 2, sc.src_dur)}
        for lag in (-0.2, -0.1, -2 / out_fps, 2 / out_fps, 0.1, 0.2):
            hyp[f"shifted {lag:+.3f} s"] = ts + lag
        errs = {k: err(v) for k, v in hyp.items()}
        best = min(errs, key=errs.get)
        tie = errs["as stated"] <= errs[best] + 1e-6
        num["timing_error_deg"] = {k: f(v, 3) for k, v in errs.items()}
        good = uniform and fits and (tie or best == "as stated")
        add("timing", ok(good), f"{len(sc.times)} keys at {f(1 / np.median(dt), 3) if len(dt) else 0} fps (asked {f(out_fps, 3)}), {'uniform' if uniform else 'NOT uniform'}; "
            f"ends {f(short, 4)} s before the source clip; best match is '{best}' ({f(errs[best], 2)} deg) vs as stated ({f(errs['as stated'], 2)} deg)")
    else:
        add("timing", ok(uniform and fits) if not (uniform and fits) else "UNKNOWN", "no limb chain in the map to compare in time")

    # ---------------------------------------------------------------- pose
    locked = bool(spec.get("contacts", {}).get("lock", False))
    legs = ("thigh", "shin", "foot", "toe")
    ori, dirs = {}, {}
    for role, (sj, tj, e) in roles.items():
        if tj is None:
            continue
        b_, s = base_side(role)
        nxt = roles.get(CHAIN.get(b_, "-") + "." + s)
        mode = e.get("align", ALIGN.get(b_, "none"))
        if nxt and nxt[1] is not None and mode == "direction" and e.get("rest_offset") is None:
            dirs[role] = dir_deg(sc.src[:, nxt[0], :3, 3] - sc.src[:, sj, :3, 3], sc.world[:, nxt[1], :3, 3] - sc.world[:, tj, :3, 3])
        if sc.rot_known:
            Ds = sc.src[:, sj, :3, :3] @ sc.src_rest[sj, :3, :3].T
            Dt = sc.world[:, tj, :3, :3] @ sc.rest[tj, :3, :3].T
            gain = e.get("tilt_gain", 1.0)
            if gain != 1.0:  # keep the heading, scale the tilt away from upright
                T = np.stack([swing(np.array([0, 1.0, 0]), d[:, 1]) for d in Ds])
                Ds = Rotation.from_rotvec(Rotation.from_matrix(T).as_rotvec() * gain).as_matrix() @ np.swapaxes(T, 1, 2) @ Ds
            ori[role] = rot_deg(Dt, Ds @ A[role])
    errs = {**{k: v for k, v in dirs.items()}, **{k: np.maximum(v, dirs.get(k, 0)) for k, v in ori.items()}}
    free = {k: v for k, v in errs.items() if not (locked and base_side(k)[0] in ("thigh", "shin"))}
    held = {k: v for k, v in errs.items() if k not in free}
    if errs:
        fw = max(free, key=lambda k: free[k].max())
        txt = f"{len(free)} bones, worst {f(free[fw].max(), 3)} deg ({fw}), mean {f(np.mean([v.mean() for v in free.values()]), 4)} deg, limit {lim['pose_deg']}"
        good = free[fw].max() <= lim["pose_deg"]
        if held:
            hw = max(held, key=lambda k: held[k].max())
            txt += f"; legs moved by contact locking: worst {f(held[hw].max(), 2)} deg ({hw}), mean {f(np.mean([v.mean() for v in held.values()]), 2)} deg, limit {lim['locked_leg_deg']}"
            good = good and held[hw].max() <= lim["locked_leg_deg"]
        add("pose_error", ok(good), txt + ("" if sc.rot_known else "; directions only, the source has no rotations"))
        num["pose_error_deg"] = {k: {"mean": f(v.mean(), 4), "max": f(v.max(), 4)} for k, v in errs.items()}
    else:
        add("pose_error", "UNKNOWN", "no comparable bones")

    # ---------------------------------------------------------------- joint limits
    if spec.get("joint_limits"):
        out_of, seen, blind = [], [], []
        for role, (lo_d, hi_d) in spec["joint_limits"].items():
            b_, s = base_side(role)
            up_b = {"shin": "thigh", "forearm": "upperarm"}.get(b_)
            end = roles.get({"shin": "foot", "forearm": "hand"}.get(b_, "-") + "." + s)
            up_r, me = roles.get(f"{up_b}.{s}"), roles.get(role)
            if not (up_r and me and end):
                blind.append(role)
                continue
            a = sc.world[:, me[1], :3, 3] - sc.world[:, up_r[1], :3, 3]
            c_ = sc.world[:, end[1], :3, 3] - sc.world[:, me[1], :3, 3]
            cr = np.cross(a, c_)
            if b_ == "shin":  # signed about the thigh's own left axis: positive is the natural knee bend
                hinge = (sc.world[:, up_r[1], :3, :3] @ sc.rest[up_r[1], :3, :3].T)[:, :, 0]
                bend = np.degrees(np.arctan2((cr * hinge).sum(1), (a * c_).sum(1)))
            else:
                bend = dir_deg(a, c_)
            seen.append(f"{role} {f(bend.min(), 1)} to {f(bend.max(), 1)}")
            num.setdefault("bend_deg", {})[role] = [f(bend.min(), 2), f(bend.max(), 2)]
            if bend.min() < lo_d or bend.max() > hi_d:
                out_of.append(f"{role} bends {f(bend.min(), 1)} to {f(bend.max(), 1)} deg, limits {lo_d} to {hi_d}")
        txt = "; ".join(out_of) or ("bend in degrees: " + ", ".join(seen) if seen else "")
        add("joint_limits", "FAIL" if out_of else "UNKNOWN" if blind else "PASS", txt + ("; " if txt and blind else "") + (f"not measurable: {', '.join(blind)}" if blind else ""))
    else:
        add("joint_limits", "N/A", "no joint_limits in the spec")

    # ---------------------------------------------------------------- flips and jitter
    per = 1 / out_fps
    flip, jit = [], []
    for role, (sj, tj, _) in roles.items():
        if tj is None or len(sc.times) < 3:
            continue
        Rt = sc.world[:, tj, :3, :3]
        st = rot_deg(Rt[:-1], Rt[1:]) / per
        steps[role] = float(st.max())
        rv = Rotation.from_matrix(np.swapaxes(Rt[:-1], 1, 2) @ Rt[1:]).as_rotvec()
        world_rv = np.einsum("fij,fj->fi", Rt[:-1], rv)
        acc = np.degrees(np.linalg.norm(np.diff(world_rv, axis=0), axis=1))
        if sc.rot_known:
            Rs = sc.src[:, sj, :3, :3]
            ss = rot_deg(Rs[:-1], Rs[1:]) / per
            srv = np.einsum("fij,fj->fi", Rs[:-1], Rotation.from_matrix(np.swapaxes(Rs[:-1], 1, 2) @ Rs[1:]).as_rotvec())
            sacc = np.degrees(np.linalg.norm(np.diff(srv, axis=0), axis=1))
            rel = st.max() > 1.6 * ss.max() + 120
            jit.append((float(acc.max() - 1.6 * sacc.max()), role, float(acc.max()), float(sacc.max())))
        else:
            rel = False
        if st.max() > lim["flip_deg_s"] or rel:
            k = int(st.argmax())
            flip.append(f"{role} turns {f(st[k] * per, 1)} deg in one frame at {f(sc.times[k], 3)} s" + (f" (source peaks at {f(ss.max() * per, 1)})" if sc.rot_known else ""))
    w = max(steps, key=steps.get)
    add("joint_flips", ok(not flip), "; ".join(flip[:3]) or f"fastest bone {w}, {f(steps[w] * per, 1)} deg per frame, limit {f(lim['flip_deg_s'] * per, 1)}")
    if jit:
        jw = max(jit)
        limit_j = 4.0 * (30 / out_fps)
        add("jitter", ok(jw[0] <= limit_j), f"worst change of turn between frames: {jw[1]} {f(jw[2], 2)} deg, source {f(jw[3], 2)} deg; allowed 1.6 x source + {f(limit_j, 1)}")
    else:
        add("jitter", "UNKNOWN", "the source has no rotations to compare with", required=False)

    # ---------------------------------------------------------------- root
    if leg_s and leg_t:
        k = leg_t / leg_s
        hc = lambda W, i: np.mean([W[:, roles[f"thigh.{s}"][i], :3, 3] for s in "LR"], axis=0)
        ps, pt = hc(sc.src, 0)[:, [0, 2]], hc(sc.world, 1)[:, [0, 2]]
        path_s, path_t = (float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum()) for p in (ps, pt))
        num["root"] = {"leg_ratio": f(k, 5), "path_source_m": f(path_s), "path_target_m": f(path_t)}
        if path_s > 0.2 * leg_s:
            ratio = path_t / path_s
            add("root_scale", ok(abs(ratio / k - 1) <= lim["root_scale"]), f"root path {f(path_t, 3)} m against {f(path_s, 3)} m: ratio {f(ratio, 4)}, leg ratio {f(k, 4)}")
        else:
            add("root_scale", "N/A", f"the root travels only {f(path_s, 3)} m")
        dev = np.linalg.norm((pt - pt[0]) - k * (ps - ps[0]), axis=1)
        num["root"].update({"drift_end_m": f(dev[-1], 5), "drift_max_m": f(dev.max(), 5)})
        add("root_drift", ok(dev.max() <= lim["root_drift"] * leg_t), f"largest departure from the scaled source path {f(dev.max() * 1000, 2)} mm, at the end {f(dev[-1] * 1000, 2)} mm, limit {f(lim['root_drift'] * leg_t * 1000, 1)} mm")
    else:
        add("root_scale", "UNKNOWN", "no complete legs in the map")
        add("root_drift", "UNKNOWN", "no complete legs in the map")

    # ---------------------------------------------------------------- bone lengths
    worst_len = (0.0, "none")
    for i, p in enumerate(g.parents):
        if p < 0 or i == hips_node:
            continue
        d0 = np.linalg.norm(rest_native[i, :3, 3] - rest_native[p, :3, 3])
        if d0 < 1e-6:
            continue
        d = np.linalg.norm(sc.native[:, i, :3, 3] - sc.native[:, p, :3, 3], axis=1)
        worst_len = max(worst_len, (float(np.abs(d / d0 - 1).max()), g.names[i]))
    add("bone_lengths", ok(worst_len[0] <= lim["bone_length"]), f"largest change {worst_len[0] * 100:.5f} percent ({worst_len[1]})")

    # ---------------------------------------------------------------- feet
    if leg_s and leg_t and "foot.L" in roles and "foot.R" in roles:
        feet_checks(sc, lim, leg_s, leg_t, out_fps, add, num, ok)
    else:
        for n in ("foot_slide", "contact_timing", "ground_penetration", "contact_float"):
            add(n, "UNKNOWN", "no complete legs in the map")

    # ---------------------------------------------------------------- loop seam
    if spec.get("clip", {}).get("loop"):
        rots = [(n, v) for (n, p), v in g.channels.items() if p == "rotation"]
        first = np.stack([Rotation.from_quat(v[1][0]).as_matrix() for _, v in rots])
        last = np.stack([Rotation.from_quat(v[1][-1]).as_matrix() for _, v in rots])
        seam = rot_deg(first, last)
        srcseam = 0.0
        if sc.rot_known:
            sj = [roles[r][0] for r in roles]
            loc = sc.src_clip.local_at([sc.src_t0, sc.src_t0 + sc.src_dur])[:, sj, :3, :3]
            srcseam = float(rot_deg(loc[0], loc[1]).max())
        hy = sc.world[[0, -1], hips_node, 1, 3]
        nm = g.names[rots[int(seam.argmax())][0]]
        vel = []
        for _, v in rots:
            q = Rotation.from_quat(v[1])
            vel.append(np.degrees(((q[1].inv() * q[0]).inv() * (q[-2].inv() * q[-1])).magnitude()))
        num["loop_seam"] = {"max_deg": f(seam.max()), "source_max_deg": f(srcseam), "hips_height_m": f(abs(hy[1] - hy[0]), 5), "max_step_change_deg": f(max(vel))}
        add("loop_seam", ok(seam.max() <= lim["seam_deg"] and abs(hy[1] - hy[0]) <= 0.005 * (leg_t or 1)),
            f"first and last pose differ by {f(seam.max(), 3)} deg ({nm}), source by {f(srcseam, 3)} deg; hips height by {f(abs(hy[1] - hy[0]) * 1000, 2)} mm; turn rate changes by {f(max(vel), 2)} deg per frame across the seam")
    else:
        add("loop_seam", "N/A", "the clip is not declared a loop")

    # ---------------------------------------------------------------- BVH agreement
    if bvh_path is not None:
        c = I.read_bvh(bvh_path)
        W = c.world()
        common = [n for n in c.names if n in g.names]
        same_n = len(W) == len(sc.times)
        dev = max((float(np.linalg.norm(W[:, c.names.index(n), :3, 3] - sc.native[:, g.names.index(n), :3, 3], axis=1).max()) for n in common), default=9e9) * sc.ut if same_n else float("inf")
        good = same_n and len(common) > 0 and dev <= lim["bvh_m"] and abs(c.fps - out_fps) < 1e-3 * out_fps
        add("bvh_matches_glb", ok(good), f"{len(common)} joints, {len(W)} frames at {f(c.fps, 3)} fps; largest position difference " + (f"{dev * 1000:.4f} mm" if same_n else "not comparable"))
    else:
        add("bvh_matches_glb", "N/A", "no BVH given")

    req = [c for c in checks if c["required"]]
    overall = "FAIL" if any(c["status"] == "FAIL" for c in req) else "NEEDS_REVIEW" if any(c["status"] == "UNKNOWN" for c in req) else "PASS"
    return {"overall_status": overall, "visual_review": "pending", "checks": checks, "numbers": num, "limits": lim}


def ancestors(parents, i):
    out = []
    while parents[i] >= 0:
        i = parents[i]
        out.append(i)
    return out


def feet_checks(sc, lim, leg_s, leg_t, out_fps, add, num, ok):
    rows, worst, iou = [], (0.0, "no contact found"), {}
    n = len(sc.times)
    for side in "LR":
        pts = contact_points(sc, side)
        for name, (ps, pt, fl) in pts.items():
            for a, b in spans(fl):
                a2, b2 = a + (a > 0), b - (b < n - 1)  # leave out the frame at each cut
                if b2 - a2 < 1:
                    continue
                path, exc = slide_of(pt, (a2, b2))
                spath, sexc = slide_of(ps, (a2, b2))
                rows.append({"foot": side, "point": name, "from_s": f(sc.times[a2], 3), "to_s": f(sc.times[b2], 3), "path_mm": f(path * 1000, 2),
                             "excursion_mm": f(exc * 1000, 2), "excursion_legs": f(exc / leg_t, 5), "source_excursion_mm": f(sexc * 1000, 2)})
                worst = max(worst, (exc / leg_t, f"{side} {name} at {f(sc.times[a2], 2)} s"))
        # contact timing from geometry alone: the foot that is geometrically on this side of each rig at rest
        sign = 1 if side == "L" else -1
        pick = lambda rest, k: max(((rest[sc.roles[f"foot.{x}"][k], 0, 3] * sign, sc.roles[f"foot.{x}"][k]) for x in "LR"))[1]
        fs = planted(sc.src[:, pick(sc.src_rest, 0), :3, 3], out_fps, leg_s)
        ft = planted(sc.world[:, pick(sc.rest, 1), :3, 3], out_fps, leg_t)
        iou[side] = float((fs & ft).sum() / max((fs | ft).sum(), 1)) if (fs | ft).any() else None
    num["contacts"] = rows
    if rows:
        num["slide"] = {"contacts": len(rows), "max_excursion_mm": f(max(r["excursion_mm"] for r in rows), 2), "mean_excursion_mm": f(np.mean([r["excursion_mm"] for r in rows]), 2),
                        "mean_path_mm": f(np.mean([r["path_mm"] for r in rows]), 2), "max_excursion_legs": f(worst[0], 5)}
        add("foot_slide", ok(worst[0] <= lim["slide"]), f"{len(rows)} contacts, worst {f(worst[0] * leg_t * 1000, 2)} mm = {f(worst[0] * 100, 2)} percent of leg ({worst[1]}), limit {f(lim['slide'] * 100, 2)} percent; "
            f"mean {num['slide']['mean_excursion_mm']} mm")
    else:
        add("foot_slide", "UNKNOWN", "no foot contact was detected in the source")
    if None in iou.values():
        add("contact_timing", "UNKNOWN", "a foot never touches the ground on either rig")
    else:
        add("contact_timing", ok(min(iou.values()) >= lim["contact_iou"]), f"overlap of source and target contact by geometric side: left {f(iou['L'], 3)}, right {f(iou['R'], 3)}, limit {lim['contact_iou']}")
        num["contact_iou"] = {k: f(v) for k, v in iou.items()}

    own = {}
    for side in "LR":
        tf = sc.roles[f"foot.{side}"][1]
        own[side] = [i for i in range(len(sc.g.names)) if i == tf or is_under(sc.g.parents, i, tf)]
    if sc.verts.shape[1]:
        low = sc.verts[..., 1].min(1) - sc.ground
        k = int(low.argmin())
        who = sc.g.names[sc.dom[int(sc.verts[k, :, 1].argmin())]]
        what = "skinned mesh"
        foot_low = {s: sc.verts[:, np.isin(sc.dom, own[s]), 1].min(1) - sc.ground for s in "LR"}
    else:
        # no mesh: compare joints with their own rest height
        mapped = [j for s in "LR" for j in own[s]]
        rel = sc.world[:, mapped, 1, 3] - np.minimum(sc.rest[mapped, 1, 3], 1e9)
        low = rel.min(1)
        k = int(low.argmin())
        who, what = sc.g.names[mapped[int(rel[k].argmin())]], "foot joints below their rest height"
        foot_low = {s: (sc.world[:, own[s], 1, 3] - sc.rest[own[s], 1, 3]).min(1) for s in "LR"}
    depth = max(0.0, float(-low.min()))
    num["penetration_mm"] = f(depth * 1000, 2)
    add("ground_penetration", ok(depth <= lim["penetration"] * leg_t), f"{what}: deepest {f(depth * 1000, 2)} mm ({who} at {f(sc.times[k], 2)} s), limit {f(lim['penetration'] * leg_t * 1000, 1)} mm")
    flo = []
    for side in "LR":
        pts = contact_points(sc, side)
        on = np.any([p[2] for p in pts.values()], axis=0)
        on = ndimage.binary_erosion(on, np.ones(3), border_value=1)
        if on.any():
            flo.append(float(foot_low[side][on].max()))
    if flo:
        num["float_mm"] = f(max(flo) * 1000, 2)
        add("contact_float", ok(max(flo) <= lim["float"] * leg_t), f"lowest point of a foot in contact is at most {f(max(flo) * 1000, 2)} mm above ground, limit {f(lim['float'] * leg_t * 1000, 1)} mm")
    else:
        add("contact_float", "UNKNOWN", "no foot contact was detected in the source")

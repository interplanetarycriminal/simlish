"""The retarget itself: rest-pose alignment, rotation transfer, scaled root motion, optional contact locking."""
import numpy as np

from . import BadInput
from . import quat as Q
from .contacts import DEFAULTS, detect, runs
from .load import DEFAULT_ALIGN, NEXT, split_role
from .skeleton import Motion

UP = np.array([0.0, 1.0, 0.0])


# ------------------------------------------------------------------------- map and rest-pose alignment

def resolve_map(spec, src, tgt):
    """Resolve names to joints and compute each bone's rest offset A (canonical global rotation applied to the
    target's rest pose so that it takes the source's rest pose)."""
    out, by_role = [], {}
    for e in spec["map"]:
        base, side = split_role(e["role"])
        m = {"role": e["role"], "base": base, "side": side, "source": e["source"], "target": e.get("target"),
             "s": src.motion.skel.index(e["source"]),
             "t": tgt.skel.index(e["target"]) if e.get("target") else None,
             "align": e.get("align", DEFAULT_ALIGN[base]), "explicit": e.get("rest_offset"), "tilt_gain": e.get("tilt_gain", 1.0)}
        if m["tilt_gain"] != 1.0 and (base != "foot" or not isinstance(m["tilt_gain"], (int, float)) or not 0 <= m["tilt_gain"] <= 1):
            raise BadInput(f"tilt_gain on {e['role']} must be 0 to 1, and only feet take one")
        if m["align"] not in ("none", "direction", "yaw", "inherit"):
            raise BadInput(f"align for {e['role']} must be none, direction, yaw or inherit")
        out.append(m)
        by_role[e["role"]] = m

    def child(m):
        nxt = NEXT.get(m["base"])
        return by_role.get(f"{nxt}.{m['side']}") if nxt else None

    tsk = tgt.skel
    for m in sorted((m for m in out if m["t"] is not None), key=lambda m: m["t"]):
        m["child"] = child(m)
        A = Q.IDENTITY
        c = m["child"]
        if m["explicit"] is not None:
            A, m["align"] = parse_offset(m["explicit"], m["role"]), "explicit"
        elif m["align"] == "inherit":
            up = next((by for by in (next((x for x in out if x["t"] == a), None) for a in tsk.ancestors(m["t"])) if by), None)
            A = up["A"] if up else Q.IDENTITY
        elif m["align"] in ("direction", "yaw"):
            if c is None or c["t"] is None:
                if m["align"] == "direction":
                    raise BadInput(f"{m['role']} is aligned by direction but {NEXT.get(m['base'])}.{m['side']} is not mapped")
            else:
                ds = src.ref_p[c["s"]] - src.ref_p[m["s"]]
                dt = tgt.ref_p[c["t"]] - tgt.ref_p[m["t"]]
                if m["align"] == "yaw":  # feet: keep the sole flat, match only the heading
                    ds, dt = ds * [1, 0, 1], dt * [1, 0, 1]
                if min(np.linalg.norm(ds), np.linalg.norm(dt)) > 1e-9:
                    A = Q.between(dt, ds)
        m["A"] = A
        m["align_deg"] = float(np.degrees(Q.angle(A)))
    return out, by_role


def parse_offset(o, role):
    try:
        if "quat" in o:
            q = np.array(o["quat"], float)
            assert q.shape == (4,) and abs(np.linalg.norm(q) - 1) < 1e-3
            return Q.normalize(q)
        order = o.get("order", "XYZ")
        assert sorted(order) == ["X", "Y", "Z"]
        return Q.from_euler(order, np.radians(np.array(o["euler_deg"], float)))
    except (KeyError, TypeError, ValueError, AssertionError):
        raise BadInput(f'rest_offset of {role} must be {{"quat": [x,y,z,w]}} or {{"euler_deg": [..], "order": "XYZ"}}')


def leg_length(ref_p, by_role, key):
    tot = []
    for s in ("L", "R"):
        j = [by_role.get(f"{b}.{s}", {}).get(key) for b in ("thigh", "shin", "foot")]
        if None in j:
            return None
        tot.append(np.linalg.norm(ref_p[j[1]] - ref_p[j[0]]) + np.linalg.norm(ref_p[j[2]] - ref_p[j[1]]))
    return float(np.mean(tot))


# ------------------------------------------------------------------------- poses on the target

def pose(sk, gs, want, hips, hips_pos):
    """Forward pass on the target. want {joint: (F,4) global rotation}; hips gets a global position."""
    F = len(hips_pos)
    J = len(sk.names)
    gp, gr = np.empty((F, J, 3)), np.empty((F, J, 4))
    lt, lr = sk.rest_motion(F)
    for j, p in enumerate(sk.parents):
        pr = gr[:, p] if p >= 0 else np.tile(Q.IDENTITY, (F, 1))
        pp, ps = (gp[:, p], gs[p]) if p >= 0 else (np.zeros((F, 3)), 1.0)
        if j in want:
            lr[:, j] = Q.mul(Q.conj(pr), want[j])
        gr[:, j] = Q.mul(pr, lr[:, j])
        if j == hips:
            lt[:, j] = Q.rotate(Q.conj(pr), hips_pos - pp) / ps
        gp[:, j] = pp + Q.rotate(pr, lt[:, j] * ps)
    return gp, gr, lt, lr


def two_bone(H, K, A, T, pole, reach=0.999):
    """Analytic two-bone IK. H hip, K knee, A ankle, T wanted ankle, pole = direction the knee points. All (F,3).
    Returns the new knee, the new ankle and how far the target was out of reach."""
    la, lb = np.linalg.norm(K - H, axis=1), np.linalg.norm(A - K, axis=1)
    d_vec = T - H
    d = np.linalg.norm(d_vec, axis=1)
    lo, hi = np.abs(la - lb) * 1.001 + 1e-9, (la + lb) * reach
    dc = np.clip(d, lo, hi)
    u = d_vec / np.maximum(d, 1e-12)[:, None]
    n = pole - (pole * u).sum(1, keepdims=True) * u
    n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    cos = np.clip((la ** 2 + dc ** 2 - lb ** 2) / (2 * la * dc), -1, 1)
    sin = np.sqrt(1 - cos ** 2)
    knee = H + (la * cos)[:, None] * u + (la * sin)[:, None] * n
    return knee, H + dc[:, None] * u, np.abs(d - dc)


# ------------------------------------------------------------------------- the bake

class Bake:
    pass


def tile(motion, pad):
    """Extend a loopable clip by `pad` cycles on each side: the root takes the per-cycle yaw and travel."""
    sk, F = motion.skel, motion.frames
    roots = [j for j, p in enumerate(sk.parents) if p < 0]
    _, gr, _ = motion.fk()
    lt, lr = [], []
    for c in range(-pad, pad + 1):
        t, r = motion.lt.copy(), motion.lr.copy()
        for j in roots:
            turn = Q.mul(gr[-1, j], Q.conj(gr[0, j]))
            yaw = Q.axis_angle(UP, 2 * np.arctan2(turn[1], turn[3]))
            step = lambda p: Q.rotate(yaw, p - motion.lt[0, j]) + motion.lt[-1, j] * [1, 0, 1] + motion.lt[0, j] * [0, 1, 0]
            back = lambda p: Q.rotate(Q.conj(yaw), p - motion.lt[-1, j] * [1, 0, 1] - motion.lt[0, j] * [0, 1, 0]) + motion.lt[0, j]
            for _ in range(abs(c)):
                t[:, j] = step(t[:, j]) if c > 0 else back(t[:, j])
                r[:, j] = Q.mul(yaw if c > 0 else Q.conj(yaw), r[:, j])
        keep = slice(0, F - 1) if c < pad else slice(0, F)
        lt.append(t[keep])
        lr.append(r[keep])
    lr = np.concatenate(lr)
    lr = np.stack([Q.continuous(lr[:, j]) for j in range(lr.shape[1])], 1)
    return Motion(sk, np.concatenate(lt), lr, motion.fps)


def bake(spec, src, tgt):
    entries, by_role = resolve_map(spec, src, tgt)
    mapped = [m for m in entries if m["t"] is not None]
    hips = by_role["hips"]["t"]
    tsk = tgt.skel
    loop = bool(spec.get("clip", {}).get("loop", False))
    fps = float(spec.get("output", {}).get("fps", src.motion.fps))
    if not fps > 0:
        raise BadInput("output.fps must be positive")
    motion, dur = src.motion, src.motion.duration
    n_out = int(np.floor(dur * fps + 1e-6)) + 1
    k0 = 0
    if loop:
        motion = tile(src.motion, 1)
        k0 = int(np.floor(min(dur, 1.0) * fps))
    t_src0 = dur if loop else 0.0
    ks = np.arange(-k0, n_out + k0)
    if loop:
        ks = ks[ks / fps <= 2 * dur + 1e-6]
    times = ks / fps + t_src0
    lt, lr = motion.resample(times)
    gp_s, gr_s, _ = motion.skel.fk(lt, lr)
    F = len(times)

    # rotations: D(t) = Gs(t) Gs_rest^-1, then Gt(t) = D(t) A Gt_rest
    want = {}
    for m in mapped:
        D = Q.mul(gr_s[:, m["s"]], Q.conj(src.ref_r[m["s"]]))
        if m["tilt_gain"] != 1.0:  # swing-twist about up: keep the heading, scale the tilt
            yaw = Q.normalize(D * [0, 1, 0, 1])
            tilt = Q.mul(D, Q.conj(yaw))
            D = Q.mul(Q.slerp(np.tile(Q.IDENTITY, (F, 1)), tilt, np.full(F, m["tilt_gain"])), yaw)
        want[m["t"]] = Q.mul(Q.mul(D, m["A"]), tgt.ref_r[m["t"]])

    # root motion
    leg_s, leg_t = leg_length(src.ref_p, by_role, "s"), leg_length(tgt.ref_p, by_role, "t")
    root = spec.get("root", {})
    mode = root.get("scale", "leg_length")
    if mode == "leg_length":
        if not leg_s or not leg_t:
            raise BadInput('root.scale "leg_length" needs thigh, shin and foot on both sides; give a number instead')
        k = leg_t / leg_s
    elif mode == "none":
        k = 1.0
    elif isinstance(mode, (int, float)) and not isinstance(mode, bool) and mode > 0:
        k = float(mode)
    else:
        raise BadInput('root.scale must be "leg_length", "none" or a positive number')

    cfg = {**DEFAULTS, **{a: b for a, b in spec.get("contacts", {}).items() if a in DEFAULTS}}
    full_p, _, _ = motion.fk()
    contacts = {}
    if leg_s:
        for s in ("L", "R"):
            for base in ("foot", "toe"):
                m = by_role.get(f"{base}.{s}")
                if m:
                    flags, planted = detect(full_p[:, m["s"]], motion.fps, leg_s, cfg)
                    # an output frame is in contact when the source frames around it are
                    x = np.clip(times * motion.fps, 0, motion.frames - 1)
                    at = flags[np.floor(x + 1e-6).astype(int)] & flags[np.ceil(x - 1e-6).astype(int)]
                    contacts[f"{base}.{s}"] = {"flags": at, "planted": planted}

    pos0 = np.tile(tgt.ref_p[hips], (F, 1))
    if leg_s and leg_t:
        th = [by_role[f"thigh.{s}"] for s in "LR"]
        hc_s = np.mean([gp_s[:, m["s"]] for m in th], axis=0)
        ank_s = np.mean([contacts[f"foot.{s}"]["planted"] for s in "LR"])
        ank_t = np.mean([tgt.ref_p[by_role[f"foot.{s}"]["t"], 1] for s in "LR"]) - tgt.ground
        gp, _, _, _ = pose(tsk, tgt.ref_s, want, hips, pos0)
        hc_t = np.mean([gp[:, m["t"]] for m in th], axis=0)
        offset = np.array([0.0, tgt.ground + ank_t - k * ank_s, 0.0])
        hips_pos = pos0 + k * hc_s + offset - hc_t
    else:
        ps = gp_s[:, by_role["hips"]["s"]]
        hips_pos = pos0 + k * (ps - src.ref_p[by_role["hips"]["s"]])
        offset = tgt.ref_p[hips] - k * src.ref_p[by_role["hips"]["s"]]

    b = Bake()
    b.entries, b.by_role, b.k, b.leg_s, b.leg_t, b.fps, b.loop = entries, by_role, k, leg_s, leg_t, fps, loop
    b.root_mode, b.contact_cfg, b.offset = mode, cfg, offset
    b.toe_points = {}
    b.lock = {"requested": bool(spec.get("contacts", {}).get("lock", False)), "applied": False}
    gp, gr, lt_t, lr_t = pose(tsk, tgt.ref_s, want, hips, hips_pos)
    if b.lock["requested"]:
        if not (leg_s and leg_t):
            raise BadInput("contacts.lock needs thigh, shin and foot on both sides")
        flat = bool(spec.get("contacts", {}).get("flatten_toes", src.kind == "joint-track"))
        hips_pos, want = lock(b, spec, tgt, want, hips, hips_pos, gp, gr, contacts, fps, flat)
        gp, gr, lt_t, lr_t = pose(tsk, tgt.ref_s, want, hips, hips_pos)
    sel = slice(k0, k0 + n_out)
    b.times = np.arange(n_out) / fps
    b.gp, b.gr = gp[sel], gr[sel]
    b.local_r = {m["t"]: Q.continuous(Q.normalize(lr_t[sel, m["t"]])) for m in mapped}
    b.root_t = lt_t[sel, hips]
    b.hips = hips
    b.contacts = {key: [(float(b.times[a]), float(b.times[e])) for a, e in runs(c["flags"][sel])] for key, c in contacts.items()}
    return b


# ------------------------------------------------------------------------- contact locking

def toe_point(spec, tgt, by_role, side):
    """The front contact point of a target foot, in the foot's own rest orientation (canonical offset from the ankle)."""
    ankle = by_role[f"foot.{side}"]["t"]
    given = spec.get("contacts", {}).get("toe_point", {}).get(side)
    if given is not None:
        return np.array(given, float), "spec"
    toe = by_role.get(f"toe.{side}")
    if toe and toe["t"] is not None:
        return tgt.ref_p[toe["t"]] - tgt.ref_p[ankle], "toe joint"
    own = [j for j in range(len(tgt.skel.names)) if j == ankle or ankle in tgt.skel.ancestors(j)]
    v = tgt.verts[np.isin(tgt.vert_joint, own)]
    if len(v):
        sole = v[v[:, 1] < tgt.ground + 0.25 * (tgt.ref_p[ankle, 1] - tgt.ground)]
        if len(sole):
            tip = sole[sole[:, 2].argmax()]
            return np.array([sole[sole[:, 2] > tip[2] - 1e-3][:, 0].mean(), tgt.ground, tip[2]]) - tgt.ref_p[ankle], "front of the sole"
    return None, "none"


def hermite(c0, c1, m0, m1, n):
    """n interior samples of a cubic between c0 and c1, slopes per frame."""
    u = (np.arange(1, n + 1) / (n + 1))[:, None]
    T = n + 1
    return ((2 * u ** 3 - 3 * u ** 2 + 1) * c0 + (u ** 3 - 2 * u ** 2 + u) * T * m0
            + (-2 * u ** 3 + 3 * u ** 2) * c1 + (u ** 3 - u ** 2) * T * m1)


def correction(a_free, Rf, v, on_ankle, on_toe, h_ankle, h_toe):
    """Ankle correction (F,3) that pins the active contact point during each stance and eases between stances."""
    F = len(a_free)
    if v is None:
        on_toe = np.zeros(F, bool)
        v = np.zeros(3)
    foot_v = Q.rotate(Rf, v)
    stance = on_ankle | on_toe
    c = np.zeros((F, 3))
    eps = runs(stance)
    for f0, f1 in eps:
        res, pin, active = np.empty((f1 - f0 + 1, 3)), None, None
        prev = a_free[f0]
        for f in range(f0, f1 + 1):
            now = "toe" if on_toe[f] else "ankle"
            if now != active:
                active = now
                pin = prev + (foot_v[f] if now == "toe" else 0)
                pin[1] = h_toe if now == "toe" else h_ankle
            prev = pin - (foot_v[f] if active == "toe" else 0)
            res[f - f0] = prev
        shift = (a_free[f0:f1 + 1] - res).mean(0) * [1, 0, 1]
        c[f0:f1 + 1] = res + shift - a_free[f0:f1 + 1]
    slope = lambda f, g: (c[g] - c[f]) / max(g - f, 1)
    if not eps:
        return c, eps
    for (a0, a1), (b0, b1) in zip(eps[:-1], eps[1:]):
        n = b0 - a1 - 1
        c[a1 + 1:b0] = hermite(c[a1], c[b0], slope(max(a1 - 1, a0), a1), slope(b0, min(b0 + 1, b1)), n)
    f0, f1 = eps[0][0], eps[-1][1]
    if f0 > 0:
        c[:f0] = hermite(np.zeros(3), c[f0], np.zeros(3), slope(f0, min(f0 + 1, eps[0][1])), f0)
    if f1 < F - 1:
        n = F - 1 - f1
        c[f1 + 1:] = hermite(c[f1], np.zeros(3), slope(max(f1 - 1, eps[-1][0]), f1), np.zeros(3), n)
    return c, eps


def toes_flat(tgt, foot, toe, foot_r, on, fps):
    """Toe rotations that lie flat along the foot's heading while the toe is planted, easing back to the foot's own
    tilt. Joint positions carry no toe rotation, so without this the toes follow the foot into the floor at heel-off."""
    F = len(on)
    D = Q.mul(foot_r, Q.conj(tgt.ref_r[foot]))
    yaw = Q.normalize(D * [0, 1, 0, 1])
    far = np.array([min((abs(f - a) for a in np.flatnonzero(on)), default=F) for f in range(F)]) / fps
    u = np.clip(1 - far / 0.18, 0, 1)
    d = Q.slerp(D, yaw, u * u * (3 - 2 * u))
    return Q.mul(d, tgt.ref_r[toe])


def lock(b, spec, tgt, want, hips, hips_pos, gp, gr, contacts, fps, flat_toes):
    by_role = b.by_role
    F = len(hips_pos)
    goals, need = {}, np.zeros(F)
    for s in ("L", "R"):
        foot = by_role[f"foot.{s}"]["t"]
        v_rest, how = toe_point(spec, tgt, by_role, s)
        b.toe_points[s] = {"offset": v_rest, "from": how}
        v = None if v_rest is None else Q.rotate(Q.conj(tgt.ref_r[foot]), v_rest)
        on_ankle = contacts[f"foot.{s}"]["flags"]
        on_toe = contacts[f"toe.{s}"]["flags"] if f"toe.{s}" in contacts else np.zeros(F, bool)
        h_ankle = tgt.ref_p[foot, 1]
        h_toe = h_ankle + (v_rest[1] if v_rest is not None else 0.0)
        c, eps = correction(gp[:, foot], gr[:, foot], v, on_ankle, on_toe, h_ankle, h_toe)
        goals[s] = (gp[:, foot] + c, on_ankle | on_toe, eps)
        toe = by_role.get(f"toe.{s}")
        if flat_toes and toe and toe["t"] is not None:
            want = {**want, toe["t"]: toes_flat(tgt, foot, toe["t"], gr[:, foot], on_toe, fps)}
    # lower the pelvis where a pinned foot would be out of reach
    reach = 0.998
    for s, (goal, stance, _) in goals.items():
        th, sh, ft = (by_role[f"{x}.{s}"]["t"] for x in ("thigh", "shin", "foot"))
        L = np.linalg.norm(gp[0, sh] - gp[0, th]) + np.linalg.norm(gp[0, ft] - gp[0, sh])
        d = goal - gp[:, th]
        flat = (d[:, 0] ** 2 + d[:, 2] ** 2)
        drop = -d[:, 1] - np.sqrt(np.maximum((reach * L) ** 2 - flat, 0))
        need = np.maximum(need, np.where(stance, np.maximum(drop, 0), 0))
    w = max(2, int(round(0.12 * fps)))
    top = np.array([need[max(0, f - w):f + w + 1].max() for f in range(F)])  # moving maximum, then a smooth average:
    ker = np.hanning(2 * w + 3)[1:-1]                                        # never below what any frame needs
    pad = np.pad(top, w, mode="edge")
    drop = np.convolve(pad, ker / ker.sum(), mode="valid")
    hips_pos = hips_pos - drop[:, None] * UP
    gp2, gr2, _, _ = pose(tgt.skel, tgt.ref_s, want, hips, hips_pos)
    want = dict(want)
    miss = 0.0
    for s, (goal, stance, eps) in goals.items():
        th, sh, ft = (by_role[f"{x}.{s}"]["t"] for x in ("thigh", "shin", "foot"))
        H, K, A = gp2[:, th], gp2[:, sh], gp2[:, ft]
        ahead = Q.rotate(Q.mul(gr2[:, th], Q.conj(tgt.ref_r[th])), np.array([0.0, 0.0, 1.0]))
        u = (A - H) / np.linalg.norm(A - H, axis=1, keepdims=True)
        bend = (K - H) - ((K - H) * u).sum(1, keepdims=True) * u
        leg = np.linalg.norm(K - H, axis=1, keepdims=True) + np.linalg.norm(A - K, axis=1, keepdims=True)
        knee, ankle, out = two_bone(H, K, A, goal, bend + 0.03 * leg * ahead)
        want[th] = Q.mul(Q.between(K - H, knee - H), gr2[:, th])
        want[sh] = Q.mul(Q.between(A - K, ankle - knee), gr2[:, sh])
        want[ft] = gr2[:, ft]
        miss = max(miss, float(out[stance].max()) if stance.any() else 0.0)
    b.lock.update({"applied": True, "pelvis_drop_max_m": float(drop.max()), "unreached_max_m": miss,
                   "episodes": {s: len(g[2]) for s, g in goals.items()},
                   "toes_flattened": flat_toes,
                   "toe_contact_point": {s: p["from"] for s, p in b.toe_points.items()}})
    return hips_pos, want

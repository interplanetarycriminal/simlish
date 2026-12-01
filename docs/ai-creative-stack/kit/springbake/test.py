#!/usr/bin/env python3
"""Test springbake: the solver against closed forms, the bake against its own measurements, a second player (Three.js in
headless Chrome), and planted defects. Writes out/result.json."""
import copy
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from scipy.linalg import eigh
from scipy.special import ellipk

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import springbake as sb  # noqa: E402
import gltfio as gl  # noqa: E402
import lamplighter as lamp  # noqa: E402

CHECKS, NUM = [], {}
CFG = json.loads((HERE / "cloak.example.json").read_text(encoding="utf-8"))


def ok(name, cond, detail=""):
    CHECKS.append({"name": name, "pass": bool(cond), "detail": str(detail)})
    print(("PASS " if cond else "FAIL ") + name + (f"  {detail}" if detail != "" else ""), flush=True)


def solver(L, k=0.0, c=0.0, bend=0.0, drag=0.0, g=9.81, inertia=None, **kw):
    L = np.atleast_2d(np.asarray(L, float))
    one = np.ones_like(L)
    return sb.Solver(L, one > 0, np.tile([0, -1.0, 0], L.shape + (1,)), one * k, one * c, one * drag, one, one * np.inf, one * 0, (0, -g, 0), bend=bend, inertia=inertia, **kw)


P0, R0 = np.zeros((1, 3)), np.eye(3)[None]


def qr(n):
    return np.tile(np.eye(3), (1, n, 1, 1))


def pose(s, angles):
    """Place a planar chain at absolute angles from straight down."""
    s.x[0, 0] = 0
    for k, a in enumerate(angles):
        s.x[0, k + 1] = s.x[0, k] + s.L[0, k] * np.array([math.sin(a), -math.cos(a), 0])


def release(s, h, n):
    """Give the Verlet velocity the value it has half a step before rest."""
    a = s.forces(s.x, s.v, P0 * 0, R0, P0 * 0, qr(n))
    x0 = s.x.copy()
    x = s.x.copy()
    x[:, 1:] += 0.5 * a * h * h
    s.rods(x, sb.unit(x0[:, 1:] - x0[:, :-1]))
    s.v = -(x[:, 1:] - x0[:, 1:]) / h
    s.v_prev = 3 * s.v


def run(s, n, steps, h):
    out = np.empty((steps + 1, n))
    for i in range(steps + 1):
        d = s.x[0, 1:] - s.x[0, :-1]
        out[i] = np.arctan2(d[:, 0], -d[:, 1])
        s.step(h, P0, R0, qr(n), None, None)
    return out


def physics():
    # 1. damped pendulum against the closed form, two damping levels and a tenth of the angle
    for label, kw in (("light", {}), ("heavy", {"damping": 6.0, "stiffness": 2.0}), ("tiny_angle", {"theta0_deg": 0.2})):
        t, th, ex = sb.pendulum(480, **kw)
        e = float(np.abs(th - ex).max() / ex[0])
        NUM[f"pendulum_{label}_max_error_fraction"] = e
        ok(f"pendulum_closed_form_{label}", e < (3e-4 if label != "tiny_angle" else 1e-4), f"largest error {e * 100:.4f} percent of the release angle over {t[-1]:.0f} s")
    # the comparison has teeth: 2 percent too much gravity, or 5 percent too much damping, must miss
    t, th, _ = sb.pendulum(480, gravity=9.81 * 1.02)
    e1 = float(np.abs(th - sb.pendulum(480)[2]).max() / th[0])
    t, th, _ = sb.pendulum(480, damping=1.2 * 1.05)
    e2 = float(np.abs(th - sb.pendulum(480)[2]).max() / th[0])
    ok("control_wrong_gravity_and_damping_are_seen", e1 > 0.02 and e2 > 0.005, f"errors {e1:.3f} and {e2:.3f} against a tolerance of 0.0003")
    # 2. large swing: period from the complete elliptic integral
    th0, L, h = math.radians(90), 0.4, 1 / 480
    s = solver([[L]])
    s.start(P0, R0, qr(1))
    pose(s, [th0])
    release(s, h, 1)
    a = run(s, 1, 480 * 12, h)[:, 0]
    z = np.nonzero(np.diff(np.sign(a)))[0]
    tz = (z + a[z] / (a[z] - a[z + 1])) * h
    T, want = 2 * np.diff(tz).mean(), 4 * math.sqrt(L / 9.81) * ellipk(math.sin(th0 / 2) ** 2)
    NUM["period_90deg"] = {"measured": T, "elliptic": want}
    ok("large_swing_period", abs(T / want - 1) < 1e-4, f"{T:.6f} s vs {want:.6f} s")
    # second order: halving the step cuts the period error about fourfold
    errs = []
    for hz in (120, 240):
        s = solver([[L]])
        s.start(P0, R0, qr(1))
        pose(s, [th0])
        release(s, 1 / hz, 1)
        a = run(s, 1, hz * 12, 1 / hz)[:, 0]
        z = np.nonzero(np.diff(np.sign(a)))[0]
        errs.append(abs(2 * np.diff((z + a[z] / (a[z] - a[z + 1])) / hz).mean() / want - 1))
    ok("second_order", 3.3 < errs[0] / errs[1] < 4.8, f"error ratio {errs[0] / errs[1]:.2f} for half the step")
    # 3. three coupled bones with joint springs: frequencies from an independent Lagrangian eigenproblem
    Ls, m, g, ks = np.array([0.3, 0.2, 0.25]), 1.0, 9.81, np.array([4.0, 6.0, 3.0])
    kap = ks * Ls**2
    n = 3
    M = np.array([[m * Ls[i] * Ls[j] * (n - max(i, j)) for j in range(n)] for i in range(n)])
    K = np.diag([m * g * Ls[i] * (n - i) for i in range(n)])
    for i in range(n):
        K[i, i] += kap[i]
        if i:
            K[i - 1, i - 1] += kap[i]
            K[i, i - 1] -= kap[i]
            K[i - 1, i] -= kap[i]
    w2, V = eigh(K, M)
    h = 1 / 960
    worst = 0
    for mode in range(n):
        s = solver([Ls], k=ks[None])
        s.start(P0, R0, qr(n))
        pose(s, 0.004 * V[:, mode] / np.abs(V[:, mode]).max())
        release(s, h, n)
        a = run(s, n, 960 * 6, h) @ M @ V[:, mode]
        z = np.nonzero(np.diff(np.sign(a)))[0]
        f = math.pi / np.diff((z + a[z] / (a[z] - a[z + 1])) * h).mean()
        worst = max(worst, abs(f / math.sqrt(w2[mode]) - 1))
        NUM.setdefault("modes_rad_s", []).append([f, math.sqrt(w2[mode])])
    ok("three_bone_normal_modes", worst < 1e-3, f"{', '.join(f'{a:.3f}/{b:.3f}' for a, b in NUM['modes_rad_s'])} rad/s measured/exact")
    # 4. no dissipation, no drift
    s = solver([Ls], k=ks[None])
    s.start(P0, R0, qr(n))
    pose(s, [1.2, 0.3, -0.8])
    h = 1 / 960
    release(s, h, n)
    E, dl = [], 0.0
    xp = s.x.copy()
    for i in range(960 * 10):
        s.step(h, P0, R0, qr(n), None, None)
        v = (s.x[0, 1:] - xp[0, 1:]) / h
        mid = (s.x[0] + xp[0]) / 2
        d = sb.unit(mid[1:] - mid[:-1])
        ang = np.arctan2(d[:, 0], -d[:, 1])
        rel = np.diff(np.concatenate([[0], ang]))
        E.append(0.5 * (v * v).sum() + g * mid[1:, 1].sum() + (kap * (1 - np.cos(rel))).sum())
        dl = max(dl, float(np.abs(np.linalg.norm(np.diff(s.x[0], axis=0), axis=1) - Ls).max()))
        xp = s.x.copy()
    E = np.array(E)
    drift = float(abs(E[-960:].mean() - E[:960].mean()) / np.ptp([g * (-0.3 * 3 - 0.2 * 2 - 0.25), g * (0.3 * 3 + 0.2 * 2 + 0.25)]))
    NUM["energy_drift_fraction_10s"] = drift
    ok("energy_conserved_three_bones_10s", drift < 2e-3, f"{drift * 100:.4f} percent of the potential range")
    ok("rod_lengths_exact_in_the_solver", dl < 1e-12, f"{dl:.1e} m")
    # 5. shaken base: steady-state amplitude of the driven damped pendulum
    L, k, c, A, Om = 0.35, 5.0, 2.0, 0.002, 4.0
    w0 = math.sqrt(9.81 / L + k)
    want = (A * Om**2 / L) / math.sqrt((w0**2 - Om**2) ** 2 + (c * Om) ** 2)
    s = solver([[L]], k=k, c=c)
    s.start(P0, R0, qr(1))
    h, th = 1 / 480, []
    for i in range(1, 480 * 16):
        p = np.array([[A * math.sin(Om * i * h), 0, 0]])
        s.step(h, p, R0, qr(1), None, None)
        th.append(math.atan2(s.x[0, 1, 0] - p[0, 0], -(s.x[0, 1, 1])))
    got = max(np.abs(th[-480 * 5:]))
    ok("driven_base_amplitude", abs(got / want - 1) < 2e-3, f"{got:.6f} vs {want:.6f} rad")
    # 6. abrupt stop: overshoot and settle time against the closed form, through the same measuring code the gate uses
    L, k, c, V = 0.4, 20.0, 2.2, 0.08
    w0 = math.sqrt(9.81 / L + k)
    wd = math.sqrt(w0**2 - c * c / 4)
    s = solver([[L]], k=k, c=c)
    s.start(P0, R0, qr(1))
    h, T, stop = 1 / 480, 8.0, 1.0
    s.v[:], s.v_prev[:], s.v0_prev[:] = [V, 0, 0], [V, 0, 0], [V, 0, 0]
    e, t = [], []
    for i in range(1, int(T / h)):
        p = np.array([[V * min(i * h, stop), 0, 0]])
        s.step(h, p, R0, qr(1), None, None)
        e.append(s.x[0, 1] - p[0])
        t.append(i * h)
    st = sb.settle_stats(np.array(e), np.array(t), stop, 0.05)
    zeta = c / (2 * w0)
    over = math.exp(-math.pi * zeta / math.sqrt(1 - zeta**2))
    # settle: last time |theta| exceeds 5 percent of the first peak, from the closed form on a fine grid
    tt = np.linspace(0, 6, 600001)
    y = np.exp(-c * tt / 2) * np.sin(wd * tt)
    want_s = tt[np.nonzero(np.abs(y) > 0.05 * y.max())[0][-1]]
    NUM["abrupt_stop"] = {"overshoot": [st["overshoot"], over], "settle_s": [st["settle_s"], float(want_s)], "peak_m": [st["peak_m"], float(V / wd * y.max())]}
    ok("abrupt_stop_overshoot_and_settle", abs(st["overshoot"] - over) < 0.004 and abs(st["settle_s"] - want_s) < 0.01 and abs(st["peak_m"] / (V / wd * y.max()) - 1) < 0.01, NUM["abrupt_stop"])
    # 7. resting on a sphere: head beside it, the bone capsule must end tangent. Geometry gives the angle.
    s = solver([[0.5]], c=8.0, friction=0.0)
    s.radius[:] = 0.02
    s.limit[:] = np.inf
    s.start(P0, R0, qr(1))
    pose(s, [math.radians(70)])
    cen, rad = np.array([0.12, -0.40, 0]), 0.15
    col = (cen[None], cen[None], np.array([rad]))
    for i in range(480 * 6):
        s.step(1 / 480, P0, R0, qr(1), col, col)
    got = math.atan2(s.x[0, 1, 0], -s.x[0, 1, 1])
    D, need = np.linalg.norm(cen), rad + 0.02
    want = math.atan2(cen[0], -cen[1]) + (math.asin(need / D) if 0.5 >= math.sqrt(D * D - need * need) else math.acos((0.25 + D * D - need * need) / (2 * 0.5 * D)))
    ok("rests_tangent_to_a_sphere", abs(got - want) < 2e-4, f"{math.degrees(got):.4f} vs {math.degrees(want):.4f} degrees")
    # 8. a deep overlap must not launch the bone
    s = solver([[0.5]], c=0.5)
    s.start(P0, R0, qr(1))
    col = (np.array([[0.02, -0.45, 0]]),) * 2 + (np.array([0.2]),)
    top = 0
    for i in range(480 * 3):
        s.step(1 / 480, P0, R0, qr(1), col, col)
        top = max(top, math.degrees(math.atan2(abs(s.x[0, 1, 0]), -s.x[0, 1, 1])))
    ok("deep_overlap_does_not_launch", top < 32, f"highest swing {top:.1f} degrees, tangent at {math.degrees(math.asin(0.2 / math.hypot(0.02, 0.45)) + math.atan2(0.02, 0.45)):.1f}")
    # 9. segment distance against brute force
    rng = np.random.default_rng(3)
    S = rng.uniform(-1, 1, (400, 4, 3))
    S[:40, 1] = S[:40, 0]                                   # points
    S[40:80, 3] = S[40:80, 2] + (S[40:80, 1] - S[40:80, 0])  # parallel
    ca, cb = sb.segment_closest(S[:, 0], S[:, 1], S[:, 2], S[:, 3])
    u = np.linspace(0, 1, 241)
    A = S[:, 0, None] + (S[:, 1] - S[:, 0])[:, None] * u[None, :, None]
    B = S[:, 2, None] + (S[:, 3] - S[:, 2])[:, None] * u[None, :, None]
    brute = np.array([np.linalg.norm(a[:, None] - b[None], axis=2).min() for a, b in zip(A, B)])
    d = np.linalg.norm(ca - cb, axis=1)
    ok("segment_distance_against_brute_force", (d <= brute + 1e-9).all() and (brute - d).max() < 0.02, f"largest gap {float((brute - d).max()):.4f}")


def edit_clip(path, out, f, cfg=CFG):
    doc = gl.Gltf.load(path)
    doc.single_buffer()
    an = doc.js["animations"][doc.clip_index(cfg["out_clip"])]
    f(doc, an)
    doc.save(out)
    return out


def chan(doc, an, name, pth="rotation"):
    return next(c for c in an["channels"] if doc.js["nodes"][c["target"]["node"]].get("name") == name and c["target"]["path"] == pth)


def edit_keys(doc, an, name, f):
    s = an["samplers"][chan(doc, an, name)["sampler"]]
    s["output"] = doc.add_accessor(f(doc.accessor(s["output"])), "VEC4")


def verdicts(rep):
    return {r["check"]: r["verdict"] for r in rep["checks"]}


def main():
    OUT.mkdir(exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="springbake_"))
    physics()

    src = tmp / "lamplighter.glb"
    lamp.build(1, 0.25)[0].save(src)
    baked = tmp / "baked.glb"
    doc, rig, t, Q, X, info = sb.bake(src, CFG, baked)
    rep = sb.verify(baked, CFG, src)
    v = verdicts(rep)
    NUM["bake"] = info
    NUM["verify"] = sb.clean({r["check"]: r["measured"] for r in rep["checks"]})
    NUM["settle"] = sb.clean(rep["measured"]["settle"])
    NUM["mesh_penetration"] = sb.clean(rep["measured"]["mesh_penetration"])
    ok("cloak_bake_passes_every_check", rep["verdict"] == "PASS" and not [k for k, x in v.items() if x in ("FAIL", "UNKNOWN")], {k: x for k, x in NUM["verify"].items() if isinstance(x, float)})
    ok("chain_count", (info["chains"], info["bones"], info["keys"]) == (9, 41, 109), f"{info['chains']} chains, {info['bones']} bones, {info['keys']} keys")
    # the solver's own points and the written file agree (two code paths)
    W = doc.world(doc.clip_index(CFG["out_clip"]), t)
    P = sb.chain_points(doc, rig, W)
    gap = max(float(np.abs(p - X[:, i, : p.shape[1]]).max()) for i, p in enumerate(P))
    ok("file_reproduces_the_simulation", gap < 2e-5, f"largest difference {gap * 1e6:.1f} micrometers")
    # no chain bone has a translation channel, other channels unchanged
    an = doc.js["animations"][doc.clip_index(CFG["out_clip"])]
    an0 = doc.js["animations"][doc.clip_index(CFG["clip"])]
    ok("driver_channels_kept", len(an["channels"]) == len(an0["channels"]) + info["bones"] and len(doc.js["animations"]) == 7)
    # determinism across processes
    (tmp / "cfg.json").write_text(json.dumps(CFG), encoding="utf-8")
    r = subprocess.run([sys.executable, str(HERE / "springbake.py"), "bake", str(src), "--config", str(tmp / "cfg.json"), "--out", str(tmp / "again.glb"), "--report", str(OUT / "report.json")], capture_output=True, text=True)
    ok("byte_identical_in_a_fresh_process", r.returncode == 0 and (tmp / "again.glb").read_bytes() == baked.read_bytes(), info["sha256"][:16])

    # frame rates, on the cloak alone to keep it short, then a control where the substep follows the frame rate
    small = copy.deepcopy(CFG)
    small["chains"] = [c for c in small["chains"] if c["name"] in ("cloak_2", "cloak_3", "cloak_4", "plume_L")]
    small["links"] = [x for x in small["links"] if x["a"] in ("cloak_2", "cloak_3") and x["b"] in ("cloak_3", "cloak_4")]
    rs = sb.rate_study(src, small)
    NUM["rates_fixed_substep"] = rs
    ok("frame_rate_independent", rs["shared_max_deg"] < 1e-4, rs)
    b = rs["between_keys_vs_120fps"]
    ok("higher_key_rate_tracks_better", b["60"]["p99_deg"] < b["30"]["p99_deg"] < 6 and b["60"]["max_deg"] < b["30"]["max_deg"], b)
    one = copy.deepcopy(CFG)
    one["chains"], one["links"] = [c for c in one["chains"] if c["name"] == "cloak_3"], []
    fixed = sb.rate_study(src, one)
    naive = sb.rate_study(src, one, hz_for=lambda fps: 2 * fps)
    NUM["rates_substep_follows_fps"] = naive
    ok("control_substep_tied_to_fps_is_seen", naive["shared_max_deg"] > 1 and fixed["shared_max_deg"] < 1e-4, f"{naive['shared_max_deg']:.1f} degrees apart, against {fixed['shared_max_deg']:.6f} at a fixed rate")
    # how much the answer itself depends on the substep rate, once contacts are in play
    fine = sb.simulate(sb.Rig(gl.Gltf.load(src), {**one, "substep_hz": 960}))
    base = sb.simulate(sb.Rig(gl.Gltf.load(src), one))
    tip = lambda r: sb.unit(r[2][:, 0, -1] - r[2][:, 0, 0])
    gap = np.degrees(np.arccos(np.clip((tip(fine) * tip(base)).sum(1), -1, 1)))
    NUM["contact_convergence_480_vs_960_hz_deg"] = {"max": float(gap.max()), "median": float(np.median(gap))}

    # loop
    loop = copy.deepcopy(CFG)
    loop.update(clip="walk_rm", out_clip="walk_rm__spring", loop=True, warmup_cycles=16)
    loop["measure"] = {**CFG["measure"], "settle_max_s": None, "overshoot_max": None}
    _, _, tl, Ql, _, li = sb.bake(src, loop, tmp / "loop.glb")
    rl = sb.verify(tmp / "loop.glb", loop, src)
    NUM["loop"] = {"warmup_cycles": li["warmup_cycles"], "warmup_change_m": li["warmup_change_m"][-1], **sb.clean(rl["measured"]["loop"])}
    ok("walk_cycle_with_root_motion_loops", rl["verdict"] == "PASS", NUM["loop"])
    once = copy.deepcopy(loop)
    once["loop"] = False
    sb.bake(src, once, tmp / "once.glb")
    r1 = sb.verify(tmp / "once.glb", loop)
    ok("defect_loop_not_closed", verdicts(r1)["loop_closure"] == "FAIL", sb.clean(next(r["measured"] for r in r1["checks"] if r["check"] == "loop_closure")))
    bad = copy.deepcopy(CFG)
    bad["loop"] = True
    try:
        sb.bake(src, bad)
        refused = False
    except sb.BadInput as e:
        refused = "does not end in its first pose" in str(e)
    ok("refuses_to_loop_a_clip_that_does_not_repeat", refused)

    # a bake without colliders, measured against them
    nocol = copy.deepcopy(CFG)
    nocol["colliders"] = []
    sb.bake(src, nocol, tmp / "nocol.glb")
    r2 = sb.verify(tmp / "nocol.glb", CFG)
    ok("defect_no_collision", verdicts(r2)["collider_penetration"] == "FAIL", f"{r2['measured']['penetration']['max_depth_m'] * 1000:.0f} mm deep, {rep['measured']['penetration']['max_depth_m'] * 1000:.2f} mm with colliders")
    under = copy.deepcopy(CFG)
    for c in under["chains"]:
        c.update(damping_ratio=0.0, drag=0.0, bend_damping=0.0)
    sb.bake(src, under, tmp / "under.glb")
    r3 = sb.verify(tmp / "under.glb", under)
    ok("defect_never_settles", verdicts(r3)["settle_time"] == "FAIL", [r["note"] for r in r3["checks"] if r["check"] == "settle_time"])

    # planted defects in the written clip
    rng = np.random.default_rng(1)

    def spin(q, axis, deg, sel=slice(None)):
        q = q.copy()
        q[sel] = gl.quat_mul(q[sel], gl.axis_quat(axis, deg))
        return q

    def stretch(d, a):
        n = chan(d, a, "cloak_3_2")["target"]["node"]
        base = d.trs(n)[0]
        tt = d.accessor(a["samplers"][chan(d, a, "cloak_3_2")["sampler"]]["input"])
        a["samplers"].append({"input": a["samplers"][chan(d, a, "cloak_3_2")["sampler"]]["input"], "output": d.add_accessor(base[None] * (1 + 0.1 * np.sin(tt * 3))[:, None], "VEC3")})
        a["channels"].append({"sampler": len(a["samplers"]) - 1, "target": {"node": n, "path": "translation"}})

    def shift(d, a):
        for c in a["channels"]:
            if d.js["nodes"][c["target"]["node"]]["name"].startswith("cloak"):
                s = a["samplers"][c["sampler"]]
                s["output"] = d.add_accessor(np.roll(d.accessor(s["output"]), 3, 0), "VEC4")

    def halve(d, a):
        for c in a["channels"]:
            if d.js["nodes"][c["target"]["node"]]["name"].startswith(("cloak", "plume")):
                s = a["samplers"][c["sampler"]]
                s["input"], s["output"] = d.add_accessor(d.accessor(s["input"])[::2], "SCALAR"), d.add_accessor(d.accessor(s["output"])[::2], "VEC4")

    def freeze(d, a):
        for c in a["channels"]:
            if d.js["nodes"][c["target"]["node"]]["name"].startswith(("cloak", "plume")):
                s = a["samplers"][c["sampler"]]
                s["output"] = d.add_accessor(np.repeat(d.accessor(s["output"])[:1], 109, 0), "VEC4")

    def drop(d, a):
        a["channels"].remove(chan(d, a, "cloak_5_4"))
    plants = {
        "bone_stretched": (stretch, {"channels", "bone_length_drift"}),
        "pushed_into_the_leg": (lambda d, a: edit_keys(d, a, "cloak_3_1", lambda q: spin(q, (1, 0, 0), np.full(8, -40.0), slice(90, 98))), {"collider_penetration"}),
        "jitter": (lambda d, a: edit_keys(d, a, "cloak_3_1", lambda q: spin(q, (1, 0, 0), np.where(np.arange(109) % 2, 1.6, -1.6))), {"jitter"}),
        "late_by_three_frames": (shift, {"seek_determinism"}),
        "half_the_keys": (halve, {"sampling"}),
        "not_unit_rotations": (lambda d, a: edit_keys(d, a, "cloak_1_0", lambda q: q * 1.2), {"finite_unit_rotations"}),
        "frozen": (freeze, {"moves"}),
        "missing_bone": (drop, {"channels"}),
        "past_the_cone": (lambda d, a: edit_keys(d, a, "plume_L_1", lambda q: spin(q, (1, 0, 0), np.full(12, 75.0), slice(30, 42))), {"cone_limits"}),
        "chain_torn_sideways": (lambda d, a: edit_keys(d, a, "cloak_5_1", lambda q: spin(q, (0, 0, 1), np.full(10, 48.0), slice(40, 50))), {"seam_spread"}),
    }
    table = {}
    for name, (f, want) in plants.items():
        p = edit_clip(baked, tmp / "defect.glb", f)
        rp = sb.verify(p, CFG, src if name in ("late_by_three_frames", "half_the_keys") else None)
        got = {k for k, x in verdicts(rp).items() if x == "FAIL"}
        table[name] = sorted(got)
        ok(f"defect_{name}", want <= got and rp["verdict"] == "FAIL", sorted(got))
    other = copy.deepcopy(CFG)
    other["gravity"] = [0, -9.4, 0]
    ok("defect_config_does_not_match_the_bake", verdicts(sb.verify(baked, other, src))["seek_determinism"] == "FAIL")
    inside = copy.deepcopy(CFG)
    inside["colliders"][0]["radius"] = 0.2
    ok("defect_anchor_inside_a_collider", verdicts(sb.verify(baked, inside))["anchors_outside_colliders"] == "FAIL")
    slow = copy.deepcopy(CFG)
    slow["measure"].update(settle_max_s=0.3)
    slow["measure"].update(overshoot_max=0.05)
    vs = verdicts(sb.verify(baked, slow))
    ok("defect_settle_and_overshoot_limits", vs["settle_time"] == "FAIL" and vs["overshoot"] == "FAIL")

    # bad configurations exit 3; a missing source is unknown and exits 2
    def cli(cfg, *a):
        p = tmp / "c.json"
        p.write_text(json.dumps(cfg) if not isinstance(cfg, str) else cfg, encoding="utf-8")
        return subprocess.run([sys.executable, str(HERE / "springbake.py"), a[0], str(a[1]), "--config", str(p), *map(str, a[2:])], capture_output=True, text=True)
    codes = {"unknown_without_source": cli(CFG, "verify", baked).returncode, "good_verify": cli(CFG, "verify", baked, "--source", src).returncode,
             "defect": cli(CFG, "verify", edit_clip(baked, tmp / "d.glb", freeze)).returncode, "not_json": cli("{", "bake", src, "--out", tmp / "x.glb").returncode,
             "no_clip": cli({**CFG, "clip": "nope"}, "bake", src, "--out", tmp / "x.glb").returncode, "odd_fps": cli({**CFG, "fps": 23}, "bake", src, "--out", tmp / "x.glb").returncode,
             "unstable": cli({**CFG, "substep_hz": 30}, "bake", src, "--out", tmp / "x.glb").returncode,
             "two_owners": cli({**CFG, "chains": CFG["chains"] + [{"root": "cloak_0_0"}]}, "bake", src, "--out", tmp / "x.glb").returncode,
             "overwrites_source": cli(CFG, "bake", src, "--out", src).returncode, "no_file": cli(CFG, "bake", tmp / "none.glb", "--out", tmp / "x.glb").returncode}
    ok("exit_codes", list(codes.values()) == [2, 0, 1, 3, 3, 3, 3, 3, 3, 3], codes)

    # a second player: Three.js in headless Chrome, sought in random order
    three = three_positions(baked, tmp)
    if three is None:
        ok("three_js_agrees", False, "Chrome or the page failed")
    else:
        d2 = gl.Gltf.load(baked)
        ci = d2.clip_index(CFG["out_clip"])
        e = 0.0
        for bone, seq in three["positions"].items():
            n = d2.node_by_name(bone)[0]
            mine = d2.world(ci, three["times"])[:, n, :3, 3]
            e = max(e, float(np.abs(mine - np.array(seq)).max()))
        NUM["three_js_max_difference_m"] = e
        ok("three_js_agrees", e < 1e-4, f"{len(three['times'])} random seeks, 3 bones, largest difference {e * 1000:.3f} mm ({three['version']})")
    res = {"tool": "springbake", "pass": all(c["pass"] for c in CHECKS), "checks": CHECKS, "numbers": sb.clean(NUM), "defects": table}
    (OUT / "result.json").write_text(json.dumps(res, indent=1, allow_nan=False) + "\n", encoding="utf-8")
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"{sum(c['pass'] for c in CHECKS)}/{len(CHECKS)}")
    return 0 if res["pass"] else 1


THREE_JS = r"""
import { launch, open, evaluate, serve } from '../../fixtures/lib/cdp.mjs';
const [file, bonesCsv, timesCsv] = process.argv.slice(2);
const times = timesCsv.split(',').map(Number), bones = bonesCsv.split(',');
const server = await serve(process.cwd());
const cdp = await launch(undefined, { width: 320, height: 240, args: ['--disable-threaded-animation'] });
const out = { times, positions: {}, version: cdp.version };
for (const b of bones) {
  await open(cdp, `http://127.0.0.1:${server.address().port}/fixtures/blender-glb/viewer.html?file=${encodeURIComponent(file)}&bone=${b}`);
  out.positions[b] = [];
  for (const t of times) out.positions[b].push(await evaluate(cdp, `window.__asset.seek(${t}, 0)`));
}
console.log(JSON.stringify(out));
await cdp.close(); server.close();
"""


def three_positions(baked, tmp):
    """Bone positions from Three.js at shuffled times. The page plays every clip, so only the baked one is left in."""
    doc = gl.Gltf.load(baked)
    doc.js["animations"] = [doc.js["animations"][doc.clip_index(CFG["out_clip"])]]
    doc.compact()
    f, js = OUT / "_three.glb", HERE / "_three.mjs"
    doc.save(f)
    js.write_text(THREE_JS, encoding="utf-8")
    times = np.random.default_rng(5).permutation(np.round(np.linspace(0.05, 3.55, 15), 4))
    try:
        r = subprocess.run(["node", "kit/springbake/_three.mjs", "../../kit/springbake/out/_three.glb", "cloak_3_4,cloak_0_3,plume_L_2", ",".join(map(str, times))], cwd=ROOT, capture_output=True, text=True, timeout=180)
        return json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else print(r.stderr[-400:])
    except (subprocess.TimeoutExpired, json.JSONDecodeError, IndexError):
        return None
    finally:
        f.unlink(missing_ok=True)
        js.unlink(missing_ok=True)


if __name__ == "__main__":
    sys.exit(main())

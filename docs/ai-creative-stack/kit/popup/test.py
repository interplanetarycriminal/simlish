#!/usr/bin/env python3
"""Test popup. Independent references: trilateration and circle intersection in numpy (not the tool's half-angle
formulas), hand-derived closed forms, a separate GLB reader, the SVG read back as geometry, and planted defects."""
import copy
import json
import math
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
SPEC = HERE / "scenes" / "lantern-rock.json"
CARD = HERE / "scenes" / "stage-card-90.json"
checks = []


def ok(name, cond, detail):
    checks.append({"name": name, "pass": bool(cond), "detail": str(detail)})
    print(f"{'PASS' if cond else 'FAIL'}  {name}: {detail}", flush=True)


def node(*args, timeout=900):
    return subprocess.run(["node", *map(str, args)], cwd=HERE, capture_output=True, text=True, encoding="utf-8", timeout=timeout)


def popup(*args):
    return node("popup.mjs", *args)


# ------------------------------------------------------------------ independent kinematics
def pages(deg):
    h = math.radians(deg) / 2
    return np.array([-math.sin(h), 0, math.cos(h)]), np.array([math.sin(h), 0, math.cos(h)]), np.array([0, 1.0, 0])


def trilaterate(c, r):
    """Both points at distances r from three centers (the textbook three-sphere construction)."""
    c = [np.asarray(x, float) for x in c]
    ex = c[1] - c[0]
    d = np.linalg.norm(ex)
    ex /= d
    i = ex @ (c[2] - c[0])
    ey = c[2] - c[0] - i * ex
    ey /= np.linalg.norm(ey)
    ez = np.cross(ex, ey)
    j = ey @ (c[2] - c[0])
    x = (r[0] ** 2 - r[1] ** 2 + d * d) / (2 * d)
    y = (r[0] ** 2 - r[2] ** 2 + i * i + j * j - 2 * i * x) / (2 * j)
    z2 = r[0] ** 2 - x * x - y * y
    z = math.sqrt(max(0.0, z2))
    base = c[0] + x * ex + y * ey
    return base + z * ez, base - z * ez


def circles(p, q, rp, rq):
    """Both intersections of two circles in the plane spanned around p and q (2D)."""
    d = np.linalg.norm(q - p)
    u = (q - p) / d
    a = (rp * rp - rq * rq + d * d) / (2 * d)
    h = math.sqrt(max(0.0, rp * rp - a * a))
    n = np.array([-u[1], u[0]])
    return p + a * u + h * n, p + a * u - h * n


def cross2(a, b):
    return float(a[0] * b[1] - a[1] * b[0])


def polar(r, ang):
    return np.array([r * math.cos(ang), r * math.sin(ang)])


def independent_vfold(apex, d, uA, uB, phiA, phiB, betaA, betaB, length):
    """Ridge point at `length` from the apex, from three distances only: the one that rises above both pages."""
    p = math.cos(phiA) * d + math.sin(phiA) * uA
    q = math.cos(phiB) * d + math.sin(phiB) * uB
    s = 10.0
    P, Q = apex + s * p, apex + s * q
    # flat pattern distances: the panel triangle has sides s and length with angle beta between them
    dist = lambda be: math.sqrt(s * s + length ** 2 - 2 * s * length * math.cos(be))  # noqa: E731
    both = trilaterate([apex, P, Q], [length, dist(betaA), dist(betaB)])
    up = uA + uB
    return max(both, key=lambda r: (r - apex) @ up), p, q


def main():
    work = Path(tempfile.mkdtemp(prefix="popup-test-"))
    OUT.mkdir(exist_ok=True)
    raw = json.loads(SPEC.read_text(encoding="utf-8"))
    m = {x["id"]: x for x in raw["mechanisms"]}

    # ---------------------------------------------------------- clean specs pass every check
    for path, want_open in ((SPEC, 180), (CARD, 90)):
        rep = work / f"{path.stem}.json"
        r = popup("check", path, "--json", rep)
        data = json.loads(rep.read_text(encoding="utf-8"))
        st = {k: v["status"] for k, v in data["checks"].items()}
        ok(f"clean_{path.stem}", r.returncode == 0 and data["verdict"] == "PASS" and "FAIL" not in st.values() and "UNKNOWN" not in st.values() and json.loads(path.read_text(encoding="utf-8"))["open"] == want_open,
           f"exit {r.returncode}, {sum(s == 'PASS' for s in st.values())} PASS, {sum(s == 'N/A' for s in st.values())} N/A, rigidity {data['checks']['rigid']['residual']:.1e} mm, hinges {data['checks']['hinges']['residual']:.1e} mm, flat {data['checks']['flatWhenClosed']['residual']:.1e} mm, tightest gap {data['checks']['clearance']['tightest']:.3f} mm")

    # ---------------------------------------------------------- second implementation of every mechanism
    angles = [2, 10, 25, 40, 55, 70, 85, 100, 115, 130, 145, 160, 172, 179]
    pf = work / "poses.json"
    popup("poses", SPEC, "--angles", ",".join(map(str, angles)), "--out", pf)
    poses = json.loads(pf.read_text(encoding="utf-8"))
    outl = poses["outlines"]

    def world(rec, panel):
        """Affine map of a panel from its recorded outline points: local 2D to world."""
        L = np.array(outl[panel], float)
        Wd = np.array(rec["panels"][panel], float)
        A = np.c_[L, np.ones(len(L))]
        M, *_ = np.linalg.lstsq(A, Wd, rcond=None)
        return lambda x, y: M[0] * x + M[1] * y + M[2]

    worst = {}
    for rec in poses["angles"]:
        th = rec["deg"]
        uA, uB, d = pages(th)
        note = lambda k, a, b: worst.__setitem__(k, max(worst.get(k, 0), float(np.linalg.norm(np.asarray(a) - np.asarray(b)))))  # noqa: E731
        for v in ("sky", "hills", "cliff", "wave1", "wave3"):
            s = m[v]
            # dir -1 turns the crease round, so the A side is the right page
            D_, a_, b_ = (d, uA, uB) if s["dir"] == 1 else (-d, uB, uA)
            R, p, q = independent_vfold(s["at"] * d, D_, a_, b_, *(math.radians(s["phi"]),) * 2, *(math.radians(s["beta"]),) * 2, s["ridgeLength"])
            f, g = world(rec, f"{v}.A"), world(rec, f"{v}.B")
            be = math.radians(s["beta"])
            note(f"vfold {v}", f(s["ridgeLength"] * math.cos(be), s["ridgeLength"] * math.sin(be)), R)
            note(f"vfold {v}", g(s["ridgeLength"] * math.cos(be), s["ridgeLength"] * math.sin(be)), R)
            note(f"vfold {v}", f(30, 0), s["at"] * d + 30 * p)
        # floating layer in the plane across the gutter: x along (uA+uB)/..., worked in page polar coordinates
        s = m["island"]
        half = math.radians(th) / 2
        fa, fb = polar(s["e"], math.pi / 2 + half), polar(s["e"], math.pi / 2 - half)
        T = max(circles(fa, fb, s["h"], s["h"]), key=lambda x: x[1])
        rimB = T + polar(s["span"], math.pi / 2 - half)
        to3 = lambda v2, y=0.0: np.array([v2[0], y, v2[1]])  # noqa: E731
        tb, lb = world(rec, "island.topB"), world(rec, "island.legB")
        note("floating", tb(0, 0), to3(T))
        note("floating", tb(0, s["span"]), to3(rimB))
        note("floating", lb(0, s["h"]), to3(rimB))
        note("floating", lb(0, 0), to3(polar(s["e"] + s["span"], math.pi / 2 - half)))
        note("floating", world(rec, "island.legA")(0, s["h"]), to3(T + polar(s["span"], math.pi / 2 + half)))
        # nested V-fold on the deck: the deck halves stay parallel to the pages
        s = m["tower"]
        R, p, q = independent_vfold(to3(T) + s["at"] * d, d, uA, uB, *(math.radians(s["phi"]),) * 2, *(math.radians(s["beta"]),) * 2, 50.0)
        tA, tB = world(rec, "tower.A"), world(rec, "tower.B")
        note("nested vfold", tA(0, 50), R)
        note("nested vfold", tB(0, 50), R)
        # third level: the porch box on the crease between the deck and the tower wall
        s = m["porch"]
        wall, deck = tB, world(rec, "island.topB")
        q0 = to3(T) + m["tower"]["at"] * d
        q1 = tB(1, 0) - tB(0, 0)  # along the crease
        up = tB(0, 1) - tB(0, 0)
        nrm = np.cross(q1, deck(1, 0) - deck(0, 0))
        away = np.cross(nrm / np.linalg.norm(nrm), q1)
        away = away if away @ (-d) > 0 else -away  # toward the reader, on the deck
        x0 = 6.0
        glueW, glueD = q0 + x0 * q1 + s["a"] * up, q0 + x0 * q1 + s["b"] * away
        ex = (glueD - glueW) / np.linalg.norm(glueD - glueW)
        base = q0 + x0 * q1
        ey = (base - glueW) - ((base - glueW) @ ex) * ex
        ey = -ey / np.linalg.norm(ey)
        D2 = np.linalg.norm(glueD - glueW)
        a_ = (s["wA"] ** 2 - s["wB"] ** 2 + D2 ** 2) / (2 * D2)
        ridge = glueW + a_ * ex + math.sqrt(max(0, s["wA"] ** 2 - a_ ** 2)) * ey
        note("nested box", world(rec, "porch.A")(x0, s["wA"]), ridge)
        note("nested box", world(rec, "porch.B")(x0, s["wB"]), ridge)
        # pull strip: the chord is a straight distance, the turn follows from the conserved strip length
        s, st = m["moon"], rec["straps"][0]
        chord = float(np.linalg.norm(np.array(st["anchor"]) - np.array(st["slot"])))
        pin_y = s["slot"] + s["length"] - chord
        turn = math.atan2(pin_y - s["pivot"][1], s["x"] - s["pivot"][0])
        note("strip", [chord, turn], [st["chord"], st["turn"]])
        sk = world(rec, "sky.A")
        note("strip", sk(s["x"], s["slot"]), st["slot"])
        note("strip", sk(s["x"], pin_y), st["pin"])
        md = world(rec, "moon.disc")
        piv = sk(*s["pivot"])
        note("rotor", np.linalg.norm(md(20, 0) - piv) ** 2, 20 ** 2 + s["lift"] ** 2)
        cosang = (md(1, 0) - md(0, 0)) @ (sk(1, 0) - sk(0, 0))
        note("rotor", cosang, math.cos(turn))
    ok("independent_kinematics", max(worst.values()) < 1e-6, f"{len(worst)} mechanism kinds at {len(angles)} angles against trilateration and circle intersection: " + ", ".join(f"{k} {v:.1e}" for k, v in sorted(worst.items())))

    # ---------------------------------------------------------- closed forms by hand
    simple = {"name": "t", "page": {"width": 150, "depth": 200}, "open": 180, "mechanisms": [
        {"id": "box", "type": "parallel", "a": 30, "b": 20, "wA": 20, "wB": 30, "s0": -20, "s1": 20},
        {"id": "v", "type": "vfold", "at": 40, "phi": 60, "beta": 90, "length": 40, "ridgeLength": 40}]}
    sp = work / "simple.json"
    sp.write_text(json.dumps(simple))
    popup("poses", sp, "--angles", "0,60,90,120,180", "--out", pf)
    sim = json.loads(pf.read_text(encoding="utf-8"))
    errs = []
    for rec in sim["angles"]:
        uA, uB, d = pages(rec["deg"])
        ridge = np.array(rec["panels"]["box.A"][2])  # corner (s1, wA)
        errs.append(np.linalg.norm(ridge - (30 * uA + 20 * uB + 20 * d)))  # parallelogram
        # symmetric V with beta 90: tan(elevation) = -cos(phi) / (sin(phi) cos(th/2)), from r.p = 0
        tau = math.atan2(math.cos(math.radians(60)), -math.sin(math.radians(60)) * math.cos(math.radians(rec["deg"]) / 2))
        tip = np.array(rec["panels"]["v.A"][3])
        errs.append(np.linalg.norm(tip - (np.array([0, 40, 0]) + 40 * np.array([0, math.cos(tau), math.sin(tau)]))))
    ok("closed_forms", max(errs) < 1e-6, f"box ridge = 30 uA + 20 uB and V ridge elevation at 0, 60, 90, 120, 180 deg: worst {max(errs):.1e} mm")

    # ---------------------------------------------------------- GLB read back
    r = popup("glb", SPEC, "--out", OUT / "lantern-rock.glb", "--quality", "0.68")
    b = (OUT / "lantern-rock.glb").read_bytes()
    n = struct.unpack("<I", b[12:16])[0]
    g = json.loads(b[20:20 + n])
    blob = b[28 + n:]

    def acc(i):
        a = g["accessors"][i]
        v = g["bufferViews"][a["bufferView"]]
        dt = {5126: np.float32, 5123: np.uint16, 5125: np.uint32}[a["componentType"]]
        k = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        return np.frombuffer(blob, dt, a["count"] * k, v["byteOffset"] + a.get("byteOffset", 0)).reshape(-1, k).astype(float)

    an = g["animations"][0]
    tk = acc(an["samplers"][0]["input"])[:, 0]
    tracks = {}
    for c in an["channels"]:
        tracks.setdefault(g["nodes"][c["target"]["node"]]["name"], {})[c["target"]["path"]] = acc(an["samplers"][c["sampler"]]["output"])

    def pose(name, t):
        nd = next(x for x in g["nodes"] if x.get("name") == name)
        tr, ro = np.array(nd["translation"]), np.array(nd["rotation"])
        i = int(np.clip(np.searchsorted(tk, t, "right") - 1, 0, len(tk) - 2))
        k = float(np.clip((t - tk[i]) / (tk[i + 1] - tk[i]), 0, 1))
        tt = tracks.get(name, {})
        if "translation" in tt:
            tr = tt["translation"][i] * (1 - k) + tt["translation"][i + 1] * k
        if "rotation" in tt:  # slerp
            a0, a1 = tt["rotation"][i], tt["rotation"][i + 1]
            w = math.acos(float(np.clip(abs(a0 @ a1), -1, 1)))
            ro = a0 if w < 1e-9 else (math.sin((1 - k) * w) * a0 + math.sin(k * w) * a1 * np.sign(a0 @ a1)) / math.sin(w)
        x, y, z, w = ro / np.linalg.norm(ro)
        R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
        return R, tr

    hinge_pairs = [("sky.A", "sky.B", [(0, 0), (0, 58)]), ("tower.A", "tower.B", [(0, 0), (0, 62)]), ("island.legB", "island.topB", [(-4, 20, -4, 42), (8, 20, 8, 42)]), ("cliff.A", "cliff.B", [(0, 0), (0, 25)])]

    def gap(t):
        w = 0
        for a, b_, pl in hinge_pairs:
            (Ra, ta), (Rb, tb_) = pose(a, t), pose(b_, t)
            for p in pl:
                pa, pb = (p[:2], p[2:]) if len(p) == 4 else (p, p)
                w = max(w, np.linalg.norm(Ra @ np.array([*pa, 0]) + ta - Rb @ np.array([*pb, 0]) - tb_))
        return w

    at_keys = max(gap(t) for t in tk)
    mids = max(gap((x + y) / 2) for x, y in zip(tk[:-1], tk[1:]))
    quat = max(float(np.max(np.abs(np.linalg.norm(v["rotation"], axis=1) - 1))) for v in tracks.values() if "rotation" in v)
    scaled = [c for c in an["channels"] if c["target"]["path"] == "scale"]
    mesh_ok = trimesh.load(OUT / "lantern-rock.glb", force="scene")
    ok("glb_hinges", r.returncode == 0 and at_keys < 1e-3 and mids < 0.15 and not scaled and quat < 1e-6,
       f"{len(tk)} keys, {len(an['channels'])} channels, no scale channel; hinge gap {at_keys:.1e} mm at keys, {mids:.3f} mm between keys; {len(mesh_ok.geometry)} meshes load in trimesh")
    # panels in the GLB equal the solved poses
    f_open = lambda t: t  # noqa: E731
    popup("poses", SPEC, "--angles", "180", "--anchored", "--out", pf)
    last = json.loads(pf.read_text(encoding="utf-8"))["angles"][0]
    e = 0
    for name, pts in last["panels"].items():
        R, t = pose(name, tk[-1])
        L = np.c_[np.array(outl[name]), np.zeros(len(outl[name]))]
        e = max(e, float(np.max(np.linalg.norm(L @ R.T + t - np.array(pts), axis=1))))
    ext = np.array(mesh_ok.bounds[1]) - np.array(mesh_ok.bounds[0])
    ok("glb_pose", e < 2e-3 and abs(ext[0] - 0.306) < 0.002 and abs(ext[2] - 0.206) < 0.002, f"open pose differs {e:.1e} mm from the solver; assembly is {ext[0] * 1000:.1f} x {ext[2] * 1000:.1f} mm (two 150 x 200 pages plus 3 mm board overhang)")
    del f_open

    # ---------------------------------------------------------- hand-pulled tabs: read back from the poses, against the tracks worked out here
    ease = {"inOut": lambda k: 4 * k ** 3 if k < 0.5 else 1 - (2 - 2 * k) ** 3 / 2, "sine": lambda k: math.sin(math.pi * k / 2) ** 2}

    def track(keys, t):
        if not keys or t <= keys[0][0]:
            return keys[0][1] if keys else 0.0
        for (t0, v0, *_), (t1, v1, e) in zip(keys[:-1], keys[1:]):
            if t <= t1:
                return v0 + (v1 - v0) * ease[e]((t - t0) / (t1 - t0))
        return keys[-1][1]

    tt = [4.0] + [i / 24 for i in range(98, 157)]
    popup("poses", SPEC, "--times", ",".join(f"{t:.10f}" for t in tt), "--out", pf)
    tab = {k: 0.0 for k in ("rigid", "plane", "pin", "turn", "rest")}
    travel = {}
    for rec in json.loads(pf.read_text(encoding="utf-8"))["angles"]:
        for name in ("boat", "whale"):
            host, pin, q = m[name]["panel"], np.array(m[name]["tab"]["pin"], float), raw["film"]["tabs"][name]
            L, A = np.array(outl[f"{name}.arm"], float), np.array(rec["panels"][f"{name}.arm"], float)
            d = lambda P: np.linalg.norm(P[:, None] - P[None], axis=2)  # noqa: E731
            tab["rigid"] = max(tab["rigid"], float(np.abs(d(L) - d(A)).max()))
            h, a = world(rec, host), world(rec, f"{name}.arm")
            O, X, Y = h(0, 0), h(1, 0) - h(0, 0), h(0, 1) - h(0, 0)
            N = np.cross(X, Y)
            tab["plane"] = max(tab["plane"], float(np.abs(np.abs((A - O) @ N) - 0.45 * 1.02).max()))  # one sheet and a hair behind its panel
            p, x = a(*pin) - O, a(*(pin + [1, 0])) - a(*pin)
            got = np.array([p @ X, p @ Y]) - pin
            tab["pin"] = max(tab["pin"], float(np.abs(got - [track(q.get("dx"), rec["t"]), track(q.get("dy"), rec["t"])]).max()))
            ang = math.degrees(math.atan2(x @ Y, x @ X))
            tab["turn"] = max(tab["turn"], abs(ang - track(q.get("deg"), rec["t"])))
            if rec["t"] <= 4.0:
                tab["rest"] = max(tab["rest"], float(np.abs(got).max()), abs(ang))
            travel.setdefault(name, []).append((got[0], ang))
    still = min(max(abs(b[0] - a[0]) + abs(b[1] - a[1]) for n in travel for a, b in [(travel[n][i], travel[n][i + 6])]) for i in range(1, len(tt) - 6))
    ok("tab_motion", max(tab.values()) < 1e-6 and still > 0.5, f"{len(tt)} film times: boat and whale stay rigid within {tab['rigid']:.1e} mm and in their layer within {tab['plane']:.1e} mm, pin within {tab['pin']:.1e} mm and turn within {tab['turn']:.1e} deg of the tracks, at rest before the book is open; in every quarter second one of them moves")

    # ---------------------------------------------------------- printable pattern read back
    r = popup("svg", SPEC, "--out", OUT / "lantern-rock.pattern.svg")
    svg = (OUT / "lantern-rock.pattern.svg").read_text(encoding="utf-8")
    clip = {k: np.array([[float(v) for v in p.split()] for p in re.sub("[MZ]", "", d).split("L")]) for k, d in re.findall(r'<clipPath id="[^"]+" data-panel="([^"]+)"><path d="([^"]+)"', svg)}
    iso = 0
    for k, P in clip.items():
        L = np.array(outl[k])
        e0 = np.linalg.norm(L - np.roll(L, -1, 0), axis=1)
        iso = max(iso, float(np.max(np.abs(np.linalg.norm(P - np.roll(P, -1, 0), axis=1) - e0))), float(abs(np.linalg.norm(P[0] - P[len(P) // 2]) - np.linalg.norm(L[0] - L[len(L) // 2]))))

    def flat(k):
        L, P = np.c_[np.array(outl[k]), np.ones(len(outl[k]))], clip[k]
        M, *_ = np.linalg.lstsq(L, P, rcond=None)
        return lambda x, y: np.array([x, y, 1]) @ M

    shared = 0
    for a, b_, pl in hinge_pairs:
        for p in pl:
            pa, pb = (p[:2], p[2:]) if len(p) == 4 else (p, p)
            shared = max(shared, float(np.linalg.norm(flat(a)(*pa) - flat(b_)(*pb))))
    sides = all(np.sign(cross2(flat(a)(0, 40) - flat(a)(0, 0), clip[a].mean(0) - flat(a)(0, 0))) != np.sign(cross2(flat(b_)(0, 40) - flat(b_)(0, 0), clip[b_].mean(0) - flat(b_)(0, 0))) for a, b_ in (("sky.A", "sky.B"), ("tower.A", "tower.B"), ("cliff.A", "cliff.B")))
    ok("pattern_geometry", r.returncode == 0 and len(clip) == len(outl) and iso < 0.03 and shared < 0.03 and sides, f"{len(clip)} panels laid out flat, edge lengths within {iso:.3f} mm (file precision 0.01), folded neighbours share their crease within {shared:.3f} mm and lie on opposite sides")
    # no solid cut may run along a fold (found by eye in the first version: it would cut the sky in half)
    cuts = [np.array([[float(v) for v in p.split()] for p in re.sub("[MZ]", "", d).split("L")]) for d in re.findall(r'class="cut" d="(M[-\d. L]+?)"', svg)]
    along = []
    for a in ("sky.A", "tower.A", "cliff.A", "hills.A", "wave1.A", "wave2.A", "wave3.A", "village.A"):
        f = flat(a)
        p0, p1 = f(0, 0), f(0, m[a.split(".")[0]]["ridgeLength"])
        u = (p1 - p0) / np.linalg.norm(p1 - p0)
        for c in cuts:
            for x, y in zip(c[:-1], c[1:]):
                off = max(abs(cross2(u, x - p0)), abs(cross2(u, y - p0)))
                if off < 0.05 and min(max((x - p0) @ u, (y - p0) @ u), np.linalg.norm(p1 - p0)) - max(min((x - p0) @ u, (y - p0) @ u), 0) > 0.5:
                    along.append(a)
    folds = len(re.findall(r'class="(?:mountain|valley)" d="M[\d.\- ]+L[\d.\- ]+"', svg))
    ok("pattern_folds", not along and folds >= 40 and "Not verified for fabrication" in svg, f"{folds} fold lines, 0 cut lines along a ridge{' but ' + str(sorted(set(along))) if along else ''}, warning printed on every sheet ({svg.count('Not verified for fabrication')} times)")

    # ---------------------------------------------------------- planted defects
    def variant(name, fn, base=raw):
        s = copy.deepcopy(base)
        fn(s)
        s.pop("art", None)
        p = work / f"{name}.json"
        p.write_text(json.dumps(s))
        rp = work / f"{name}.report.json"
        r = popup("check", p, "--json", rp, "--step", "2")
        st = {k: v for k, v in json.loads(rp.read_text(encoding="utf-8"))["checks"].items()} if rp.exists() else {}
        return r.returncode, st

    def get(s, mid):
        return next(x for x in s["mechanisms"] if x["id"] == mid)

    plain = {"name": "p", "page": {"width": 150, "depth": 200, "margin": 1}, "open": 180, "paper": {"thickness": 0.4}, "mechanisms": []}

    def mech(*ms):
        return lambda s: s["mechanisms"].extend(copy.deepcopy(list(ms)))

    V = {"id": "v", "type": "vfold", "at": -20, "phi": 60, "beta": 90, "length": 60, "ridgeLength": 40, "face": "outside"}
    planted = [
        ("not_flat_foldable", lambda s: get(s, "cliff").update(betaA=84), raw, "solvable"),
        ("locks_before_open", mech({"id": "short", "type": "parallel", "a": 30, "b": 30, "wA": 25, "wB": 25, "s0": -10, "s1": 10}), plain, "solvable"),
        ("too_tall", lambda s: get(s, "sky").update(at=70), raw, "insidePage"),
        ("glue_off_page", mech({**V, "length": 190}), plain, "outlines"),
        ("layers_cross", mech({"id": "x", "type": "parallel", "a": 10, "b": 40, "wA": 40, "wB": 10, "s0": -20, "s1": 20}, {"id": "y", "type": "parallel", "a": 40, "b": 10, "wA": 10, "wB": 40, "s0": -20, "s1": 20}), plain, "intersections"),
        ("wrong_fold", lambda s: get(s, "sky").update(fold="mountain"), raw, "foldDirection"),
        ("torn_ridge", lambda s: get(s, "hills")["panels"]["A"].update(outline=[[6, 0], [100, 0], [90, 12], [8, 12]]), raw, "outlines"),
        ("camera_crops", lambda s: s["film"]["camera"].update(eye=[[0, [0, -150, 60]]]), raw, "cameraSafe"),
        ("strip_too_short", lambda s: get(s, "moon").update(length=26), raw, "straps"),
        ("never_rises", mech({**V, "phi": 90}), plain, "lifts"),
        ("stack_too_thick", lambda s: s.update(maxStack=1.5), raw, "closedStack"),
        ("too_close", mech(V, {**V, "id": "w", "at": -20.3}), plain, "clearance"),
        ("tab_pulled_early", lambda s: s["film"]["tabs"]["boat"]["dx"].__setitem__(0, [2.4, 0]), raw, "tabs"),
        ("tab_off_its_panel", lambda s: s["film"]["tabs"]["boat"]["dx"][-1].__setitem__(1, -95), raw, "tabs"),
        ("tab_swings_into_the_page", lambda s: s["film"]["tabs"]["boat"]["deg"][2].__setitem__(1, -24), raw, "tabs"),
        ("bowtie_outline", mech({**V, "panels": {"A": {"outline": [[0, 0], [60, 0], [0, 40], [60, 40]]}}}), plain, "outlines"),
    ]
    for name, fn, base, target in planted:
        code, st = variant(name, fn, base)
        ok(f"planted_{name}", code == 1 and st.get(target, {}).get("status") == "FAIL", f"exit {code}, {target}: {st.get(target, {}).get('status')} ({st.get(target, {}).get('detail', '')[:110]})")
    # controls for the planted geometry
    code, st = variant("plain_v", mech(V), plain)
    ok("control_plain_v", code == 0, f"the V-fold used in the planted cases passes alone, exit {code}")
    code, st = variant("spaced_v", mech(V, {**V, "id": "w", "at": -30}), plain)
    ok("control_spaced", code == 0 and st["clearance"]["status"] == "PASS", f"the same pair 10 mm apart passes, tightest {st['clearance'].get('tightest')}")
    both = mech(V, {**V, "id": "w", "at": -20.3})

    def declare(s):
        both(s)
        s["contacts"] = [{"a": f"v.{k}", "b": f"w.{j}", "reason": "laminated"} for k in "AB" for j in "AB"] + [{"a": f"page.{k}", "b": f"{x}.{j}", "reason": "shared corner"} for k in "AB" for j in "AB" for x in "vw"]
    code, st = variant("declared_contact", declare, plain)
    ok("control_declared_contact", st["clearance"]["status"] == "PASS" and st["intersections"]["status"] == "PASS", f"the too-close pair passes once declared as laminated ({st['clearance'].get('declaredUsed')} contacts used)")
    code, st = variant("bad_folds_ok", lambda s: get(s, "cliff").update(fold="mountain"), raw)
    ok("control_fold", code == 0, "the correct fold declaration passes")
    code, _ = variant("unknown_crease", lambda s: get(s, "porch").update(on="tower.nowhere"), raw)
    r2 = popup("check", work / "missing.json")
    (work / "broken.json").write_text("{")
    r3 = popup("check", work / "broken.json")
    code2, _ = variant("unknown_tab", lambda s: s["film"]["tabs"].update(tower={"deg": 3}), raw)
    ok("bad_input", code == 3 and code2 == 3 and r2.returncode == 3 and r3.returncode == 3, f"unknown crease {code}, tab on a fixed panel {code2}, missing file {r2.returncode}, broken JSON {r3.returncode}")

    # collision onset against a formula: a thin center wall of height h on feet e grows through the ridge of a box of side w.
    # On the bisector the wall tip is at e cos(t) + sqrt(h^2 - e^2 sin^2 t) and the box ridge at 2 w cos(t), with t = half the opening.
    w_, h_, e_ = 30, 40, 2
    lo, hi = 1.0, 179.0
    tipgap = lambda th: 2 * w_ * math.cos(math.radians(th) / 2) - (e_ * math.cos(math.radians(th) / 2) + math.sqrt(h_ ** 2 - (e_ * math.sin(math.radians(th) / 2)) ** 2))  # noqa: E731
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if tipgap(mid) > 0 else (lo, mid)
    code, st = variant("onset", mech({"id": "wall", "type": "parallel", "a": e_, "b": e_, "wA": h_, "wB": h_, "s0": -10, "s1": 10}, {"id": "box", "type": "parallel", "a": w_, "b": w_, "wA": w_, "wB": w_, "s0": -20, "s1": 20}), plain)
    hits = [x for x in st["intersections"]["hits"] if any("wall" in q for q in x["pair"]) and any("box" in q for q in x["pair"])]
    first = min(x["fromDeg"] for x in hits)
    ok("collision_onset", 0 <= first - lo <= 4, f"formula {lo:.2f} deg, first crossing reported at {first} deg (2 deg sampling)")

    # ---------------------------------------------------------- externally baked poses
    degs = list(range(0, 181, 10))
    popup("poses", SPEC, "--angles", ",".join(map(str, degs)), "--out", pf)
    good = json.loads(pf.read_text(encoding="utf-8"))
    gp = work / "good_poses.json"
    gp.write_text(json.dumps(good))
    naive = copy.deepcopy(good)
    c0, c1 = good["angles"][0]["panels"], good["angles"][-1]["panels"]
    for a in naive["angles"]:
        k = a["deg"] / 180
        a["panels"] = {p: (np.array(c0[p]) * (1 - k) + np.array(c1[p]) * k).tolist() for p in c0}
    np_ = work / "naive_poses.json"
    np_.write_text(json.dumps(naive))
    slip = copy.deepcopy(good)
    for a in slip["angles"]:  # a rigid panel that slides off its hinge by up to 0.4 mm
        a["panels"]["hills.A"] = (np.array(a["panels"]["hills.A"]) + [0, 0.4 * math.sin(math.radians(a["deg"])), 0]).tolist()
    sp_ = work / "slip_poses.json"
    sp_.write_text(json.dumps(slip))
    lift = copy.deepcopy(good)
    lift["angles"][0]["panels"]["tower.A"] = (np.array(lift["angles"][0]["panels"]["tower.A"]) + [3, 0, 0]).tolist()
    lp = work / "lift_poses.json"
    lp.write_text(json.dumps(lift))
    res = {}
    for name, p in (("good", gp), ("naive", np_), ("slip", sp_), ("lift", lp)):
        rp = work / f"{name}.rep.json"
        popup("check", SPEC, "--poses", p, "--json", rp)
        res[name] = json.loads(rp.read_text(encoding="utf-8"))["checks"]
    ok("poses_good", res["good"]["rigid"]["status"] == "PASS" and res["good"]["hinges"]["status"] == "PASS", f"re-read poses: rigid {res['good']['rigid']['residual']:.1e}, hinges {res['good']['hinges']['residual']:.1e} mm")
    ok("planted_lerp_animation", res["naive"]["rigid"]["status"] == "FAIL", f"vertices blended between closed and open stretch panels by {res['naive']['rigid']['residual']:.1f} mm ({res['naive']['rigid']['status']})")
    ok("planted_slipping_hinge", res["slip"]["hinges"]["status"] == "FAIL" and res["slip"]["rigid"]["status"] == "PASS" and abs(res["slip"]["hinges"]["residual"] - 0.4) < 1e-6, f"rigid stays PASS, hinge gap measured {res['slip']['hinges']['residual']:.4f} mm (planted 0.4)")
    ok("planted_not_flat", res["lift"]["flatWhenClosed"]["status"] == "FAIL" and abs(res["lift"]["flatWhenClosed"]["residual"] - 3) < 1e-6, f"a wall left 3 mm off the closed page: measured {res['lift']['flatWhenClosed']['residual']:.4f} mm")

    # ---------------------------------------------------------- live page, small and quick
    tiny = copy.deepcopy(raw)
    tiny["film"].update(size=[360, 240], passes=8)
    tdir = work / "page"
    tdir.mkdir()
    (tdir / "lantern-rock.mjs").write_bytes((HERE / "scenes" / "lantern-rock.mjs").read_bytes())
    (tdir / "tiny.json").write_text(json.dumps(tiny))
    popup("html", tdir / "tiny.json", "--out", tdir / "scene.html")
    popup("html", SPEC, "--out", OUT / "lantern-rock.html")
    r = node("testpage.mjs", tdir / "scene.html", "360x240", tdir / "page.json")
    pg = json.loads((tdir / "page.json").read_text(encoding="utf-8")) if (tdir / "page.json").exists() else {"errors": [r.stderr[-300:]]}
    ok("page_contract", not pg["errors"] and pg["api"]["seek"] == "function" and abs(pg["api"]["duration"] - 6.5) < 1e-9 and pg["api"]["frames"] == 156 and {"beats", "digest", "duration", "seek", "setBeat", "setTime"} <= set(pg["api"]["scene"]), pg.get("api", pg["errors"]))
    ok("page_seek", not pg["errors"] and all(pg["outOfOrder"]) and all(pg["fresh"]) and pg["distinct"] == 6, f"{len(pg.get('outOfOrder', []))} out-of-order and {len(pg.get('fresh', []))} fresh-load frames byte-identical, {pg.get('distinct')} distinct pictures")
    ok("page_picture", not pg["errors"] and pg["open"]["vivid"] > 0.12 and pg["open"]["tones"] > 40, f"open frame: {pg.get('open')}, closed frame: {pg.get('closed')}")
    r = node(HERE.parent / "framecap" / "framecap.mjs", tdir / "scene.html", "--duration", "1", "--fps", "6", "--size", "360x240", "--out", tdir / "clip.mp4")
    ok("framecap_clip", r.returncode == 0 and "scene clock" in r.stdout and "6 frames" in r.stdout, "framecap drives the page by its scene clock: 6 frames, ffprobe checks pass" if r.returncode == 0 else f"exit {r.returncode}")

    # ---------------------------------------------------------- committed film and files
    film = OUT / "lantern-rock.mp4"
    if film.exists():
        pr = json.loads(subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-show_entries", "stream=width,height,r_frame_rate,nb_read_frames,duration,color_space,color_primaries,color_transfer,color_range", "-of", "json", str(film)], capture_output=True, text=True).stdout)["streams"][0]
        raw_v = subprocess.run(["ffmpeg", "-v", "error", "-i", str(film), "-vf", "scale=120:80", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        fr = np.frombuffer(raw_v, np.uint8).reshape(-1, 80, 120, 3).astype(float)
        step = np.abs(np.diff(fr, axis=0)).mean((1, 2, 3))
        tags = [pr.get(k) for k in ("color_space", "color_primaries", "color_transfer", "color_range")]
        ok("film", tags == ["bt709", "bt709", "bt709", "tv"] and pr["nb_read_frames"] == "156" and pr["r_frame_rate"] == "24/1" and (pr["width"], pr["height"]) == (1200, 800) and step[12:96].min() > 0.02 and fr[-1].std() > 30,
           f"{pr['width']}x{pr['height']}, {pr['nb_read_frames']} frames at {pr['r_frame_rate']}, tagged {', '.join(map(str, tags))}, every step from 0.5 to 4 s moves (smallest {step[12:96].min():.3f})")
    else:
        ok("film", False, "out/lantern-rock.mp4 is missing: run node popup.mjs film scenes/lantern-rock.json --out out/lantern-rock.mp4")
    html = (OUT / "lantern-rock.html").read_text(encoding="utf-8")
    ok("html_portable", "three@0.187.0/build/three.module.js" in html and not re.search(r"[A-Za-z]:[\\/](Users|Aitrepreneur)", html) and "Math.random" not in html and "Date.now" not in html, f"{len(html) // 1024} KB, pinned Three.js, no local path, no Math.random or Date.now")
    total = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file() and p.name != "result.json")
    ok("size", total < 2_000_000, f"{total / 1024:.0f} KB in out/")
    shutil.rmtree(work, ignore_errors=True)
    result = {"pass": all(c["pass"] for c in checks), "checks": checks}
    (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{sum(c['pass'] for c in checks)}/{len(checks)} checks pass")
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())

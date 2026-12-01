#!/usr/bin/env python3
"""Pictures of a springbake run: a strip, a plot and a short film. Not part of the test.

  python evidence.py            # writes out/strip.png, out/plot.png, out/cloak.mp4 (needs ffmpeg for the film)
"""
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
sys.path.insert(0, str(HERE))
import springbake as sb  # noqa: E402
import gltfio as gl  # noqa: E402
import lamplighter as lamp  # noqa: E402
import softras as sr  # noqa: E402
from sheet import BG, DIM, INK, RULE, font  # noqa: E402

CFG = json.loads((HERE / "cloak.example.json").read_text(encoding="utf-8"))
C = [(244, 178, 92), (110, 176, 240), (120, 205, 160), (200, 140, 230)]


def axes(d, box, xr, yr, title, xlab, ylab, xt, yt, fmt=lambda v: f"{v:g}"):
    x0, y0, x1, y1 = box
    d.text((x0, y0 - 40), title, font=font(19, True), fill=INK)
    px = lambda x: x0 + (x - xr[0]) / (xr[1] - xr[0]) * (x1 - x0)
    py = lambda y: y1 - (y - yr[0]) / (yr[1] - yr[0]) * (y1 - y0)
    for v in yt:
        d.line([(x0, py(v)), (x1, py(v))], fill=RULE)
        d.text((x0 - 8, py(v)), fmt(v), font=font(13), fill=DIM, anchor="rm")
    for v in xt:
        d.text((px(v), y1 + 8), f"{v:g}", font=font(13), fill=DIM, anchor="ma")
    d.text((x1, y1 + 26), xlab, font=font(13), fill=DIM, anchor="ra")
    d.text((x0, y0 - 16), ylab, font=font(13), fill=DIM)
    return px, py


def line(d, px, py, x, y, color, width=2, dash=None):
    pts = [(px(a), py(b)) for a, b in zip(x, y)]
    if dash is None:
        d.line(pts, fill=color, width=width, joint="curve")
    else:
        for k in range(0, len(pts) - 1, 2 * dash):
            d.line(pts[k: k + dash + 1], fill=color, width=width)


def legend(d, x, y, items):
    for text, color in items:
        d.line([(x, y + 8), (x + 26, y + 8)], fill=color, width=3)
        d.text((x + 34, y), text, font=font(14), fill=INK)
        x += 46 + d.textlength(text, font=font(14)) + 22


def plot(doc, rig, t, X):
    S = 2
    W, H = 1280, 900
    im = Image.new("RGB", (W * S, H * S), BG)
    d0 = ImageDraw.Draw(im)

    class Scaled:
        """Draw at twice the size so that the lines come out smooth."""
        def line(self, p, fill=None, width=1, joint=None):
            d0.line([(a * S, b * S) for a, b in p], fill=fill, width=width * S, joint=joint)

        def text(self, p, s, font=None, fill=None, anchor=None):
            d0.text((p[0] * S, p[1] * S), s, font=font.font_variant(size=font.size * S), fill=fill, anchor=anchor)

        def textlength(self, s, font=None):
            return d0.textlength(s, font=font)

        def rectangle(self, b, fill=None):
            d0.rectangle([v * S for v in b], fill=fill)
    d = Scaled()
    # 1. pendulum
    tp, th, ex = sb.pendulum(480)
    px, py = axes(d, (70, 74, 620, 330), (0, 6), (-2, 2), "One bone against the closed form", "seconds", "degrees", range(7), (-2, -1, 0, 1, 2))
    line(d, px, py, tp[::8], np.degrees(ex[::8]), C[1], 5)
    line(d, px, py, tp[::8], np.degrees(th[::8]), C[0], 2)
    legend(d, 330, 92, [("closed form", C[1]), ("solver, 480 Hz", C[0])])
    e = np.abs(th - ex).max() / ex[0]
    d.text((332, 120), f"differ by at most {e * 100:.3f} percent", font=font(14), fill=DIM)
    # 2. hem of the cloak through the stop
    names = rig.names
    R0 = doc.world(rig.clip, t)[:, rig.parent, :3, :3]
    hem = {n: np.einsum("tji,tj->ti", R0[:, i], X[:, i, -1] - X[:, i, 0]) for i, n in enumerate(names)}
    rest = rig.solver.rest(*[v[0] for v in rig.driver(np.zeros(1))[:3]])
    px, py = axes(d, (720, 74, 1250, 330), (0, 3.6), (-40, 60), "Cloak hem, forward of its rest place", "seconds", "centimeters, in the chest frame", (0, 1, 2, 3), (-40, -20, 0, 20, 40, 60))
    stop = sb.find_stop({"p0": X[:, :, 0], "R0": R0, "t": t}, rig)
    d.line([(px(stop), 74), (px(stop), 330)], fill=(130, 88, 84), width=1)
    d.text((px(stop) + 6, 78), f"stops at {stop:.2f} s", font=font(13), fill=(214, 140, 132))
    for k, n in enumerate(("cloak_0", "cloak_3", "cloak_6")):
        i = names.index(n)
        r = rest[i, -1] - rest[i, 0]
        r0 = doc.world()[0][rig.parent[i], :3, :3].T @ r
        line(d, px, py, t, (hem[n][:, 2] - r0[2]) * 100, C[k], 2)
    legend(d, 735, 300, [("left edge", C[0]), ("middle", C[1]), ("right edge", C[2])])
    # 3. the stop, at three key rates
    out = {}
    for fps in (30, 60, 120):
        rg = sb.Rig(gl.Gltf.load(SRC), {**CFG, "fps": fps})
        tt, Q, _, _ = sb.simulate(rg)
        out[fps] = (tt, Q)
    i, j = names.index("cloak_4"), 3
    ref = out[120][1][0, i, j]
    ang = {f: gl.quat_angle(q[:, i, j], ref) for f, (_, q) in out.items()}
    px, py = axes(d, (70, 450, 620, 800), (1.0, 1.7), (0, 30), "One bone through the stop, three key rates", "seconds", "degrees from its first key (cloak_4, bone 4)", (1.0, 1.2, 1.4, 1.6), (0, 10, 20, 30))
    for k, f in ((1, 120), (2, 60), (0, 30)):
        tt = out[f][0]
        s = (tt >= 1.0 - 1e-6) & (tt <= 1.7 + 1e-6)
        line(d, px, py, tt[s], ang[f][s], C[k], 2)
        for a, b in zip(tt[s], ang[f][s]):
            if f == 30:
                d.rectangle([px(a) - 3, py(b) - 3, px(a) + 3, py(b) + 3], fill=C[k])
    legend(d, 90, 462, [("30", C[0]), ("60", C[2]), ("120 keys/s", C[1])])
    # 4. substep tied to the frame rate, one chain against the body
    one = json.loads(json.dumps(CFG))
    one["chains"], one["links"] = [c for c in one["chains"] if c["name"] == "cloak_3"], []
    px, py = axes(d, (720, 450, 1250, 800), (0, 3.6), (-2, 3.5), "Why the substep is fixed", "seconds", "one chain against the body: tip, degrees from the 480 Hz bake (log)", (0, 1, 2, 3), (-2, -1, 0, 1, 2), lambda v: f"{10.0 ** v:g}")

    def tip(fps, hz):
        rg = sb.Rig(gl.Gltf.load(SRC), {**one, "fps": fps, "substep_hz": hz})
        tt, _, XX, _ = sb.simulate(rg)
        return tt, sb.unit(XX[:, 0, -1] - XX[:, 0, 0])
    _, ref = tip(120, 480)

    def away(v, f):
        return np.log10(np.clip(np.degrees(np.linalg.norm(np.cross(v, ref[:: 120 // f][: len(v)]), axis=1)), 0.01, 180))
    worst = []
    for k, f in ((0, 30), (2, 60), (3, 120)):
        tt, v = tip(f, 2 * f)
        w = np.degrees(np.arccos(np.clip((v * ref[:: 120 // f][: len(v)]).sum(1), -1, 1)))
        worst.append(f"{f} fps {w.max():.0f}")
        line(d, px, py, tt, np.log10(np.clip(w, 0.01, 180)), C[k], 2)
    tt, v = tip(30, 480)
    line(d, px, py, tt, away(v, 30), C[1], 3)
    legend(d, 735, 456, [("30", C[0]), ("60", C[2]), ("120 fps with two substeps per frame", C[3])])
    d.text((735, 504), "largest, degrees: " + ", ".join(worst), font=font(14), fill=DIM)
    legend(d, 735, 480, [("30 fps from 480 Hz substeps: no difference", C[1])])
    im.resize((W, H), Image.LANCZOS).save(OUT / "plot.png", optimize=True)


def film(doc, name, fps=15, size=(300, 420)):
    cam = sr.camera(np.array([0, 1.0, 0]) + 5.4 * np.array([math.sin(math.radians(112)), 0.10, math.cos(math.radians(112))]), (0, 0.93, 0), 23)
    W0 = doc.world()
    ri = doc.node_by_name("root")[0]
    cache = {}
    with tempfile.TemporaryDirectory() as td:
        n = int(3.0 * fps)
        for k in range(n):
            row = []
            for c in (CFG["clip"], name):
                W = doc.world(doc.clip_index(c), [k / fps])
                off = W[0, ri, :3, 3] - W0[0, ri, :3, 3]
                draws = sr.draws_from(doc, worlds=W, cache=cache)
                for dd in draws:
                    dd["P"] = dd["P"] - off * [1, 0, 1]
                row.append(sr.render(draws, cam, *size, ss=2, background=(0.40, 0.43, 0.46)))
            im = Image.fromarray(np.hstack(row))
            d = ImageDraw.Draw(im)
            d.text((12, 10), "driver clip", font=font(17, True), fill=(250, 250, 250))
            d.text((size[0] + 12, 10), "with springbake", font=font(17, True), fill=(250, 250, 250))
            d.text((2 * size[0] - 12, size[1] - 28), f"{k / fps:.2f} s", font=font(15), fill=(240, 242, 245), anchor="ra")
            im.save(Path(td) / f"{k:04d}.png")
        # RGB to BT.709 limited range, and say so in the file: FFmpeg's default is untagged BT.601
        color = "scale=in_range=pc:out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709"
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-framerate", str(fps), "-i", str(Path(td) / "%04d.png"), "-vf", color, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "24", "-movflags", "+faststart", str(OUT / "cloak.mp4")], check=True)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        SRC = Path(tmp) / "lamplighter.glb"
        lamp.build(1)[0].save(SRC)
        doc, rig, t, Q, X, info = sb.bake(SRC, CFG, Path(tmp) / "b.glb")
        which = sys.argv[1:] or ["plot", "strip", "film"]
        if "plot" in which:
            plot(doc, rig, t, X)
        if "strip" in which:
            sb.strip(doc, [CFG["clip"], info["out_clip"]], [0.0, 0.8, 1.2, 1.4, 1.7, 3.5], OUT / "strip.png", labels={CFG["clip"]: "driver clip", info["out_clip"]: "with springbake"}, size=(230, 370))
        if "film" in which:
            film(doc, info["out_clip"])

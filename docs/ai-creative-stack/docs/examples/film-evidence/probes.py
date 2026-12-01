#!/usr/bin/env python3
"""Probes behind docs/directing: what common film checks see, and what they miss, on clips whose truth is known.

  python docs/examples/film-evidence/probes.py            # all groups, about 10 minutes, writes result.json beside this file
  python docs/examples/film-evidence/probes.py clock size # some groups, printed only

Every clip is drawn here, so the right answer is known before anything is measured. Media goes to a temporary folder and is
deleted. Needs ffmpeg on PATH, numpy, scipy, opencv-python and trimesh. CPU only.
"""
import json
import math
import re
import subprocess
import sys
import tempfile
import wave
from fractions import Fraction
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
LOOPGATE = HERE.parents[2] / "kit/loopgate/loopgate.py"
W, H, FPS, N, SR = 1920, 1080, 60, 240, 48000


def run(args):
    return subprocess.run([str(a) for a in args], capture_output=True)


# ---------------------------------------------------------------- freeze
def background(rng):
    noise = (rng.integers(0, 2, (H // 8, W * 2 // 8), np.uint8) * 90 + 60).astype(np.float32)
    return cv2.resize(cv2.GaussianBlur(noise, (0, 0), 1.2), (W * 2, H), interpolation=cv2.INTER_CUBIC).clip(0, 255)


def hero(img, cx, cy, ang, size=170):
    s, r = 8, size // 2
    cv2.circle(img, (int(cx * s + .5), int(cy * s + .5)), (r - 20) * s, 225.0, -1, cv2.LINE_AA, 3)
    for k in range(3):
        a = ang + k * 2 * math.pi / 3
        cv2.circle(img, (int((cx + (r - 6) * math.cos(a)) * s + .5), int((cy + (r - 6) * math.sin(a)) * s + .5)), 14 * s, 20.0, -1, cv2.LINE_AA, 3)
    return img


def encode(path, frames):
    p = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(path)], stdin=subprocess.PIPE)
    for f in frames:
        p.stdin.write(np.clip(f, 0, 255).round().astype(np.uint8).tobytes())
    p.stdin.close()
    p.wait()
    return path


def freezedetect(path, d="0.5"):
    e = run(["ffmpeg", "-nostdin", "-hide_banner", "-i", path, "-vf", f"freezedetect=n=-60dB:d={d}", "-an", "-f", "null", "-"]).stderr.decode(errors="replace")
    a, b = re.findall(r"freeze_start: ([\d.]+)", e), re.findall(r"freeze_end: ([\d.]+)", e)
    return [[float(x), float(y) if y else None] for x, y in zip(a, b + [""] * (len(a) - len(b)))]


def decode(path):
    return np.frombuffer(run(["ffmpeg", "-nostdin", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "gray", "-"]).stdout, np.uint8).reshape(-1, H, W)


def steps(fr, box=None):
    out = []
    for i in range(len(fr) - 1):
        x0, y0, x1, y1 = box(i) if box else (0, 0, W, H)
        u0, v0, u1, v1 = box(i + 1) if box else (0, 0, W, H)
        out.append(float(np.abs(fr[i][y0:y1, x0:x1].astype(np.int16) - fr[i + 1][v0:v1, u0:u1]).mean()))
    return np.array(out)


def longest(d, thr):
    best = cur = 0
    for x in d:
        cur = cur + 1 if x < thr else 0
        best = max(best, cur)
    return best


def freeze(tmp):
    rng = np.random.default_rng(7)
    big, flat, half = background(rng), np.full((H, W), 96.0, np.float32), N // 2

    def bg(off):
        return cv2.warpAffine(big, np.float32([[1, 0, -off], [0, 1, 0]]), (W, H), flags=cv2.INTER_LINEAR)

    def push(i):
        z = 1 + 0.0002 * i
        return cv2.warpAffine(big[:, :W], np.float32([[z, 0, (1 - z) * W / 2], [0, z, (1 - z) * H / 2]]), (W, H), flags=cv2.INTER_LINEAR)

    def stop(i, a=90, b=150):  # everything stops from a to b, then continues
        return i if i < a else a if i < b else i - (b - a)

    grain = [rng.normal(0, 3, (H, W)).astype(np.float32) for _ in range(12)]
    around = lambda r: (lambda i: (960 - r, 540 - r, 960 + r, 540 + r))
    follow = lambda i: (1400 - 3 * i - 60, 480, 1400 - 3 * i + 60, 600)
    cases = {
        "hero 170 px turns, plain still background": ((hero(flat.copy(), 960, 540, i * .05) for i in range(N)), {"hero box": around(85)}),
        "hero 170 px slides 2 px per frame": ((hero(flat.copy(), 400 + 2 * i, 540, 0) for i in range(N)), {}),
        "hero 600 px turns, plain still background": ((hero(flat.copy(), 960, 540, i * .05, 600) for i in range(N)), {}),
        "slow push-in, 0.02 percent per frame": ((push(i) for i in range(N)), {}),
        "camera follows, actor freezes at half": ((hero(bg(3 * i), 960, 540, .05 * min(i, half)) for i in range(N)), {"loose box 170 px": around(85), "box inside the silhouette 120 px": around(60)}),
        "camera pans past, actor freezes at half": ((hero(bg(3 * i), 1400 - 3 * i, 540, .05 * min(i, half)) for i in range(N)), {"fixed screen region": lambda i: (600, 455, 1400, 625), "box that follows the actor": follow}),
        "everything stops for 1 s": ((hero(bg(3 * stop(i)), 960, 540, .05 * stop(i)) for i in range(N)), {}),
        "everything stops for 1 s, under grain": ((hero(bg(3 * stop(i)), 960, 540, .05 * stop(i)) + grain[i % 12] for i in range(N)), {}),
        "12-frame stall, motion resumes on schedule": ((hero(bg(3 * (91 if 91 <= i < 103 else i)), 960, 540, .05 * (91 if 91 <= i < 103 else i)) for i in range(N)), {}),
    }
    out = {}
    for k, (name, (frames, boxes)) in enumerate(cases.items()):
        f = encode(tmp / f"f{k}.mp4", frames)
        fr = decode(f)
        d = steps(fr)
        r = {"freezedetect_0.5s": freezedetect(f), "mean_gray_change": round(float(d.mean()), 3), "longest_run_below_0.5": longest(d, .5)}
        for label, box in boxes.items():
            x = steps(fr, box)
            r[label] = {"first_half": round(float(x[:half - 1].mean()), 3), "second_half": round(float(x[half + 1:].mean()), 3), "longest_run_below_0.5": longest(x, .5)}
        if "stall" in name:
            r["freezedetect_0.1s"] = freezedetect(f, "0.1")
        if ("freezes" in name and "follows" in name or "grain" in name or "stall" in name) and LOOPGATE.is_file():
            t = run([sys.executable, LOOPGATE, f, "--loop", "none", "--fps", FPS, "--frames", N, "--size", f"{W}x{H}"]).stdout.decode(errors="replace")
            r["loopgate"] = {k: next((x.split()[0] for x in t.splitlines() if x.split()[1:2] == [k]), None) for k in ("repeats", "colorTags")}
        out[name] = r
    clean, stall = lambda i: hero(bg(3 * i), 960, 540, .05 * i), lambda i: hero(bg(3 * (91 if 91 <= i < 103 else i)), 960, 540, .05 * (91 if 91 <= i < 103 else i))
    sheet = range(0, N, 15)
    out["contact sheet every 0.25 s"] = {"frames_shown": len(sheet), "frames_not_shown": N - len(sheet),
                                         "largest_pixel_difference_between_the_stalled_and_the_smooth_sheet": float(max(np.abs(clean(i) - stall(i)).max() for i in sheet))}
    return out


# ---------------------------------------------------------------- sound
def save(path, x):
    x = np.repeat(np.clip(x, -1, 1)[:, None], 2, 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2), w.setsampwidth(3), w.setframerate(SR)
        w.writeframes((x * (2 ** 23 - 1)).round().astype("<i4").copy().view(np.uint8).reshape(-1, 4)[:, :3].tobytes())
    return path


def meter(path):
    e = run(["ffmpeg", "-nostdin", "-hide_banner", "-i", path, "-map", "0:a:0", "-af", "ebur128=peak=true:framelog=quiet", "-f", "null", "-"]).stderr.decode(errors="replace")
    return {"lufs": float(re.findall(r"I:\s+(-?[\d.]+) LUFS", e)[-1]), "dbtp": float(re.findall(r"True peak:\s+Peak:\s+(-?[\d.]+) dBFS", e)[-1])}


def pcm(path, *pre):
    return np.frombuffer(run(["ffmpeg", "-nostdin", "-v", "error", *pre, "-i", path, "-map", "0:a:0", "-f", "f32le", "-ac", "1", "-ar", SR, "-"]).stdout, np.float32)


def sound(tmp):
    from scipy import signal
    rng, n = np.random.default_rng(3), 8 * SR
    t = np.arange(n) / SR
    mix = sum(.06 * signal.sawtooth(2 * np.pi * f * t) for f in (110, 164.8, 220, 277.2))
    for k in range(16):
        s, m, m2 = k * SR // 2, 12000, 3000
        tt = np.arange(m) / SR
        mix[s:s + m] += np.exp(-tt * 28) * np.sin(2 * np.pi * (55 + 120 * np.exp(-tt * 40)) * tt) * .9
        mix[s + SR // 4:s + SR // 4 + m2] += np.exp(-np.arange(m2) / 500) * rng.normal(0, .35, m2)

    def limited(x, drive, peak=-2.0):
        y = np.tanh(x * drive)
        return y * 10 ** (peak / 20) / np.abs(signal.resample_poly(y, 4, 1)).max()

    out = {"before and after AAC": {}}
    for name, x in (("beat, limited gently", limited(mix, 1)), ("beat, limited hard", limited(mix, 6)), ("noise bursts, clipped", limited(np.sign(rng.normal(0, 1, n)) * (np.sin(4 * np.pi * t) > 0), 1))):
        w = save(tmp / "m.wav", x)
        r = {"wav": meter(w)}
        for br in ("128k", "192k", "320k"):
            run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", w, "-c:a", "aac", "-b:a", br, tmp / "m.m4a"])
            r["aac " + br] = meter(tmp / "m.m4a")
        out["before and after AAC"][name] = r
    base = limited(mix, 2)
    out["one mix, then reversed, then with its halves swapped"] = [meter(save(tmp / "a.wav", x)) for x in (base, base[::-1].copy(), np.concatenate([base[n // 2:], base[:n // 2]]))]
    film = np.random.default_rng(5).normal(0, 10 ** (-52 / 20), n)
    r5 = np.random.default_rng(6)
    for f in (30, 180, 210, 240, 270, 330):
        film[f * 800:f * 800 + 4800] += .35 * np.exp(-np.arange(4800) / 600) * r5.normal(0, .5, 4800)
    film[312000:360000] += .25 * np.hanning(48000) * sum(np.sin(2 * np.pi * k * np.arange(48000) / SR) for k in (220, 277, 330)) / 3
    q = meter(save(tmp / "q.wav", film))
    out["quiet film: room tone, six small hits, one chord"] = {**q, "gain_to_-14_lufs": round(-14 - q["lufs"], 1), "true_peak_after_that_gain": round(q["dbtp"] - 14 - q["lufs"], 1)}
    click = np.zeros(n)
    click[SR:SR + 96] = np.sin(np.arange(96) / 96 * np.pi * 8) * .9  # exactly on frame 60 of a 60 fps film
    save(tmp / "c.wav", click)
    run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", "color=black:s=320x180:r=60:d=8,drawbox=x=0:y=0:w=320:h=180:color=white:t=fill:enable='eq(n,60)'", "-i", tmp / "c.wav",
         "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", tmp / "s.mp4"])
    run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", tmp / "s.mp4", "-vn", "-c", "copy", tmp / "s.aac"])
    run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", tmp / "s.mp4", "-c", "copy", tmp / "s.mkv"])
    late = lambda x: int(np.argmax(np.abs(x) > .2 * np.abs(x).max())) - SR
    out["click on frame 60, samples late after encoding"] = {"mp4": late(pcm(tmp / "s.mp4")), "mp4, player ignores the edit list": late(pcm(tmp / "s.mp4", "-ignore_editlist", "1")),
                                                              "raw aac copied out": late(pcm(tmp / "s.aac")), "stream copied to mkv": late(pcm(tmp / "s.mkv")), "samples_per_frame_at_60": SR // 60}
    v = np.frombuffer(run(["ffmpeg", "-nostdin", "-v", "error", "-i", tmp / "s.mp4", "-map", "0:v", "-f", "rawvideo", "-pix_fmt", "gray", "-"]).stdout, np.uint8).reshape(-1, 180, 320).mean((1, 2))
    out["flash decoded on frame"] = int(np.argmax(v > 128))
    return out


# ---------------------------------------------------------------- clock
def half_up(x):
    return (2 * x.numerator + x.denominator) // (2 * x.denominator)


def clock(tmp):
    out = {"beats": {}, "samples per frame": {}}
    for fps, bpm in ((Fraction(60), 120), (Fraction(60), 128), (Fraction(24), 128), (Fraction(30), 140), (Fraction(25), 120), (Fraction(30000, 1001), 120)):
        per = fps * 60 / bpm
        out["beats"][f"{bpm} BPM at {fps} fps"] = {"frames_per_beat": str(per), "drift_at_beat_64_if_the_step_is_rounded": round(float(64 * half_up(per) - 64 * per), 2),
                                                   "worst_error_if_rounded_once": round(float(max(abs(half_up(k * per) - k * per) for k in range(65))), 3)}
    for sr in (48000, 44100):
        for fps in (Fraction(24), Fraction(30), Fraction(60), Fraction(30000, 1001), Fraction(24000, 1001)):
            out["samples per frame"][f"{sr} at {fps}"] = str(sr / fps)
    halves = [k for k in range(65) if (k * Fraction(225, 8)).denominator == 2]
    out["128 BPM at 60 fps, beats on a half frame"] = {"count": len(halves), "python_round_differs_from_half_up": sum(round(k * Fraction(225, 8)) != half_up(k * Fraction(225, 8)) for k in halves)}
    out["floor((k / fps) * fps) is not k, of 3600"] = {str(f): sum(math.floor(k / f * f) != k for k in range(3600)) for f in (24, 25, 30, 60)}
    out["floor((t - start) * 60) wrong in a 360-frame shot"] = {f"start {s / 60:g} s": sum(math.floor(((s + k) / 60 - s / 60) * 60) != k for k in range(360)) for s in (120, 96)}
    out["floor((k / fps) * fps + 1e-6) wrong, 24 25 30 60"] = sum(math.floor(k / f * f + 1e-6) != k for f in (24, 25, 30, 60) for k in range(3600))
    out["floor((t - start) * 60 + 1e-6) wrong, same shots"] = sum(math.floor(((s + k) / 60 - s / 60) * 60 + 1e-6) != k for s in (120, 96) for k in range(360))
    return out


# ---------------------------------------------------------------- size
def size(tmp):
    import trimesh

    def project(v, f35, dist, yaw):
        c, s, fpx = math.cos(yaw), math.sin(yaw), f35 / 36 * W
        p = v @ np.array([[c, 0, -s], [0, 1, 0], [s, 0, c]]).T
        z = dist - p[:, 2]
        return np.c_[W / 2 + fpx * p[:, 0] / z, H / 2 - fpx * p[:, 1] / z, z]

    def ids(meshes, *cam):
        z, idm = np.full((H, W), np.inf), np.full((H, W), -1)
        for k, m in enumerate(meshes):
            P = project(m.vertices, *cam)
            for f in m.faces:
                t = P[f]
                x0, y0 = np.maximum(np.floor(t[:, :2].min(0)).astype(int), 0)
                x1, y1 = np.minimum(np.ceil(t[:, :2].max(0)).astype(int), (W - 1, H - 1))
                den = (t[1, 1] - t[2, 1]) * (t[0, 0] - t[2, 0]) + (t[2, 0] - t[1, 0]) * (t[0, 1] - t[2, 1])
                if x1 < x0 or y1 < y0 or abs(den) < 1e-9:
                    continue
                xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + .5, np.arange(y0, y1 + 1) + .5)
                a = ((t[1, 1] - t[2, 1]) * (xs - t[2, 0]) + (t[2, 0] - t[1, 0]) * (ys - t[2, 1])) / den
                b = ((t[2, 1] - t[0, 1]) * (xs - t[2, 0]) + (t[0, 0] - t[2, 0]) * (ys - t[2, 1])) / den
                d = a * t[0, 2] + b * t[1, 2] + (1 - a - b) * t[2, 2]
                sub = z[y0:y1 + 1, x0:x1 + 1]
                hit = (a >= 0) & (b >= 0) & (a + b <= 1) & (d < sub)
                sub[hit] = d[hit]
                idm[y0:y1 + 1, x0:x1 + 1][hit] = k
        return idm

    def report(subject, hide=(), cam=(50, 6, 0.0)):
        box = project(trimesh.bounds.corners(subject.bounds), *cam)
        alone, seen = ids([subject], *cam) == 0, ids([subject, *hide], *cam) == 0
        span = lambda m: int(np.ptp(np.where(m.any(0))[0]) + 1) if m.any() else 0
        parts = cv2.connectedComponentsWithStats(seen.astype(np.uint8))[2][1:]
        return {"projected_box_px": round(float(np.ptp(box[:, 0]))), "silhouette_on_screen_px": span(alone), "visible_span_px": span(seen),
                "widest_visible_piece_px": int(parts[:, 2].max()) if len(parts) else 0, "visible_share": round(float(seen.sum() / max(1, alone.sum())), 2)}

    def at(m, p):
        m = m.copy()
        m.apply_translation(p)
        return m

    figure = trimesh.util.concatenate([trimesh.creation.capsule(height=.9, radius=.18), at(trimesh.creation.icosphere(subdivisions=2, radius=.17), [0, 0, 1.25])])
    figure.apply_transform(trimesh.transformations.rotation_matrix(-math.pi / 2, [1, 0, 0]))
    rod = trimesh.creation.cylinder(radius=.04, height=1.6, sections=16)
    rod.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [0, 1, 0]))
    rod.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 4, [0, 1, 0]))
    slat, wall = trimesh.creation.box([.10, 3, .05]), trimesh.creation.box([2, 3, .1])
    return {"figure in the open": report(figure), "figure behind a fence": report(figure, [at(slat, [-.8 + .16 * i, .5, .8]) for i in range(11)]),
            "figure half behind a wall": report(figure, [at(wall, [-1.02, .5, .8])]), "figure leaving the frame": report(at(figure, [2.2, 0, 0])),
            "thin rod seen end on": report(rod, (), (50, 6, -math.pi / 4)),
            "horizontal field of view": {f"{f} mm": {"36 mm wide sensor": round(2 * math.degrees(math.atan(18 / f)), 1), "24.89 mm wide sensor": round(2 * math.degrees(math.atan(24.89 / 2 / f)), 1)} for f in (35, 50, 85)}}


# ---------------------------------------------------------------- seam
def seam(tmp):
    def wheel(deg, n=5, s=16):
        im = np.full((360, 360, 3), 40, np.uint8)
        for k in range(n):
            t = math.radians(deg + k * 360 / n)
            cv2.line(im, (180 * s, 180 * s), (int((180 + 150 * math.cos(t)) * s), int((180 + 150 * math.sin(t)) * s)), (230, 200, 120), 14, cv2.LINE_AA, 4)
        cv2.circle(im, (180 * s, 180 * s), 160 * s, (200, 200, 200), 8, cv2.LINE_AA, 4)
        return im

    diff = lambda a, b: float(np.abs(a.astype(np.int16) - b).mean())
    out = {}
    for label, count in (("48 frames, right", 48), ("49 frames, frame 0 shown twice", 49), ("50 frames, ticks back one step", 50), ("46 frames, skips two steps", 46), ("96 frames, two turns, right", 96)):
        fr = [wheel(1.5 * i) for i in range(count)]  # one fifth of a turn, 72 degrees, is the true period of 48 frames
        step = float(np.median([diff(a, b) for a, b in zip(fr, fr[1:])]))
        back = [k for k in range(2, count - 1) if diff(fr[k], fr[0]) < .1 * step and diff(fr[k + 1], fr[1]) < .1 * step] or ([count - 1] if diff(fr[-1], fr[0]) < .1 * step else [])
        r = {"ordinary_step": round(step, 2), "seam_step": round(diff(fr[-1], fr[0]), 2), "frame_0_comes_back_at": back[0] if back else None,
             "period_rule": "N/A, frame 0 does not come back" if not back else "PASS" if count % back[0] == 0 else "FAIL, frame count is not a whole number of periods"}
        if LOOPGATE.is_file():
            d = tmp / f"w{count}"
            d.mkdir()
            for i, f in enumerate(fr):
                cv2.imwrite(str(d / f"f{i:04d}.png"), f)
            t = run([sys.executable, LOOPGATE, d, "--loop", "seamless", "--fps", "24"]).stdout.decode(errors="replace")
            r["loopgate"] = {k: next((x.split()[0] for x in t.splitlines() if x.split()[1:2] == [k]), None) for k in ("seam", "seamVelocity", "terminalDuplicate")}
        out[label] = r
    return out


def main():
    groups = {"freeze": freeze, "sound": sound, "clock": clock, "size": size, "seam": seam}
    want = sys.argv[1:] or list(groups)
    ver = run(["ffmpeg", "-version"]).stdout.decode(errors="replace").split()
    res = {"made_by": "probes.py", "ffmpeg": ver[2] if len(ver) > 2 else None, "opencv": cv2.__version__, "numpy": np.__version__}
    for g in want:
        with tempfile.TemporaryDirectory() as td:
            res[g] = groups[g](Path(td))
        print(json.dumps({g: res[g]}, indent=1), flush=True)
    if want == list(groups):
        (HERE / "result.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""loopgate: check that a loop or film is technically sound, with numbers.

  python loopgate.py <frames folder | video | page.html | url> [--spec spec.json] [--json report.json]
      [--loop seamless|cut|none] [--fps 24] [--frames 48] [--duration 2.0] [--pix-fmt yuv420p] [--alpha none|straight|premultiplied]
      [--mask folder] [--cadence 2] [--hold 0-9,140-155] [--size 640x360] [--page]

Every check reports PASS, FAIL, UNKNOWN or N/A. Exit 0 pass, 1 a check failed, 2 a required check is unknown, 3 bad input.
Needs numpy, scipy, Pillow, opencv-python; ffmpeg and ffprobe for video; Node 22+ and Chrome for pages.
"""
import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from scipy import ndimage

HERE = Path(__file__).resolve().parent
IMG = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
VID = {".mp4", ".mov", ".webm", ".mkv", ".m4v", ".gif", ".apng", ".avi"}
ANALYSIS_W = 320
CHECKS = ["container", "timestamps", "colorTags", "alphaPresent", "sequence", "seam", "seamVelocity", "terminalDuplicate", "overrun",
          "repeats", "dropped", "seek", "alphaConvention", "alphaFringe", "matteHoles", "maskFlicker"]


class BadInput(Exception):
    pass


def res(status, detail, **numbers):
    return {"status": status, "detail": detail, **clean(numbers)}


def clean(v):
    """JSON-safe copy: no NaN, no numpy types."""
    if isinstance(v, dict):
        return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    if isinstance(v, (np.bool_, bool)):
        return bool(v)
    if isinstance(v, (np.integer, int)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        return round(float(v), 6) if math.isfinite(float(v)) else None
    return v


# ------------------------------------------------------------------ input
class Frames:
    """Random access to full frames (RGBA uint8) and a cached low-resolution float copy for motion work."""

    def __init__(self, kind):
        self.kind, self.n, self.size, self.has_alpha, self.hashes, self.low, self.low_a = kind, 0, None, False, [], [], []
        self.paths, self.video, self.probe, self.problems, self.numbers, self.arrays, self.decoder = [], None, None, [], [], None, []

    def add(self, rgba):
        h, w = rgba.shape[:2]
        if self.size is None:
            self.size = (w, h)
        elif self.size != (w, h):
            self.problems.append(f"frame {self.n} is {w}x{h}, not {self.size[0]}x{self.size[1]}")
            rgba = cv2.resize(rgba, self.size, interpolation=cv2.INTER_AREA)
        self.hashes.append(hashlib.sha256(rgba.tobytes()).hexdigest())
        s = min(1.0, ANALYSIS_W / self.size[0])
        dim = (max(8, round(self.size[0] * s)), max(8, round(self.size[1] * s)))
        a = rgba[..., 3:4].astype(np.float32) / 255
        comp = rgba[..., :3].astype(np.float32) * a + 127.5 * (1 - a)  # transparent areas count as mid gray
        self.low.append(cv2.resize(comp, dim, interpolation=cv2.INTER_AREA))
        self.low_a.append(cv2.resize(a[..., 0], dim, interpolation=cv2.INTER_AREA))
        self.n += 1

    def full(self, i):
        if self.arrays is not None:
            return self.arrays[i]
        if self.paths:
            return load_rgba(self.paths[i])[0]
        return decode_one(self.video, i, self.size, self.decoder)


def load_rgba(p):
    with Image.open(p) as im:
        alpha = im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info
        return np.asarray(im.convert("RGBA")), alpha


def run(args):
    r = subprocess.run(args, capture_output=True)
    if r.returncode != 0:
        raise BadInput(f"{args[0]} failed: {r.stderr.decode(errors='replace')[-300:]}")
    return r.stdout


def decode_one(video, i, size, decoder):
    raw = run(["ffmpeg", "-v", "error", *decoder, "-i", str(video), "-vf", f"select=eq(n\\,{i})", "-fps_mode", "passthrough", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgba", "-"])
    return np.frombuffer(raw, np.uint8).reshape(size[1], size[0], 4).copy()


def load_folder(folder):
    f = Frames("frames")
    files = sorted(p for p in Path(folder).iterdir() if p.suffix.lower() in IMG)
    if len(files) < 2:
        raise BadInput(f"{folder}: fewer than two image frames")
    numbered = [re.search(r"(\d+)$", p.stem) for p in files]
    if all(numbered):
        f.numbers = [int(m.group(1)) for m in numbered]
        files = [p for _, p in sorted(zip(f.numbers, files))]
        f.numbers.sort()
    alphas = []
    for p in files:
        rgba, a = load_rgba(p)
        alphas.append(a)
        f.add(rgba)
    f.paths, f.has_alpha = files, all(alphas)
    if any(alphas) and not all(alphas):
        f.problems.append("some frames have an alpha channel and some do not")
    return f


def load_arrays(arrays):
    """Frames already in memory: uint8 arrays of shape (h, w, 3) or (h, w, 4)."""
    f = Frames("frames")
    f.has_alpha = all(a.shape[2] == 4 for a in arrays)
    f.arrays = [a if a.shape[2] == 4 else np.dstack([a, np.full(a.shape[:2], 255, np.uint8)]) for a in arrays]
    if len(arrays) < 2:
        raise BadInput("fewer than two frames")
    for a in f.arrays:
        f.add(a)
    return f


def ffprobe(path):
    out = json.loads(run(["ffprobe", "-v", "error", "-count_frames", "-show_streams", "-show_format", "-of", "json", str(path)]))
    v = next((s for s in out.get("streams", []) if s.get("codec_type") == "video"), None)
    if not v:
        raise BadInput(f"{path}: no video stream")
    pts = json.loads(run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "frame=pts_time,best_effort_timestamp_time", "-of", "json", str(path)]))
    times = []
    for fr in pts.get("frames", []):
        t = fr.get("pts_time", fr.get("best_effort_timestamp_time"))
        if t is not None and t != "N/A":
            times.append(float(t))
    return {"stream": v, "format": out.get("format", {}), "pts": times}


def has_alpha_format(pix, stream):
    # yuva*, rgba, bgra, argb, abgr, ya8, gbrap*, pal8 can carry alpha. VP8/VP9 store it out of band with alpha_mode.
    tags = {k.lower(): str(v) for k, v in (stream.get("tags") or {}).items()}
    return bool(re.match(r"(yuva|gbrap|rgba|bgra|argb|abgr|ya\d|pal8)", pix or "")) or tags.get("alpha_mode") == "1"


def load_video(path, spec):
    f = Frames("video")
    f.video, f.probe = Path(path), ffprobe(path)
    v = f.probe["stream"]
    w, h = int(v["width"]), int(v["height"])
    f.has_alpha = has_alpha_format(v.get("pix_fmt"), v)
    dec = f.decoder  # the native VP8 and VP9 decoders drop the alpha layer
    if v.get("codec_name") in ("vp8", "vp9") and f.has_alpha:
        dec += ["-c:v", "libvpx-vp9" if v["codec_name"] == "vp9" else "libvpx"]
    p = subprocess.Popen(["ffmpeg", "-v", "error", *dec, "-i", str(path), "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgba", "-"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    size = w * h * 4
    while True:
        buf = p.stdout.read(size)
        if len(buf) < size:
            break
        f.add(np.frombuffer(buf, np.uint8).reshape(h, w, 4))
    err = p.stderr.read().decode(errors="replace")
    p.wait()
    if p.returncode != 0 or f.n < 2:
        raise BadInput(f"{path}: decode failed or fewer than two frames. {err[-200:]}")
    return f


# ------------------------------------------------------------------ motion
def diff(a, b):
    """Mean absolute difference of two low-resolution frames after a light blur, 0 to 255."""
    return float(np.mean(np.abs(a - b)))


class Motion:
    """Adjacent-frame difference and optical flow statistics, including the wrap-around pair."""

    def __init__(self, frames):
        self.n = frames.n
        self.low = [cv2.GaussianBlur(x, (0, 0), 0.8) for x in frames.low]
        self.gray = [cv2.cvtColor(np.clip(x, 0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY) for x in self.low]
        self.d = np.array([diff(self.low[i], self.low[i + 1]) for i in range(self.n - 1)])
        self.seam = diff(self.low[-1], self.low[0])
        self._flow = {}
        self.dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
        self.noise = 0.02  # an 8-bit still re-encoded losslessly measures 0

    def flow(self, i, j):
        """Flow from frame i to j, plus how much of the difference the flow explains (0 to 1)."""
        k = (i, j)
        if k not in self._flow:
            a, b = self.gray[i], self.gray[j]
            fl = self.dis.calc(a, b, None)
            h, w = a.shape
            gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
            warp = cv2.remap(b, gx + fl[..., 0], gy + fl[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            raw = float(np.mean(np.abs(a.astype(np.float32) - b))) + 1e-6
            left = float(np.mean(np.abs(a.astype(np.float32) - warp)))
            mag = np.hypot(fl[..., 0], fl[..., 1])
            moving = np.abs(a.astype(np.float32) - b) > 6
            moving = ndimage.binary_dilation(moving, iterations=2)
            speed = float(np.mean(mag[moving])) if moving.sum() > 30 else 0.0
            self._flow[k] = {"f": fl, "explained": max(0.0, 1 - left / raw), "speed": speed, "moving": moving, "raw": raw}
        return self._flow[k]

    def step(self, i):
        """Step i is frame i to i + 1; step n - 1 is the wrap."""
        return self.flow(i, (i + 1) % self.n)

    def cuts(self):
        """Indices of steps that are hard cuts: far larger than their neighbours and not explained by motion."""
        out = []
        for i in range(len(self.d)):
            near = [self.d[j] for j in range(max(0, i - 4), min(len(self.d), i + 5)) if j != i]
            if not near:
                continue
            m = max(np.median(near), self.noise)
            if self.d[i] > 4 * m and self.d[i] > 4 and self.step(i)["explained"] < 0.5:
                out.append(i)
        return out


def local_steps(mo, cuts, k=3):
    """The k steps before and after the seam that are not cuts."""
    n = len(mo.d)
    tail = [i for i in range(n - 1, -1, -1) if i not in cuts][:k]
    head = [i for i in range(n) if i not in cuts][:k]
    return head, tail


# ------------------------------------------------------------------ checks: loop
def check_seam(mo, cuts, spec):
    if spec["loop"] == "none":
        return res("N/A", "not declared as a loop")
    if mo.n < 6:
        return res("UNKNOWN", "fewer than 6 frames: no distribution of ordinary motion to compare with")
    ordinary = np.array([x for i, x in enumerate(mo.d) if i not in cuts])
    if ordinary.max() < mo.noise:
        return res("PASS" if mo.seam < 2 * mo.noise else "FAIL", f"the film does not move and the seam differs by {mo.seam:.3f}", seam=mo.seam)
    head, tail = local_steps(mo, cuts)
    loc = [mo.d[i] for i in head + tail]
    ref = max(loc)
    # growth of motion between neighbouring steps: what an honest next step may look like
    ratios = [max(a, b) / max(min(a, b), mo.noise) for a, b in zip(ordinary[:-1], ordinary[1:])]
    grow = float(np.clip(np.percentile(ratios, 90) if ratios else 1, 1.0, 2.0))
    limit = ref * max(1.5, 1.15 * grow) + 2 * mo.noise
    pct = float(np.mean(ordinary <= mo.seam) * 100)
    # the pixel difference saturates once things move farther than their own detail, so the flow length is judged too
    sp = [mo.step(i)["speed"] for i in head + tail]
    seam_step = mo.step(mo.n - 1)
    sp_lim = 1.6 * max(sp) + 0.35
    far = seam_step["speed"] > sp_lim and seam_step["explained"] > 0.25 and float(np.median([mo.step(i)["explained"] for i in head + tail])) > 0.25
    nums = dict(seamSpeed=seam_step["speed"], localSpeedMax=max(sp), speedLimit=sp_lim, seam=mo.seam, localMax=ref, localMedian=float(np.median(loc)), ordinaryMedian=float(np.median(ordinary)), ordinaryP95=float(np.percentile(ordinary, 95)), percentile=pct, limit=limit, cuts=list(map(int, cuts)))
    txt = f"last to first differs by {mo.seam:.3f}; steps next to the seam {min(loc):.3f} to {ref:.3f}, all ordinary steps median {np.median(ordinary):.3f}, p95 {np.percentile(ordinary, 95):.3f}; limit {limit:.3f}; flow {seam_step['speed']:.2f} px against {min(sp):.2f} to {max(sp):.2f} (limit {sp_lim:.2f})"
    if mo.seam <= limit and not far:
        return res("PASS", txt, **nums)
    if spec["loop"] == "cut":
        return res("PASS", f"the seam is a declared cut. {txt}", **nums)
    return res("FAIL", txt, **nums)


def check_velocity(mo, cuts, spec):
    if spec["loop"] == "none":
        return res("N/A", "not declared as a loop")
    if spec["loop"] == "cut":
        return res("N/A", "the seam is a declared cut")
    n = mo.n
    if n < 8:
        return res("UNKNOWN", "fewer than 8 frames: no distribution of accelerations to compare with")
    if max(mo.d.max(), mo.seam) < mo.noise:
        return res("N/A", "the film does not move")
    bad = set(cuts)

    def accel(i):
        """Change of the motion field between step i - 1 and step i (steps modulo n), in analysis pixels, and as a signature change."""
        a, b = mo.step((i - 1) % n), mo.step(i % n)
        m = a["moving"] | b["moving"]
        if m.sum() < 30:
            return 0.0, 1.0, abs(a["speed"] - b["speed"])
        dv = np.hypot(a["f"][..., 0] - b["f"][..., 0], a["f"][..., 1] - b["f"][..., 1])[m]
        return float(np.mean(dv)), min(a["explained"], b["explained"]), abs(a["speed"] - b["speed"])

    inner = [(i, accel(i)) for i in range(1, n - 1) if i not in bad and i - 1 not in bad]
    seam = [accel(n - 1), accel(0)]  # into the seam step, out of the seam step
    inner_a = np.array([x[1][0] for x in inner])
    speeds = np.array([mo.step(i)["speed"] for i in range(n - 1) if i not in bad])
    rel = float(np.median([x[1][1] for x in inner]))
    seam_rel = min(s[1] for s in seam)
    d_all = np.append(mo.d, mo.seam)
    dd = np.array([abs(d_all[i] - d_all[i - 1]) for i in range(1, n - 1) if i not in bad and i - 1 not in bad])
    sd = max(abs(d_all[n - 1] - d_all[n - 2]), abs(d_all[0] - d_all[n - 1]))
    lim_stat = max(1.6 * float(dd.max()), 0.25 * float(np.median(d_all))) + 2 * mo.noise
    stat_bad = sd > lim_stat
    val = max(s[0] for s in seam)
    lim = max(1.6 * float(np.percentile(inner_a, 98)), 0.3 * float(np.median(speeds))) + 0.15
    flow_bad = val > lim
    nums = dict(seamAcceleration=val, ordinaryP98=float(np.percentile(inner_a, 98)), ordinaryMedian=float(np.median(inner_a)), limit=lim, medianSpeed=float(np.median(speeds)),
                flowExplains=rel, seamFlowExplains=seam_rel, stepChange=sd, stepChangeLimit=lim_stat)
    txt = f"velocity change at the seam {val:.2f} px per frame (ordinary p98 {np.percentile(inner_a, 98):.2f}, limit {lim:.2f}); difference-energy change {sd:.3f} (limit {lim_stat:.3f}); flow explains {rel * 100:.0f}% of ordinary change"
    if rel < 0.25:  # flow is not trustworthy on this material: fall back to the difference statistics
        if stat_bad:
            return res("FAIL", "flow is unreliable here; by difference statistics: " + txt, method="differences", **nums)
        return res("PASS", "flow is unreliable here; judged by difference statistics: " + txt, method="differences", **nums)
    if flow_bad and (stat_bad or val > 1.5 * lim):
        return res("FAIL", txt, method="flow", **nums)
    if flow_bad:
        return res("UNKNOWN", "flow and difference statistics disagree: " + txt, method="flow", **nums)
    return res("PASS", txt, method="flow", **nums)


def check_terminal(mo, frames, cuts, spec):
    if spec["loop"] == "none":
        return res("N/A", "not declared as a loop")
    head, tail = local_steps(mo, cuts)
    ref = float(np.median([mo.d[i] for i in head + tail])) if head else 0.0
    same = frames.hashes[0] == frames.hashes[-1]
    if ref < 2 * mo.noise:
        return res("UNKNOWN" if same else "PASS", f"motion next to the seam is {ref:.3f}, too slow to tell a duplicate from a slow loop" if same else "the last frame is not identical to the first", seam=mo.seam, local=ref)
    dup = same or mo.seam < 0.12 * ref
    if dup and spec.get("duplicateTerminal"):
        return res("PASS", "duplicate terminal frame, declared by the spec", seam=mo.seam, local=ref)
    if not dup and spec.get("duplicateTerminal"):
        return res("FAIL", f"the spec declares a duplicate terminal frame but the last and first frames differ by {mo.seam:.3f}", seam=mo.seam, local=ref)
    return res("FAIL" if dup else "PASS", f"last and first frames differ by {mo.seam:.3f}{' (byte-identical)' if same else ''}; neighbouring steps {ref:.3f}" + (": the loop plays that frame twice" if dup else ""), seam=mo.seam, local=ref, identical=same)


def check_overrun(mo, frames, cuts, spec):
    """The loop runs past its own period: its last m frames replay its first m, and the frame after those is not frame 0.

    The wrap then jumps back m frames. On a symmetric subject that jump is as long as an ordinary step, so the seam checks pass it.
    """
    if spec["loop"] == "none":
        return res("N/A", "not declared as a loop")
    if spec["loop"] == "cut":
        return res("N/A", "the seam is a declared cut")
    n = mo.n
    if n < 8:
        return res("UNKNOWN", "fewer than 8 frames: too short to look for a repeated start")
    if len(set(frames.hashes)) == 1:
        return res("N/A", "the film does not move")
    # only the part of the picture that ever changes: a small subject on a still field would vanish in a whole-frame mean
    lo, hi = mo.low[0].copy(), mo.low[0].copy()
    for x in mo.low[1:]:
        np.minimum(lo, x, out=lo)
        np.maximum(hi, x, out=hi)
    active = (hi - lo).max(axis=-1) > 6
    if active.sum() < 12:
        return res("UNKNOWN", f"only {int(active.sum())} analysis pixels ever change by more than 6 levels: too little to judge")
    part = [x[active] for x in mo.low]
    steps = [diff(part[i], part[i + 1]) for i in range(n - 1)]
    found = []
    for m in range(2, n - 1):
        step = float(np.median(steps[: m - 1]))
        if step < 0.3:  # the head must really move, or a still opening and a still ending would count as a replay
            continue
        tol = 0.25 * step
        if all(diff(part[n - m + j], part[j]) <= tol for j in range(m)) and diff(part[m], part[0]) > tol:
            found.append((m, step, diff(part[m], part[0])))  # frame m is the honest next frame, and the wrap shows frame 0
    if not found:
        return res("PASS", "no run of the last frames replays the first ones")
    m, step, gap = found[0]
    return res("FAIL", f"the last {m} frames repeat the first {m}, so the wrap jumps back {m - 1} frame{'s' if m > 2 else ''}: frame {m} should follow and differs from frame 0 by {gap:.3f} in the moving region (ordinary step {step:.3f}). A loop of {n - m} frames would close",
               overrun=m, suggestedFrames=n - m, ordinaryStep=step, gap=gap, movingShare=float(active.mean()))


# ------------------------------------------------------------------ checks: cadence
def check_repeats(mo, frames, cuts, spec):
    d, n = mo.d, mo.n
    moving = d[d > 4 * mo.noise]
    if len(moving) < max(3, 0.15 * len(d)):
        if d.max() < mo.noise:
            return res("UNKNOWN", "every frame is the same: declare a still if that is intended")
    ref = float(np.median(moving)) if len(moving) else 0.0
    still = [i for i in range(len(d)) if frames.hashes[i] == frames.hashes[i + 1] or d[i] < max(mo.noise, 0.06 * local_median(d, i))]
    runs = group(still)
    cad = int(spec.get("cadence") or 1)
    holds = spec.get("holds") or []

    def declared(a, b):
        return any(a >= lo and b <= hi for lo, hi in holds)

    if cad > 1:
        bad = [i for i in range(len(d)) if not any(lo <= i < hi for lo, hi in holds) and ((i + 1) % cad != 0) != (i in still)]
        return res("FAIL" if bad else "PASS", f"declared cadence {cad}: " + (f"{len(bad)} steps break it, first at frame {bad[0]}" if bad else f"all {len(d)} steps follow it"), breaks=bad[:20])
    if not runs:
        return res("PASS", f"no repeated frame in {n}; smallest step {d.min():.3f}, median moving step {ref:.3f}", smallest=float(d.min()), median=ref)
    # an even every-other-frame pattern is a style, not a fault, but it must be declared
    if len(still) >= 0.4 * len(d):
        for c in (2, 3, 4):
            pat = [((i + 1) % c != 0) == (i in still) for i in range(len(d))]
            if np.mean(pat) > 0.97:
                return res("UNKNOWN", f"frames repeat on a steady cadence of {c}: pass --cadence {c} if the animation is on {['', '', 'twos', 'threes', 'fours'][c]}", cadence=c)
    fails, unk, ok = [], [], []
    for a, b in runs:  # steps a..b are still: frames a..b+1 show one picture
        if declared(a, b + 1):
            ok.append([a, b + 1])
            continue
        before = d[a - 1] if a > 0 else None
        after = d[b + 1] if b + 1 < len(d) else None
        near = local_median(d, a, 6)
        abrupt = [x for x in (before, after) if x is not None and x > 0.35 * near and near > 4 * mo.noise]
        if before is None or after is None:
            unk.append([a, b + 1])
        elif len(abrupt) == 2:
            fails.append([a, b + 1])
        else:
            unk.append([a, b + 1])
    nums = dict(repeated=fails, undeclaredHolds=unk, declaredHolds=ok, median=ref)
    if fails:
        return res("FAIL", "motion stops dead at frames " + ", ".join(f"{a} to {b}" for a, b in fails[:6]), **nums)
    if unk:
        return res("UNKNOWN", "undeclared hold at frames " + ", ".join(f"{a} to {b}" for a, b in unk[:6]) + ": pass --hold if intended", **nums)
    return res("PASS", "only declared holds: " + ", ".join(f"{a} to {b}" for a, b in ok), **nums)


def local_median(d, i, k=5):
    near = [d[j] for j in range(max(0, i - k), min(len(d), i + k + 1)) if j != i and d[j] > 0.04]
    return float(np.median(near)) if near else 0.0


def group(idx):
    runs = []
    for i in idx:
        if runs and i == runs[-1][1] + 1:
            runs[-1][1] = i
        else:
            runs.append([i, i])
    return runs


def check_dropped(mo, frames, cuts, spec, repeats):
    """A dropped frame is one step about twice as long as its steady neighbours, still explained by motion."""
    d, n = mo.d, mo.n
    if n < 8:
        return res("UNKNOWN", "fewer than 8 frames")
    if d.max() < 4 * mo.noise:
        return res("N/A", "the film does not move")
    suspects, blind = [], 0
    still = {i for i in range(len(d)) if frames.hashes[i] == frames.hashes[i + 1] or d[i] < max(mo.noise, 0.06 * local_median(d, i))}
    cad = int(spec.get("cadence") or 1)
    if cad > 1:
        idx = [i for i in range(len(d)) if (i + 1) % cad == 0]
    else:
        idx = list(range(len(d)))
    seq = [i for i in idx if i not in cuts and i not in still]
    for p, i in enumerate(seq):
        near = [seq[q] for q in (p - 3, p - 2, p - 1, p + 1, p + 2, p + 3) if 0 <= q < len(seq)]
        near = [j for j in near if abs(j - i) <= 4 * cad]
        if len(near) < 4:
            continue
        dn = np.array([d[j] for j in near])
        if d[i] < 1.35 * np.median(dn):
            continue
        s = mo.step(i)
        sn = np.array([mo.step(j)["speed"] for j in near])
        spread = float(np.std(sn) / max(np.mean(sn), 1e-6))
        ratio = s["speed"] / max(np.median(sn), 1e-6)
        if s["explained"] < 0.3:
            blind += 1
            continue
        # energy ratio alone is not enough: it saturates for large moves, so the flow length decides
        if ratio > 1.55 and spread < 0.22 and np.median(sn) > 0.25:
            suspects.append({"frame": int(i + 1), "ratio": ratio, "spread": spread})
    nums = dict(suspects=suspects, unexplainedSteps=blind, cuts=list(map(int, cuts)))
    if suspects:
        s = suspects[0]
        return res("FAIL", f"{len(suspects)} step(s) about {s['ratio']:.2f} times as long as steady neighbours, first into frame {s['frame']}", **nums)
    cover = float(np.mean([mo.step(i)["explained"] for i in seq])) if seq else 0.0
    if cover < 0.2:
        return res("UNKNOWN", f"motion is too fast or too textureless for optical flow (explains {cover * 100:.0f}%)", **nums)
    return res("PASS", f"no double-length step among {len(seq)} moving steps; {len(cuts)} hard cut(s) set aside; flow explains {cover * 100:.0f}% of change", **nums)


# ------------------------------------------------------------------ checks: files
def check_sequence(frames, spec):
    p = list(frames.problems)
    if frames.kind == "video":
        return res("N/A", "single video file")
    if frames.numbers:
        miss = [k for a, b in zip(frames.numbers[:-1], frames.numbers[1:]) for k in range(a + 1, b)]
        dup = [a for a, b in zip(frames.numbers[:-1], frames.numbers[1:]) if a == b]
        if miss:
            p.append(f"missing frame number(s) {miss[:8]}")
        if dup:
            p.append(f"frame number(s) used twice {dup[:8]}")
    want = spec.get("frames")
    if want and frames.n != want:
        p.append(f"{frames.n} frames, spec says {want}")
    if spec.get("size") and tuple(spec["size"]) != frames.size and frames.kind != "page":
        p.append(f"{frames.size[0]}x{frames.size[1]}, spec says {spec['size'][0]}x{spec['size'][1]}")
    return res("FAIL" if p else "PASS", "; ".join(p) if p else f"{frames.n} frames of {frames.size[0]}x{frames.size[1]}, numbering without gaps", frames=frames.n, size=list(frames.size))


def check_container(frames, spec):
    if frames.kind != "video":
        return res("N/A", "not a video file")
    v, fm = frames.probe["stream"], frames.probe["format"]
    p, unk = [], []
    fr = lambda s: (lambda a: float(a[0]) / float(a[1]) if float(a[1]) else 0.0)(s.split("/"))  # noqa: E731
    r, a = fr(v.get("r_frame_rate", "0/1")), fr(v.get("avg_frame_rate", "0/1"))
    decoded = frames.n
    counted = int(v.get("nb_read_frames", decoded) or decoded)
    header = int(v["nb_frames"]) if str(v.get("nb_frames", "")).isdigit() else None
    dur = float(v.get("duration") or fm.get("duration") or 0)
    if spec.get("fps") and abs(r - spec["fps"]) > 0.01:
        p.append(f"frame rate {r:.3f}, spec says {spec['fps']}")
    if r and a and abs(r - a) / r > 0.02:
        p.append(f"average rate {a:.3f} differs from nominal {r:.3f}")
    if header is not None and header != decoded:
        p.append(f"header says {header} frames, {decoded} decode")
    if counted != decoded:
        p.append(f"ffprobe reads {counted} frames, ffmpeg decodes {decoded}")
    if spec.get("frames") and decoded != spec["frames"]:
        p.append(f"{decoded} frames, spec says {spec['frames']}")
    if spec.get("duration") and r and abs(dur - spec["duration"]) > 1 / r + 1e-3:
        p.append(f"duration {dur:.3f} s, spec says {spec['duration']}")
    if r and dur and abs(dur - decoded / r) > 1.5 / r:
        p.append(f"duration {dur:.3f} s does not match {decoded} frames at {r:.3f}")
    pix = v.get("pix_fmt")
    if spec.get("pixFmt") and pix != spec["pixFmt"]:
        p.append(f"pixel format {pix}, spec says {spec['pixFmt']}")
    if spec.get("size") and (int(v["width"]), int(v["height"])) != tuple(spec["size"]):
        p.append(f"{v['width']}x{v['height']}, spec says {spec['size'][0]}x{spec['size'][1]}")
    if spec.get("codec") and v.get("codec_name") != spec["codec"]:
        p.append(f"codec {v.get('codec_name')}, spec says {spec['codec']}")
    if spec.get("fps") and not r:
        unk.append("no frame rate in the stream")
    nums = dict(fps=r, avgFps=a, frames=decoded, headerFrames=header, duration=dur, pixFmt=pix, codec=v.get("codec_name"), size=[int(v["width"]), int(v["height"])])
    if p:
        return res("FAIL", "; ".join(p), **nums)
    if unk:
        return res("UNKNOWN", "; ".join(unk), **nums)
    return res("PASS", f"{v.get('codec_name')} {v['width']}x{v['height']} {pix}, {decoded} frames at {r:.3f} fps, {dur:.3f} s", **nums)


def check_timestamps(frames, spec):
    if frames.kind != "video":
        return res("N/A", "not a video file")
    t = np.array(frames.probe["pts"])
    if len(t) < 3:
        return res("UNKNOWN", "no usable timestamps")
    dt = np.diff(t)
    m = float(np.median(dt))
    if m <= 0:
        return res("FAIL", "timestamps do not advance")
    bad = [int(i + 1) for i, x in enumerate(dt) if abs(x - m) > 0.35 * m]
    return res("FAIL" if bad else "PASS", (f"{len(bad)} irregular interval(s), first before frame {bad[0]} ({dt[bad[0] - 1] * 1000:.1f} ms against {m * 1000:.1f} ms)" if bad else f"{len(t)} timestamps evenly spaced at {m * 1000:.2f} ms"), median=m, irregular=bad[:20])


def check_color(frames, spec):
    if frames.kind != "video":
        return res("N/A", "not a video file")
    v = frames.probe["stream"]
    keys = {"matrix": "color_space", "primaries": "color_primaries", "transfer": "color_transfer", "range": "color_range"}
    got = {k: (v.get(f) if v.get(f) not in (None, "unknown", "unspecified", "reserved") else None) for k, f in keys.items()}
    want = spec.get("color") or {}
    bad = [f"{k} {got.get(k) or 'missing'}, spec says {x}" for k, x in want.items() if got.get(k) != x]
    if bad:
        return res("FAIL", "; ".join(bad), **got)
    missing = [k for k, x in got.items() if x is None]
    if missing:
        return res("UNKNOWN", f"not tagged: {', '.join(missing)}. Players will guess", **got)
    return res("PASS", ", ".join(f"{k} {x}" for k, x in got.items()), **got)


def alpha_indices(frames, k=16):
    n = frames.n
    return sorted({round(i * (n - 1) / max(1, k - 1)) for i in range(min(k, n))})


def check_alpha_present(frames, spec):
    want = spec["alpha"]
    lo = min(float(a.min()) for a in frames.low_a)
    part = float(np.mean([np.mean((a > 0.02) & (a < 0.98)) for a in frames.low_a]))
    trans = float(np.mean([np.mean(a < 0.02) for a in frames.low_a]))
    nums = dict(channel=frames.has_alpha, minimum=lo, transparentShare=trans, partialShare=part)
    if want == "none":
        if frames.has_alpha and lo < 0.98:
            return res("UNKNOWN", f"alpha is in use ({trans * 100:.1f}% transparent) but the spec does not say how: pass --alpha straight or premultiplied", **nums)
        return res("N/A", "opaque, as declared" if not frames.has_alpha else "an alpha channel exists but is fully opaque", **nums)
    if not frames.has_alpha:
        return res("FAIL", "alpha was declared but the pixel format has no alpha channel", **nums)
    if lo > 0.98:
        return res("FAIL", "the alpha channel exists but every pixel is opaque", **nums)
    if trans > 0.9995:
        return res("FAIL", "every pixel is transparent", **nums)
    return res("PASS", f"alpha in use: {trans * 100:.1f}% transparent, {part * 100:.2f}% partial", **nums)


# ------------------------------------------------------------------ checks: matte quality
def edge_samples(rgba):
    """Partial-alpha pixels with the color of the nearest solidly opaque pixel. Colors 0 to 1."""
    a = rgba[..., 3].astype(np.float32) / 255
    rgb = rgba[..., :3].astype(np.float32) / 255
    solid = ndimage.binary_erosion(a > 0.975, iterations=2)
    part = (a > 0.08) & (a < 0.92)
    if solid.sum() < 40 or part.sum() < 40:
        return None
    dist, (iy, ix) = ndimage.distance_transform_edt(~solid, return_indices=True)
    part &= dist < 10
    if part.sum() < 40:
        return None
    ys, xs = np.nonzero(part)
    inside = rgb[iy[ys, xs], ix[ys, xs]]
    # natural variation: solid pixels against solid pixels about 3 px deeper inside
    ring = solid & ~ndimage.binary_erosion(solid, iterations=2)
    deep = ndimage.binary_erosion(solid, iterations=4)
    nat = np.zeros((1, 3), np.float32)
    if deep.sum() > 40 and ring.sum() > 40:
        _, (jy, jx) = ndimage.distance_transform_edt(~deep, return_indices=True)
        ry, rx = np.nonzero(ring)
        nat = rgb[ry, rx] - rgb[jy[ry, rx], jx[ry, rx]]
    return {"alpha": a[ys, xs], "edge": rgb[ys, xs], "inside": inside, "natural": nat}


def collect_edges(frames):
    got = [edge_samples(frames.full(i)) for i in alpha_indices(frames)]
    got = [g for g in got if g]
    if not got:
        return None
    cat = {k: np.concatenate([g[k] for g in got]) for k in ("alpha", "edge", "inside", "natural")}
    return cat


def fit_bleed(al, dev):
    """Least squares dev = slope * (1 - alpha), per channel. Returns slope (3,) and R squared."""
    x = 1 - al
    sl = (x[:, None] * dev).sum(0) / max(float((x * x).sum()), 1e-9)
    tot = float((dev ** 2).sum())
    left = float(((dev - x[:, None] * sl) ** 2).sum())
    return sl, (1 - left / tot if tot > 1e-9 else 0.0)


def alpha_reading(e):
    al, ed, ins = e["alpha"], e["edge"], e["inside"]
    straight_dev = ed - ins                           # straight data: edge color equals inside color
    premul_dev = ed - al[:, None] * ins               # premultiplied data: edge color equals alpha times inside color
    over = float(np.mean(ed.max(1) > al + 0.02))      # premultiplied color can never exceed alpha
    bright = float(np.mean(ins.max(1)))
    return {"straightError": float(np.mean(np.abs(straight_dev))), "premultipliedError": float(np.mean(np.abs(premul_dev))), "overAlpha": over, "insideBrightness": bright}


def check_convention(frames, spec, e):
    want = spec["alpha"]
    if want == "none" or not frames.has_alpha:
        return res("N/A", "no alpha declared")
    if e is None:
        return res("UNKNOWN", "no soft edge pixels next to solid color: the convention cannot be read from the data")
    r = alpha_reading(e)
    if r["insideBrightness"] < 0.12:
        return res("UNKNOWN", "the subject is nearly black: straight and premultiplied look the same", **r)
    txt = f"edge color against the inside color: straight error {r['straightError']:.3f}, premultiplied error {r['premultipliedError']:.3f}; {r['overAlpha'] * 100:.0f}% of edge pixels exceed their alpha"
    looks_pre = r["premultipliedError"] < 0.5 * r["straightError"] and r["overAlpha"] < 0.05
    looks_str = r["straightError"] < 0.7 * r["premultipliedError"] and r["overAlpha"] > 0.2
    if want == "straight":
        if looks_pre:
            return res("FAIL", "declared straight, stored premultiplied. " + txt, **r)
        return res("PASS" if looks_str or r["overAlpha"] > 0.2 else "UNKNOWN", txt, **r)
    if r["overAlpha"] > 0.2:
        return res("FAIL", "declared premultiplied, but colors exceed alpha, so it is stored straight. " + txt, **r)
    return res("PASS" if looks_pre else "UNKNOWN", txt, **r)


def composite(rgb, a, bg):
    return rgb * a[..., None] + np.asarray(bg) * (1 - a[..., None])


def check_fringe(frames, spec, e, conv):
    want = spec["alpha"]
    if want == "none" or not frames.has_alpha:
        return res("N/A", "no alpha declared")
    if e is None:
        return res("UNKNOWN", "no soft edge pixels next to solid color")
    al, ed, ins = e["alpha"], e["edge"], e["inside"]
    if want == "premultiplied":
        dev = np.clip(ed / np.maximum(al[:, None], 0.08), 0, 1.5) - ins
    else:
        dev = ed - ins
    slope, r2 = fit_bleed(al, dev)
    nat = float(np.sqrt(np.mean(e["natural"] ** 2)))
    size = float(np.linalg.norm(slope)) / math.sqrt(3)
    # what a viewer would see: worst mean edge error on black and on white
    vis = {}
    for name, bg in (("black", 0.0), ("white", 1.0)):
        want_c = ins * al[:, None] + bg * (1 - al[:, None])
        got_c = (ed if want == "premultiplied" else ed * al[:, None]) + bg * (1 - al[:, None])
        vis[name] = float(np.mean((got_c - want_c).mean(1)))
    col = np.clip(np.median(ins, 0) + slope, 0, 1)
    nums = dict(bleed=size, r2=r2, natural=nat, slope=slope.tolist(), bleedColor=col.tolist(), shiftOnBlack=vis["black"], shiftOnWhite=vis["white"], samples=int(len(al)))
    limit = max(0.10, 1.6 * nat)
    txt = f"edge color drifts {size:.3f} toward ({', '.join(f'{c:.2f}' for c in col)}) as alpha falls (limit {limit:.3f}, fit {r2:.2f}); mean shift {vis['black']:+.3f} on black, {vis['white']:+.3f} on white"
    if size > limit and r2 > 0.25:
        kind = "color bleed" if np.ptp(slope) > 0.35 * max(size, 1e-6) and np.ptp(slope + np.median(ins, 0)) > 0.15 else "dark fringe" if slope.mean() < -0.08 else "light halo" if slope.mean() > 0.08 else "color bleed"
        return res("FAIL", f"{kind}: {txt}", **nums)
    if size > limit:
        return res("UNKNOWN", f"edge colors differ from the inside without a clear pattern: {txt}", **nums)
    return res("PASS", txt, **nums)


def check_holes(frames, spec):
    if not frames.has_alpha or spec["alpha"] == "none":
        return res("N/A", "no alpha declared")
    idx = alpha_indices(frames, 24)
    small, counts, big_sets = [], [], []
    for i in idx:
        a = frames.full(i)[..., 3].astype(np.float32) / 255
        body = a > 0.5
        area = int(body.sum())
        if area < 50:
            counts.append(0)
            continue
        filled = ndimage.binary_fill_holes(body)
        lab, k = ndimage.label(filled & ~body)
        if k:
            ar = ndimage.sum_labels(np.ones_like(lab), lab, range(1, k + 1))
            pin = [int(x) for x in ar if x < 0.003 * area]
            if pin:
                small.append({"frame": i, "count": len(pin), "largest": max(pin)})
            counts.append(int(sum(1 for x in ar if x >= 0.003 * area)))
        else:
            counts.append(0)
    nums = dict(pinholes=small[:10], largeHoles=counts)
    expected = spec.get("holes")
    if small:
        return res("FAIL", f"{sum(s['count'] for s in small)} pinhole(s) in {len(small)} of {len(idx)} sampled frames, first in frame {small[0]['frame']}", **nums)
    vals = set(counts)
    if expected is not None:
        bad = [(i, c) for i, c in zip(idx, counts) if c != expected]
        return res("FAIL" if bad else "PASS", f"{expected} hole(s) declared; " + (f"frame {bad[0][0]} has {bad[0][1]}" if bad else "every sampled frame agrees"), **nums)
    if vals == {0}:
        return res("PASS", f"no hole in {len(idx)} sampled frames", **nums)
    if len(vals) == 1:
        return res("PASS", f"{counts[0]} hole(s), the same in all {len(idx)} sampled frames, so taken as part of the subject", **nums)
    most = max(vals, key=counts.count)
    odd = [idx[k] for k, c in enumerate(counts) if c != most]
    if len(odd) <= 0.4 * len(idx):
        return res("FAIL", f"holes come and go: usually {most}, but frame(s) {odd[:6]} differ", **nums)
    return res("UNKNOWN", f"the number of holes keeps changing ({sorted(vals)}): declare --holes or inspect", **nums)


def check_flicker(frames, spec, masks):
    if masks is None:
        return res("N/A", "no alpha and no mask folder")
    n = len(masks)
    if n < 6:
        return res("UNKNOWN", "fewer than 6 frames")
    area = np.array([float(m.sum()) for m in masks])
    if area.max() < 60:
        return res("UNKNOWN", "the mask is empty")
    if np.mean(area > 60) < 0.6:
        return res("UNKNOWN", "the mask is empty in many frames")

    def sdf(m):
        """Signed distance to the half-coverage line, found at three times the resolution so that it is subpixel."""
        if m.max() <= 0.5 or m.min() > 0.5:
            return None
        b = cv2.resize(m, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC) > 0.5
        if not b.any() or b.all():
            return None
        d = ndimage.distance_transform_edt(b) - ndimage.distance_transform_edt(~b)
        d -= 0.5 * np.sign(d)
        return cv2.resize(d.astype(np.float32), (m.shape[1], m.shape[0]), interpolation=cv2.INTER_AREA) / 3

    def center(m):
        ys, xs = np.mgrid[0:m.shape[0], 0:m.shape[1]]
        s = m.sum()
        return np.array([(ys * m).sum() / s, (xs * m).sum() / s])

    S = [sdf(m) for m in masks]
    cen = [center(m) if m.sum() > 60 else None for m in masks]
    cut = set()
    for i in range(1, n):
        if area[i - 1] > 60 and area[i] > 60:
            inter = np.minimum(masks[i - 1], masks[i]).sum()
            if max(area[i], area[i - 1]) / max(1, min(area[i], area[i - 1])) > 2.2 and inter < 0.2 * area[i]:
                cut.add(i)

    def place(img, c0, c1, ang):
        """Move an image so that center c0 lands on c1, turned by ang degrees about it."""
        M = cv2.getRotationMatrix2D((float(c0[1]), float(c0[0])), ang, 1.0)
        M[0, 2] += c1[1] - c0[1]
        M[1, 2] += c1[0] - c0[0]
        return cv2.warpAffine(img.astype(np.float32), M, (img.shape[1], img.shape[0]), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

    def overlap(x, y):
        return float(np.minimum(x, y).sum() / max(1e-6, np.maximum(x, y).sum()))

    # rigid motion between neighbours: centroid shift plus the turn that overlaps best (a turn must clearly help)
    turn = [0.0] * n
    for t in range(n - 1):
        if S[t] is None or S[t + 1] is None or t + 1 in cut:
            continue
        f = min(1.0, 160 / max(masks[t].shape))
        a = cv2.resize(masks[t], None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
        b = cv2.resize(masks[t + 1], None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
        ca, cb = center(a), center(b)
        score = lambda g: overlap(place(a, ca, cb, g), b)  # noqa: E731
        base = score(0.0)
        best = max(((score(g), g) for g in range(-44, 45, 4)), key=lambda q: q[0])
        for step in (1.0, 0.25):
            best = max([best] + [(score(best[1] + k * step), best[1] + k * step) for k in range(-4, 5)], key=lambda q: q[0])
        if best[0] > base + 0.01:
            turn[t] = best[1]
    E, speed, at, big = [], [], [], []
    for t in range(1, n - 1):
        if any(S[k] is None or cen[k] is None for k in (t - 1, t, t + 1)) or t in cut or t + 1 in cut:
            E.append(None)
            continue
        c = cen[t]
        p, q = place(S[t - 1], cen[t - 1], c, turn[t - 1]), place(S[t + 1], cen[t + 1], c, -turn[t])
        band = np.abs(S[t]) < 2.5
        E.append((S[t] - (p + q) / 2, band, c, t))
        big.append(float(np.mean(np.abs(p - q)[band])) / 2)
        speed.append(float(np.hypot(*(cen[t + 1] - cen[t - 1]))) / 2)
        at.append(t)
    mags, corr = [], []
    for k, e in enumerate(E):
        if e is None:
            continue
        mags.append(float(np.mean(np.abs(e[0][e[1]]))))
        if k + 1 < len(E) and E[k + 1] is not None:
            f = E[k + 1]
            g = place(f[0], f[2], e[2], -turn[e[3]])
            x, y = e[0][e[1]], g[e[1]]
            if x.std() > 1e-6 and y.std() > 1e-6:
                corr.append(float(np.sum(x * y) / math.sqrt(np.sum(x * x) * np.sum(y * y) + 1e-12)))
    if len(mags) < 4:
        return res("UNKNOWN", "too few frames with a usable mask")
    mag, rho = float(np.median(mags)), float(np.median(corr)) if corr else 0.0
    peak = float(np.max(mags))
    keep = np.array([i for i in range(1, n - 1) if i not in cut and i + 1 not in cut and area[i] > 60])
    d2 = np.array([area[i + 1] - 2 * area[i] + area[i - 1] for i in keep]) / np.median(area)
    d1 = np.array([area[i + 1] - area[i] for i in keep]) / np.median(area)
    rho_a = float(np.sum(d2[1:] * d2[:-1]) / (np.sum(d2 * d2) + 1e-12)) if len(d2) > 3 else 0.0
    a2, a1 = float(np.median(np.abs(d2))), float(np.median(np.abs(d1)))
    change = float(np.median(big))  # boundary change left after rigid alignment: the shape itself deforming
    nums = dict(deformationPx=change, medianTurn=float(np.median(np.abs(turn[:-1]))), boundaryPx=mag, boundaryPeakPx=peak, boundaryCorrelation=rho, areaSecondDifference=a2, areaFirstDifference=a1, areaCorrelation=rho_a, centroidSpeed=float(np.median(speed)) if speed else 0.0, cuts=sorted(cut))
    txt = f"boundary departs {mag:.2f} px from smooth motion (frame-to-frame correlation {rho:+.2f}); area second difference {a2 * 100:.2f}% (correlation {rho_a:+.2f})"
    bflick = mag > 0.30 and rho < -0.25
    aflick = a2 > 0.006 and rho_a < -0.3
    # one frame that jumps while the rest are calm
    pops = [at[i] for i, m in enumerate(mags) if m > 1.2 and m > 4 * mag + 0.4] if mag < 0.6 else []
    if bflick and not aflick and change > 6 and mag < 1.2 * change:
        return res("UNKNOWN", f"the outline deforms {change:.1f} px per frame, too fast to separate motion from flicker: {txt}", **nums)
    if bflick or aflick:
        return res("FAIL", ("edge jitter: " if bflick else "area flicker: ") + txt, **nums)
    if pops:
        return res("FAIL", f"the mask pops near frame(s) {pops[:6]}: {txt}", pops=pops, **nums)
    return res("PASS", txt, **nums)


# ------------------------------------------------------------------ seek
def check_seek(frames, spec):
    s = getattr(frames, "seekinfo", None)
    if s is None:
        return res("N/A", "not a page")
    if not s.get("seek"):
        return res("FAIL", "the page exposes no seek function (window.seek or window.__scene)")
    bad = [x["frame"] for x in s["shuffled"] if not x["same"]]
    bad2 = [x["frame"] for x in s["fresh"] if not x["same"]]
    nums = dict(api=s["seek"], probes=len(s["shuffled"]), shuffledDiffer=bad, freshDiffer=bad2, duration=s.get("duration"), declaredDuration=s.get("declaredDuration"))
    if bad or bad2:
        return res("FAIL", f"{len(bad)} of {len(s['shuffled'])} frames change when visited out of order, {len(bad2)} after a fresh load", **nums)
    return res("PASS", f"{len(s['shuffled'])} frames byte-identical in shuffled order and after a fresh load ({s['seek']})", **nums)


# ------------------------------------------------------------------ driver
def load_masks(frames, spec):
    s = min(1.0, 360 / frames.size[0])
    dim = (max(8, round(frames.size[0] * s)), max(8, round(frames.size[1] * s)))
    if spec.get("maskFrames") is not None:
        if len(spec["maskFrames"]) != frames.n:
            raise BadInput("as many masks as frames are needed")
        return [cv2.resize(m.astype(np.float32) / 255, dim, interpolation=cv2.INTER_AREA) for m in spec["maskFrames"]]
    if spec.get("mask"):
        files = sorted(p for p in Path(spec["mask"]).iterdir() if p.suffix.lower() in IMG)
        if len(files) != frames.n:
            raise BadInput(f"mask folder has {len(files)} images for {frames.n} frames")
        return [cv2.resize(np.asarray(Image.open(p).convert("L")).astype(np.float32) / 255, dim, interpolation=cv2.INTER_AREA) for p in files]
    if frames.has_alpha and spec["alpha"] != "none":
        if frames.paths or frames.arrays is not None:
            return [cv2.resize(frames.full(i)[..., 3].astype(np.float32) / 255, dim, interpolation=cv2.INTER_AREA) for i in range(frames.n)]
        return [np.clip(a, 0, 1) for a in frames.low_a]
    return None


def check(source, spec=None, name=None):
    """Check a path, a URL or a list of frame arrays. Returns the report as a dict."""
    spec = {"loop": "none", "alpha": "none", **{k: v for k, v in (spec or {}).items() if v is not None}}
    if spec["loop"] not in ("seamless", "cut", "none"):
        raise BadInput(f"loop must be seamless, cut or none, got {spec['loop']}")
    if spec["alpha"] not in ("none", "straight", "premultiplied"):
        raise BadInput(f"alpha must be none, straight or premultiplied, got {spec['alpha']}")
    arrays = source if isinstance(source, (list, tuple)) else None
    source = name or ("frames" if arrays is not None else source)
    src, tmp = str(source), None
    is_url = bool(re.match(r"https?://", src))
    p = Path(src)
    try:
        if arrays is not None:
            frames = load_arrays(arrays)
        elif is_url or p.suffix.lower() in (".html", ".htm"):
            tmp = tempfile.TemporaryDirectory(prefix="loopgate-")
            args = ["node", str(HERE / "seekpage.mjs"), src, "--out", tmp.name, "--fps", str(spec.get("fps") or 24), "--size", "x".join(map(str, spec.get("size") or (640, 360)))]
            for k in ("frames", "duration", "probe"):
                if spec.get(k):
                    args += [f"--{k}", str(spec[k])]
            if spec["alpha"] != "none":
                args.append("--alpha")
            try:
                r = subprocess.run(args, capture_output=True, text=True, timeout=float(spec.get("timeout") or 1800))
            except subprocess.TimeoutExpired:
                raise BadInput("page capture timed out") from None
            if r.returncode != 0:
                raise BadInput(f"page capture failed (exit {r.returncode}): {r.stderr.strip()[-300:]}")
            info = json.loads((Path(tmp.name) / "seek.json").read_text(encoding="utf-8"))
            if not info.get("seek"):
                frames = Frames("page")
                frames.seekinfo = info
                out = {k: res("UNKNOWN", "nothing was captured") for k in CHECKS}
                out["seek"] = check_seek(frames, spec)
                return finish(source, spec, frames, out)
            frames = load_folder(tmp.name)
            frames.kind, frames.seekinfo = "page", info
        elif p.is_dir():
            frames = load_folder(p)
        elif p.is_file() and p.suffix.lower() in VID:
            frames = load_video(p, spec)
        else:
            raise BadInput(f"not a frames folder, video or page: {src}")
        mo = Motion(frames)
        cuts = mo.cuts()
        edges = collect_edges(frames) if frames.has_alpha and spec["alpha"] != "none" else None
        out = {}
        out["container"] = check_container(frames, spec)
        out["timestamps"] = check_timestamps(frames, spec)
        out["colorTags"] = check_color(frames, spec)
        out["alphaPresent"] = check_alpha_present(frames, spec)
        out["sequence"] = check_sequence(frames, spec)
        out["seam"] = check_seam(mo, cuts, spec)
        out["seamVelocity"] = check_velocity(mo, cuts, spec)
        out["terminalDuplicate"] = check_terminal(mo, frames, cuts, spec)
        out["overrun"] = check_overrun(mo, frames, cuts, spec)
        out["repeats"] = check_repeats(mo, frames, cuts, spec)
        out["dropped"] = check_dropped(mo, frames, cuts, spec, out["repeats"])
        out["seek"] = check_seek(frames, spec)
        out["alphaConvention"] = check_convention(frames, spec, edges)
        out["alphaFringe"] = check_fringe(frames, spec, edges, out["alphaConvention"])
        out["matteHoles"] = check_holes(frames, spec)
        out["maskFlicker"] = check_flicker(frames, spec, load_masks(frames, spec))
        rep = finish(source, spec, frames, out)
        rep["motion"] = clean({"steps": [round(float(x), 4) for x in mo.d], "seam": mo.seam, "cuts": cuts, "speeds": [round(mo._flow[(i, (i + 1) % mo.n)]["speed"], 3) for i in range(mo.n) if (i, (i + 1) % mo.n) in mo._flow]})
        return rep
    finally:
        if tmp:
            tmp.cleanup()


def finish(source, spec, frames, out):
    optional = set(spec.get("optional") or ["colorTags"]) - set(spec.get("require") or [])
    if spec.get("color"):
        optional.discard("colorTags")
    st = {k: v["status"] for k, v in out.items()}
    verdict = "FAIL" if "FAIL" in st.values() else "UNKNOWN" if any(v == "UNKNOWN" and k not in optional for k, v in st.items()) else "PASS"
    name = str(source) if re.match(r"https?://", str(source)) else Path(source).name
    return {"tool": "loopgate", "input": name, "kind": frames.kind, "frames": frames.n, "size": list(frames.size or []), "loop": spec["loop"], "alpha": spec["alpha"], "verdict": verdict, "optional": sorted(optional), "checks": out}


def parse_size(s):
    m = re.fullmatch(r"(\d+)x(\d+)", s)
    if not m:
        raise BadInput(f"--size must look like 640x360, got {s}")
    return [int(m.group(1)), int(m.group(2))]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source")
    ap.add_argument("--spec")
    ap.add_argument("--json")
    ap.add_argument("--loop", choices=["seamless", "cut", "none"])
    ap.add_argument("--alpha", choices=["none", "straight", "premultiplied"])
    ap.add_argument("--fps", type=float)
    ap.add_argument("--frames", type=int)
    ap.add_argument("--duration", type=float)
    ap.add_argument("--size")
    ap.add_argument("--pix-fmt")
    ap.add_argument("--codec")
    ap.add_argument("--cadence", type=int)
    ap.add_argument("--hold", help="declared holds as frame ranges, such as 0-9,140-155")
    ap.add_argument("--holes", type=int)
    ap.add_argument("--mask")
    ap.add_argument("--duplicate-terminal", action="store_true", default=None)
    ap.add_argument("--require", help="comma-separated checks whose UNKNOWN must not pass")
    ap.add_argument("--optional", help="comma-separated checks whose UNKNOWN does not block")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 0 if e.code == 0 else 3
    try:
        spec = json.loads(Path(a.spec).read_text(encoding="utf-8")) if a.spec else {}
        for key, val in (("loop", a.loop), ("alpha", a.alpha), ("fps", a.fps), ("frames", a.frames), ("duration", a.duration), ("pixFmt", a.pix_fmt), ("codec", a.codec), ("cadence", a.cadence), ("holes", a.holes), ("mask", a.mask), ("duplicateTerminal", a.duplicate_terminal)):
            if val is not None:
                spec[key] = val
        if a.size:
            spec["size"] = parse_size(a.size)
        if a.hold:
            spec["holds"] = [[int(x) for x in part.split("-")] for part in a.hold.split(",")]
        for key in ("require", "optional"):
            if getattr(a, key):
                spec[key] = getattr(a, key).split(",")
                for k in spec[key]:
                    if k not in CHECKS:
                        raise BadInput(f"unknown check {k}")
        rep = check(a.source, spec)
    except (BadInput, OSError, json.JSONDecodeError, ValueError) as e:
        print(f"bad input: {e}", file=sys.stderr)
        return 3
    for k in CHECKS:
        v = rep["checks"][k]
        print(f"{v['status']:8}{k:18}{v['detail']}")
    print(f"{rep['verdict']}  {rep['input']}")
    if a.json:
        Path(a.json).parent.mkdir(parents=True, exist_ok=True)
        Path(a.json).write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8", newline="\n")
    return {"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[rep["verdict"]]


if __name__ == "__main__":
    sys.exit(main())

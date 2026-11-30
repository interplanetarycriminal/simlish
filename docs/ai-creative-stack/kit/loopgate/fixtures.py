"""Synthetic films for the loopgate test: clean cases with known motion and one planted defect per broken case."""
import math
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

W, H, SS = 320, 192, 2
TAU = 2 * math.pi
_rng = np.random.default_rng(12)
_tex = cv2.GaussianBlur(_rng.random((H * SS + 200, W * SS + 200)).astype(np.float32), (0, 0), 5)
_tex = (_tex - _tex.min()) / (_tex.max() - _tex.min())
_yy, _xx = np.mgrid[0:H * SS, 0:W * SS].astype(np.float32)
_xx, _yy = (_xx + 0.5) / SS, (_yy + 0.5) / SS


def down(img):
    return cv2.resize(img, (W, H), interpolation=cv2.INTER_AREA)


def cover(d):
    """Antialiased coverage from a signed distance (negative inside), in pixels."""
    return np.clip(0.5 - d * SS, 0, 1)


def background(shift=0.0, hue=0):
    k = _tex[: H * SS, : W * SS]
    base = np.stack([70 + 50 * k + 0.12 * _xx, 80 + 40 * k + 0.2 * _yy, 120 + 60 * k - 0.1 * _xx], -1)
    return np.roll(base, hue, axis=-1) if shift == 0 else np.roll(np.roll(base, hue, axis=-1), int(round(shift * SS)), axis=1)


def wheel(img, cx, cy, r, ang, hue=0):
    """A textured wheel rotated by ang."""
    dx, dy = _xx - cx, _yy - cy
    u, v = np.cos(ang) * dx + np.sin(ang) * dy, -np.sin(ang) * dx + np.cos(ang) * dy
    d = np.hypot(dx, dy) - r
    a = np.arctan2(v, u)
    pat = 0.5 + 0.5 * np.sin(5 * a + 0.06 * np.hypot(u, v)) * np.cos(0.21 * np.hypot(u, v)) + 0.22 * np.sin(u * 0.23) * np.sin(v * 0.19)
    col = np.stack([225 - 70 * pat, 120 + 90 * pat, 60 + 60 * pat], -1)
    col = np.roll(col, hue, axis=-1)
    m = cover(d)[..., None]
    return img * (1 - m) + col * m


def ball(img, x, y, r, col=(245, 240, 225)):
    m = cover(np.hypot(_xx - x, _yy - y) - r)[..., None]
    shade = (1 - 0.25 * np.clip((_xx - x + _yy - y) / (2 * r), -1, 1))[..., None]
    return img * (1 - m) + np.clip(np.array(col) * shade, 0, 255) * m


def loop_frame(phase, turns=1, radius=62, hue=0):
    """One frame of a closed loop: the wheel turns once, the ball orbits once."""
    img = wheel(background(hue=hue), W / 2, H / 2, radius, TAU * phase * turns, hue)
    return ball(img, W / 2 + 98 * math.cos(TAU * phase), H / 2 + 78 * math.sin(TAU * phase), 15)


def to8(img, noise=None):
    out = down(img.astype(np.float32))
    if noise is not None:
        out = out + noise
    return np.clip(np.rint(out), 0, 255).astype(np.uint8)


def write(folder, frames, start=0):
    folder = Path(folder)
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    for i, f in enumerate(frames):
        Image.fromarray(f).save(folder / f"f{start + i:05d}.png", compress_level=1)
    return folder


def encode(folder, out, fps=24, args=("-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p"), pre=()):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), *pre, "-i", str(Path(folder) / "f%05d.png"), *args, str(out)], check=True)
    return out


# ------------------------------------------------------------------ opaque loops
@lru_cache(maxsize=None)
def seamless(n=40):
    return [to8(loop_frame(i / n)) for i in range(n)]


def seam_jump(n=40):  # 0.9 of a turn, so the loop point skips 36 degrees on top of the 8 degree step
    return [to8(loop_frame(0.9 * i / n)) for i in range(n)]


def velocity_jump(n=40):  # position closes, speed does not: angle = t squared
    return [to8(loop_frame((i / n) ** 2)) for i in range(n)]


@lru_cache(maxsize=None)
def duplicate_end(n=40):
    return [to8(loop_frame(i / (n - 1))) for i in range(n)]


def eased_loop(n=48):  # swings out and back, at rest at the seam: the seam step is tiny and honest
    return [to8(ball(wheel(background(), W / 2 - 60 * math.cos(TAU * i / n), H / 2, 56, 0.9 * math.cos(TAU * i / n)), W / 2, 30, 12)) for i in range(n)]


def eased_seam_jump(n=48):  # same motion, cut so the ends are 10 degrees of phase apart while nearly at rest
    return [to8(ball(wheel(background(), W / 2 - 60 * math.cos(TAU * (i / n * 0.93 + 0.0)), H / 2, 56, 0.9 * math.cos(TAU * i / n * 0.93)), W / 2, 30, 12)) for i in range(n)]


def fast_loop(n=14):  # the ball crosses about 45 px per frame and the wheel turns 26 degrees per frame
    return [to8(loop_frame(i / n)) for i in range(n)]


def grain_loop(n=40):
    r = np.random.default_rng(5)
    return [to8(loop_frame(i / n), r.normal(0, 6, (H, W, 1)).astype(np.float32)) for i in range(n)]


def hard_cuts(shots=3, n=16):
    out = []
    for s in range(shots):
        for i in range(n):
            img = wheel(background(hue=s), 80 + 60 * s + 3.2 * i, 70 + 40 * s, 44 + 6 * s, 0.05 * i + s, hue=s)
            out.append(to8(ball(img, 300 - 30 * s, 60 + 2.5 * i, 12)))
    return out


def pan(n=40, speed=3.0):
    """A steady pan whose true motion is `speed` pixels per frame."""
    out = []
    big = cv2.GaussianBlur(np.random.default_rng(3).random((H, W * 2, 3)).astype(np.float32), (0, 0), 3)
    big = (big - big.min()) / (big.max() - big.min()) * 255
    for i in range(n):
        M = np.float32([[1, 0, -speed * i], [0, 1, 0]])
        out.append(np.clip(np.rint(cv2.warpAffine(big, M, (W, H), flags=cv2.INTER_LANCZOS4)), 0, 255).astype(np.uint8))
    return out


def drop(frames, i):
    return frames[:i] + frames[i + 1:]


def freeze(frames, i, k):
    return frames[:i] + [frames[i]] * k + frames[i + k:]


def stutter(frames, i):  # one frame shown twice, the rest continues
    return frames[:i] + [frames[i]] + frames[i:]


@lru_cache(maxsize=None)
def on_twos(n=40):
    shown = [to8(loop_frame(k / (n // 2))) for k in range(n // 2)]
    return [shown[i // 2] for i in range(n)]


def spokes(n=48, period=48, plain=True, stop=None):
    """A five-spoke wheel: it looks the same every 72 degrees, so its true period is `period` frames."""
    out, dx, dy = [], _xx - W / 2, _yy - H / 2
    r, a0 = np.hypot(dx, dy), np.arctan2(dy, dx)
    bg = np.full(dx.shape + (3,), 200.0) if plain else background()
    for i in range(n):
        k = min(i, stop) if stop is not None else i
        wave = np.cos(5 * (a0 - TAU / 5 * k / period))
        cov = np.clip(wave * 4 + 0.5, 0, 1) * np.clip((80 - r) / 1.5 + 0.5, 0, 1)
        m = cov[..., None]
        out.append(to8(bg * (1 - m) + np.array([40.0, 60.0, 90.0]) * m))
    return out


def blink_at_both_ends(n=48):
    """Rests, blinks, rests: the opening and the ending repeat the same small gesture, and that is fine."""
    base = spokes(1)[0].astype(np.float32)
    shut = [0.0, 0.4, 1.0, 0.4, 0.0] + [0.0] * (n - 10) + [0.0, 0.4, 1.0, 0.4, 0.0]
    return [np.clip(np.rint(base * (1 - 0.6 * s)), 0, 255).astype(np.uint8) for s in shut]


def small_hero(n=48, period=48):
    """A 14 px five-spoke mark on a plain field: far too small for whole-frame differences."""
    out, dx, dy = [], _xx - W * 0.3, _yy - H * 0.4
    r, a0 = np.hypot(dx, dy), np.arctan2(dy, dx)
    for i in range(n):
        wave = np.cos(5 * (a0 - TAU / 5 * i / period))
        m = (np.clip(wave * 4 + 0.5, 0, 1) * np.clip((7 - r) / 1.5 + 0.5, 0, 1))[..., None]
        out.append(to8(np.full(dx.shape + (3,), 210.0) * (1 - m) + np.array([30.0, 40.0, 60.0]) * m))
    return out


def title_hold(n=40, hold=12):
    return [to8(loop_frame(0))] * hold + [to8(loop_frame(0.5 * (1 - math.cos(math.pi * i / n)))) for i in range(n)]


# ------------------------------------------------------------------ alpha
def star_alpha(ang, cx=W / 2, cy=H / 2, r=74, pts=7, wob=0.32, soft=1.4):
    dx, dy = _xx - cx, _yy - cy
    a = np.arctan2(dy, dx) - ang
    rad = r * (1 + wob * 0.5 * np.cos(pts * a))
    return np.clip(0.5 - (np.hypot(dx, dy) - rad) / soft, 0, 1)


def star_color(ang, cx=W / 2, cy=H / 2):
    dx, dy = _xx - cx, _yy - cy
    u, v = math.cos(ang) * dx + math.sin(ang) * dy, -math.sin(ang) * dx + math.cos(ang) * dy
    k = 0.5 + 0.25 * np.sin(u * 0.08) + 0.25 * np.cos(v * 0.07)
    return np.stack([0.80 + 0.12 * k, 0.42 + 0.16 * k, 0.30 + 0.08 * k], -1)


def rgba8(col, al, premultiplied=False, hide=True):
    """Downsample a foreground color and coverage to RGBA8 correctly: average premultiplied, then divide."""
    p = down((col * al[..., None]).astype(np.float32))
    a = down(al.astype(np.float32))
    if premultiplied:
        rgb = p
    else:
        rgb = p / np.maximum(a[..., None], 1e-4)
        rgb = np.where(a[..., None] > 1e-3, rgb, 0)
    return np.dstack([np.clip(np.rint(rgb * 255), 0, 255), np.clip(np.rint(a * 255), 0, 255)]).astype(np.uint8)


def alpha_clean(n=24, speed=1.0, **kw):
    return [rgba8(star_color(TAU * i / n * speed), star_alpha(TAU * i / n * speed, W / 2 + 22 * math.cos(TAU * i / n), **kw)) for i in range(n)]


def alpha_fast(n=16):  # a spiky star turning 22.5 degrees per frame
    return [rgba8(star_color(TAU * i / n), star_alpha(TAU * i / n, wob=0.5, pts=5)) for i in range(n)]


def alpha_premultiplied(n=24):
    return [rgba8(star_color(TAU * i / n), star_alpha(TAU * i / n), premultiplied=True) for i in range(n)]


def alpha_matted(bg, n=24, soft=3.5):
    """Cut from a background: edge pixels keep the mixed color but get partial alpha."""
    out = []
    for i in range(n):
        al, col = star_alpha(TAU * i / n, soft=soft), star_color(TAU * i / n)
        mixed = col * al[..., None] + np.array(bg) * (1 - al[..., None])
        a = down(al.astype(np.float32))
        rgb = down(mixed.astype(np.float32))
        out.append(np.dstack([np.clip(np.rint(rgb * 255), 0, 255), np.clip(np.rint(a * 255), 0, 255)]).astype(np.uint8))
    return out


def donut(n=24):
    out = []
    for i in range(n):
        al = star_alpha(TAU * i / n) * (1 - np.clip(0.5 - (np.hypot(_xx - W / 2, _yy - H / 2) - 26) / 1.4, 0, 1))
        out.append(rgba8(star_color(TAU * i / n), al))
    return out


def pinholes(n=24):
    out = []
    for i, f in enumerate(alpha_clean(n)):
        f = f.copy()
        for x, y in ((W // 2 - 4, H // 2 - 10), (W // 2 + 14, H // 2 + 11), (W // 2 - 12, H // 2 + 8)):
            f[y:y + 2, x:x + 2, 3] = 0
        out.append(f)
    return out


def intermittent_hole(n=24):
    out = []
    for i, f in enumerate(alpha_clean(n)):
        f = f.copy()
        if i in (7, 8, 15):
            cv2.circle(f, (W // 2, H // 2), 11, (0, 0, 0, 0), -1)
        out.append(f)
    return out


def flicker_edges(n=24, amp=3.0):
    """Independent segmentation per frame: the outline is redrawn with fresh low-frequency error every frame."""
    r = np.random.default_rng(9)
    out = []
    for i in range(n):
        dx, dy = _xx - (W / 2 + 22 * math.cos(TAU * i / n)), _yy - H / 2
        a = np.arctan2(dy, dx)
        ph, am = r.random(6) * TAU, r.normal(0, amp / 2.2, 6)
        err = sum(am[k] * np.sin((k + 4) * a + ph[k]) for k in range(6))
        rad = 74 * (1 + 0.16 * np.cos(7 * (a - TAU * i / n))) + err
        al = np.clip(0.5 - (np.hypot(dx, dy) - rad) / 1.4, 0, 1)
        out.append(rgba8(star_color(TAU * i / n), al))
    return out


def flicker_area(n=24):
    """The matte threshold alternates, so the whole outline breathes in and out every other frame."""
    return [rgba8(star_color(TAU * i / n), star_alpha(TAU * i / n, r=74 + (1.6 if i % 2 else -1.6))) for i in range(n)]


# ------------------------------------------------------------------ pages
PAGE_HEAD = "<!doctype html><meta charset='utf-8'><title>fixture</title><style>html,body{margin:0;background:#20304a}canvas{display:block}</style><canvas id='c' width='320' height='180'></canvas><script>const g=document.getElementById('c').getContext('2d');"
DRAW = "function draw(x,y,k){g.fillStyle='#20304a';g.fillRect(0,0,320,180);g.fillStyle='#f0b060';g.beginPath();g.arc(x,y,24,0,7);g.fill();g.fillStyle='#fff';g.fillRect(150,20+k,20,20);}"
PAGE_OK = PAGE_HEAD + DRAW + "window.duration=1;window.seek=(t)=>{const a=t*Math.PI*2;draw(160+80*Math.cos(a),90+50*Math.sin(a),10*Math.sin(a));};window.__scene={seek:window.seek,duration:1};window.seek(0);</script>"
PAGE_STEPPED = PAGE_HEAD + DRAW + "window.duration=1;let x=80;window.seek=(t)=>{x+=(t*200+40-x)*0.5;draw(x,90,0);};window.seek(0);</script>"
PAGE_RANDOM = PAGE_HEAD + DRAW + "window.duration=1;window.seek=(t)=>{const a=t*Math.PI*2;draw(160+80*Math.cos(a)+Math.random()*3,90,0);};window.seek(0);</script>"
PAGE_NOSEEK = PAGE_HEAD + DRAW + "let t=0;setInterval(()=>{t+=0.03;draw(160+80*Math.cos(t),90,0)},16);</script>"
# state that only shows after a fresh load: the first seek of a session draws differently
PAGE_FRESH = PAGE_HEAD + DRAW + "window.duration=1;const salt=Math.random()*40;window.seek=(t)=>{const a=t*Math.PI*2;draw(160+80*Math.cos(a),90,salt);};window.seek(0);</script>"

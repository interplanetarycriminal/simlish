"""Synthetic films with known ground truth for the filmgate test. Everything is drawn and synthesized here."""
import copy
import hashlib
import json
import math
import subprocess
import wave
from pathlib import Path

import cv2
import numpy as np

W, H, FPS, SR = 640, 360, 30, 48000
GREEN = (40, 190, 80)


# ------------------------------------------------------------------ pictures
def world(seed=3, tone=(92, 96, 118)):
    """A textured set, larger than the frame, with nothing green in it."""
    r = np.random.default_rng(seed)
    w, h = 1500, 700
    img = np.zeros((h, w, 3), np.float32)
    img += np.array(tone, np.float32)
    img += np.linspace(-22, 30, h)[:, None, None]
    img = img.astype(np.uint8).copy()
    for _ in range(260):
        x, y = int(r.integers(0, w)), int(r.integers(0, h))
        g = float(r.uniform(0.55, 1.5))
        warm = float(r.uniform(-18, 18))
        c = tuple(int(np.clip(t * g + d, 20, 235)) for t, d in zip(tone, (warm, 0, -warm)))
        if r.random() < 0.5:
            cv2.rectangle(img, (x, y), (x + int(r.integers(8, 60)), y + int(r.integers(8, 70))), c, -1, cv2.LINE_AA)
        else:
            cv2.circle(img, (x, y), int(r.integers(4, 26)), c, -1, cv2.LINE_AA)
    return cv2.GaussianBlur(img, (0, 0), 0.8)


def view(img, x, y, zoom=1.0, blur=0):
    """Camera: top left corner at (x, y) of the world, with zoom about that corner."""
    M = np.float32([[zoom, 0, -x * zoom], [0, zoom, -y * zoom]])
    out = cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    if blur > 1:
        k = np.zeros((1, blur), np.float32) + 1 / blur
        out = cv2.filter2D(out, -1, k)
    return out


def hero(size=150, pose=0.0, texture=0):
    """A figure in one hue: body, head and two arms whose angle is the pose. Returns RGB and alpha at `size` px tall, drawn at 3x."""
    s = 3
    n = int(size * 1.5) * s
    rgb = np.zeros((n, n, 3), np.uint8) + np.uint8(GREEN)
    a = np.zeros((n, n), np.uint8)
    u = size * s / 150
    cx, cy = n / 2, n / 2

    def p(x, y):
        return int(cx + x * u), int(cy + y * u)
    dark = tuple(int(c * 0.55) for c in GREEN)
    lite = tuple(int(min(255, c * 1.22 + 12)) for c in GREEN)
    for sgn in (-1, 1):
        ang = math.radians(35 * sgn + 48 * pose * sgn)
        x, y = 30 * sgn + 46 * math.sin(ang), -8 + 46 * math.cos(ang)
        cv2.line(a, p(26 * sgn, -8), p(x, y), 255, int(17 * u), cv2.LINE_AA)
        cv2.line(rgb, p(26 * sgn, -8), p(x, y), dark if sgn > 0 else lite, int(9 * u), cv2.LINE_AA)
    for sgn in (-1, 1):
        cv2.line(a, p(14 * sgn, 40), p((14 + 5 * pose) * sgn, 72), 255, int(18 * u), cv2.LINE_AA)
    cv2.rectangle(a, p(-30, -20), p(30, 46), 255, -1, cv2.LINE_AA)
    cv2.circle(a, p(6 * pose, -46), int(28 * u), 255, -1, cv2.LINE_AA)
    cv2.rectangle(rgb, p(-22, 2), p(22, 12), dark, -1, cv2.LINE_AA)
    cv2.rectangle(rgb, p(-22, 24), p(22, 32), lite, -1, cv2.LINE_AA)
    for e in (-10, 10):
        cv2.circle(rgb, p(e + 9 * pose, -48), int(5 * u), dark, -1, cv2.LINE_AA)
    out = int(size * 1.5)
    return cv2.resize(rgb, (out, out), interpolation=cv2.INTER_AREA), cv2.resize(a, (out, out), interpolation=cv2.INTER_AREA).astype(np.float32) / 255


def block(w, h, phase=0.0):
    """A rectangle of exact size with stripes of its own hue that slide, so it moves inside without changing size."""
    y = (np.arange(h)[:, None] + phase) % 24
    t = np.where(y < 12, 0.7, 1.0)
    rgb = (np.array(GREEN)[None, None] * np.repeat(t, w, 1)[..., None]).astype(np.uint8)
    return rgb, np.ones((h, w), np.float32)


def paste(img, rgb, a, cx, cy):
    h, w = a.shape
    x0, y0 = int(round(cx - w / 2)), int(round(cy - h / 2))
    fx, fy = cx - w / 2 - x0, cy - h / 2 - y0
    M = np.float32([[1, 0, fx], [0, 1, fy]])
    if abs(fx) + abs(fy) > 1e-3:
        rgb = cv2.warpAffine(rgb, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        a = cv2.warpAffine(a, M, (w, h), flags=cv2.INTER_LINEAR)
    X0, Y0, X1, Y1 = max(0, x0), max(0, y0), min(img.shape[1], x0 + w), min(img.shape[0], y0 + h)
    if X1 <= X0 or Y1 <= Y0:
        return img
    sub = a[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0, None]
    img[Y0:Y1, X0:X1] = (img[Y0:Y1, X0:X1] * (1 - sub) + rgb[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0] * sub).astype(np.uint8)
    return img


BALL_X, FLOOR = 560, 300


def ball(img, f, hit=15, period=30, height=90, stop=None):
    """An orange ball that touches the floor at frame `hit` and every `period` frames after it."""
    k = f if stop is None else min(f, stop)
    y = FLOOR - 14 - height * abs(math.sin(math.pi * (k - hit) / period))
    s = 8
    cv2.circle(img, (int(BALL_X * s), int(y * s)), 14 * s, (236, 120, 40), -1, cv2.LINE_AA, 3)
    cv2.circle(img, (int((BALL_X - 4) * s), int((y - 4) * s)), 4 * s, (255, 196, 140), -1, cv2.LINE_AA, 3)
    return img


BALL_BOX = [BALL_X - 24, FLOOR - 140, 48, 144]


def words(img, text, x, y, scale=1.0, color=(250, 246, 236), alpha=1.0, thick=2):
    over = img.copy()
    cv2.putText(over, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, scale, color, thick, cv2.LINE_AA)
    return cv2.addWeighted(over, alpha, img, 1 - alpha, 0)


TITLE_BOX = [60, 44, 250, 44]
SETS = None


def sets():
    global SETS
    if SETS is None:
        SETS = [world(3, (92, 96, 118)), world(11, (128, 104, 92)), world(23, (84, 108, 124))]
    return SETS


def base_frame(f, **o):
    """One frame of the base film: three shots of 60 frames. Options plant defects."""
    cut1, cut2 = o.get("cut1", 60), o.get("cut2", 120)
    shot = 0 if f < cut1 else 1 if f < cut2 else 2
    if o.get("noCut") and shot == 1:
        shot = 0
    s = sets()
    if o.get("cut3") and f >= o["cut3"]:
        shot = 0
    hf = o.get("pose_at", lambda g: g)(f)  # story frame that drives the hero's body
    pose = math.sin(2 * math.pi * hf / o.get("period", 26.0))
    size = o.get("hero", 190)
    rgb, a = hero(size, pose)
    if shot == 0:
        img = view(s[0], 120, 150)
        x, y = 250 + 12 * math.sin(2 * math.pi * hf / o.get("sway", 56.5)), 215
    elif shot == 1:
        cam = 4.0 * (f - 60)
        img = view(s[1], 60 + cam, 140)
        own = 1.4 * (hf - 60) if not o.get("glue") else 0  # walks against the background
        x, y = 210 + own - (cam if o.get("glue") == "world" else 1.35 * cam if o.get("glue") == "near" else 0), 215
        if o.get("glue"):
            x += 230 if o["glue"] == "world" else 270
    else:
        z = 1.0 + 0.0016 * (f - 120)
        img = view(s[2], 250 + 320 - 320 / z, 160 + 180 - 180 / z, z)
        x, y = 260, 215
        if o.get("glue"):
            rgb = cv2.resize(rgb, None, fx=z, fy=z, interpolation=cv2.INTER_LINEAR)
            a = cv2.resize(a, None, fx=z, fy=z, interpolation=cv2.INTER_LINEAR)
            x, y = 320 + (260 - 320) * z, 180 + (215 - 180) * z
        else:
            y -= 14 * abs(math.sin(2 * math.pi * hf / 40))
    if o.get("heroAt"):
        x, y = o["heroAt"](f, x, y)
    if not o.get("noHero"):
        paste(img, rgb, a, x, y)
    if o.get("pole"):  # a wall with two narrow slots, in front of the hero
        for x0, x1 in ((0, 215), (225, 320), (330, 520)):
            img[60:340, x0:x1] = cv2.addWeighted(img[60:340, x0:x1], 0.12, np.full_like(img[60:340, x0:x1], 70), 0.88, 0)
    ball(img, f, **o.get("ball", {}))
    t = o.get("title", {})
    a0, a1 = t.get("from", 6), t.get("to", 54)
    if shot == 0 and a0 <= f < a1:
        img = words(img, t.get("text", "LOW TIDE"), t.get("x", 66), t.get("y", 78), t.get("scale", 1.1), t.get("color", (252, 248, 240)), 1.0, t.get("thick", 2))
    return img


def base(n=180, **o):
    return [base_frame(f, **o) for f in range(n)]


# ------------------------------------------------------------------ sound
def empty(seconds):
    return np.zeros((int(round(seconds * SR)), 2))


def click(x, at, gain=0.5, f=3000.0, decay=0.012, pan=0.0):
    n = int(0.12 * SR)
    t = np.arange(n) / SR
    s = np.sin(2 * np.pi * f * t) * np.exp(-t / decay) * gain
    n = min(n, len(x) - at)
    if n > 0 and at >= 0:
        x[at:at + n, 0] += s[:n] * (1 - max(0, pan))
        x[at:at + n, 1] += s[:n] * (1 + min(0, pan))
    return x


def strike(x, at, kind, r):
    """One sound of a kind, whose first sample is `at`."""
    n = int(0.7 * SR)
    t = np.arange(n) / SR
    if kind == "click":
        s = np.sin(2 * np.pi * 2600 * t) * np.exp(-t / 0.014) * 0.45
    elif kind == "bell":
        s = (np.sin(2 * np.pi * 440 * t) + 0.5 * np.sin(2 * np.pi * 880 * t)) * np.exp(-t / 0.25) * np.minimum(1, t / 0.002) * 0.25
    elif kind == "thump":
        s = np.sin(2 * np.pi * np.cumsum(95 * np.exp(-t * 3.2) + 32) / SR) * np.exp(-t / 0.2) * 0.5
    else:
        s = r.standard_normal(n) * np.minimum(1, t / 0.004) * np.exp(-t / 0.2) * 0.15
    n = min(n, len(x) - at)
    x[at:at + n] += s[:n, None]
    return x


def tone(x, f=997.0, amp=0.158):
    """A steady bed. Two channels of a 997 Hz sine of amplitude A read 20 log10(A) LUFS."""
    t = np.arange(len(x)) / SR
    edge = np.clip(t / 0.05, 0, 1) * np.clip((len(x) / SR - t) / 0.02, 0, 1)
    x += (np.sin(2 * np.pi * f * t) * amp * edge)[:, None]
    return x


HITS = [15, 45, 75, 105, 135, 165]


def base_sound(n=180, shift=None, drop=(), extra=(), bed=0.158, gain=0.42):
    x = tone(empty(n / FPS), amp=bed)
    for k, f in enumerate(HITS):
        if f + 1 >= n or k in drop:
            continue
        at = (f + 1) * SR // FPS + int((shift or {}).get(k, 0) * SR / FPS)
        click(x, at, gain)
    for s in extra:
        click(x, int(s * SR), gain)
    return x


def music(seconds, seed=5):
    """A busy tune below 2 kHz with a note every eighth of a second."""
    r = np.random.default_rng(seed)
    x = empty(seconds)
    scale = [220, 262, 294, 330, 392, 440, 523, 587]
    for k in range(int(seconds * 8)):
        at = int(k * SR / 8 + r.integers(-300, 300))
        n = int(0.5 * SR)
        t = np.arange(n) / SR
        f = scale[int(r.integers(0, 8))]
        s = (np.sin(2 * np.pi * f * t) + 0.4 * np.sin(4 * np.pi * f * t)) * np.exp(-t / 0.12) * np.minimum(1, t / 0.004) * 0.12
        at = max(0, at)
        m = min(n, len(x) - at)
        x[at:at + m] += s[:m, None]
    return x


# ------------------------------------------------------------------ files
def wav(path, x):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(x.shape[1])
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def encode(path, frames, sound=None, fps=FPS, tag_fps=None, tags="bt709", matrix="bt709", faststart=True, itsoffset=None, crf=13, extra=()):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    h, w = frames[0].shape[:2]
    args = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(tag_fps or fps), "-i", "-"]
    if sound is not None:
        wp = path.with_suffix(".wav")
        wav(wp, sound)
        if itsoffset:
            args += ["-itsoffset", str(itsoffset)]
        args += ["-i", str(wp), "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "192k"]
    vf = f"scale=out_color_matrix={matrix}:out_range=tv,format=yuv420p" + (f",setparams=colorspace={tags}:color_primaries={tags}:color_trc={tags}:range=tv" if tags else ",setparams=colorspace=unknown:range=unknown")
    args += ["-vf", vf, "-c:v", "libx264", "-preset", "fast", "-crf", str(crf), "-pix_fmt", "yuv420p"]
    if faststart:
        args += ["-movflags", "+faststart"]
    args += [*extra, str(path)]
    r = subprocess.run(args, input=b"".join(f.tobytes() for f in frames), capture_output=True)
    if r.returncode:
        raise RuntimeError(r.stderr.decode(errors="replace")[-400:])
    return path


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ------------------------------------------------------------------ contracts
def contract(n=180, fps="30", **over):
    c = {
        "schema": "filmgate-contract/1", "title": "Low Tide", "intent": "A figure waves while a ball keeps time.",
        "media": {"fps": fps, "frames": n, "size": [W, H], "codec": "h264", "pixFmt": "yuv420p", "color": {"matrix": "bt709", "primaries": "bt709", "transfer": "bt709", "range": "tv"}},
        "timing": {"bpm": 60, "beat0": 15},
        "subjects": {"hero": {"kind": "character", "mask": {"chroma": list(GREEN), "tolerance": 30}}},
        "shots": [
            {"id": "A", "start": 0, "end": 60, "subject": "hero", "action": "waves", "camera": "locked"},
            {"id": "B", "start": 60, "end": 120, "subject": "hero", "action": "walks", "camera": "pan"},
            {"id": "C", "start": 120, "end": 180, "subject": "hero", "action": "hops", "camera": "slow push-in"}],
        "events": [{"id": f"hit{k + 1}", "beat": k, "frame": f, "picture": {"kind": "hit", "box": BALL_BOX}, "sound": {"offset": 1}} for k, f in enumerate(HITS)],
        "audio": {"codec": "aac", "rate": SR, "channels": 2, "loudness": [-16, 1.0], "truePeak": -3.0},
        "text": [{"id": "title", "words": "LOW TIDE", "from": 6, "to": 54, "box": TITLE_BOX}],
    }
    for k, v in over.items():
        c[k] = v
    return c


def edit(c, fn):
    c = copy.deepcopy(c)
    fn(c)
    return c


# ------------------------------------------------------------------ a seekable page with a mask hook
PAGE = """<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0;background:#000;overflow:hidden}canvas{display:block}</style></head><body><canvas id="c" width="640" height="360"></canvas>
<script>
const g = document.getElementById('c').getContext('2d', { willReadFrequently: true });
const O = %OPTIONS%;
let seed = 7; const rnd = () => { seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0; return seed / 4294967296; };
const marks = []; for (let i = 0; i < 220; i++) marks.push([rnd() * 1100, rnd() * 360, 6 + rnd() * 40, 6 + rnd() * 46, 70 + rnd() * 110, rnd() * 30 - 15]);
let last = 0;
function background(t, ink) {
  const cam = 70 * t;
  g.fillStyle = ink ? '#000' : 'rgb(96,100,122)'; g.fillRect(0, 0, 640, 360);
  if (!ink) for (const m of marks) { g.fillStyle = `rgb(${m[4] + m[5] | 0},${m[4] | 0},${m[4] - m[5] | 0})`; g.fillRect(m[0] - cam, m[1], m[2], m[3]); }
}
const pose = (t) => O.frozen ? 0.4 : Math.sin(t * 5.2);
const at = (t) => [O.x + (O.frozen ? -70 : 26) * t, 190];
function figure(t, ink, k = 1) {
  const [x, y] = at(t), p = pose(t), s = O.size / 150 * k;
  g.save(); g.translate(x, y); g.scale(s, s); g.lineCap = 'round';
  const col = (c) => ink || c;
  for (const q of [-1, 1]) { const a = (35 + 48 * p) * q * Math.PI / 180; g.strokeStyle = col('#c8a04a'); g.lineWidth = 17; g.beginPath(); g.moveTo(26 * q, -8); g.lineTo(26 * q + 46 * Math.sin(a), -8 + 46 * Math.cos(a)); g.stroke(); }
  g.fillStyle = col('#b4552d'); g.fillRect(-30, -20, 60, 92);
  g.fillStyle = col('#e8d2a0'); g.fillRect(-22, 2 + (O.screen ? 9 * Math.sin(t * 9) : 0), 44, 10); g.fillRect(-22, 24, 44, 8);
  g.fillStyle = col('#f0e0c0'); g.beginPath(); g.arc(6 * p, -46, 28, 0, 7); g.fill();
  if (!ink) { g.fillStyle = '#3a2418'; for (const e of [-10, 10]) { g.beginPath(); g.arc(e + 9 * p, -48, 5, 0, 7); g.fill(); } }
  g.restore();
}
function wall(ink) { if (O.wall) { g.fillStyle = ink ? '#000' : '#2c3040'; g.fillRect(0, 60, O.wall[0], 270); g.fillRect(O.wall[1], 60, 640 - O.wall[1], 270); } }
window.duration = 3;
window.seek = (t) => { last = t; background(t); figure(t); wall(); if (O.random) { g.fillStyle = '#fff'; g.fillRect(Math.random() * 600, 20, 30, 30); } return true; };
if (!O.noMask) window.__mask = (id) => { if (id === null) { window.seek(last); return true; } background(last, true); figure(last, '#fff', O.lie || 1); wall(true); return true; };
window.__bounds = (id) => { const [x, y] = at(last), s = O.size / 150; return [x - 72 * s, y - 74 * s, 144 * s, 146 * s]; };
if (!O.noPose) window.__pose = (id, t) => [pose(t)];
window.lampOn = () => last >= 1;
window.seek(0); window.__ready = true;
</script></body></html>
"""


def page(path, **o):
    opts = {"x": 280, "size": 200, **o}
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(PAGE.replace("%OPTIONS%", json.dumps(opts)), encoding="utf-8", newline="\n")
    return Path(path)


def page_contract(file="page.html", n=90, **over):
    return contract(n, **{"page": {"file": str(file), "size": [W, H], "seekSamples": 8}, "timing": {}, "audio": None, "events": [], "text": [],
                          "subjects": {"hero": {"kind": "character", "mask": {"hook": "hero"}}}, "shots": [{"id": "P", "start": 0, "end": n, "subject": "hero", "action": "waves", "camera": "pan"}], **over})


__all__ = [k for k in globals() if not k.startswith("_")]

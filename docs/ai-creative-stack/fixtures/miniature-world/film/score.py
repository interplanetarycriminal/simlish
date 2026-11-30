"""Synthesize the film's sound from film/timing.json. No samples: sines, noise, envelopes and one convolved room.

  python film/score.py film/timing.json OUT.wav [--target -15]

Every sound that answers a picture event starts on that event's sample index. The music sits on the same beats.
"""
import json
import sys
import wave
from fractions import Fraction
from pathlib import Path

import numpy as np

T = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
SR, N = T["sample_rate"], T["samples"]
TARGET = float(sys.argv[sys.argv.index("--target") + 1]) if "--target" in sys.argv else -15.0
BEAT = Fraction(T["frames"], 18) / Fraction(T["fps"]) * SR  # samples per beat, exact
EV = {e["id"]: e["sample"] for e in T["events"]}
R = np.random.default_rng(1207)
dry, wet = np.zeros((N, 2)), np.zeros((N, 2))
t_all = np.arange(N) / SR


def beat(b):
    return int(round(Fraction(str(b)) * BEAT))


def band(x, lo, hi, order=4):
    f = np.fft.rfftfreq(len(x), 1 / SR)
    g = 1 / np.sqrt(1 + (lo / np.maximum(f, 1e-3)) ** (2 * order)) / np.sqrt(1 + (f / hi) ** (2 * order))
    return np.fft.irfft(np.fft.rfft(x) * g, len(x))


def put(sig, at, gain=1.0, pan=0.0, send=0.25):
    if at < 0:
        sig, at = sig[-at:], 0
    n = min(len(sig), N - at)
    if n <= 0:
        return
    lr = np.array([np.sqrt((1 - pan) / 2), np.sqrt((1 + pan) / 2)]) * 1.414
    dry[at:at + n] += sig[:n, None] * lr * gain
    wet[at:at + n] += sig[:n, None] * lr * gain * send


def tt(d):
    return np.arange(int(d * SR)) / SR


NOTE = {n: i for i, n in enumerate(["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"])}


def hz(name):
    return 440.0 * 2 ** ((NOTE[name[:-1]] + 12 * (int(name[-1]) + 1) - 69) / 12)


def music_box(f, d=2.2, hard=1.0):
    t = tt(d)
    out = sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-t / (d * k)) for r, a, k in [(1, 1, .34), (2.003, .38 * hard, .2), (3.01, .13 * hard, .11), (5.42, .10 * hard, .05), (8.9, .04 * hard, .03)])
    return out * np.minimum(1, t / 0.0012) * 0.3


def felt(f, d=2.6):
    t = tt(d)
    out = sum((0.72 ** n) / n * np.sin(2 * np.pi * f * n * np.sqrt(1 + 0.0004 * n * n) * t) * np.exp(-t * (1.1 + 0.55 * n)) for n in range(1, 8))
    return out * np.minimum(1, t / 0.007) * 0.42


def pad(f, d, a=0.5, r=0.7):
    t = tt(d)
    out = np.zeros_like(t)
    for c, det in enumerate((-0.0035, 0.0, 0.0032)):
        ph = R.random() * 6.28
        out += sum(np.sin(2 * np.pi * f * (1 + det) * n * t + ph * n + 0.4 * np.sin(2 * np.pi * (0.22 + 0.05 * c) * t)) / n ** 1.9 for n in range(1, 6))
    return out / 3 * np.clip(t / a, 0, 1) ** 1.4 * np.clip((d - t) / r, 0, 1) ** 1.2 * 0.30


def whistle(f, d, glide=None):
    t = tt(d)
    fr = np.full_like(t, f) if glide is None else f + (glide - f) * np.clip(t / d, 0, 1) ** 1.5
    vib = 1 + 0.006 * np.sin(2 * np.pi * 5.2 * t) * np.clip((t - 0.15) / 0.25, 0, 1)
    ph = 2 * np.pi * np.cumsum(fr * vib) / SR
    air = band(R.standard_normal(len(t)), f * 0.8, f * 3) * 0.05
    e = np.clip(t / 0.06, 0, 1) * np.clip((d - t) / 0.16, 0, 1)
    return (np.sin(ph) + 0.16 * np.sin(2 * ph) + 0.05 * np.sin(3 * ph) + air) * e * 0.24


def noise(d, lo, hi):
    return band(R.standard_normal(int(d * SR)), lo, hi)


def unit(x):
    return x / (np.abs(x).max() + 1e-9)


# ------------------------------------------------------------------ air
def ramp(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


s = lambda k: EV[k] / SR  # noqa: E731
wind = 0.05 + 0.30 * ramp((t_all - s("chime") + 0.1) / 0.5) * (1 - ramp((t_all - s("chime") - 0.9) / 1.1)) + 0.48 * ramp((t_all - s("wind") + 0.25) / 0.7) + 0.40 * ramp((t_all - s("rise")) / 0.5) * (1 - ramp((t_all - s("rise") - 0.9) / 1.6))
wind *= 1 - 0.45 * ramp((t_all - 11.0) / 1.0)
inside = ((t_all >= T["shots"][1]["start"] / 30) & (t_all < T["shots"][3]["start"] / 30)).astype(float)
k = int(0.03 * SR)
inside = np.convolve(inside, np.ones(k) / k, "same")
for c in (0, 1):
    low, mid, leaf = noise(N / SR, 90, 420), noise(N / SR, 350, 1400), noise(N / SR, 2600, 7000)
    flut = 0.75 + 0.25 * np.sin(2 * np.pi * 0.9 * t_all + c) * np.sin(2 * np.pi * 1.7 * t_all)
    dry[:, c] += (unit(low) * 0.10 * wind + unit(mid) * 0.075 * wind ** 1.4 * flut) * (1 - 0.55 * inside) + unit(leaf) * 0.045 * np.maximum(0, wind - 0.12) ** 1.2 * flut * (1 - 0.8 * inside)
room = unit(noise(N / SR, 60, 260)) * 0.006 * inside
dry += room[:, None]
# two small birds, before the wind and after it
for b, f, pan in [("3/4", 3150, 0.6), ("7/8", 3600, 0.6), ("5/4", 3300, 0.55), ("63/4", 3400, -0.6), ("127/8", 3900, -0.6), ("65/4", 3600, -0.55)]:
    d = tt(0.085)
    put(np.sin(2 * np.pi * np.cumsum(f + 900 * np.sin(np.pi * d / 0.085)) / SR) * np.sin(np.pi * d / 0.085) ** 2, beat(b), 0.020, pan, 0.8)

# ------------------------------------------------------------------ music: a waltz that wakes up
for b, n, g in [(0, "D5", .34), (1, "A4", .22), ("3/2", "B4", .18), (3, "G5", .30), (4, "E5", .30), (8, "D5", .26), ("17/2", "B4", .18)]:
    put(music_box(hz(n)), beat(b), g, -0.12, 0.5)
for b, notes, d, g in [(0, ("G2", "D3"), 2.8, .16), (4, ("C3", "G3", "E4"), 2.7, .12), (8, ("E3", "B3", "G4"), 1.5, .12), ("41/4", ("C3", "G3", "E4", "D5"), 1.0, .17), (11, ("D3", "A3", "F#4"), 2.2, .16), (14, ("G2", "D3", "B3", "D4", "G4"), 2.05, .30), (16, ("C3", "G3", "E4", "G4"), 0.85, .24), (17, ("G2", "D3", "G3", "B3", "D4", "G4"), 0.68, .34)]:
    for i, n in enumerate(notes):
        put(pad(hz(n), d, a=0.10 if b in (14, 17) else 0.45, r=0.5), beat(b), g, (-0.5 + i / max(1, len(notes) - 1)) * 0.7, 0.35)
for b, n, g in [(5, "G2", .30), (6, "D3", .26), (7, "D3", .26), (11, "D3", .34), (12, "A2", .30), (13, "D3", .30), (14, "G2", .55), (15, "B3", .22), ("46/3", "D4", .2), (16, "C3", .42), ("33/2", "E4", .22), (17, "G2", .60)]:
    put(felt(hz(n)), beat(b), g, 0.1, 0.35)
for b, n, d in [(14, "G4", 0.62), (15, "B4", 0.30), ("31/2", "D5", 0.30), (16, "E5", 0.62), (17, "D5", 0.66)]:
    put(whistle(hz(n), d), beat(b), 0.30, 0.22, 0.55)
for i, n in enumerate(["G4", "B4", "D5", "G5", "B5", "D6"]):
    put(music_box(hz(n), 1.8), EV["rise"] + int(i * 0.5 * BEAT / 3), 0.26 - 0.015 * i, -0.3 + 0.12 * i, 0.6)


# ------------------------------------------------------------------ sounds that answer the picture
def click(f, d=0.02, g=1.0):
    t = tt(d * 4)
    return (np.sin(2 * np.pi * f * t) + 0.6 * np.sin(2 * np.pi * f * 1.9 * t) + 0.5 * unit(noise(d * 4, f * 0.6, min(f * 3, 16000)))) * np.exp(-t / (d * 0.5)) * np.minimum(1, t / 0.0004) * g


put(click(2100, 0.018), EV["lamp"], 0.34, 0.3, 0.3)
put(music_box(hz("G4"), 2.4), EV["lamp"], 0.36, 0.1, 0.55)
put(music_box(hz("B4"), 2.4), EV["lamp"] + int(BEAT / 6), 0.26, 0.15, 0.55)
for e in [q for q in T["events"] if q["voice"] == "stitch"]:
    d = tt(0.13)
    sweep = np.sin(2 * np.pi * np.cumsum(700 + 1900 * (d / 0.13) ** 1.3) / SR) * 0.25 + unit(noise(0.13, 900, 5200)) * 0.8
    put(sweep * np.minimum(1, d / 0.004) * np.exp(-d / 0.045), e["sample"], 0.17, 0.15, 0.15)
    put(music_box(hz(e["note"]), 2.0), e["sample"], 0.46, 0.0, 0.5)
    put(felt(hz(e["note"]), 1.6), e["sample"], 0.22, 0.0, 0.3)
put(click(5200, 0.010), EV["snip"], 0.30, 0.2, 0.2)
put(click(6400, 0.014), EV["snip"] + int(0.032 * SR), 0.36, 0.2, 0.25)


def tube(f, d=2.6):
    t = tt(d)
    return sum(a * np.sin(2 * np.pi * f * r * t + p) * np.exp(-t / (d * q)) for r, a, q, p in [(1, 1, .34, 0), (2.756, .45, .16, .3), (5.40, .22, .07, 1.1), (8.93, .08, .04, .2)]) * np.minimum(1, t / 0.0008) * 0.22


for i, (n, dl, g) in enumerate([("G5", 0, .50), ("D6", 0.075, .36), ("B5", 0.185, .34), ("E6", 0.255, .26), ("A5", 0.43, .26), ("G6", 0.60, .18), ("D6", 0.92, .20), ("B5", 1.30, .16)]):
    put(tube(hz(n)), EV["chime"] + int(dl * SR), g, -0.45 + 0.1 * i, 0.7)
put(felt(hz("G4")), EV["smile"], 0.30, 0.0, 0.4)
put(felt(hz("E5")), EV["smile"], 0.20, 0.1, 0.4)
# door: latch, creak, soft stop
put(click(900, 0.02), EV["latch"], 0.55, -0.1, 0.25)
put(click(420, 0.03), EV["latch"] + int(0.03 * SR), 0.40, -0.1, 0.25)
d = tt(0.42)
creak = np.sin(2 * np.pi * np.cumsum(190 + 70 * np.sin(2 * np.pi * 2.2 * d) + 40 * d) / SR) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * np.cumsum(34 + 26 * d) / SR)))
put(band(creak, 250, 2600) * np.sin(np.pi * d / 0.42) ** 0.7, EV["latch"] + int(0.06 * SR), 0.10, -0.1, 0.3)
# her footfalls: the picture plants a boot every quarter beat after the latch, on boards, then stone, then grass
for n, f, g in [(2, 95, .15), (3, 88, .18), (4, 98, .18), (5, 150, .17), (6, 138, .17), (7, 72, .12)]:
    q, b = tt(0.16), Fraction(45, 4) + Fraction(n, 4)
    put((np.sin(2 * np.pi * f * q * (1 - 0.6 * q)) * np.exp(-q / 0.035) + 0.25 * unit(noise(0.16, 500, 2500)) * np.exp(-q / 0.012)) * np.minimum(1, q / 0.002), beat(b), g * 0.7, 0.05, 0.2)
# the wind takes the kite: a cloth snap, then flutter
q = tt(0.12)
put(unit(noise(0.12, 300, 4200)) * np.exp(-q / 0.022) * np.minimum(1, q / 0.001), EV["wind"], 0.42, -0.2, 0.35)
put(np.sin(2 * np.pi * 120 * q * (1 - q)) * np.exp(-q / 0.03), EV["wind"], 0.45, -0.2, 0.2)
d = tt(1.9)
flap = unit(noise(1.9, 500, 3200)) * (0.5 + 0.5 * np.sin(2 * np.pi * np.cumsum(13 + 5 * np.exp(-d * 1.2)) / SR)) ** 3 * np.exp(-d / 0.9)
put(flap, EV["wind"] + int(0.05 * SR), 0.075, -0.35, 0.25)
d = tt(1.2)
put(unit(noise(1.2, 300, 1800)) * np.sin(np.pi * np.clip(d / 1.2, 0, 1)) ** 1.6, EV["rise"] - int(0.10 * SR), 0.07, -0.3, 0.3)
q = tt(0.1)
put(unit(noise(0.1, 600, 5000)) * np.exp(-q / 0.016) * np.minimum(1, q / 0.001), EV["rise"], 0.24, -0.4, 0.4)
for n, g, p in [("G5", .50, -0.1), ("D6", .26, 0.2), ("B5", .24, 0.1)]:
    put(tube(hz(n), 1.6), EV["home"], g, p, 0.7)
put(music_box(hz("G5"), 1.6), EV["home"], 0.4, 0.0, 0.6)

# ------------------------------------------------------------------ room, level, end
ir_t = tt(1.5)
out = dry.copy()
for c in (0, 1):
    ir = band(np.random.default_rng(50 + c).standard_normal(len(ir_t)), 180, 5200) * np.exp(-ir_t / 0.34) * np.minimum(1, ir_t / 0.012)
    ir /= np.sqrt((ir ** 2).sum())
    n = len(dry) + len(ir)
    out[:, c] += np.fft.irfft(np.fft.rfft(wet[:, c], n) * np.fft.rfft(ir, n), n)[:N] * 1.15
out = np.stack([band(out[:, c], 28, 17000, 2) for c in (0, 1)], 1)
out *= np.minimum(1, t_all / 0.02)[:, None] * (np.clip((N / SR - t_all) / 0.30, 0, 1) ** 0.8)[:, None]


def lufs(x):
    """Integrated loudness after ITU-R BS.1770: K weighting by its two published biquads, 400 ms blocks, two gates."""
    from scipy.signal import lfilter
    b1, a1 = [1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, 0.73248077421585]
    b2, a2 = [1, -2, 1], [1, -1.99004745483398, 0.99007225036621]
    y = lfilter(b2, a2, lfilter(b1, a1, x, axis=0), axis=0)
    B, H = int(0.4 * SR), int(0.1 * SR)
    p = np.array([(y[i:i + B] ** 2).mean(0).sum() for i in range(0, len(y) - B + 1, H)])
    L = -0.691 + 10 * np.log10(p + 1e-12)
    p = p[L > -70]
    g = -0.691 + 10 * np.log10(p.mean()) - 10
    return -0.691 + 10 * np.log10(p[-0.691 + 10 * np.log10(p) > g].mean())


ceiling = 10 ** (-3.2 / 20)
for _ in range(4):
    out *= 10 ** ((TARGET - lufs(out)) / 20)
    pk = np.abs(out).max(1)
    need = np.minimum(1, ceiling / np.maximum(pk, 1e-9))  # look-ahead limiter: minimum over 6 ms, then smoothed
    w = int(0.006 * SR)
    from scipy.ndimage import minimum_filter1d, uniform_filter1d
    out *= uniform_filter1d(minimum_filter1d(need, 2 * w + 1), w)[:, None]
data = (np.clip(out, -1, 1) * 32767).round().astype("<i2")
with wave.open(sys.argv[2], "wb") as f:
    f.setnchannels(2)
    f.setsampwidth(2)
    f.setframerate(SR)
    f.writeframes(data.tobytes())
print(json.dumps({"lufs": round(float(lufs(out)), 2), "peak_db": round(float(20 * np.log10(np.abs(out).max())), 2), "samples": N}))

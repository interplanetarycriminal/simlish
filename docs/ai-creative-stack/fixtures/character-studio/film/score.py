"""Synthesize the teaser's sound from the film's own cue list. No samples: noise, sines and envelopes.

  python film/score.py CUES_JSON OUT_WAV

CUES_JSON comes from the film page (shot cuts, event times on the film clock, plume level at 50 Hz), so sound and
picture share one set of times. The mix is mastered to TARGET_LUFS (ITU-R BS.1770, gated) with a true peak under
CEILING_DB, low enough that the AAC encode stays under -2 dBTP. run.mjs measures both again on the delivered file.
"""
import json
import sys
import wave
from pathlib import Path

import numpy as np

SR = 48000
TARGET_LUFS, CEILING_DB = -14.2, -3.2
C = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
N = int(C["duration"] * SR)
T = np.arange(N) / SR
RNG = np.random.default_rng(99)
mix = np.zeros((N, 2))


def band(x, lo, hi):
    f = np.fft.rfftfreq(len(x), 1 / SR)
    g = 1 / (1 + (lo / np.maximum(f, 1e-3)) ** 4) / (1 + (f / hi) ** 4)
    return np.fft.irfft(np.fft.rfft(x) * g, len(x))


def put(sig, at, gain=1.0, pan=0.0):
    i = int(at * SR)
    if i < 0:
        sig, i = sig[-i:], 0
    n = min(len(sig), N - i)
    if n > 0:
        mix[i:i + n, 0] += sig[:n] * gain * np.sqrt((1 - pan) / 2) * 1.414
        mix[i:i + n, 1] += sig[:n] * gain * np.sqrt((1 + pan) / 2) * 1.414


def env(n, a, d):
    t = np.arange(n) / SR
    return np.minimum(1, t / a) * np.exp(-t / d)


def bell(f, dur=2.6, bright=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    parts = [(0.5, 0.5, 1.4), (1.0, 1.0, 1.0), (1.19, 0.5, 0.7), (1.5, 0.35, 0.6), (2.0, 0.6, 0.45), (2.74, 0.25 * bright, 0.28), (4.07, 0.16 * bright, 0.16)]
    return sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-t / (dur * 0.36 * d)) for r, a, d in parts) * np.minimum(1, t / 0.002) * 0.3


def click(f=2400, d=0.012):
    n = int(0.08 * SR)
    return (np.sin(2 * np.pi * f * np.arange(n) / SR) + 0.6 * band(RNG.standard_normal(n), f * 0.7, f * 2.2)) * env(n, 0.0005, d)


def ratchet(at, dur, n, pan=0.0, gain=0.10):
    for k in range(n):
        put(click(1500 + 900 * RNG.random(), 0.008), at + dur * (k / n) ** 0.85, gain * (0.6 + 0.4 * RNG.random()), pan)
    m = int(dur * SR)
    t = np.arange(m) / SR
    put(np.sin(2 * np.pi * np.cumsum(130 + 170 * (t / dur)) / SR) * np.sin(np.pi * t / dur) ** 2 * 0.5 + 0.2 * band(RNG.standard_normal(m), 600, 1800) * np.sin(np.pi * t / dur) ** 2, at, gain * 0.5, pan)


# Beds.
noise = [band(RNG.standard_normal(N), 120, 900), band(RNG.standard_normal(N), 120, 900)]
swell = 0.6 + 0.4 * np.sin(2 * np.pi * T / 5.3 + 0.6) * np.sin(2 * np.pi * T / 3.1)
for c in (0, 1):
    mix[:, c] += noise[c] / np.std(noise[c]) * 0.020 * swell
wind = band(RNG.standard_normal(N), 300, 1600)
mix += (wind / np.std(wind) * 0.010 * (0.5 + 0.5 * np.sin(2 * np.pi * T / 7.7)))[:, None]

# Thrusters: level comes from the film.
lv = np.interp(T, np.array(C["plume"]["t"]), np.array(C["plume"]["v"]))
k = int(0.03 * SR)
lv = np.convolve(lv, np.ones(k) / k, "same")
roar, hiss = band(RNG.standard_normal(N), 45, 260), band(RNG.standard_normal(N), 900, 4200)
hum = np.sin(2 * np.pi * np.cumsum(70 + 46 * lv) / SR) + 0.5 * np.sin(2 * np.pi * np.cumsum(140 + 92 * lv) / SR + 0.4)
fx = roar / np.std(roar) * 0.115 * lv ** 1.4 + hiss / np.std(hiss) * 0.020 * lv ** 2 + hum * 0.030 * lv
mix[:, 0] += fx
mix[:, 1] += np.roll(fx, 240)

ev = {}
for e in C["events"]:
    ev.setdefault(e["id"], []).append(e["t"])
first = lambda i: ev.get(i, [None])[0]
if first("liftoff.ignite.plume") is not None:
    put(band(RNG.standard_normal(SR // 2), 80, 700) * env(SR // 2, 0.02, 0.12) * 0.16, first("liftoff.ignite.plume"))
for t in C["lens_ticks"]:
    put(click(3200, 0.02), t, 0.07)
    put(np.sin(2 * np.pi * 660 * np.arange(SR) / SR) * env(SR, 0.05, 0.35), t, 0.018)
ratchet(C["unfold"], 0.42, 11, -0.2)
ratchet(C["unfold"] + 0.12, 0.42, 9, 0.25)
for t in C["launches"]:
    n = int(1.6 * SR)
    tt = np.arange(n) / SR
    put(np.sin(2 * np.pi * np.cumsum(95 * np.exp(-tt * 3.2) + 32) / SR) * np.exp(-tt / 0.42) * 0.50, t)
    put(band(RNG.standard_normal(n), 60, 1400) * env(n, 0.004, 0.22) * 0.55, t)
for t in C["touchdowns"]:
    n = int(1.2 * SR)
    tt = np.arange(n) / SR
    put(np.sin(2 * np.pi * np.cumsum(74 * np.exp(-tt * 6) + 38) / SR) * np.exp(-tt / 0.20) * 0.70, t)
    put(band(RNG.standard_normal(n), 200, 2600) * env(n, 0.002, 0.07) * 0.70, t)
    put(click(1500, 0.030), t, 0.34)  # bell boots on stone: the attack that says contact
    put(bell(233, 1.6, 1.4), t, 0.10, -0.15)
    put(bell(311, 1.4, 1.4), t + 0.012, 0.07, 0.2)
for t in C["blinks"]:
    put(click(1900, 0.010), t, 0.09)
    put(click(2300, 0.010), t + 0.26, 0.07)
for t in C["stows"]:
    ratchet(t, 0.40, 10, 0.1, 0.09)
for t, f, p, g in zip(C["answers"], (293.66, 349.23, 440.0), (-0.5, 0.1, 0.55), (0.38, 0.44, 0.54)):  # each answer a little stronger, over the ones still ringing
    put(bell(f, 2.6), t, g, p)
    put(bell(f * 2, 2.2), t + 0.02, 0.06, p)
put(bell(146.83, 3.2, 0.7), C["tower"], 0.42)
put(bell(293.66, 3.0), C["tower"] + 0.02, 0.14, 0.2)
# Pad: D minor opening to F major when the tower lights.
END = C["duration"]
for f, t0, t1, g in ((73.42, 0.6, END, .020), (110.0, 3.0, END, .014), (146.83, 8.2, END, .018), (174.61, 8.6, END, .014), (220.0, 9.6, END, .013), (261.63, C["tower"] - 0.6, END, .015), (349.23, C["tower"], END, .014), (440.0, C["tower"] + 0.1, END, .008)):
    e = np.clip((T - t0) / 1.4, 0, 1) * np.clip((t1 - T) / 0.9, 0, 1)
    for c, det in ((0, 0.998), (1, 1.002)):
        mix[:, c] += (np.sin(2 * np.pi * f * det * T) + 0.3 * np.sin(4 * np.pi * f * det * T + 0.5)) * e * e * (3 - 2 * e) * g * (0.85 + 0.15 * np.sin(2 * np.pi * 0.21 * T + f))

fade = np.clip(T / 0.5, 0, 1) * np.clip((C["duration"] - T) / 0.7, 0, 1)
mix = np.tanh(mix * 1.25) * fade[:, None]


# Master: gentle leveling, a true-peak limiter, and one gain found by measuring.
def loudness(x):
    """Integrated loudness in LUFS. The two K-weighting biquads are applied as magnitudes in the frequency domain."""
    f = np.fft.rfftfreq(len(x), 1 / SR)
    z = np.exp(-2j * np.pi * f / SR)
    h = (1.53512485958697 - 2.69169618940638 * z + 1.19839281085285 * z ** 2) / (1 - 1.69065929318241 * z + 0.73248077421585 * z ** 2)
    h = h * (1 - 2 * z + z ** 2) / (1 - 1.99004745483398 * z + 0.99007225036621 * z ** 2)
    y = np.fft.irfft(np.fft.rfft(x, axis=0) * np.abs(h)[:, None], len(x), axis=0)
    c = np.concatenate([[0], np.cumsum((y ** 2).sum(1))])
    i = np.arange(0, len(x) - 19200 + 1, 4800)
    e = (c[i + 19200] - c[i]) / 19200
    lk = -0.691 + 10 * np.log10(np.maximum(e, 1e-12))
    rel = -0.691 + 10 * np.log10(e[lk > -70].mean()) - 10
    return -0.691 + 10 * np.log10(e[(lk > -70) & (lk > rel)].mean())


def level(x, threshold=-25.0, ratio=1.6, attack=0.020, release=0.35):
    """Stereo-linked compressor on a 30 ms RMS, so the quiet water and the launch sit closer together. Transients pass."""
    k, hop = int(0.030 * SR), SR // 1000
    c = np.concatenate([[0], np.cumsum((x ** 2).mean(1))])
    i = np.arange(0, len(x), hop)
    db = 10 * np.log10(np.maximum((c[np.minimum(i + k // 2, len(x))] - c[np.maximum(i - k // 2, 0)]) / k, 1e-10))
    want = -np.maximum(0, db - threshold) * (1 - 1 / ratio)
    g, out = 0.0, np.empty_like(want)
    up, down = np.exp(-0.001 / release), np.exp(-0.001 / attack)
    for n, w in enumerate(want):
        a = down if w < g else up
        g = a * g + (1 - a) * w
        out[n] = g
    return x * 10 ** (np.interp(np.arange(len(x)), i, out) / 20)[:, None]


def upsample_peak(x, n=4):
    """Largest absolute value between samples, per sample, over both channels."""
    s = np.fft.rfft(x, axis=0)
    y = np.fft.irfft(np.pad(s, ((0, (n - 1) * (len(x) // 2)), (0, 0))), n * len(x), axis=0) * n
    return np.abs(y).max(1).reshape(-1, n).max(1)


def limit(x, ceiling):
    """Lookahead limiter: 4 ms of the smallest gain needed, smoothed, so it is never late and never over."""
    from numpy.lib.stride_tricks import sliding_window_view
    need = np.minimum(1, ceiling / np.maximum(upsample_peak(x), 1e-9))
    w = 2 * (SR // 500) + 1
    low = sliding_window_view(np.pad(need, w // 2, mode="edge"), w).min(1)
    win = np.hanning(w + 2)[1:-1]
    return x * np.convolve(np.pad(low, w // 2, mode="edge"), win / win.sum(), "valid")[:, None]


mix = level(mix)
gain, ceiling = 1.0, 10 ** (CEILING_DB / 20)
for _ in range(8):
    out = limit(mix * gain, ceiling)
    off = TARGET_LUFS - loudness(out)
    if abs(off) < 0.02:
        break
    gain *= 10 ** (off / 20)
mix = out * min(1.0, ceiling / upsample_peak(out).max())
with wave.open(sys.argv[2], "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((mix * 32767).astype("<i2").tobytes())
rms = np.sqrt((mix ** 2).mean())
print(f"SCORE {C['duration']} s peak {np.abs(mix).max():.3f} rms {rms:.4f} true peak {20 * np.log10(upsample_peak(mix).max()):.2f} dBTP loudness {loudness(mix):.2f} LUFS")

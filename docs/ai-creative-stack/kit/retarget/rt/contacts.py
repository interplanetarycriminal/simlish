"""Foot contact detection: height above the foot's own planted height, and speed, with hysteresis."""
import numpy as np

DEFAULTS = {"height": 0.04, "speed": 0.35, "gap_s": 0.05, "min_s": 0.08}  # height and speed in leg lengths


def speed(p, fps):
    """The slower of the steps into and out of each frame, so the first and last planted frames count as still.
    (A central difference sees half a swing step there and finds every contact one frame late.)"""
    if len(p) < 2:
        return np.zeros(len(p))
    step = np.linalg.norm(np.diff(p, axis=0), axis=1) * fps
    return np.minimum(np.concatenate([step[:1], step]), np.concatenate([step, step[-1:]]))


def runs(flags):
    """[(first, last)] of consecutive True frames, inclusive."""
    f = np.concatenate([[False], np.asarray(flags, bool), [False]])
    d = np.flatnonzero(f[1:] != f[:-1])
    return [(int(a), int(b) - 1) for a, b in zip(d[::2], d[1::2])]


def detect(track, fps, leg, cfg):
    """track (F,3) of one joint, canonical meters. Returns contact flags and the planted height."""
    h_on, v_on = cfg["height"] * leg, cfg["speed"] * leg
    y, v = track[:, 1], speed(track, fps)
    planted = float(np.percentile(y, 2))
    on = (y - planted < h_on) & (v < v_on)
    keep = (y - planted < 1.4 * h_on) & (v < 1.6 * v_on)
    flags, state = np.zeros(len(y), bool), False
    for f in range(len(y)):  # hysteresis: strict to enter, loose to stay
        state = bool(on[f] or (state and keep[f]))
        flags[f] = state
    inner = lambda a, b: a > 0 and b < len(flags) - 1  # runs cut by the clip ends are left alone
    for a, b in runs(~flags):
        if b - a + 1 <= max(1, round(cfg["gap_s"] * fps)) and inner(a, b):
            flags[a:b + 1] = True
    for a, b in runs(flags):
        if b - a + 1 < max(2, round(cfg["min_s"] * fps)) and inner(a, b):
            flags[a:b + 1] = False
    return flags, planted
